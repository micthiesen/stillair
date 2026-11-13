# Motor-control contract

An implementation contract, not firmware. Application code lives in
[`firmware/`](../firmware/) (Rust, `no_std`, ESP32-C6); this doc defines what it must do.

This document describes the installed V1 hardware unless a section says otherwise. PCB-01 V2 keeps
the behavioral contract but changes the supervisor to `ESP32-C6-WROOM-1-N8`, moves MCF ALARM from
GPIO14 to GPIO10, removes the external-NTC path, reuses GPIO6/GPIO11 for a dedicated
`TMP1075DGKR` chamber-sensor bus at I2C address `0x48`, and uses the native USB-C service interface
specified in
[`pcb-01-v2.md`](pcb-01-v2.md). Do not apply the V1 physical pin or service instructions to V2.

## Selected V1 hardware

- Motor: CubeMars GL100 KV10, 24 V, 20 pole pairs.
- Controller: custom 78 × 58 mm V1 board around MCF8316DVRGFR (no TI evaluation module;
  swapped from the ULV variant 2026-07; see [electrical.md](electrical.md) SCH-03).
- Supervisor: ESP32-C6-MINI-1-H4 (same 4 MB capacity and footprint as N4, but −40 to 105 °C
  instead of −40 to 85 °C).
- Supply: Mean Well GST60A24-P1J, 24 V / 2.5 A / 60 W.
- Independent overspeed: one-pulse rotor Hall tach, LM2907, TLV1701 comparator, hardware
  permission latch (see [electrical.md](electrical.md)).

## Measured-data gate

CubeMars publishes 2.650 Ω line resistance, 2.350 mH line inductance, 1.030 N·m/A torque
constant, 102.4 V/krpm BEMF, and 20 pole pairs. For a star connection, begin with 1.325 Ω and
1.175 mH phase-neutral. CubeMars does not state the amplitude/phase convention needed to
translate its BEMF number into TI's phase-neutral peak convention. Synchronized unloaded
camera/estimator trials selected 210 mV/electrical-Hz (`0xC0`) for the volatile bench image;
it remains a commissioning fit, not a substitute for the loaded measurement.

Enter R/L/Ke manually as the primary values (nonzero MOTOR_RES/MOTOR_IND/MOTOR_BEMF_CONST
disables the corresponding MPET steps), and use MPET only as a cross-check **with the blades
mounted** — MPET's known failure modes (garbage Ke, missing Kp/Ki) occur on unloaded motors,
and the rotor is our load. Independently scope line-to-line BEMF while manually spinning.
Measured values replace the provisional registers before final EEPROM release.

### Commissioning interface and build policy

Use the normal safety firmware for both bare-motor and ceiling-mounted loaded work. The host
`stillair` CLI is the commissioning harness: it keeps multi-step scripts in one session,
streams telemetry, checks and captures the configuration, and returns nonzero on a failed
step. A separate permissive firmware build would create a second safety behavior to validate
and is not the default plan.

The CLI exposes MPET as the bounded `mpet run` host operation. It starts only from
`IdleOff`, keeps the SPEED command at zero, arms through the normal permission latch, waits
for the MCF's four completion flags, prints the raw result registers, clears `MPET_CMD`, and
revokes permission. A fault takes the same revoke-and-abort path. Results remain in shadow;
MPET never commits EEPROM automatically. A 130-second device-side timeout also aborts and
faults if the host disappears. Run
`firmware/scripts/02-mpet-and-capture.txt` only with the loaded rotor. MPET remains a
cross-check; independent R/L/manual-spin BEMF measurements remain primary.

During ceiling commissioning, use PCB-01 J6 and a quality long USB cable to keep the laptop
and operator outside the rotor sweep; use an active extension if the passive link is
unreliable. USB supplies communication only because J6 VBUS does not power the board. Route
and strain-relieve the cable outside all moving geometry, and keep the physical low-voltage
cutoff reachable without entering the sweep.

The application exposes the `stillair` line protocol and bounded writer through the ESP32-C6 native
USB Serial/JTAG peripheral. GPIO12 is USB D- and GPIO13 is USB D+; GPIO16/GPIO17 remain unused, and
firmware must not remap or disable the USB peripheral or burn `DIS_USB_SERIAL_JTAG`. USB VBUS does
not power the target, so normal board power is required before enumeration.

V2 recovery is deliberately manual and adapter-free: hold BOOT, tap RESET, release BOOT, then flash
through J4. Tap RESET or power-cycle after flashing. The runner must not depend on FTDI VID/PID,
RTS/DTR, UART0, or a signal harness. Physical qualification must prove both normal application
enumeration and ROM-loader enumeration with two known-good data cables before autonomous hardware
use.

The first assembled V2 was bench-flashed on 2026-09-27 with the normal release firmware and the
existing loaded `IMAGE`, saved through `config apply` for interim installed use. Michael explicitly
chose bench communication/configuration checks followed by installation, with no additional
intermediate motor tests; final tuning remains later work. The [bench receipt](../testing/pcb-01-v2-bench-2026-09-27.md)
records the measured input, flash, EEPROM readback, and precise untested scope. `config=verified`
means the stored register image matches; it does not promote V2's open physical qualification rows.
Do not substitute `config stage`: that is the unloaded volatile image and disappears on power loss.

For the working macOS build, put rustup's shims first with `export PATH="$HOME/.cargo/bin:$PATH"`
before `cargo build --locked` in `firmware/app`. This is the dev profile used by the successful V1
bench workflow. Both release and dev profiles joined Wi-Fi but failed to complete V2 pairing;
the dev retry had excellent -48 dBm signal. No profile-specific defect is established.
Homebrew Rust can shadow rustup and
report a missing RISC-V `core` even when `rustup target list --installed` includes the target.
The bench flash succeeded with `espflash flash --port /dev/cu.usbmodem2101 --non-interactive
--before usb-reset --after hard-reset <release-ELF>`. The ESP32-C6 does not support espflash's
`--after watchdog-reset`; that option can fail after the flash write has already completed.

`stillair --port <device> wifi` reports the associated radio's current RSSI, a plain-language
quality band, the weakest RSSI sampled since boot, sampling failures, observed disconnect
transitions, and the last successful sample time. The application samples every 10 seconds on
the thread-mode executor, below all motor-control work, and logs only connection or quality-band
changes. The command is intentionally available only over the physical USB console: the firmware
does not add an unauthenticated LAN listener. It also omits SSID, credentials, and nearby-network
scans so saved commissioning logs do not disclose them. Interpret the bands as excellent at
−55 dBm or better, good through −67 dBm, usable through −75 dBm, and weak below −75 dBm; retain
the raw dBm number when comparing enclosure or antenna changes. Before the vendor RSSI call,
the sampler checks `esp_wifi_get_mode` for initialized STA/APSTA mode, matching the pinned
driver's safe wrapper. An unguarded RSSI call during BLE-only commissioning was observed to
panic with a load access fault; it does not safely report "not initialized."

**Headroom check during tuning**: at 170 RPM the BEMF is roughly 17 V against the 24 V bus —
the tightest margin in the system with flux weakening disabled. A 20% error in the Ke
convention (phase vs line) erases it, so pin the convention down against measured BEMF
before releasing the top speed.

