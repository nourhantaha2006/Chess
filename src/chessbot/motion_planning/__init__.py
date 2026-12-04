"""Pick-and-place move planning from piece actions to gripper waypoints.

Tested in software with simulation-only geometry (tests/test_motion_planning.py).
"""

from .planner import Step, check_reachable, plan_actions  # noqa: F401
