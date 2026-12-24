"""Synthetic chip exits in board coordinates."""
import math
import unittest

from board_data import DBU
from launches import scan


def track(x, y, x2, y2, width=.25, layer="F", net="S"):
    return dict(Net=net, Layer=layer, X1_mm=x, Y1_mm=y, X2_mm=x2, Y2_mm=y2, Width_mm=width)


class Launches(unittest.TestCase):
    def setUp(self):
        self.pad = dict(Ref="U1", Pad="1", Net="S", Layer="F", X_mm=0, Y_mm=0,
                        Width_mm=.8, Height_mm=.25, Rotation_deg=0, Hole_mm=0)
        self.board = dict(pads=[self.pad], tracks=[track(0, 0, .60, 0)], vias=[], arcs=[])

    def check(self, text=None):
        review = scan(self.board, ["U1"])
        if text:
            self.assertIn(text, str(review))
        else:
            self.assertEqual(review, [])

    def test_target_and_scope(self):
        self.assertEqual(scan(self.board, []), [])
        self.assertTrue(scan(self.board, ["U2"]))
        self.assertRaises(ValueError, scan, self.board, "U1")
        self.check()
        self.pad["Hole_mm"] = .3
        self.check("非普通")

    def test_width_and_alignment(self):
        self.board["tracks"] = [track(0, 0, .7, 0, .2)]
        self.check("首宽")
        self.board["tracks"] = [track(0, .05, .7, .05)]
        self.check("偏移")
        self.board["tracks"] = [track(0, 0, .7, .10)]
        self.check("斜切")
        self.board["tracks"] = [track(0, 0, .6-DBU, DBU, .25+DBU)]
        self.check()

    def test_interval_and_gap(self):
        self.board["tracks"] = [track(.60, 0, .35, 0), track(.35, 0, 0, 0)]
        self.check()
        self.board["tracks"][0]["X2_mm"] += .01
        self.check("至少")
        self.board["tracks"][0] = track(.35, 0, .7, 0, .2)
        self.check("缩颈")

    def test_branch_and_via(self):
        self.board["tracks"].extend([track(.5, 0, .5, .3, net="V"), track(.5, 0, .5, .3, layer="B")])
        self.check()
        self.board["tracks"].append(track(.5, 0, .5, .25))
        self.check("分叉")
        self.board["tracks"].pop()
        self.board["vias"] = [dict(X_mm=.45, Y_mm=0, Net="S", FromLayer="F", ToLayer="B")]
        self.check("换层")

    def test_rotation_and_face(self):
        self.pad.update(Rotation_deg=45, Layer="B")
        q = .61/math.sqrt(2)
        self.board["tracks"] = [track(q, q, 0, 0, layer="B")]
        self.check()
        self.board["tracks"] = [track(-q, q, 0, 0, .8, "B")]
        self.check()

    def test_arc(self):
        a = dict(X_mm=.5, Y_mm=.1, Net="S", Layer="F", Radius_mm=.1,
                 Start_deg=180, End_deg=270)
        self.board["arcs"] = [a]
        self.check("弧")
        a["Start_deg"], a["End_deg"] = 0, 90
        self.check()


if __name__ == "__main__":
    unittest.main(verbosity=2)
