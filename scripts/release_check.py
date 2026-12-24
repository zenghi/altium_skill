"""Read-only local output audit. Never starts AD, publishes files or authorizes release."""
import argparse
import contextlib
import csv
from datetime import datetime, timezone
import hashlib
import io
from pathlib import Path, PureWindowsPath
import re
import sys

import check_assembly
from new_project import component
from plan_review import checks, topics

FIELDS = "Revision Variant Role Path SinceUTC SHA256".split()
PLACEHOLDERS = {"", "-", "?", "待定", "待核", "待验证", "待填写", "不适用", "N/A", "NONE", "TBD", "UNKNOWN"}
DRAFT = re.compile(r"preview|mock|simulat|synthetic|示例|演示|预览|模拟|\bdemo\b", re.I)
NONOUTPUT = {".outjob", ".requested", ".allow-local", ".tsv", ".svg", ".lock"}


def local(root, relative):
    raw = relative.replace("\\", "/")
    if (not raw or PureWindowsPath(raw).drive or raw[0] in "/=+@-" or ":" in raw
            or any(p in {"", ".", ".."} or p.rstrip(" .") != p for p in raw.split("/"))
            or any(ord(c) < 32 for c in raw)):
        raise ValueError(f"路径应为安全相对路径 {relative!r}")
    target = root / raw
    if target.resolve() != target or root.resolve() not in target.parents:
        raise ValueError(f"拒绝路径重定向 {relative}")
    return target


def missing(value):
    return value.strip().upper() in PLACEHOLDERS


def review_checks(path, required, problems):
    seen = set()
    rows = list(check_assembly.table(path, ("ID", "Topic", "Status", "Evidence", "Observed")))
    if not rows:
        raise ValueError("checks.csv 无检查项")
    chosen = set(required) | {row["Topic"] for row in rows}
    expected = {r["ID"]: r["Topic"] for r in checks(topics(",".join(sorted(chosen))))}
    for row in rows:
        key = row["ID"]
        if key in seen or expected.get(key) != row["Topic"]:
            problems.append(f"{key} 检查项重复或模块不符")
        seen.add(key)
        if key.startswith("OUT") and row["Status"] == "不适用":
            problems.append(f"{key} 本命令涉及正式装配及制造文件，需要实查")
        if row["Status"] == "通过":
            if missing(row["Evidence"]) or missing(row["Observed"]):
                problems.append(f"{key} 缺实查结果或证据")
        elif row["Status"] == "不适用":
            if missing(row["Observed"]) and missing(row["Evidence"]):
                problems.append(f"{key} 缺不适用理由")
        else:
            problems.append(f"{key} 尚未关闭 {row['Status']}")
    for key in sorted(expected.keys() - seen):
        problems.append(f"缺少检查项 {key}")
    return len(rows)


def identify(file):
    before = file.stat()
    digest = hashlib.sha256()
    with file.open("rb") as stream:
        prefix = stream.read(8192)
        digest.update(prefix)
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if before.st_mtime_ns != file.stat().st_mtime_ns or before.st_size != file.stat().st_size:
        raise ValueError("读取期间文件有变动")
    return before.st_size, before.st_mtime, digest.hexdigest(), prefix


