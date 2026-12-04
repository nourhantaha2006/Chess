"""High-level arm control: Cartesian waypoints -> joint steps -> device.

Needs config for geometry, steppers, motion and gripper. Tested against the
simulated device only; motor, driver and mechanical behaviour are unverified.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

from ..communication.protocol import Transport, check_ok, fmt_move, parse_pos
from ..core.config import RobotConfig
from ..core.errors import NotHomed
from ..gripper import Gripper
from ..kinematics import forward_cfg, inverse_cfg
from ..motion_planning import Step

Joints = Tuple[float, float, float]
XYZ = Tuple[float, float, float]


class RobotController:
    def __init__(self, transport: Transport, cfg: RobotConfig, elbow: str = "up"):
        cfg.require("board", "arm", "motion", "steppers", "gripper")
        self._t = transport
        self.cfg = cfg
        self.elbow = elbow
        self.gripper = Gripper(transport, cfg)
        self.position: Optional[XYZ] = None  # tool point, known only after home()

    # ---- angle <-> step conversion ------------------------------------
    def _steps_per_deg(self, i: int) -> float:
        ax = self.cfg.steppers.axes[i]
        return ax.steps_per_rev * ax.microstepping * ax.gear_ratio / 360.0

    def angles_to_steps(self, q_deg: Sequence[float]) -> Tuple[int, int, int]:
        out = []
        for i, q in enumerate(q_deg):
            ax = self.cfg.steppers.axes[i]
            out.append(int(round(ax.direction * (q - ax.home_angle_deg) * self._steps_per_deg(i))))
        return tuple(out)  # type: ignore[return-value]

    def steps_to_angles(self, steps: Sequence[int]) -> Joints:
        out = []
        for i, s in enumerate(steps):
            ax = self.cfg.steppers.axes[i]
            out.append(ax.home_angle_deg + ax.direction * s / self._steps_per_deg(i))
        return tuple(out)  # type: ignore[return-value]

    # ---- device commands ----------------------------------------------
    def home(self) -> None:
        check_ok(self._t.request("HOME"))
        home_q = [ax.home_angle_deg for ax in self.cfg.steppers.axes]
        self.position = forward_cfg(home_q, self.cfg)

    def read_steps(self) -> Tuple[int, int, int]:
        return parse_pos(check_ok(self._t.request("POS")))

    def _move_joints(self, q_deg: Joints) -> None:
        s = self.angles_to_steps(q_deg)
        check_ok(self._t.request(fmt_move(*s, self.cfg.motion.speed_steps_per_s)))

    def move_to(self, xyz: XYZ) -> None:
        """Straight Cartesian line from the current tool point to ``xyz``.

        Every intermediate point is solved with IK first; if any is
        unreachable nothing is sent.
        """
        if self.position is None:
            raise NotHomed("call home() before moving")
        p0 = self.position
        dist = math.dist(p0, xyz)
        n = max(1, math.ceil(dist / self.cfg.motion.max_segment_mm))
        qs: List[Joints] = []
        for k in range(1, n + 1):
            f = k / n
            pt = tuple(a + (b - a) * f for a, b in zip(p0, xyz))
            qs.append(inverse_cfg(*pt, self.cfg, elbow=self.elbow))
        for q in qs:
            self._move_joints(q)
        self.position = tuple(float(v) for v in xyz)  # type: ignore[assignment]

    def run(self, steps: List[Step]) -> None:
        for s in steps:
            if s.kind == "move":
                self.move_to(s.xyz)
            elif s.kind == "gripper":
                self.gripper.set(s.gripper)
            else:
                raise ValueError(f"unknown step kind {s.kind!r}")
