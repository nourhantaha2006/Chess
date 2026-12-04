import random
import unittest

import chess

from chessbot.chess_engine import (
    PieceAction, apply_actions, move_to_actions, piece_map, RandomEngine,
)
from chessbot.core import PlanError


def after(fen, uci):
    b = chess.Board(fen)
    m = chess.Move.from_uci(uci)
    return b, m


class TestActions(unittest.TestCase):
    def test_plain_move(self):
        b, m = after(chess.STARTING_FEN, "e2e4")
        self.assertEqual(move_to_actions(b, m), [PieceAction("move", "P", "e2", "e4")])

    def test_capture_removes_first(self):
        b, m = after("rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 2", "e4d5")
        acts = move_to_actions(b, m)
        self.assertEqual(acts[0], PieceAction("remove", "p", "d5"))
        self.assertEqual(acts[1], PieceAction("move", "P", "e4", "d5"))

    def test_en_passant_removes_the_right_square(self):
        b, m = after("rnbqkbnr/ppp1pppp/8/8/3pP3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 3", "d4e3")
        acts = move_to_actions(b, m)
        self.assertEqual(acts[0], PieceAction("remove", "P", "e4"))
        self.assertEqual(acts[1], PieceAction("move", "p", "d4", "e3"))

    def test_castling_moves_king_then_rook(self):
        b, m = after("r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1", "e1g1")
        self.assertEqual(move_to_actions(b, m), [
            PieceAction("move", "K", "e1", "g1"), PieceAction("move", "R", "h1", "f1")])
        b, m = after("r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R b KQkq - 0 1", "e8c8")
        self.assertEqual(move_to_actions(b, m), [
            PieceAction("move", "k", "e8", "c8"), PieceAction("move", "r", "a8", "d8")])

    def test_promotion_with_capture(self):
        b, m = after("1n2k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7b8q")
        self.assertEqual(move_to_actions(b, m), [
            PieceAction("remove", "n", "b8"),
            PieceAction("remove", "P", "a7"),
            PieceAction("place_promoted", "Q", "", "b8")])

    def test_illegal_move_rejected(self):
        b, m = after(chess.STARTING_FEN, "e2e5")
        with self.assertRaises(PlanError):
            move_to_actions(b, m)

    def test_apply_actions_detects_conflicts(self):
        pieces = {"e2": "P", "e4": "p"}
        with self.assertRaises(PlanError):
            apply_actions(pieces, [PieceAction("move", "P", "e2", "e4")])  # occupied
        with self.assertRaises(PlanError):
            apply_actions(pieces, [PieceAction("remove", "P", "e4")])  # wrong piece

    def test_special_moves_replay_to_python_chess_result(self):
        cases = [
            ("rnbqkbnr/ppp1pppp/8/8/3pP3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 3", "d4e3"),
            ("1n2k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7b8q"),
            ("1n2k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8n"),
            ("4k3/8/8/8/8/8/p7/1N2K3 b - - 0 1", "a2b1r"),
            ("r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1", "e1c1"),
        ]
        for fen, uci in cases:
            b, m = after(fen, uci)
            acts = move_to_actions(b, m)
            before = piece_map(b)
            b.push(m)
            self.assertEqual(apply_actions(before, acts), piece_map(b), uci)

    def test_random_games_physical_plan_matches_python_chess(self):
        """Every move of many random games, incl. castling/ep/promotion."""
        seen = set()
        for seed in range(60):
            eng = RandomEngine(seed)
            board = chess.Board()
            rng = random.Random(seed)
            for _ in range(160):
                if board.is_game_over():
                    break
                mv = eng.choose(board)
                acts = move_to_actions(board, mv)
                before = piece_map(board)
                if board.is_castling(mv):
                    seen.add("castle")
                if board.is_en_passant(mv):
                    seen.add("ep")
                if mv.promotion:
                    seen.add("promo")
                if board.is_capture(mv):
                    seen.add("capture")
                board.push(mv)
                self.assertEqual(apply_actions(before, acts), piece_map(board), mv.uci())
        self.assertTrue({"capture", "castle"} <= seen, seen)


if __name__ == "__main__":
    unittest.main()
