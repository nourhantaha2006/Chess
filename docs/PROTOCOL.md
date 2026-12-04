# Python <-> ESP32 protocol

Plain text lines ending in `\n`, over TCP (Wi-Fi). One request, one reply.

| Request | Reply | Meaning |
|---|---|---|
| `PING` | `OK PONG` | link check |
| `ENABLE <0\|1>` | `OK` | motor drivers off/on |
| `HOME` | `OK` | run homing on the limit switches |
| `MOVE <s0> <s1> <s2> <sps>` | `OK` | go to absolute joint step counts at `sps` steps/s |
| `GRIP <delta> <sps>` | `OK` | turn the gripper motor by `delta` steps (signed) |
| `POS` | `OK <s0> <s1> <s2>` | current step counts |
| `STOP` | `OK` | stop |

Errors: `ERR <reason>` with reason one of `empty`, `unknown_command`,
`bad_number`, `bad_speed`, `disabled`, `not_homed`, `out_of_range`,
`home_not_configured`, `home_timeout`.

Status: Python side and the simulated device are tested. The firmware parser
(`firmware/esp32/chessbot_firmware/protocol.h`) is host-tested with the same
examples. The firmware talking to real motors and Wi-Fi is NOT tested.
