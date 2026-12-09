import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from chessbot.communication import LoopbackTransport, SimDevice
from chessbot.coordinate_mapping import square_center_robot_mm
from chessbot.core import RobotConfig
from chessbot.integration.cli import main as cli_main
from chessbot.kinematics import inverse_cfg
from chessbot.robot_control import RobotController
from helpers import SIMULATION_ONLY_CONFIG

BOARD_ONLY = {
    "board": {
        "square_size_mm": 33.0,
        "pose": {"origin_x_mm": 150.0, "origin_y_mm": -132.0, "rotation_deg": 0.0},
    }
}


class CliCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = self._tmp.name
        self.sim = self.write("sim.json", SIMULATION_ONLY_CONFIG)
        self.board_only = self.write("board.json", BOARD_ONLY)
        self.blank = self.write("blank.json", {})
        self.dev = SimDevice()
        self.transport = LoopbackTransport(self.dev)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, data):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        return path

    def run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(argv, transport=self.transport)
        return code, buf.getvalue()

    def moves(self):
        return [h for h in self.dev.history if h.startswith("MOVE")]


class TestCheckConfig(CliCase):
    def test_blank_config_lists_missing_values_and_blocks_commands(self):
        code, out = self.run_cli(["check-config", self.blank])
        self.assertEqual(code, 1)
        self.assertIn("INCOMPLETE", out)
        self.assertIn("board.pose.origin_x_mm", out)
        self.assertIn("Commands still blocked:", out)

    def test_complete_sim_config_passes(self):
        code, out = self.run_cli(["check-config", self.sim])
        self.assertEqual(code, 0)
        self.assertIn("Config complete", out)


class TestSquares(CliCase):
    def test_board_only_config_prints_64_centres_without_angles(self):
        code, out = self.run_cli(["squares", self.board_only])
        self.assertEqual(code, 0)
        rows = [ln for ln in out.splitlines() if ln[:2] in ("a1", "h8", "e4")]
        self.assertEqual(len(rows), 3)
        self.assertIn("not shown", out)
        self.assertIn("33.0 mm apart", out)
        self.assertNotIn("yaw", out)

    def test_full_config_prints_angles_for_every_square(self):
        code, out = self.run_cli(["squares", self.sim])
        self.assertEqual(code, 0)
        self.assertIn("yaw", out)
        table_rows = [ln for ln in out.splitlines() if ln[:1] in "abcdefgh" and ln[1:2].isdigit()]
        self.assertEqual(len(table_rows), 64)
        self.assertIn("Largest change between two squares", out)

    def test_height_flag_is_used(self):
        code, out = self.run_cli(["squares", self.sim, "--height", "60"])
        self.assertEqual(code, 0)
        self.assertIn("z = 60.0 mm", out)


class TestMotionCommands(CliCase):
    def test_goto_reaches_the_square_centre_above_the_board(self):
        code, out = self.run_cli(["goto", self.sim, "e4"])
        self.assertEqual(code, 0)
        self.assertIn("Arm is at e4", out)
        cfg = RobotConfig.load(self.sim)
        x, y = square_center_robot_mm("e4", cfg)
        q = inverse_cfg(x, y, 120.0, cfg)
        expected = RobotController(LoopbackTransport(), cfg).angles_to_steps(q)
        self.assertEqual(tuple(self.dev.pos), expected)

    def test_goto_moves_nothing_when_the_board_pose_is_missing(self):
        code, out = self.run_cli(["goto", self.blank, "e4"])
        self.assertEqual(code, 1)
        self.assertIn("board.pose.origin_x_mm", out)
        self.assertEqual(self.moves(), [])
        self.assertNotIn("HOME", self.dev.history)

    def test_unknown_square_is_refused(self):
        code, out = self.run_cli(["goto", self.sim, "e9"])
        self.assertEqual(code, 2)
        self.assertIn("bad target", out)
        self.assertEqual(self.moves(), [])

    def test_home_then_joint_moves_one_joint_only(self):
        code, out = self.run_cli(["joint", self.sim, "0", "45"])
        self.assertEqual(code, 0)
        self.assertEqual(self.dev.history[0], "HOME")
        # axis 0: 200 steps/rev * 16 microsteps * gear 3 / 360 deg = 26.667 steps/deg
        self.assertEqual(self.dev.pos[0], round(45 * 200 * 16 * 3 / 360))
        self.assertEqual(self.dev.pos[1], 0)  # other joints stay at home
        self.assertEqual(self.dev.pos[2], 0)
        self.assertIn("45.0 deg", out)

    def test_joint_works_before_the_arm_is_measured(self):
        # a single-joint move needs the stepper and motion values only, so it
        # runs before the link lengths and the board pose are measured
        no_arm = {k: v for k, v in SIMULATION_ONLY_CONFIG.items() if k not in ("board", "arm")}
        path = self.write("no_arm.json", no_arm)
        code, out = self.run_cli(["joint", path, "1", "90"])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.dev.pos[1], 0)  # home_angle is already 90 deg
        # board-dependent commands stay blocked
        code2, out2 = self.run_cli(["goto", path, "e4"])
        self.assertEqual(code2, 1)
        self.assertIn("board.pose.origin_x_mm", out2)

    def test_xyz_command(self):
        code, _ = self.run_cli(["xyz", self.sim, "300", "0", "100"])
        self.assertEqual(code, 0)
        self.assertTrue(self.moves())

    def test_pick_place_drives_the_gripper(self):
        code, out = self.run_cli(["pick-place", self.sim, "e2", "e4"])
        self.assertEqual(code, 0)
        grips = [h for h in self.dev.history if h.startswith("GRIP")]
        self.assertEqual(grips, ["GRIP 512 300", "GRIP -512 300"])
        self.assertEqual(self.dev.gripper_pos, 0)
        self.assertIn("Gripper is open", out)

    def test_tcp_device_needs_network_values(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(["home", self.sim, "--device", "tcp"])  # no injected transport
        self.assertEqual(code, 1)
        self.assertIn("network.host", buf.getvalue())
        self.assertEqual(self.dev.history, [])


if __name__ == "__main__":
    unittest.main()
