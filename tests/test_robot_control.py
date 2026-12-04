import math
import unittest

from chessbot.chess_engine import PieceAction
from chessbot.communication import LoopbackTransport, SimDevice
from chessbot.core import ConfigIncomplete, DeviceError, NotHomed, RobotConfig, Unreachable
from chessbot.kinematics import forward_cfg
from chessbot.motion_planning import plan_actions
from chessbot.robot_control import RobotController
from helpers import sim_config


class TestController(unittest.TestCase):
    def setUp(self):
        self.cfg = sim_config()
        self.dev = SimDevice()
        self.ctl = RobotController(LoopbackTransport(self.dev), self.cfg)

    def test_needs_complete_config(self):
        with self.assertRaises(ConfigIncomplete):
            RobotController(LoopbackTransport(), RobotConfig())

    def test_step_conversion_roundtrip_and_scale(self):
        q = (12.5, 70.0, -120.0)
        s = self.ctl.angles_to_steps(q)
        back = self.ctl.steps_to_angles(s)
        for a, b, i in zip(q, back, range(3)):
            self.assertAlmostEqual(a, b, delta=1.0 / self.ctl._steps_per_deg(i))
        # axis 0: 200*16*3/360 = 26.667 steps/deg, direction +1
        self.assertEqual(self.ctl.angles_to_steps((90, 90, -150))[0], round(90 * 200 * 16 * 3 / 360))
        # axis 1 direction -1: +10 deg from home gives negative steps
        self.assertLess(self.ctl.angles_to_steps((0, 100, -150))[1], 0)

    def test_must_home_first(self):
        with self.assertRaises(NotHomed):
            self.ctl.move_to((300, 0, 100))

    def test_move_reaches_target_pose(self):
        self.ctl.home()
        target = (300.0, 50.0, 100.0)
        self.ctl.move_to(target)
        q = self.ctl.steps_to_angles(self.dev.pos)
        pos = forward_cfg(q, self.cfg)
        # quantisation of one step on each joint bounds the error
        self.assertLess(math.dist(pos, target), 1.0)
        self.assertEqual(self.ctl.read_steps(), tuple(self.dev.pos))

    def test_moves_are_cut_into_small_segments(self):
        self.ctl.home()
        self.ctl.move_to((300.0, 0.0, 100.0))
        before = len([h for h in self.dev.history if h.startswith("MOVE")])
        self.ctl.move_to((300.0, 100.0, 100.0))
        n = len([h for h in self.dev.history if h.startswith("MOVE")]) - before
        self.assertGreaterEqual(n, 20)  # 100 mm / 5 mm

    def test_unreachable_move_sends_nothing(self):
        self.ctl.home()
        n = len(self.dev.history)
        with self.assertRaises(Unreachable):
            self.ctl.move_to((900.0, 0.0, 100.0))
        self.assertEqual(len(self.dev.history), n)

    def test_run_plan_drives_gripper_state_machine(self):
        self.ctl.home()
        steps = plan_actions([PieceAction("move", "P", "e2", "e4")], self.cfg)
        self.ctl.run(steps)
        self.assertEqual(self.ctl.gripper.state, "open")
        grips = [h for h in self.dev.history if h.startswith("GRIP")]
        self.assertEqual(grips, ["GRIP 512 300", "GRIP -512 300"])  # close, open
        self.assertEqual(self.dev.gripper_pos, 0)

    def test_device_error_is_raised(self):
        dev = SimDevice()
        ctl = RobotController(LoopbackTransport(dev), self.cfg)
        ctl.home()
        dev.handle("ENABLE 0")
        with self.assertRaises(DeviceError):
            ctl.move_to((300, 0, 100))


if __name__ == "__main__":
    unittest.main()
