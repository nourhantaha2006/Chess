import math
import unittest

from chessbot.coordinate_mapping import (
    board_to_robot, indices_to_square, square_center_board_mm,
    square_center_robot_mm, square_to_indices,
)
from chessbot.core import ConfigIncomplete, PlanError, RobotConfig
from helpers import sim_config


class TestMapping(unittest.TestCase):
    def test_indices_roundtrip_all_squares(self):
        for f in range(8):
            for r in range(8):
                self.assertEqual(square_to_indices(indices_to_square(f, r)), (f, r))

    def test_corners(self):
        self.assertEqual(square_to_indices("a1"), (0, 0))
        self.assertEqual(square_to_indices("h8"), (7, 7))

    def test_bad_square(self):
        for bad in ("i1", "a9", "a", "a10", "", None):
            with self.assertRaises(PlanError):
                square_to_indices(bad)

    def test_board_frame_centres(self):
        self.assertEqual(square_center_board_mm("a1", 33.0), (16.5, 16.5))
        x, y = square_center_board_mm("h8", 33.0)
        self.assertAlmostEqual(x, 7.5 * 33)
        self.assertAlmostEqual(y, 7.5 * 33)

    def test_rotation_and_translation(self):
        x, y = board_to_robot(10, 0, 100, 50, 90)
        self.assertAlmostEqual(x, 100, places=9)
        self.assertAlmostEqual(y, 60, places=9)
        x, y = board_to_robot(10, 20, 0, 0, 0)
        self.assertEqual((x, y), (10, 20))

    def test_adjacent_squares_are_one_square_apart(self):
        cfg = sim_config()
        cfg.board.pose.rotation_deg = 37.0
        a = square_center_robot_mm("c3", cfg)
        for nb in ("d3", "c4"):
            self.assertAlmostEqual(math.dist(a, square_center_robot_mm(nb, cfg)), 33.0, places=9)

    def test_needs_pose_in_config(self):
        with self.assertRaises(ConfigIncomplete):
            square_center_robot_mm("e4", RobotConfig())


if __name__ == "__main__":
    unittest.main()
