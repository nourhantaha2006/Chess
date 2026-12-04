"""Forward / inverse kinematics for the ASSUMED yaw + shoulder + elbow arm.

ASSUMPTION (must be checked against the assembled arm, see docs/KINEMATICS.md):
    joint 0  yaw about the vertical axis through the robot-frame origin
    joint 1  shoulder, rotating link 1 in the vertical plane
    joint 2  elbow, rotating link 2 relative to link 1
    tool point = end of link 2 (the gripper tip). Tool orientation is not
    controlled by this model.

Angles (degrees):
    q0 = atan2(y, x)
    q1 = elevation of link 1 above horizontal (+ is up)
    q2 = angle of link 2 relative to link 1 in the same plane (+ is counter-
         clockwise in the (r, z) plane, r = horizontal distance from the axis)
These are model angles. The offset between them and the physical joint zero is
handled by ``steppers.axes[i].home_angle_deg``.

Pure math, tested with simulation-only geometry in tests/test_kinematics.py.
"""

from __future__ import annotations

import math
from typing import Optional, Sequence, Tuple

from ..core.errors import Unreachable

EPS = 1e-9


def forward(
    q_deg: Sequence[float], link1_mm: float, link2_mm: float, shoulder_height_mm: float
) -> Tuple[float, float, float]:
    """Joint angles (deg) -> tool point (x, y, z) mm in the robot frame."""
    q0, q1, q2 = (math.radians(a) for a in q_deg)
    r = link1_mm * math.cos(q1) + link2_mm * math.cos(q1 + q2)
    z = shoulder_height_mm + link1_mm * math.sin(q1) + link2_mm * math.sin(q1 + q2)
    return r * math.cos(q0), r * math.sin(q0), z


def inverse(
    x: float,
    y: float,
    z: float,
    link1_mm: float,
    link2_mm: float,
    shoulder_height_mm: float,
    elbow: str = "up",
    joint_min_deg: Optional[Sequence[float]] = None,
    joint_max_deg: Optional[Sequence[float]] = None,
) -> Tuple[float, float, float]:
    """Tool point (mm) -> joint angles (deg).

    ``elbow='up'`` puts the elbow above the line from shoulder to tool
    (q2 <= 0); ``'down'`` is the mirror solution (q2 >= 0).
    Raises ``Unreachable`` when the point is outside the arm's reach or the
    solution violates the given joint limits.
    """
    if elbow not in ("up", "down"):
        raise ValueError("elbow must be 'up' or 'down'")
    r = math.hypot(x, y)
    dz = z - shoulder_height_mm
    d2 = r * r + dz * dz
    d = math.sqrt(d2)
    max_reach = link1_mm + link2_mm
    min_reach = abs(link1_mm - link2_mm)
    if d > max_reach + EPS or d < min_reach - EPS:
        raise Unreachable(
            f"point ({x:.1f}, {y:.1f}, {z:.1f}) is {d:.1f} mm from the shoulder; "
            f"arm reaches {min_reach:.1f}..{max_reach:.1f} mm"
        )
    c = (d2 - link1_mm**2 - link2_mm**2) / (2.0 * link1_mm * link2_mm)
    c = max(-1.0, min(1.0, c))
    s = math.sqrt(max(0.0, 1.0 - c * c))
    if elbow == "up":
        s = -s
    q2 = math.atan2(s, c)
    q1 = math.atan2(dz, r) - math.atan2(link2_mm * s, link1_mm + link2_mm * c)
    q0 = math.atan2(y, x) if r > EPS else 0.0
    q = (math.degrees(q0), math.degrees(q1), math.degrees(q2))
    q = tuple(_wrap(a) for a in q)  # type: ignore[assignment]
    if joint_min_deg is not None and joint_max_deg is not None:
        for i, (a, lo, hi) in enumerate(zip(q, joint_min_deg, joint_max_deg)):
            if a < lo - EPS or a > hi + EPS:
                raise Unreachable(
                    f"joint {i} needs {a:.1f} deg, outside limits [{lo}, {hi}]"
                )
    return q  # type: ignore[return-value]


def _wrap(a: float) -> float:
    """Wrap an angle to (-180, 180]."""
    a = (a + 180.0) % 360.0 - 180.0
    return 180.0 if a == -180.0 else a
