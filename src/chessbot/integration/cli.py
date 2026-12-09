"""Command line entry points.

    python -m chessbot.integration.cli check-config CONFIG
    python -m chessbot.integration.cli squares      CONFIG [--height MM]
    python -m chessbot.integration.cli home         CONFIG [--device sim|tcp]
    python -m chessbot.integration.cli goto         CONFIG SQUARE [--height MM]
    python -m chessbot.integration.cli xyz          CONFIG X Y Z
    python -m chessbot.integration.cli joint        CONFIG INDEX DEG
    python -m chessbot.integration.cli pick-place   CONFIG FROM TO [--piece P]
    python -m chessbot.integration.cli record       CONFIG SQUARE [--height MM]
    python -m chessbot.integration.cli table        CONFIG [--clear SQUARE | --clear-all]
    python -m chessbot.integration.cli simulate     CONFIG [--plies N] [--seed S]

Every command that moves the arm prints the device it talks to. The default is
the simulated device, so nothing physical moves until you pass ``--device tcp``
with ``network.host`` and ``network.port`` set in the config.

A command runs only on values that were measured. Anything still ``null`` in
the config stops the command with the exact list of missing names; no value is
guessed and no motor is moved.

Move commands home first: the joint angles and steps are counted from the
limit switches, so a move is only meaningful after homing.
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import Optional, Sequence, Tuple

import chess

from ..chess_engine import PieceAction, RandomEngine
from ..communication import LoopbackTransport, TcpTransport
from ..coordinate_mapping.measured_table import MeasuredTable
from ..coordinate_mapping import (
    max_adjacent_change_deg,
    square_center_robot_mm,
    square_centers_robot_mm,
    square_targets,
)
from ..core.config import RobotConfig
from ..core.errors import (
    ChessBotError,
    ConfigIncomplete,
    ConfigInvalid,
    DeviceError,
    PlanError,
    TableInvalid,
    Unreachable,
)
from ..motion_planning import plan_actions
from ..robot_control import RobotController
from ..robot_control.controller import ARM_SECTIONS, JOINT_SECTIONS
from .orchestrator import Orchestrator

FULL_SECTIONS = ("board", "arm", "motion", "steppers", "gripper")
SPEED = ("motion.speed_steps_per_s",)

# What each command needs, for the "still blocked" summary in check-config.
NEEDS = (
    ("goto / xyz", ARM_SECTIONS, ("motion.safe_height_mm", "motion.speed_steps_per_s")),
    ("joint", JOINT_SECTIONS, ("motion.speed_steps_per_s",)),
    ("home", JOINT_SECTIONS, ()),
    ("pick-place", FULL_SECTIONS, ()),
)


def main(argv: Optional[Sequence[str]] = None, transport=None) -> int:
    args = _parser().parse_args(argv)
    try:
        cfg = RobotConfig.load(args.config)
    except OSError as exc:
        print(f"cannot read config: {exc}")
        return 1
    except ConfigInvalid as exc:
        print(f"config is not usable: {exc}")
        return 1

    try:
        if args.cmd == "check-config":
            return _check_config(cfg)
        if args.cmd == "squares":
            return _squares(cfg, args)
        return _motion(args, cfg, transport)
    except ConfigIncomplete as exc:
        print(exc)
        print("Nothing was moved. Fill those values in the config, then run the command again.")
        return 1
    except Unreachable as exc:
        print(f"target not reachable: {exc}")
        print("Nothing was moved.")
        return 2
    except TableInvalid as exc:
        print(f"measured table: {exc}")
        return 1
    except PlanError as exc:
        print(f"bad target: {exc}")
        return 2
    except DeviceError as exc:
        print(f"device error: {exc}")
        return 3


# ---- commands that do not touch a device ------------------------------
def _check_config(cfg: RobotConfig) -> int:
    missing = cfg.missing()
    if missing:
        print("INCOMPLETE. Missing values:")
        for m in missing:
            print("  -", m)
        print()
        blocked = []
        for label, sections, values in NEEDS:
            names = list(cfg.missing(*sections)) + cfg.missing_values(*values)
            if names:
                blocked.append((label, names))
        if blocked:
            print("Commands still blocked:")
            for label, names in blocked:
                print(f"  {label}: needs {len(names)} value(s), first is {names[0]}")
        return 1
    cfg.validate()
    print("Config complete and consistent.")
    return 0


def _squares(cfg: RobotConfig, args) -> int:
    cfg.require("board")
    height = args.height
    if height is None:
        height = cfg.motion.safe_height_mm

    centers = square_centers_robot_mm(cfg)
    if height is None:
        print("Square centres in the robot frame (mm).")
        print("No height given and motion.safe_height_mm is empty, so joint angles are not shown.")
        print()
        print(f"{'sq':3} {'x_mm':>8} {'y_mm':>8}")
        for sq, (x, y) in centers.items():
            print(f"{sq:3} {x:8.1f} {y:8.1f}")
        print()
        print(_step_note(cfg))
        return 0

    cfg.require("arm")
    targets = square_targets(cfg, height, elbow=args.elbow)
    print(f"Square centres and joint angles for tool height z = {height:.1f} mm (elbow {args.elbow}).")
    print()
    print(f"{'sq':3} {'x_mm':>8} {'y_mm':>8} {'yaw':>8} {'shoulder':>9} {'elbow':>8}")
    for t in targets.values():
        x, y = t.robot_xy_mm
        if t.angles_deg is None:
            print(f"{t.square:3} {x:8.1f} {y:8.1f}   unreachable")
        else:
            q = t.angles_deg
            print(f"{t.square:3} {x:8.1f} {y:8.1f} {q[0]:8.1f} {q[1]:9.1f} {q[2]:8.1f}")
    print()
    print(_step_note(cfg))
    worst = max_adjacent_change_deg(targets)
    if worst:
        print(
            "Largest change between two squares that share an edge: "
            f"yaw {worst[0]:.1f} deg, shoulder {worst[1]:.1f} deg, elbow {worst[2]:.1f} deg."
        )
    unreachable = [t.square for t in targets.values() if t.angles_deg is None]
    if unreachable:
        print(f"Unreachable at this height: {', '.join(unreachable)}")
    return 0


def _step_note(cfg: RobotConfig) -> str:
    return (
        f"Adjacent square centres are {cfg.board.square_size_mm:.1f} mm apart in a straight line. "
        "There is no fixed step count per square: the angle each square needs is solved on its own, "
        "then converted with your measured steps per degree."
    )


# ---- measured square table --------------------------------------------
def _table_path(cfg: RobotConfig, config_path: str) -> Optional[str]:
    if not cfg.table.path:
        return None
    if os.path.isabs(cfg.table.path):
        return cfg.table.path
    return os.path.join(os.path.dirname(os.path.abspath(config_path)), cfg.table.path)


def _load_table(cfg: RobotConfig, config_path: str) -> Optional[MeasuredTable]:
    """The table to use, or None when this config asks for inverse kinematics."""
    mode = cfg.table.mode or "auto"
    path = _table_path(cfg, config_path)
    if mode == "ik":
        return None
    if mode == "measured":
        if not path:
            raise ConfigIncomplete(["table.path"])
        return MeasuredTable.load(path)
    if path and os.path.exists(path):  # auto
        return MeasuredTable.load(path)
    return None


def _table_for_write(cfg: RobotConfig, config_path: str) -> Tuple[MeasuredTable, str]:
    mode = cfg.table.mode or "auto"
    path = _table_path(cfg, config_path)
    if mode == "ik":
        raise TableInvalid(
            "table.mode is 'ik', so there is no measured table to write. Set table.mode "
            "to 'measured' or 'auto' and table.path to a file name."
        )
    if not path:
        raise TableInvalid(
            'table.path is empty. Set it to a file name next to the config, '
            'for example "square_table.json".'
        )
    table = MeasuredTable.load(path) if os.path.exists(path) else MeasuredTable()
    return table, path


# ---- commands that talk to a device -----------------------------------
def _motion(args, cfg: RobotConfig, transport) -> int:
    if args.cmd == "simulate":
        return _simulate(cfg, args, transport)

    if args.cmd == "table":
        return _table_command(cfg, args)

    if args.cmd == "record":
        table, path = _table_for_write(cfg, args.config)
        ctl = _controller(cfg, args, transport, ("steppers",))
        steps = ctl.read_steps()
        height = args.height if args.height is not None else cfg.motion.safe_height_mm
        if height is None:
            raise ConfigIncomplete(["--height (or motion.safe_height_mm)"])
        if tuple(steps) == (0, 0, 0):
            print(
                "Warning: the device reports 0 0 0 steps. If the arm has not been homed "
                "yet, this entry means nothing."
            )
        entry = table.record(args.square, steps, height, cfg)
        table.save(path)
        print(
            f"Recorded {entry.square}: steps {entry.steps[0]} {entry.steps[1]} {entry.steps[2]} "
            f"at {entry.height_mm:.1f} mm. Table has {len(table.entries)} of 64 squares -> {path}"
        )
        return 0

    if args.cmd == "home":
        ctl = _controller(cfg, args, transport, JOINT_SECTIONS)
        ctl.home()
        q = ctl.read_angles()
        print("Homed. Joint angles now: " + ", ".join(f"{a:.1f}" for a in q) + " deg")
        return 0

    if args.cmd == "joint":
        ctl = _controller(cfg, args, transport, JOINT_SECTIONS, SPEED)
        ctl.home()
        before = ctl.read_angles()
        print(f"Joint {args.index}: {before[args.index]:.1f} deg -> {args.deg:.1f} deg")
        ctl.set_joint(args.index, args.deg)
        after = ctl.read_angles()
        print("Done. Joint angles now: " + ", ".join(f"{a:.1f}" for a in after) + " deg")
        return 0

    if args.cmd in ("goto", "xyz"):
        table = _load_table(cfg, args.config) if args.cmd == "goto" else None
        if table is not None:
            table.check(cfg)
            steps, how = table.resolve(args.square)
            height = table.height_for(args.square)
            ctl = _controller(cfg, args, transport, ("steppers",), SPEED)
            print(
                f"Table: {args.square} {how} -> steps {steps[0]} {steps[1]} {steps[2]}"
                + (f", recorded at {height:.1f} mm" if height is not None else "")
            )
            if args.height is not None:
                print("Note: --height is ignored here; the height stored with the square is used.")
            print("Homing first.")
            ctl.home()
            ctl.move_steps(steps)
            print(f"Arm is at {args.square}.")
            return 0
        ctl = _controller(cfg, args, transport, ARM_SECTIONS, SPEED)
        if args.cmd == "goto":
            x, y = square_center_robot_mm(args.square, cfg)
            label = args.square
        else:
            x, y = args.x, args.y
            label = f"({x:.1f}, {y:.1f})"
        z = args.height if getattr(args, "height", None) is not None else None
        if args.cmd == "xyz":
            z = args.z
        if z is None:
            z = cfg.motion.safe_height_mm
        if z is None:
            raise ConfigIncomplete(["motion.safe_height_mm"])
        print(f"Target {label}: x={x:.1f} y={y:.1f} z={z:.1f} mm. Homing first.")
        ctl.home()
        ctl.move_to((x, y, z))
        print(f"Arm is at {label}.")
        return 0

    if args.cmd == "pick-place":
        table = _load_table(cfg, args.config)
        if table is not None:
            table.check(cfg)
            from_steps, how_a = table.resolve(args.from_sq)
            to_steps, how_b = table.resolve(args.to_sq)
            ctl = _controller(cfg, args, transport, ("steppers", "gripper"), SPEED)
            print(f"Table: {args.from_sq} ({how_a}), {args.to_sq} ({how_b}).")
            print(
                "Measured mode has no waypoint above the board: the arm travels at the "
                "recorded height, so a piece can drag. IK mode lifts to motion.safe_height_mm."
            )
            print("Homing first.")
            ctl.home()
            ctl.move_steps(from_steps)
            ctl.gripper.set("close")
            ctl.move_steps(to_steps)
            ctl.gripper.set("open")
            print(f"Done. Gripper is {ctl.gripper.state}.")
            return 0
        ctl = _controller(cfg, args, transport, FULL_SECTIONS, SPEED)
        action = PieceAction("move", args.piece.upper(), args.from_sq, args.to_sq)
        steps = plan_actions([action], cfg)
        print(
            f"Plan: {len(steps)} waypoints, {args.piece.upper()} from {args.from_sq} to {args.to_sq}. "
            "Homing first."
        )
        ctl.home()
        ctl.run(steps)
        print(f"Done. Gripper is {ctl.gripper.state}.")
        return 0

    raise ChessBotError(f"unknown command {args.cmd!r}")


def _table_command(cfg: RobotConfig, args) -> int:
    path = _table_path(cfg, args.config)
    if not path:
        raise ConfigIncomplete(["table.path"])
    if args.clear_all or args.clear:
        table = MeasuredTable.load(path)
        n = table.clear(args.clear)
        table.save(path)
        print(f"Cleared {n} entr{'y' if n == 1 else 'ies'} -> {path}")
        return 0
    table = MeasuredTable.load(path) if os.path.exists(path) else MeasuredTable()
    s = table.summary()
    print(f"Table: {path}  (mode {cfg.table.mode or 'auto'})")
    print(
        f"{s['measured']} measured square(s); complete rank {s['complete_rank'] or '-'}, "
        f"complete file {s['complete_file'] or '-'}, corners {'yes' if s['corners'] else 'no'}"
    )
    if table.entries:
        print()
        print(f"{'sq':3} {'yaw':>8} {'shoulder':>9} {'elbow':>8} {'height':>7}  measured_at")
        for sq in sorted(table.entries):
            e = table.entries[sq]
            print(
                f"{sq:3} {e.steps[0]:8d} {e.steps[1]:9d} {e.steps[2]:8d} "
                f"{e.height_mm:7.1f}  {e.measured_at or ''}"
            )
    return 0


def _controller(cfg: RobotConfig, args, transport, sections, values=()) -> RobotController:
    cfg.require(*sections)
    missing = cfg.missing_values(*values)
    if missing:
        raise ConfigIncomplete(missing)
    if transport is None:
        transport = _device(cfg, args)
    return RobotController(transport, cfg, required=sections)


def _device(cfg: RobotConfig, args):
    if args.device == "tcp":
        cfg.require("network")
        n = cfg.network
        print(f"Device: TCP {n.host}:{n.port}")
        return TcpTransport(n.host, n.port, n.timeout_s)
    print("Device: SIMULATED (no hardware is driven)")
    return LoopbackTransport()


def _simulate(cfg: RobotConfig, args, transport) -> int:
    cfg.require()
    ctl = RobotController(transport or LoopbackTransport(), cfg)
    ctl.home()
    orch = Orchestrator(RandomEngine(args.seed), ctl, cfg)
    board = chess.Board()
    for _ in range(args.plies):
        if board.is_game_over():
            break
        mv = orch.play_turn(board)
        print(mv.uci())
    print("SIMULATION ONLY. Final FEN:", board.fen())
    return 0


# ---- argument parsing -------------------------------------------------
def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="chessbot", description="ChessBot arm commands")
    sub = p.add_subparsers(dest="cmd", required=True)

    def device(sp):
        sp.add_argument(
            "--device",
            choices=("sim", "tcp"),
            default="sim",
            help="sim = simulated device (default, nothing physical moves); tcp = the ESP32 over Wi-Fi",
        )
        return sp

    c = sub.add_parser("check-config", help="list the values still missing")
    c.add_argument("config")

    s = sub.add_parser("squares", help="the 64-square table: centres and joint angles")
    s.add_argument("config")
    s.add_argument("--height", type=float, default=None, help="tool height in mm (default: motion.safe_height_mm)")
    s.add_argument("--elbow", choices=("up", "down"), default="up")

    h = device(sub.add_parser("home", help="drive every joint to its limit switch"))
    h.add_argument("config")

    g = device(sub.add_parser("goto", help="move to the centre of a square, above it"))
    g.add_argument("config")
    g.add_argument("square")
    g.add_argument("--height", type=float, default=None, help="tool height in mm (default: motion.safe_height_mm)")
    g.add_argument("--elbow", choices=("up", "down"), default="up")

    x = device(sub.add_parser("xyz", help="move to a robot-frame point"))
    x.add_argument("config")
    x.add_argument("x", type=float)
    x.add_argument("y", type=float)
    x.add_argument("z", type=float)
    x.add_argument("--elbow", choices=("up", "down"), default="up")

    j = device(sub.add_parser("joint", help="move one joint to an absolute angle"))
    j.add_argument("config")
    j.add_argument("index", type=int, choices=(0, 1, 2))
    j.add_argument("deg", type=float)

    pp = device(sub.add_parser("pick-place", help="pick a piece on one square and put it on another"))
    pp.add_argument("config")
    pp.add_argument("from_sq")
    pp.add_argument("to_sq")
    pp.add_argument("--piece", default="P", help="P N B R Q K (case does not matter)")

    r = device(sub.add_parser("record", help="save the current joint steps for one square"))
    r.add_argument("config")
    r.add_argument("square")
    r.add_argument("--height", type=float, default=None, help="height the measurement is taken at (default: motion.safe_height_mm)")

    t = sub.add_parser("table", help="list the measured table, or clear it")
    t.add_argument("config")
    t.add_argument("--clear", metavar="SQUARE", default=None, help="remove one square")
    t.add_argument("--clear-all", action="store_true", help="remove every square")

    sim = sub.add_parser("simulate", help="play random moves against the simulated device")
    sim.add_argument("config")
    sim.add_argument("--plies", type=int, default=10)
    sim.add_argument("--seed", type=int, default=0)
    return p


if __name__ == "__main__":
    sys.exit(main())
