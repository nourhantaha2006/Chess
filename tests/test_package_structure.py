"""Structural test: every planned chessbot submodule exists and imports.

This is a real check of the initialized skeleton, not a feature test.
"""

import importlib
import unittest

SUBMODULES = [
    "core",
    "vision",
    "chess_engine",
    "robot_model",
    "coordinate_mapping",
    "kinematics",
    "motion_planning",
    "robot_control",
    "gripper",
    "communication",
    "integration",
    "mobile_base",
]


class TestPackageStructure(unittest.TestCase):
    def test_top_level_package_imports(self):
        pkg = importlib.import_module("chessbot")
        self.assertTrue(hasattr(pkg, "__version__"))

    def test_all_submodules_import(self):
        for name in SUBMODULES:
            with self.subTest(module=name):
                importlib.import_module(f"chessbot.{name}")


if __name__ == "__main__":
    unittest.main()
