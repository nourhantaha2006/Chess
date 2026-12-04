"""End-to-end orchestration: engine move -> plan -> execute -> verify.

Software path tested against the simulator. The observer (vision) is not
implemented; physical verification is therefore not exercised.
"""

from .orchestrator import BoardObserver, Orchestrator  # noqa: F401
