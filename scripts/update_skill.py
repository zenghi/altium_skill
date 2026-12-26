"""Install an official bundle or refresh this skill in place. Python 3.9+, stdlib only."""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
import time
import urllib.request
import zipfile

ROOT = Path(__file__).absolute().parent.parent
API = "https://api.github.com/repos/zenghi/altium_skill"
ZIP = "https://codeload.github.com/zenghi/altium_skill/zip/"
STATE = ".altium-release.json"
LIMIT = 16 * 1024 * 1024
SHA = re.compile("[a-f0-9]{40}")
# Untouched legacy distributions, recognized only during explicit installation.
LEGACY = {
    "ec4845925009d20226193c1dfc7b641ad0e77697b5749614348288b759ccf699",
    "e28ea4f2fa4388d5f9d490a246c7352349e5951c4f6880b9a7cccaebb98fb8bb",
    "3a49fff30497b0b5904efc98eaea2e6b2de7c68d815a8f502e57de4aa292db14",
    "267f3618c0c3d9a3e4ec2236047d55b6e6bbe835202f4156b614697f2e5eed6e",
    "5062776e4e412905dd29ecc61fb09352704ec70a5657f16383814e399a772eda",
    "93ddbf9c4ae5f20da4a138c37f431f2815a3532e81fa743ae1eda685e10e5c21",
    "f7de9cdbd511a45669645b8632c99969473d0c51c1b8c4af96e9bf08548ab46a",
    "1894a98ea7dc934425f2903db829d7a84b594a58bfc0696cf6d620a0e24331cc",
    "4b0d726b9e482c329610398b7e85870390d50248abe5f4f3b7f1c435003fe5c4",
    "59fa61db76a2798c07b7fd356113e1d64b7fd69493ffdcca00626c60c69f0aad",
    "c2a1d16faf23dbf05309b5b15dab1abb131975d8f0107d9ea6107eff063341e5",
    "efdd12995d08bbde375c1c345ad303ede9c2b9273a8f64be7efdd0fecbe73c2f",
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(files):
    return digest(json.dumps({k: digest(v) for k, v in files.items()}, sort_keys=True).encode())


def regular(path):
    info = path.lstat()
    require(not stat.S_ISLNK(info.st_mode) and
            not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "link or reparse point")
    return info


def snapshot(root):
    """Read a small local installation without following links or excluding personal files."""
    files, state = {}, None
    size = 0

    def scan(folder):
        nonlocal size, state
        for path in folder.iterdir():
            info = regular(path)
            if stat.S_ISDIR(info.st_mode):
                scan(path)
                continue
            require(stat.S_ISREG(info.st_mode), "special file")
            name = path.relative_to(root).as_posix()
            if re.fullmatch(r"scripts/__pycache__/[^/]+\.pyc", name):
                continue
            size += info.st_size
            require(size <= LIMIT and len(files) < 2048, "unexpected installation size")
            if name == STATE:
                state = json.loads(path.read_bytes())
            else:
                files[name] = path.read_bytes()

    regular(root)
    scan(root)
    return files, state


def release(files, revision):
    require(isinstance(revision, str) and SHA.fullmatch(revision), "invalid revision")
    return {"revision": revision, "sha256": fingerprint(files)}


def clean(files, state):
    return isinstance(state, dict) and state == release(files, state.get("revision"))


def validate(files):
    require(b"name: altium-pcb" in files["SKILL.md"].splitlines()[:4], "wrong skill")
    for name in ("scripts/update_skill.py", "scripts/update_git.py", "agents/openai.yaml"):
        require(files[name], "incomplete release")
    base = "assets/knowledge/"
    index = json.loads(files[base + "altium_index.json"])
    for source, name in (("standalone", "altium_lib.csv"), ("integrated", "altium_intlib.csv")):
        require(digest(files[base + name]) == index[source]["sha256"], "index digest mismatch")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("unexpected redirect")


def download(url, seconds, limit):
    start = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": "altium-pcb-updater",
                                               "Cache-Control": "no-cache"})
    with urllib.request.build_opener(NoRedirect).open(req, timeout=seconds) as stream:
        data = bytearray()
        while True:
            chunk = stream.read1(65536)
            if not chunk:
                return bytes(data)
            data.extend(chunk)
            require(len(data) <= limit and time.monotonic() - start < seconds, "download limit")


def latest(previous=None):
    revision = json.loads(download(API + "/git/ref/heads/main", 4, 65536))["object"]["sha"]
    require(SHA.fullmatch(revision), "invalid main")
    if previous and previous != revision:
        # Refuse a stale cached ref, force-push or unrelated history.
        url = API + "/compare/" + previous + "..." + revision + "?per_page=1"
        require(json.loads(download(url, 6, 4 * 1024 * 1024))["status"] == "ahead",
                "main is not ahead")
    return revision


