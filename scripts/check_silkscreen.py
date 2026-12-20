"""Compare intended pin functions with an independent overlay/CAM review."""
import argparse
import csv
from pathlib import Path

from check_assembly import refname, table
from ibom_data import read_html

BASE = "Frame Ref Pin Side Net".split()
PLAN = BASE + "Kind Label First Source".split()
OBS = BASE + "Text FirstMark Readable Clear Visible Evidence".split()
FLAGS = {"Readable": "字形不可读", "Clear": "开窗或间距有冲突", "Visible": "装后遮挡"}


def load(path, plan):
    data, first = {}, {}
    frame = None
    for row in table(path, PLAN if plan else OBS):
        frame = frame or row["Frame"]
        if row["Frame"] != frame or not all(row[f] for f in BASE) or row["Side"] not in ("F", "B"):
            raise ValueError("请核对板号版本、位号、针号、F/B 面别和网络")
        ref, pin, side = refname(row["Ref"]), row["Pin"], row["Side"]
        key = (ref, pin, side)
        if key in data:
            raise ValueError(f"重复点位 {key}")
        if plan:
            if row["Kind"] not in ("TP", "DEBUG_VIA", "HEADER") or row["First"] not in ("0", "1"):
                raise ValueError(f"{key} 核对点位类型与首针标志")
            if (not row["Source"] or row["Label"].upper() in
                    ("", "?", ref, pin.upper(), ref+"."+pin.upper())):
                raise ValueError(f"{key} 需独立依据和功能标签，不能只用位号或针号")
            if row["Kind"] == "HEADER":
                first.setdefault((ref, side), []).extend([pin] if row["First"] == "1" else [])
            elif row["First"] != "0":
                raise ValueError(f"{key} 首针标志仅用于排针")
        elif any(row[k] not in ("0", "1", "?") for k in ("FirstMark", *FLAGS)):
            raise ValueError(f"{key} 观察标志只填 0、1 或 ?")
        data[key] = row
    if not data:
        raise ValueError(f"{path} 无点位")
    for key, pins in first.items():
        if len(pins) != 1:
            raise ValueError(f"{key} 每面排针须指定唯一首针")
    return frame, data


def compare(expected, actual):
    frame, plan = load(expected, True)
    other, seen = load(actual, False)
    if other != frame:
        raise ValueError("两表板号、版本或变体不一致")
    errors, passed = [], 0
    for key in sorted(plan.keys() | seen.keys()):
        name = f"{key[0]}.{key[1]} {key[2]}"
        if key not in seen:
            errors.append(f"{name} 缺失，检查漏标或面别")
            continue
        if key not in plan:
            errors.append(f"{name} 额外点位，核对面别和预期清单")
            continue
        p, a = plan[key], seen[key]
        issues = []
        for source, field, label in (("Net", "Net", "网络"), ("Label", "Text", "功能文字"),
                                     ("First", "FirstMark", "首针标记")):
            if p[source] != a[field]:
                issues.append(f"{label} 预期 {p[source]!r} 实际 {a[field]!r}")
        for flag, problem in FLAGS.items():
            if a[flag] != "1":
                issues.append(problem if a[flag] == "0" else flag + " 待验证")
        if a["Evidence"] in ("", "?"):
            issues.append("缺复核证据")
        if issues:
            errors.append(name + " " + "，".join(issues))
        else:
            passed += 1
    return passed, len(plan), errors


def labels(board):
    silk = board.get("silkscreen")
    if not isinstance(silk, dict):
        raise ValueError("HTML 无 silkscreen 数据，检查导出设置和插件版本")
    items = []
    for side in ("F", "B"):
        drawings = silk.get(side, [])
        if not isinstance(drawings, list):
            raise ValueError(f"未知 {side} 面丝印格式")
        for d in drawings:
            if isinstance(d, dict) and d.get("type") == "text" and isinstance(d.get("text"), str):
                kind = "位号" if d.get("ref") else "注释" if d.get("val") else "普通文字"
                items.append((side, kind, d.get("pos"), d["text"]))
    return items


def main():
    p = argparse.ArgumentParser(description="按点位核对功能丝印，或从 iBOM 离线列出文字")
    p.add_argument("expected", nargs="?", type=Path)
    p.add_argument("actual", nargs="?", type=Path)
    p.add_argument("--html", type=Path, help="仅列出 HTML 内文字，不推断其所属针脚")
    a = p.parse_args()
    try:
        if a.html:
            if a.expected or a.actual:
                p.error("--html 单独运行，逐针对账请传入两张 CSV")
            entries = labels(read_html(a.html))
            for side, kind, pos, label in entries:
                print(f"{side} {kind} {pos!r} {label!r}")
            print(f"提取 {len(entries)} 条文字。未核实点位归属、印刷或装配后可见性。")
            return 0 if entries else 1
        if not a.expected or not a.actual:
            p.error("需要预期和独立实查两张 CSV，或单独使用 --html")
        passed, total, errors = compare(a.expected, a.actual)
        for error in errors:
            print(error)
        print(f"预期点位符合 {passed}/{total}，差异记录 {len(errors)}。仍需核对清单覆盖与实板证据。")
        return int(bool(errors))
    except (ValueError, OSError, csv.Error, RecursionError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
