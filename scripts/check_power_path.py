"""Estimate steady DC loss for one series path, including its return."""
import argparse
import csv
from decimal import Decimal as D, InvalidOperation
from pathlib import Path

COLUMNS = "Leg Segment From To Kind Length_mm Width_mm Thickness_um Hot_mOhm Source".split()
GEOMETRY = ("Length_mm", "Width_mm", "Thickness_um")


def number(s, label, *, signed=False):
    try:
        value = D(s)
    except (InvalidOperation, ValueError):
        raise ValueError(f"{label} 应为数值") from None
    if (not value.is_finite() or (not signed and value <= 0)
            or (value and not -12 <= value.adjusted() <= 9)):
        raise ValueError(f"{label} 无效，请核对数值和单位")
    return value


def analyze(path, amps, temp, budget):
    """mΩ = 17.241 L(mm) / [W(mm) t(µm)] at 20 °C, for ideal rectangular copper."""
    current = number(amps, "直流电流 A")
    temp = number(temp, "铜温 °C", signed=True)
    limit = number(budget, "可用压降 mV")
    if not -55 <= temp <= 150:
        raise ValueError("本工具线性模型仅用于 −55 至 150 °C 初筛")
    factor = 1 + D("0.00393") * (temp - 20)
    sections = []
    labels, nodes = set(), set()
    last_leg, tail = None, None
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f, strict=True)
        if sorted(rows.fieldnames or []) != sorted(COLUMNS):
            raise ValueError("表头须匹配 assets/power/path.csv")
        for row in rows:
            n = rows.line_num
            if None in row or None in row.values():
                raise ValueError(f"第 {n} 行列数不符")
            row = {k: v.strip() for k, v in row.items()}
            if any(not row[k] for k in ("Segment", "From", "To", "Source")):
                raise ValueError(f"第 {n} 行缺段名、端点或依据")
            leg, seg, start, end = (row[k] for k in ("Leg", "Segment", "From", "To"))
            if leg not in ("OUT", "RET") or (leg == "OUT" and last_leg == "RET") or (
                    last_leg is None and leg == "RET"):
                raise ValueError("依次列出供电 OUT 和回程 RET")
            if seg in labels or end in nodes or start == end:
                raise ValueError(f"{seg} 重名或路径回绕，检查是否含支路")
            if leg == last_leg and start != tail:
                raise ValueError(f"{seg} 起点和前一段终点 {tail} 不一致")
            if leg != last_leg and start in nodes:
                raise ValueError(f"{seg} 正负端点重合")
            labels.add(seg)
            nodes.update((start, end))
            last_leg, tail = leg, end
            if row["Kind"] == "CU" and not row["Hot_mOhm"]:
                length, width, thickness = [number(row[k], seg + " " + k) for k in GEOMETRY]
                r = D("17.241") * length * factor / (width * thickness)
            elif row["Kind"] == "R" and not any(row[k] for k in GEOMETRY):
                r = number(row["Hot_mOhm"], seg + " 热态 mΩ")
            else:
                raise ValueError(f"{seg} 需二选一，CU 填尺寸，R 填热态电阻")
            sections.append((leg, seg, start, end, r, r*current, r*current**2))
    if last_leg != "RET":
        raise ValueError("缺少往返路径")
    total = sum(item[5] for item in sections)
    return sections, total, limit - total


def main():
    p = argparse.ArgumentParser(description="单个串联直流供电往返路径压降初筛")
    p.add_argument("path", type=Path)
    p.add_argument("--current-a", required=True, help="该串联路径的稳态直流电流 A")
    p.add_argument("--copper-c", required=True, help="所估铜温 °C，区别于环境温度")
    p.add_argument("--budget-mv", required=True, help="分配给整个往返路径的直流压降预算 mV")
    a = p.parse_args()
    try:
        sections, total, margin = analyze(a.path, a.current_a, a.copper_c, a.budget_mv)
    except (OSError, ValueError, csv.Error) as ex:
        p.error(str(ex))
    for leg, seg, start, end, r, drop, loss in sections:
        print(f"{leg} {seg} {start} → {end} | {r:.4f} mΩ | {drop:.4f} mV | {loss:.4f} mW")
    for leg in ("OUT", "RET"):
        print(f"{leg} 小计 {sum(s[5] for s in sections if s[0]==leg):.4f} mV")
    peak = max(sections, key=lambda s: s[5])
    print(f"最大单段压降 {peak[1]} | 往返 {total:.4f} mV | 总损耗 {sum(s[6] for s in sections):.4f} mW")
    print(f"预算余量 {margin:.4f} mV | " + ("超预算" if margin < 0 else "模型内未超预算"))
    print("仅供直流路径估算。另查最窄处温升、瞬态、换流回路与实测。")
    return int(margin < 0)


if __name__ == "__main__":
    raise SystemExit(main())
