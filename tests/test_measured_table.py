import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from chessbot.communication import LoopbackTransport, SimDevice
from chessbot.coordinate_mapping.measured_table import (
    ALL_SQUARES,
    MeasuredTable,
    fingerprint,
)
from chessbot.core import RobotConfig, TableInvalid
from chessbot.integration.cli import main as cli_main
from helpers import SIMULATION_ONLY_CONFIG

STEPS = {"a1": (1000, 2000, 3000)}


def table_config(mode="measured", path="table.json"):
    """A config with only what the measured mode needs: no board pose, no arm."""
    return {
        "steppers": SIMULATION_ONLY_CONFIG["steppers"],
        "motion": {"speed_steps_per_s": 800},
        "gripper": SIMULATION_ONLY_CONFIG["gripper"],
        "table": {"mode": mode, "path": path},
    }


def rank_steps(rank, base=(1000, -2000, 3000)):
    """Fake measurements for one rank: +100 steps of yaw per file."""
    return {f + rank: (base[0] + 100 * i, base[1], base[2]) for i, f in enumerate("abcdefgh")}


def file_steps(file, base=(1000, -2000, 3000)):
    """Fake measurements for one file: +500 steps of shoulder per rank."""
    return {file + r: (base[0], base[1] + 500 * i, base[2]) for i, r in enumerate("12345678")}


class TableUnit(unittest.TestCase):
    def setUp(self):
        self.cfg = RobotConfig.from_dict(table_config())

    def table(self, entries):
        t = MeasuredTable()
        for square, steps in entries.items():
            t.record(square, steps, 120.0, self.cfg)
        return t

    def test_exact_entry_is_used_as_recorded(self):
        t = self.table({"e4": (11, 22, 33)})
        self.assertEqual(t.resolve("e4"), ((11, 22, 33), "measured"))

    def test_row_and_column_cover_the_rest(self):
        measured = {**rank_steps("1"), **file_steps("a")}
        t = self.table(measured)
        self.assertEqual(t.complete_rank(), "1")
        self.assertEqual(t.complete_file(), "a")
        # e4 = e1 + a4 - a1  (the additive model)
        self.assertEqual(t.resolve("e4")[0], (1400, -500, 3000))
        self.assertIn("rank 1 and file a", t.resolve("e4")[1])
        # exact where it was measured
        self.assertEqual(t.resolve("e1")[0], (1400, -2000, 3000))
        self.assertEqual(t.resolve("a4")[0], (1000, -500, 3000))
        # every square can be produced from 16 measurements
        for square in ALL_SQUARES:
            self.assertEqual(len(t.resolve(square)[0]), 3, msg=square)

    def test_four_corners_are_enough_by_bilinear(self):
        t = self.table({"a1": (0, 0, 0), "h1": (700, 0, 0), "a8": (0, 700, 0), "h8": (700, 700, 0)})
        self.assertIn("corners", t.resolve("d4")[1])
        self.assertEqual(t.resolve("d4")[0], (300, 300, 0))  # file d = 3/7, rank 4 = 3/7
        self.assertEqual(t.resolve("a1")[0], (0, 0, 0))  # measured wins

    def test_missing_square_is_named(self):
        t = self.table({"e4": (1, 2, 3)})
        with self.assertRaises(TableInvalid) as cm:
            t.resolve("d5")
        self.assertIn("d5", str(cm.exception))
        self.assertIn("8 squares of one rank", str(cm.exception))

    def test_changed_home_angle_invalidates_the_table(self):
        t = self.table({"a1": (1, 2, 3)})
        t.check(self.cfg)  # fine as recorded
        other = RobotConfig.from_dict(table_config())
        other.steppers.axes[1].home_angle_deg = 80.0
        with self.assertRaises(TableInvalid) as cm:
            t.check(other)
        self.assertIn("home_angle_deg[1]", str(cm.exception))
        self.assertIn("old home", str(cm.exception))

    def test_changed_gear_ratio_invalidates_the_table(self):
        t = self.table({"a1": (1, 2, 3)})
        other = RobotConfig.from_dict(table_config())
        other.steppers.axes[0].gear_ratio = 4.0
        with self.assertRaises(TableInvalid):
            t.check(other)

    def test_save_and_load_round_trip(self):
        t = self.table({"a1": (1, 2, 3), "h8": (4, 5, 6)})
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.json")
            t.save(path)
            again = MeasuredTable.load(path)
        self.assertEqual(again.resolve("a1")[0], (1, 2, 3))
        self.assertEqual(again.entries["h8"].height_mm, 120.0)
        self.assertEqual(again.setup_fingerprint, fingerprint(self.cfg))

    def test_clear_one_and_all(self):
        t = self.table({"a1": (1, 2, 3), "h8": (4, 5, 6)})
        self.assertEqual(t.clear("a1"), 1)
        self.assertNotIn("a1", t.entries)
        self.assertEqual(t.clear(), 1)
        self.assertEqual(t.entries, {})

    def test_hand_written_table_has_no_fingerprint_and_is_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"squares": {"e4": {"steps": [7, 8, 9], "height_mm": 90}}}, fh)
            t = MeasuredTable.load(path)
        self.assertIsNone(t.setup_fingerprint)
        t.check(self.cfg)  # nothing to compare, no complaint
        self.assertEqual(t.resolve("e4")[0], (7, 8, 9))


