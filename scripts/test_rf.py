"""Reference values, synthetic integration tests and failure modes for RF planning."""
import csv
import io
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest

from rf_calc import describe, line, synthesize, networks, input_z, worst, ratio
from plan_review import checks, topics, save
from new_project import create


class RF(unittest.TestCase):
    def test_elliptic_ratio(self):
        self.assertAlmostEqual(ratio(0.5), 0.781700961348, places=10)
        self.assertAlmostEqual(ratio(0.5 ** 0.5), 1, places=12)

    def test_dimensions(self):
        for gap, target in ((None, 0.35661), (0.18, 0.33552)):
            w = synthesize(4.2, .18, 50, gap)
            self.assertAlmostEqual(w, target, places=5)
            z, ee = line(4.2, .18, w, gap)
            self.assertAlmostEqual(z, 50, places=9)
            self.assertTrue(1 < ee < 4.2)
            self.assertGreater(line(4.2, .18, w-.01, gap)[0], z)
            scaled_gap = 2*gap if gap else None
            self.assertAlmostEqual(line(4.2, .36, w*2, scaled_gap)[0], z)

    def test_limits(self):
        for args in [(4, 0, 1), (0.9, .15, .3), (4, .15, .2, -1), (4, .1, float("nan"))]:
            with self.assertRaises(ValueError):
                line(*args)
        with self.assertRaises(ValueError):
            synthesize(4.2, .18, 1e4)

    def test_nominal_match(self):
        for load in (25-15j, 75+20j, 50+0j, 50+50j, 1-100j, 35+11j, 200-150j):
            for z0 in [50.0, 75.0]:
                nets = networks(load, z0)
                self.assertGreaterEqual(len(nets), 1)
                for net in nets:
                    self.assertAlmostEqual(abs(input_z(load, net) - z0), 0, places=8)
        self.assertEqual(networks(50+0j, 50), [(0, 0, 0)])
        self.assertRaises(ValueError, networks, -1+0j, 50)

    def test_component_order(self):
        net = networks(25-15j, 50)[0]
        self.assertEqual(describe(net, 2450), "源侧并地 C=1.2992 pF → 串联 L=2.5984 nH")
        self.assertEqual(worst([(2450, 25-15j)], net, 2450, 50, .05), "-26.29 dB @ 2450 MHz")
        self.assertAlmostEqual(abs(input_z(25-15j, net, 2) - (1/(.04j + 1/(25+65j)))), 0, places=9)


class Planning(unittest.TestCase):
    def test_knowledge(self):
        rows = checks(topics("all"))
        self.assertEqual(len(rows), 117)
        self.assertTrue(all(r["Status"] == "待验证" for r in rows))
        self.assertEqual(len(checks(topics("usb,power,power"))), 82)
        base = checks(topics("base"))
        self.assertEqual(len(base), 67)
        self.assertIn("PROBE01", {r["ID"] for r in base})
        self.assertTrue({"RF10", "RF11"} <= {r["ID"] for r in checks(topics("rf"))})
        self.assertTrue({"MEC01", "MEC02", "MEC03", "MEC04", "MEC05",
                         "LIB03", "LIB04", "LIB05", "LIB06", "LIB07", "LIB08", "LIB09"} <= {r["ID"] for r in base})
        self.assertEqual({r["ID"] for r in base if r["ID"].startswith("SILK")},
                         {f"SILK{i:02d}" for i in range(1, 5)})
        self.assertEqual({r["ID"] for r in base if r["ID"].startswith("ROUTE")},
                         {f"ROUTE{i:02d}" for i in range(1, 12)})
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            path = Path(tmp) / "checks.csv"
            save(rows, path)
            self.assertRaises(FileExistsError, save, rows, path)

    def test_project(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root = Path(tmp) / "主板"
            create(root, "R2", "WiFi", topics("mcu,power,rf"))
            variant = root / "Review/R2/WiFi"
            self.assertEqual(len(list((variant / "clearance").glob("*.csv"))), 5)
            self.assertTrue((variant / "expected.csv").is_file())
            self.assertTrue((root / "Review/layout.csv").is_file())
            for sub in ("power/loops.csv", "power/path.csv",
                        "silkscreen/expected.csv", "silkscreen/actual.csv",
                        "routing/pads.csv", "routing/tracks.csv",
                        "routing/vias.csv", "routing/review.csv",
                        "placement/constraints.csv", "placement/actual.csv"):
                self.assertEqual(len((variant / sub).read_text(encoding="utf-8-sig").splitlines()), 1)
            self.assertFalse((variant / "power/example").exists())
            self.assertFalse((variant / "placement/example").exists())
            self.assertFalse((variant / "routing/example").exists())
            self.assertFalse((variant / "silkscreen/example").exists())
            self.assertTrue((variant / "rf/paths.csv").is_file())
            self.assertFalse((variant / "rf/demo.s1p").exists())
            with (variant / "checks.csv").open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual({r["Topic"] for r in rows}, {"base", "rf", "mcu", "power"})
            self.assertNotIn("{{", (root / "START.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
