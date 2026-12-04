import unittest

import chess

from chessbot.chess_engine import PieceAction, move_to_actions
from chessbot.core import ConfigIncomplete, RobotConfig, Unreachable
from chessbot.coordinate_mapping import square_center_robot_mm
from chessbot.motion_planning import check_reachable, plan_actions
from helpers import sim_config


class TestPlanner(unittest.TestCase):
    def setUp(self):
        self.cfg = sim_config()

    def test_pick_place_sequence_for_a_pawn_move(self):
        steps = plan_actions([PieceAction("move", "P", "e2", "e4")], self.cfg)
        kinds = [(s.kind, s.gripper) for s in steps]
        self.assertEqual(kinds, [("move", None), ("gripper", "open"), ("move", None),
                                 ("gripper", "close"), ("move", None), ("move", None),
                                 ("move", None), ("gripper", "open"), ("move", None)])
        src = square_center_robot_mm("e2", self.cfg)
        dst = square_center_robot_mm("e4", self.cfg)
        pts = [s.xyz for s in steps if s.kind == "move"]
        safe, grip = 120.0, 30.0
        self.assertEqual(pts[0], (src[0], src[1], safe))
        self.assertEqual(pts[1], (src[0], src[1], grip))
        self.assertEqual(pts[3], (dst[0], dst[1], safe))
        self.assertEqual(pts[4], (dst[0], dst[1], grip))

    def test_closing_only_while_gripper_is_down_and_travel_is_high(self):
        steps = plan_actions([PieceAction("move", "N", "g1", "f3")], self.cfg)
        z = None
        carrying = False
        for s in steps:
            if s.kind == "move":
                z = s.xyz[2]
                if carrying and (s.xyz[0], s.xyz[1]) != prev_xy:
                    self.assertEqual(z, 120.0)  # horizontal travel at safe height
                prev_xy = s.xyz[:2]
            elif s.gripper == "close":
                self.assertEqual(z, 40.0)
                carrying = True
            elif s.gripper == "open" and carrying:
                self.assertEqual(z, 40.0)
                carrying = False

    def test_capture_goes_to_discard_first(self):
        b = chess.Board("rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 2")
        acts = move_to_actions(b, chess.Move.from_uci("e4d5"))
        steps = plan_actions(acts, self.cfg)
        moves = [s.xyz for s in steps if s.kind == "move"]
        self.assertEqual(moves[4][:2], (200.0, 250.0))  # discard xy

    def test_every_legal_start_position_move_is_reachable(self):
        b = chess.Board()
        for m in b.legal_moves:
            steps = plan_actions(move_to_actions(b, m), self.cfg)
            check_reachable(steps, self.cfg)

    def test_promotion_needs_supply_config(self):
        b = chess.Board("1n2k3/P7/8/8/8/8/8/4K3 w - - 0 1")
        acts = move_to_actions(b, chess.Move.from_uci("a7a8q"))
        self.cfg.motion.promotion_supply_xy_mm.clear()
        with self.assertRaises(ConfigIncomplete):
            plan_actions(acts, self.cfg)

    def test_missing_dimensions_refuse_to_plan(self):
        with self.assertRaises(ConfigIncomplete):
            plan_actions([PieceAction("move", "P", "e2", "e4")], RobotConfig())

    def test_unreachable_detected(self):
        self.cfg.board.pose.origin_x_mm = 900.0
        steps = plan_actions([PieceAction("move", "P", "e2", "e4")], self.cfg)
        with self.assertRaises(Unreachable):
            check_reachable(steps, self.cfg)


if __name__ == "__main__":
    unittest.main()
