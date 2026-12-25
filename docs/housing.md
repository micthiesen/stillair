# Housing specification

Specification for the final cosmetic housing (ENC-100), and the first complete design that
meets it. The sections after "The design" fix the interfaces for acoustics, cooling, sensing,
service, retention and moving clearances; they hold for any later redesign too.

## The design (2026-12-24, CAD only)

**Status, 2026-12-24: designed and checked in CAD only. Nothing is printed, fitted, tested or
measured.** Michael likes the look and the mechanism; keep both.

- **Fit test: ready, on hold.** Michael answered "Not yet". Do not slice it or send it to the
  printer until he asks. It is four small prints in black PETG HF, all in `cad/housing/out/`:
  `ENC-100_bracket_B.stl`, `ENC-100_leg.stl`, `ENC-100_fit_test_panel_slice.stl` (top 30 mm, every
  hook) and `ENC-100_fit_test_leg_strip.stl` (a strip down to the leg's hook).
- **Rebuild them, with every other part and all checks,** from a clean checkout's root:
  `uv run cad/housing/build.py`
- **All five measurements are still open:** see "Assumed until measured" below.
- **Final print material:** latches in Bambu PC FR, everything else in V-0 PETG.
- **The optional Hall mount's 6 mm gap is unproven;** BR-100 keeps the documented gap.

Source, checks and print files are in [`cad/housing/`](../cad/housing/README.md). Every
dimension that may need tweaking is in `cad/housing/params.py`; one command rebuilds and
rechecks everything.

| Part | Qty | Moves? | Held by |
|---|---|---|---|
| Ceiling bracket A, B, C | 3 | no | Two M3 x 8 each into MP-100's ENC-100 taps, 2.9 mm of thread |
| Leg | 3 | no | One M3 x 12 and a nylon lock nut under each bracket's middle shelf, fitted once |
| Drum panel, 120 degrees | 2 + 1 with the cable notch | no | Rests on two shelves, pinched low down by the leg; two magnet joints help hold it down |
| Bowl, one piece | 1 | turns with the hub | Three quarter-turn latches, plus three snap fingers |
| Latch | 3 | turns with the bowl | Tongue over the hub's top face |
| Hall mount and slide | 1 + 1, optional | no | MC-100's two M3 taps |

- **Drum on MP-100 only.** It touches neither MC-100 nor the standoffs, so the motor carrier
  cannot drive it as a loudspeaker. The brackets differ because MP-100's tap circle was
  machined 0.64 mm off centre; each bracket corrects its own pair, so the panels are identical.
- **Panels lift 2.8 mm and pull straight out.** A twist lock was rejected: with all three
  panels up there is no room to twist one. With every magnet and leg gone the 2 mm lips still
  hold; the panel has to rise past all three at once. The middle shelf and all lips only catch:
  they sit in open air. Magnets pull about 7 N per panel, and lifting one off takes about 34 N,
  38 N with N52 discs like the tach magnet's, and up to 48 N if every part comes out tight
  (calculated).
- **Rejected:** magnets alone (a panel's weight would hang on glue) and screws (as secure as the
  shelf, but visible heads and a driver overhead for every removal).
- **The bowl goes straight up past the fitted blades.** Its rim is notched for the blade roots.
  Snap fingers click over the hub by themselves; each latch then takes a quarter turn and seats
  a rib in a slot. Freeing one means pushing the bowl up 1.2 mm while turning, so rotation in
  either direction cannot undo it. Any one latch, or the fingers alone, stops a drop. An
  unlocked latch hangs about 26 mm out of the bowl, so it is hard to miss. No blade, hub or
  motor fastener is touched, and nothing printed carries the fan.
- **Hall mount (optional).** PCB-02 sits tangentially with its chip at r75.3 and the connector trailing
  over the hub. Nominal gap is 6.0 mm, adjustable 5.7 to 9.7 mm with one screw. The end stop
  keeps the connector 2 mm off the hub. **This is outside the documented 1.5 to 4.0 mm
  window.** Calculated field at the chip is 36 mT at 6 mm and 12 mT at 9.7 mm, against a 6.8 mT
  maximum switching point (DRV5033FA), but only `TACH-03B` can qualify it.
- **BR-100 may stay** and keeps the documented gap. Bowl, latches, drum and brackets clear a
  tangential board at 1.5 to 4.0 mm by 2.8 mm or more, connector either way and either face
  down; with 2 x 2.75 mm of damping the figure is lower but still at least 2 mm. BR-100's real orientation is unrecorded; a radial board would hit the blade bolt heads.
- **Cable side is panel A** (centred on model angle 330). Taking off that one panel should
  reach USB and the controller; the board's real position is unrecorded.

### After moving the Hall board

It feeds the hardware overspeed trip. With the bowl off, turn the rotor by hand and see exactly
one pulse per turn, ten turns each way. Then run at 50 RPM and confirm Hall and FG agree, then
at 170 RPM. Record it as `TACH-03B`.

### Damping

`damping_layers` x `damping_layer_t` sets the sheet allowed for on the motor; the total may be
up to **5.5 mm** (2 x 2.5 fits). Recommendation: put it on the still parts, meaning the motor's
4 mm static band, MC-100 and the inside of the drum. Start the drum lining 9 mm below the
panel's top edge, so it cannot buzz on MP-100, and cut it out around the leg's hook. Leave the turning shell bare. Sheet there
adds an unbalanced mass, can bridge the 0.6 mm running gap, insulates the shell, and is thrown
outward if its adhesive lets go. The geometry clears it either way.

### Material

- **Fit test:** the black PETG HF on hand. It is not flame rated.
- **Final:** Prusament PETG V0 (natural or jet black). Its maker reports UL94 V-0 down to 0.75 mm,
  1.27 g/cm3, and heat deflection at 68 C (1.8 MPa) or 74 C (0.45 MPa). It prints at 230 C on an
  80 C bed, like ordinary PETG, so the fit test should carry over. The UL certification covers
  Prusa's own printers, so on the X2D it is a V-0 material, not a certified part.
- **Fallback:** Bambu PC FR if the thermal test runs hot. It needs a 110 C bed and may warp at
  222 mm across.
- **Latches:** print the final three in polycarbonate (Bambu PC FR). They touch the hub beside
  the motor, estimated at up to 66 C. The tongue sees about 3 MPa, assuming foam that pushes
  back at 60 kPa on its 10 x 14 mm pads plus the bowl's weight, but PETG HF's glass transition is 66 C and PETG V0 deflects at 68 C (1.8 MPa),
  so PETG could creep over long hours at full speed. Bambu's store lists PC FR at 113 C heat
  deflection (load not stated). The snap fingers carry no load in use and stay PETG.
- `shrink_xy` scales the exported STLs once a test print has been measured.

### Calculated, not measured

| Item | Estimate |
|---|---|
| Heat, 1.7 W wall power, 25 C room | air 34 C, motor 39 C, board 41 C |
| Heat, 5.0 W | air 50 C, motor 66 C (limit 70), board 73 C (V2 limit 75) |
| Bowl with latches | about 225 g if solid, 2.2 N |
| Bowl imbalance, 1% uneven print and 0.25 mm off centre | about 170 g mm, against roughly 180 g mm allowed between blades |

The heat figures stack pessimistic assumptions: all power inside, no ceiling conduction, no
airflow from the blades. The 5 W margin is still thin, so `DRV-05` and `PCB-V2-THERM-01`
decide. `vents` in `params.py` adds slots high in the drum if they are needed.

### Rattle and hum (calculated, 2026-12-24)

**Fluted look only.** After these changes the plain and taper looks were not rechecked, for rattle
or for clearance. Run `uv run cad/housing/build.py --matrix` before choosing either.

`vibration.py` models one panel, its bracket and leg, the tape and the lining as solid finite
elements, on a ceiling plate that moves on its anchors. `build.py` fails if any joint has less
than three times the grip the worst shaking asks for. Nobody has measured any vibration.

| What shakes it | Per turn | 50 RPM | 100 RPM | 170 RPM |
|---|---|---|---|---|
| Balance | 1 | 0.8 Hz | 1.7 Hz | 2.8 Hz |
| Blades passing | 3 | 2.5 | 5 | 8.5 |
| **Motor tone**: the current's own frequency, 20 pole pairs | 20 | 16.7 | 33.3 | 56.7 |
| Slot cogging, only from uneven magnets | 36 | 30 | 60 | 102 |
| 2 x motor tone, and cogging from uneven slots | 40 | 33 | 67 | 113 |
| 6 x motor tone, torque ripple | 120 | 100 | 200 | 340 |
| Cogging, 36 slots x 40 poles | 360 | 300 | 600 | 1020 |
| Drive switching | - | 25 kHz | 25 kHz | 25 kHz |

The 36-slot count comes from one distributor's listing, not CubeMars. Logs also hold an
occasional unidentified chirp and coil whine; neither is in the model.

**First tones of a panel: 34 to 48 Hz** (old soft tape to aged stiff tape, 41 and 43 Hz as new).
They are the panel bending while the bracket gives a little: the panel holds 62% and 36% of the
energy, bracket and leg 24% and 45%, the tape 14% and 19%. So a panel flexes and nods; it does
not bounce on its shelves. Next come 74 to 123 Hz. A finer mesh moves these by less than 1%.
The earlier figures here (52 Hz bare, 38 Hz lined) took the hooks as rigid; the same design with real tape came out at 18 to 25 Hz.

- **Motor tone meets the first tones at 102 to 143 RPM.** This is the worst speed.
- Twice the motor tone meets them at 51 to 72 RPM, slot cogging at 57 to 80 RPM.
- Six times the motor tone runs through the next group at 37 to 62 RPM and higher ones above.

| Joint | Holds | Worst shaking asks | Factor, worst | Factor, likely |
|---|---|---|---|---|
| Panel on its shelves, lifting | 3.4 N a shelf | 0.79 N | 4.2 | 136 |
| Panel on its shelves, sliding | 1.7 N | 0.55 N | 3.1 | 131 |
| Leg's pinch, opening | 3.1 N | 0.57 N | 5.5 | over 300 |
| Leg's pinch, sideways | 3.1 N | 0.50 N | 6.2 | over 300 |
| Leg's pinch, up and down | 1.8 N | 0.57 N | 3.2 | over 300 |
| Panel to panel (open gap) | 0.62 mm | 0.17 mm | 3.7 | 224 |
| Spare hook faces, middle shelf (open gap) | 0.30 mm | 0.02 mm | 15 | over 300 |
| Bowl on a latch, lifting | 4.9 N | 1.4 N | 3.5 | 137 |
| Bowl on its latches, sliding | 9.3 N | 2.8 N | 3.3 | 129 |
| Snap fingers (open gap) | 0.30 mm | 0.05 mm | 6.3 | over 300 |
| Bracket screws | 40 N | 2.8 N | 14 | over 300 |
| Leg screw | 500 N mm | 21 N mm | 24 | over 300 |
| Hall mount and slide | 20 N | 0.56 N | 36 | over 300 |

Two spots are kept apart rather than calculated: the cable (wrapped) and the tether (12 mm away).

**Hum:** if all of a panel's motion turned into sound, it would be 2 dB over the threshold of
hearing at 2 m in the likely case, so inaudible in a normal room, and 33 dB over it with the
worst forces, which would be plainly heard. Vibration on the ceiling plate decides which.

What makes the worst case: PETG damping 1% (2% loss factor, no credit for the lining), every
part off by 0.2 mm, tape at half its thickness, the arm at half its force, magnets 20% weaker,
and the mount at its most unhelpful stiffness from about half of calculated upward. Forces are
the largest that would plausibly have gone unnoticed: 0.06 N m cogging (2% of rated torque),
0.03 N m ripple (10% of the torque at 170 RPM) and 0.5 N sideways.

- **Each panel sits on three points:** two tape strips, and the leg's V-shaped nose, which also
  centres it. Without that, friction could leave a panel hard against its neighbour.
- **Magnets and foam only add margin.** With both gone, the panels still hold 19 times and
  the bowl 3.3 times what the likely shaking asks. Under the worst shaking a panel's
  factor would drop to 0.8 to 1.1 without magnets, so it could tick: do not leave them out.
- **The tones cannot be tuned away.** The motor tone and its double sweep 17 to 113 Hz, straight
  through the panel's first modes, so quiet rests on grip and damping.
- **Start-up is not a jolt:** the stored settings raise the alignment current at 1 A/s. Raising
  that rate a lot would need this checked again.
- **Left out:** wear over years, the edge of a tape strip lightening as a panel tilts (it stays
  pressed as a whole), and whether a bowl mode lands on a snap finger's own 340 Hz.
- **Anything that rattles anyway** is most likely a loose cable, screw or lining edge.

Fit these to keep it that way:

- Shelves: 0.8 mm solid silicone rubber tape (about 40A), 5 mm wide, on the two outer shelves
  only, centred at r99.7. Leave the middle shelf bare.
- Leg: 0.3 mm cloth tape on the flat face of the rigid post. Nothing on the arm.
- Bracket screws: a small drop of medium threadlocker inside the plate's threaded hole. Keep it
  off the plastic, which it can crack. Leg screw: nylon lock nut, no threadlocker.
- Bowl: extra-soft silicone foam, 5 mm, 10 x 14 mm on each pad, closed to 3.5 mm.
- Cable: felt or foam where it passes the notch. No bare cable against a panel.
- Seams stay open. No felt in them.

Optional, and the one measurement worth having: a phone taped flat to the ceiling plate with an
accelerometer app, recording 30 s at 50, 70, 100, 130 and 170 RPM. It replaces every assumed
force above.

### Assumed until measured

1. Real gap from MP-100 to the ceiling (2.5 mm assumed; 1.6 is the least that works).
2. Where the controller really sits: nothing may reach past r87.5 or below Z60.
3. Hub runout, axial and radial (the seam allows about 2 mm of either).
4. Magnet size (6.35 x 3.18 mm).
5. Damping sheet thickness.

## Architecture

The housing is two mechanically separate assemblies with no contact across their running gap:

1. **Stationary upper enclosure:** spans from the MP-100 ceiling plate to the MC-100 stationary
   motor-carrier region. It encloses PCB-01, the standoffs, wiring, and the stationary motor mount.
   The final stationary Hall-sensor mount sits inside it, on MC-100.
2. **Rotating lower cover:** securely fixed to the RH-100/rotor assembly and rotating with the
   hub and GL100 outer rotor. It covers the rotor hub and the main rotating motor shell while
   preserving access and clearance for the catcher, nut, cotter, and spindle end.

The rotating hub continues to carry the tach magnet. The Hall sensor remains stationary so the
magnet crosses it once per revolution. Housing geometry may integrate both features, but may not
turn the sensor and magnet into one rigidly rotating assembly.

The aesthetic transition between the two sections may visually read as one form. The physical
interface remains an open, non-contact running gap sized from the realized runout and stack
tolerances.

## Acoustic intent

- The final acoustic configuration includes the owner-selected 2 mm butyl/film automotive damping
  panels on the motor and inside the stationary upper housing. Install them after the exposed
  controller tune is frozen; they are a passive improvement, not part of finding that tune.
- Attenuate airborne motor and controller tones after electrical tuning is complete.
- Keep the stationary and rotating covers stiff enough that neither becomes an obvious resonant
  sounding board.
- Avoid a direct acoustic sightline through any optional opening where the form permits a hidden
  or baffled path instead.
- Do not add ventilation openings preemptively. Ordinary seams, service gaps, and the cable entry
  are acceptable, but acoustic closure is the starting configuration.
- Keep the independently supported close microphone fixed outside the future housing envelope from
  the exposed finalist through the damped final-assembly capture. Compare at identical speed, load,
  microphone position, and gain. Michael's direct listening from bed is the user-facing judgment;
  no separate bed-position microphone recording is required.

## Thermal design

The primary motor heat path is conductive rather than ventilation-dependent:

`GL100 stator -> stationary motor face -> MC-100 -> three aluminum ST-100 standoffs -> MP-100 -> ceiling`

The large aluminum carrier and three solid Ø16 mm standoffs already provide the intended
thermal bridge. MP-100 spreads that heat and couples it into the ceiling/slab while its exposed
underside exchanges heat with the stationary enclosure air. No additional rods, internal
radiators, heat pipes, or mandatory free-vent area are part of the baseline.

PCB-01 heat reaches the structure through internal convection and radiation plus its bracket and
mounting interfaces. Keep reasonable free air volume around the board and do not pack the upper
cavity with thermal or acoustic insulation.

For installed V1, thermal adequacy is decided with the complete final housing installed during
`DRV-05`: eight hours at 170 RPM, motor below 70 C and PCB below 85 C. PCB-01 V2 instead uses
`PCB-V2-TEMP-01` through `PCB-V2-THERM-01`: U12 is the chamber proxy and an independent U2-area
probe must remain at or below 75 C. If the applicable test fails, respond in this order:

1. Confirm sensor placement and eliminate a mechanical rub or tuning loss.
2. Improve stationary conduction into MC-100 or MP-100.
3. Add the minimum concealed high/low baffled vent area demonstrated necessary by a repeated test.

Do not vent the rotating cover unless measurement identifies a separate rotating-volume thermal
problem.

## Temperature observation

The GL100 has no documented built-in temperature output. PCB-01 V1 provides J4 `TEMP_SENSE`, a 10 kOhm
pull-up divider to GPIO6 for the purchased Vishay `NTCALUG01T103G501` ring-lug NTC. Mount the NTC on
a stationary GL100 surface or the immediately adjacent MC-100 motor-mount region, with the final
location recorded so later tests remain comparable. It may not attach to the rotating shell.

The NTC input is electrically complete but firmware acquisition remains `TODO(temp-sense)`, so it
does not currently appear in console telemetry. Until that is implemented, read the NTC with an
external meter/logger or use an independent attached temperature logger for `DRV-05`.

PCB-01 V1 has no dedicated numeric board-temperature sensor. Its independent thermocouple or probe
at the MCF/board thermal region uses the historical 85 C acceptance limit. PCB-01 V2 deletes J4 and
its external NTC divider and instead uses the on-board `TMP1075DGKR` specified in
[pcb-01-v2.md](pcb-01-v2.md#digital-chamber-temperature). U12 is only the chamber proxy; V2 still
requires an independent probe at the U2 area and a temperature at or below 75 C. The MCF8316D
overtemperature warning/shutdown bits remain protection rather than a qualification thermometer.

## Mechanical and service interfaces

- Preserve at least 8.0 mm housing-to-rotating-hub axial clearance where the stationary housing
  passes above the hub, and at least 2.0 mm from other stationary brackets to rotating parts except
  for the qualified Hall gap.
- Derive the stationary-to-rotating cosmetic gap from measured runout and the final printed-part
  tolerances, not nominal CAD alone.
- Preserve the catcher disk, castellated nut, cotter, spindle-end, blade, Hall, cable, and hand-turn
  inspection clearances.
- Secure the rotating cover positively to the rotating assembly and include it in the final balance,
  runout, hand-rotation, and full-speed observation.
- Retain service access to PCB-01, connectors, cutoff/programming paths, and the fixed cable entry
  without loading the housing with cable strain.
- Keep the ESP32-C6 antenna behind nonmetallic housing with at least 15 mm spatial clearance from
  metal.
- The functional result must remain secure through the released 170 RPM range and after repeated
  service removal.
