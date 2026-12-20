"""Offline reconciliation of one PCB revision and assembly variant. Python 3.9+."""
import argparse
import csv
from decimal import Decimal
import io
import math
from pathlib import Path
import re
import sys

from ibom_data import read_html

PLAN = "Designator Footprint Comment Value MPN Side Fitted IBOM PnP Reason".split()
LAYERS = {"top": "F", "t": "F", "f": "F", "toplayer": "F",
          "bottom": "B", "b": "B", "bottomlayer": "B", "bot": "B"}


def side(value):
    layer = LAYERS.get(value.lower().replace(" ", ""))
    if not layer:
        raise ValueError(f"未知板面 {value!r}")
    return layer


def refname(value):
    if not isinstance(value, str) or not value.strip() or re.search(r"[,;?\s，；]", value):
        raise ValueError(f"位号须为单个已标注位号 {value!r}")
    return value.upper()


def table(path, fields):
    text = Path(path).read_text(encoding="utf-8-sig")
    if not text.strip():
        raise ValueError(f"{path} 为空")
    line = text.splitlines()[0]
    delimiter = max((",", "\t", ";"), key=line.count)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    header = [v.strip() for v in next(reader)]
    if len(set(header)) != len(header) or "" in header:
        raise ValueError(f"{path} 表头空白或重复")
    missing = set(fields) - set(header)
    if missing:
        raise ValueError(f"{path} 缺列 {', '.join(sorted(missing))}")
    for values in reader:
        if not values:
            continue
        if len(values) != len(header):
            raise ValueError(f"{path} 第 {reader.line_num} 行列数错误，检查逗号和引号")
        yield dict(zip(header, (v.strip() for v in values)))


def load_plan(path):
    plan = {}
    for row in table(path, PLAN):
        ref = refname(row["Designator"])
        if ref in plan:
            raise ValueError(f"基准表位号重复 {ref}，异封装替代料需先按变体消歧")
        row["Side"] = side(row["Side"])
        for key in ("Fitted", "IBOM", "PnP"):
            if row[key] not in ("0", "1"):
                raise ValueError(f"{ref} {key} 应为 0 或 1")
            row[key] = row[key] == "1"
        if not row["Footprint"] or (row["Fitted"] and not row["MPN"]):
            raise ValueError(f"{ref} 缺封装或实装料号")
        if not row["Fitted"] and (row["IBOM"] or row["PnP"]):
            raise ValueError(f"{ref} 未装件不可列入实装贴片图或坐标")
        if row["Fitted"] and row["Comment"].upper() in ("DNP", "~"):
            raise ValueError(f"{ref} 基准表标为实装却保留禁装 Comment")
        if not all(row[k] for k in ("Fitted", "IBOM", "PnP")) and not row["Reason"]:
            raise ValueError(f"{ref} 需填写排除原因")
        plan[ref] = row
    if not plan:
        raise ValueError("基准表没有位号")
    return plan


def compare_sets(label, actual, expected, errors):
    for diff, msg in ((expected - actual, "缺失"), (actual - expected, "多出")):
        if diff:
            errors.append(f"{label} {msg} {', '.join(sorted(diff))}")


def expected(plan, flag, layer=None):
    return {ref for ref, row in plan.items()
            if row[flag] and (layer is None or row["Side"] == layer)}


def field_check(row, ref, label, key, value, errors):
    if row[key] != value:
        errors.append(f"{label} {ref} {key} 预期 {row[key]!r}，实得 {value!r}")


