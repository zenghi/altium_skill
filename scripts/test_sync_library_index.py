"""Offline integration tests for the two-table publication boundary."""
import contextlib
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import sync_library_index as sync
from test_library_db import Source


class Publish(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name)
        self.rev = "a" * 40
        self.bundle = b"bundle-multi"

    def snapshot(self):
        return {p.name: p.read_bytes() for p in self.dest.iterdir()}

    def run_sync(self, last=None, force=False):
        def clone(args, **kwargs):
            root = args[-1]
            root.mkdir()
            (root / "demo.PcbLib").write_bytes(b"chip")
            (root / "demo.IntLib").write_bytes(self.bundle)

        with patch.dict(sys.modules, olefile=Source), contextlib.redirect_stdout(io.StringIO()), \
                patch.object(sync, "upstream", side_effect=[self.rev, last or self.rev]), \
                patch.object(sync.subprocess, "check_output", return_value=self.rev), \
                patch.object(sync.subprocess, "run", side_effect=clone) as git:
            sync.refresh(self.dest, force)
        return git.call_count

    def test_skip_rebuild_repair_and_update(self):
        self.assertEqual(self.run_sync(), 1)
        initial = self.snapshot()
        self.assertEqual(set(initial), {*sync.TABLES.values(), sync.SUMMARY})
        report = json.loads(initial[sync.SUMMARY])
        self.assertEqual(report["standalone"]["footprints"], 1)
        self.assertEqual(report["integrated"]["members"], 2)
        self.assertEqual(report["integrated"]["footprints"], 2)
        self.assertEqual(self.run_sync(), 0)
        self.assertEqual(self.run_sync(force=True), 1)
        self.assertEqual(self.snapshot(), initial)
        (self.dest / sync.TABLES["integrated"]).write_bytes(b"invalid")
        self.assertEqual(self.run_sync(), 1)
        self.assertEqual(self.snapshot(), initial)
        self.rev = "b" * 40
        self.bundle = b"bundle"
        self.assertEqual(self.run_sync(), 1)
        updated = json.loads(self.snapshot()[sync.SUMMARY])
        self.assertEqual(updated["integrated"]["members"], 1)
        self.assertTrue(sync.current(self.dest, self.rev))

    def test_bad_input_and_race_preserve_published_files(self):
        self.run_sync()
        old = self.snapshot()
        self.rev = "b" * 40
        with self.assertRaisesRegex(ValueError, "扫描期间"):
            self.run_sync(last="c" * 40)
        self.assertEqual(self.snapshot(), old)
        self.bundle = b"bundle-damaged"
        with self.assertRaisesRegex(ValueError, "未能读取"):
            self.run_sync()
        self.assertEqual(self.snapshot(), old)

    def test_bundled_manifest(self):
        current = json.loads((sync.DEST / sync.SUMMARY).read_text(encoding="utf-8"))
        self.assertEqual(current, sync.describe(sync.DEST, current["revision"]))


if __name__ == "__main__":
    unittest.main()