class TableCli(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = self._tmp.name
        self.table_path = os.path.join(self.dir, "table.json")
        self.cfg_path = self.write("cfg.json", table_config())
        self.full = self.write("full.json", SIMULATION_ONLY_CONFIG)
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

    def record(self, square, steps, height="120"):
        self.dev.pos = list(steps)
        return self.run_cli(["record", self.cfg_path, square, "--height", height])

    def test_record_writes_the_current_steps(self):
        code, out = self.record("e4", (1234, -567, 890))
        self.assertEqual(code, 0)
        self.assertIn("Recorded e4", out)
        with open(self.table_path, encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual(data["squares"]["e4"]["steps"], [1234, -567, 890])
        self.assertEqual(data["squares"]["e4"]["height_mm"], 120.0)
        self.assertIn("home_angle_deg", data["fingerprint"])

    def test_record_warns_when_nothing_was_homed(self):
        self.dev.pos = [0, 0, 0]
        code, out = self.run_cli(["record", self.cfg_path, "e4", "--height", "120"])
        self.assertEqual(code, 0)
        self.assertIn("0 0 0", out)

    def test_goto_uses_the_table_and_needs_no_ik(self):
        self.record("e4", (1234, -567, 890))
        self.dev.history.clear()
        code, out = self.run_cli(["goto", self.cfg_path, "e4"])
        self.assertEqual(code, 0, out)
        self.assertIn("measured", out)
        self.assertEqual(self.dev.history[0], "HOME")
        self.assertEqual(tuple(self.dev.pos), (1234, -567, 890))

    def test_goto_interpolates_a_missing_square(self):
        for square, steps in {**rank_steps("1"), **file_steps("a")}.items():
            self.record(square, steps)
        code, out = self.run_cli(["goto", self.cfg_path, "e4"])
        self.assertEqual(code, 0, out)
        self.assertIn("interpolated", out)
        self.assertEqual(tuple(self.dev.pos), (1400, -500, 3000))

    def test_goto_names_a_square_that_is_not_covered(self):
        self.record("e4", (1, 2, 3))
        before = list(self.dev.history)
        code, out = self.run_cli(["goto", self.cfg_path, "d5"])
        self.assertEqual(code, 1)
        self.assertIn("d5", out)
        self.assertEqual(self.dev.history, before)  # nothing sent, not even HOME

    def test_pick_place_in_measured_mode(self):
        self.record("e2", (100, 200, 300))
        self.record("e4", (400, 500, 600))
        code, out = self.run_cli(["pick-place", self.cfg_path, "e2", "e4"])
        self.assertEqual(code, 0, out)
        moves = [h for h in self.dev.history if h.startswith("MOVE")]
        grips = [h for h in self.dev.history if h.startswith("GRIP")]
        self.assertEqual(moves[0], "MOVE 100 200 300 800")
        self.assertEqual(moves[-1], "MOVE 400 500 600 800")
        self.assertEqual(grips, ["GRIP 512 300", "GRIP -512 300"])
        self.assertIn("drag", out)

    def test_ik_mode_ignores_the_table(self):
        self.record("e4", (1234, -567, 890))
        cfg = table_config(mode="ik")
        path = self.write("ik.json", cfg)
        code, out = self.run_cli(["goto", path, "e4"])
        # IK needs the board pose and the arm, which this config does not have
        self.assertEqual(code, 1)
        self.assertIn("board.pose.origin_x_mm", out)

    def test_auto_mode_falls_back_to_ik_without_a_table_file(self):
        cfg = table_config(mode="auto", path="missing.json")
        path = self.write("auto.json", cfg)
        code, out = self.run_cli(["goto", path, "e4"])
        self.assertEqual(code, 1)
        self.assertIn("board.pose.origin_x_mm", out)

    def test_auto_mode_uses_the_table_when_the_file_exists(self):
        cfg = table_config(mode="auto")
        path = self.write("auto2.json", cfg)
        self.record("e4", (11, 22, 33))
        code, out = self.run_cli(["goto", path, "e4"])
        self.assertEqual(code, 0, out)
        self.assertEqual(tuple(self.dev.pos), (11, 22, 33))

    def test_record_refuses_in_ik_mode(self):
        path = self.write("ik2.json", table_config(mode="ik"))
        code, out = self.run_cli(["record", path, "e4", "--height", "120"])
        self.assertEqual(code, 1)
        self.assertIn("table.mode is 'ik'", out)

    def test_table_lists_and_clears(self):
        self.record("e4", (11, 22, 33))
        self.record("d5", (44, 55, 66))
        code, out = self.run_cli(["table", self.cfg_path])
        self.assertEqual(code, 0)
        self.assertIn("2 measured square(s)", out)
        self.assertIn("e4", out)
        code, out = self.run_cli(["table", self.cfg_path, "--clear", "e4"])
        self.assertEqual(code, 0)
        self.assertIn("Cleared 1 entry", out)
        code, out = self.run_cli(["table", self.cfg_path, "--clear-all"])
        self.assertEqual(code, 0)
        self.assertIn("Cleared 1 entry", out)

    def test_table_path_is_relative_to_the_config_file(self):
        code, out = self.run_cli(["record", self.cfg_path, "a1", "--height", "100"])
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(os.path.join(self.dir, "table.json")))


if __name__ == "__main__":
    unittest.main()
