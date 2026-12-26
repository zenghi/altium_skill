"""Refresh both public footprint inventories from zenghi/altium_lib main.

This maintenance command reads the source library. It never commits or pushes.
"""
import argparse
from contextlib import closing
import csv
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile

import find_library
import library_db

REPO = "https://github.com/zenghi/altium_lib"
BRANCH = "main"
DEST = find_library.INDEX.parent
TABLES = {"standalone": "altium_lib.csv", "integrated": "altium_intlib.csv"}
SUMMARY = "altium_index.json"


def upstream():
    line = subprocess.check_output(
        ["git", "ls-remote", "--exit-code", REPO + ".git", "refs/heads/" + BRANCH],
        text=True, timeout=60)
    revision, ref = line.split()
    if not re.fullmatch("[0-9a-f]{40}", revision) or ref != "refs/heads/" + BRANCH:
        raise ValueError("无法确定源库主分支版本")
    return revision


def describe(folder, revision):
    result = {"source": REPO, "branch": BRANCH, "revision": revision,
              "snapshot": REPO + "/tree/" + revision}
    for source, rows in find_library.load_indexes(folder).items():
        if rows[0]["SourceRev"] != revision:
            raise ValueError("导出版本与源库不一致")
        pairs = {(r["LibraryPath"], r.get("Member", "")) for r in rows}
        summary = {"files": len({p for p, _ in pairs}), "footprints": len(rows)}
        if source == "integrated":
            summary["members"] = len(pairs)
        for path, member in pairs:
            if source == "integrated":
                if not path.lower().endswith(".intlib") or not member.lower().endswith(".pcblib"):
                    raise ValueError("集成库索引路径不符")
            elif not path.lower().endswith(".pcblib"):
                raise ValueError("独立库索引路径不符")
        summary["sha256"] = hashlib.sha256((folder / TABLES[source]).read_bytes()).hexdigest()
        result[source] = summary
    return result


def current(folder, revision):
    try:
        expected = json.loads((folder / SUMMARY).read_text(encoding="utf-8"))
        return expected == describe(folder, revision)
    except (OSError, ValueError, KeyError, csv.Error):
        return False


def build(source, stage, revision):
    # A fresh cache accounts for deletes and renames without pruning anyone's database.
    head = subprocess.check_output(["git", "-C", source, "rev-parse", "HEAD"], text=True).strip()
    if head != revision:
        raise ValueError("拉取期间源库已变化，请重试")
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        library_db.sync(db, source, revision)
        if library_db.report(db)["issues"]:
            raise ValueError("存在未能读取的库或成员，取消发布")
        for kind, name in TABLES.items():
            library_db.export_index(db, stage / name, integrated=kind == "integrated")
        report = describe(stage, revision)
        total = sum(report[k]["footprints"] for k in TABLES)
        if total != db.execute("SELECT COUNT(*) FROM items WHERE kind='pcb'").fetchone()[0]:
            raise ValueError("导出的封装总数与源库不一致")
    (stage / SUMMARY).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def refresh(folder, force=False):
    revision = upstream()
    if not force and current(folder, revision):
        print("源库未更新，索引一致", revision)
        return
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory(dir=folder) as staging:
        source, stage = Path(tmp) / "source", Path(staging)
        subprocess.run(["git", "clone", "--quiet", "--single-branch", "--depth=1", "--no-tags",
                        "--branch", BRANCH, REPO + ".git", source], check=True, timeout=600)
        build(source, stage, revision)
        if upstream() != revision:
            raise ValueError("扫描期间源库已更新，保留原索引")
        if not current(stage, revision):
            raise ValueError("索引校验失败")
        # Both tables and the manifest are validated before any tracked file changes.
        for name in (*TABLES.values(), SUMMARY):
            dest = folder / name
            if not dest.exists() or dest.read_bytes() != (stage / name).read_bytes():
                (stage / name).replace(dest)
        print((folder / SUMMARY).read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description="维护 altium_lib 独立库和集成库的封装索引")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--probe", action="store_true", help="只检查远程主分支与现有索引，输出 current 或 changed")
    group.add_argument("--force", action="store_true", help="即使版本相同也重建两表")
    args = parser.parse_args()
    if args.probe:
        print("current" if current(DEST, upstream()) else "changed")
    else:
        refresh(DEST, args.force)


if __name__ == "__main__":
    main()
