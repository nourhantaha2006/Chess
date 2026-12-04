// Host test for protocol.h: g++ -std=c++11 -I../chessbot_firmware test_protocol.cpp -o t && ./t
#include <cstdio>
#include <cstring>
#include "protocol.h"
static int fails = 0;
static void expect(const char* line, CmdType t, const char* err, long a0 = 0, long a3 = 0) {
  char buf[128];
  strncpy(buf, line, sizeof buf);
  Cmd c = parse_line(buf);
  bool ok = c.type == t && ((err == nullptr && c.err == nullptr) || (err && c.err && !strcmp(err, c.err)));
  if (ok && !err && t == CMD_MOVE) ok = c.a[0] == a0 && c.a[3] == a3;
  if (!ok) { printf("FAIL: '%s'\n", line); fails++; }
}
int main() {
  expect("PING", CMD_PING, nullptr);
  expect("HOME", CMD_HOME, nullptr);
  expect("POS", CMD_POS, nullptr);
  expect("STOP", CMD_STOP, nullptr);
  expect("ENABLE 1", CMD_ENABLE, nullptr);
  expect("ENABLE 2", CMD_NONE, "unknown_command");
  expect("MOVE 1 -2 3 100", CMD_MOVE, nullptr, 1, 100);
  expect("MOVE -512 0 0 7\r\n", CMD_MOVE, nullptr, -512, 7);
  expect("MOVE 1 2 3 0", CMD_NONE, "bad_speed");
  expect("MOVE 1 2", CMD_NONE, "unknown_command");
  expect("MOVE a b c 5", CMD_NONE, "bad_number");
  expect("MOVE 1 2 3 4x", CMD_NONE, "bad_number");
  expect("GRIP 100 50", CMD_GRIP, nullptr);
  expect("GRIP 100 0", CMD_NONE, "bad_speed");
  expect("FOO", CMD_NONE, "unknown_command");
  expect("PING extra", CMD_NONE, "unknown_command");
  expect("", CMD_NONE, "empty");
  printf(fails ? "FAILED %d\n" : "ALL PASSED\n", fails);
  return fails != 0;
}
