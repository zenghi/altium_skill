"""Synthetic offline ingestion, no native CAD files or optional dependencies."""
import contextlib
import io
import json
from pathlib import Path
import sqlite3
import struct
import tempfile
import unittest
from unittest.mock import patch
import zlib

if __package__:
    from . import library_db as lib
else:
    import library_db as lib


def record(data, flag=0):
    return len(data).to_bytes(3, "little") + bytes([flag]) + data


def demo():
    pad = bytearray(194)
    pad[0] = 1
    struct.pack_into("<9i", pad, 13, 10000, -10000, 5000, 3000, 0, 0, 0, 0, 0)
    struct.pack_into("<d", pad, 52, 90.0)
    data = record(b"X") + b"\x02" + b"".join(map(record, (b"\x011", b"", b"", b"", pad, b"")))
    # Text residue must never be accepted as an embedded model link.
    data += b"\x05" + record(b"|MODELID=bogus") + record(b"")
    data += b"\x0c" + record(b"V7_LAYER=MECHANICAL1|MODELID=real|MODEL.EMBED=TRUE|MODEL.MODELTYPE=1")
    return data


class Fake:
    def __init__(self, stream):
        content = stream.read()
        self.bundle = content.startswith(b"bundle")
        self.records = {"Parameters": record(b"|PATTERN=DEMO"), "Data": demo(),
                        "Header": b"\x03", "0.pcblib": b"\x02" + zlib.compress(b"chip")}
        if content in (b"bundle-multi", b"bundle-damaged"):
            self.records["1.pcblib"] = b"\0chip" if content == b"bundle-multi" else b"\x02bad"

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def listdir(self):
        if self.bundle:
            return [["PCBLib", name] for name in reversed(self.records) if name.endswith(".pcblib")]
        return [["DEMO", "Parameters"]]

    def openstream(self, stream):
        return io.BytesIO(self.records[stream[-1]])

    def exists(self, stream):
        return False


class Source:
    OleFileIO = Fake


