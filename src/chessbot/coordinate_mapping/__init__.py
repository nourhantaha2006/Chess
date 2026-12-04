"""Mapping between chessboard squares and robot workspace coordinates.

Implemented and unit-tested in software (tests/test_coordinate_mapping.py).
The board pose in the robot frame is a config value the team must measure.
"""

from .board import (  # noqa: F401
    board_to_robot,
    indices_to_square,
    square_center_board_mm,
    square_center_robot_mm,
    square_to_indices,
)