**Low-speed feasibility (researched 2026-07)**: 35 RPM is 11.7 electrical Hz, and this
motor's ~300 mV/electrical-Hz BEMF constant is 7–70× the MCF's entire handoff-threshold menu
— closed-loop stability at the target minimum is comfortably in range (TI's "not ideal"
territory starts around two orders of magnitude less signal). Expect the tuning effort to go
into startup smoothness instead. The unloaded bench image uses double align because it does
not depend on rotor saliency; one or two visible positioning ticks are normal. The final
loaded startup method remains an observed tuning decision. App notes: SLLA665 (handoff),
SLLU335 (gradual-startup recipes).

## Initial MCF8316D configuration

This is the eventual loaded/release envelope. The volatile stage below deliberately uses
0.5 A open loop, a brief 0.25 A closed-loop acquisition ceiling until Hall confirms roughly
10 RPM, 0.125 A while closed loop settles, and 0.25 A after stable tracking on the restrained
unloaded bench.

- Provisional `MOTOR_RES`: `0xB1` (1.35 Ω; measured value wins).
- Provisional `MOTOR_IND`: `0xAE` (1.20 mH; measured value wins).
- Unloaded `MOTOR_BEMF_CONST`: `0xC0` (210 mV/electrical-Hz; loaded measurement wins).
- Pole pairs: 20.
- Unloaded PWM frequency: 25 kHz. Matched-speed camera audio showed the former 3.36 kHz
  electrical whine at the room floor at both 160 and 170 RPM. It was 11.7/4.7 dB quieter
  than 40 kHz at those speeds and avoids the stronger 1.36 kHz tone observed at 20 kHz.
- Continuous space-vector PWM with dead-time compensation enabled. TI identifies
  uncompensated dead-time current distortion as a direct acoustic-noise source; the D silicon
  applies compensation through this motor's entire 11.7–56.7 electrical-Hz operating range.
- Open-loop current limit: 1.5 A (`0x4`). Closed-loop current limit: 1.5 A (`0x4`).
- Lock-detection current limits: 2.0 A (`0x5`), latched Hi-Z response, no automatic retry.
- Bus power limiting enabled, initial maximum 50 W (`0x400`).
- Stored maximum speed: 180 mechanical RPM = 60 electrical Hz = decimal 360 (`0x0168`) using
  TI's `electrical Hz = MAX_SPEED / 6` scaling. Verify against the exact silicon revision.
- Maximum VM: 28 V, latched. Minimum VM: 18 V, automatic recovery.
- Disable flux weakening and overmodulation.
- Enable AVS. Coast for normal stops; avoid deliberate regeneration into the desktop supply.
  (With AVS on, deceleration rate is governed by AVS rather than CL_DEC — fine for a fan.)
- Acceleration/deceleration: 3 mechanical RPM/s. The initial 1.5 RPM/s ceiling-loaded
  Apple Home sweep was electrically correct but looked stuck during a large descent.
- Configure standby mode (DEV_MODE = 0b), not sleep: the SPEED pin doubles as WAKE, and in
  sleep mode an idle-low SPEED pin kills I²C after SLEEP_ENTRY_TIME.
  Safe boot first probes the expected target at zero SPEED, so a controller already in standby
  receives no wake command. If that read fails, recovery uses the firmware's
  `MCF_WAKE_HOLD_MS` interval, clears only DEV_MODE in the volatile shadow, verifies the bit,
  returns SPEED to zero, and clears the expected wake-under-DRVOFF start diagnostic. MCU_CLEAR_N
  is held low throughout, so this remains safe across an ESP-only reset where the external
  permission latch may retain its prior state. Recovery does not commit EEPROM; the reviewed
  golden image must still store DEV_MODE = 0b. The watchdog heartbeat starts in a boot-inhibit
  mode before the I2C address probe, because an already-configured MCF watchdog is live after
  wake; MCU_CLEAR_N remains low until SPEED is zero. Once the control task starts, heartbeat
  service again requires observed control-loop progress.
