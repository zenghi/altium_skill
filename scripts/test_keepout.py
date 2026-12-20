"""Regression tests for the synthetic keepout tables. No AD or user data needed."""
import contextlib
import csv
import io
from pathlib import Path
import shutil
import tempfile
import unittest

from check_keepout import main


ROOT = Path(__file__).resolve().parents[1] / "assets" / "clearance"


class Keepout(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "样本"

    def sample(self, name="good"):
        shutil.copytree(ROOT / name, self.folder, dirs_exist_ok=True)

    def edit(self, table, change):
        path = self.folder / (table + ".csv")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            rows = list(reader)
            fields = reader.fieldnames
        change(rows)
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def result(self, code, folder=None):
        output = io.StringIO()
        with contextlib.redirect_stderr(output), contextlib.redirect_stdout(output):
            actual = main([str(folder or self.folder)])
        text = output.getvalue()
        self.assertEqual(actual, code, text)
        if code:
            self.assertNotIn("预筛通过", text)
        return text

    def test_examples_and_empty_templates(self):
        self.assertIn("[特许] ANT_CU × FEED1", self.result(0, ROOT / "good"))
        out = self.result(1, ROOT / "bad")
        self.assertEqual(out.count("[冲突]"), 11)
        self.assertEqual(out.count("× V1 ("), 4)
        for token in ("X[12,12]", "Z[6,6]", "FILL, L2", "PAD, L4", "SCREW", "BATTERY", "CASE", "COMPONENT"):
            self.assertIn(token, out)
        self.result(2, ROOT)

    def test_exceptions_are_exact_and_not_silent(self):
        self.sample()
        self.edit("exceptions", list.clear)
        self.assertIn("[冲突] ANT_CU × FEED1", self.result(1))
        self.sample("bad")
        self.edit("exceptions", lambda rows: rows.append(
            dict(rows[0], Object="V1", Layer="L2", Reason="虚构单层特许")))
        out = self.result(1)
        self.assertIn("[特许] ANT_CU × V1 (VIA, L2)", out)
        self.assertEqual(out.count("[冲突] ANT_CU × V1"), 3)

    def test_invalid_fields(self):
        cases = (
            ("setup", 0, {"Layers": "L1|L2|L4"}),
            ("setup", 0, {"Units": "mil"}),
            ("setup", 0, {"XYDatum": ""}),
            ("setup", 0, {"Layers": "L1|L2|L2|L4"}),
            ("keepouts", 0, {"Forbid": "TRACKS"}),
            ("keepouts", 0, {"Layers": ""}),
            ("keepouts", 0, {"Layers": "SPACE"}),
            ("keepouts", 2, {"ZMin": "-", "ZMax": "-"}),
            ("objects", 0, {"Kind": "WRONG"}),
            ("objects", 0, {"XMin": "NaN"}),
            ("objects", 0, {"XMax": "15.8"}),
            ("objects", 0, {"YMin": "7.1"}),
            ("objects", 1, {"Object": "feed1"}),
            ("objects", 4, {"Layers": "L1|L4"}),
            ("objects", 4, {"Layers": "L5"}),
            ("objects", 7, {"ZMin": "", "ZMax": ""}),
            ("objects", 7, {"ZMin": "-", "ZMax": "-"}),
            ("coverage", 0, {"Count": "1"}),
            ("coverage", 0, {"Count": "-1"}),
            ("exceptions", 0, {"Layer": "L2"}),
            ("exceptions", 0, {"Reason": ""}),
            ("exceptions", 0, {"Object": "*"}),
        )
        for table, i, changes in cases:
            with self.subTest(table=table, field=changes):
                self.sample()
                self.edit(table, lambda rows: rows[i].update(changes))
                self.result(2)

    def test_counts_include_zero_and_omissions(self):
        for table in ("setup", "objects", "coverage", "keepouts"):
            self.sample()
            self.edit(table, list.clear)
            self.result(2)
        self.sample()
        self.edit("coverage", lambda rows: rows.pop(0))  # explicitly verified absence
        self.result(2)
        self.sample()
        self.edit("objects", lambda rows: rows.pop(2))
        self.result(2)

    def test_layer_filter_and_z_for_copper(self):
        self.sample()
        self.edit("keepouts", lambda rows: rows.append(
            dict(rows[0], Zone="Z_A", Mode="XYZ", Forbid="FILL", Layers="L2", ZMin="-1", ZMax="0",
                 XMin="6", XMax="8", YMin="6", YMax="8")))
        self.assertIn("GND2 缺少 Z", self.result(2))
        self.edit("objects", lambda rows: rows[2].update(ZMin="-0.30", ZMax="-0.26"))
        self.assertIn("[冲突] Z_A × GND2", self.result(1))
        self.edit("objects", lambda rows: rows[2].update(ZMin="-1.30", ZMax="-1.26"))
        self.result(0)  # same XY as VCC3, but L3 is not selected by Z_A


if __name__ == "__main__":
    unittest.main(verbosity=2)
