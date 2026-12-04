"""TCP transport to the ESP32 over Wi-Fi.

Tested against the in-process simulator server only (localhost). NOT tested
against a real ESP32.
"""

from __future__ import annotations

import socket
from typing import Optional

from ..core.errors import DeviceError


class TcpTransport:
    def __init__(self, host: str, port: int, timeout_s: float = 10.0):
        self._host, self._port, self._timeout = host, port, timeout_s
        self._sock: Optional[socket.socket] = None
        self._buf = b""

    def connect(self) -> None:
        self._sock = socket.create_connection((self._host, self._port), self._timeout)
        self._sock.settimeout(self._timeout)
        self._buf = b""

    def close(self) -> None:
        if self._sock:
            self._sock.close()
            self._sock = None

    def request(self, line: str) -> str:
        if self._sock is None:
            self.connect()
        assert self._sock is not None
        try:
            self._sock.sendall((line.strip() + "\n").encode())
            while b"\n" not in self._buf:
                chunk = self._sock.recv(4096)
                if not chunk:
                    raise DeviceError("connection closed by device")
                self._buf += chunk
        except OSError as exc:
            self.close()
            raise DeviceError(f"link error: {exc}") from exc
        reply, _, self._buf = self._buf.partition(b"\n")
        return reply.decode("utf-8", "replace").strip()

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *exc):
        self.close()