- On V1, drive the MCF I2C bus through the dedicated GPIO0/1 software transport. Ordinary bits run
  near 100 kHz, followed by an explicit `MCF_I2C_INTERBYTE_US` (110 us) SCL-low hold after
  every byte ACK or NACK. TI requires at least 100 us between bytes, which the ESP hardware
  packet engine cannot insert. Slowing that engine to 5 kHz and 2.5 kHz still produced
  intermittent NACKs on the real board because a slow bit period is not the specified pause.
  The transport permits the MCF's documented clock stretching up to its 4.66 ms internal
  timeout. Protocol CRC and nine-clock bus recovery remain enabled.
  V2 retains GPIO0/1 as a dedicated MCF bus with all of those framing, timing, stretching, CRC, and
  recovery semantics. Its TMP1075 uses a separate standard-I2C bus on GPIO6/GPIO11, so sensor
  failures and address `0x48` cannot enter MCF traffic or fault accounting. The exact V2 transaction
  and telemetry contract is in [pcb-01-v2.md](pcb-01-v2.md#firmware-feasibility-contract).
- Set every configurable fault mode to latched Hi-Z (0h) and OCP_MODE to latched —
  **except `EXT_WDT_FAULT_MODE`, whose encoding is inverted: 1b = latched Hi-Z** (0b is
  report-only). The only non-latchable paths are IPD start-attempt retry (electrical.md)
  and FET thermal shutdown, which auto-recovers by silicon design (see the failure table).
- Hardware lock-current detection remains a latched 2.0 A cutoff with a 2 µs deglitch. The
  initial no-deglitch seed falsely tripped on the first switching edge before visible motor
  movement; 2 µs is TI's normal tuning value and does not change the current threshold.
- **Speed input** (added 2026-07 review — previously unconfigured): `SPEED_MODE` = 01b (PWM
  duty on the SPEED pin) and `SPEED_RANGE_SEL` = 0h (325 Hz–100 kHz band). Carrier: 1 kHz,
  moved from the initially planned 200 Hz low band after live commissioning proved the MCF
  reported zero duty despite a verified 0.63 V average waveform at its SPEED pin. The
  loaded-qualified command path therefore holds the physical pin at zero and writes the
  same normalized ramp through volatile `ALGO_DEBUG1.OVERRIDE` + `DIGITAL_SPEED_CTRL`.
  The MCF task checks the 20 Hz firmware ramp at each 50 ms service slice and performs I²C
  only when the word changes. Stop/fault revokes the hardware permission latch first and
  then commands digital zero. `provisional`, `tuning`, and `verified` verdicts use this path;
  non-runnable verdicts clear the override. Duty → speed mapping remains
  duty × MAX_SPEED (35 RPM = 19.4%, 170 RPM = 94.4% of the 180 RPM ceiling).
- **External watchdog** (previously unconfigured — without these the EXT_WD path silently
  doesn't exist): `EXT_WDT_EN` = 1, input mode = pin, `EXT_WDT_CONFIG` = 1000 ms,
  `EXT_WDT_FAULT_MODE` = 1b.
- `ALARM_PIN_EN` = 1 (ALARM → GPIO14). Note this moves report-only faults to ALARM
  exclusively; actionable faults still assert nFAULT.
- `AUTO_RETRY_TIMES` = 0 means unlimited retries in silicon, not zero retries. It is inert
  while every applicable fault mode is configured as latched Hi-Z; do not select an automatic
  retry fault mode without also changing this field deliberately.
- **Startup and resync**: `MTR_STARTUP` selects exactly one method; there is no encoded IPD
  plus align fallback. The unloaded image uses double align for 750 ms at 1 A, then a
  0.5 A / 1 electrical-Hz/s open-loop ramp and manual handoff at 10% of `MAX_SPEED`
  (18 RPM nominal) with a 0.15 degree/ms theta ramp. `IQ_RAMP_EN` is disabled because live
  testing showed that it trapped later speed-reference changes. This sequence passed both
  directions and four complete start/stop repetitions. Select and qualify the final loaded
  startup method from observed starts; `DIR_CHANGE_MODE` remains a full stop sequence.
- `FG_DIV` = 1h (20 pulses/rev; see electrical.md).
- EEPROM discipline: write only with the motor stopped and the device idle/faulted, VM ≥ 6 V
  throughout, then write `0x8A500000` to `ALGO_CTRL1`, wait at least 750 ms, and poll until
  that register self-clears. Firmware commits one changed shadow block once, then verifies
  the entire image by read-back. Endurance is 20k cycles, so never write on a
  power-up path; an interrupted write is caught by CRC at next boot and EEP_FAULT_MODE = 0b
  holds Hi-Z. The register map is D-generation-specific — never reuse A1/C dumps.

### Volatile first-spin stage

A factory-reset MCF is not runnable. On the first connected-motor attempt, a 35 RPM command
with zero R/L/Ke and speed PI fields automatically entered the MCF's implicit MPET sequence,
moved the rotor a few degrees, and ended with `MPET_BEMF_FAULT` (`0x81000000`). That was not
normal startup. Firmware now holds `config=unverified` in `SafeBoot` and rejects run, percent,
Matter-on, and MPET commands until configuration is staged or verified.

`config stage` currently writes the frozen `UNLOADED_IMAGE` through the `PROVISIONAL_IMAGE`
alias to volatile shadow registers, verifies every claimed bit by read-back, reports
`config=provisional`, and never issues the EEPROM commit command. A power cycle erases it. The
selected unloaded image uses `0xB1` R, `0xAE` L, `0xC0` Ke, the
double-align/handoff sequence above, Kp 0.008, Ki 0.0016, 25 kHz PWM, 3 mechanical RPM/s,
AVS, the nominal 180 RPM ceiling, and the documented fault/watchdog/alarm/input settings.
Closed-loop acquisition starts at 0.25 A so the sensorless observer can capture. Once Hall
confirms roughly 10 RPM, firmware changes only `FAULT_CONFIG1.ILIMIT` to the 0.125 A settling
ceiling and verifies read-back. After at least 35 RPM tracks within 5 RPM for two seconds, it
restores the 0.25 A running ceiling and verifies again. Stop, disarm, fault, or configuration
loss returns to the 0.25 A acquisition ceiling before another arm.
The abnormal-speed lock is disabled because it falsely tripped during valid acquisition;
abnormal-BEMF and no-motor locks remain enabled and latched. Full data and rejected candidates
are in [`unloaded-tuning-2026-08-20.md`](../testing/unloaded-tuning-2026-08-20.md). These remain
unloaded values, not loaded tuning.
The loaded 2026-08-21 candidate preserves these tuning values in a separate full `IMAGE` while
`UNLOADED_IMAGE` remains the immutable qualified A/B baseline. `PROVISIONAL_IMAGE` still aliases
the unloaded image for recovery work. Normal operation now verifies `IMAGE` directly from EEPROM
after every motor-power cycle and does not stage volatile values.

### Volatile loaded tuning candidates

`config tune <candidate>` is the only runnable loaded-candidate mutation path. It first restores
and verifies the complete `LOADED_IMAGE` in volatile shadow, then changes one named field whose
datasheet layout is already encoded and tested. A second full read verifies the selected field and
every preserved golden bit. Success reports `config=tuning`; this verdict permits operation but is
distinct from both the unloaded `provisional` image and the persistent `verified` image. It never
issues the EEPROM command, and a power cycle restores the stored golden image.

The initial allowlist is `pwm-20khz`, `pwm-25khz`, `pwm-30khz`, `pwm-40khz`, `pwm-50khz`,
`pwm-60khz`, `deadtime-off`, `deadtime-on`, `slew-125v-us`, and `slew-200v-us`. These candidates
touch only `CLOSED_LOOP1.PWM_FREQ_OUT`, `CLOSED_LOOP1.DEADTIME_COMP_EN`, or
`GD_CONFIG1.SLEW_RATE`; they cannot alter the speed ceiling, current and lock limits, startup,
motor model, watchdog, fault modes, or board-interface fields. Loaded tuning deliberately has its
own verdict so it does not activate the unloaded-only dynamic ILIMIT profile and accidentally turn
a one-field experiment into a two-variable comparison. The 200 ms sentinel checks both the
candidate field and the loaded-image speed/PI word, revoking operation if shadow reloads or the
candidate disappears.

## Electrical control contract

- Runtime commands: PWM speed (GPIO2), DIR (GPIO3), ARM_PULSE (GPIO18), and open-drain
  MCU_CLEAR_N (GPIO15). Firmware never drives DRVOFF directly.
- Feedback: FG (GPIO20), HALL_TACH sense (GPIO7), nFAULT (GPIO21), ALARM (GPIO14), 3.3 V
  PGOOD (GPIO22), watchdog WDO diagnostic (GPIO23), and optional temperature (GPIO6).
- Configuration and diagnostics: I²C to the MCF8316D (24-bit control-word protocol;
  bus-scan the target address at first bring-up).
- Convert FG using 20 pole pairs and FG_DIV = 1h (20 pulses/rev). Cross-check reported FG
  against the independent PCB-02 Hall channel during motor-driven commissioning. No separate
  optical tachometer is assumed.
- The MCF commutates phases and limits current. The ESP32 never commutates phases.
- `nFAULT` is diagnostic, not an asynchronous clear input to the external permission latch.
  Configure MCF lock/fault responses to latched Hi-Z.
- `CLR_FLT` may be issued **only** in response to a fresh user command — never
  automatically (DRV-08 tests this).
- TI specifies DRVOFF should remain high for at least 10 seconds for safe operation
  (datasheet §7.5.1; verified verbatim). Enforce this after power-up and every
  permission-clearing event before re-arming.
- **Stopped criterion** (previously undefined): "verified stopped" = no FG edge for 5 s AND
  no Hall edge for 5 s after commanding zero. Constants live in firmware `config.rs`.

## Firmware safety architecture (2026-07 review — these rules are load-bearing; the
hardware guarantees silently depend on them)

- The 2 Hz watchdog heartbeat is **bit-banged from a supervisory task that attests
  control-loop liveness before each toggle** — never generated by a free-running hardware
  peripheral (LEDC/timer), which would keep feeding both watchdogs through a CPU hang.
- ARM_PULSE is a deliberate software-sequenced pulse (idle low, drive high ≥10 µs, return
  low) — never peripheral-driven. After a WDO pulse ends, any stray rising edge would
  re-arm the latch.
- Motor control + heartbeat run on a priority-3 interrupt executor and MCF status/speed service
  runs on a separate priority-2 interrupt executor, both above thread-mode Matter/Wi-Fi work.
  This ordering was loaded-tested after a shared-thread implementation allowed network work to
  starve MCF reads into a false `BusUnreachable`. A hung network stack must degrade to the
  network-loss row (fan keeps its speed), and only a hung control task produces the watchdog row.
- Boot never restores a running state: regardless of persisted Matter attributes, power-on
  is always IdleOff with speed zero (no StartUpOnOff semantics).
- **Permission lifecycle** (decided 2026-07; the dossier left it ambiguous): a normal stop
  *does* revoke permission via MCU_CLEAR_N, so every restart re-arms and pays the 10 s
  DRVOFF hold. This is a deliberate safety-over-UX choice — restarting the fan from Apple
  Home takes up to ~10 s. Reversal inherits the same sequence. If the UX proves
  unacceptable, changing it is a design decision for decisions.md, not an implementation
  shortcut.
- **Percent → RPM mapping** (previously undefined): PercentSetting 0 = Off; 1–100 maps
  linearly onto [released minimum, 170 RPM]; PercentCurrent mirrors the requested target so
  Apple Home's slider remains under the user's finger throughout a slow ramp; FanMode On
  without a percent write resumes the last non-zero setting. The released
  minimum is a config constant (it may rise after qualification), never hardcoded.
- **Hall/FG plausibility**: pre-arm asserts both channels quiet (consistent with stopped —
  it cannot detect sensor loss); the running check stops the fan if FG is nonzero while
  Hall stays quiet for N revolutions (N ≈ 5). This is the only backstop for the documented
  Hall-cable/magnet single-point failure.

## Derived firmware requirements (2026-07-27, from implementing the above)

Decisions the contract implied but did not state. Constants live in `firmware/core/src/config.rs`
and each is covered by a host test in `firmware/core/src/state.rs`.

- **Start supervision**: if the rotor produces no FG edge within `START_TIMEOUT_MS` (45 s) of
  the ramp beginning, the start failed — permission never took, the rotor is jammed, or the
  analog lock is latched — and the supervisor faults rather than commanding into a dead
  drive. The timeout must exceed the roughly 17 s needed for the 3 RPM/s ramp to reach the
  50 RPM released minimum. Not a TI requirement; without it a failed arm looks identical to
  a very slow start forever.
- **A windmilling rotor delays a start, it does not race it.** The pre-arm quiet rule and the
  ISD/resync windmill-restart configuration read as being in tension; they are not. Firmware
  waits for both channels to go quiet before arming, so a coasting rotor simply postpones the
  start; ISD/resync covers the residual case where the rotor is still creeping below tach
  resolution when the MCF is enabled. If the rotor never goes quiet within
  `START_QUIET_TIMEOUT_MS` (120 s), that is a service condition, not a wait.
- **Resuming mid-stop does not re-arm.** Turning the fan back on while it is ramping down is
  a speed change, not a restart: permission has not been revoked yet, so the supervisor
  returns to Running without the 10 s cost. A *reversal* is explicitly excluded — it must
  reach a verified stop, because its whole purpose is to flip DIR from standstill.
- **Speed resolution**: the speed reference is represented as the raw 11-bit value, not as whole
  percent. Percent steps are about 1.2 RPM across the released 50--170 RPM range, too coarse to
  tune. Duty is also clamped one below full scale, since an 11-bit register holds 0..=2047
  and writing 2048 would wrap to zero (the fan stopping at maximum command).
- **The watchdog heartbeat is conditional, not merely bit-banged.** The control loop
  increments a beat counter on every completed poll and the heartbeat task refuses to toggle
  unless it advanced. A bit-banged-but-unconditional toggle would still feed the watchdog
  through a hung control loop, which is the exact failure the watchdog exists to catch. This
  gating lives in the app crate (`firmware/app/src/main.rs`) and is therefore **not** covered
  by a host test — unlike every other item in this section, it is verified only by CTL-02.

### MCF8316D I²C wire format (verified 2026-07-27 against primary sources)

Derived from datasheet **SLLSFX9A** §7.6.2 (Tables 7-10 through 7-14) and app note
**SLLA662** §2. Encoded in `firmware/core/src/mcf8316.rs`, with tests reproducing TI's own
example packets byte for byte.

- Every transaction opens by *writing* a 24-bit control word, so the I²C direction bit in
  the first byte is always 0 — even for a register read, which then issues a repeated start.
- Control word: `OP_R/W` CW23 (read = 1, write = 0), `CRC_EN` CW22, `DLEN` CW21:20
  (00 = 16-bit, 01 = 32-bit, 10 = 64-bit), `MEM_SEC` CW19:16, `MEM_PAGE` CW15:12, `MEM_ADDR`
  CW11:0. All externally addressable memory (EEPROM and RAM) is `MEM_SEC` = `MEM_PAGE` = 0h;
  every other value is reserved.
- **Byte order is mixed and is the easiest thing here to get backwards**: the control word
  goes out most-significant byte first, the data bytes least-significant byte first.
- CRC-8, when enabled: CCITT polynomial 0x07, init 0xFF, MSB-first per byte. A write covers
  `{target,0} ‖ control word ‖ data`; a read also includes `{target,1}` before the data.
  Verification vector: input byte 0x12 → 0x8D.
- Registers the supervisor uses: `GATE_DRIVER_FAULT_STATUS` 0xE0, `CONTROLLER_FAULT_STATUS`
  0xE2, `ALGO_STATUS` 0xE4, `ALGO_CTRL1` 0xEA. All 32-bit.
- `CLR_FLT` is `ALGO_CTRL1` bit 29, written together with `CLR_FLT_RETRY_COUNT` bit 28 —
  value `0x30000000`. Both are write-only and self-clearing, so read-back proves nothing,
  and a latched fault can take **up to 200 ms** to clear (the 10 s safe-boot hold covers it).
- Allow at least 100 µs between bytes, and expect clock stretching (SLLA662 §3.1).
- Default target ID is 0x01, changeable only via EEPROM plus a power cycle. Recovery probes the
  current address, 0x01, and reserved 0x00 before sweeping the remaining legal range. A live
  shadow capture reported target zero while the part still answered at 0x01; committing that
  word moved it to 0x00 after reboot. The golden `DEVICE_CONFIG1` therefore normalizes the field
  explicitly to 0x01 rather than trusting the captured shadow value.
- Each raised SCL edge permits clock stretching through the MCF's documented 4.66 ms internal
  timeout. A line still held low after 5 ms fails the transfer. Recovery sends nine SCL pulses
  and STOP before a follow-up status read; sustained failures still become `BusUnreachable`
  and revoke permission.

### Stored-configuration verification (2026-07-27)

The last clause of the safe-boot step ("stored configuration verified") is enforced by
`firmware/core/src/mcf_config.rs`, and it is why `SafeBoot` is a state rather than a delay.

- **The image is a list of whole 32-bit register values, not named fields.** Bit-level field
  layouts for the configuration block are deliberately not encoded in firmware — a wrong bit
  position writes garbage into a motor controller, and the tables above are commissioning
  seeds rather than transcribed silicon. A golden image sidesteps the question: capture the
  whole EEPROM block off a device that has been tuned and qualified, commit those values, and
  read-back-verify them at every boot forever after. A `mask` field covers the in-between
  case, a field derived at the bench inside a register still being explored.
- **Verified at boot, never written at boot.** The EEPROM discipline above (motor stopped,
  device idle or faulted, 20k-cycle endurance) makes a power-up write path unacceptable, and
  whether a configuration write lands in a volatile shadow or burns an EEPROM cycle is a
  bench question, not an assumption. `config apply` therefore exists as a deliberate console
  operation, gated on the fan being stopped; boot only reads. It writes changed shadow
  registers, performs one explicit `ALGO_CTRL1` commit, waits the required 750 ms, polls for
  the self-clearing zero with a two-second bound, and only then verifies by read-back. A
  service interlock first forces and confirms a stopped supervisor state, then rejects or
  drains concurrent normal commands until the write finishes, so a stale telemetry snapshot
  cannot race a Matter start.
- **The device's own verdict outranks ours.** The check reads `CONTROLLER_FAULT_STATUS` first
  and fails on `EEPROM_ERR` / `EEPROM_WRITE_LOCK` / `EEPROM_READ_LOCK`. The MCF CRCs its
  EEPROM at boot; if that failed, no amount of read-back agreement from us redeems the block.
- **Six verdicts, not a boolean.** `pending` holds `SafeBoot` (with a
  `CONFIG_CHECK_GRACE_MS` timeout, because a supervisor parked in `SafeBoot` reporting
  nothing is indistinguishable from a board that will not boot); `failed` is a fault, before
  or after boot; `verified` proceeds. `unverified` means the device is healthy but has no
  recognized runnable image, so it remains in `SafeBoot` while inspection and configuration
  commands stay available. `provisional` means the reviewed first-spin image passed read-back
  in volatile shadow and permits bench operation. `tuning` means a named one-field loaded
  candidate passed golden-base and candidate read-back without an EEPROM commit. Every frame
  carries the verdict.
- **A configuration write invalidates the verdict.** Any successful `reg write` into
  `0x080..=0x0AE` re-runs the check automatically rather than leaving a stale `verified`
  standing. Raw writes change shadow only and deliberately do not spend an EEPROM cycle.
  Deliberately diverging from the golden image stops the fan, which is the point. Persistence
  happens only through the reviewed `config apply` path.
- **Capturing the image is a bench step, not a code change**:
  `stillair --port … config capture` prints a paste-ready table. The host knows how many
  registers to expect (it shares `reg::configuration()` with the firmware), so a dump cut
  short by a bus error fails rather than producing a silently partial image.
- **The loaded golden image was captured and committed 2026-08-21.** EEPROM recalculates each
  register's read-only parity bit during commit, so `IMAGE` contains the post-commit read-back
  values rather than stale parity bits from the volatile capture. A cold power cycle verified
  all 24 words at address 0x01 before permitting a loaded start.

### Matter cluster mapping (2026-07-27)

`firmware/core/src/matter.rs` holds the FanControl (cluster 514) mapping — `FanMode`,
`PercentSetting`, `AirflowDirection` — as plain host-tested Rust with **no rs-matter
dependency**, for the same reason the state machine is sans-I/O: it is the part that can be
wrong, and being wrong means the fan runs at a speed nobody asked for. The rs-matter handler
in `app/` is transport around it.

- The percentage arithmetic is `speed::percent_to_rpm`, not a second copy, so the Matter
  slider and the SPEED-pin duty cannot disagree about what "60%" means.
- `FanMode` On and Auto carry no speed and resume the last non-zero setting; Low/Medium/High
  are 33/66/100%, and the reported mode's bucket boundaries sit midway between them so a mode
  a controller writes reports back as itself.
- `pct <0-100>` on the console drives this same path, so a tuning script exercises the
  mapping Apple Home will use rather than only the RPM path that bypasses it.

### Matter implementation notes (2026-07-27, from building it)

The stack runs on the ESP32-C6 and commissions over BLE; `firmware/app/src/matter.rs` is the
endpoint, `firmware/core/src/matter.rs` the mapping it delegates every decision to.

- **rs-matter generates the FanControl cluster from the CSA's own normative IDL** (attribute
  IDs, enums, TLV, the `ClusterHandler` trait) but ships no *handler* for it, because a handler
  is device logic. So the hand-written handler the dossier planned was required — but only the
  logic, not the encoding, which is a far smaller and safer job than it sounded.