def check_html(board, plan, errors, list_rows=False):
    bom = board["bom"]
    footprints = board.get("footprints")
    if not isinstance(footprints, list):
        raise ValueError("缺少 footprints")
    if not isinstance(board.get("edges"), list) or not board["edges"]:
        errors.append("HTML 无板框线段，请先核 Mechanical 1 的板框及内孔线弧、PcbOutlineMech1 设置和旧工程层映射")
    by_ref = {}
    for i, fp in enumerate(footprints):
        if not isinstance(fp, dict):
            raise ValueError(f"footprints[{i}] 无效")
        # Both upstream versions append a free-pad container, even on an empty board.
        if fp.get("ref") == "" and i == len(footprints) - 1:
            continue
        ref = refname(fp.get("ref"))
        if ref in by_ref:
            errors.append(f"HTML 中位号 {ref} 有多个封装，请按变体消歧")
        by_ref[ref] = i
        if fp.get("layer") not in ("F", "B"):
            raise ValueError(f"HTML {ref} 缺少有效板面")
        if plan is not None and ref in plan:
            field_check(plan[ref], ref, "HTML", "Side", fp.get("layer"), errors)
    if plan is not None:
        compare_sets("HTML 全板封装", set(by_ref), set(plan), errors)
    skipped = bom.get("skipped")
    if not isinstance(skipped, list) or not all(type(i) is int for i in skipped):
        raise ValueError("缺少或无法解析 bom.skipped")
    excluded = set(skipped)
    if not excluded.issubset(by_ref.values()) or len(skipped) != len(excluded):
        errors.append("HTML 排除索引无效或重复")
    skipped_refs = {ref for ref, idx in by_ref.items() if idx in excluded}
    if plan is not None:
        compare_sets("HTML 排除项", skipped_refs, set(plan) - expected(plan, "IBOM"), errors)
    if not by_ref:
        errors.append("HTML 中没有带位号的元件")
    for ref, idx in by_ref.items():
        fp = footprints[idx]
        pads = fp.get("pads")
        if idx not in excluded and (not isinstance(pads, list) or not any(
            isinstance(pad, dict) and isinstance(pad.get("layers"), list)
            and fp["layer"] in pad["layers"] for pad in pads
        )):
            errors.append(f"HTML {ref} 在本面看不到焊盘，请检查导出层和封装")

    schemas = set()
    counts = {}
    for view in ("both", "F", "B"):
        label = f"HTML/{view}"
        if not isinstance(bom.get(view), list):
            raise ValueError(f"缺少 bom.{view}")
        seen = set()
        for group in bom[view]:
            if not isinstance(group, list) or len(group) not in (5, 8):
                raise ValueError(f"{label} 未识别的分组格式，请核查插件版本")
            schemas.add(len(group))
            qty, value, pattern, refs = group[:4]
            if not isinstance(refs, list) or not refs or type(qty) is not int or qty != len(refs):
                raise ValueError(f"{label} 行数量与位号数异常 {group[:3]}")
            parts = set()
            comment = value if len(group) == 5 else group[5]
            if not isinstance(comment, str) or not isinstance(value, str) or not isinstance(pattern, str):
                raise ValueError(f"{label} 行字段类型异常")
            if view == "both" and comment.strip().upper() in ("DNP", "~"):
                errors.append(f"HTML 待装行含禁装标记 {comment} {refs}")
            if view == "both" and not (comment.strip() or (len(group) == 8 and value.strip())):
                errors.append(f"HTML 待装行缺少物料标识 {refs}")
            for pair in refs:
                if not isinstance(pair, list) or len(pair) != 2 or type(pair[1]) is not int:
                    raise ValueError(f"{label} 位号或索引异常 {pair!r}")
                ref = refname(pair[0])
                if ref in seen:
                    errors.append(f"{label} 重复位号 {ref}")
                seen.add(ref)
                if by_ref.get(ref) != pair[1]:
                    errors.append(f"{label} {ref} 点击关联的封装索引错误")
                if plan is None or ref not in plan:
                    continue
                row = plan[ref]
                parts.add(row["MPN"])
                field_check(row, ref, label, "Footprint", pattern, errors)
                field_check(row, ref, label, "Comment", comment, errors)
                if len(group) == 8:
                    field_check(row, ref, label, "Value", value, errors)
            if len(parts) > 1:
                errors.append(f"{label} 同行混料 {', '.join(x[0] for x in refs)}，料号 {sorted(parts)}")
            if list_rows and view != "both":
                detail = f" | {value}" if len(group) == 8 else ""
                print(f"{view} {', '.join(x[0] for x in refs)} × {qty} | {pattern} | {comment}{detail}")
        projected = {ref for ref, idx in by_ref.items() if idx not in excluded
                     and (view == "both" or footprints[idx]["layer"] == view)}
        compare_sets(label + " 和板内索引", seen, projected, errors)
        if plan is not None:
            compare_sets(label, seen, expected(plan, "IBOM", None if view == "both" else view), errors)
        counts[view] = len(seen)
    if len(schemas) > 1:
        raise ValueError("混用不同版本的 BOM 行格式")
    schema = {5: "5 列，仅 Comment", 8: "8 列，Comment 和 Value"}.get(next(iter(schemas), 0), "空表")
    print(f"HTML {schema} | 全板 {len(by_ref)} | 表内 {counts['both']} | 顶 {counts['F']} 底 {counts['B']} | 排除 {len(skipped)}")
    if list_rows and skipped_refs:
        print("已排除 | " + ", ".join(sorted(skipped_refs)))
    if bom.get("has_schematic") is False:
        print("注意 | 插件未读取到原理图，无法证明 Value 和链接正确")


