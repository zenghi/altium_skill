import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import check_feed

DEMO = Path(__file__).resolve().parents[1] / "assets" / "rf" / "example"


class FeedTest(unittest.TestCase):
    def run_case(self, extra="", change=None, status=1):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "tracks.csv"
            text = (DEMO / "feed_tracks.csv").read_text(encoding="utf-8")
            if change:
                text = text.replace(*change)
            path.write_text(text + extra, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(check_feed.check(DEMO / "feed_points.csv", path), status)
            return out.getvalue()

    def test_inline_pad_at_interior_and_vertex(self):
        self.run_case(status=0)

    def test_t_cross_and_split_branch(self):
        self.assertIn("T 接", self.run_case("Demo,RF_IN,Top,0.8,0,0.8,1\n"))
        self.assertIn("十字", self.run_case("Demo,RF_IN,Top,0.8,-1,0.8,1\n"))
        self.assertIn("连接度 3", self.run_case("Demo,RF_OUT,Top,3.4,0,3.4,1\n"))

    def test_overlapping_dangling_and_layer(self):
        self.assertIn("重叠", self.run_case("Demo,RF_IN,Top,1.2,0,0.1,0\n"))
        self.assertIn("重复", self.run_case("Demo,RF_IN,Top,1.6,0,0,0\n"))
        self.assertIn("孤段", self.run_case("Demo,RF_IN,Top,5,5,6,5\n"))
        self.assertIn("换层", self.run_case(change=("RF_IN,Top", "RF_IN,Bottom")))

    def test_invalid_frame_or_coordinate(self):
        for change in [("Demo", "Wrong"), (",0,0,", ",nan,0,")]:
            with self.assertRaises(ValueError):
                self.run_case(change=change)

    def test_shunt_off_line_and_via(self):
        pts = [("START", "P", (0, 0)), ("END", "Q", (9, 0)),
               ("SHUNT", "C9.1", (3, 1)), ("VIA", "V1", (1, 0))]
        failures = check_feed.analyze(pts, [((0, 0), (9, 0))])
        self.assertEqual(len(failures), 2)
        self.assertIn("C9.1", " ".join(failures))


if __name__ == "__main__":
    unittest.main()
