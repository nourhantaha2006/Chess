"""Gripper driver (28BYJ-48 via ULN2003 on the ESP32).

The gripper has no position sensor in the documented design, so state is
tracked open-loop from ``gripper.initial_state``. A skipped step or stall is
not detectable here. Tested against the simulator only.
"""

from __future__ import annotations

from ..communication.protocol import Transport, check_ok, fmt_grip
from ..core.config import RobotConfig
from ..core.errors import ChessBotError


class Gripper:
    def __init__(self, transport: Transport, cfg: RobotConfig):
        cfg.require("gripper")
        self._t = transport
        self._travel = int(cfg.gripper.travel_steps)
        self._sps = float(cfg.gripper.steps_per_s)
        self.state: str = cfg.gripper.initial_state  # 'open' | 'closed'

    def open(self) -> None:
        self._go("open", -self._travel)

    def close(self) -> None:
        self._go("closed", self._travel)

    def set(self, state: str) -> None:
        if state == "open":
            self.open()
        elif state in ("close", "closed"):
            self.close()
        else:
            raise ChessBotError(f"unknown gripper state {state!r}")

    def _go(self, target: str, delta: int) -> None:
        if self.state == target:
            return
        check_ok(self._t.request(fmt_grip(delta, self._sps)))
        self.state = target
