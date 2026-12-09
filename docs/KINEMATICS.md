# Kinematics

## Status

Implemented for an **assumed** arm model and tested in software only. Nothing
here is verified against the assembled arm, and no measurement is stored in the
code: every physical value comes from the config and stays `null` until someone
measures it.

## The assumed model

    joint 0  yaw, about the vertical axis through the robot-frame origin
    joint 1  shoulder, rotating link 1 in the vertical plane
    joint 2  elbow, rotating link 2 relative to link 1
    tool point = end of link 2 (the gripper tip); orientation is not controlled

Angles are degrees: `q0 = atan2(y, x)`, `q1` = elevation of link 1 above
horizontal, `q2` = angle of link 2 relative to link 1. These are model angles;
the offset to the physical zero is `steppers.axes[i].home_angle_deg`, set by the
limit switch.

Code: `src/chessbot/kinematics/planar_arm.py` (`forward`, `inverse`).

## Frames and units

- **Board frame** - origin at the a1 **corner** of the playing area, +x along
  files a->h, +y along ranks 1->8, millimetres.
- **Robot frame** - origin on the base yaw axis at board-surface height, +z up,
  millimetres.
- `board.pose` places the board frame inside the robot frame: `origin_x_mm`,
  `origin_y_mm` (where the a1 corner is, seen from the arm base) and
  `rotation_deg` (how the board is turned).

## From one square size to all 64 squares

You do not measure 64 squares. `src/chessbot/coordinate_mapping/table.py`:

    board frame   centre = ((file + 0.5) * s, (rank + 0.5) * s)
    robot frame   rotate by rotation_deg, then add the a1 corner
    joint angles  one inverse-kinematics call per square, at the height you ask for

So three measured numbers give the full table:
`board.square_size_mm`, `board.pose.origin_x_mm`, `board.pose.origin_y_mm`, plus
`board.pose.rotation_deg` if the board is not square to the arm.

## Steps between squares and the angle per square

Adjacent square centres are exactly one square size apart in a straight line
(33 mm). The **joint change is not constant**, because the same 33 mm is a large
turn close to the arm axis and a small turn far away. With the simulation
geometry, moving one square changes the yaw by up to 11.3 deg, the shoulder by
up to 3.7 deg and the elbow by up to 9.2 deg, and the amount differs from pair
to pair.

That is why there is no step table in this repository. Each target is solved
with inverse kinematics, then converted once:

    steps = direction * (angle - home_angle) * steps_per_deg
    steps_per_deg = steps_per_rev * microstepping * gear_ratio / 360

`steps_per_deg` is the number to confirm on the bench: command a known angle and
measure how far the joint really turned. A gear ratio read off a datasheet is a
guess until then.

Run `python -m chessbot.integration.cli squares config.json` to print the table,
and add `--height <mm>` to include the joint angles for that tool height.

## What is still needed

- Measured link lengths and joint limits of the assembled arm.
- The board pose relative to the arm base (or a decision to mount it so that the
  numbers are round).
- Which elbow solution (`up` / `down`) actually clears the board on the real arm.
  The CLI takes `--elbow up|down`.
- Confirmation that the tool point is the gripper tip and where that tip sits.
