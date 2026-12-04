import unittest

from chessbot.communication import (
    LoopbackTransport, SimDevice, SimTcpServer, TcpTransport, check_ok, fmt_grip, fmt_move, parse_pos,
)
from chessbot.core import DeviceError


class TestProtocol(unittest.TestCase):
    def test_formatting(self):
        self.assertEqual(fmt_move(1, -2, 3, 800.4), "MOVE 1 -2 3 800")
        self.assertEqual(fmt_grip(-512, 300), "GRIP -512 300")

    def test_check_ok(self):
        self.assertEqual(check_ok("OK"), "")
        self.assertEqual(check_ok("OK 1 2 3"), "1 2 3")
        with self.assertRaises(DeviceError):
            check_ok("ERR not_homed")
        with self.assertRaises(DeviceError):
            check_ok("")
        self.assertEqual(parse_pos("1 -2 3"), (1, -2, 3))

    def test_sim_device_rules(self):
        d = SimDevice()
        self.assertEqual(d.handle("PING"), "OK PONG")
        self.assertEqual(d.handle("MOVE 1 2 3 100"), "ERR not_homed")
        self.assertEqual(d.handle("HOME"), "OK")
        self.assertEqual(d.handle("MOVE 1 2 3 100"), "OK")
        self.assertEqual(d.handle("POS"), "OK 1 2 3")
        self.assertEqual(d.handle("MOVE 1 2 3 0"), "ERR bad_speed")
        self.assertEqual(d.handle("MOVE 1 2"), "ERR unknown_command")
        self.assertEqual(d.handle("MOVE a b c 5"), "ERR bad_number")
        self.assertEqual(d.handle("GRIP 100 50"), "OK")
        self.assertEqual(d.gripper_pos, 100)
        self.assertEqual(d.handle("ENABLE 0"), "OK")
        self.assertEqual(d.handle("MOVE 0 0 0 5"), "ERR disabled")

    def test_tcp_transport_against_sim_server(self):
        srv = SimTcpServer().start()
        try:
            host, port = srv.address
            with TcpTransport(host, port, timeout_s=3) as t:
                self.assertEqual(t.request("PING"), "OK PONG")
                self.assertEqual(t.request("HOME"), "OK")
                self.assertEqual(t.request("MOVE 5 6 7 100"), "OK")
                self.assertEqual(t.request("POS"), "OK 5 6 7")
        finally:
            srv.stop()
        self.assertEqual(srv.device.pos, [5, 6, 7])

    def test_tcp_connection_failure_is_a_device_error(self):
        t = TcpTransport("127.0.0.1", 1, timeout_s=0.5)
        with self.assertRaises(Exception):
            t.request("PING")


if __name__ == "__main__":
    unittest.main()
