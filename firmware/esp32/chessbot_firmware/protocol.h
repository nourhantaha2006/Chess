// ChessBot line protocol parser. Pure C++ (no Arduino calls) so it can be
// compiled and tested on a PC. Grammar matches docs/PROTOCOL.md and
// src/chessbot/communication/sim_device.py.
// HOST-TESTED ONLY (parsing). Not tested on an ESP32.
#pragma once
#include <stdlib.h>
#include <string.h>

enum CmdType { CMD_NONE, CMD_PING, CMD_ENABLE, CMD_HOME, CMD_MOVE, CMD_GRIP, CMD_POS, CMD_STOP };

struct Cmd {
  CmdType type;
  long a[4];
  const char* err;  // nullptr when ok
};

static inline bool parse_long(const char* s, long* out) {
  if (!s || !*s) return false;
  char* end = nullptr;
  long v = strtol(s, &end, 10);
  if (*end != '\0') return false;
  *out = v;
  return true;
}

// Parses one line (modified in place, no trailing newline needed).
static inline Cmd parse_line(char* line) {
  Cmd c;
  c.type = CMD_NONE;
  c.err = nullptr;
  for (int i = 0; i < 4; i++) c.a[i] = 0;
  char* tok[6];
  int n = 0;
  char* save = nullptr;
  for (char* t = strtok_r(line, " \t\r\n", &save); t; t = strtok_r(nullptr, " \t\r\n", &save)) {
    if (n < 6) tok[n] = t;
    n++;
  }
  if (n == 0) { c.err = "empty"; return c; }
  if (n > 6) { c.err = "unknown_command"; return c; }
  const char* cmd = tok[0];
  int nargs = n - 1;
  int want = -1;
  if (!strcmp(cmd, "PING")) { c.type = CMD_PING; want = 0; }
  else if (!strcmp(cmd, "ENABLE")) { c.type = CMD_ENABLE; want = 1; }
  else if (!strcmp(cmd, "HOME")) { c.type = CMD_HOME; want = 0; }
  else if (!strcmp(cmd, "MOVE")) { c.type = CMD_MOVE; want = 4; }
  else if (!strcmp(cmd, "GRIP")) { c.type = CMD_GRIP; want = 2; }
  else if (!strcmp(cmd, "POS")) { c.type = CMD_POS; want = 0; }
  else if (!strcmp(cmd, "STOP")) { c.type = CMD_STOP; want = 0; }
  if (want < 0 || nargs != want) { c.type = CMD_NONE; c.err = "unknown_command"; return c; }
  for (int i = 0; i < want; i++) {
    if (!parse_long(tok[i + 1], &c.a[i])) { c.type = CMD_NONE; c.err = "bad_number"; return c; }
  }
  if (c.type == CMD_ENABLE && c.a[0] != 0 && c.a[0] != 1) { c.type = CMD_NONE; c.err = "unknown_command"; return c; }
  if (c.type == CMD_MOVE && c.a[3] <= 0) { c.type = CMD_NONE; c.err = "bad_speed"; return c; }
  if (c.type == CMD_GRIP && c.a[1] <= 0) { c.type = CMD_NONE; c.err = "bad_speed"; return c; }
  return c;
}
