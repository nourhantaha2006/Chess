"""Software simulation of the ESP32 device, speaking the same protocol.

SIMULATION ONLY. It tracks step counts and gripper travel; it does not model
motors, friction, missed steps or timing. Passing tests against it says
nothing about real hardware.
"""

from __future__ import annotations

import socket
import socketserver
import threading
from typing import List, Optional, Tuple


class SimDevice:
    def __init__(self, max_abs_steps: int = 10_000_000):
        self.pos = [0, 0, 0]
        self.gripper_pos = 0  # net signed motor steps commanded
        self.enabled = True
        self.homed = False
        self.max_abs_steps = max_abs_steps
        self.history: List[str] = []

    def handle(self, line: str) -> str:
        line = line.strip()
        self.history.append(line)
        parts = line.split()
        if not parts:
            return "ERR empty"
        cmd, args = parts[0], parts[1:]
        try:
            if cmd == "PING" and not args:
                return "OK PONG"
            if cmd == "ENABLE" and len(args) == 1 and args[0] in ("0", "1"):
                self.enabled = args[0] == "1"
                return "OK"
            if cmd == "HOME" and not args:
                if not self.enabled:
                    return "ERR disabled"
                self.pos = [0, 0, 0]
                self.homed = True
                return "OK"
            if cmd == "MOVE" and len(args) == 4:
                if not self.enabled:
                    return "ERR disabled"
                if not self.homed:
                    return "ERR not_homed"
                s = [int(a) for a in args[:3]]
                sps = int(args[3])
                if sps <= 0:
                    return "ERR bad_speed"
                if any(abs(v) > self.max_abs_steps for v in s):
                    return "ERR out_of_range"
                self.pos = s
                return "OK"
            if cmd == "GRIP" and len(args) == 2:
                if not self.enabled:
                    return "ERR disabled"
                delta, sps = int(args[0]), int(args[1])
                if sps <= 0:
                    return "ERR bad_speed"
                self.gripper_pos += delta
                return "OK"
            if cmd == "POS" and not args:
                return "OK {} {} {}".format(*self.pos)
            if cmd == "STOP" and not args:
                return "OK"
        except ValueError:
            return "ERR bad_number"
        return "ERR unknown_command"


class LoopbackTransport:
    """In-process transport straight into a SimDevice."""

    def __init__(self, device: Optional[SimDevice] = None):
        self.device = device or SimDevice()

    def request(self, line: str) -> str:
        return self.device.handle(line)


class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        for raw in self.rfile:
            reply = self.server.device.handle(raw.decode("utf-8", "replace"))  # type: ignore[attr-defined]
            self.wfile.write((reply + "\n").encode())


class SimTcpServer:
    """Serve a SimDevice over TCP on localhost (for transport tests)."""

    def __init__(self, device: Optional[SimDevice] = None, host: str = "127.0.0.1", port: int = 0):
        self.device = device or SimDevice()
        self._srv = socketserver.ThreadingTCPServer((host, port), _Handler)
        self._srv.daemon_threads = True
        self._srv.device = self.device  # type: ignore[attr-defined]
        self._thread = threading.Thread(target=self._srv.serve_forever, daemon=True)

    @property
    def address(self) -> Tuple[str, int]:
        return self._srv.server_address  # type: ignore[return-value]

    def start(self) -> "SimTcpServer":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._srv.shutdown()
        self._srv.server_close()
