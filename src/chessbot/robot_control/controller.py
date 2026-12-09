"""High-level arm control: Cartesian waypoints -> joint steps -> device.

Needs config for geometry, steppers, motion and gripper. Tested against the
simulated device only; motor, driver and mechanical behaviour are unverified.

Three steppers drive the arm (base yaw, shoulder, elbow); the gripper is a
separate motor on its own driver. ``angles_to_steps`` is the only place where
a joint angle becomes motor steps, so a measured ``steps_per_deg`` is applied
the same way for every command.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

from ..communication.protocol import Transport, check_ok, fmt_move, parse_pos
from ..core.config import RobotConfig
from ..core.errors import ConfigIncomplete, NotHomed
from ..gripper import Gripper
from ..kinematics import forward_cfg, inverse_cfg
from ..motion_planning import Step

Joints = Tuple[float, float, float]
XYZ = Tuple[float, float, float]

# Config sections each kind of motion needs. The step rate
# (motion.speed_steps_per_s) is checked where a move is built, so a command
# does not have to fill heights and grip points it never uses.
ARM_SECTIONS = ("board", "arm", "steppers")
JOINT_SECTIONS = ("steppers",)
FULL_SECTIONS = ("board", "arm", "steppers", "gripper")


class RobotController:
    def __init__(
        self,
        transport: Transport,
        cfg: RobotConfig,
        elbow: str = "up",
        required: Sequence[str] = FULL_SECTIONS,
    ):
        """``required`` narrows the config sections this controller needs.

        A single-joint move only needs the stepper and motion values, so it can
        run before the board pose and link lengths are measured.
        """
        self._required = tuple(required)
        cfg.require(*self._required)
        self._t = transport
        self.cfg = cfg
        self.elbow = elbow
        self._gripper: Optional[Gripper] = None
        if "gripper" in self._required:
            self._gripper = Gripper(transport, cfg)
        self.position: Optional[XYZ] = None  # tool point, known only after home()

    @property
    def gripper(self) -> Gripper:
        if self._gripper is None:
            self._gripper = Gripper(self._t, self.cfg)
        return self._gripper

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
        """Drive every joint to its limit switch; steps become 0 = home."""
        check_ok(self._t.request("HOME"))
        if self.cfg.missing("arm"):
            # Homing worked, but the tool point cannot be computed without the
            # link lengths, so no Cartesian move may follow yet.
            self.position = None
            return
        home_q = [ax.home_angle_deg for ax in self.cfg.steppers.axes]
        self.position = forward_cfg(home_q, self.cfg)

    def read_steps(self) -> Tuple[int, int, int]:
        return parse_pos(check_ok(self._t.request("POS")))

    def read_angles(self) -> Joints:
        return self.steps_to_angles(self.read_steps())

    def _move_joints(self, q_deg: Joints) -> None:
        sps = self.cfg.motion.speed_steps_per_s
        if sps is None:
            raise ConfigIncomplete(["motion.speed_steps_per_s"])
        s = self.angles_to_steps(q_deg)
        check_ok(self._t.request(fmt_move(*s, sps)))

    def set_joint(self, index: int, angle_deg: float) -> Joints:
        """Move ONE joint to an absolute model angle, holding the other two.

        The other joints keep the steps they report, so this works before the
        board pose and link lengths are measured. Home first: angles are
        counted from the limit switch.
        """
        if not 0 <= index <= 2:
            raise ValueError("joint index must be 0, 1 or 2")
        q = list(self.read_angles())
        q[index] = float(angle_deg)
        self._move_joints(tuple(q))  # type: ignore[arg-type]
        return tuple(q)  # type: ignore[return-value]

    def move_steps(self, steps: Sequence[int]) -> None:
        """Send absolute joint steps straight to the device.

        Used by the measured-table mode: the numbers came from the arm itself,
        so no kinematics is involved. The tool position is recomputed only when
        the arm geometry is known.
        """
        sps = self.cfg.motion.speed_steps_per_s
        if sps is None:
            raise ConfigIncomplete(["motion.speed_steps_per_s"])
        if len(steps) != 3:
            raise ValueError("move_steps needs three step values")
        check_ok(self._t.request(fmt_move(*[int(s) for s in steps], sps)))
        self.position = None if self.cfg.missing("arm") else forward_cfg(
            self.steps_to_angles(steps), self.cfg
        )

    def move_to(self, xyz: XYZ) -> None:
        """Straight Cartesian line from the current tool point to ``xyz``.

        Every intermediate point is solved with IK first; if any is
        unreachable nothing is sent.
        """
        if self.position is None:
            raise NotHomed(
                "the tool position is unknown: home() first and measure the arm "
                "geometry before a Cartesian move"
            )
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
