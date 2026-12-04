# ChessBot

Autonomous robotic chess-playing system. A camera observes a physical
chessboard, computer vision detects the position, a chess engine chooses the
next move, and a robotic arm with a gripper picks and places the pieces.

**Current status: full software stack built and tested in simulation. Camera/vision is empty on purpose. Nothing is tested on hardware. All robot dimensions are unfilled.**
See `docs/PROJECT_STATUS.md` and `docs/TESTING_REPORT.md`.

## Intended workflow

1. Camera observes the physical chessboard.
2. Computer vision detects the board and pieces.
3. Board state is converted to a chess-engine representation.
4. The chess engine determines the next move.
5. The move is converted to robot coordinates.
6. The robotic arm picks and places the piece (gripper).
7. The system verifies the physical move completed correctly.

## Repository layout

```
ChessBot/
├── src/chessbot/          # Python package (structure only)
│   ├── core/              # Shared types, config, constants
│   ├── vision/            # Camera input, board/piece detection
│   ├── chess_engine/      # Board state + next-move selection
│   ├── robot_model/       # Arm geometry and link parameters
│   ├── coordinate_mapping/# Board squares <-> robot coordinates
│   ├── kinematics/        # FK / IK (not implemented)
│   ├── motion_planning/   # Pick-and-place planning
│   ├── robot_control/     # Motion commands to the ESP32
│   ├── gripper/           # Gripper control logic
│   ├── communication/     # Python <-> ESP32 link (Wi-Fi planned)
│   ├── integration/       # End-to-end orchestration
│   └── mobile_base/       # Optional future mobile base module
├── firmware/esp32/        # ESP32 firmware (not started)
├── hardware/              # Mechanical / electrical / power references
├── calibration/           # Camera, chessboard and robot calibration data
├── reference_files/       # Original project references (see inventory)
├── tests/                 # Unit and integration tests
├── docs/                  # Project documentation
├── pyproject.toml
├── requirements.txt
└── .gitignore
```

## Setup and use

```bash
pip install -r requirements.txt
PYTHONPATH=src python3 -m chessbot.integration.cli check-config config/robot_config.example.json   # lists what is still missing
PYTHONPATH=src python3 -m chessbot.integration.cli simulate <complete_config.json> --plies 10        # simulated device only
PYTHONPATH=src:tests python3 -m unittest discover -s tests -t . -v
```

1. Copy `config/robot_config.example.json`, fill in measured values (null = unknown). Code refuses to run until required values are set.
2. Firmware: `firmware/esp32/chessbot_firmware` (untested on hardware; pins unverified).
3. Protocol: `docs/PROTOCOL.md`.
