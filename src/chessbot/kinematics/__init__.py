"""Forward and inverse kinematics for the arm.

Implemented for an ASSUMED yaw + shoulder + elbow model and tested in software
with simulation-only geometry. NOT verified against the assembled arm.
"""

from ..core.config import RobotConfig
from .planar_arm import forward, inverse  # noqa: F401


def forward_cfg(q_deg, cfg: RobotConfig):
    cfg.require("arm")
    a = cfg.arm
    return forward(q_deg, a.link1_mm, a.link2_mm, a.shoulder_height_mm)


def inverse_cfg(x, y, z, cfg: RobotConfig, elbow: str = "up"):
    cfg.require("arm")
    a = cfg.arm
    return inverse(
        x, y, z, a.link1_mm, a.link2_mm, a.shoulder_height_mm, elbow,
        a.joint_min_deg, a.joint_max_deg,
    )
