"""Synthetic corner cases for check_circuit, independent of Altium."""
import contextlib
import io
import json
import math
import unittest

if __package__:
    from .check_circuit import main
else:
    from check_circuit import main


LOGIC = "logic --voh-min 3.3 --vol-max 0.4 --vih-min 3.5 --vil-max 1.5 --noise-v 0"
ADC = "adc --bits 12 --r-ohm 11000 --c-pf 8 --error-lsb 0.5 --clock-mhz 20 --cycles 16"
BUS = ("i2c --vmin 3.3 --vmax 3.3 --vol-max 0.4 --iol-ma 3 --vih-min 2.31 --vil-max 0.99 "
       "--sink-leak-ua 10 --source-leak-ua 10 --c-pf 100 --tr-ns 300")
PAIR = BUS + " --pullup 4700 1 --pullup 4700 1"


class SchematicChecks(unittest.TestCase):
    def run_case(self, command, expected):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try:
                code = main(command.split() + ["--json"])
            except SystemExit as exc:
                code = exc.code
        self.assertEqual(code, expected, buf.getvalue())
        if code != 2:
            result = json.loads(buf.getvalue())
            self.assertEqual(bool(result["errors"]), bool(expected))
            return result["values"]

    def test_logic(self):
        self.assertAlmostEqual(self.run_case(LOGIC, 1)["高电平余量_V"], -0.2)
        good = LOGIC.replace("3.5", "2.0").replace("1.5", "0.8")
        self.run_case(good.replace("--noise-v 0", "--noise-v 0.4"), 0)
        self.assertAlmostEqual(self.run_case(good.replace("--noise-v 0", "--noise-v 0.41"), 1)["低电平余量_V"], -0.01)

    def test_adc(self):
        values = self.run_case(ADC, 0)
        self.assertAlmostEqual(values["最少周期"], 13 * math.log(2) * 88 * 0.02)
        self.run_case(ADC.replace("16", "15.5"), 1)
        self.run_case(ADC.replace("0.5", "0.25"), 1)
        self.run_case(ADC.replace("16", "16.5"), 0)

    def test_parallel_tolerance(self):
        values = self.run_case(PAIR, 0)
        self.assertAlmostEqual(values["并联最小_Ω"], 2326.5)
        self.assertAlmostEqual(values["并联最大_Ω"], 2373.5)
        self.assertAlmostEqual(values["所需灌电流_mA"], 2900 / 2326.5 + .01)
        self.assertAlmostEqual(values["稳态高电平下界_V"], 3.276265)
        self.assertAlmostEqual(values["上升时间_ns"], 204.41452, places=4)
        self.run_case(PAIR.replace("4700 1", "4700 60"), 1)
        self.run_case(BUS + " --pullup 4700 1", 1)
        self.run_case(BUS + " --pullup 1000 5", 1)

    def test_no_leakage(self):
        command = PAIR.replace("ua 10", "ua 0")
        tr = self.run_case(command, 0)["上升时间_ns"]
        self.assertAlmostEqual(tr, math.log(7 / 3) * 2373.5 * 0.1)
        self.run_case(command.replace("300", "203"), 0)
        self.run_case(PAIR.replace("300", "203"), 1)

    def test_thresholds_and_leakage(self):
        self.run_case(PAIR.replace("0.99", "0.39"), 1)
        self.run_case(PAIR.replace("2.31", "3.28"), 1)
        self.run_case(PAIR.replace("source-leak-ua 10", "source-leak-ua 2200"), 1)
        values = self.run_case(PAIR.replace("sink-leak-ua 10", "sink-leak-ua 450"), 1)
        self.assertIsNone(values["上升时间_ns"])

    def test_bad_values(self):
        for command in (LOGIC.replace("3.3", "nan"), LOGIC.replace("1.5", "inf"),
                        LOGIC.replace("noise-v 0", "noise-v -1"), ADC.replace("12", "0"),
                        ADC.replace("20", "0"), ADC.replace("0.5", "4096"),
                        ADC.replace("11000", "-10"), ADC.replace("0.5", "1e999999999"),
                        BUS, BUS + " --pullup 0 5", BUS + " --pullup 4700 100",
                        PAIR.replace("vmin 3.3", "vmin 5"), PAIR.replace("10 --source", "-5 --source")):
            with self.subTest(command=command):
                self.run_case(command, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
