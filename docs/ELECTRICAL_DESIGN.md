# Electrical design

## Controller

- ESP32 (NodeMCU-32S board on hand, photo confirmed 2026-11-28).

## Actuators and drivers

- Arm: 3x NEMA17 steppers via 3x DRV8825 drivers (heat sinks fitted).
  Team draft names Minebea 17PM-K442-G1 as the arm stepper - UNVERIFIED.
- Gripper: 28BYJ-48 (5 V) via ULN2003 (motor model confirmed from photo,
  2026-11-28).

## Pin map

NOT ASSIGNED in this repo. A team draft exists (STEP 25/26/27,
DIR 16/17/18, ENABLE 19, limit switches 34/35/36, gripper 32/33/21/22)
but it is unverified. The final map must be recorded here and reviewed
before any firmware is written.

## Power

- Team draft: 3S Li-ion + BMS -> fuse -> switch; 5 V buck for logic and
  ULN2003; separate VMOT for DRV8825. UNVERIFIED.
- On hand: 3x 18650 Murata US18650VTC6, holder, rocker switch, charger.
- Open: fuse rating, buck converter real capacity, DRV8825 VREF,
  stepper coil wiring.

## Safety notes

- Bare 18650 cells without protection are a hazard; add BMS before
  regular use. Do not charge in-circuit.
- Common ground between logic supply, drivers and ESP32 is required
  (gripper bench test on 2026-11-28 failed on missing power wiring).
