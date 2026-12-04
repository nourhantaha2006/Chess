"""Command line entry points.

    python -m chessbot.integration.cli check-config CONFIG.json
    python -m chessbot.integration.cli simulate CONFIG.json [--plies N] [--seed S]

``simulate`` runs random-engine moves through the full software stack against
the SIMULATED device. It never touches hardware. A real-hardware `play` command
is deliberately not provided until the hardware path has been tested.
"""

from __future__ import annotations

import argparse
import sys

import chess

from ..chess_engine import RandomEngine
from ..communication import LoopbackTransport
from ..core.config import RobotConfig
from ..core.errors import ConfigIncomplete
from ..robot_control import RobotController
from .orchestrator import Orchestrator


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="chessbot")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check-config")
    c.add_argument("config")
    s = sub.add_parser("simulate")
    s.add_argument("config")
    s.add_argument("--plies", type=int, default=10)
    s.add_argument("--seed", type=int, default=0)
    a = p.parse_args(argv)

    cfg = RobotConfig.load(a.config)
    missing = cfg.missing()
    if a.cmd == "check-config":
        if missing:
            print("INCOMPLETE. Missing values:")
            for m in missing:
                print("  -", m)
            return 1
        cfg.validate()
        print("Config complete and consistent.")
        return 0

    try:
        cfg.require()
    except ConfigIncomplete as exc:
        print(exc)
        return 1
    ctl = RobotController(LoopbackTransport(), cfg)
    ctl.home()
    orch = Orchestrator(RandomEngine(a.seed), ctl, cfg)
    board = chess.Board()
    for _ in range(a.plies):
        if board.is_game_over():
            break
        mv = orch.play_turn(board)
        print(mv.uci())
    print("SIMULATION ONLY. Final FEN:", board.fen())
    return 0


if __name__ == "__main__":
    sys.exit(main())
