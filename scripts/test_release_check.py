import contextlib
import csv
import hashlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import release_check as release
from new_project import create
from plan_review import topics

EX = Path(__file__).resolve().parents[1] / "assets/example"


class Release(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "板甲"
        with contextlib.redirect_stdout(io.StringIO()):
            create(self.root, "A", "Base", topics("base"))
        self.review = self.root / "Review/A/Base"
        self.out = self.root / "Outputs/A/Base"
        self.plan = self.review / "assembly.csv"
        self.plan.write_bytes((EX / "assembly.csv").read_bytes())
        self.checks = self.review / "checks.csv"
        self.manifest = self.review / "manifest.csv"
        self.report = self.base / "report"
        self.args = [self.root, "--rev", "A", "--variant", "Base", "--quiet",
                     "--html", "IBOM/file.html", "--bom", "Assembly/bom.csv",
                     "--pnp", "Assembly/pnp.csv", "--manifest", self.manifest,
                     "--assembly", self.plan, "--out", self.report]
        self.rows = []
        for role, name, src in [("IBOM", "IBOM/file.html", "master.html"),
                                ("BOM", "Assembly/bom.csv", "bom.csv"),
                                ("PNP", "Assembly/pnp.csv", "pnp.csv"),
                                ("OUTJOB", "Fab/drill.drl", None)]:
            content = (EX / src).read_bytes() if src else b"M48\nM30\n"
            (self.out / name).write_bytes(content)
            self.rows.append(["A", "Base", role, name, "2000-01-01T00:00:00Z",
                              hashlib.sha256(content).hexdigest()])

    def audit(self, expected):
        with self.manifest.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(release.FIELDS)
            writer.writerows(self.rows)
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(release.main(list(map(str, self.args))), expected)
            self.assertFalse(stream.getvalue())
        if expected == 2:
            return ""
        self.assertTrue((self.report / "inventory.csv").exists())
        result = (self.report / "review.md").read_text(encoding="utf-8")
        self.assertIn("未作生产放行", result)
        return result

    def test_drafts_and_mismatch(self):
        bom = self.out / "Assembly/bom.csv"
        bom.write_bytes(bom.read_bytes().replace(b"DEMO-MCU", b"OTHER"))
        self.rows[-1][0] = "B"
        os.utime(self.out / "Fab/drill.drl", (1, 1))
        result = self.audit(1)
        for message in ("合成示例", "摘要不符", "早于本次", "修订或变体", "尚未关闭", "OTHER"):
            self.assertIn(message, result)

    def test_extra_and_topics(self):
        self.args.extend(["--topics", "power"])
        (self.out / "Fab/old.drl").write_text("old", encoding="utf-8")
        self.rows[-1][-1] = ""
        result = self.audit(1)
        for message in ("未纳入预期清单", "PWR01", "预期摘要待独立确认"):
            self.assertIn(message, result)

    def test_traversal(self):
        self.rows[-1][3] = "../secret"
        self.audit(2)
        self.assertFalse(self.report.exists())

    def test_missing(self):
        self.rows[-1][3] = "Fab/preview.svg"
        (self.out / "Assembly/pnp.csv").write_bytes(b"")
        self.checks.write_text(self.checks.read_text(encoding="utf-8-sig").replace("待验证", "通过"),
                               encoding="utf-8")
        result = self.audit(1)
        for expected in ("缺文件", "预览", "文件为空", "缺实查"):
            self.assertIn(expected, result)

    def test_recorded_case(self):
        # Exercise only the positive audit path with synthetic fixtures, isolated from actual publishing.
        with self.checks.open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        with self.checks.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            for row in rows:
                writer.writerow(dict(row, Status="通过", Evidence="test", Observed="test"))
        with patch.object(release, "inspect", return_value=([], [1, "T", "H"])):
            self.plan.write_bytes(self.plan.read_bytes() + b"\n")
            self.assertIn("离线字段比对未见差异", self.audit(0))
            self.audit(2)


if __name__ == "__main__":
    unittest.main()