def unpack(data, revision):
    """Parse GitHub's commit ZIP in memory. Never extract arbitrary paths."""
    files, seen, size = {}, set(), 0
    prefix = "altium_skill-" + revision + "/"
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        require(archive.comment == revision.encode() and len(archive.infolist()) <= 2048,
                "wrong archive")
        for item in archive.infolist():
            require(item.filename.startswith(prefix) and item.filename == item.orig_filename,
                    "bad ZIP prefix")
            name = item.filename[len(prefix):]
            if not name:
                continue
            for part in name.removesuffix("/").split("/"):
                require(part and not part.endswith((" ", ".")) and
                        not re.search(r'[\x00-\x1f\\:*?"<>|]', part) and
                        part.casefold() not in {".git", STATE} and
                        not re.fullmatch(r"(?:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])",
                                         part.split(".")[0].rstrip(), re.I),
                        "unsafe ZIP path")
            key = name.rstrip("/").casefold()
            require(key not in seen, "duplicate ZIP path")
            seen.add(key)
            kind = stat.S_IFMT(item.external_attr >> 16)
            require(kind in (0, stat.S_IFDIR if item.is_dir() else stat.S_IFREG), "ZIP link")
            if not item.is_dir():
                size += item.file_size
                require(size <= LIMIT, "expanded ZIP too large")
                files[name] = archive.read(item)
    validate(files)
    return files


def publish(root, original, files, revision):
    validate(files)
    state = release(files, revision)
    with tempfile.TemporaryDirectory(dir=root.parent, prefix=".altium-new-") as tmp:
        stage = Path(tmp) / "skill"
        stage.mkdir()
        for name, data in files.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as handle:
                handle.write(data)
        (stage / STATE).write_text(json.dumps(state) + "\n", encoding="ascii")
        require(snapshot(stage) == (files, state), "stage changed")
        if original is None:
            stage.rename(root)
        else:
            if snapshot(root) != original:
                return "local"
            # Keep rollback outside the auto-cleaned staging tree even on double failure.
            backup = Path(tmp + ".previous")
            root.rename(backup)
            try:
                require(snapshot(backup) == original, "installation changed during swap")
                stage.rename(root)
            except BaseException:
                backup.rename(root)
                raise
            shutil.rmtree(backup, ignore_errors=True)
    return "updated"


def refresh_zip(root, install=False):
    original = snapshot(root) if root.exists() else None
    old, state = original or ({}, None)
    if state is not None and not clean(old, state):
        return "local"
    if install and not state and old and fingerprint(old) not in LEGACY:
        return "local"
    if install and not state and (ROOT / STATE).is_file():
        files, bundled = snapshot(ROOT)
        require(clean(files, bundled), "modified installer")
        revision = bundled["revision"]
    else:
        if os.environ.get("ALTIUM_PCB_OFFLINE") == "1":
            return "offline"
        revision = latest(state and state["revision"])
        if state and revision == state["revision"]:
            return "current"
        files = unpack(download(ZIP + revision, 12, LIMIT), revision)
    if not install and not state and old != files:
        return "local"
    return publish(root, original, files, revision)


@contextlib.contextmanager
def lock(root):
    # A per-path OS lock survives the directory swap and is released on process exit.
    key = digest(os.fsencode(os.path.normcase(str(root.resolve()))))
    path = Path(tempfile.gettempdir()) / ("altium-pcb-" + key + ".lock")
    with path.open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def run(root, install=False):
    if not install and os.environ.get("ALTIUM_PCB_OFFLINE") == "1":
        return "offline"
    if install:
        require(root.name.lower() == "altium-pcb", "target must end in altium-pcb")
        root.parent.mkdir(parents=True, exist_ok=True)
    with lock(root):
        if os.path.lexists(root):
            regular(root)
        if os.path.lexists(root / ".git"):
            if os.environ.get("ALTIUM_PCB_OFFLINE") == "1":
                return "offline"
            spec = importlib.util.spec_from_file_location("update_git", ROOT / "scripts/update_git.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module.update_git(root)
        return refresh_zip(root, install)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--install", action="store_true")
    action.add_argument("--before-use", action="store_true")
    parser.add_argument("--target", type=Path, help="installation directory for --install")
    args = parser.parse_args()
    if args.target and not args.install:
        parser.error("--target requires --install")
    root = ROOT
    try:
        if args.install:
            base = Path.home()
            default = base / ".agents/skills/altium-pcb"
            legacy = base / ".codex/skills/altium-pcb"
            if not args.target and default.exists() and legacy.exists():
                raise ValueError("two existing installs, select one with --target")
            root = (args.target or (legacy if legacy.exists() else default)).absolute()
        os.chdir(root.parent if root.parent.exists() else ROOT.parent)
        result = run(root, args.install)
    except Exception as error:
        result = "skipped (" + str(error) + ")"
    if args.before_use:
        if result == "updated":
            print(result)
        return 0
    print(result, root)
    if result == "local":
        print("Preserved local files. Back up custom changes outside skills before reinstalling.")
    return 0 if result in ("current", "updated") else 1


if __name__ == "__main__":
    sys.exit(main())
