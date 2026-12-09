"""Mapping between chessboard squares and robot workspace coordinates.

Implemented and unit-tested in software (tests/test_coordinate_mapping.py,
tests/test_square_table.py). The board pose in the robot frame is a config
value the team must measure; nothing here guesses it.
"""

from .board import (  # noqa: F401
    board_to_robot,
    indices_to_square,
    square_center_board_mm,
    square_center_robot_mm,
    square_to_indices,
)
from .measured_table import MeasuredTable, TableEntry  # noqa: F401
from .table import (  # noqa: F401
    SquareTarget,
    adjacent_pairs,
    all_squares,
    max_adjacent_change_deg,
    square_centers_robot_mm,
    square_targets,
)
