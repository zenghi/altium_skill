"""Synthetic checks for board and footprint mechanical layer registers."""
from contextlib import redirect_stdout, redirect_stderr
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check_layers as layers


ASSETS = Path(__file__).resolve().parents[1] / "assets"
EX = ASSETS / "layers/example"
BOARD = EX / "board.csv"
LIB = EX / "library.csv"


class Layers(unittest.TestCase):
    def verify(self, code, path, library=False):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            try:
                result = layers.main([str(path)] + (["--library"] if library else []))
            except SystemExit as exc:
                result = exc.code
        self.assertEqual(result, code, output.getvalue())
        return output.getvalue()

    def changed(self, old, new, path=BOARD):
        data = path.read_text(encoding="utf-8")
        self.assertIn(old, data)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        result = Path(temp.name) / "layers.csv"
        result.write_text(data.replace(old, new, 1), encoding="utf-8-sig")
        return result

    def test_examples(self):
        self.verify(0, BOARD)
        self.verify(0, LIB, True)
        out = self.verify(1, EX / "fault.csv")
        for term in ("M1 重复", "顶底反配", "LayerType", "层号不符", "Bottom 层号缺失",
                     "Evidence", "人工复核", "缺少必选角色 board_dims"):
            self.assertIn(term, out)

    def test_scopes(self):
        self.assertIn("封装图元不得使用", self.verify(1, BOARD, True))
        self.assertIn("缺少必选角色 profile", self.verify(1, LIB))
        self.assertIn("Scope", self.verify(1, self.changed("Pair,3D Body", "Single,3D Body")))
        self.assertIn("应留空", self.verify(1, self.changed("Shape,1,,", "Shape,1,8,")))
        self.assertIn("LayerType", self.verify(1, self.changed("3D Body", "N/A")))
        self.assertIn("人工复核", self.verify(1, self.changed("fab_notes", "CUSTOM")))

    def test_numbers(self):
        for value in ("0", "-1", "?", "1.0", "M13", "", "35"):
            with self.subTest(value=value):
                self.verify(1, self.changed(",13,14,", f",{value},14,"))
        for pair in ("01,14", "13,013", "13,12"):
            self.assertIn("重复", self.verify(1, self.changed(",13,14,", f",{pair},")))
        self.assertIn("顶底反配", self.verify(1, self.changed("21,22", "22,21", LIB), True))

    def test_evidence_and_roles(self):
        for marker in ("", " ", "待验证", "tbd", "N/A"):
            self.assertIn("Evidence", self.verify(1, self.changed("示例板 A 制板说明", marker)))
        for name in ("profile", "body_3d"):
            self.assertIn("角色重复", self.verify(1, self.changed("fab_notes", name)))
        self.assertIn("缺少必选角色 part_dims", self.verify(1, self.changed("part_dims", "", LIB), True))

    def test_input_errors(self):
        self.verify(2, ASSETS / "project/layers.csv")
        for old, new in (("Bottom", "Evidence"), ("Scope", "Scope,Extra"),
                         ("示例板 A 尺寸图", "x,y"), ("示例板 A 尺寸图", '"broken')):
            self.verify(2, self.changed(old, new))
        for old, new in (("13,14", "1,14"), ("Optional", "BAD"), ("fab_notes", "profile")):
            with patch.object(layers, "PLAN", self.changed(old, new, layers.PLAN)):
                self.verify(2, BOARD)


if __name__ == "__main__":
    unittest.main(verbosity=2)
