"""Exceptions shared across ChessBot."""

from __future__ import annotations

from typing import Iterable


class ChessBotError(Exception):
    """Base class for ChessBot errors."""


class ConfigIncomplete(ChessBotError):
    """Required configuration values (dimensions, specs) were not supplied.

    ChessBot never guesses physical values. Code that needs one raises this
    error and lists exactly which values are missing.
    """

    def __init__(self, missing: Iterable[str]):
        self.missing = sorted(set(missing))
        super().__init__(
            "Missing required config values: " + ", ".join(self.missing)
        )


class ConfigInvalid(ChessBotError):
    """A configuration value is present but not usable."""


class Unreachable(ChessBotError):
    """A target point cannot be reached by the arm model or joint limits."""


class PlanError(ChessBotError):
    """A physical move plan is inconsistent with the board state."""


class DeviceError(ChessBotError):
    """The controller (ESP32 or simulator) rejected or failed a command."""


class NotHomed(ChessBotError):
    """A motion was requested before the arm was homed."""


class TableInvalid(ChessBotError):
    """The measured square table is missing an entry or belongs to another setup."""


class VerificationFailed(ChessBotError):
    """The observed board does not match the expected board after a move."""
