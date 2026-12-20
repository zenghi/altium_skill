"""Offline tests for the one-port checker. Uses synthetic data only."""

import contextlib
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

if __package__:
    from .check_s11 import main
else:
    from check_s11 import main


DEMO = Path(__file__).resolve().parent.parent / "assets" / "rf" / "demo.s1p"
BAND = ["--band-mhz", "2400", "2500"]
STEP = ["--max-step-mhz", "25"]
LIMIT = ["--limit-db", "-10"]
FULL = BAND + STEP + LIMIT


class S11(unittest.TestCase):
    def run_check(self, expected, args=FULL, source=None, filename=DEMO):
        out = io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(contextlib.redirect_stderr(out))
            if source is not None:
                stack.enter_context(patch.object(Path, "open", return_value=io.StringIO(source)))
            try:
                code = main([str(filename), *args, "--all", "--json"])
            except SystemExit as error:
                code = error.code
        self.assertEqual(expected, code, out.getvalue())
        return json.loads(out.getvalue()) if code != 2 else None

    def test_demo_and_threshold(self):
        r = self.run_check(0)
        self.assertEqual((r["selected_count"], r["sweep_count"]), (5, 7))
        self.assertEqual(r["worst"]["mhz"], 2400)
        self.assertEqual(r["minimum"]["s11_db"], -20)
        self.assertAlmostEqual(r["minimum"]["r_ohm"], 50 * 1.1 / 0.9)
        self.assertAlmostEqual(r["minimum"]["vswr"], 1.1 / 0.9)
        self.run_check(0, BAND + STEP + ["--limit-db", "-11"])
        r = self.run_check(1, BAND + STEP + ["--limit-db", "-13"])
        self.assertEqual((r["over_count"], r["first_over"]["mhz"]), (2, 2400))

    def test_units_format_and_impedance(self):
        for unit, freq in [("GHZ", "2.4"), ("MHz", "2400"), ("kHz", "2.4e6"), ("Hz", "24e8")]:
            for fmt, pair in [("RI", "0 .5"), ("MA", ".5 90"), ("DB", "-6.020599913279624 90")]:
                with self.subTest(unit=unit, fmt=fmt):
                    text = f"! header\n# S {unit} R 75 {fmt} ! 案例\n\n{freq}\t{pair} ! inline\n"
                    p = self.run_check(3, [], text)["worst"]
                    self.assertEqual(p["mhz"], 2400)
                    self.assertAlmostEqual(p["r_ohm"], 45)
                    self.assertAlmostEqual(p["x_ohm"], 60)
                    self.assertAlmostEqual(p["return_loss_db"], 6.020599913279624)
                    self.assertAlmostEqual(p["vswr"], 3)

    def test_match_open_short_and_active(self):
        text = "# MHz S MA R 50\n1 0 0\n2 1 360\n3 1 180\n4 1.01 0"
        r = self.run_check(3, [], text)
        match, opened, short, active = r["points"]
        self.assertEqual((match["s11_db"], match["return_loss_db"]), ("-inf", "inf"))
        self.assertEqual((match["vswr"], match["r_ohm"]), (1, 50))
        self.assertEqual((opened["vswr"], opened["r_ohm"]), ("inf", "inf"))
        self.assertEqual((short["r_ohm"], short["x_ohm"]), (0, 0))
        self.assertTrue(active["active_or_error"])
        self.assertIsNone(active["vswr"])
        anomaly = "# MHz S RI R 50\n2400 0.1 0\n2425 0 1.1"
        args = ["--band-mhz", "2400", "2425"] + LIMIT + STEP
        self.assertEqual(self.run_check(3, args, anomaly)["abnormal_count"], 1)

    def test_missing_conditions(self):
        for args in ([], BAND + LIMIT, BAND + STEP, LIMIT + STEP):
            self.assertTrue(self.run_check(3, args)["issues"])
        self.assertEqual(self.run_check(3, ["--band-mhz", "1", "2"] + STEP + LIMIT)["worst"], None)
        self.run_check(3, ["--band-mhz", "2401", "2499"] + STEP + LIMIT)
        self.run_check(3, BAND + LIMIT + ["--max-step-mhz", "24.9"])

    def test_gap_and_failure_coexist(self):
        text = "# MHz S DB R 50\n2400 -8 10\n2500 -20 45"
        r = self.run_check(1, FULL, text)
        self.assertEqual(r["largest_step_mhz"], 100)
        self.assertTrue(r["issues"])

    def test_exact_decimal_spacing(self):
        text = "# GHz S DB R 50\n2.4001 -11 0\n2.4002 -10 0\n2.4003 -12 0"
        args = ["--band-mhz", "2400.1", "2400.3", "--max-step-mhz", "0.1"] + LIMIT
        self.run_check(0, args, text)

    def test_invalid_args(self):
        for args in (["--limit-db", "10"], ["--max-step-mhz", "0"], ["--band-mhz", "2", "2"],
                     ["--band-mhz", "-1", "5"], ["--limit-db", "nan"],
                     ["--max-step-mhz", "1e9999999999999999999"]):
            self.run_check(2, args)
        self.run_check(2, filename="not.s2p")

    def test_invalid_files(self):
        for header in ("", "[Version] 2.0", "#", "# GHz S MA", "# Hz Y RI R 50",
                       "# cm S RI R 75", "# Hz S DB R 0", "# Hz S DB R -1", "# Hz S RI R nan"):
            self.run_check(2, source=header + "\n1 0 0")
        for rows in ("", "1 0", "1 0 0 0 0", "1 nan 0", "-1 0 0", "1 -1 0", "1 1 inf",
                     "1 0 0\n1 1 1", "1 0 0\n0.9 1 0", "# MHz S RI R 50\n1 0 0"):
            self.run_check(2, source="# MHz S MA R 50\n" + rows)
        self.run_check(2, source="# MHz S DB R 50\n1 1e10 0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
