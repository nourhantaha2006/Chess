# ESP32 firmware

Draft firmware in `chessbot_firmware/`. **NOT tested on hardware.**

- `protocol.h`: command parser. Host-tested: `cd host_test && g++ -std=c++11 -I../chessbot_firmware test_protocol.cpp -o t && ./t`
- `pins_unverified.h`: team pin map, unverified. Check against the wiring first.
- `.ino`: Wi-Fi TCP server, stepper and gripper drivers. Fill the CONFIG block (Wi-Fi, homing) before use. Homing refuses to run until `HOME_MAX_STEPS` is set.

Not compiled with the Arduino toolchain (not available when written).
