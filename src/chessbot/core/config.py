"""Robot configuration.

Every physical value that is NOT confirmed is ``None`` by default. Code that
needs a value calls ``RobotConfig.require(...)`` and gets a ``ConfigIncomplete``
error naming what is missing. Nothing here invents a dimension or a spec.

Confirmed value included as a default:
    board.square_size_mm = 33.0  (3.3 cm, confirmed by the user, 2026-11-22)

Software-only defaults (design choices, not hardware facts):
    motion.max_segment_mm = 5.0

Conventions (documented in docs/KINEMATICS.md):
    * Board frame: origin at the a1 corner of the playing area, +x along
      files a->h, +y along ranks 1->8, units mm.
    * Robot frame: origin on the base yaw axis at board-surface height,
      +z up, units mm.
    * ``board.pose`` places the board frame in the robot frame.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, fields, is_dataclass
from typing import Dict, List, Optional, get_type_hints

from .errors import ConfigIncomplete, ConfigInvalid

PIECE_TYPES = ("P", "N", "B", "R", "Q", "K")
VALID_MICROSTEPS = (1, 2, 4, 8, 16, 32)  # DRV8825 supports full to 1/32 step


@dataclass
class BoardPose:
    """Robot-frame position of the board's a1 corner and board rotation."""

    origin_x_mm: Optional[float] = None
    origin_y_mm: Optional[float] = None
    rotation_deg: Optional[float] = None


@dataclass
class BoardConfig:
    square_size_mm: Optional[float] = 33.0  # confirmed by the user 2026-11-22
    pose: BoardPose = field(default_factory=BoardPose)


@dataclass
class ArmConfig:
    """Arm geometry for the ASSUMED yaw + shoulder + elbow model.

    The model is an assumption until checked against the assembled arm.
    """

    link1_mm: Optional[float] = None  # shoulder axis to elbow axis
    link2_mm: Optional[float] = None  # elbow axis to the gripper tip point
    shoulder_height_mm: Optional[float] = None  # shoulder axis above board surface
    joint_min_deg: Optional[List[float]] = None  # [yaw, shoulder, elbow]
    joint_max_deg: Optional[List[float]] = None


@dataclass
class MotionConfig:
    safe_height_mm: Optional[float] = None  # travel height of the gripper tip
    grip_height_mm: Dict[str, float] = field(default_factory=dict)  # by P/N/B/R/Q/K
    discard_xy_mm: Optional[List[float]] = None  # robot-frame drop point for captures
    promotion_supply_xy_mm: Dict[str, List[float]] = field(default_factory=dict)
    speed_steps_per_s: Optional[float] = None  # joint step rate used for MOVE
    max_segment_mm: float = 5.0  # software choice: Cartesian interpolation step


@dataclass
class StepperAxis:
    steps_per_rev: Optional[int] = None  # motor full steps per motor revolution
    microstepping: Optional[int] = None  # 1,2,4,8,16 or 32 (DRV8825 mode pins)
    gear_ratio: Optional[float] = None  # motor revolutions per joint revolution
    direction: Optional[int] = None  # +1 or -1: sign of steps for +angle
    home_angle_deg: Optional[float] = None  # joint angle when the limit switch trips


@dataclass
class SteppersConfig:
    axes: List[StepperAxis] = field(
        default_factory=lambda: [StepperAxis(), StepperAxis(), StepperAxis()]
    )


@dataclass
class GripperConfig:
    travel_steps: Optional[int] = None  # signed motor steps from open to closed
    steps_per_s: Optional[float] = None
    initial_state: Optional[str] = None  # "open" or "closed" at power-up


@dataclass
class TableConfig:
    """How a square's joint steps are obtained.

    mode "ik"       solve every square with inverse kinematics (needs the board
                    pose and the arm geometry)
    mode "measured" read the measured square table (needs the stepper values
                    and the table file only)
    mode "auto"     measured when the table file exists, ik when it does not
    """

    mode: Optional[str] = "auto"
    path: Optional[str] = None  # relative to the config file


@dataclass
class NetworkConfig:
    host: Optional[str] = None
    port: Optional[int] = None
    timeout_s: float = 10.0


@dataclass
class PinsConfig:
    """GPIO map from the team's ChatGPT project draft (2026-11-28).

    UNVERIFIED. Not checked against the wired hardware. The firmware reads its
    own copy in firmware/esp32/chessbot_firmware/pins_unverified.h.
    """

    verified: bool = False
    step: List[int] = field(default_factory=lambda: [25, 26, 27])
    dir: List[int] = field(default_factory=lambda: [16, 17, 18])
    enable: int = 19
    limit_switch: List[int] = field(default_factory=lambda: [34, 35, 36])
    gripper_uln2003: List[int] = field(default_factory=lambda: [32, 33, 21, 22])


