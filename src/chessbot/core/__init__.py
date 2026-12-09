"""Core shared types: configuration and errors.

Implemented and unit-tested in software (tests/test_config.py).
"""

from .config import (  # noqa: F401
    PIECE_TYPES,
    ArmConfig,
    BoardConfig,
    BoardPose,
    GripperConfig,
    MotionConfig,
    NetworkConfig,
    PinsConfig,
    RobotConfig,
    StepperAxis,
    SteppersConfig,
)
from .errors import (  # noqa: F401
    ChessBotError,
    ConfigIncomplete,
    ConfigInvalid,
    DeviceError,
    NotHomed,
    PlanError,
    TableInvalid,
    Unreachable,
    VerificationFailed,
)
