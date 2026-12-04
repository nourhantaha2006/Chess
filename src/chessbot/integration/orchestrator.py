"""One robot turn: choose a move, plan it, check it, execute it, verify.

``observer`` is optional and is whatever the vision module will eventually
provide: an object with ``observe_placement() -> str`` returning the FEN
piece-placement field. Vision is intentionally not implemented here.
"""

from __future__ import annotations

from typing import Optional, Protocol

import chess

from ..chess_engine import Engine, apply_actions, move_to_actions, piece_map
from ..core.config import RobotConfig
from ..core.errors import PlanError, VerificationFailed
from ..motion_planning import check_reachable, plan_actions
from ..robot_control import RobotController


class BoardObserver(Protocol):
    def observe_placement(self) -> str: ...


class Orchestrator:
    def __init__(
        self,
        engine: Engine,
        controller: RobotController,
        cfg: RobotConfig,
        observer: Optional[BoardObserver] = None,
    ):
        self.engine, self.controller, self.cfg, self.observer = engine, controller, cfg, observer

    def plan_turn(self, board: chess.Board, move: chess.Move):
        """Plan and software-check a move without moving anything."""
        actions = move_to_actions(board, move)
        after = board.copy()
        after.push(move)
        if apply_actions(piece_map(board), actions) != piece_map(after):
            raise PlanError(f"plan for {move.uci()} does not reproduce the board")
        steps = plan_actions(actions, self.cfg)
        check_reachable(steps, self.cfg, elbow=self.controller.elbow)
        return actions, steps

    def play_turn(self, board: chess.Board) -> chess.Move:
        """Engine move for the side to play; executes it; updates ``board``."""
        move = self.engine.choose(board)
        self.execute_move(board, move)
        return move

    def execute_move(self, board: chess.Board, move: chess.Move) -> None:
        _, steps = self.plan_turn(board, move)
        self.controller.run(steps)
        board.push(move)
        if self.observer is not None:
            seen = self.observer.observe_placement()
            expected = board.board_fen()
            if seen != expected:
                raise VerificationFailed(f"expected {expected}, observed {seen}")
