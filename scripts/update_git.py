"""Silent fast-forward updates for a clean, standalone altium-pcb Git clone."""
import os
from pathlib import Path
import re
import stat
import subprocess
from typing import Optional


HTTPS = "https://github.com/zenghi/altium_skill.git"
ORIGIN = re.compile(rb"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                    rb"zenghi/altium_skill(?:\.git)?/?", re.I)
IN_PROGRESS = ("index.lock", "MERGE_HEAD", "REBASE_HEAD", "rebase-apply", "rebase-merge",
               "CHERRY_PICK_HEAD", "REVERT_HEAD", "sequencer", "BISECT_LOG")


def _git(root: Path, *args: str, allow_one: bool = False) -> Optional[bytes]:
    # Ignore an enclosing project's GIT_DIR, GIT_INDEX_FILE and other overrides.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="Never", GIT_OPTIONAL_LOCKS="0")
    command = [
        "git", "--git-dir=.git", "--no-replace-objects",
        "-c", "core.hooksPath=" + os.devnull, "-c", "core.fsmonitor=false",
        "-c", "credential.helper=", "-c", "core.askPass=", "-c", "submodule.recurse=false",
        "-c", "http.sslVerify=true", "-c", "http.followRedirects=false",
        "-c", "http.lowSpeedLimit=1", "-c", "http.lowSpeedTime=5", *args,
    ]
    try:
        result = subprocess.run(
            command, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=12, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Git timeout") from exc
    if allow_one and result.returncode == 1:
        return None
    if result.returncode:
        raise RuntimeError("Git failed: " + args[0])
    return result.stdout.rstrip(b"\r\n")


def _clean_main(root: Path) -> Optional[str]:
    repo = root / ".git"
    if (not repo.is_dir() or repo.is_symlink() or (repo / "commondir").exists() or
            getattr(repo.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT or
            any((repo / name).exists() for name in IN_PROGRESS)):
        return None
    if not root.samefile(_git(root, "rev-parse", "--show-toplevel").decode("utf-8")):
        return None
    origin = _git(root, "config", "--local", "--get-all", "remote.origin.url", allow_one=True)
    if not origin or not ORIGIN.fullmatch(origin):
        return None
    # Refuse Git URL rewrites. Always read the public repo over HTTPS, even for SSH clones.
    if _git(root, "ls-remote", "--get-url", HTTPS) != HTTPS.encode("utf-8"):
        return None
    records = _git(root, "status", "--porcelain=v2", "--branch", "--no-ahead-behind",
                   "--ignored", "--untracked-files=all", "--ignore-submodules=none", "-z").split(b"\0")
    if b"# branch.head main" not in records:
        return None
    for record in records:
        if not record or record.startswith(b"# "):
            continue
        if (record.startswith((b"? ", b"! ")) and b"/__pycache__/" in b"/" + record[2:]
                and record.endswith(b".pyc")):
            continue
        return None
    # Skip sparse checkouts and assume-unchanged files, which can hide local edits.
    if any(item and not item.startswith(b"H ") for item in _git(root, "ls-files", "-v", "-z").split(b"\0")):
        return None
    return _git(root, "rev-parse", "--verify", "HEAD").decode("ascii")


def update_git(root: Path) -> str:
    """Return local/current/updated. Network and command failures leave errors to the caller."""
    before = _clean_main(root)
    if not before:
        return "local"
    remote = _git(root, "ls-remote", "--exit-code", "--refs", HTTPS, "refs/heads/main")
    match = re.fullmatch(rb"([0-9a-f]{40})\trefs/heads/main", remote)
    if not match:
        raise RuntimeError("Unexpected Git main ref")
    target = match.group(1).decode("ascii")
    if target == before:
        return "current"
    _git(root, "fetch", "--quiet", "--no-tags", "--no-prune", "--no-auto-maintenance",
         "--no-write-fetch-head", "--no-recurse-submodules", HTTPS,
         target + ":refs/remotes/origin/main")
    if (_git(root, "merge-base", "--is-ancestor", before, target, allow_one=True) is None
            or _clean_main(root) != before):
        return "local"
    _git(root, "merge", "--ff-only", "--quiet", "--no-autostash", "--no-overwrite-ignore",
         "--no-edit", target)
    if _git(root, "rev-parse", "--verify", "HEAD") != target.encode("ascii"):
        raise RuntimeError("Git main moved during update")
    return "updated"
