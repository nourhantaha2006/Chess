"""Measured square table: the numbers written down in the lab.

This is the mode for a sub-team that does not use inverse kinematics. The arm is
moved over the centre of a square, the three stepper positions are read from the
device, and those steps are stored here, one entry per square, with the height
the measurement was taken at.

    python -m chessbot.integration.cli record config.json e4 --height 120
    python -m chessbot.integration.cli goto   config.json e4

Every step value is counted from HOME (0 steps = the limit switch), so the table
describes one mechanical setup and nothing else. The file stores a fingerprint
of that setup (home angle, direction and steps per degree of each axis) and
refuses to be used against a different one.

Sparse grid: a whole row plus a whole column (8 + 8 measurements) is enough for
all 64 squares. A square that was not measured is filled from them:

    steps(file, rank) = steps(file, R) + steps(C, rank) - steps(C, R)

with R the measured rank and C the measured file. That is exact on the measured
lines and an approximation between them, because it treats the change along a
file as the same on every rank. If there is no full row and column but the four
corners exist, the same idea is applied bilinearly.

Nothing in this module measures anything or invents a number.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

from ..core.config import RobotConfig
from ..core.errors import TableInvalid

FILES = "abcdefgh"
RANKS = "12345678"
ALL_SQUARES: List[str] = [f + r for r in RANKS for f in FILES]
CORNERS = ("a1", "h1", "a8", "h8")

Steps = Tuple[int, int, int]

FILE_HEADER = (
    "Measured square table. One entry per square: steps = the three stepper "
    "positions counted from HOME, height_mm = the height the measurement was "
    "taken at. Written by `record`; it can also be typed by hand."
)


@dataclass(frozen=True)
class TableEntry:
    square: str
    steps: Steps
    height_mm: float
    measured_at: Optional[str] = None


def fingerprint(cfg: RobotConfig) -> dict:
    """The mechanical setup a measurement is valid for."""
    cfg.require("steppers")
    axes = cfg.steppers.axes
    return {
        "home_angle_deg": [a.home_angle_deg for a in axes],
        "direction": [a.direction for a in axes],
        "steps_per_deg": [
            round(a.steps_per_rev * a.microstepping * a.gear_ratio / 360.0, 6) for a in axes
        ],
    }


def check_square(square: str) -> None:
    if (
        not isinstance(square, str)
        or len(square) != 2
        or square[0] not in FILES
        or square[1] not in RANKS
    ):
        raise TableInvalid(f"{square!r} is not a square (a1..h8)")


class MeasuredTable:
    def __init__(
        self,
        entries: Optional[Dict[str, TableEntry]] = None,
        setup_fingerprint: Optional[dict] = None,
        source: Optional[str] = None,
    ):
        self.entries: Dict[str, TableEntry] = dict(entries or {})
        self.setup_fingerprint = setup_fingerprint
        self.source = source

    # ---- file ----------------------------------------------------------
    @classmethod
    def load(cls, path: str) -> "MeasuredTable":
        if not os.path.exists(path):
            raise TableInvalid(f"no measured table at {path}. Record a square first.")
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        entries: Dict[str, TableEntry] = {}
        for square, raw in (data.get("squares") or {}).items():
            check_square(square)
            steps = raw.get("steps")
            if not isinstance(steps, list) or len(steps) != 3:
                raise TableInvalid(f"{square}: steps must be three numbers")
            if raw.get("height_mm") is None:
                raise TableInvalid(f"{square}: height_mm is missing")
            entries[square] = TableEntry(
                square,
                tuple(int(s) for s in steps),  # type: ignore[arg-type]
                float(raw["height_mm"]),
                raw.get("measured_at"),
            )
        return cls(entries, data.get("fingerprint"), path)

    def save(self, path: str) -> None:
        squares = {}
        for square in sorted(self.entries):
            e = self.entries[square]
            row = {"steps": list(e.steps), "height_mm": e.height_mm}
            if e.measured_at:
                row["measured_at"] = e.measured_at
            squares[square] = row
        data = {"_README": FILE_HEADER, "fingerprint": self.setup_fingerprint, "squares": squares}
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=False)
            fh.write("\n")

    # ---- writing -------------------------------------------------------
    def record(
        self,
        square: str,
        steps: Sequence[int],
        height_mm: float,
        cfg: RobotConfig,
        now: Optional[str] = None,
    ) -> TableEntry:
        check_square(square)
        if len(steps) != 3:
            raise TableInvalid("steps must be three numbers (yaw, shoulder, elbow)")
        entry = TableEntry(
            square,
            tuple(int(s) for s in steps),  # type: ignore[arg-type]
            float(height_mm),
            now or datetime.now().astimezone().isoformat(timespec="seconds"),
        )
        self.entries[square] = entry
        self.setup_fingerprint = fingerprint(cfg)
        return entry

    def clear(self, square: Optional[str] = None) -> int:
        if square is None:
            n = len(self.entries)
            self.entries.clear()
            return n
        check_square(square)
        if square not in self.entries:
            raise TableInvalid(f"{square} is not in the table")
        del self.entries[square]
        return 1

    # ---- using ---------------------------------------------------------
    def check(self, cfg: RobotConfig) -> None:
        """Refuse a table recorded for a different mechanical setup."""
        if not self.setup_fingerprint:
            return  # typed by hand: nothing to compare against
        now = fingerprint(cfg)
        problems = []
        for key in ("home_angle_deg", "direction", "steps_per_deg"):
            was = self.setup_fingerprint.get(key) or []
            for i, (old, new) in enumerate(zip(was, now[key])):
                if old is None or new is None:
                    continue
                if abs(float(old) - float(new)) > 1e-6:
                    problems.append(f"{key}[{i}] was {old}, config now {new}")
        if problems:
            raise TableInvalid(
                "the measured table was recorded for a different setup ("
                + "; ".join(problems)
                + "). Every step in it is counted from the old home, so the table is "
                "invalid. Re-record it, or put the old values back."
            )

    def resolve(self, square: str) -> Tuple[Steps, str]:
        """Steps for ``square`` and how they were obtained."""
        check_square(square)
        entry = self.entries.get(square)
        if entry is not None:
            return entry.steps, "measured"
        rank, file = square[1], square[0]
        row, col = self.complete_rank(), self.complete_file()
        if row and col:
            r, c = self.entries[file + row], self.entries[col + rank]
            corner = self.entries[col + row]
            steps = tuple(r.steps[i] + c.steps[i] - corner.steps[i] for i in range(3))
            return steps, f"interpolated from rank {row} and file {col}"  # type: ignore[return-value]
        if all(s in self.entries for s in CORNERS):
            f = FILES.index(file) / 7.0
            k = RANKS.index(rank) / 7.0
            a1, h1, a8, h8 = (self.entries[s].steps for s in CORNERS)
            steps = tuple(
                round(
                    (1 - f) * (1 - k) * a1[i]
                    + f * (1 - k) * h1[i]
                    + (1 - f) * k * a8[i]
                    + f * k * h8[i]
                )
                for i in range(3)
            )
            return steps, "interpolated from the four corners"  # type: ignore[return-value]
        raise TableInvalid(
            f"{square} is not in the measured table and cannot be interpolated. "
            "Measure it, or measure all 8 squares of one rank and all 8 of one file "
            "(16 measurements cover the other 62 squares)."
        )

    def height_for(self, square: str) -> Optional[float]:
        entry = self.entries.get(square)
        return None if entry is None else entry.height_mm

    # ---- inspection ----------------------------------------------------
    def complete_rank(self) -> Optional[str]:
        for r in RANKS:
            if all(f + r in self.entries for f in FILES):
                return r
        return None

    def complete_file(self) -> Optional[str]:
        for f in FILES:
            if all(f + r in self.entries for r in RANKS):
                return f
        return None

    def has_corners(self) -> bool:
        return all(s in self.entries for s in CORNERS)

    def summary(self) -> dict:
        return {
            "measured": len(self.entries),
            "complete_rank": self.complete_rank(),
            "complete_file": self.complete_file(),
            "corners": self.has_corners(),
            "source": self.source,
        }
