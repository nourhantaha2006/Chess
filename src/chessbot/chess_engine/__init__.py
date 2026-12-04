"""Chess engine integration and move decomposition.

Tested in software: move -> physical actions (tests/test_actions.py).
Not tested: UciEngine (no engine binary available in the build environment).
The previous engine implementation was never provided; this module wraps
python-chess and an external UCI engine instead of rewriting one.
"""

from .actions import PieceAction, apply_actions, move_to_actions, piece_map  # noqa: F401
from .engines import Engine, RandomEngine, UciEngine  # noqa: F401
