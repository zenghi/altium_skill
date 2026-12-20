"""Offline endpoint reconciliation tests using synthetic fixtures only."""
from contextlib import redirect_stdout, redirect_stderr
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import check_nets


EX = Path(__file__).resolve().parents[1] / "assets" / "nets"
HEAD = "Net,Designator,Pin\n"


class NetCheck(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def file(self, data, name="sample.csv", encoding="utf-8"):
        path = self.root / name
        path.write_text(data, encoding=encoding)
        return path

    def run_cli(self, expected_code, *args):
        result = io.StringIO()
        with patch.object(sys, "argv", ["check_nets.py", *map(str, args)]), redirect_stdout(result), redirect_stderr(result):
            try:
                code = check_nets.main()
            except SystemExit as exc:
                code = exc.code
        self.assertEqual(code, expected_code, result.getvalue())
        return result.getvalue()

    def test_fixtures(self):
        self.run_cli(0, EX / "expected.csv", EX / "actual.net")
        out = self.run_cli(1, EX / "expected.csv", EX / "fault.csv")
        for symptom in ("C1.1", "拆网", "并网"):
            self.assertIn(symptom, out)

    def test_duplicate_endpoint(self):
        for net in ("A", "B"):
            path = self.file(HEAD + "A,U1,1\n" + net + ",U1,1\n")
            self.assertIn("重复", self.run_cli(2, path, path))

    def test_missing_added(self):
        a = self.file(HEAD + "A,U1,01\nB,J1,1\n", "a.csv")
        b = self.file(HEAD + "A,U1,1\nB,J1,1\n", "b.csv")
        out = self.run_cli(1, a, b)
        self.assertIn("缺少 U1.01", out)
        self.assertIn("多出 U1.1", out)

    def test_renamed_swap(self):
        a = self.file(HEAD + "OLD,ANT1,A\nV,J1,2\n", "a.csv")
        b = self.file(HEAD + "NEW,ANT1,A\nV,J1,2\n", "b.csv")
        self.assertIn("纯改名", self.run_cli(1, a, b))
        c = self.file(HEAD + "V,ANT1,A\nOLD,J1,2\n", "c.csv")
        out = self.run_cli(1, a, c)
        self.assertNotIn("纯改名", out)
        self.assertIn("互换", out)

    def test_explicit_nc_is_not_a_group(self):
        a = self.file(HEAD + "<NC>,P1,1\n<NC>,P1,2\n", "a.csv")
        b = self.file(HEAD + "A,P1,1\nB,P1,2\n", "b.csv")
        self.assertIn("0 网", self.run_cli(0, a, a))
        self.assertNotIn("拆网", self.run_cli(1, a, b))
        self.assertNotIn("并网", self.run_cli(1, b, a))

    def test_csv_errors(self):
        for data in (HEAD, HEAD + ",U1,1", HEAD + "A,U?,1", HEAD + "A,U1,1,2",
                     HEAD + "A,U1,1\nA,u1,2", "Net,Pin,Pin\nA,U1,1"):
            with self.subTest(data=data):
                p = self.file(data)
                self.run_cli(2, p, p)

    def test_islands(self):
        for name in ("gnd", "GND"):
            path = self.file("(\nGND\nU1-1\n)\n(\n" + name + "\nC1-1\n)\n", "copper.net")
            self.assertIn("独立铜岛", self.run_cli(2, path, path))

    def test_unsupported_net(self):
        good = "(\nA\nU1-A1\n)"
        for block in ("", "(A U1-1)", "(\nA\n)", good[:-1], "BINARY\0", good+"\nfooter",
                      good.replace("U1-A1", "U-1-A1"), "[\nC1\n]\n"+good, "[\nU1\n]\n[\nU1\n]\n"+good,
                      good.replace("U1-A1", "U1-A1\nU1-A1"), "(\n<NC>\nU1-2\n)"):
            with self.subTest(block=block):
                path = self.file(block, "x.net")
                self.run_cli(2, path, path)

    def test_mixed_encoding(self):
        a = self.file(HEAD + "供电,U1,A1\n", encoding="utf-8-sig")
        b = self.file("(\n供电\nU1-A1\n)", "b.NET", "gbk")
        self.run_cli(0, a, b, "--actual-encoding", "gbk")
        self.run_cli(2, a, b)
        self.run_cli(0, b, b, "--encoding", "gbk")


if __name__ == "__main__":
    unittest.main(verbosity=2)
