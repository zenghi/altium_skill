"""Unit, envelope and output safety tests for the simple STEP writer."""
from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
import re
import tempfile
import unittest

from make_body_step import main


class BoxStep(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "试件.step"
        self.args = "--x 3.2 --y 1.6 --z-min 0.1 --z-max 1.3 --cx 1 --cy -1".split()

    def run_cli(self, args):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            try:
                return main([str(self.path), *args])
            except SystemExit as exc:
                return exc.code

    def test_geometry(self):
        self.assertEqual(self.run_cli(self.args), 0)
        s = self.path.read_text(encoding="ascii")
        self.assertIn("SI_UNIT(.MILLI.,.METRE.)", s)
        self.assertEqual(s.count("=FACE_SURFACE("), 6)
        points = re.findall(r"CARTESIAN_POINT\('',\((.+?)\)\)", s)
        self.assertEqual(len(set(points)), 8)
        xyz = [tuple(map(float, p.split(","))) for p in points]
        self.assertEqual([(min(a), max(a)) for a in zip(*xyz)],
                         [(-.6, 2.6), (-1.8, -.2), (.1, 1.3)])
        self.assertIn("=CLOSED_SHELL(", s)
        self.assertTrue(s.endswith("END-ISO-10303-21;\n"))

    def test_invalid(self):
        for index, raw in ((1, "0"), (3, "-1"), (1, "inf"), (7, ".1"),
                           (1, "1e9999999"), (3, "1.2mm"), (9, "NaN")):
            args = self.args[:]
            args[index] = raw
            with self.subTest(raw=raw):
                self.assertEqual(self.run_cli(args), 2)
                self.assertFalse(self.path.exists())

    def test_no_clobber(self):
        self.path.write_text("original", encoding="ascii")
        self.assertEqual(self.run_cli(self.args), 2)
        self.assertEqual(self.path.read_text(encoding="ascii"), "original")


if __name__ == "__main__":
    unittest.main(verbosity=2)
