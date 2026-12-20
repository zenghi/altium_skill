"""Screen mechanical anchors and same-side pad distances. Python 3.9+."""
import argparse
import csv
from decimal import Decimal, localcontext
from pathlib import Path
import re
import sys

RULE = "Frame,Mode,RefA,PadA,RefB,PadB,Side,X_mm,Y_mm,PosTol_mm,Angle_deg,AngleTol_deg,Min_mm,Max_mm,Source"
ACTUAL = "Frame,Designator,Pad,Side,X_mm,Y_mm,Angle_deg"
ORIGIN = "@REF"


def rows(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        data = csv.reader(stream, strict=True)
        header = [s.strip() for s in next(data, [])]
        if sorted(header) != sorted(columns.split(",")):
            raise ValueError(f"{path} 表头需含单位并与模板一致 {columns}")
        count = 0
        for raw in data:
            if not raw:
                continue
            if len(raw) != len(header):
                raise ValueError(f"{path} 第 {data.line_num} 行列数不符")
            row = dict(zip(header, (s.strip() for s in raw)))
            if not row["Frame"] or row["Side"] not in ("F", "B"):
                raise ValueError(f"{path} 第 {data.line_num} 行需标坐标基准与板面 F 或 B")
            count += 1
            yield row
        if not count:
            raise ValueError(f"{path} 为空")


def number(row, field, low=None, high=None):
    value = row[field]
    if not re.fullmatch(r"[+-]?(?:[0-9]{1,9}(?:\.[0-9]{1,9})?|\.[0-9]{1,9})", value):
        raise ValueError(f"{field} 缺值或格式错误 {value!r}，按表头单位填写十进制数")
    result = Decimal(value)
    if (low is not None and result < low) or (high is not None and result > high):
        raise ValueError(f"{field} 越界 {value}")
    return result


def point(ref, pad):
    if any(not value or re.search(r"[?\s,;]", value) for value in (ref, pad)):
        raise ValueError(f"无效位号或焊盘 {ref!r} / {pad!r}")
    return ref.upper(), pad


def check(constraints, actual):
    positions = {}
    frame = None
    for row in rows(actual, ACTUAL):
        frame = frame or row["Frame"]
        if row["Frame"] != frame:
            raise ValueError("实际数据混用不同坐标基准或版本")
        key = point(row["Designator"], row["Pad"])
        if key in positions:
            raise ValueError(f"重复端点 {key}，同号实体需先独立标识")
        if key[1] != ORIGIN and row["Angle_deg"]:
            raise ValueError(f"{key} 焊盘角度应留空，器件角度填在 @REF 行")
        angle = number(row, "Angle_deg") if key[1] == ORIGIN else None
        positions[key] = (row["Side"], number(row, "X_mm"), number(row, "Y_mm"), angle)

    seen, used, failed = set(), set(), 0
    for row in rows(constraints, RULE):
        if row["Frame"] != frame or not row["Source"]:
            raise ValueError("约束与实际数据基准不一致，或缺少约束依据 Source")
        mode = row["Mode"]
        if mode == "PLACE":
            keys = [point(row["RefA"], ORIGIN)]
            unused = ("PadA", "RefB", "PadB", "Min_mm", "Max_mm")
        elif mode == "PAIR":
            keys = [point(row["RefA"], row["PadA"]), point(row["RefB"], row["PadB"])]
            if keys[0] == keys[1] or any(k[1] == ORIGIN for k in keys):
                raise ValueError("PAIR 需要两个不同的实际焊盘")
            unused = ("X_mm", "Y_mm", "PosTol_mm", "Angle_deg", "AngleTol_deg")
        else:
            raise ValueError(f"未知模式 {mode!r}")
        if any(row[field] for field in unused):
            raise ValueError(f"{mode} 无关列必须留空 {unused}")
        identity = tuple(sorted(keys))
        if identity in seen:
            raise ValueError(f"同一对象重复约束 {identity}，上下限请写在同一行")
        seen.add(identity)
        if any(k not in positions for k in keys):
            raise ValueError(f"实际表缺少 {sorted(set(keys) - positions.keys())}")
        used.update(keys)
        label = " ↔ ".join(f"{ref}.{pad}" for ref, pad in keys)
        sides = [positions[k][0] for k in keys]
        side_ok = all(s == row["Side"] for s in sides)
        _, x, y, angle = positions[keys[0]]
        if mode == "PLACE":
            squared = (x - number(row, "X_mm"))**2 + (y - number(row, "Y_mm"))**2
            tol = number(row, "PosTol_mm", 0)
            delta = abs(angle - number(row, "Angle_deg")) % 360
            delta = min(delta, 360 - delta)
            angle_tol = number(row, "AngleTol_deg", 0, 180)
            ok = side_ok and squared <= tol**2 and delta <= angle_tol
            result = f"偏移 {squared.sqrt():.9f} mm（容差 {tol} mm），角差 {delta}°（容差 {angle_tol}°）"
        else:
            if not (row["Min_mm"] or row["Max_mm"]):
                raise ValueError(f"{label} 未填距离上下限")
            lo = number(row, "Min_mm", 0) if row["Min_mm"] else Decimal(0)
            hi = number(row, "Max_mm", lo) if row["Max_mm"] else None
            _, x2, y2, _ = positions[keys[1]]
            squared = (x - x2)**2 + (y - y2)**2
            ok = side_ok and squared >= lo**2 and (hi is None or squared <= hi**2)
            upper = hi if hi is not None else "无上限"
            result = f"中心距 {squared.sqrt():.9f} mm，要求 [{lo}, {upper}] mm" if side_ok else "板面不符，距离不作判据"
        failed += int(not ok)
        print(f"[{'符合' if ok else '差异'}] {label} 面 {'/'.join(sides)} 预期 {row['Side']}，{result}")
    print(f"基准 {frame}，约束 {len(seen)} 条，差异 {failed}，覆盖实际点 {len(used)}/{len(positions)}。"
          "仍需核实实际走线、回流、净空和干涉。")
    return int(bool(failed))


def main():
    parser = argparse.ArgumentParser(description="检查器件原点、板面、角度及同面焊盘中心距")
    parser.add_argument("constraints", type=Path)
    parser.add_argument("actual", type=Path)
    args = parser.parse_args()
    try:
        with localcontext() as context:
            context.prec = 48
            return check(args.constraints, args.actual)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
