# ChessBot

Autonomous robotic chess-playing system. A camera observes a physical
chessboard, computer vision detects the position, a chess engine chooses the
next move, and a robotic arm with a gripper picks and places the pieces.

**Current status: the arm software is complete and tested against a simulated
device. Nothing is verified on hardware, and every physical value is still
blank in the config until it is measured.** See `docs/PROJECT_STATUS.md` and
`docs/TESTING_REPORT.md`.

## What you fill in, and what is already wired

You measure. The code computes.

| You measure (config) | The code does with it |
|---|---|
| `board.square_size_mm` (33 mm, confirmed) | the whole board grid |
| `board.pose.*` (a1 corner + rotation) | all 64 square centres in the robot frame |
| `arm.*` (links, shoulder height, limits) | joint angles for any point, by inverse kinematics |
| `steppers.axes[*]` (steps/rev, microstepping, gear, direction, home angle) | angle -> motor steps, for every command |
| `motion.safe_height_mm`, `motion.speed_steps_per_s` | travel height and step rate |
| `motion.grip_height_mm`, discard point, supply points | the pick-and-place sequence |
| `gripper.*` | open/close steps |

There are two ways to get a square's joint steps, chosen by `table.mode` in the
config:

- **`measured`** - you move the arm over a square and save the position; `goto`
  replays it. No kinematics, no board pose, no link lengths: only the stepper
  values and `square_table.json`. 16 measurements (one rank + one file) cover all
  64 squares; see `docs/MEASURED_TABLE.md`. This is the mode for the sub-team
  that does not use IK.
- **`ik`** - every square is solved from the board pose and the arm geometry.
  A square's centre is `a1 + (file * size, rank * size)` and its angles come from
  one inverse-kinematics call, so one square size and one board pose produce all
  64 rows. There is no fixed step count per square: adjacent squares are 33 mm
  apart but the joint change differs for every pair.
- **`auto`** (default) - measured when the table file exists, otherwise IK.

## Commands

```bash
pip install -r requirements.txt
```

```bash
# what is still blank, and which command each missing value blocks
python -m chessbot.integration.cli check-config config/robot_config.json

# the 64-square table: centres in mm, and joint angles when a height is known
python -m chessbot.integration.cli squares config/robot_config.json
python -m chessbot.integration.cli squares config/robot_config.json --height 120

# the measured table (no IK): record a square, list, clear
python -m chessbot.integration.cli record config/robot_config.json e4 --height 120
python -m chessbot.integration.cli table  config/robot_config.json

# the arm
python -m chessbot.integration.cli home  config/robot_config.json
python -m chessbot.integration.cli joint config/robot_config.json 0 45      # joint 0 to 45 deg
python -m chessbot.integration.cli goto  config/robot_config.json e4        # above e4
python -m chessbot.integration.cli xyz   config/robot_config.json 300 0 100 # a point in mm
python -m chessbot.integration.cli pick-place config/robot_config.json e2 e4 --piece P

# the whole stack, random moves, simulated device only
python -m chessbot.integration.cli simulate config/robot_config.json --plies 10
```

On Windows PowerShell, set the import path once per terminal before those
commands:

```powershell
$env:PYTHONPATH="src;tests"
```

Every move command **homes first**: joint angles and steps are counted from the
limit switches, so a move only means something after homing. Every command
refuses to run on a blank value and prints exactly which value it needs;
nothing is guessed and no motor moves.

**Device.** The default device is the simulator, so nothing physical moves. For
the real arm pass `--device tcp` and fill `network.host` / `network.port` with
the ESP32's IP and port.

**Units and frames.** Millimetres and degrees. Board frame: origin at the a1
corner, +x along files a->h, +y along ranks 1->8. Robot frame: origin on the
base yaw axis at board-surface height, +z up. See `docs/KINEMATICS.md`.

## Repository layout

```
ChessBot/
├── src/chessbot/          # Python package
│   ├── core/              # Config (every unmeasured value is null) and errors
│   ├── vision/            # Camera input, board/piece detection (empty on purpose)
│   ├── chess_engine/      # Board state + next-move selection
│   ├── robot_model/       # Confirmed arm geometry (reserved)
│   ├── coordinate_mapping/# Squares <-> robot frame, 64-square IK table, measured table
│   ├── kinematics/        # FK / IK for the yaw + shoulder + elbow model
│   ├── motion_planning/   # Pick-and-place waypoints
│   ├── robot_control/     # Joint angles -> steps -> device, homing, single-joint moves
│   ├── gripper/           # Gripper open/close
│   ├── communication/     # Line protocol, TCP transport, simulated device
│   ├── integration/       # Commands (CLI) and the end-to-end orchestrator
│   └── mobile_base/       # Optional future mobile base module
├── firmware/esp32/        # ESP32 firmware (draft; never compiled on hardware)
├── hardware/              # Mechanical / electrical / power notes
├── calibration/           # Camera, chessboard and robot calibration data
├── tests/                 # Unit and integration tests
├── docs/                  # Project documentation
├── pyproject.toml
├── requirements.txt
└── .gitignore
```

## Tests

```bash
PYTHONPATH=src:tests python3 -m unittest discover -s tests -t . -v
```

The suite runs against the simulated device and made-up simulation geometry in
`tests/helpers.py`. Passing it says the software is consistent; it says nothing
about the real arm, motors or gripper.

## Firmware

`firmware/esp32/chessbot_firmware` is a draft that has never been compiled on a
real ESP32. Protocol: `docs/PROTOCOL.md`.
