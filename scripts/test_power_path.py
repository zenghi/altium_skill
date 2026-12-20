"""Independent unit checks for series DC estimates and input validation."""
from decimal import Decimal as D
from pathlib import Path
import tempfile
import unittest

from check_power_path import analyze

POWER = Path(__file__).resolve().parents[1] / "assets/power"
EXAMPLE = POWER / "example/path.csv"
HEADER = (POWER / "path.csv").read_text(encoding="utf-8-sig").strip()
FWD = "OUT,A,REG+,VCC,CU,10,2,35,,geometry"
RET = "RET,B,GND,REG-,R,,,,3,measurement"


class PowerPath(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "实测.csv"

    def write(self, *rows):
        self.path.write_text("\n".join([HEADER, *rows]) + "\n", encoding="utf-8-sig")
        return self.path

    def test_units_and_temperature(self):
        path = self.write(FWD, RET)
        sections, drop, _ = analyze(path, "2", "20", "10")
        self.assertEqual(sections[0][4], D("2.463"))
        self.assertEqual(drop, D("10.926"))
        self.assertEqual(sections[1][6], D("12"))
        hotter, *_ = analyze(path, "2", "120", "10")
        self.assertEqual(hotter[0][4], D("2.463") * D("1.393"))
        self.assertEqual(hotter[1][4], D("3"))

    def test_boundary(self):
        _, _, margin = analyze(self.write(FWD, RET), "2", "20", "10.926")
        self.assertEqual(margin, 0)

    def test_copper_neck(self):
        parts, total, margin = analyze(EXAMPLE, "2", "85", "40")
        self.assertEqual(max(parts, key=lambda s: s[5])[1], "F2")
        self.assertEqual(round(total, 4), D("44.5279"))
        self.assertLess(margin, 0)
        self.path.write_text(EXAMPLE.read_text(encoding="utf-8").replace(",0.25,35,", ",1,35,"),
                             encoding="utf-8")
        _, revised, new_margin = analyze(self.path, "2", "85", "40")
        self.assertEqual(round(revised, 4), D("33.3961"))
        self.assertGreater(new_margin, 0)

    def test_paths(self):
        for rows in [(), (FWD,), (RET,), (RET, FWD), (FWD, RET, FWD),
                     (FWD, RET.replace(",B,", ",A,")), (FWD, RET.replace("GND", "VCC")),
                     (FWD, RET.replace("REG-", "REG+")),
                     (FWD, "OUT,C,P,X,R,,,,5,lab", RET),
                     (FWD, "OUT,C,VCC,REG+,R,,,,5,lab", RET)]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                analyze(self.write(*rows), "2", "20", "40")

    def test_source_and_model(self):
        for row in [FWD.replace("geometry", ""), FWD.replace("35,,", "35,1,"),
                    FWD.replace(",CU,", ",R,"), FWD.replace("35", "0"),
                    FWD.replace(",2,", ",-2,"), FWD.replace("35", "nan"), FWD + ",extra"]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                analyze(self.write(row, RET), "2", "20", "40")

    def test_out_of_domain(self):
        for args in [("0", "85", "40"), ("2", "inf", "40"), ("2", "20", "-1"),
                     ("2A", "20", "40"), ("2", "151", "40"), ("2", "-56", "40")]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                analyze(EXAMPLE, *args)


if __name__ == "__main__":
    unittest.main(verbosity=2)
