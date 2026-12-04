// UNVERIFIED pin map from the team's ChatGPT project (2026-11-28).
// NOT checked against the real wiring. Verify every pin before powering motors.
// Note: GPIO 34/35/36 are input-only on ESP32 (fine for limit switches, but
// they have no internal pull-ups: external pull resistors are needed).
#pragma once
#define PINS_VERIFIED 0
static const int PIN_STEP[3] = {25, 26, 27};
static const int PIN_DIR[3] = {16, 17, 18};
static const int PIN_ENABLE = 19;
static const int PIN_LIMIT[3] = {34, 35, 36};
static const int PIN_GRIP[4] = {32, 33, 21, 22};  // ULN2003 IN1..IN4
