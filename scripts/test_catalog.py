"""Pinned catalog checks plus synthetic 3D register rows."""
import contextlib
import csv
import io
import tempfile
import unittest
from collections import Counter
from pathlib import Path

if __package__:
    from . import check_models, find_rlc
else:
    import check_models
    import find_rlc


class Catalog(unittest.TestCase):
    def setUp(self):
        self.data = find_rlc.catalog()
        self.by_name = {row["SourceFootprint"]: row for row in self.data}

    def test_snapshot(self):
        self.assertEqual(len(self.by_name), 23)
        self.assertEqual(len({r["ModelID"] for r in self.data if r["ModelID"]}), 21)
        self.assertEqual(Counter(r["Status"] for r in self.data),
                         dict(CANDIDATE=10, CHECK_HEIGHT=7, NO_LINK=2,
                              MODEL_ONLY=2, SHARED=1, COLLECTION=4))
        self.assertEqual(self.by_name["IND_0805"]["ModelID"], self.by_name["IND_1008"]["ModelID"])
        self.assertEqual({r["OriginalLayer"] for r in self.data if r["ModelID"]}, {"M13"})
        for name in ("IND_1206", "IND_1210"):
            self.assertEqual(self.by_name[name]["PadMarkers"], "0")
            self.assertEqual(float(self.by_name[name]["RotX_deg"]), 90)

    def test_exact_lookup(self):
        with contextlib.redirect_stdout(io.StringIO()):
            for name in ("RES_0603", "CAP_0603", "IND_0603"):
                self.assertEqual(find_rlc.lookup(self.data, name), 0)
            for name in ("0603", "RES_06", "IND_1008", "IND_1210", "Z_REC", "CAP_0201", "RES_VR_Gear"):
                self.assertEqual(find_rlc.lookup(self.data, name), 1)

    def test_hash(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(temp)
            data = [dict(Library="mock.PcbLib",
                         LibrarySHA256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")]
            self.assertEqual(find_rlc.verify_files(data, root), 1)
            path = root / "mock.PcbLib"
            path.touch()
            self.assertEqual(find_rlc.verify_files(data, root), 0)
            path.write_bytes(b"changed")
            self.assertEqual(find_rlc.verify_files(data, root), 1)

    def test_pinned_sources(self):
        for name, row in self.by_name.items():
            dims = [float(row[k] or 0) for k in find_rlc.DIMS]
            issues = []
            record = dict(row, ModelRef=find_rlc.reference(row), Footprint=name, Selection="USER_PCBLIB")
            with contextlib.redirect_stdout(io.StringIO()):
                find_rlc.check_selection(self.data, record, {"BodyKind": "STEP"},
                                         (*dims[:2], 0, dims[2]), issues.append)
            self.assertEqual(bool(issues), row["Status"] not in find_rlc.USABLE, name)

    def test_three_tables(self):
        source = self.by_name["RES_0603"]
        base = dict(Footprint="RES_0603", LibraryRev="local-A", MPN="MOCK",
                    Designators="R1", Family="R", Selection="USER_PCBLIB",
                    ModelRef=find_rlc.reference(source), BodyKind="STEP", Source="Mock",
                    ModelID=source["ModelID"], ModelRev=source["ModelRev"],
                    SizeSource="Mock drawing", SizeX_mm="1.6", SizeY_mm="0.8", MinZ_mm="0",
                    MaxZ_mm="0.45", OrientationDatum="Mock", ADCheck="1",
                    Evidence="Mock inspection", ExceptionEvidence="")
        fields = (check_models.KEY + ("Designators",), check_models.FIELDS + ("ModelID", "ModelRev"),
                  check_models.RLC_FIELDS)
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            paths = [Path(temp) / name for name in ("parts.csv", "models.csv", "rlc.csv")]

            def run_case(**changes):
                for path, names in zip(paths, fields):
                    with path.open("w", encoding="utf-8", newline="") as f:
                        writer = csv.DictWriter(f, fieldnames=names, extrasaction="ignore")
                        writer.writeheader()
                        writer.writerow(dict(base, **changes))
                return check_models.check(*paths, standard=True)

            self.assertEqual(run_case(), 0)
            for key, value in (("ModelID", "wrong"), ("ModelRev", "wrong"), ("BodyKind", "BODY"),
                               ("Footprint", "RES_0201"), ("ModelRef", "other"), ("MaxZ_mm", "0.35")):
                self.assertEqual(run_case(**{key: value}), 1)
            self.assertEqual(run_case(Selection="EXCEPTION"), 1)
            self.assertEqual(run_case(Selection="EXCEPTION", ModelRef="mock", ExceptionEvidence="mock"), 0)
            self.assertRaises(ValueError, check_models.check, *paths[:2], standard=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
