# Testing report

## 2026-12-09 (later) - measured square table

Run: `PYTHONPATH=src:tests python3 -m unittest discover -s tests -t .`
Result: **97 tests pass** (21 new for the table mode).

Tested in software:
- `record` writes the device's current steps and the height into the file, with a
  fingerprint of home angle, direction and steps-per-degree per axis.
- `goto` in measured mode homes, then sends exactly the recorded steps - with a
  config that has **no board pose and no arm geometry**, which is the point.
- 16 measurements (rank 1 + file a) produce all 64 squares; a missing square is
  interpolated from them and the command says so.
- The four corners are accepted and interpolated bilinearly.
- A square that is neither measured nor covered stops the command, names itself,
  and sends nothing (not even HOME).
- Changing a home angle or a gear ratio makes every command refuse the table and
  name the axis and both numbers.
- `pick-place` in measured mode: MOVE, gripper close, MOVE, gripper open, and it
  warns that there is no waypoint above the board.
- `table` lists and clears; `table.path` resolves relative to the config file;
  `mode: ik` ignores the table; `mode: auto` falls back to IK when the file is
  absent and uses it when present; `record` refuses in `ik` mode.

## 2026-12-09 - motion commands and the 64-square table

Run: `PYTHONPATH=src:tests python3 -m unittest discover -s tests -t . -v`
Result: **76 tests pass** (Python 3.10, python-chess 1.11.2). 21 of them are new.

### Added and tested (software only)

- `coordinate_mapping/table.py` - the 64-square table: 64 unique squares in board
  order, a1 centre at (16.5, 16.5) mm from the confirmed 33 mm square size,
  every adjacent pair exactly 33 mm apart, and every square's angles fed back
  through forward kinematics to the same centre (error < 1e-6 mm).
- The angle change between adjacent squares is shown not to be constant
  (largest yaw change 11.3 deg, smallest much less) - the reason the code solves
  each square instead of storing a step table.
- A square the arm cannot reach keeps its row with an error instead of stopping
  the table (checked with a deliberately too-short arm).
- `cli squares` - prints 64 rows with centres only when no height is known, and
  adds joint angles when `--height` or `motion.safe_height_mm` is set.
- `cli goto` - reaches the centre of `e4` at safe height: the simulated device
  ends on exactly the steps that the angles for that square convert to.
- `cli joint` - homes, then moves one joint to an absolute angle and leaves the
  other two where they were (axis 0: 45 deg = 600 steps at 26.667 steps/deg).
- `cli joint` runs with **only** the stepper values filled, before the board
  pose or link lengths are measured, while `goto` stays blocked and says so.
- `cli pick-place` - the full waypoint list, gripper closes then opens, gripper
  net position back to zero.
- `cli home`, `cli xyz`.
- Refusals: a blank config exits 1 and lists the missing names with **no HOME
  and no MOVE sent**; an invalid square exits 2 with nothing sent; `--device
  tcp` without `network.host` exits 1 before touching anything.

### NOT tested (pending, unchanged)

- Anything on real hardware: ESP32 firmware pins/Wi-Fi/motors, stepper drivers,
  limit switches, gripper.
- Real arm geometry. The yaw + shoulder + elbow model is still an assumption.
- UCI engine wrapper (`UciEngine`): no Stockfish was available.
- Camera / vision: intentionally empty.
- All dimensions except the 3.3 cm square size: unfilled in
  `config/robot_config.example.json`.

## 2026-12-04 - full software build

Run: `PYTHONPATH=src:tests python3 -m unittest discover -s tests -t . -v`
Result: 55 tests pass (Python 3.10, python-chess 1.11.2).
Firmware parser: `g++ -std=c++11 -Ifirmware/esp32/chessbot_firmware firmware/esp32/host_test/test_protocol.cpp` runs 17 vectors, all pass.

### Tested (software only)
- Config: unknown values are `None`, `missing()/require()/validate()` work, example file loads and is incomplete.
- Board <-> robot coordinate mapping (corners, rotation, round trips).
- Kinematics math of the ASSUMED yaw+shoulder+elbow model: forward/inverse round trip, joint limits, unreachable points. Uses made-up simulation geometry from `tests/helpers.py`, not the real arm.
- Chess move -> physical actions (capture, castling, en passant, promotion), replayed against python-chess over many random games.
- Motion planner: pick/place sequence, safe height, discard, refuses to plan with missing config.
- Controller: step conversion, homing required, segmenting, unreachable moves send nothing, gripper state.
- Protocol and TCP transport against the simulated device.
- Whole turns and full simulated games, move verification, CLI.
- Firmware command parser (host only).

## Hardware verification log

No hardware is verified in this repository. Known bench history:

- 2026-11-28 - gripper motor (28BYJ-48 + ULN2003) did not turn; last diagnosis: adapter + not reaching the driver's power pins.
- 2026-12-01 - battery holder rocker-switch rewiring; output voltage check not reported.

Neither item is claimed working. Purchase receipts (2026-11-24) are proof of purchase only.
