"""Offline integration checks with disposable Git repositories, no GitHub credentials."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import update_git as updater


def git(root, *args):
    return subprocess.check_output(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgsign=false", "-c", "core.hooksPath=" + os.devnull, *args],
        cwd=root, stderr=subprocess.STDOUT,
        env={k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")},
    ).strip()


@unittest.skipUnless(shutil.which("git"), "Git not installed")
class GitUpdate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.server = base / "upstream"
        self.root = base / "技能 目录"
        self.server.mkdir()
        git(self.server, "init", "-q", "-b", "main")
        self.commit(self.server, "first")
        git(base, "clone", "-q", "--no-hardlinks", str(self.server), str(self.root))
        git(self.root, "remote", "set-url", "origin", updater.HTTPS)
        self.first = git(self.root, "rev-parse", "HEAD")
        mock = patch.object(updater, "HTTPS", self.server.as_uri())
        mock.start()
        self.addCleanup(mock.stop)

    def commit(self, root, name):
        (root / "SKILL.md").write_text(name, encoding="utf-8")
        git(root, "add", "SKILL.md")
        git(root, "commit", "-q", "-m", name)

    def test_clean_ff_and_repeat_no_hooks_or_parent_env(self):
        git(self.root, "remote", "set-url", "origin", "git@github.com:zenghi/altium_skill.git")
        hook = self.root / ".git/hooks/post-merge"
        hook.parent.mkdir(exist_ok=True)
        hook.write_bytes(b"#!/bin/sh\necho hook > ACTIVATED\n")
        hook.chmod(0o755)
        cache = self.root / "scripts/__pycache__"
        cache.mkdir(parents=True)
        (cache / "test.pyc").touch()
        self.assertEqual(updater.update_git(self.root), "current")
        self.commit(self.server, "second")
        with patch.dict(os.environ, {"GIT_DIR": str(self.server / ".git"), "GIT_WORK_TREE": str(self.server)}):
            self.assertEqual(updater.update_git(self.root), "updated")
        self.assertEqual((self.root / "SKILL.md").read_text(encoding="utf-8"), "second")
        self.assertFalse((self.root / "ACTIVATED").exists())
        self.assertEqual(updater.update_git(self.root), "current")
        self.assertEqual(git(self.root, "rev-parse", "HEAD"), git(self.server, "rev-parse", "HEAD"))

    def test_wrong_source_branch_or_nested_path(self):
        self.commit(self.server, "second")
        inner = self.root / "nested"
        inner.mkdir()
        self.assertEqual(updater.update_git(inner), "local")
        git(self.root, "checkout", "-q", "-b", "wip")
        self.assertEqual(updater.update_git(self.root), "local")
        git(self.root, "checkout", "-q", "main")
        git(self.root, "remote", "set-url", "origin", "https://github.com/zenghi/altium_skill-fork")
        self.assertEqual(updater.update_git(self.root), "local")
        self.assertEqual(git(self.root, "rev-parse", "HEAD"), self.first)

    def test_untracked_tracked_and_hidden_edits(self):
        self.commit(self.server, "second")
        note = self.root / "note"
        note.touch()
        self.assertEqual(updater.update_git(self.root), "local")
        note.unlink()
        doc = self.root / "SKILL.md"
        doc.write_text("personal", encoding="utf-8")
        self.assertEqual(updater.update_git(self.root), "local")
        git(self.root, "update-index", "--assume-unchanged", "SKILL.md")
        self.assertEqual(updater.update_git(self.root), "local")
        self.assertEqual(doc.read_text(encoding="utf-8"), "personal")
        self.assertEqual(git(self.root, "rev-parse", "HEAD"), self.first)

    def test_ahead_and_diverged(self):
        self.commit(self.root, "custom")
        local = git(self.root, "rev-parse", "HEAD")
        self.assertEqual(updater.update_git(self.root), "local")
        self.commit(self.server, "second")
        self.assertEqual(updater.update_git(self.root), "local")
        self.assertEqual(git(self.root, "rev-parse", "HEAD"), local)
        self.assertEqual((self.root / "SKILL.md").read_text(encoding="utf-8"), "custom")

    def test_edit_during_fetch(self):
        self.commit(self.server, "second")
        original = updater._git

        def run(root, *args, **kwargs):
            result = original(root, *args, **kwargs)
            if args[0] == "fetch":
                (root / "note").write_text("new", encoding="utf-8")
            return result

        with patch.object(updater, "_git", side_effect=run):
            self.assertEqual(updater.update_git(self.root), "local")
        self.assertEqual(git(self.root, "rev-parse", "HEAD"), self.first)
        self.assertEqual((self.root / "note").read_text(encoding="utf-8"), "new")

    def test_timeout(self):
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("git", 12)) as run:
            with self.assertRaises(RuntimeError):
                updater.update_git(self.root)
        self.assertEqual(run.call_args.kwargs["env"]["GIT_TERMINAL_PROMPT"], "0")
        self.assertEqual(run.call_args.kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(git(self.root, "rev-parse", "HEAD"), self.first)


if __name__ == "__main__":
    unittest.main()
