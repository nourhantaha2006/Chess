import math
import unittest

from chessbot.core import Unreachable
from chessbot.kinematics import forward, inverse, inverse_cfg
from chessbot.coordinate_mapping import square_center_robot_mm
from helpers import sim_config

L1, L2, H = 280.0, 280.0, 200.0


class TestKinematics(unittest.TestCase):
    def test_forward_known_poses(self):
        # arm straight out along +x at shoulder height
        x, y, z = forward((0, 0, 0), L1, L2, H)
        self.assertAlmostEqual(x, 560.0)
        self.assertAlmostEqual(y, 0.0, places=9)
        self.assertAlmostEqual(z, H)
        # link1 up 90 deg, link2 folded forward 90 deg down -> (L2, 0, H+L1)
        x, y, z = forward((0, 90, -90), L1, L2, H)
        self.assertAlmostEqual(x, L2)
        self.assertAlmostEqual(z, H + L1)
        # yaw 90 turns +x into +y
        x, y, z = forward((90, 0, 0), L1, L2, H)
        self.assertAlmostEqual(x, 0.0, places=9)
        self.assertAlmostEqual(y, 560.0)

    def test_roundtrip_grid(self):
        n = 0
        for x in range(60, 540, 40):
            for y in range(-400, 401, 50):
                for z in (0, 30, 80, 150):
                    for elbow in ("up", "down"):
                        try:
                            q = inverse(x, y, z, L1, L2, H, elbow)
                        except Unreachable:
                            continue
                        fx, fy, fz = forward(q, L1, L2, H)
                        self.assertAlmostEqual(fx, x, places=6)
                        self.assertAlmostEqual(fy, y, places=6)
                        self.assertAlmostEqual(fz, z, places=6)
                        n += 1
        self.assertGreater(n, 300)

    def test_elbow_sign(self):
        up = inverse(300, 0, 50, L1, L2, H, "up")
        down = inverse(300, 0, 50, L1, L2, H, "down")
        self.assertLess(up[2], 0)
        self.assertGreater(down[2], 0)

    def test_unreachable(self):
        with self.assertRaises(Unreachable):
            inverse(600, 0, 200, L1, L2, H)
        with self.assertRaises(Unreachable):
            inverse(100, 0, 200, 300.0, 100.0, H)  # inside the minimum reach (200 mm)

    def test_joint_limits_enforced(self):
        with self.assertRaises(Unreachable):
            inverse(300, 0, 50, L1, L2, H, "up", [-180, -180, -10], [180, 180, 10])

    def test_every_square_reachable_with_sim_geometry(self):
        cfg = sim_config()
        for f in "abcdefgh":
            for r in "12345678":
                x, y = square_center_robot_mm(f + r, cfg)
                for z in (30.0, 60.0, 120.0):
                    q = inverse_cfg(x, y, z, cfg)
                    fx, fy, fz = forward(q, L1, L2, H)
                    self.assertAlmostEqual(math.dist((fx, fy, fz), (x, y, z)), 0, places=6)


if __name__ == "__main__":
    unittest.main()