def inspect(row, path, rev, variant, sample_hashes):
    reasons = []
    if (row["Revision"], row["Variant"]) != (rev, variant):
        reasons.append("修订或变体不一致")
    if DRAFT.search(row["Path"]) or path.suffix.lower() in NONOUTPUT:
        reasons.append("预览或非交付文件")
    since = datetime.strptime(row["SinceUTC"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    if not path.is_file():
        return ["缺文件"] + reasons, ["", "", ""]
    size, stamp, sha, prefix = identify(path)
    if not size:
        reasons.append("文件为空")
    if not since.timestamp() <= stamp <= datetime.now(timezone.utc).timestamp() + 1:
        reasons.append("早于本次生成基准或时间在未来")
    if (sha in sample_hashes or re.match(rb"\s*(?:ADPLAN1|ADSNAP1|<svg\b)", prefix, re.I)
            or b"ALTIUM PCB / OFFLINE REVIEW" in prefix or "模拟预览".encode() in prefix
            or b"Source=SIMULATED" in prefix or "合成数据样本".encode() in prefix):
        reasons.append("合成示例、快照或预览")
    if not row["SHA256"]:
        reasons.append("预期摘要待独立确认")
    elif row["SHA256"].lower() != sha:
        reasons.append("摘要不符")
    return reasons, [size, datetime.fromtimestamp(stamp, timezone.utc).isoformat(), sha]


def audit(args):
    root = args.root.resolve()
    variant = args.rev + "/" + args.variant
    review = local(root, "Review/" + variant)
    output = local(root, "Outputs/" + variant)
    report = args.out.resolve()
    if report.exists() or report == output or output in report.parents:
        raise ValueError("报告需使用生产输出目录之外的全新目录")
    if args.assembly.resolve() != local(review, "assembly.csv"):
        raise ValueError("独立装配基准应位于本修订及变体的 Review 目录")
    selected = {key: local(output, getattr(args, key.lower())) for key in ("BOM", "PNP")}
    selected["IBOM"] = local(output, args.html)
    if len(set(selected.values())) != 3:
        raise ValueError("三项交付文件必须相互独立")
    problems, inventory, log = [], [], io.StringIO()
    requested = args.topics
    if requested is None:
        requested = {"base"}
        start = local(root, "START.md")
        if start.is_file():
            match = re.search(r"本轮检查模块为 ([^。]+)。", start.read_text(encoding="utf-8-sig"))
            if match:
                requested = topics(match[1])
    total = review_checks(local(review, "checks.csv"), requested, problems)
    examples = Path(__file__).resolve().parents[1] / "assets/example"
    sample_hashes = {identify(p)[2] for p in examples.iterdir() if p.is_file()}
    paths, roles = set(), set()
    for row in check_assembly.table(args.manifest, FIELDS):
        role = row["Role"]
        path = local(output, row["Path"])
        if path in paths or role not in {*selected, "OUTJOB"}:
            raise ValueError(f"路径重复或未知 Role {row['Path']}")
        if role in selected and (role in roles or selected[role] != path):
            raise ValueError(f"清单 {role} 必须与显式传入的唯一文件对应")
        paths.add(path)
        roles.add(role)
        reasons, actual = inspect(row, path, args.rev, args.variant, sample_hashes)
        problems.extend(f"{row['Path']}  {reason}" for reason in reasons)
        inventory.append([args.rev, args.variant, role, row["Path"], *actual,
                          "，".join(reasons) or "文件属性相符"])
    if not inventory:
        raise ValueError("预期文件清单为空")
    for section in ("Assembly", "IBOM", "Fab"):
        folder = local(output, section)
        if folder.is_dir():
            for extra in sorted(folder.rglob("*")):
                if extra.is_file() and extra not in paths:
                    problems.append(f"未纳入预期清单 {extra.relative_to(output)}")
    for role in sorted({*selected, "OUTJOB"} - roles):
        problems.append(f"预期清单缺少 {role}")
    if all(p.is_file() for p in selected.values()) and args.assembly.is_file():
        try:
            plan = check_assembly.load_plan(args.assembly)
            if identify(args.assembly)[2] in sample_hashes:
                problems.append("装配基准为内置合成示例")
            with contextlib.redirect_stdout(log):
                check_assembly.check_html(check_assembly.read_html(selected["IBOM"]), plan, problems)
                check_assembly.check_bom(selected["BOM"], plan, problems)
                check_assembly.check_pnp(selected["PNP"], plan, problems)
        except (ValueError, OSError, csv.Error, RecursionError) as exc:
            problems.append(f"装配数据读取失败 {exc}")
    else:
        problems.append("装配文件不全，未执行装配对账")
    report.mkdir(parents=True, exist_ok=False)
    with (report / "inventory.csv").open("x", encoding="utf-8-sig", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow("Revision Variant Role Path Bytes ModifiedUTC SHA256 Review".split())
        writer.writerows(inventory)
    status = f"有 {len(problems)} 项待复核" if problems else "本次离线字段比对未见差异"
    notes = ["# 本地交付复核", "", f"**{status}。未作生产放行。**",
             "", f"审查 {total} 条检查记录和 {len(inventory)} 项预期输出。",
             "时间与摘要仅核对本地文件属性。另查实际工程、工艺、CAM、变体、极性和签核证据。",
             "", "## 修订与差异", ""]
    for line in [variant, *problems, *log.getvalue().splitlines()]:
        notes.extend("    " + s for s in line.splitlines())
    (report / "review.md").write_text("\n".join(notes) + "\n", encoding="utf-8")
    if not args.quiet:
        print(status, report / "review.md")
    return int(bool(problems))


def main(argv=None):
    parser = argparse.ArgumentParser(description="静默核对已生成的本地交付物与装配数据，不启动 AD")
    parser.add_argument("root", type=Path)
    for field in ("rev", "variant"):
        parser.add_argument("--" + field, type=component, required=True)
    for field in ("manifest", "assembly", "out"):
        parser.add_argument("--" + field, type=Path, required=True)
    for field in ("html", "bom", "pnp"):
        parser.add_argument("--" + field, required=True, help="相对 Outputs/修订/变体 的路径")
    parser.add_argument("--topics", type=topics, help="本变体要求的专项模块，默认读取开工模板模块")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    try:
        return audit(args)
    except (ValueError, OSError, csv.Error, argparse.ArgumentTypeError, RuntimeError, OverflowError) as exc:
        if args.quiet:
            return 2
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
