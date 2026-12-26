import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import find_library as lib
else:
    import find_library as lib


class LibrarySnapshot(unittest.TestCase):
    def test_bundled_indexes(self):
        tables = lib.load_indexes()
        revisions = set()
        for source, rows in tables.items():
            self.assertTrue(rows)
            refs = set()
            for row in rows:
                revisions.add(row["SourceRev"])
                key = row["LibraryPath"], row.get("Member"), row["Footprint"]
                self.assertNotIn(key, refs)
                refs.add(key)
                if source == "integrated":
                    self.assertTrue(row["LibraryPath"].lower().endswith(".intlib"))
                    self.assertTrue(row["Member"].lower().endswith(".pcblib"))
                else:
                    self.assertTrue(row["LibraryPath"].lower().endswith(".pcblib"))
        self.assertEqual(len(revisions), 1)


class LibraryIndex(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.std = root / "altium_lib.csv"
        self.intlib = root / "altium_intlib.csv"
        rev = "a" * 40
        self.std.write_text("LibraryPath,Footprint,ModelIDMarkers,SourceRev\n"
                            f"电源/A.PcbLib,SOP8,1,{rev}\n"
                            f"电源/B.PcbLib,SOP8,0,{rev}\n", encoding="utf-8")
        self.intlib.write_text("LibraryPath,Member,Footprint,ModelIDMarkers,SourceRev\n"
                               f"芯片.IntLib,PCBLib/0.pcblib,SOP8,1,{rev}\n"
                               f"芯片.IntLib,PCBLib/1.pcblib,SOP8,2,{rev}\n"
                               f"芯片.IntLib,PCBLib/1.pcblib,SOP8-X,0,{rev}\n", encoding="utf-8")
        paths = patch.multiple(lib, INDEX=self.std, INTLIB_INDEX=self.intlib)
        paths.start()
        self.addCleanup(paths.stop)

    def test_candidate_sources_and_members(self):
        hits = list(lib.search(" sop8 ", True))
        self.assertEqual([r["LibraryPath"] for r in hits],
                         ["电源/A.PcbLib", "电源/B.PcbLib", "芯片.IntLib", "芯片.IntLib"])
        self.assertEqual([r["Member"] for r in hits[2:]], ["PCBLib/0.pcblib", "PCBLib/1.pcblib"])
        self.assertEqual(list(lib.search("电源", source="standalone")), hits[:2])
        self.assertEqual(list(lib.search("SOP8", True, "integrated")), hits[2:])
        self.assertEqual(len(list(lib.search("芯片", source="integrated"))), 3)
        self.assertEqual(list(lib.search("PCBLIB/0")), hits[2:3])
        self.assertEqual(len(list(lib.search("sop8"))), 5)
        self.assertEqual(list(lib.search("MISSING")), [])
        self.assertRaises(ValueError, list, lib.search("  "))

    def test_cli(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(lib.main(["SOP8", "--exact", "--source", "integrated"]), 0)
            self.assertEqual(lib.main(["SOP8-X", "--source", "standalone"]), 1)
        self.assertIn("芯片.IntLib > PCBLib/1.pcblib | SOP8 | 模型 ID 标记 2", output.getvalue())
        self.assertNotIn("电源/", output.getvalue())

    def test_mixed_revisions_fail_before_first_result(self):
        text = self.intlib.read_text(encoding="utf-8")
        for count in (1, 3):
            self.intlib.write_text(text.replace("a"*40, "b"*40, count), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "版本不一致"):
                next(lib.search("SOP8", source="standalone"))

    def test_missing_or_empty_index(self):
        self.intlib.write_text("LibraryPath,Member,Footprint,ModelIDMarkers,SourceRev\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "索引为空"):
            next(lib.search("SOP8"))
        for path in (self.intlib, self.std):
            path.unlink()
            with self.assertRaisesRegex(ValueError, "缺少封装索引 " + path.name):
                next(lib.search("SOP8"))


if __name__ == "__main__":
    unittest.main()
