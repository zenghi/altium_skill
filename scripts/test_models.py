"""Synthetic 3D registration tests. No AD session or STEP files required."""
import contextlib
import io
import unittest
from pathlib import Path
from unittest.mock import patch

if __package__:
    from .check_models import check
else:
    from check_models import check

EX = Path(__file__).resolve().parent.parent / "assets/models/example"
PARTS = EX / "parts.csv"
MODELS = EX / "models.csv"


class Models(unittest.TestCase):
    def run_case(self, source):
        data = PARTS.read_text(encoding="utf-8")
        with patch.object(Path, "open", side_effect=[io.StringIO(data), io.StringIO(source)]):
            with contextlib.redirect_stdout(io.StringIO()):
                return check(PARTS, MODELS)

    def test_good(self):
        self.assertEqual(self.run_case(MODELS.read_text(encoding="utf-8")), 0)

    def test_fault(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check(PARTS, EX / "fault.csv"), 1)
        for msg in ("缺少登记", "库版本", "BARE", "ModelRef", "未验证", "MaxZ_mm"):
            self.assertIn(msg, output.getvalue())

    def test_fields(self):
        source = MODELS.read_text(encoding="utf-8")
        for old, new in (("DemoJ.step", ""), ("Demo drawing B", "?"), ("Pin1 left", ""),
                         ("1,Mock review J1", "0,Mock review J1"), ("Mock review J1", ""),
                         ("9,5,-2,7", "0,5,-2,7"), ("9,5,-2,7", "9,5,NaN,7"),
                         ("9,5,-2,7", "9,5,-2,6"), ("Copper test pad only", ""),
                         ("DEMO-J", "NO_PART"), ("DEMO_CONN,B", "DEMO_CONN,C")):
            with self.subTest(old=old, new=new):
                self.assertEqual(self.run_case(source.replace(old, new)), 1)

    def test_duplicate_empty_and_malformed(self):
        source = MODELS.read_text(encoding="utf-8")
        self.assertEqual(self.run_case(source + source.splitlines()[1]), 1)
        self.assertEqual(self.run_case(source.splitlines()[0]), 1)
        with self.assertRaises(ValueError):
            self.run_case("Invalid\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
