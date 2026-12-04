"""Line protocol between the Python side and the ESP32 (see docs/PROTOCOL.md).

Text lines ending in ``\\n``. Requests and replies:

    PING                      -> OK PONG
    ENABLE <0|1>              -> OK
    HOME                      -> OK            (blocks until homing finished)
    MOVE <s0> <s1> <s2> <sps> -> OK            (absolute joint steps, step rate)
    GRIP <delta> <sps>        -> OK            (relative gripper motor steps)
    POS                       -> OK <s0> <s1> <s2>
    STOP                      -> OK
    any failure               -> ERR <reason>

The firmware parser (firmware/esp32/chessbot_firmware/protocol.h) implements
the same grammar and is host-tested against the same vectors.
"""

from __future__ import annotations

from typing import Protocol, Tuple

from ..core.errors import DeviceError


class Transport(Protocol):
    def request(self, line: str) -> str:
        """Send one request line, return the reply line (without newline)."""
        ...


def check_ok(reply: str) -> str:
    """Return the text after OK, or raise DeviceError."""
    reply = reply.strip()
    if reply == "OK":
        return ""
    if reply.startswith("OK "):
        return reply[3:]
    raise DeviceError(reply or "empty reply")


def fmt_move(s0: int, s1: int, s2: int, sps: float) -> str:
    return f"MOVE {int(s0)} {int(s1)} {int(s2)} {int(round(sps))}"


def fmt_grip(delta: int, sps: float) -> str:
    return f"GRIP {int(delta)} {int(round(sps))}"


def parse_pos(payload: str) -> Tuple[int, int, int]:
    parts = payload.split()
    if len(parts) != 3:
        raise DeviceError(f"bad POS reply: {payload!r}")
    return int(parts[0]), int(parts[1]), int(parts[2])
