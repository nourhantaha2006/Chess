"""High-level arm motion: waypoints -> joint steps -> ESP32 commands.

Tested against the simulated device only (tests/test_robot_control.py).
No real motor has been driven by this code.
"""

from .controller import RobotController  # noqa: F401
