"""Audit a board or footprint mechanical-layer inventory against the bundled plan."""
import argparse
import csv
from pathlib import Path
import re


PLAN = Path(__file__).resolve().parents[1] / "assets/knowledge/mechanical_layers.csv"
FIELDS = ("Role", "Scope", "LayerType", "TopOrSingle", "Bottom")
ACTUAL = FIELDS + ("Evidence",)
STANDARD = FIELDS + ("Default", "Use", "Output")
UNKNOWN = {"", "-", "—", "?", "TBD", "TBC", "N/A", "NA", "NONE", "NULL", "UNKNOWN",
           "待定", "待核", "待确认", "待验证", "未知", "无", "未配置", "未核实"}


def rows(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = [v.strip() for v in next(reader, [])]
        if sorted(header) != sorted(fields):
            raise ValueError(f"{path.name} 表头应为 {','.join(fields)}，不可增删或重复列")
        count = 0
        for raw in reader:
            if not raw:
                continue
            if len(raw) != len(header):
                raise ValueError(f"{path.name} 第 {reader.line_num} 行列数不符")
            count += 1
            yield reader.line_num, dict(zip(header, (v.strip() for v in raw)))
        if not count:
            raise ValueError(f"{path.name} 无数据行")


def numbers(row, label, occupied, issues):
    """Check all claimed numbers, even those in unknown or wrongly scoped rows."""
    result = []
    for field in ("TopOrSingle", "Bottom"):
        raw = row[field]
        if field == "Bottom" and row["Scope"] == "Single":
            if not raw:
                continue
            issues.append(f"{label} Single 的 Bottom 应留空")
        number = raw.lstrip("0")
        if not number or not re.fullmatch(r"[0-9]+", raw):
            issues.append(f"{label} {field} 层号缺失或无效 {raw!r}，须为正整数")
            continue
        here = f"{label} {field}"
        if number in occupied:
            issues.append(f"{here} 层号 M{number} 重复，已用于 {occupied[number]}")
        occupied.setdefault(number, here)
        result.append(number)
    return tuple(result)


def read_plan():
    plan, occupied, errors = {}, {}, []
    for line, row in rows(PLAN, STANDARD):
        role = row["Role"]
        label = f"标准表第 {line} 行 {role}"
        if (role.upper() in UNKNOWN or role in plan or not row["LayerType"]
                or row["Default"] not in {"Required", "Optional"}
                or row["Scope"] not in {"Single", "Pair"}):
            raise ValueError(f"{label} 角色、类型或必选标记有误")
        plan[role] = (row, numbers(row, label, occupied, errors))
    if errors:
        raise ValueError("，".join(errors))
    return plan


def check(path, library=False):
    plan = read_plan()
    required = {role for role, (row, _) in plan.items()
                if row["Default"] == "Required" and (not library or row["Scope"] == "Pair")}
    if not required:
        raise ValueError("标准表中没有适用的必选角色")
    seen, occupied, issues = {}, {}, []
    for line, row in rows(path, ACTUAL):
        role = row["Role"]
        label = f"第 {line} 行 {role or '未填 Role'}"
        if role in seen:
            issues.append(f"{label} 角色重复，首次见第 {seen[role]} 行")
        seen.setdefault(role, line)
        if row["Evidence"].upper() in UNKNOWN:
            issues.append(f"{label} 未留核对证据 Evidence")
        actual = numbers(row, label, occupied, issues)
        target, expected = plan.get(role, ({}, ()))
        if library and (row["Scope"] == "Single" or target.get("Scope") == "Single"):
            issues.append(f"{label} 封装图元不得使用单机械层 Single")
        if not target:
            issues.append(f"{label} 未知或自定义角色，需人工复核层号、用途和输出")
            continue
        for field in ("Scope", "LayerType"):
            if row[field] != target[field]:
                issues.append(f"{label} {field} 实际 {row[field]!r}，应为 {target[field]}")
        if actual != expected:
            why = "顶底反配" if len(expected) == 2 and actual == expected[::-1] else "层号不符"
            issues.append(f"{label} {why}，应为 M{' / M'.join(expected)}")
    for role in sorted(required - seen.keys()):
        issues.append(f"缺少必选角色 {role}，应为 M{' / M'.join(plan[role][1])}")
    mode = "封装库" if library else "PCB"
    print(f"{mode} 机械层登记 {len(seen)} 个角色，必选 {len(required)}，问题 {len(issues)} 项")
    for issue in issues:
        print(f"[复核] {issue}")
    if not issues:
        print("[通过] 表内角色、层号和类型符合。仍需在 AD 核对图元、翻面映射及实际输出。")
    return int(bool(issues))


def main(argv=None):
    parser = argparse.ArgumentParser(description="对照项目标准检查 AD 机械层登记")
    parser.add_argument("actual", type=Path, help="从目标板或封装独立清点的 layers.csv")
    parser.add_argument("--library", action="store_true", help="核查封装图元使用的机械层对")
    args = parser.parse_args(argv)
    try:
        return check(args.actual, args.library)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
