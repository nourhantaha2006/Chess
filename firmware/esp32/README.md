# ESP32 firmware

Draft firmware in `chessbot_firmware/`. It **compiles** (PlatformIO, 2026-12-09)
but has never been flashed to a real ESP32.

## Build and upload from VS Code (no Arduino IDE)

1. Install the extension **PlatformIO IDE** (publisher: PlatformIO) from the
   Extensions panel (Ctrl+Shift+X).
2. File > Open Folder, and choose **this folder** (`firmware/esp32`, the one
   with `platformio.ini`), not the repository root.
3. Wait for the first "Installing espressif32" to finish. One time only, needs
   internet.
4. Plug the ESP32 (NodeMCU-32S) in with a USB **data** cable.
5. PlatformIO sidebar (the ant icon) > `nodemcu-32s` > General > **Build**
   (checkmark) to compile, then **Upload** (right arrow) to flash.
6. **Monitor** (the plug icon) opens the serial port at 115200 and prints the IP
   address the ESP32 got.

If Upload cannot find the board, install the CP210x USB driver for the NodeMCU
board, then set the port explicitly in `platformio.ini`:

    upload_port = COM5

## What was verified, and what was not

- `pio run` on 2026-12-09: **SUCCESS**, 27.6 s, RAM 15.2 % (49 968 / 327 680
  bytes), flash 73.2 % (959 505 / 1 310 720 bytes). Built with espressif32
  9.0.0 / Arduino-ESP32 4.0.0, firmware source unmodified.
- `protocol.h` parser: host-tested, 17 vectors:
  `cd host_test && g++ -std=c++11 -I../chessbot_firmware test_protocol.cpp -o t && ./t`
- NOT verified: anything on hardware. Wi-Fi name and password are empty
  (`chessbot_firmware.ino` lines 13-14), `HOME_MAX_STEPS` is 0 so `HOME`
  answers `ERR home_not_configured`, `HOME_DIR` is a TODO, and
  `pins_unverified.h` is the team's 2026-11-28 draft. `STOP` replies `OK` but
  does not interrupt a move in progress.
