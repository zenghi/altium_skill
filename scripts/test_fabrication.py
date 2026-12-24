"""Independent mock process cards. No real safety limits or guaranteed pricing."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest

if __package__:
    from .check_fabrication import inspect, main
else:
    from check_fabrication import inspect, main


class Fabrication(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.assets = Path(__file__).resolve().parents[1] / "assets/fabrication"
        for p in (self.assets / "example").glob("*.csv"):
            shutil.copyfile(p, self.root / p.name)

    def edit(self, name, old, new):
        p = self.root / (name + ".csv")
        s = p.read_text(encoding="utf-8")
        self.assertIn(old, s)
        p.write_text(s.replace(old, new), encoding="utf-8")

    def add(self, name, *rows):
        with (self.root / (name + ".csv")).open("a", encoding="utf-8") as f:
            f.write("\n".join(rows) + "\n")

    def test_margin_and_cost(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main([str(self.root), "--json"]), 0)
        data = json.loads(out.getvalue())
        r = {m["metric"]: m for m in data["results"]}
        self.assertEqual(r["VIA_RING_MM"]["margin"], "0.00")
        self.assertEqual(r["HOLE_GAP_MM"]["value"], "0.30")
        self.assertAlmostEqual(float(r["PASTE_AR"]["value"]), 5/6)
        self.assertEqual(r["SKEW_PS"]["margin"], "5")
        self.assertEqual([q["panels"] for q in data["quotes"]], [11, 9])
        self.assertEqual([q["total"] for q in data["quotes"]], ["843", "1006.5"])

    def test_coverage_and_boundaries(self):
        self.edit("measurements", "0.30,0.50", "0.30,0.49")
        self.edit("measurements", "2.8,", "3.01,")
        self.edit("measurements", "220,5,", "250,0,")
        self.edit("measurements", "USB-GAP", "OTHER")
        self.add("limits", "X,DRILL_AR,,5,Demo")
        self.add("measurements", "X,DRILL_AR,1.6,0.3,,Demo")
        self.assertEqual(inspect(self.root)["review"], 6)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(self.root)]), 1)

    def test_via_floor_applies_even_if_ring_adequate(self):
        self.edit("measurements", "0.30,0.50", "0.25,0.50")
        self.assertEqual(inspect(self.root)["review"], 1)
        self.add("limits", "GND-V01,VIA_OUTER_MM,0.5,,Demo")
        self.add("measurements", "GND-V01,VIA_OUTER_MM,0.60,,,Demo")
        self.assertEqual(inspect(self.root)["review"], 2)

    def test_insulation_pair(self):
        self.add("limits", "MOCK,AIR_MM,1,,Example")
        self.add("measurements", "MOCK,AIR_MM,5,,,Example")
        self.assertEqual(inspect(self.root)["review"], 1)
        self.add("limits", "MOCK,CREEP_MM,2,,Example")
        self.add("measurements", "MOCK,CREEP_MM,5,,,Example")
        self.assertEqual(inspect(self.root)["review"], 0)

    def test_mismatched_bids(self):
        self.edit("quotes", "CNY,101,12", "EUR,101,12")
        with self.assertRaises(ValueError):
            inspect(self.root)

    def test_invalid_or_empty(self):
        with self.assertRaises(ValueError):
            inspect(self.assets)
        self.edit("measurements", "0.50,,", "NaN,,")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as ex:
            main([str(self.root)])
        self.assertEqual(ex.exception.code, 2)
        self.add("limits", "GND-V01,VIA_RING_MM,0.10,,Example")
        with self.assertRaisesRegex(ValueError, "重复"):
            inspect(self.root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
