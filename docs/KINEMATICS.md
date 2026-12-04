# Kinematics

## Status

Not implemented. FK/IK must not be written before the arm geometry is
confirmed from the physical assembly.

## What is known

- Longer-arm print set has modified links of 280 mm between joint axes
  (files are separate parts, not a verified assembly).
- Arm + gripper are assembled; exact link lengths of the assembled arm
  are not yet measured.

## Needed before implementation

- Measured link lengths and joint types/limits of the assembled arm.
- Arm base pose relative to the board.
- Gripper tip definition (tool frame).

## Notes

- The ~56 cm two-link extent is theoretical; reachable workspace and
  lift clearance must be checked (CAD assembly or measurement) before
  fixing the base position.
