# Architecture

## Data flow

camera -> vision -> board state -> chess_engine -> move
  -> coordinate_mapping -> robot target -> kinematics/motion_planning
  -> robot_control + gripper -> communication -> ESP32 firmware -> arm
  -> verification (integration)

## Module responsibilities

| Module | Responsibility |
|---|---|
| core | Shared types, configuration, constants |
| vision | Camera input, board detection, piece recognition |
| chess_engine | Board state (e.g. FEN) and next-move selection |
| robot_model | Confirmed arm geometry and link parameters |
| coordinate_mapping | Square/pixel coordinates <-> robot workspace |
| kinematics | FK/IK for the arm |
| motion_planning | Pick-and-place paths, captures, sequencing |
| robot_control | Motion commands to the controller |
| gripper | Gripper open/close logic |
| communication | Python <-> ESP32 link (Wi-Fi planned, protocol TBD) |
| integration | End-to-end orchestration and move verification |
| mobile_base | Reserved: future mobile base support |

## Rules

- Python software and ESP32 firmware stay separate.
- No dependency is added before the implementation that needs it.
- No invented values: pins, dimensions and specs come from confirmed
  sources and are recorded in docs/ before code uses them.
- The mobile base stays optional and must not be required by core logic.
