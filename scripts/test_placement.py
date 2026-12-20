"""Synthetic anchor and pad screening tests."""
from contextlib import redirect_stdout, redirect_stderr
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import check_placement as cp


ROOT = Path(__file__).resolve().parents[1] / "assets/placement"
EX = ROOT / "example"


class Placement(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def verify(self, expected, constraints=EX / "constraints.csv", actual=EX / "actual.csv"):
        result = io.StringIO()
        with patch.object(sys, "argv", ["check_placement.py", str(constraints), str(actual)]), redirect_stdout(result), redirect_stderr(result):
            try:
                code = cp.main()
            except SystemExit as exc:
                code = exc.code
        self.assertEqual(code, expected, result.getvalue())
        return result.getvalue()

    def change(self, old, new, name="actual.csv"):
        path = self.root / name
        text = (EX / name).read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new), encoding="utf-8-sig")
        return path

    def test_examples(self):
        self.verify(0)
        out = self.verify(1, actual=EX / "fault.csv")
        for item in ("差异 3", "J1.@REF", "U1.2", "U1.3"):
            self.assertIn(item, out)

    def test_angle_wrap(self):
        for deg in ("359", "360", "-1", "0", "721"):
            self.verify(0, actual=self.change("359.5", deg))
        self.verify(1, actual=self.change("359.5", "358.999999999"))

    def test_anchor_tolerance(self):
        self.verify(0, actual=self.change("5.03,10.04", "5.06,10.08"))
        self.verify(1, actual=self.change("5.03,10.04", "5.060000001,10.08"))

    def test_limits(self):
        self.verify(0, actual=self.change(",11,10,", ",10.80,10,"))
        self.verify(1, actual=self.change(",11,10,", ",10.799999999,10,"))
        self.verify(0, actual=self.change(",16,10,", ",15.50,10,"))
        self.verify(1, actual=self.change(",16,10,", ",15.4999,10,"))
        self.verify(2, self.change("2.5,,", "2.5,2.4,", "constraints.csv"))

    def test_sides(self):
        self.verify(1, actual=self.change("@REF,F", "@REF,B"))
        self.verify(1, actual=self.change("C1,1,F", "C1,1,B"))
        self.verify(2, actual=self.change("C1,1,F", "C1,1,"))

    def test_missing_and_duplicate(self):
        self.verify(2, actual=self.change("U1,1,", "U1,01,"))
        self.verify(2, actual=self.change("U1,1,", "U1,2,"))
        self.verify(2, actual=ROOT / "actual.csv")
        self.verify(2, constraints=ROOT / "constraints.csv")
        self.verify(2, self.change("示例机械图 A", "", "constraints.csv"))
        self.verify(2, self.change("1.20", "", "constraints.csv"))

    def test_units_and_frames(self):
        for old, new in (("X_mm", "X"), ("Angle_deg", "Angle_rad"), ("DEMO_A", "DEMO_B"),
                         ("5.03", "5.03mil"), ("359.5", ""), ("5.03", "nan"), ("359.5", "inf")):
            self.verify(2, actual=self.change(old, new))


if __name__ == "__main__":
    unittest.main(verbosity=2)
