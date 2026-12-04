"""Square <-> board-frame <-> robot-frame coordinate mapping (pure math)."""

from __future__ import annotations

import math
from typing import Tuple

from ..core.config import RobotConfig
from ..core.errors import PlanError


def square_to_indices(square: str) -> Tuple[int, int]:
    """'a1' -> (0, 0), 'h8' -> (7, 7). Raises PlanError on bad input."""
    if (
        not isinstance(square, str)
        or len(square) != 2
        or square[0] not in "abcdefgh"
        or square[1] not in "12345678"
    ):
        raise PlanError(f"invalid square: {square!r}")
    return ord(square[0]) - ord("a"), int(square[1]) - 1


def indices_to_square(file_idx: int, rank_idx: int) -> str:
    if not (0 <= file_idx < 8 and 0 <= rank_idx < 8):
        raise PlanError(f"indices off the board: {file_idx}, {rank_idx}")
    return "abcdefgh"[file_idx] + str(rank_idx + 1)


def square_center_board_mm(square: str, square_size_mm: float) -> Tuple[float, float]:
    """Centre of a square in the board frame (origin at the a1 corner)."""
    f, r = square_to_indices(square)
    return (f + 0.5) * square_size_mm, (r + 0.5) * square_size_mm


def board_to_robot(
    x_mm: float, y_mm: float, origin_x_mm: float, origin_y_mm: float, rotation_deg: float
) -> Tuple[float, float]:
    """Rotate by ``rotation_deg`` (counter-clockwise) then translate."""
    th = math.radians(rotation_deg)
    c, s = math.cos(th), math.sin(th)
    return origin_x_mm + x_mm * c - y_mm * s, origin_y_mm + x_mm * s + y_mm * c


def square_center_robot_mm(square: str, cfg: RobotConfig) -> Tuple[float, float]:
    """Centre of ``square`` in the robot frame. Needs board config values."""
    cfg.require("board")
    p = cfg.board.pose
    bx, by = square_center_board_mm(square, cfg.board.square_size_mm)
    return board_to_robot(bx, by, p.origin_x_mm, p.origin_y_mm, p.rotation_deg)
