"""Run offline with fixtures and bundled metadata. No AD or user project."""
import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check_assembly import check_html, load_plan
from ibom_data import read_html

SCRIPTS = Path(__file__).resolve().parent
ASSETS = SCRIPTS.parent / "assets"
EX = ASSETS / "example"
PINS = ASSETS / "pins" / "example"
CHECK = "check_assembly.py"
GOOD = (EX / "assembly.csv", "--html", EX / "master.html")


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def run_script(self, code, script, *args):
        cmd = [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / script), *map(str, args)]
        result = subprocess.run(cmd, capture_output=True, encoding="utf-8", cwd=self.root)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, code, output)
        self.assertNotIn("Traceback", output)
        return output

    def test_scaffold(self):
        root = self.root / "示例板"
        args = ("new_project.py", root, "--rev", "R1", "--variant", "快速验证")
        self.run_script(0, *args)
        self.assertTrue((root / "Review/R1/快速验证/assembly.csv").is_file())
        self.assertTrue((root / "Review/R1/快速验证/placement/actual.csv").is_file())
        self.assertTrue((root / "Review/R1/快速验证/routing/pads.csv").is_file())
        self.assertFalse((root / "Review/R1/快速验证/power").exists())
        self.assertFalse((root / "Review/R1/快速验证/rf").exists())
        self.assertTrue((root / "Outputs/R1/快速验证/IBOM").is_dir())
        start = root / "START.md"
        self.assertIn("示例板 · R1 · 快速验证", start.read_text(encoding="utf-8"))
        self.assertIn("Mechanical 1", start.read_text(encoding="utf-8"))
        for name in ("outline.csv", "models.csv", "layers.csv", "rlc.csv", "orientation.csv"):
            self.assertEqual((root / "Review" / name).read_bytes(), (ASSETS / "project" / name).read_bytes())
        self.assertEqual(list((root / "Library/Models/RLC").iterdir()), [])
        self.assertEqual((root / "Review/layer-plan.csv").read_bytes(),
                         (ASSETS / "knowledge/mechanical_layers.csv").read_bytes())
        self.assertEqual((root / "Review/library-layers.csv").read_bytes(),
                         (ASSETS / "project/layers.csv").read_bytes())
        self.run_script(2, "check_layers.py", root / "Review/layers.csv")
        rules = (root / "Review/rules.csv").read_text(encoding="utf-8")
        for field, size in (("ViaHole", "0.30"), ("ViaDiameter", "0.50"), ("ViaRing", "0.10")):
            self.assertIn(f"{field},普通镀通孔,待核,{size},{size},", rules)
        start.write_text("keep", encoding="utf-8")
        self.run_script(2, *args)
        self.assertEqual(start.read_text(encoding="utf-8"), "keep")
        self.run_script(2, "new_project.py", self.root / "x", "--variant", "../other")

    def test_pins(self):
        self.run_script(0, "check_pins.py", PINS)
        self.run_script(2, "check_pins.py", ASSETS / "pins")
        work = self.root / "pins"
        shutil.copytree(PINS, work)
        mapping = work / "pinmap.csv"
        swapped = mapping.read_text(encoding="utf-8").replace("1,1", "1,2").replace("2,2", "2,1")
        mapping.write_text(swapped, encoding="utf-8")
        self.assertIn("Pin Map", self.run_script(1, "check_pins.py", work))
        shutil.copyfile(PINS / "pinmap.csv", mapping)
        pads = work / "pcblib.csv"
        pads.write_text("Pad\n1\n2\n3\n4\n5\nS\n", encoding="utf-8")
        self.assertIn("Pad S", self.run_script(1, "check_pins.py", work))

    def test_two_formats(self):
        for name in ("master", "release"):
            page = EX / (name + ".html")
            out = self.run_script(0, CHECK, EX / "assembly.csv", "--html", page,
                                  "--bom", EX / "bom.csv", "--pnp", EX / "pnp.csv")
            self.assertIn("顶 4 底 1", out)
            self.assertIn("PnP 4", out)
            self.assertIn("🔧", read_html(page)["metadata"]["title"])

    def test_inspection_and_bad_input(self):
        out = self.run_script(0, CHECK, "--html", EX / "master.html", "--list")
        self.assertIn("已排除 | R9", out)
        self.run_script(2, CHECK, "--html", EX / "bom.csv")
        bad = self.root / "bad.html"
        bad.write_text('var pcbdata = JSON.parse(LZString.decompressFromBase64("A"))')
        self.run_script(2, CHECK, "--html", bad)
        self.run_script(2, CHECK, "--html", EX / "master.html", "--bom", EX / "bom.csv")

    def test_placement(self):
        bad = self.root / "place.csv"
        lines = (EX / "pnp.csv").read_text(encoding="utf-8").splitlines()
        lines = [s.replace("Bottom", "Top") for s in lines if not s.startswith("C2,")]
        lines.append("R9,R0603_IN,10,12,F,90")
        bad.write_text("\n".join(lines), encoding="utf-8-sig")
        out = self.run_script(1, CHECK, *GOOD, "--pnp", bad)
        for symptom in ("D1 Side", "缺失 C2", "多出 R9", "坐标重合"):
            self.assertIn(symptom, out)

    def test_bom_and_plan(self):
        bom = self.root / "bom.csv"
        data = (EX / "bom.csv").read_text(encoding="utf-8")
        bom.write_text(data.replace("U1,1", "U1,2").replace("DEMO-C16", "DEMO-C50"), encoding="utf-8")
        out = self.run_script(1, CHECK, *GOOD, "--bom", bom)
        self.assertIn("数量", out)
        self.assertIn("C1 MPN", out)
        data = (EX / "assembly.csv").read_text(encoding="utf-8")
        bad = self.root / "plan.csv"
        bad.write_text(data.replace("CTRL_01", "DNP"), encoding="utf-8")
        self.run_script(2, CHECK, bad, "--html", EX / "master.html")

    def test_geometry_and_groups(self):
        plan = load_plan(EX / "assembly.csv")
        board = read_html(EX / "master.html")
        board["edges"] = []
        board["footprints"][3]["pads"] = [{"layers": ["F"]}]
        both = board["bom"]["both"]
        both[1][0] = 2
        both[1][3].extend(both.pop(2)[3])
        board["bom"]["F"][0][3][0][1] = 2
        errors = []
        with contextlib.redirect_stdout(io.StringIO()):
            check_html(board, plan, errors)
        for expected in ("无板框", "D1 在本面", "同行混料", "封装索引错误"):
            self.assertIn(expected, "\n".join(errors))


def load_tests(loader, tests, pattern):
    tests.addTests(loader.discover(str(SCRIPTS), pattern="test_*.py"))
    return tests


if __name__ == "__main__":
    unittest.main(verbosity=2)
