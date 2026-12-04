# Project status

Last updated: 2026-12-04 (repository initialization).

## Current phase

Phase 0 - repository initialized. Structure and documentation only.
No implementation exists in any module.

## What exists

- Python package skeleton under `src/chessbot/` (12 modules, docstrings only).
- Documentation templates in `docs/`.
- Hardware reference notes under `hardware/`.
- One real structural test (`tests/test_package_structure.py`).

## What does NOT exist

- No computer vision, no chess engine in this workspace (a historical engine
  implementation exists elsewhere; its source was not provided).
- No kinematics, motion planning, robot control or gripper code.
- No ESP32 firmware.
- No calibration data.
- BOM spreadsheet never provided.

## Hardware state

- Arm and gripper physically assembled (project brief); printing of parts
  was planned 2026-11-23, outcome not recorded here.
- Parts purchased 2026-11-24 (see `hardware/electrical/README.md`).
  Purchased is not tested: gripper motor bench test on 2026-11-28 did not
  turn (power wiring), battery switch wiring check 2026-12-01 unconfirmed.

## Next engineering information required

1. BOM spreadsheet (`Chess_Robot_Arm_BOM-v2.xlsx`).
2. Reference design archives (RobotArm zips) re-uploaded.
3. Confirmed electrical design: final GPIO map, VREF settings, fuse rating,
   power capacity.
4. Camera model.
5. Confirmed arm dimensions from the physical assembly (not CAD).
6. Chassis dimensions/weight for the stability check and mobile base.
7. Decision: ESP32 firmware framework (Arduino vs ESP-IDF vs MicroPython)
   and the Python<->ESP32 protocol.
8. The previous chess engine source, if it should be reused.

## Update 2026-12-04 - software stack built

Done and tested in simulation: config, coordinate mapping, kinematics (assumed model), chess actions, planner, protocol, controller, gripper logic, orchestrator, CLI. See `TESTING_REPORT.md`.
Draft only: ESP32 firmware (parser host-tested, rest untested).
Empty on purpose: vision. Pending from the user: all dimensions, arm model confirmation, verified pins.