- **Advertised features are only what the fan is**: `AIRFLOW_DIRECTION` and nothing else.
  `MULTI_SPEED` would add a second, coarser speed axis fighting the percentage one; `ROCKING`
  and `WIND` are mechanisms this fan does not have; `STEP` is a stepped-remote idiom.
  Advertising a feature that cannot be honoured is how a controller ends up sending commands
  that silently do nothing.
- **Every reported attribute is derived from supervisor telemetry, never cached in the
  handler.** The first version kept a Matter-private copy of the requested state, on the
  reasoning that `PercentSetting` is the controller's rather than the fan's. That is true, but
  the controller is not its only source: the serial tuning console writes the same commands
  into the same channel, and a fault clears the request outright. A cache has no path back
  from either, so it would sit reporting "High" at a fan that faulted an hour ago, and
  re-reporting would only re-serve the stale value. Deriving makes the divergence
  unrepresentable. The derivation lives in `stillair-core` (`matter::reported`) so it is
  host-tested — the app crate has no tests, which is precisely how the cache slipped through.
- **`PercentSetting` and `PercentCurrent` both report what was asked for.** Apple Home renders
  `PercentCurrent` in its interactive slider; feeding the slow ramp's measured speed back into
  it makes the thumb walk away from a press-and-drag gesture. Physical FG and Hall speed remain
  available in telemetry and continue to drive supervision, but they do not overwrite the Home
  control. Direction likewise reports the *requested* value, because the applied one lags a
  reversal by the whole stop-verify-flip-restart sequence and a toggle that springs back for a
  minute reads as a device that ignored you. `Smart` (deprecated) is accepted as Auto.
