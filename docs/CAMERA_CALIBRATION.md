# Camera calibration

## Status

Not started. Camera model is unknown.

## Information needed first

- Camera model and resolution.
- Mounting position relative to the board (fixed mount recommended).
- Lighting conditions at the board.

## Planned procedure (to fill in when the camera is chosen)

1. Capture calibration pattern images.
2. Compute intrinsics (matrix + distortion).
3. Fix camera pose relative to the board and compute extrinsics.
4. Store results under `calibration/camera/` with raw images and the
   procedure used, so calibration is repeatable.
