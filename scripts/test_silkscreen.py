"""Pin-by-pin reconciliation and evidence requirements."""
from pathlib import Path
import tempfile
import unittest

from check_silkscreen import compare, labels, load
from ibom_data import read_html


EX = Path(__file__).resolve().parents[1] / "assets/silkscreen/example"
PLAN = EX / "expected.csv"
OBS = EX / "actual.csv"


class Silk(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name) / "对照.csv"

    def changed(self, source, before, after):
        original = source.read_text(encoding="utf-8")
        self.assertIn(before, original)
        self.work.write_text(original.replace(before, after, 1), encoding="utf-8-sig")
        return self.work

    def test_coverage_and_faults(self):
        self.assertEqual(compare(PLAN, OBS), (6, 6, []))
        passed, count, issues = compare(PLAN, EX / "fault.csv")
        self.assertEqual((passed, count, len(issues)), (0, 6, 7))
        for text in ("J3.1", "首针标记", "TX", "RX", "GND", "装后遮挡", "TP1", "V8.1 B 缺失"):
            self.assertIn(text, str(issues))

    def test_net_and_pending(self):
        for a, b, tag in [("UART_TX", "UART_RX", "网络"), ("合成顶面", "", "缺复核证据"),
                          ("0,1,1,1", "0,?,1,1", "待验证")]:
            result = compare(PLAN, self.changed(OBS, a, b))
            self.assertEqual(result[0], 5)
            self.assertIn(tag, str(result[2]))

    def test_invalid_inputs(self):
        for a, b in [("3V3,1,", "3V3,0,"), ("TX,0,", "TX,1,"),
                     ("VREF,0", "TP1,0"), ("J3,2,F", "J3,1,F"), ("BOARD_A", "OTHER")]:
            with self.subTest(a=a), self.assertRaises(ValueError):
                load(self.changed(PLAN, a, b), True)

    def test_extraction(self):
        items = labels(read_html(EX / "demo.html"))
        self.assertEqual(len(items), 7)
        self.assertEqual(items[0][1], "位号")
        self.assertEqual(items[-1], ("B", "普通文字", [16, -6], "nRST"))
        self.assertEqual(labels({"silkscreen": {"F": [], "B": []}}), [])
        self.assertRaises(ValueError, labels, {"bom": {}})


if __name__ == "__main__":
    unittest.main(verbosity=2)