- **Subscribers are refreshed from the handler's `run` hook**, which `rs-matter` drives for
  every handler in the chain, at a 2 s cadence, and it compares the whole reported snapshot.
  Matter writes notify immediately; the poll catches console-issued targets and supervisor
  faults, which change the report without passing through a Matter setter.
- **The bridge is non-blocking in both directions**: writes `try_send` into the same bounded
  channel the tuning console uses, reads come from the telemetry snapshot. A wedged Matter task
  cannot block the supervisor, and a wedged supervisor cannot block Matter — which is the
  network-loss row of the failure table holding by construction rather than by care.
- **Persistence is flash-backed** (`SeqMapKvBlobStore` into the first NVS partition, found by
  reading the partition table rather than by a hardcoded offset), so a power cut does not demand
  re-commissioning from Apple Home.
- **No Identify cluster.** The Fan device type nominally mandates it and a ceiling fan has
  nothing to flash; rs-matter's own examples omit it too. Revisit if a controller objects.
- **A Matter startup failure degrades to local control rather than panicking.** A panic takes
  the whole binary down, control loop included, and stops a fan that was running perfectly
  well — the opposite of the network-loss row. Losing Matter must lose only Matter.
- Test attestation credentials, so Apple Home shows "Uncertified Accessory" and adds it anyway.
- An unpaired boot opens the pinned stack's 15-minute commissioning window. If a bench board
  has been left powered longer before adding it, restart it to open a fresh window.
- The Matter product name and mDNS commissioning `DN` are both `Stillair`. These are static
  device details, separate from the controller-managed persisted node label. The pinned stack's
  BLE local name is internally fixed to `BT`, so the initial Apple Home discovery tile may still
  use a generic type; the advertised product information becomes available during commissioning.
