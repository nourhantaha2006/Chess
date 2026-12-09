# The measured square table

This is the mode for a sub-team that does **not** use inverse kinematics. You
move the arm over the centre of a square, save the three stepper positions, and
from then on `goto e4` reads those numbers instead of solving anything.

The IK path stays in the repository for the sub-team that uses it. A config
chooses between them.

## One-time setup

In the config file:

```json
"table": { "mode": "measured", "path": "square_table.json" }
```

- `mode: "measured"` - always read the table. No board pose, no arm geometry
  needed: only the stepper values, the step rate and the table file.
- `mode: "ik"` - always solve each square with inverse kinematics.
- `mode: "auto"` - the table when the file exists, IK when it does not.

`path` is relative to the config file. The file is created by `record`.

## In the lab, per square

1. Home the arm: `home config.json`. Every number in the table is counted from
   this position, so home must stop in the same place every time.
2. Move the arm until the gripper is over the centre of the square, at the
   height you want to work at.
3. Save it:

   ```
   record config.json e4 --height 120
   ```

   That writes `yaw, shoulder, elbow` steps and the height into
   `square_table.json`. You never edit Python.
4. Repeat for the next square. `table config.json` lists what you have.

`record` does not move the arm. It reads the position the device reports, so if
the arm has not been homed it warns you (`0 0 0`).

## How many squares you actually need

You do not need 64.

- **16 measurements cover all 64**: all 8 squares of one rank plus all 8 of one
  file. Any other square is filled from them with

      steps(file, rank) = steps(file, R) + steps(C, rank) - steps(C, R)

  where `R` is the measured rank and `C` the measured file. This is exact on the
  measured lines and an approximation between them, because it assumes the
  change along a file is the same on every rank.
- **The four corners** (`a1`, `h1`, `a8`, `h8`) are also accepted, and the rest
  is filled bilinearly between them. Less accurate, quickest to do.
- A square that is neither measured nor covered stops the command and names
  itself, for example: `d5 is not in the measured table and cannot be
  interpolated`.

## What invalidates the whole table

Every step value is counted from HOME. So the table belongs to one mechanical
setup, and these break it:

- changing a **home angle** (the limit switch moved, or the arm was re-clamped),
- changing a **direction** sign,
- changing **steps per degree** (microstepping, gear ratio, a different driver
  setting),
- moving the board or the arm base.

The file stores those values when you record, and every command compares them
before moving. If they differ you get a message naming the axis and both
numbers, and nothing moves. Re-record the table, or put the old values back.

If you type a table by hand with no `fingerprint` block, nothing is compared -
you are on your own for that check.

## Commands

```
record config.json e4 --height 120     # save the current position as square e4
table  config.json                     # list what is recorded, and the coverage
table  config.json --clear e4          # remove one square
table  config.json --clear-all         # remove everything
goto   config.json e4                  # home, then move to the recorded position
pick-place config.json e2 e4 --piece P
```

`goto` in this mode homes first and then sends one `MOVE` with the stored steps.

`pick-place` in this mode goes straight from one recorded position to the other.
There is no waypoint above the board without kinematics, so the piece can drag:
IK mode lifts to `motion.safe_height_mm` and this mode cannot. The command says
so before it moves.
