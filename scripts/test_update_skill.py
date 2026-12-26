"""Offline installation, fail-closed replacement and Windows entry-point tests."""
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import update_skill as client

OLD, NEW = "1" * 40, "2" * 40


def archive(files, comment=NEW, link=False):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as z:
        z.comment = comment.encode()
        top = "altium_skill-" + NEW + "/"
        z.writestr(top, "")
        for name, content in files.items():
            z.writestr(top + name, content)
        if link:
            item = zipfile.ZipInfo(top + "shortcut")
            item.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(item, "../../elsewhere")
    return data.getvalue()


class Package(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.src = self.base / "source"
        self.root = self.base / "用户 目录/.agents/skills/altium-pcb"
        self.files = {
            name: (client.ROOT / name).read_bytes() for name in (
                "SKILL.md", "install-windows.cmd", "scripts/update_skill.py",
                "scripts/update_git.py", "agents/openai.yaml",
                "assets/knowledge/altium_index.json", "assets/knowledge/altium_lib.csv",
                "assets/knowledge/altium_intlib.csv")
        }
        self.new = {**self.files, "new.md": b"new"}
        self.files["old.md"] = b"old"
        client.publish(self.src, None, self.files, OLD)
        for mock in (patch.object(client, "ROOT", self.src),
                     patch.dict(os.environ, {"ALTIUM_PCB_OFFLINE": "0"})):
            mock.start()
            self.addCleanup(mock.stop)
        self.request = patch.object(client, "download", side_effect=self.fetch)
        self.net = self.request.start()
        self.addCleanup(self.request.stop)

    def fetch(self, url, *args):
        if url == client.API + "/git/ref/heads/main":
            return json.dumps({"object": {"sha": NEW}}).encode()
        if url == client.API + "/compare/" + OLD + "..." + NEW + "?per_page=1":
            return b'{"status":"ahead"}'
        if url == client.ZIP + NEW:
            return archive(self.new)
        self.fail("unexpected request " + url)

    def install(self):
        self.assertEqual(client.run(self.root, install=True), "updated")
        self.net.assert_not_called()
        self.assertEqual(client.snapshot(self.root), client.snapshot(self.src))

    def test_normal_update_and_repeat(self):
        self.install()
        cache = self.root / "scripts/__pycache__"
        cache.mkdir()
        (cache / "cached.pyc").touch()
        self.assertEqual(client.run(self.root), "updated")
        self.assertEqual(client.snapshot(self.root), (self.new, client.release(self.new, NEW)))
        self.net.reset_mock()
        self.assertEqual(client.run(self.root), "current")
        self.net.assert_called_once()
        self.assertEqual(len(list(self.root.parent.iterdir())), 1)

    def test_interrupted_download_and_offline(self):
        self.install()
        with patch.dict(os.environ, {"ALTIUM_PCB_OFFLINE": "1"}):
            self.assertEqual(client.run(self.root), "offline")
        self.net.assert_not_called()
        self.net.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            client.run(self.root)
        self.assertEqual(client.snapshot(self.root), client.snapshot(self.src))

    def test_bundle_command_and_silent_offline(self):
        env = dict(os.environ, ALTIUM_PCB_OFFLINE="1")
        if os.name == "nt":
            cmd = [str(self.src / "install-windows.cmd")]
        else:
            cmd = [sys.executable, "-I", "-B", str(self.src / "scripts/update_skill.py"), "--install"]
        p = subprocess.run(cmd + ["--target", str(self.root)], cwd=self.base, env=env,
                           capture_output=True, timeout=30, stdin=subprocess.DEVNULL)
        self.assertEqual(p.returncode, 0, (p.stdout, p.stderr))
        self.assertEqual(client.snapshot(self.root), client.snapshot(self.src))
        p = subprocess.run([sys.executable, "-I", "-B", str(self.root / "scripts/update_skill.py"),
                            "--before-use"], cwd=self.base, env=env, capture_output=True, timeout=10)
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b"", b""))

    def test_local_edit_extra_file_deletion_and_unmanaged_target(self):
        self.install()
        original = client.snapshot(self.root)
        personal = self.root / "note.txt"
        personal.write_bytes(b"note")
        for explicit in (False, True):
            self.assertEqual(client.run(self.root, explicit), "local")
            self.assertEqual(personal.read_bytes(), b"note")
        personal.unlink()
        doc = self.root / "SKILL.md"
        doc.write_bytes(b"custom")
        self.assertEqual(client.run(self.root), "local")
        self.assertEqual(doc.read_bytes(), b"custom")
        doc.unlink()
        self.assertEqual(client.run(self.root), "local")
        (self.root / client.STATE).unlink()
        self.assertEqual(client.run(self.root, True), "local")
        self.net.assert_not_called()
        self.assertFalse(doc.exists())
        self.assertNotEqual(original, client.snapshot(self.root))

    def test_unmodified_legacy_and_plain_github_zip(self):
        self.install()
        (self.root / client.STATE).unlink()
        with patch.object(client, "LEGACY", {client.fingerprint(self.files)}):
            self.assertEqual(client.run(self.root, True), "updated")
        self.assertEqual(client.run(self.root), "updated")
        (self.root / client.STATE).unlink()
        self.assertEqual(client.run(self.root), "updated")
        self.assertEqual(client.run(self.root), "current")

    def test_bad_bundle_and_indexes(self):
        self.src.joinpath("old.md").write_bytes(b"edit")
        with self.assertRaises(ValueError):
            client.run(self.root, True)
        self.assertFalse(self.root.exists())
        for name in ("altium_lib.csv", "altium_intlib.csv"):
            bad = {**self.new, "assets/knowledge/" + name: b"broken"}
            with self.assertRaises(ValueError):
                client.unpack(archive(bad), NEW)

    def test_archive_safety(self):
        for name in ("../outside", "d/../../out", "/absolute", "C:/bad", "file:ads",
                     ".Git/HEAD", "NUL.txt", "name.", "skill.md", client.STATE):
            with self.subTest(name=name), self.assertRaises(ValueError):
                client.unpack(archive({**self.new, name: b"x"}), NEW)
        # On Windows writestr normalizes backslashes. Set both filename fields
        # after building the ZIP to exercise the same raw archive on every OS.
        data = archive({**self.new, "raw@separator": b"x"})
        self.assertEqual(data.count(b"raw@separator"), 2)
        with self.assertRaises(ValueError):
            client.unpack(data.replace(b"raw@separator", b"raw\\separator"), NEW)
        for data in (archive(self.new, link=True), archive(self.new, comment=OLD)):
            with self.assertRaises(ValueError):
                client.unpack(data, NEW)

    def test_change_during_download_and_stale_main(self):
        self.install()
        self.net.side_effect = [self.fetch(client.API + "/git/ref/heads/main"), b'{"status":"behind"}']
        with self.assertRaises(ValueError):
            client.run(self.root)

        def changed(url, *args):
            (self.root / "old.md").write_bytes(b"keep me")
            return self.fetch(url, *args)

        self.net.side_effect = changed
        self.assertEqual(client.run(self.root), "local")
        self.assertEqual((self.root / "old.md").read_bytes(), b"keep me")

    def test_busy_or_failed_swap(self):
        self.install()
        with client.lock(self.root), self.assertRaises(OSError):
            client.run(self.root)
        original = Path.rename

        def rename(path, target):
            if path.name == "skill" and target == self.root:
                raise PermissionError("busy")
            return original(path, target)

        with patch.object(Path, "rename", rename), self.assertRaises(PermissionError):
            client.run(self.root)
        self.assertEqual(client.snapshot(self.root), client.snapshot(self.src))
        self.assertEqual(len(list(self.root.parent.iterdir())), 1)

    def test_symlink_target(self):
        self.root.parent.mkdir(parents=True)
        try:
            self.root.symlink_to(self.src, target_is_directory=True)
        except OSError:
            self.skipTest("symlink unavailable")
        with self.assertRaises(ValueError):
            client.run(self.root, True)
        self.net.assert_not_called()


if __name__ == "__main__":
    unittest.main()