class LibraryDB(unittest.TestCase):
    def test_binary(self):
        name, _, gaps, data = lib.footprint(demo(), record(b"|PATTERN=DEMO"), 3, {"real": 6})
        self.assertEqual(name, "DEMO")
        self.assertEqual(len(data["models"]), 1)
        self.assertEqual(data["models"][0]["stream"], 6)
        self.assertIn("3D 占 M1，核查迁移", gaps)
        pad = data["pads"][0]
        self.assertEqual((pad["number"], pad["x_mm"], pad["y_mm"]), ("1", .0254, -.0254))
        self.assertEqual(pad["rotation_deg"], 90)
        self.assertRaises(ValueError, lib.footprint, demo()[:-1], record(b""), 3)
        self.assertRaises(ValueError, lib.unpack, b"\x02" + zlib.compress(b"foo")[:-2])

    def test_symbol(self):
        blob = bytearray(26)
        blob[0] = 2
        struct.pack_into("<hhh", blob, 16, 20, -30, 10)
        data = record(b"|RECORD=1|LibReference=Demo") + record(blob + b"\x03GND\x0211", 1)
        data += record(b"|RECORD=41|Name=Manufacturer Part|Text=DEMO-X")
        data += record(b"|RECORD=45|ModelType=PCBLIB|ModelName=Pkg")
        name, mpn, gaps, payload = lib.symbol(data)
        self.assertEqual((name, mpn, gaps), ("Demo", "DEMO-X", []))
        self.assertEqual(payload["pins"][0]["x_raw"], -30)
        self.assertEqual(payload["pins"][0]["number"], "11")

    def test_export_index(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("sys.modules", olefile=Source):
            path = Path(tmp)
            root = path / "source"
            root.mkdir()
            (root / "other.PcbLib").write_bytes(b"chip")
            (root / "demo.IntLib").write_bytes(b"bundle")
            db = str(path / "test.sqlite")
            out = path / "index.csv"
            revision = "a" * 40
            args = ["export-index", db, str(out)]
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(lib.main(["sync", str(root), db, "--revision", "local"]), 0)
                self.assertRaises(SystemExit, lib.main, args)
                self.assertFalse(out.exists())
                self.assertEqual(lib.main(["sync", str(root), db, "--revision", revision]), 0)
                self.assertEqual(lib.main(args), 0)
                self.assertRaises(SystemExit, lib.main, args)
            # The demo has a spurious text MODELID and a same-name copy inside an IntLib.
            self.assertEqual(out.read_bytes(),
                             ("LibraryPath,Footprint,ModelIDMarkers,SourceRev\n"
                              f"other.PcbLib,DEMO,1,{revision}\n").encode())

    def test_integrated_index(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("sys.modules", olefile=Source):
            path = Path(tmp)
            root = path / "source"
            root.mkdir()
            (root / "other.PcbLib").write_bytes(b"chip")
            (root / "电源.IntLib").write_bytes(b"bundle-multi")
            db = str(path / "cache.sqlite")
            out = path / "integrated.csv"
            revision = "b" * 40
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(lib.main(["sync", str(root), db, "--revision", revision]), 0)
                self.assertEqual(lib.main(["export-index", db, str(out), "--integrated"]), 0)
            self.assertEqual(json.loads(stdout.getvalue().splitlines()[-1]),
                             dict(files=1, members=2, footprints=2, revision=revision))
            self.assertEqual(out.read_bytes(),
                             ("LibraryPath,Member,Footprint,ModelIDMarkers,SourceRev\n"
                              f"电源.IntLib,PCBLib/0.pcblib,DEMO,1,{revision}\n"
                              f"电源.IntLib,PCBLib/1.pcblib,DEMO,1,{revision}\n").encode())

    def test_invalid_integrated_index_does_not_publish(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.closing(sqlite3.connect(":memory:")) as db:
            path = Path(tmp)
            bundle = path / "test.IntLib"
            out = path / "index.csv"
            bundle.write_bytes(b"bundle-damaged")
            lib.sync(db, path, "c" * 40, module=Source)
            with self.assertRaisesRegex(ValueError, "库读取有错误"):
                lib.export_index(db, out, integrated=True)
            self.assertFalse(out.exists())
            bundle.write_bytes(b"bundle-multi")
            db.execute("PRAGMA foreign_keys=ON")
            lib.sync(db, path, "d" * 40, module=Source)
            for column, value in [("member", ""), ("name", ""), ("gaps", "未知实体格式"),
                                  ("details", "{}"), ("member", "PCBLib/0.pcblib")]:
                with self.subTest(column=column, value=value):
                    db.execute(f"UPDATE items SET {column}=?", (value,))
                    with self.assertRaises(ValueError):
                        lib.export_index(db, out, integrated=True)
                    db.rollback()
                    self.assertFalse(out.exists())

    def test_update_and_review(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("sys.modules", olefile=Source):
            path = Path(tmp)
            root = path / "source"
            root.mkdir()
            db = str(path / "cache.sqlite")
            a = root / "demo.IntLib"
            a.write_bytes(b"bundle")
            b = root / "other.PcbLib"
            b.write_bytes(b"chip")

            def run(*args, code=0):
                with contextlib.redirect_stdout(io.StringIO()) as stream:
                    self.assertEqual(lib.main(list(map(str, args))), code)
                    return [json.loads(line) for line in stream.getvalue().splitlines()]

            update = ("sync", root, db, "--revision")
            query = ("find", db, "demo")
            self.assertEqual(run(*update, "A")[0]["parsed"], 2)
            run("find", db, "dem", code=1)
            out = path/"m1.csv"
            self.assertEqual(run("m1",db,out)[0]["footprints"],2)
            self.assertIn("PCBLib/0.pcblib",out.read_text(encoding="utf-8-sig"))
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                run("m1",db,out)
            row = run(*query)[0]
            self.assertEqual(row["member"], "PCBLib/0.pcblib")
            run("mark", db, row["id"], "verified", "--evidence", "Demo", "--mpn", "Demo",
                "--sha256", row["sha256"])
            self.assertEqual(run(*update, "B")[0]["unchanged"], 2)
            self.assertEqual(run(*query)[0]["state"], "verified")
            a.write_bytes(b"bundle2")
            self.assertEqual(run(*update, "C")[0]["parsed"], 1)
            self.assertEqual(run(*query)[0]["state"], "pending")
            a.unlink()
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                run(*update, "D")
            self.assertEqual(len(run(*query)), 2)
            self.assertEqual(run(*update, "D", "--prune")[0]["removed"], 1)
            self.assertEqual(len(run(*query)), 1)


if __name__ == "__main__":
    unittest.main()
