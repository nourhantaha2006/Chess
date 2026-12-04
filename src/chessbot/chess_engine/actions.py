"""Turn a chess move into the physical piece actions the robot must perform.

Pure logic on top of python-chess. Handles captures, en passant, castling and
promotion. ``apply_actions`` replays the actions on a piece map so a plan can
be checked against python-chess before the arm moves.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import chess

from ..core.errors import PlanError


@dataclass(frozen=True)
class PieceAction:
    """One pick-and-place unit.

    kind:
        'move'           piece at from_sq goes to to_sq
        'remove'         piece at from_sq goes to the discard spot
        'place_promoted' a new piece (from the promotion supply) goes to to_sq
    piece: python-chess symbol, case = colour ('P' white pawn, 'q' black queen)
    """

    kind: str
    piece: str
    from_sq: str = ""
    to_sq: str = ""


def move_to_actions(board: chess.Board, move: chess.Move) -> List[PieceAction]:
    """Actions, in order, that make the physical board match ``board.push(move)``."""
    if move not in board.legal_moves:
        raise PlanError(f"illegal move {move.uci()} in {board.fen()}")
    piece = board.piece_at(move.from_square)
    assert piece is not None
    from_sq = chess.square_name(move.from_square)
    to_sq = chess.square_name(move.to_square)
    actions: List[PieceAction] = []

    if board.is_castling(move):
        rank = from_sq[1]
        if chess.square_file(move.to_square) > chess.square_file(move.from_square):
            rook_from, rook_to = "h" + rank, "f" + rank
        else:
            rook_from, rook_to = "a" + rank, "d" + rank
        rook = board.piece_at(chess.parse_square(rook_from))
        assert rook is not None
        actions.append(PieceAction("move", piece.symbol(), from_sq, to_sq))
        actions.append(PieceAction("move", rook.symbol(), rook_from, rook_to))
        return actions

    if board.is_en_passant(move):
        cap_sq = to_sq[0] + from_sq[1]
        cap = board.piece_at(chess.parse_square(cap_sq))
        assert cap is not None
        actions.append(PieceAction("remove", cap.symbol(), cap_sq))
    elif board.is_capture(move):
        cap = board.piece_at(move.to_square)
        assert cap is not None
        actions.append(PieceAction("remove", cap.symbol(), to_sq))

    if move.promotion:
        promoted = chess.Piece(move.promotion, piece.color).symbol()
        actions.append(PieceAction("remove", piece.symbol(), from_sq))
        actions.append(PieceAction("place_promoted", promoted, "", to_sq))
    else:
        actions.append(PieceAction("move", piece.symbol(), from_sq, to_sq))
    return actions


def piece_map(board: chess.Board) -> Dict[str, str]:
    return {chess.square_name(sq): p.symbol() for sq, p in board.piece_map().items()}


def apply_actions(pieces: Dict[str, str], actions: List[PieceAction]) -> Dict[str, str]:
    """Replay actions on a {square: symbol} map. Raises PlanError on any conflict."""
    out = dict(pieces)
    for a in actions:
        if a.kind == "remove":
            if out.get(a.from_sq) != a.piece:
                raise PlanError(f"remove: {a.piece} not on {a.from_sq}")
            del out[a.from_sq]
        elif a.kind == "move":
            if out.get(a.from_sq) != a.piece:
                raise PlanError(f"move: {a.piece} not on {a.from_sq}")
            if a.to_sq in out:
                raise PlanError(f"move: {a.to_sq} is occupied")
            del out[a.from_sq]
            out[a.to_sq] = a.piece
        elif a.kind == "place_promoted":
            if a.to_sq in out:
                raise PlanError(f"place_promoted: {a.to_sq} is occupied")
            out[a.to_sq] = a.piece
        else:
            raise PlanError(f"unknown action kind {a.kind!r}")
    return out
