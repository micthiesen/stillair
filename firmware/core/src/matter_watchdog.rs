//! When the Matter stack has stopped working, and how to recover it without touching the fan.
//!
//! The pinned stack can wedge while the radio, the IP stack and the fan all stay healthy.
//! smoltcp keeps a UDP packet whose next hop never answers ARP/NDP at the head of its socket
//! queue indefinitely, retrying discovery every second. A controller that leaves the network or
//! changes its link-local address while a report or retransmission is queued for it is enough.
//! Once the Matter socket's four queue slots fill, rs-matter's send waits forever while holding
//! the single transport TX buffer. The mDNS responder needs that same buffer, so the fan keeps
//! answering ARP, NDP and ICMP but never Matter or mDNS, and Apple Home shows "No Response"
//! until power is cut. Observed on 2026-11-13; see `docs/controls.md` > "Matter stack watchdog".
//!
//! Restarting the stack recreates the network stack, its sockets and queues, and frees both
//! buffers. It leaves the supervisor alone, so a running fan keeps its speed, which is the
//! network-loss row of the failure table. A reboot is used only after repeated restarts fail,
//! and only while the fan is already off.

use crate::state::FanState;
use crate::time::Millis;

/// How often the app samples the stack.
pub const SAMPLE_MS: u64 = 1_000;

/// How long a transport buffer may stay continuously unavailable while associated. A healthy
/// send or receive holds one for milliseconds, and MRP gives up on a peer in well under a
/// minute, so 90 s of once-a-second samples that all find the buffer taken is not traffic.
pub const STUCK_LIMIT_MS: u64 = 90_000;

/// How long a commissioned device may stay off Wi-Fi before the stack is restarted. The
/// pinned connection manager retries forever, but its controller lock is held across an ESP
/// `connect` that can fail to return, which would leave the station disconnected for good.
pub const OFFLINE_LIMIT_MS: u64 = 600_000;

/// A run that lasted this long worked; the next failure is a fresh one. Longer than the
/// offline limit, so an AP outage that keeps tripping it still counts as unproductive.
pub const PRODUCTIVE_RUN_MS: u64 = 900_000;

/// Consecutive unproductive runs before a reboot is considered.
pub const RESTARTS_BEFORE_REBOOT: u32 = 3;

/// Delay before each consecutive unproductive restart. The radio is down during the delay,
/// so it stays short: long enough not to spin on a failure that recurs at once, short enough
/// that an AP returning mid-delay costs little.
const RESTART_DELAYS_MS: [u64; 2] = [5_000, 30_000];

/// One sample of the stack's observable health.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Sample {
    /// The transport TX buffer could be taken without waiting.
    pub tx_free: bool,
    /// The transport RX buffer could be taken without waiting.
    pub rx_free: bool,
    /// The Wi-Fi station is associated.
    pub wifi_connected: bool,
    /// At least one fabric is stored, so the device is expected to be on Wi-Fi.
    pub commissioned: bool,
}

/// Why the stack must be restarted.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Wedge {
    TxStuck,
    RxStuck,
    Offline,
}

impl Wedge {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::TxStuck => "transport TX buffer held for 90 s",
            Self::RxStuck => "transport RX buffer held for 90 s",
            Self::Offline => "commissioned but off Wi-Fi for 10 min",
        }
    }
}

/// Tracks one run of the stack. Create a new one each time the stack starts.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Watch {
    tx_free_at: Millis,
    rx_free_at: Millis,
    online_at: Millis,
}

impl Watch {
    pub const fn new(now: Millis) -> Self {
        Self {
            tx_free_at: now,
            rx_free_at: now,
            online_at: now,
        }
    }

    /// Record a sample; returns the reason to restart once one applies.
    pub fn observe(&mut self, now: Millis, sample: Sample) -> Option<Wedge> {
        // Off Wi-Fi, every queued send waits on discovery and the buffers fill for a reason a
        // restart cannot fix; the offline limit governs that case instead.
        if sample.tx_free || !sample.wifi_connected {
            self.tx_free_at = now;
        }
        if sample.rx_free || !sample.wifi_connected {
            self.rx_free_at = now;
        }
        // An unprovisioned device has no network to join; waiting for commissioning is not
        // an outage.
        if sample.wifi_connected || !sample.commissioned {
            self.online_at = now;
        }

        if now.since(self.tx_free_at) >= STUCK_LIMIT_MS {
            Some(Wedge::TxStuck)
        } else if now.since(self.rx_free_at) >= STUCK_LIMIT_MS {
            Some(Wedge::RxStuck)
        } else if now.since(self.online_at) >= OFFLINE_LIMIT_MS {
            Some(Wedge::Offline)
        } else {
            None
        }
    }
}

