import math
import unittest

from chessbot.coordinate_mapping import square_center_board_mm, square_center_robot_mm
from chessbot.coordinate_mapping.table import (
    adjacent_pairs,
    all_squares,
    max_adjacent_change_deg,
    square_targets,
)
from chessbot.core import ConfigIncomplete, RobotConfig
from chessbot.kinematics import forward_cfg
from helpers import sim_config


def short_arm_config():
    """Simulation-only config with an arm that cannot reach the board."""
    cfg = sim_config()
    cfg.arm.link1_mm = 100.0
    cfg.arm.link2_mm = 100.0
    return cfg


class TestSquareTable(unittest.TestCase):
    def test_sixty_four_squares_in_board_order(self):
        squares = all_squares()
        self.assertEqual(len(squares), 64)
        self.assertEqual(len(set(squares)), 64)
        self.assertEqual(squares[0], "a1")
        self.assertEqual(squares[7], "h1")
        self.assertEqual(squares[-1], "h8")

    def test_a1_centre_uses_the_confirmed_square_size(self):
        # square size is the only confirmed dimension (3.3 cm)
        self.assertEqual(square_center_board_mm("a1", 33.0), (16.5, 16.5))
        self.assertEqual(square_center_board_mm("h8", 33.0), (247.5, 247.5))

    def test_table_needs_the_measured_board_pose(self):
        with self.assertRaises(ConfigIncomplete) as cm:
            square_targets(RobotConfig(), 120.0)
        self.assertIn("board.pose.origin_x_mm", cm.exception.missing)
        self.assertIn("board.pose.origin_y_mm", cm.exception.missing)
        self.assertIn("board.pose.rotation_deg", cm.exception.missing)

    def test_every_square_is_one_square_size_from_its_neighbour(self):
        cfg = sim_config()
        targets = square_targets(cfg, 120.0)
        self.assertEqual(len(targets), 64)
        self.assertEqual(len(adjacent_pairs()), 112)  # 8*7 horizontal + 8*7 vertical
        for a, b in adjacent_pairs():
            d = math.dist(targets[a].robot_xy_mm, targets[b].robot_xy_mm)
            self.assertAlmostEqual(d, 33.0, places=6, msg=f"{a}->{b}")

    def test_angles_reach_the_square_centre(self):
        cfg = sim_config()
        for square, t in square_targets(cfg, 120.0).items():
            self.assertIsNotNone(t.angles_deg, msg=f"{square}: {t.error}")
            pos = forward_cfg(t.angles_deg, cfg)
            self.assertLess(math.dist(pos, (*t.robot_xy_mm, 120.0)), 1e-6, msg=square)

    def test_angle_change_per_square_is_not_constant(self):
        # this is why the code solves each square instead of storing steps
        cfg = sim_config()
        targets = square_targets(cfg, 120.0)
        yaw = [
            abs(targets[a].angles_deg[0] - targets[b].angles_deg[0])
            for a, b in adjacent_pairs()
            if targets[a].angles_deg and targets[b].angles_deg
        ]
        self.assertGreater(max(yaw) - min(yaw), 1.0)
        worst = max_adjacent_change_deg(targets)
        self.assertAlmostEqual(worst[0], max(yaw), places=6)

    def test_unreachable_squares_are_reported_not_raised(self):
        targets = square_targets(short_arm_config(), 120.0)
        self.assertEqual(len(targets), 64)
        unreachable = [t for t in targets.values() if not t.reachable]
        self.assertTrue(unreachable)  # 100 mm links cannot span the board
        for t in unreachable:
            self.assertTrue(t.error)
            self.assertIn("mm from the shoulder", t.error)

    def test_robot_frame_centre_of_a1(self):
        cfg = sim_config()  # origin (150, -132), rotation 0
        self.assertEqual(square_center_robot_mm("a1", cfg), (166.5, -115.5))


if __name__ == "__main__":
    unittest.main()
