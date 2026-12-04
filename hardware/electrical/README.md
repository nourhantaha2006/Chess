# Electrical

Purchased (receipt dated 2026-11-24; purchased != tested):

- ESP32 dev board (ESP32 NodeMCU-32S on hand).
- 3x DRV8825 stepper drivers with heat sinks.
- NEMA17 stepper motor(s).
- 28BYJ-48 5 V stepper + ULN2003 driver board (gripper).
- Limit switches.
- Jumper wires, 624ZZ bearings, 18650 charger.

Team design draft (from the shared ChatGPT project, 2026-11-28;
UNVERIFIED - do not treat as final):

- Phone runs vision + engine and talks to the ESP32 over Wi-Fi.
- Limit switches on GPIO 34/35/36; STEP 25/26/27; DIR 16/17/18;
  shared ENABLE 19; gripper ULN2003 on GPIO 32/33/21/22.
- Open questions recorded there: Minebea coil wiring, DRV8825 VREF,
  fuse rating, real buck-converter capacity.

No GPIO assignment in this repo is final. Final assignments must be
recorded in `docs/ELECTRICAL_DESIGN.md` before firmware is written.
