import json
import os
import unittest

from chessbot.core import ConfigIncomplete, ConfigInvalid, RobotConfig
from helpers import SIMULATION_ONLY_CONFIG, sim_config

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestConfig(unittest.TestCase):
    def test_default_config_reports_everything_unconfirmed_as_missing(self):
        missing = RobotConfig().missing()
        self.assertIn("arm.link1_mm", missing)
        self.assertIn("board.pose.origin_x_mm", missing)
        self.assertIn("steppers.axes[2].steps_per_rev", missing)
        self.assertIn("motion.grip_height_mm.K", missing)
        self.assertNotIn("board.square_size_mm", missing)  # confirmed 3.3 cm

    def test_require_raises_with_names(self):
        with self.assertRaises(ConfigIncomplete) as cm:
            RobotConfig().require("arm")
        self.assertIn("arm.link1_mm", cm.exception.missing)

    def test_complete_sim_config_passes(self):
        sim_config().require()

    def test_example_file_loads_and_is_incomplete(self):
        cfg = RobotConfig.load(os.path.join(ROOT, "config", "robot_config.example.json"))
        self.assertTrue(cfg.missing())
        self.assertFalse(cfg.pins.verified)
        self.assertEqual(cfg.pins.step, [25, 26, 27])

    def test_unknown_key_rejected(self):
        with self.assertRaises(ConfigInvalid):
            RobotConfig.from_dict({"arm": {"link_one": 1}})

    def test_validation_catches_nonsense(self):
        d = json.loads(json.dumps(SIMULATION_ONLY_CONFIG))
        d["motion"]["safe_height_mm"] = 10.0  # below grip heights
        with self.assertRaises(ConfigInvalid):
            RobotConfig.from_dict(d).require()
        d = json.loads(json.dumps(SIMULATION_ONLY_CONFIG))
        d["steppers"]["axes"][0]["microstepping"] = 3
        with self.assertRaises(ConfigInvalid):
            RobotConfig.from_dict(d).require()


if __name__ == "__main__":
    unittest.main()
