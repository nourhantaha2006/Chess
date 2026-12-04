"""Pick-and-place planning: PieceActions -> gripper tip waypoints.

Travel happens at ``motion.safe_height_mm`` so pieces clear other pieces;
the user must set that height above the tallest piece (not known here).
Every height, the discard point and the promotion supply points come from
config. Missing values raise ConfigIncomplete.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from ..chess_engine.actions import PieceAction
from ..coordinate_mapping import square_center_robot_mm
from ..core.config import RobotConfig
from ..core.errors import ConfigIncomplete, PlanError, Unreachable
from ..kinematics import inverse_cfg


@dataclass(frozen=True)
class Step:
    """kind 'move': go to xyz. kind 'gripper': set gripper to 'open'/'close'."""

    kind: str
    xyz: Optional[Tuple[float, float, float]] = None
    gripper: Optional[str] = None


def _move(x, y, z) -> Step:
    return Step("move", (float(x), float(y), float(z)))


def _grip(state: str) -> Step:
    return Step("gripper", gripper=state)


def _pick_place(src_xy, dst_xy, grip_z, safe_z) -> List[Step]:
    sx, sy = src_xy
    dx, dy = dst_xy
    return [
        _move(sx, sy, safe_z),
        _grip("open"),
        _move(sx, sy, grip_z),
        _grip("close"),
        _move(sx, sy, safe_z),
        _move(dx, dy, safe_z),
        _move(dx, dy, grip_z),
        _grip("open"),
        _move(dx, dy, safe_z),
    ]


def plan_actions(actions: List[PieceAction], cfg: RobotConfig) -> List[Step]:
    """Waypoint list for ``actions``. Raises ConfigIncomplete if values are unset."""
    cfg.require("board", "arm", "motion")
    m = cfg.motion
    safe_z = m.safe_height_mm
    steps: List[Step] = []
    for a in actions:
        ptype = a.piece.upper()
        grip_z = m.grip_height_mm[ptype]
        if a.kind == "move":
            steps += _pick_place(
                square_center_robot_mm(a.from_sq, cfg),
                square_center_robot_mm(a.to_sq, cfg),
                grip_z,
                safe_z,
            )
        elif a.kind == "remove":
            steps += _pick_place(
                square_center_robot_mm(a.from_sq, cfg), tuple(m.discard_xy_mm), grip_z, safe_z
            )
        elif a.kind == "place_promoted":
            supply = m.promotion_supply_xy_mm.get(ptype)
            if supply is None:
                raise ConfigIncomplete([f"motion.promotion_supply_xy_mm.{ptype}"])
            steps += _pick_place(
                tuple(supply), square_center_robot_mm(a.to_sq, cfg), grip_z, safe_z
            )
        else:
            raise PlanError(f"unknown action kind {a.kind!r}")
    return steps


def check_reachable(steps: List[Step], cfg: RobotConfig, elbow: str = "up") -> None:
    """Run IK on every waypoint. Raises Unreachable naming the first bad one."""
    for i, s in enumerate(steps):
        if s.kind == "move":
            try:
                inverse_cfg(*s.xyz, cfg, elbow=elbow)
            except Unreachable as exc:
                raise Unreachable(f"step {i}: {exc}") from exc
