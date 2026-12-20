"""DC barrel model regression tests, no PCB software required."""
import contextlib
import io
import json
import math
import unittest

if __package__:
    from .via_calc import main
else:
    from via_calc import main


BASE = "--span-mm 1.6 --plating-um 20 --temp-c 80 --current-a 3 --via 0.20 1"


class ViaTests(unittest.TestCase):
    def run_case(self, command, expected=0):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try:
                code = main(command.split() + ["--json"])
            except SystemExit as exc:
                code = exc.code
        self.assertEqual(code, expected, buf.getvalue())
        if code == 0:
            return json.loads(buf.getvalue())

    def test_si_units(self):
        case = self.run_case(BASE)["cases"][0]
        section = math.pi * ((120e-6)**2 - (100e-6)**2)
        resistance = 17.241e-9 * 1.2358 * 0.0016 / section
        self.assertAlmostEqual(case["area_per_via_mm2"], section * 1e6)
        self.assertAlmostEqual(case["single_mohm"], resistance * 1000)
        self.assertAlmostEqual(case["drop_mv"], resistance * 3000)
        self.assertAlmostEqual(case["group_loss_mw"], resistance * 9000)

    def test_parallel_and_diameter(self):
        one, pair, larger = self.run_case(BASE + " --via 0.20 2 --via 0.30 1")["cases"]
        self.assertEqual(pair["ideal_per_via_a"], 1.5)
        for key in ("drop_mv", "group_loss_mw", "group_mohm"):
            self.assertAlmostEqual(pair[key] * 2, one[key])
            self.assertAlmostEqual(larger[key] / one[key], .6875)
        self.assertAlmostEqual(larger["ratio_to_first"], .6875)

    def test_span_and_temperature(self):
        nominal = self.run_case(BASE.replace("80", "20"))["cases"][0]
        short = self.run_case(BASE.replace("1.6", "0.4"))["cases"][0]
        self.assertAlmostEqual(short["drop_mv"] / nominal["drop_mv"], 1.2358 / 4)
        custom = self.run_case(BASE.replace("80", "-20") + " --rho20-nohm-m 18 --alpha-ppm 4000")
        self.assertAlmostEqual(custom["rho_nohm_m"], 18 * .84)

    def test_bad_inputs(self):
        for command in (BASE.replace("1.6", "0"), BASE.replace("1.6", "inf"),
                        BASE.replace("20 ", "-1 "), BASE.replace("80", "nan"),
                        BASE.replace("80", "-300"), BASE.replace("-a 3", "-a -2"),
                        BASE + " --via 0.2 2.5", BASE + " --via 0.2 0", BASE + " --via 0 2",
                        BASE + " --via nan 2", BASE + " --via 0.2", BASE.split("--via")[0],
                        BASE.replace("80", "-20") + " --alpha-ppm 30000"):
            with self.subTest(command=command):
                self.run_case(command, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
