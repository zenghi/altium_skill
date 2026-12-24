import contextlib
import importlib.util
import io
import json
from pathlib import Path
import unittest

if __package__:
    from . import step_probe as probe
else:
    import step_probe as probe


class Probe(unittest.TestCase):
    def test_order(self):
        class Shape:
            def __init__(self):
                self.calls = []

            def rotate(self, start, axis, angle):
                self.calls.append((axis, angle))
                return self

            def translate(self, vec):
                self.calls.append(vec)
                return self

        shape = probe.transform(Shape(), [10, 20, 30], "ZXY", (1, 2, 3))
        self.assertEqual(shape.calls, [((0, 0, 1), 30), ((1, 0, 0), 10), ((0, 1, 0), 20), (1, 2, 3)])
        self.assertRaises(ValueError, probe.transform, Shape(), [1, 2, 3], "YYZ", (0, 0, 0))

    def test_compare(self):
        box = (2, -2, -0.1, 4, 0, 0.9)
        target = (2.01, 2, 0, 1)
        checks = probe.compare(box, target, 0.01)
        self.assertTrue(checks["SizeX"]["within_tolerance"])
        self.assertFalse(checks["MinZ"]["within_tolerance"])
        self.assertFalse(checks["MaxZ"]["within_tolerance"])
        for tol in (-1, float("nan"), float("inf")):
            self.assertRaises(ValueError, probe.compare, box, target, tol)

    @unittest.skipUnless(importlib.util.find_spec("cadquery") and importlib.util.find_spec("OCP"),
                         "需要可选 CadQuery/OCP")
    def test_step(self):
        file = Path(__file__).resolve().parents[1] / "assets/models/example/DEMO_R.step"
        args = "--rotation 0 0 90 --order XYZ --offset 1 2 0.1 --target 0.85 1.65 0.1 0.65 --tol 0.001"
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(probe.main([str(file)] + args.split()), 0)
        result = json.loads(buf.getvalue())
        self.assertEqual(result["solids"], 1)
        self.assertAlmostEqual(result["placed_bbox_mm"][0], 1 - .85/2, places=6)


if __name__ == "__main__":
    unittest.main()