@dataclass
class RobotConfig:
    board: BoardConfig = field(default_factory=BoardConfig)
    arm: ArmConfig = field(default_factory=ArmConfig)
    motion: MotionConfig = field(default_factory=MotionConfig)
    steppers: SteppersConfig = field(default_factory=SteppersConfig)
    gripper: GripperConfig = field(default_factory=GripperConfig)
    table: TableConfig = field(default_factory=TableConfig)
    network: NetworkConfig = field(default_factory=NetworkConfig)
    pins: PinsConfig = field(default_factory=PinsConfig)

    # ---- loading -------------------------------------------------------
    @classmethod
    def from_dict(cls, data: dict) -> "RobotConfig":
        return _build(cls, data)

    @classmethod
    def load(cls, path: str) -> "RobotConfig":
        with open(path, "r", encoding="utf-8") as fh:
            return cls.from_dict(json.load(fh))

    # ---- completeness --------------------------------------------------
    def missing(self, *sections: str) -> List[str]:
        """Names of required values still unset, limited to ``sections``.

        With no sections, every section except ``pins`` and ``network`` is
        checked. ``network`` is only needed for a TCP link.
        """
        names = sections or ("board", "arm", "motion", "steppers", "gripper")
        out: List[str] = []
        for name in names:
            if not hasattr(self, name):
                raise ValueError(f"unknown config section: {name}")
            _collect_missing(getattr(self, name), name, out)
        if "motion" in names:
            for p in PIECE_TYPES:
                if p not in self.motion.grip_height_mm:
                    out.append(f"motion.grip_height_mm.{p}")
            out = [m for m in out if m != "motion.grip_height_mm"]
        return sorted(set(out))

    def missing_values(self, *names: str) -> List[str]:
        """Missing among these exact dotted names, e.g. 'motion.safe_height_mm'.

        Use when a command needs one value out of a section rather than the
        whole section (a joint move needs the step rate, not the grip heights).
        """
        missing = set(self.missing())
        return [n for n in names if n in missing]

    def require(self, *sections: str) -> None:
        missing = self.missing(*sections)
        if missing:
            raise ConfigIncomplete(missing)
        self.validate(*sections)

    # ---- validation (values present but nonsensical) -------------------
    def validate(self, *sections: str) -> None:
        names = sections or ("board", "arm", "motion", "steppers", "gripper")
        bad: List[str] = []
        if "board" in names and self.board.square_size_mm is not None:
            if self.board.square_size_mm <= 0:
                bad.append("board.square_size_mm must be > 0")
        if "arm" in names:
            a = self.arm
            for n in ("link1_mm", "link2_mm"):
                v = getattr(a, n)
                if v is not None and v <= 0:
                    bad.append(f"arm.{n} must be > 0")
            for n in ("joint_min_deg", "joint_max_deg"):
                v = getattr(a, n)
                if v is not None and len(v) != 3:
                    bad.append(f"arm.{n} needs 3 values [yaw, shoulder, elbow]")
            if a.joint_min_deg and a.joint_max_deg and len(a.joint_min_deg) == len(
                a.joint_max_deg
            ):
                for i, (lo, hi) in enumerate(zip(a.joint_min_deg, a.joint_max_deg)):
                    if lo >= hi:
                        bad.append(f"arm joint {i}: min must be < max")
        if "motion" in names:
            m = self.motion
            if m.safe_height_mm is not None and m.grip_height_mm:
                if m.safe_height_mm <= max(m.grip_height_mm.values()):
                    bad.append("motion.safe_height_mm must be above every grip height")
            if m.max_segment_mm <= 0:
                bad.append("motion.max_segment_mm must be > 0")
            if m.speed_steps_per_s is not None and m.speed_steps_per_s <= 0:
                bad.append("motion.speed_steps_per_s must be > 0")
        if "steppers" in names:
            for i, ax in enumerate(self.steppers.axes):
                if ax.microstepping is not None and ax.microstepping not in VALID_MICROSTEPS:
                    bad.append(f"steppers.axes[{i}].microstepping must be in {VALID_MICROSTEPS}")
                if ax.direction is not None and ax.direction not in (1, -1):
                    bad.append(f"steppers.axes[{i}].direction must be 1 or -1")
                if ax.steps_per_rev is not None and ax.steps_per_rev <= 0:
                    bad.append(f"steppers.axes[{i}].steps_per_rev must be > 0")
                if ax.gear_ratio is not None and ax.gear_ratio <= 0:
                    bad.append(f"steppers.axes[{i}].gear_ratio must be > 0")
        if "table" in names:
            if self.table.mode is not None and self.table.mode not in ("ik", "measured", "auto"):
                bad.append("table.mode must be 'ik', 'measured' or 'auto'")
        if "gripper" in names:
            g = self.gripper
            if g.initial_state is not None and g.initial_state not in ("open", "closed"):
                bad.append("gripper.initial_state must be 'open' or 'closed'")
            if g.travel_steps is not None and g.travel_steps == 0:
                bad.append("gripper.travel_steps must be non-zero")
            if g.steps_per_s is not None and g.steps_per_s <= 0:
                bad.append("gripper.steps_per_s must be > 0")
        if bad:
            raise ConfigInvalid("; ".join(bad))


def _collect_missing(obj, prefix: str, out: List[str]) -> None:
    if is_dataclass(obj):
        for f in fields(obj):
            _collect_missing(getattr(obj, f.name), f"{prefix}.{f.name}", out)
    elif isinstance(obj, list) and obj and is_dataclass(obj[0]):
        for i, item in enumerate(obj):
            _collect_missing(item, f"{prefix}[{i}]", out)
    elif obj is None:
        out.append(prefix)
    elif isinstance(obj, dict) and not obj and prefix.endswith("grip_height_mm"):
        out.append(prefix)


def _build(cls, data: dict):
    if not isinstance(data, dict):
        raise ConfigInvalid(f"expected an object for {cls.__name__}")
    hints = get_type_hints(cls)
    known = {f.name for f in fields(cls)}
    kwargs = {}
    for key, value in data.items():
        if key.startswith("_"):  # comment keys
            continue
        if key not in known:
            raise ConfigInvalid(f"unknown config key '{key}' in {cls.__name__}")
        t = hints[key]
        if is_dataclass(t):
            value = _build(t, value)
        elif cls is SteppersConfig and key == "axes":
            value = [_build(StepperAxis, a) for a in value]
        kwargs[key] = value
    return cls(**kwargs)