- **Commission with the phone joined to a 2.4 GHz SSID.** Apple Home has no network picker: it
  hands the device whatever network the phone is on, and the C6 has no 5 GHz radio. Handing it
  a 5 GHz-only SSID fails with `NoAccessPointFound` / `NoNetworkInterface` and surfaces in the
  app only as "Pairing Failed" — the device log is the only place the real cause appears. The
  phone can return to 5 GHz afterwards; the fan keeps its own credentials.
- Apple writes `DefaultOTAProviders` (OTA Requestor, cluster 0x2A) during setup and is content
  with `UnsupportedCluster`, since rs-matter has no Matter OTA yet.
- Measured on the C6 with concurrent commissioning: Matter stack 78 KB, bump allocator 13.3 KB of 20 KB used,
  100 KB heap, 2.19 MB image (53% of the partition). `BUMP_SIZE` is the number to raise if the
  stack panics during initialisation.
- **Keep concurrent commissioning for Apple Home on the pinned stack.** A V2 comparison using
  sequential `stack.run()` failed immediately after AddNOC with `InvalidAction`. The pinned
  `WirelessNetCtl::Commissioning::scan()` explicitly returns that error; Apple's earlier attempts
  requested a scan at this stage. This is a strong source/log match, although command-path logging
  was not enabled. `run_coex()` and the 20,000-byte arena were restored. The later group-delivery
  investigation and successful Home retry are in the [bench receipt](../testing/pcb-01-v2-bench-2026-09-27.md).

### Building the Matter firmware (2026-07-27)

- **Our dependency versions already match rs-matter-embassy's own esp example exactly** —
  esp-hal ~1.1, esp-rtos 0.3, esp-radio 0.18, esp-alloc 0.10, esp-println 0.17,
  esp-backtrace 0.19, esp-bootloader-esp-idf 0.5, embassy-executor 0.10, embassy-time 0.5,
  embassy-sync 0.8. No version skew to fight; the cost is the `[patch.crates-io]` pin table
  (see AGENTS.md > "Firmware conventions"), which moves every esp-\* crate to an unreleased
  esp-hal git rev.
- Adopting that rev needed exactly one change in our own code: `usb_serial_jtag` moved under
  `esp_hal::usb`.
- **`esp-alloc`'s `compat` feature is mandatory**, not optional: esp-radio's BLE half is a C
  blob that will not link without C-compatible `malloc`/`free`. It is a default feature, so a
  `default-features = false` line silently removes it and the failure appears only at link.
- The examples' `.cargo/config.toml` sets `build-std`, which is nightly-only. It is **not
  required** — the whole tree builds on stable without it.
- rs-matter arrives via `rs-matter-stack` from crates.io, not as a git dependency of its own.
- The shape to copy from `light_wifi.rs`: a statically allocated `EmbassyWifiMatterStack`,
  `EspWifiDriver::new(WIFI, BT)`, `stack.run_coex(...)` with an `EmptyHandler.chain(EpClMatcher…)`
  per cluster plus a `DescHandler` per endpoint, and `TrngSource` feeding a reseeding CSPRNG.
- For commissioning packet diagnosis, build with `cargo build --locked --features matter-diagnostics`.
  This opts into DEBUG logs for `rs_matter::transport` and its built-in mDNS module: packet
  headers, peer addresses, exchanges, retries, and discovery queries/replies. It also reports the
  vendor station MAC against the expected eFuse MAC and the PHY calibration result once.
  Other modules retain INFO logging, TRACE remains disabled, and the
  dependency feature `debug-tlv-payload` must remain absent. The normal build has no extra logging.
- The V2 bench timeout coincided with missing inbound broadcast/multicast while unicast
  worked. A U7 Pro restart initially recovered several affected clients, but the next Home
  attempt reproduced the failure on Stillair while two other clients answered. Wi-Fi-only
  scratch images reproduced it without BLE or Matter, with and without a preceding scan,
  and with B/G-only protocols. The pinned normal driver already uses B/G/N, not AX.
  Enabling UniFi multicast enhancement on SyNet-2G, verified as live AP driver mode 5, was
  followed by passing automated checks and a successful Apple Home add confirmed by Michael.
  The normal 3,600-second group-key interval was restored after the accelerated checks.
  Home-paired discovery remained functional past the AP's one-hour interval; a subsequent
  board-only reset restored both Home fabrics, fresh ARP/NDP, and Home control. Final bench
  state was Off with no fault and the saved MCF configuration verified.
  Retain this network workaround; verify application at the AP driver rather than assuming a
  controller write has finished provisioning. The AP/C6 internal cause remains unproven.
  An mDNS advertisement or DHCP lease alone does not prove inbound
  discovery works. This build does not enable smoltcp's `auto-icmp-echo-reply`, so ping silence
  alone is also inconclusive. Use fresh ARP/NDP and directed mDNS evidence. See the
  [V2 bench receipt](../testing/pcb-01-v2-bench-2026-09-27.md) for repeatability results.

### OTA updates (2026-10-12, hardware verification pending)

