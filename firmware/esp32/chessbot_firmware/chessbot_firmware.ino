// ChessBot ESP32 firmware. *** NOT TESTED ON HARDWARE. ***
// Only protocol.h parsing is host-tested (firmware/esp32/host_test).
// Everything below that talks to pins is unverified draft code.
//
// Missing on purpose (needs the user's measured values, not invented here):
//  - Wi-Fi credentials, homing direction/limit-switch polarity, max speeds.
// Fill the CONFIG section before use.
#include <WiFi.h>
#include "protocol.h"
#include "pins_unverified.h"

// ---- CONFIG (fill in) ----
const char* WIFI_SSID = "";      // TODO
const char* WIFI_PASS = "";      // TODO
const uint16_t TCP_PORT = 5000;  // choose; must match network.port in the Python config
const bool LIMIT_ACTIVE_LOW = true;   // TODO verify with real switches
const int HOME_DIR[3] = {-1, -1, -1}; // TODO verify direction toward each switch
const long HOME_MAX_STEPS = 0;        // TODO: 0 means homing refuses to run
// --------------------------

WiFiServer server(TCP_PORT);
long pos[3] = {0, 0, 0};
bool homed = false, enabled = true;
static const uint8_t SEQ[8][4] = {{1,0,0,0},{1,1,0,0},{0,1,0,0},{0,1,1,0},{0,0,1,0},{0,0,1,1},{0,0,0,1},{1,0,0,1}};
int seqIdx = 0;

void stepAxis(int ax, int dir, long sps) {
  digitalWrite(PIN_DIR[ax], dir > 0 ? HIGH : LOW);
  digitalWrite(PIN_STEP[ax], HIGH);
  delayMicroseconds(5);
  digitalWrite(PIN_STEP[ax], LOW);
  delayMicroseconds(1000000L / sps);
}

bool limitHit(int ax) {
  bool v = digitalRead(PIN_LIMIT[ax]);
  return LIMIT_ACTIVE_LOW ? !v : v;
}

const char* doHome() {
  if (HOME_MAX_STEPS <= 0) return "ERR home_not_configured";
  for (int ax = 0; ax < 3; ax++) {
    long n = 0;
    while (!limitHit(ax)) {
      if (n++ > HOME_MAX_STEPS) return "ERR home_timeout";
      stepAxis(ax, HOME_DIR[ax], 500);
    }
    pos[ax] = 0;
  }
  homed = true;
  return "OK";
}

// Moves all axes with a simple Bresenham so they finish together.
void doMove(const long t[3], long sps) {
  long d[3], a[3], maxn = 0;
  int dir[3];
  for (int i = 0; i < 3; i++) {
    d[i] = t[i] - pos[i];
    dir[i] = d[i] >= 0 ? 1 : -1;
    a[i] = labs(d[i]);
    if (a[i] > maxn) maxn = a[i];
  }
  long err[3] = {0, 0, 0};
  for (long k = 0; k < maxn; k++) {
    for (int i = 0; i < 3; i++) {
      err[i] += a[i];
      if (err[i] >= maxn) {
        err[i] -= maxn;
        digitalWrite(PIN_DIR[i], dir[i] > 0 ? HIGH : LOW);
        digitalWrite(PIN_STEP[i], HIGH);
        delayMicroseconds(5);
        digitalWrite(PIN_STEP[i], LOW);
        pos[i] += dir[i];
      }
    }
    delayMicroseconds(1000000L / sps);
  }
}

void doGrip(long delta, long sps) {
  int dir = delta >= 0 ? 1 : -1;
  for (long k = 0; k < labs(delta); k++) {
    seqIdx = (seqIdx + dir + 8) % 8;
    for (int j = 0; j < 4; j++) digitalWrite(PIN_GRIP[j], SEQ[seqIdx][j]);
    delayMicroseconds(1000000L / sps);
  }
  for (int j = 0; j < 4; j++) digitalWrite(PIN_GRIP[j], LOW);  // de-energise coils
}

void handleLine(WiFiClient& cl, char* line) {
  Cmd c = parse_line(line);
  if (c.err) { cl.printf("ERR %s\n", c.err); return; }
  switch (c.type) {
    case CMD_PING: cl.print("OK PONG\n"); break;
    case CMD_ENABLE:
      enabled = c.a[0] == 1;
      digitalWrite(PIN_ENABLE, enabled ? LOW : HIGH);  // driver enable is usually active low: verify
      cl.print("OK\n");
      break;
    case CMD_HOME:
      if (!enabled) { cl.print("ERR disabled\n"); break; }
      cl.printf("%s\n", doHome());
      break;
    case CMD_MOVE:
      if (!enabled) { cl.print("ERR disabled\n"); break; }
      if (!homed) { cl.print("ERR not_homed\n"); break; }
      doMove(c.a, c.a[3]);
      cl.print("OK\n");
      break;
    case CMD_GRIP:
      if (!enabled) { cl.print("ERR disabled\n"); break; }
      doGrip(c.a[0], c.a[1]);
      cl.print("OK\n");
      break;
    case CMD_POS: cl.printf("OK %ld %ld %ld\n", pos[0], pos[1], pos[2]); break;
    case CMD_STOP: cl.print("OK\n"); break;
    default: cl.print("ERR unknown_command\n");
  }
}

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < 3; i++) {
    pinMode(PIN_STEP[i], OUTPUT);
    pinMode(PIN_DIR[i], OUTPUT);
    pinMode(PIN_LIMIT[i], INPUT);
  }
  for (int j = 0; j < 4; j++) pinMode(PIN_GRIP[j], OUTPUT);
  pinMode(PIN_ENABLE, OUTPUT);
  digitalWrite(PIN_ENABLE, LOW);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) delay(300);
  server.begin();
  Serial.println(WiFi.localIP());
}

void loop() {
  WiFiClient cl = server.available();
  if (!cl) return;
  char buf[96];
  int n = 0;
  while (cl.connected()) {
    if (!cl.available()) continue;
    char ch = cl.read();
    if (ch == '\n') {
      buf[n] = 0;
      handleLine(cl, buf);
      n = 0;
    } else if (n < (int)sizeof(buf) - 1) {
      buf[n++] = ch;
    }
  }
}
