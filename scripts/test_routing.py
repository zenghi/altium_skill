"""Regression cases for straight pad exits, route length and screening scope."""
import csv
from pathlib import Path
import tempfile
import unittest

from check_routing import analyze, PADS, TRACKS


EX = Path(__file__).resolve().parents[1] / "assets/routing/example"


class Routing(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        with (EX / "pads.csv").open(encoding="utf-8", newline="") as stream:
            self.pad = next(csv.DictReader(stream))
        with (EX / "tracks.csv").open(encoding="utf-8", newline="") as stream:
            self.track = next(csv.DictReader(stream))

    def save(self, name, fields, rows):
        path = self.root / name
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            out = csv.DictWriter(stream, fieldnames=fields)
            out.writeheader()
            out.writerows(rows)
        return path

    def check(self, *tracks):
        return analyze(self.save("目标.csv", PADS, [self.pad]),
                       self.save("铜.csv", TRACKS, tracks))[0][1]

    def test_chip_exit(self):
        self.pad.update(Kind="CHIP", Lead_mm="0.20")
        self.assertIn("未等宽", str(self.check(self.track)["issues"]))
        self.assertFalse(self.check(dict(self.track, Width_mm=".4"))["issues"])
        self.pad.update(Lead_mm=".19")
        self.assertIn("0.20", str(self.check(dict(self.track, Width_mm=".4"))["issues"]))

    def test_examples(self):
        a, b = [s for _, s in analyze(EX / "pads.csv", EX / "tracks.csv")]
        self.assertEqual(a["issues"] + b["issues"], [])
        self.assertAlmostEqual(a["lead"], 5.4)
        self.assertEqual(b["changes"], 1)
        self.assertEqual(b["turns"], 1)
        self.assertAlmostEqual(b["bound"], 2 + 8**0.5)
        a, b = [s for _, s in analyze(EX / "pads.csv", EX / "fault.csv")]
        self.assertEqual(a["turns"], 4)
        self.assertAlmostEqual(abs(a["offset"]), .05)
        self.assertGreater(a["length"], a["bound"])
        self.assertEqual(b["changes"], 3)
        self.assertAlmostEqual(b["lead"], .1)
        for keyword in ("起线偏心", "绕行", "拐点"):
            self.assertIn(keyword, str(a["issues"]))
        for keyword in ("首段未等宽", "额外换层", "直出"):
            self.assertIn(keyword, str(b["issues"]))

    def test_same_width_collinear_split(self):
        a = dict(self.track, X2_mm="9.2")
        b = dict(self.track, X1_mm="9.2", Seq="2")
        self.assertEqual(self.check(a, b)["issues"], [])
        self.assertIn("直出", str(self.check(a, dict(b, Width_mm="0.1"))["issues"]))
        self.assertEqual(self.check(dict(a, X2_mm="9"), dict(b, X1_mm="9", Width_mm=".2"))["issues"], [])

    def test_rotated_exit(self):
        self.pad.update(Exit_deg="225", EndX_mm="8", EndY_mm="3")
        r = self.check(dict(self.track, X2_mm="8", Y2_mm="3"))
        self.assertEqual(r["issues"], [])
        self.assertAlmostEqual(r["lead"], 8**.5 - .6)
        self.pad.update(Exit_deg="45")
        self.assertIn("直出", str(self.check(dict(self.track, X2_mm="8", Y2_mm="3"))["issues"]))

    def test_reversal_and_wrong_end(self):
        r = self.check(dict(self.track, X2_mm="3"),
                       dict(self.track, Seq="2", X1_mm="3", X2_mm="5"))
        self.assertIn("折返", str(r["issues"]))
        self.assertIn("端点", str(r["issues"]))

    def test_equal_length_two_turns(self):
        self.pad.update(EndY_mm="6")
        r = self.check(dict(self.track, X2_mm="8"),
                       dict(self.track, Seq="2", X1_mm="8", X2_mm="7", Y2_mm="6"),
                       dict(self.track, Seq="3", X1_mm="7", Y1_mm="6", Y2_mm="6"))
        self.assertAlmostEqual(r["bound"], r["length"])
        self.assertIn("拐点", str(r["issues"]))

    def test_non_octilinear(self):
        r = self.check(dict(self.track, Y2_mm="6.3"))
        self.assertIsNone(r["bound"])
        self.assertIn("45°", str(r["issues"]))

    def test_width_is_independent_of_coordinate_tolerance(self):
        self.pad.update(Kind="POWER", Tol_mm=".15")
        r = self.check(dict(self.track, Width_mm=".30"))
        self.assertIn("首段未等宽", str(r["issues"]))
        a = dict(self.track, X2_mm="9.3", Width_mm=".4")
        b = dict(self.track, Seq="2", X1_mm="9.3", Width_mm=".41")
        self.assertIn("直出", str(self.check(a, b)["issues"]))
        self.assertEqual(self.check(a, dict(b, Width_mm=".4000000001"))["issues"], [])

    def test_power_neck_after_lead(self):
        self.pad.update(Kind="POWER", EndLayer="L2")
        a = dict(self.track, X2_mm="8", Width_mm=".4")
        b = dict(self.track, Seq="2", X1_mm="8", X2_mm="6", Width_mm=".01", Layer="L2")
        c = dict(b, Seq="3", X1_mm="6", X2_mm="4")
        r = self.check(a, b, c)
        self.assertEqual((r["min_width"], r["min_seq"]), (.01, 2))
        self.assertIn("缩颈", str(r["issues"]))
        self.pad.update(Kind="SIGNAL")
        self.assertEqual(self.check(a, b, c)["issues"], [])

    def test_rounding_on_rotated_route(self):
        self.pad.update(Exit_deg="30", EndX_mm="15.196152", EndY_mm="8")
        a = dict(self.track, X2_mm="12.598077", Y2_mm="6.5")
        b = dict(self.track, Seq="2", X1_mm="12.598077", Y1_mm="6.5",
                 X2_mm="15.196152", Y2_mm="8")
        r = self.check(a, b)
        self.assertEqual(r["issues"], [])
        self.assertEqual(r["turns"], 0)
        self.assertAlmostEqual(r["lead"], 5.4, places=5)
        self.assertIn("45°", str(self.check(dict(a, Y2_mm="6.51"),
                                            dict(b, Y1_mm="6.51"))["issues"]))

    def test_short_jog_does_not_count_as_straight(self):
        a = dict(self.track, X2_mm="9.999")
        b = dict(self.track, Seq="2", X1_mm="9.999")
        self.assertEqual(self.check(a, b)["issues"], [])
        r = self.check(dict(a, Y2_mm="5.0001"), dict(b, Y1_mm="5.0001"))
        self.assertIn("直出", str(r["issues"]))
        self.assertIsNone(r["bound"])

    def test_side_and_rear_bounds_are_informational(self):
        for end_x in (9, 10):
            self.pad.update(EndX_mm=str(end_x), EndY_mm="8")
            points = [(10, 5), (9, 5), (8.5, 5.5), (8.5, 8 - (end_x - 8.5)), (end_x, 8)]
            segments = [dict(self.track, Seq=str(i), X1_mm=x, Y1_mm=y, X2_mm=u, Y2_mm=v)
                        for i, ((x, y), (u, v)) in enumerate(zip(points, points[1:]), 1)]
            r = self.check(*segments)
            self.assertGreater(r["length"], r["bound"])
            self.assertFalse(r["forward"])
            self.assertEqual(r["turns"], 3)
            self.assertEqual(r["issues"], [])
        self.pad.update(EndX_mm="10", EndY_mm="5")
        r = self.check(dict(self.track, X2_mm="8"),
                       dict(self.track, Seq="2", X1_mm="8", X2_mm="10"))
        self.assertIn("折返", str(r["issues"]))

    def test_input_validation(self):
        for tweak in [dict(Frame="other"), dict(Net="GND"), dict(X2_mm="10"),
                      dict(Seq="2"), dict(Width_mm="0"), dict(X2_mm="nan"),
                      dict(Route="Z"), dict(Layer="L2"), dict(Y1_mm="")]:
            with self.subTest(tweak=tweak), self.assertRaises(ValueError):
                self.check(dict(self.track, **tweak))
        with self.assertRaises(ValueError):
            self.check()
        with self.assertRaises(ValueError):
            self.check(self.track, dict(self.track, Seq="2"))
        self.pad["Tol_mm"] = ".4"
        with self.assertRaises(ValueError):
            self.check(self.track)


if __name__ == "__main__":
    unittest.main(verbosity=2)