Updates use [esp-lan-ota](https://github.com/micthiesen/esp-lan-ota) at the revision pinned in
`firmware/app/Cargo.toml`. The image arrives as Administer-privileged Matter commands to the
manufacturer cluster `0xFFF1_FC70` on the fan endpoint (1), over the running stack: no new
socket, about 400 bytes of static state. Pinned rev: `5e214ee`. `esp-storage` now enables its `critical-section`
feature (its default, previously switched off), so every flash erase/write runs with
interrupts masked rather than letting a flash-resident interrupt handler fault mid-erase.

**Layout.** `firmware/app/partitions.csv` is one 4 MiB table for both boards: `nvs` exactly at
0x9000/0x6000 (espflash's default, which holds the paired Home fabrics), `otadata`
0xF000/0x2000, `ota_0` 0x20000 and `ota_1` 0x210000, each 0x1F0000 (1984 KiB). There is no
factory app; `phy_init` is dropped because esp-phy compiles its init data in. With `nvs` fixed,
64 KiB slot alignment makes 1984 KiB the largest possible equal slot pair in 4 MiB.
Measured 2026-10-12 with `espflash save-image --chip esp32c6`: the release image is
1,986,240 bytes (OTA integration added 24,160), leaving **45,376 bytes (2.2%)** of the
2,031,616-byte slot. That is tight. The dev image (2,211,904 bytes) does not fit, so release is
the only flashable profile. Measured levers if headroom runs out: release with `lto = "fat"`
and `codegen-units = 1` is 1,780,864 bytes (250,752 free); adding `opt-level = "z"` gives
1,699,264 (332,352 free). Neither is adopted: each changes the hardware-validated release
codegen and needs its own bench run. Static RAM grew 1,192 bytes (`.bss` +960, `.data` +232)
plus 308 bytes of RAM-resident flash code; boot also borrows a 3 KiB heap buffer briefly.

**USB flashing.** `firmware/scripts/flash-app.sh` (also the cargo runner) is the only USB flash
path: rollback bootloader from `firmware/bootloader/`, this table, image to `ota_0`,
`--erase-parts otadata`. The bootloader is vendored from esp-lan-ota `9b6df67` (ESP-IDF
v5.5.5-832-g2553c5ad432, SHA-256 in `firmware/bootloader/README.md`); the script refuses to run
without it. Bare
`espflash flash` restores espflash's own bootloader and factory table; the fan still runs but
logs `OTA disabled`. Each board needs one migration flash through the wrapper, which leaves
`nvs` untouched. Boots after any USB flash open a 15-minute commissioning window and print
`esp-lan-ota enroll passcode=... discriminator=...` every 5 s for `esp-ota enroll <name>`, until
the 15 minutes run out or the first upload starts (a reset in between reopens it); then
`esp-ota push <name> <release ELF>` updates over the LAN.

**Enrollment exposure.** Stillair still uses rs-matter's public test credentials
(`TEST_DEV_COMM`, passcode `20202021`), so while that window is open anyone on the LAN can add
a fabric to the fan. The window opens only after physical USB flashing and closes after
15 minutes, but treat it as open access. Recommended follow-up, not yet implemented: a
per-device random passcode and discriminator generated once and persisted in NVS, as Key
Right does, which also means a new Home setup code for each board.

**Fan behavior.** Policy is `stillair_core::ota`, host-tested. The firmware calls
`set_accepting` so a new upload's `Begin` answers `Busy` unless the supervisor is `SafeBoot`,
`IdleOff` or `Fault` with no On intent (any state in `Fault`). `esp-ota` retries for two
minutes, so turn the fan off in Home before or during a push. From `wait_upload_started` until
the reset, Matter refuses drive-starting writes with `Busy` and a console start is stopped
again within 250 ms (never by commanding `Off` in `Fault`, because any command acknowledges a
fault). Flash erases therefore never overlap a spinning or spinning-down motor. After `Finish` the reset waits until the supervisor reports
`SafeBoot`, `IdleOff` or `Fault` (bounded at 60 s, after which the reset happens anyway, the ESP-only
reset case the hardware already handles). The update therefore lands in off, like a power
restoration; Home must turn the fan back on.

**Confirmation.** A new image stays `PendingVerify` until it has run the control loop past the
safe-boot hold, completed 50 clean MCF status reads with the latest one clean, left `SafeBoot`
without a fault on a configuration that permits operation, associated Wi-Fi, and served at
least one Matter request on the fan endpoint (an `esp-ota` status poll or a Home read). Otherwise
it resets after 600 s and the bootloader returns to the previous slot (only when the bootloader
reports rollback support; otherwise it keeps running and confirms once healthy rather than
reset-looping). A board without a working
MCF (a bare dev board) therefore always rolls back an OTA image.

**Hardware verification owed** (testing matrix `CTL-17`): migration flash keeps both Home
fabrics; enrollment line and `esp-ota enroll`; `esp-ota push` stops a running fan, reboots and
confirms; `esp-ota status` reports `rollback supported`; a deliberately non-confirming build
rolls back; Home control works after each step.

### Matter stack watchdog (2026-11-13, hardware verification pending)

**Observed failure.** On 2026-11-13, after a day with Wi-Fi blips, Home showed the fan as
"No Response". From the Mac, the fan at `10.10.1.21` still answered ARP and IPv6 neighbor
solicitation, and sent ICMP port-unreachable for closed UDP ports 5541 on both IPv4 and IPv6, so
Wi-Fi association, embassy-net and smoltcp were alive. UDP 5353 and 5540 returned neither a
reply nor port-unreachable: the sockets were bound but their tasks never answered. Directed
mDNS queries timed out, while another Matter device on the same AP answered in about 25 ms.
Its `_matter._tcp` records had also expired from the LAN, unlike those of eight other devices.

**Mechanism in the pinned stack.** smoltcp 0.13.1 leaves a UDP packet at the head of its socket
queue while the next hop's ARP/NDP is unresolved, retrying discovery every second without a
deadline (`dequeue_with` does not dequeue on a dispatch error). rs-matter-embassy gives each UDP
socket four queue slots and uses only link-local IPv6, so a controller that leaves the network or
changes its link-local address while a report or retransmission is queued for it blocks that
socket. The fifth send then waits forever. rs-matter's TX loop holds its single transport TX
buffer across `netw_send(...).await`, and the built-in mDNS responder needs the same buffer while
holding the RX buffer. Matter and mDNS therefore both stop while the network runner keeps
answering ARP, NDP and ICMP. The specific unreachable peer was not captured: no serial console was
attached and the Mac lacks capture permission. This explains every live observation but remains
an inference about this incident.

**Recovery.** `stillair_core::matter_watchdog` decides and `app/src/matter.rs` applies:

- Once per second, the app tries the transport TX and RX buffers with rs-matter's non-blocking
  `get_immediate()` (what the mDNS responder does per packet) and reads Wi-Fi association.
- A buffer unavailable at every sample for 90 s while associated, or a commissioned device off
  Wi-Fi for 10 min, cancels `run_coex` and runs it again. Off Wi-Fi, every queued send waits on
  discovery, so only the 10-minute rule applies. Dropping the run tears down the Wi-Fi and BLE drivers,
  embassy-net and every socket queue. Fabrics stay in NVS and the supervisor is untouched, so a
  running fan keeps its speed (the network-loss row). The 10-minute rule covers the pinned
  connection manager holding its controller lock across an ESP `connect` that may never return.
- The first restart waits 5 s and later ones 30 s, kept short because the radio is down while
  waiting. A run that lasted 15 min starts the count over. After more than three shorter runs
  in a row, the app resets the ESP only if the fan is `IdleOff` with no On intent. It never
  stops a running fan or clears a fault for this. A wedge during an OTA upload resets through
  the OTA stand-down instead, because the pinned esp-lan-ota never times out an interrupted
  upload and would otherwise hold the fan off until a reboot.
- The stack also restarts, rather than staying down until a reboot, when `run_coex` returns.
- A panic now resets the ESP (esp-backtrace `custom-halt`) instead of spinning with interrupts
  masked, which used to leave the fan off the network until power was cut.

Image after this change: 1,986,944 bytes, leaving 44,672 bytes (2.2%) of the OTA slot.

**Hardware verification owed** (testing matrix `CTL-18`): one forced restart on the bench
must bring back Wi-Fi, BLE, mDNS and Home control without a reboot or a change in fan state. Use
a temporary test hook, or block the peer that holds a subscription so the queue fills.

### Fault reporting and bus health (2026-07-27)

- **A decoded status outranks the pins.** `nFAULT` and `ALARM` each say only "something"; the
  fault-status registers (0xE0/0xE2) say what. Both are read every 200 ms and reduced to one
  reportable condition. Supply faults deliberately outrank the locks they cause — an
  undervoltage also trips a lock, and naming the lock sends the owner to the wrong subsystem.
- **`SafeBoot` suppresses MCF fault sources and re-checks them once at its exit.** Evaluating
  them throughout the hold makes a fault-clear impossible to land: CLR_FLT takes up to 200 ms,
  so the fan would re-fault four control ticks after the user's command, silently consuming
  it. Suppressing for the hold gives the clear the full ten seconds; a fault that survives
  that is reported once. This also absorbs the MCF's own power-up transients.
- **Losing sight of the drive is a fault, and there are two ways to lose it.** Five
  consecutive failed reads is one. The other is silence: a reader that has stopped running
  reports no failures at all, so the counter never moves and total starvation would look
  exactly like "nothing new this tick". `STATUS_STALE_TIMEOUT_MS` catches that, but only
  while armed — before arming there is nothing being commanded to protect.
- **CRC is enabled on every transaction and verified on every read.** A mismatch is a
  reported failure, never a silent retry: it means either the bus is corrupting data or our
  framing is wrong, and neither may reach the state machine as truth.

### Ready-made commissioning sequences

The numbered files in [`firmware/scripts/`](../firmware/scripts/) are the executable test
flow. They cover board-only diagnostics, loaded MPET plus capture, unloaded low-speed smoke,
the loaded speed ladder, reversal, and an observed run. `wait speed` requires three
consecutive FG samples within tolerance, so merely crossing a setpoint during a ramp cannot
pass a step. The same files run against `--sim` to validate protocol and sequencing, but a
simulator pass says nothing about motor constants or physical behavior.

## Independent limits

- Qualification target user range: 35–170 RPM. Ceiling-loaded commissioning released 50 RPM
  as the provisional user minimum after 35–40 RPM rocked without acquiring from one rest
  position and 47.27 RPM acquired cleanly. Lower-speed qualification remains possible later.
- MCF speed ceiling: 180 RPM.
- Hardware analog overspeed: calibrate 200 RPM nominal rising and 180 RPM nominal reset.
  Across voltage and temperature, trip must remain above 190 RPM and at or below 220 RPM.
- Analog overspeed or tach-rail loss clears a persistent hardware safety lock. Raw reset does
  not restore it; only a low-voltage power cycle can, followed by the normal 10-second safe
  boot and a fresh command.
- Acceleration and deceleration: begin at 1–3 RPM/s.
- Power-on command: zero and disabled.
- Direction changes only after ramping to zero and verifying the rotor is stopped.

## Required state behavior

1. **Safe boot**: hold DRVOFF high for at least 10 seconds while rails, watchdog, limits, and
   stored configuration are verified.
2. **Idle off**: output disabled and speed command zero.
3. **Start**: set direction only while stopped, arm permission, release DRVOFF, ramp slowly.
4. **Run**: maintain the last local speed when the Matter controller or Wi-Fi disappears.
5. **Normal stop**: ramp to zero and coast.
6. **Reverse**: ramp to zero, verify the stopped criterion (no FG edge and no Hall edge for
   5 seconds), coast, change DIR, then restart.
7. **Fault**: enter Hi-Z, clear permission where applicable, expose diagnostics, and require
   a fresh user command.

## Failure behavior

| Event | Required result |
|---|---|
| Matter controller or Wi-Fi unavailable | Continue at the last locally held speed and direction. |
| Matter stack wedged (transport buffer held 90 s) or commissioned but off Wi-Fi 10 min | Restart only the Matter stack, keeping the fan's speed; after repeated unproductive restarts, reset the ESP only while idle off. See "Matter stack watchdog". |
| Firmware panic | Print the panic, then reset the ESP (lands in IdleOff like any ESP reboot) instead of halting. |
| ESP32 hang | TPS3435 pulses WDO low after 1.6 s nominal; U5 clears permission and DRVOFF rises. WDO does not reset the ESP. |
| MCF lock, overcurrent, or blocked rotor | MCF enters latched Hi-Z; supervisor reports the fault and requires a fresh command. |
| Analog overspeed or 12 V tach-rail loss | Persistent hardware lock clears without ESP32 or MCF speed participation and requires a power cycle. |
| Physical cutoff opened | Remove 24 V power and coast. On any MIN_VM/undervoltage report while running, firmware zeroes speed and revokes permission — windmill BEMF back-feed through the body diodes can otherwise lift VM above the 18 V auto-recovery point and chatter the drive (bench-verify in DRV-09). |
| Power restored | Remain off until a new user command and safe arm sequence. |
| Direction command while moving | Do not switch DIR until verified stopped (per the stopped criterion). |
| MCF thermal warning or FET thermal shutdown | TSD_FET auto-recovers by silicon design and cannot be latched. Firmware treats any OTW/TSD report (nFAULT/ALARM) as a stop: zero speed, revoke permission, fresh command required. |
| I²C bus hang / stuck-low | Attempt 9-clock SCL recovery and MCF re-init; if a latched MCF fault is unclearable, remain stopped and surface a service condition (power cycle clears). |
| ESP reboot (brownout, internal WDT) while 24 V stays up | Boot to IdleOff, speed zero; never auto-resume. Windmilling rotor at reboot is handled by ISD/resync on the next commanded start. |

## Home integration

- First release: **Matter over Wi-Fi** using
  [rs-matter](https://github.com/project-chip/rs-matter) (pure-Rust, `no_std`, no-alloc, the
  official project-chip implementation, Matter 1.6) with
  [rs-matter-embassy](https://github.com/sysgrok/rs-matter-embassy) as the bare-metal Embassy
  integration, controlled from Apple Home. This replaces the original HAP/HomeKit plan: no
  maintained `no_std` HAP implementation exists, and Matter keeps the stack pure Rust while
  getting Google/Alexa/Home Assistant support for free.
- Device: Matter Fan device type (0x002B) with a hand-written FanControl (cluster 514)
  handler — on/off, `PercentSetting` (continuous speed), and `AirflowDirection` for reverse.
  **Confirmed against Apple Home on real hardware (2026-07-27)**: it renders a continuous
  0–100% speed slider, an on/off control, **and a reverse button** — so `AirflowDirection` is
  surfaced and the second On/Off "reverse mode" endpoint that was held as a fallback is not
  needed. A slider left at 61% arrived as a 116.8 RPM target, matching the documented linear
  map onto [35, 170] exactly. Expose actual RPM, stall, overtemperature, or controller fault
  only if straightforward.
- Commissioning: BLE (the `trouble` pure-Rust host over esp-radio) with the QR code printed
  to serial. rs-matter's test attestation credentials are fine for a personal device — Apple
  Home shows an "Uncertified Accessory" warning; add anyway. Use the flash-backed persistence
  store so a reboot doesn't require re-commissioning.
- A HomePod or Apple TV acts as the Matter hub for automations/remote access; iOS 18+ can
  commission and locally control without one (useful on the bench).
- No cloud, account, presets, or internet dependency. Network loss keeps the last local speed.
- Integration notes: rs-matter-embassy is a **git dependency** (its crates.io release is a
  placeholder); mirror its examples' `[patch.crates-io]` esp-hal pin table rather than
  fighting version skew. Prefer the `rustcrypto` feature over the vendored-mbedtls default to
  stay pure Rust. rs-matter has **no Matter OTA yet**, so keep the physical USB programming path
  (J6 on V1, J4 on V2) accessible on the installed unit.
- The ESP32-C6 leaves an 802.15.4 path open, and rs-matter-embassy supports Thread on C6, but
  Matter-over-Thread is not a first-release requirement.

## Qualification

Use the final motor and representative rotor inertia. Require 100 randomized-position starts
in both directions at 30, 35, and 40 RPM and at 23.3, 24.0, and 24.7 V. Require no tonal
motor/controller noise at the released sleep speed, an eight-hour 170 RPM thermal run, clean
windmilling restart, verified lock/current behavior, verified 180 RPM MCF clamp, calibrated
independent 200 RPM trip, and safe power/fault behavior. The actual minimum speed is released
only after every corresponding start and acoustic test passes. Full matrix:
[../testing/test-matrix.csv](../testing/test-matrix.csv).
