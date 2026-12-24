"""Read-only comparison of independent process limits, measurements and optional quotes."""
import argparse
import csv
import json
import re
from decimal import Decimal, localcontext
from pathlib import Path

FIELDS = {
    "limits": "Item,Metric,Min,Max,Source",
    "measurements": "Item,Metric,A,B,C,Evidence",
    "quotes": "Option,Basis,Currency,Demand,UnitsPerPanel,Fixed,PerPanel,PerUnit,Extra,Source",
}
LOW = {"VIA_RING_MM", "VIA_HOLE_MM", "VIA_OUTER_MM", "HOLE_GAP_MM", "PASTE_AR", "MASK_MM", "NECK_MM", "TRACE_MM",
       "SPACE_MM", "EDGE_MM", "AIR_MM", "CREEP_MM", "SILK_MM", "COURTYARD_MM"}
HIGH = {"SKEW_PS", "STITCH_PITCH_MM", "DRILL_AR"}
SAFETY = {"AIR_MM", "CREEP_MM"}
MISSING = {"", "?", "-", "N/A", "TBD", "UNKNOWN", "待核", "待定", "待验证"}


def read(root, name):
    path = root / (name + ".csv")
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f, strict=True)
        if rows.fieldnames != FIELDS[name].split(","):
            raise ValueError(f"{path.name} 表头须为 {FIELDS[name]}")
        for r in rows:
            if None in r or None in r.values():
                raise ValueError(f"{path.name} 第 {rows.line_num} 行列数错误")
            yield {k: v.strip() for k, v in r.items()}


def numeric(value, allow_zero=False, integer=False):
    if re.fullmatch(r"[0-9]{1,10}" + ("" if integer else r"(?:\.[0-9]{1,9})?"), value):
        d = Decimal(value)
        if d or allow_zero:
            return d
    raise ValueError(f"请核实非负数、精度及应为正数或整数的字段 {value!r}")


def keyed(root, file):
    result = {}
    for row in read(root, file):
        key = row["Item"], row["Metric"]
        if key[0].upper() in MISSING or key[1] not in LOW | HIGH or key in result:
            raise ValueError(f"{file} 名称、指标或重复项有误 {key}")
        result[key] = row
    return result


def measurement(metric, row, issues):
    a, b, c = (row[k] for k in "ABC")
    if metric == "SKEW_PS":
        return abs(numeric(a, True) - numeric(b, True)) + numeric(c, True)
    if metric == "HOLE_GAP_MM":
        return numeric(a) - (numeric(b) + numeric(c)) / 2
    if metric == "PASTE_AR":
        x, y, t = map(numeric, (a, b, c))
        return x * y / (2 * (x + y) * t)
    if c:
        raise ValueError(f"{metric} C 应留空")
    if metric == "DRILL_AR":
        return numeric(a) / numeric(b)
    if metric == "VIA_RING_MM":
        hole, outer = numeric(a), numeric(b)
        if hole < Decimal("0.30") or outer < Decimal("0.50"):
            issues.append("普通通孔孔径或外径低于 0.30 / 0.50 mm")
        return (outer - hole) / 2
    if b:
        raise ValueError(f"{metric} B 应留空")
    return numeric(a, metric not in {"STITCH_PITCH_MM", "VIA_HOLE_MM", "VIA_OUTER_MM"})


def quotes(root):
    if not (root / "quotes.csv").exists():
        return []
    result, seen, basis = [], set(), None
    for r in read(root, "quotes"):
        name = r["Option"]
        if name in seen or any(v.upper() in MISSING for v in r.values()):
            raise ValueError("报价方案重复或字段缺失")
        seen.add(name)
        qty = int(numeric(r["Demand"], integer=True))
        panel = int(numeric(r["UnitsPerPanel"], integer=True))
        key = r["Basis"], r["Currency"], qty
        if basis is not None and key != basis:
            raise ValueError("报价的范围、币种和需求量必须一致")
        basis = key
        fixed, per_panel, unit, extra = (numeric(r[k], True) for k in
                                          ("Fixed", "PerPanel", "PerUnit", "Extra"))
        panels = (qty + panel - 1) // panel
        with localcontext() as context:
            context.prec = 40
            total = fixed + panels * per_panel + qty * unit + extra
        result.append(dict(option=name, currency=r["Currency"], panels=panels,
                           total=str(total), per_unit=str(total / qty), source=r["Source"]))
    return result


def inspect(root):
    limits, values = keyed(root, "limits"), keyed(root, "measurements")
    if not limits:
        raise ValueError("标准表为空，需独立输入工艺及设计依据")
    results = []
    for item, metric in sorted(limits.keys() | values.keys()):
        key = item, metric
        target, actual = limits.get(key), values.get(key)
        issues = []
        result = dict(item=item, metric=metric, issues=issues)
        results.append(result)
        if not target or not actual:
            issues.append("缺独立标准" if not target else "缺测量数据")
            continue
        if metric in SAFETY and any((item, other) not in limits for other in SAFETY):
            issues.append("同一绝缘边界须分别给出空气间隙和爬电要求")
        if target["Source"].upper() in MISSING or actual["Evidence"].upper() in MISSING:
            issues.append("缺依据或证据")
        result.update(source=target["Source"], evidence=actual["Evidence"])
        if not target["Min" if metric in LOW else "Max"]:
            issues.append("缺下限" if metric in LOW else "缺上限")
            continue
        low = numeric(target["Min"]) if target["Min"] else None
        high = numeric(target["Max"]) if target["Max"] else None
        floors = {"VIA_RING_MM": "0.10", "VIA_HOLE_MM": "0.30", "VIA_OUTER_MM": "0.50"}
        if metric in floors and low < Decimal(floors[metric]):
            issues.append("目标低于项目默认通孔下限")
            low = Decimal(floors[metric])
        if metric in {"VIA_HOLE_MM", "VIA_OUTER_MM"}:
            ring = values.get((item, "VIA_RING_MM"))
            field = "A" if metric == "VIA_HOLE_MM" else "B"
            if ring is None or numeric(actual["A"]) != numeric(ring[field]):
                issues.append("缺同一通孔孔环记录或尺寸不一致")
        if low is not None and high is not None and low > high:
            raise ValueError(f"{item} {metric} 下限大于上限")
        try:
            value = measurement(metric, actual, issues)
        except ValueError as err:
            raise ValueError(f"{item} {metric} {err}") from err
        margins = []
        if low is not None:
            margins.append(value - low)
        if high is not None:
            margins.append(high - value)
        if min(margins) < 0:
            issues.append("实测超限")
        result.update(value=str(value), margin=str(min(margins)))
    return dict(results=results, quotes=quotes(root),
                review=sum(bool(r["issues"]) for r in results),
                note="仅筛查所列数据，未核验全板覆盖、证据真实性、报价完整性或安规符合性。")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        data = inspect(args.folder)
    except (OSError, ValueError, csv.Error) as err:
        p.error(str(err))
    if args.json:
        print(json.dumps(data, ensure_ascii=False))
    else:
        for r in data["results"]:
            value, margin = (f"{Decimal(r[k]):.8g}" if k in r else "—" for k in ("value", "margin"))
            print(r["item"], r["metric"], value, "余量", margin,
                  "，".join(r["issues"]) or "范围内")
        for q in data["quotes"]:
            print("{option}  {panels} 拼板  合计 {total} {currency}".format(**q),
                  f"每件约 {Decimal(q['per_unit']):.5f}")
        print(f"待复核 {data['review']} 项。{data['note']}")
    return int(bool(data["review"]))


if __name__ == "__main__":
    raise SystemExit(main())
