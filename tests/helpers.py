"""Test helpers.

SIMULATION_ONLY values below are made up so the software can be exercised.
They are NOT measurements of the real arm, board mount, motors or gripper and
must never be copied into a real config.
"""

from chessbot.core.config import RobotConfig

SIMULATION_ONLY_CONFIG = {
    "board": {
        "square_size_mm": 33.0,
        "pose": {"origin_x_mm": 150.0, "origin_y_mm": -132.0, "rotation_deg": 0.0},
    },
    "arm": {
        "link1_mm": 280.0,
        "link2_mm": 280.0,
        "shoulder_height_mm": 200.0,
        "joint_min_deg": [-180.0, -180.0, -180.0],
        "joint_max_deg": [180.0, 180.0, 180.0],
    },
    "motion": {
        "safe_height_mm": 120.0,
        "grip_height_mm": {"P": 30.0, "N": 40.0, "B": 45.0, "R": 35.0, "Q": 55.0, "K": 60.0},
        "discard_xy_mm": [200.0, 250.0],
        "promotion_supply_xy_mm": {"Q": [250.0, 260.0], "R": [280.0, 260.0],
                                   "B": [310.0, 260.0], "N": [340.0, 260.0]},
        "speed_steps_per_s": 800,
        "max_segment_mm": 5.0,
    },
    "steppers": {
        "axes": [
            {"steps_per_rev": 200, "microstepping": 16, "gear_ratio": 3.0,
             "direction": 1, "home_angle_deg": 0.0},
            {"steps_per_rev": 200, "microstepping": 16, "gear_ratio": 5.0,
             "direction": -1, "home_angle_deg": 90.0},
            {"steps_per_rev": 200, "microstepping": 16, "gear_ratio": 4.0,
             "direction": 1, "home_angle_deg": -150.0},
        ]
    },
    "gripper": {"travel_steps": 512, "steps_per_s": 300, "initial_state": "open"},
}


def sim_config() -> RobotConfig:
    import copy

    return RobotConfig.from_dict(copy.deepcopy(SIMULATION_ONLY_CONFIG))
