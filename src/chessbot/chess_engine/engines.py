"""Move sources for the robot.

``RandomEngine``  legal random moves; for simulation and tests only.
``UciEngine``     wraps a UCI engine binary such as Stockfish through
                  python-chess. NOT TESTED in this repo: no engine binary was
                  available when it was written.
"""

from __future__ import annotations

import random
from typing import Optional, Protocol

import chess
import chess.engine


class Engine(Protocol):
    def choose(self, board: chess.Board) -> chess.Move: ...


class RandomEngine:
    def __init__(self, seed: Optional[int] = None):
        self._rng = random.Random(seed)

    def choose(self, board: chess.Board) -> chess.Move:
        moves = sorted(board.legal_moves, key=lambda m: m.uci())
        if not moves:
            raise ValueError("no legal moves")
        return self._rng.choice(moves)


class UciEngine:
    """Stockfish or any UCI engine. Use as a context manager or call close()."""

    def __init__(self, path: str, think_time_s: float = 0.5):
        self._engine = chess.engine.SimpleEngine.popen_uci(path)
        self._limit = chess.engine.Limit(time=think_time_s)

    def choose(self, board: chess.Board) -> chess.Move:
        result = self._engine.play(board, self._limit)
        if result.move is None:
            raise ValueError("engine returned no move")
        return result.move

    def close(self) -> None:
        self._engine.quit()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