/// What to do once the stack has stopped, whether it wedged or returned on its own.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Recovery {
    Restart {
        delay_ms: u64,
    },
    /// Reset the ESP through the OTA module's bounded stand-down.
    Reboot,
}

/// The supervisor and OTA state when the stack stopped.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Context {
    /// How long the run that just stopped lasted.
    pub run_ms: u64,
    pub state: FanState,
    pub on: bool,
    /// An OTA upload was in progress or staged.
    pub update_active: bool,
}

/// Counts consecutive runs that did not stay up.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct Restarts {
    unproductive: u32,
}

impl Restarts {
    pub const fn new() -> Self {
        Self { unproductive: 0 }
    }

    /// Decide what follows a stopped run.
    ///
    /// An upload in progress already holds the fan off and cannot resume on a new stack, and
    /// the pinned esp-lan-ota never times it out, so that case reboots. Otherwise a reboot is
    /// chosen only after repeated short runs and only when the fan is idle with no On intent:
    /// a fault is left in place for a person to see, and a running fan keeps running, because
    /// a reset always lands in off.
    pub fn after_stop(&mut self, context: Context) -> Recovery {
        if context.update_active {
            return Recovery::Reboot;
        }
        if context.run_ms >= PRODUCTIVE_RUN_MS {
            self.unproductive = 0;
        }
        self.unproductive = self.unproductive.saturating_add(1);

        if self.unproductive > RESTARTS_BEFORE_REBOOT
            && context.state == FanState::IdleOff
            && !context.on
        {
            return Recovery::Reboot;
        }
        let step = (self.unproductive as usize - 1).min(RESTART_DELAYS_MS.len() - 1);
        Recovery::Restart {
            delay_ms: RESTART_DELAYS_MS[step],
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const HEALTHY: Sample = Sample {
        tx_free: true,
        rx_free: true,
        wifi_connected: true,
        commissioned: true,
    };

    const SHORT_RUN: Context = Context {
        run_ms: STUCK_LIMIT_MS,
        state: FanState::IdleOff,
        on: false,
        update_active: false,
    };

    fn run(watch: &mut Watch, from_ms: u64, to_ms: u64, sample: Sample) -> Option<(u64, Wedge)> {
        let mut t = from_ms;
        while t <= to_ms {
            if let Some(wedge) = watch.observe(Millis(t), sample) {
                return Some((t, wedge));
            }
            t += SAMPLE_MS;
        }
        None
    }

    #[test]
    fn a_healthy_stack_is_never_restarted() {
        let mut watch = Watch::new(Millis::ZERO);
        assert_eq!(run(&mut watch, 0, 24 * 3_600_000, HEALTHY), None);
    }

    #[test]
    fn a_held_tx_buffer_restarts_after_the_limit() {
        let mut watch = Watch::new(Millis::ZERO);
        let stuck = Sample {
            tx_free: false,
            // The responder waits for TX while holding RX, so RX goes too; TX is the cause.
            rx_free: false,
            ..HEALTHY
        };
        assert_eq!(run(&mut watch, 0, 60_000, HEALTHY), None);
        assert_eq!(
            run(&mut watch, 61_000, 400_000, stuck),
            Some((60_000 + STUCK_LIMIT_MS, Wedge::TxStuck))
        );
    }

    #[test]
    fn a_held_rx_buffer_alone_also_restarts() {
        let mut watch = Watch::new(Millis::ZERO);
        let stuck = Sample {
            rx_free: false,
            ..HEALTHY
        };
        assert_eq!(
            run(&mut watch, 0, 400_000, stuck),
            Some((STUCK_LIMIT_MS, Wedge::RxStuck))
        );
    }

    #[test]
    fn a_buffer_free_at_any_sample_is_not_stuck() {
        let mut watch = Watch::new(Millis::ZERO);
        // Busy at every sample but one a minute: traffic, not a wedge.
        for t in (0..3_600_000).step_by(SAMPLE_MS as usize) {
            let sample = Sample {
                tx_free: t % 60_000 == 0,
                rx_free: t % 60_000 == 30_000,
                ..HEALTHY
            };
            assert_eq!(watch.observe(Millis(t), sample), None, "t={t}");
        }
    }

    #[test]
    fn buffers_held_while_off_wifi_wait_for_the_offline_limit() {
        let mut watch = Watch::new(Millis::ZERO);
        let outage = Sample {
            tx_free: false,
            rx_free: false,
            wifi_connected: false,
            commissioned: true,
        };
        assert_eq!(
            run(&mut watch, 0, 2 * OFFLINE_LIMIT_MS, outage),
            Some((OFFLINE_LIMIT_MS, Wedge::Offline))
        );

        // Back on Wi-Fi with the buffers still held: the stuck clock starts at reassociation.
        let mut watch = Watch::new(Millis::ZERO);
        assert_eq!(run(&mut watch, 0, 300_000, outage), None);
        let stuck = Sample {
            wifi_connected: true,
            ..outage
        };
        assert_eq!(
            run(&mut watch, 301_000, 600_000, stuck),
            Some((300_000 + STUCK_LIMIT_MS, Wedge::TxStuck))
        );
    }

    #[test]
    fn a_commissioned_device_off_wifi_restarts_after_ten_minutes() {
        let mut watch = Watch::new(Millis::ZERO);
        let offline = Sample {
            wifi_connected: false,
            ..HEALTHY
        };
        assert_eq!(
            run(&mut watch, 0, 2 * OFFLINE_LIMIT_MS, offline),
            Some((OFFLINE_LIMIT_MS, Wedge::Offline))
        );
    }

    #[test]
    fn brief_wifi_blips_do_not_restart() {
        let mut watch = Watch::new(Millis::ZERO);
        for t in (0..3_600_000).step_by(SAMPLE_MS as usize) {
            // Down for five minutes out of every six.
            let sample = Sample {
                wifi_connected: t % 360_000 >= 300_000,
                ..HEALTHY
            };
            assert_eq!(watch.observe(Millis(t), sample), None, "t={t}");
        }
    }

    #[test]
    fn an_unprovisioned_device_may_stay_off_wifi() {
        let mut watch = Watch::new(Millis::ZERO);
        let waiting = Sample {
            wifi_connected: false,
            commissioned: false,
            ..HEALTHY
        };
        assert_eq!(run(&mut watch, 0, 24 * 3_600_000, waiting), None);
    }

    #[test]
    fn restart_delays_stay_short() {
        let mut restarts = Restarts::new();
        let running = Context {
            state: FanState::Running,
            on: true,
            ..SHORT_RUN
        };
        let delays: [_; 5] = core::array::from_fn(|_| match restarts.after_stop(running) {
            Recovery::Restart { delay_ms } => delay_ms,
            Recovery::Reboot => panic!("a running fan must never be rebooted"),
        });
        assert_eq!(delays, [5_000, 30_000, 30_000, 30_000, 30_000]);
    }

    #[test]
    fn a_long_run_starts_the_count_over() {
        let mut restarts = Restarts::new();
        for _ in 0..RESTARTS_BEFORE_REBOOT {
            restarts.after_stop(SHORT_RUN);
        }
        let long = Context {
            run_ms: PRODUCTIVE_RUN_MS,
            ..SHORT_RUN
        };
        assert_eq!(
            restarts.after_stop(long),
            Recovery::Restart { delay_ms: 5_000 }
        );
    }

    #[test]
    fn an_ap_outage_counts_as_unproductive() {
        // Each run ends at the offline limit, which is shorter than a productive run.
        const _: () = assert!(OFFLINE_LIMIT_MS < PRODUCTIVE_RUN_MS);
        let mut restarts = Restarts::new();
        let outage = Context {
            run_ms: OFFLINE_LIMIT_MS,
            ..SHORT_RUN
        };
        for _ in 0..RESTARTS_BEFORE_REBOOT {
            assert!(matches!(
                restarts.after_stop(outage),
                Recovery::Restart { .. }
            ));
        }
        assert_eq!(restarts.after_stop(outage), Recovery::Reboot);
    }

    #[test]
    fn repeated_failures_reboot_only_an_idle_fan() {
        for (state, on) in [
            (FanState::Running, true),
            (FanState::Starting, true),
            (FanState::Stopping, false),
            (FanState::Reversing, true),
            (FanState::Mpet, false),
            (FanState::Fault, false),
            (FanState::SafeBoot, false),
            (FanState::IdleOff, true),
        ] {
            let mut restarts = Restarts::new();
            let context = Context {
                state,
                on,
                ..SHORT_RUN
            };
            for _ in 0..10 {
                assert!(
                    matches!(restarts.after_stop(context), Recovery::Restart { .. }),
                    "{state:?} on={on}"
                );
            }
        }

        let mut restarts = Restarts::new();
        for _ in 0..RESTARTS_BEFORE_REBOOT {
            assert!(matches!(
                restarts.after_stop(SHORT_RUN),
                Recovery::Restart { .. }
            ));
        }
        assert_eq!(restarts.after_stop(SHORT_RUN), Recovery::Reboot);
    }

    #[test]
    fn an_interrupted_upload_reboots_at_once() {
        let mut restarts = Restarts::new();
        let upload = Context {
            run_ms: PRODUCTIVE_RUN_MS,
            state: FanState::Stopping,
            on: false,
            update_active: true,
        };
        assert_eq!(restarts.after_stop(upload), Recovery::Reboot);
    }
}