def check_bom(path, plan, errors):
    seen = set()
    for row in table(path, ("Designator", "Quantity", "MPN", "Footprint")):
        refs = [refname(r.strip()) for r in re.split("[,;，；]", row["Designator"])]
        if not row["Quantity"].isdigit() or int(row["Quantity"]) != len(refs):
            errors.append(f"BOM {row['Designator']} 数量与位号数不符")
        for ref in refs:
            if ref in seen:
                errors.append(f"BOM 重复位号 {ref}")
            seen.add(ref)
            if ref in plan:
                for key in ("MPN", "Footprint"):
                    field_check(plan[ref], ref, "BOM", key, row[key], errors)
    compare_sets("实装 BOM", seen, expected(plan, "Fitted"), errors)
    print(f"实装 BOM {len(seen)} 个位号")


def check_pnp(path, plan, errors):
    seen = set()
    positions = {}
    for row in table(path, ("Designator", "Footprint", "Layer", "Rotation")):
        ref = refname(row["Designator"])
        if ref in seen:
            errors.append(f"PnP 重复位号 {ref}")
        seen.add(ref)
        xy = next((k for k in ("Mid", "Center", "Ref") if k+" X" in row and k+" Y" in row), None)
        if not xy:
            raise ValueError("PnP 缺坐标对，需 Mid X/Y、Center X/Y 或 Ref X/Y")
        values = []
        for key, suffix in ((xy+" X", "mm"), (xy+" Y", "mm"), ("Rotation", "°")):
            value = row[key].lower().removesuffix(suffix).strip()
            if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", value) or not math.isfinite(float(value)):
                errors.append(f"PnP {ref} {key} 数值无效，请使用 mm 和角度")
            else:
                values.append(Decimal(value))
        layer = side(row["Layer"])
        if len(values) == 3:
            pos = (layer, values[0], values[1])
            if pos in positions:
                errors.append(f"PnP {ref} 与 {positions[pos]} 同面 {xy} 坐标重合，请复核")
            positions[pos] = ref
        if ref in plan:
            field_check(plan[ref], ref, "PnP", "Side", layer, errors)
            field_check(plan[ref], ref, "PnP", "Footprint", row["Footprint"], errors)
    compare_sets("PnP", seen, expected(plan, "PnP"), errors)
    print(f"PnP {len(seen)} 个位号")


def main():
    parser = argparse.ArgumentParser(description="以单板单变体逐位号表，检查压缩 HTML、实装 BOM 和贴片坐标")
    parser.add_argument("plan", nargs="?", help="assembly.csv。省略时仅检查 HTML 内部一致性")
    parser.add_argument("--html", required=True, help="InteractiveHtmlBomForAD 导出的 HTML")
    parser.add_argument("--bom", help="同版实装 BOM CSV")
    parser.add_argument("--pnp", help="同版机贴坐标 CSV，单位 mm")
    parser.add_argument("--list", action="store_true", help="列出顶底分组和排除位号")
    args = parser.parse_args()
    errors = []
    try:
        if not args.plan and (args.bom or args.pnp):
            parser.error("核对生产文件需要独立的装配基准表")
        plan = load_plan(args.plan) if args.plan else None
        if plan is None:
            print("仅查 HTML 内部结构，未验证应装范围、料号和变体")
        check_html(read_html(args.html), plan, errors, args.list)
        if args.bom:
            check_bom(args.bom, plan, errors)
        else:
            print("未检查实装 BOM")
        if args.pnp:
            check_pnp(args.pnp, plan, errors)
        else:
            print("未检查 PnP")
    except (OSError, csv.Error, ValueError, RecursionError) as exc:
        print(f"输入错误 | {exc}", file=sys.stderr)
        return 2
    for msg in errors:
        print(f"差异 | {msg}")
    print(f"已查字段差异 {len(errors)} 项。仍需人工核对变体来源、板框、极性、角度和坐标基准。")
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
