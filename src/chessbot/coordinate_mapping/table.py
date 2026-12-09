"""The 64-square table, built from three measured numbers.

You measure three things once:

    board.square_size_mm        side of one square
    board.pose.origin_x_mm      robot-frame x of the a1 corner
    board.pose.origin_y_mm      robot-frame y of the a1 corner
    board.pose.rotation_deg     how the board is turned in the robot frame

Every square centre follows from them:

    board frame  centre = ((file + 0.5) * s, (rank + 0.5) * s)
    robot frame  rotate by rotation_deg, then add the a1 corner

The joint angles are not a second table. Each square is solved with the same
inverse-kinematics call at the height you ask for. Adjacent squares are one
square size apart in a straight line, but the joint change is different for
every pair (a square next to the arm axis turns much more than one far out),
so the code solves each target instead of storing a step count per square.

No value here is measured. Missing config raises ConfigIncomplete naming what
is missing, and an unreachable square is reported on its row instead of
stopping the table.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from ..core.config import RobotConfig
from ..core.errors import Unreachable
from ..kinematics import inverse_cfg
from .board import square_center_board_mm, square_center_robot_mm

FILES = "abcdefgh"
RANKS = "12345678"


@dataclass(frozen=True)
class SquareTarget:
    """One square: centre in both frames, and the joint angles if solvable."""

    square: str
    board_xy_mm: Tuple[float, float]
    robot_xy_mm: Tuple[float, float]
    angles_deg: Optional[Tuple[float, float, float]] = None
    error: Optional[str] = None

    @property
    def reachable(self) -> bool:
        return self.angles_deg is not None


def all_squares() -> List[str]:
    """a1..h1, a2..h2, ... h8 - the order the table is printed in."""
    return [f + r for r in RANKS for f in FILES]


def adjacent_pairs() -> List[Tuple[str, str]]:
    """Every pair of squares that share an edge (horizontal and vertical)."""
    pairs: List[Tuple[str, str]] = []
    for r in RANKS:
        for i, f in enumerate(FILES[:-1]):
            pairs.append((f + r, FILES[i + 1] + r))
    for i, r in enumerate(RANKS[:-1]):
        for f in FILES:
            pairs.append((f + r, f + RANKS[i + 1]))
    return pairs


def square_centers_robot_mm(cfg: RobotConfig) -> Dict[str, Tuple[float, float]]:
    """The 64 centres in the robot frame. Needs the board pose only."""
    cfg.require("board")
    return {sq: square_center_robot_mm(sq, cfg) for sq in all_squares()}


def square_targets(
    cfg: RobotConfig, z_mm: float, elbow: str = "up"
) -> Dict[str, SquareTarget]:
    """The 64 squares with joint angles for a tool height of ``z_mm``.

    Needs the board pose and the arm geometry. A square the arm cannot reach
    keeps its row with ``error`` set and ``angles_deg`` None.
    """
    cfg.require("board", "arm")
    out: Dict[str, SquareTarget] = {}
    for sq, (x, y) in square_centers_robot_mm(cfg).items():
        bx, by = square_center_board_mm(sq, cfg.board.square_size_mm)
        try:
            q = inverse_cfg(x, y, z_mm, cfg, elbow=elbow)
        except Unreachable as exc:
            out[sq] = SquareTarget(sq, (bx, by), (x, y), None, str(exc))
        else:
            out[sq] = SquareTarget(sq, (bx, by), (x, y), q)
    return out


def max_adjacent_change_deg(
    targets: Dict[str, SquareTarget]
) -> Optional[Tuple[float, float, float]]:
    """Largest per-joint angle change between two squares that share an edge.

    Returns None when no pair has angles (nothing to compare).
    """
    worst = [0.0, 0.0, 0.0]
    seen = False
    for a, b in adjacent_pairs():
        qa, qb = targets[a].angles_deg, targets[b].angles_deg
        if qa is None or qb is None:
            continue
        seen = True
        for i in range(3):
            worst[i] = max(worst[i], abs(qa[i] - qb[i]))
    return tuple(worst) if seen else None  # type: ignore[return-value]
