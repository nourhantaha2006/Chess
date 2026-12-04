# Testing report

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

### NOT tested (pending)
- Anything on real hardware: ESP32 firmware pins/Wi-Fi/motors, stepper drivers, limit switches, gripper.
- Real arm geometry (not given). The yaw+shoulder+elbow model is an assumption.
- UCI engine wrapper (`UciEngine`): no Stockfish was available.
- Camera / vision: intentionally empty.
- All dimensions except the 3.3 cm square size: unfilled in `config/robot_config.example.json`.
- Pin map: team draft, unverified.

## Hardware verification log

No hardware is verified in this repository. Known bench history:

- 2026-11-28 - gripper motor (28BYJ-48 + ULN2003) did not turn; last diagnosis: adapter + not reaching the driver's power pins.
- 2026-12-01 - battery holder rocker-switch rewiring; output voltage check not reported.

Neither item is claimed working. Purchase receipts (2026-11-24) are proof of purchase only.
