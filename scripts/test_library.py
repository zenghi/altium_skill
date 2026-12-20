import unittest
from find_library import search


class LibraryIndex(unittest.TestCase):
    def test_candidate(self):
        hits = list(search("res_0603", True))
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["LibraryPath"], "台湾封装/PCB_PassiveRes.PcbLib")
        self.assertEqual(hits[0]["ModelIDMarkers"], "1")

    def test_different_libraries(self):
        self.assertGreater(len(list(search("SMA/180°", True))), 1)
        self.assertTrue(list(search("电源芯片")))
        self.assertGreater(len(list(search("0603"))), len(list(search("0603", True))))
        self.assertEqual(list(search("MISSING_FOOTPRINT_TEST_999")), [])
        self.assertRaises(ValueError, list, search("  "))
