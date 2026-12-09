# Project status

Last updated: 2026-12-09.

## Current phase

Phase 4 on the motion side: arm and gripper control. The software is built and
tested against a **simulated device**. Nothing is verified on hardware, no motor
has been driven by this code, and every physical value is still blank in the
config until it is measured.

Two routes to a square's joint steps are implemented, chosen by `table.mode`:
`measured` (positions recorded on the arm, no kinematics - see
`docs/MEASURED_TABLE.md`) and `ik` (solved from the board pose and the arm).
`auto` uses the table when the file exists.

## What exists

- `core/` - config with every unmeasured value `null`, plus `missing()`,
  `missing_values()`, `require()` and `validate()`.
- `coordinate_mapping/` - square <-> board frame <-> robot frame, the 64-square
  IK table built from square size + board pose (`table.py`), and the measured
  square table (`measured_table.py`) with a setup fingerprint and row+column /
  corner interpolation.
- `kinematics/` - forward and inverse kinematics for the assumed yaw + shoulder
  + elbow model, with joint limits.
- `motion_planning/` - pick-and-place waypoints, capture discard, promotion.
- `robot_control/` - joint angles -> steps -> device, homing, straight-line
  Cartesian moves cut into segments, single-joint moves.
- `gripper/` - open/close over the same link.
- `communication/` - text line protocol, TCP transport, and a simulated device
  that speaks the same protocol.
- `integration/` - the commands (`check-config`, `squares`, `home`, `goto`,
  `xyz`, `joint`, `pick-place`, `simulate`) and the end-to-end orchestrator.
- `chess_engine/` - move -> physical piece actions, replayed against
  python-chess; random engine; UCI wrapper (untested, no engine binary here).
- `firmware/esp32/` - draft firmware, parser host-tested only.

## What does NOT exist

- Computer vision: `vision/` is empty on purpose (a different sub-team's lane).
- Any verified hardware behaviour: ESP32 Wi-Fi, stepper drivers, limit
  switches, gripper.
- Calibration data (`calibration/` is empty).
- Chassis / mobile base (`mobile_base/` is a reserved empty module).

## Hardware state

- Arm and gripper physically assembled (project brief); printing of parts was
  planned 2026-11-23, outcome not recorded here.
- Parts purchased 2026-11-24 (see `hardware/electrical/README.md`).
  Purchased is not tested: the gripper motor bench test on 2026-11-28 did not
  turn (power wiring), and the battery switch wiring check on 2026-12-01 was
  not confirmed.
- Pin map in the config is the team's 2026-11-28 draft, marked `verified: false`.

## What to measure, in the order that unblocks the most

1. **Steppers** (`steppers.axes[0..2]`): steps/rev, microstepping, gear ratio,
   direction, home angle. Axis 0 is the base, 1 the shoulder, 2 the elbow.
   Unlocks `home` and `joint`, so a single motor can be tested before anything
   else is known.
2. **Motion basics**: `speed_steps_per_s`, `safe_height_mm`. Unlocks every move.
3. **Board pose**: a1 corner position in the robot frame, and the board
   rotation. Unlocks `squares` and `goto`.
4. **Arm geometry**: link lengths, shoulder height, joint limits. Unlocks the
   joint angles of every square and `pick-place`.
5. **Grip heights, discard point, supply points, gripper travel**. Unlocks the
   full pick-and-place sequence.

`python -m chessbot.integration.cli check-config config/robot_config.json` lists
exactly what is still blank and which command each blank blocks.

## History

- 2026-12-04 - repository initialized (skeleton, docs, hardware notes).
- 2026-12-04 - software stack built end to end except vision; 55 tests pass
  against the simulated device.
- 2026-12-09 (later) - measured square table added for the sub-team that does
  not use IK: `record` / `table` commands, `goto` and `pick-place` read the
  table, and a changed home angle, direction or steps-per-degree invalidates it.
  97 tests pass.
- 2026-12-09 - motion lane finished as a usable product: 64-square table from
  measured values only, CLI commands `squares` / `home` / `goto` / `xyz` /
  `joint` / `pick-place`, single-joint moves that run before the arm is
  measured, and `check-config` that names what each command is waiting for.
  76 tests pass against the simulated device.
