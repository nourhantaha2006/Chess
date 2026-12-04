import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import chess

from chessbot.chess_engine import RandomEngine
from chessbot.communication import LoopbackTransport, SimDevice
from chessbot.core import VerificationFailed
from chessbot.integration import Orchestrator
from chessbot.integration.cli import main as cli_main
from chessbot.robot_control import RobotController
from helpers import SIMULATION_ONLY_CONFIG, sim_config


class Obs:
    def __init__(self, fen):
        self.fen = fen

    def observe_placement(self):
        return self.fen


def build(seed=0):
    cfg = sim_config()
    dev = SimDevice()
    ctl = RobotController(LoopbackTransport(dev), cfg)
    ctl.home()
    return cfg, dev, ctl, Orchestrator(RandomEngine(seed), ctl, cfg)


class TestIntegration(unittest.TestCase):
    def test_full_simulated_games_complete_without_errors(self):
        for seed in range(6):
            cfg, dev, ctl, orch = build(seed)
            board = chess.Board()
            plies = 0
            while not board.is_game_over() and plies < 120:
                orch.play_turn(board)
                plies += 1
            self.assertGreaterEqual(plies, 20)
            self.assertIn(ctl.gripper.state, ("open",))
            # arm always finishes a turn at safe height with gripper open
            self.assertEqual(ctl.position[2], 120.0)

    def test_plan_turn_moves_nothing(self):
        cfg, dev, ctl, orch = build()
        n = len(dev.history)
        orch.plan_turn(chess.Board(), chess.Move.from_uci("g1f3"))
        self.assertEqual(len(dev.history), n)

    def test_verification_mismatch_raises(self):
        cfg, dev, ctl, _ = build()
        orch = Orchestrator(RandomEngine(0), ctl, cfg, observer=Obs(chess.STARTING_FEN.split()[0]))
        with self.assertRaises(VerificationFailed):
            orch.execute_move(chess.Board(), chess.Move.from_uci("e2e4"))

    def test_verification_match_passes(self):
        cfg, dev, ctl, _ = build()
        after = chess.Board()
        after.push_uci("e2e4")
        orch = Orchestrator(RandomEngine(0), ctl, cfg, observer=Obs(after.board_fen()))
        orch.execute_move(chess.Board(), chess.Move.from_uci("e2e4"))

    def test_cli_check_config_and_simulate(self):
        with tempfile.TemporaryDirectory() as d:
            ok = os.path.join(d, "ok.json")
            with open(ok, "w") as fh:
                json.dump(SIMULATION_ONLY_CONFIG, fh)
            empty = os.path.join(d, "empty.json")
            with open(empty, "w") as fh:
                fh.write("{}")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(cli_main(["check-config", ok]), 0)
                self.assertEqual(cli_main(["check-config", empty]), 1)
                self.assertEqual(cli_main(["simulate", ok, "--plies", "6"]), 0)
                self.assertEqual(cli_main(["simulate", empty]), 1)
            out = buf.getvalue()
            self.assertIn("arm.link1_mm", out)
            self.assertIn("SIMULATION ONLY", out)


if __name__ == "__main__":
    unittest.main()
