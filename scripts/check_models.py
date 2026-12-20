"""Compare one revision's independent parts list with its 3D register."""
import argparse
import csv
import math
import re
from pathlib import Path

if __package__:
    from .find_rlc import catalog, check_selection
else:
    from find_rlc import catalog, check_selection

KEY = ("Footprint", "LibraryRev", "MPN")
SIZE = ("SizeX_mm", "SizeY_mm", "MinZ_mm", "MaxZ_mm")
FIELDS = KEY + ("BodyKind", "ModelRef", "Source") + SIZE + ("OrientationDatum", "ADCheck", "Evidence")
RLC_FIELDS = KEY + ("Family", "Selection", "ModelID", "ModelRev", "ModelRef", "SizeSource") + SIZE + ("ExceptionEvidence",)
UNKNOWN = {"", "-", "?", "TBD", "TBC", "N/A", "NA", "NONE", "UNKNOWN", "待定", "待核", "待验证"}


def rows(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        header = reader.fieldnames or []
        if len(set(header)) != len(header) or not set(fields) <= set(header):
            raise ValueError(f"{path.name} 表头须无重复且包含 {','.join(fields)}")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{path.name} 第 {reader.line_num} 行列数错误")
            yield reader.line_num, {k: v.strip() for k, v in row.items()}


def check_rlc(rlc, expected, registered, errors, standard=False):
    snapshot = catalog() if standard else None
    required, seen, standards = {}, set(), {}
    for key, items in expected.items():
        for item in items:
            refs = item["Designators"].upper()
            if refs in UNKNOWN:
                errors.append(f"{' / '.join(key)} 缺 Designators，无法确认 RLC 范围")
            for ref in re.split(r"[,;，；\s]+", refs):
                if re.match(r"^[RLC](?:[0-9?]|$)", ref):
                    required.setdefault(key, set()).add(ref[0])
    for line, row in rows(rlc, RLC_FIELDS):
        key = tuple(row[k] for k in KEY)
        label = f"{rlc.name} 第 {line} 行 {' / '.join(key)}"
        model = registered.get(key)

        def issue(message):
            errors.append(f"{label}  {message}")

        if key in seen:
            issue("RLC 重复登记")
        seen.add(key)
        if key not in expected or not model:
            issue("RLC 与清单或模型的封装、版本、料号不符")
            continue
        if row["Family"] not in {"R", "L", "C"} or required.get(key, {row["Family"]}) != {row["Family"]}:
            issue("Family 须为 R、L 或 C，且与常规位号一致")
        selection = row["Selection"]
        if selection == "EXCEPTION":
            if row["ExceptionEvidence"].upper() in UNKNOWN:
                issue("例外须记录偏离原因及替代依据")
            else:
                print(f"[RLC 例外] {label}  {row['ExceptionEvidence']}")
        elif selection not in {"USER_STEP", "USER_PCBLIB"} or row["ExceptionEvidence"]:
            issue("需指定用户标准来源，或明确登记例外")
        if model["BodyKind"] == "BARE" or (selection == "USER_STEP" and model["BodyKind"] != "STEP"):
            issue("模型类型与 RLC 来源不符")
        for field in ("ModelID", "ModelRev", "ModelRef", "SizeSource"):
            if row[field].upper() in UNKNOWN:
                issue(f"缺少 {field}")
        identity = row["ModelID"], row["ModelRev"]
        if "ModelID" in model or "ModelRev" in model:
            match = identity == (model.get("ModelID"), model.get("ModelRev"))
        else:
            match = model["Source"] == " ".join(identity)
        if not match or row["ModelRef"] != model["ModelRef"]:
            issue("ModelID、ModelRev 或 ModelRef 与模型登记不符")
        try:
            dims = tuple(float(row[k]) for k in SIZE)
            if not all(map(math.isfinite, dims)) or dims != tuple(float(model[k]) for k in SIZE):
                raise ValueError
        except ValueError:
            issue("标准包络尺寸缺失或与模型登记不符")
            continue
        if snapshot and selection != "EXCEPTION":
            check_selection(snapshot, row, model, dims, issue)
        signature = row["ModelRef"], dims
        if standards.setdefault(identity, signature) != signature:
            issue("同一模型 ID 和版本指向不同模型或尺寸")
    for key in sorted(required.keys() - seen):
        errors.append(f"缺少 RLC 标准登记 {' / '.join(key)}")
    print(f"RLC 常规位号涉及 {len(required)} 种，含显式登记共 {len(seen)} 种")


def check(parts, models, rlc=None, standard=False):
    if standard and not rlc:
        raise ValueError("--standard 需要指定 --rlc 登记表")
    errors = []
    expected, seen = {}, {}
    for line, row in rows(parts, KEY + ("Designators",) if rlc else KEY):
        key = tuple(row[k] for k in KEY)
        if any(v.upper() in UNKNOWN for v in key):
            errors.append(f"{parts.name} 第 {line} 行缺封装、库版本或明确 MPN")
        expected.setdefault(key, []).append(row)
    if not expected:
        raise ValueError("独立器件清单为空")
    for line, row in rows(models, FIELDS):
        key = tuple(row[k] for k in KEY)
        label = f"{models.name} 第 {line} 行 {' / '.join(key)}"

        def issue(message):
            errors.append(f"{label}  {message}")

        if key in seen:
            issue("重复登记")
        seen[key] = row
        if key not in expected:
            issue("清单无对应记录，请核对封装、库版本及 MPN")
        if row["ADCheck"] != "1":
            issue({"0": "AD 复核失败", "?": "AD 未验证"}.get(row["ADCheck"], "ADCheck 须为 1、0 或 ?"))
        for field in ("Source", "Evidence"):
            if row[field].upper() in UNKNOWN:
                issue(f"缺少 {field}")
        items = expected.get(key, [])
        if row["BodyKind"] == "BARE":
            if row["MPN"] != "NO_PART":
                issue("有实物料号，不得用 BARE 豁免")
            if any(row[k] for k in ("ModelRef",) + SIZE) or any(
                item.get(k) for item in items for k in ("Manufacturer", "BodyMaxZ_mm", "STEPSourceRev")
            ):
                issue("BARE 与实物、模型或尺寸记录冲突")
            continue
        if row["BodyKind"] not in {"STEP", "BODY"} or row["MPN"] == "NO_PART":
            issue("实物须选 STEP 或 BODY 并提供实际料号，无实物才用 NO_PART 和 BARE")
        for field in ("ModelRef", "OrientationDatum"):
            if row[field].upper() in UNKNOWN:
                issue(f"缺少 {field}")
        try:
            x, y, low, high = (float(row[k]) for k in SIZE)
            if not all(map(math.isfinite, (x, y, low, high))) or min(x, y) <= 0 or high <= low:
                raise ValueError
        except ValueError:
            issue("需有限尺寸，X/Y 为正且 MaxZ_mm > MinZ_mm")
            continue
        for item in items:
            if item.get("BodyMaxZ_mm"):
                try:
                    required = float(item["BodyMaxZ_mm"])
                    if not math.isfinite(required):
                        raise ValueError
                except ValueError:
                    issue("清单 BodyMaxZ_mm 无效")
                    continue
                if high < required:
                    issue(f"MaxZ_mm 未覆盖清单高度 {required:g} mm")
    for key in sorted(expected.keys() - seen.keys()):
        errors.append(f"缺少登记 {' / '.join(key)}")
    if rlc:
        check_rlc(rlc, expected, seen, errors, standard)
    print(f"清单 {len(expected)} 种，登记 {len(seen)} 种，问题 {len(errors)} 项")
    for msg in errors:
        print(f"[复核] {msg}")
    if not errors:
        print("[通过] 3D 登记覆盖清单。模型实体、证据及装配干涉须另查。")
    return int(bool(errors))


def main():
    parser = argparse.ArgumentParser(description="按封装、库版本和 MPN 对照 3D 登记")
    parser.add_argument("parts", type=Path)
    parser.add_argument("models", type=Path)
    parser.add_argument("--rlc", type=Path, help="额外核对用户 R/L/C 标准模型登记")
    parser.add_argument("--standard", action="store_true", help="用三套指定 PcbLib 的固定版本核对 --rlc")
    args = parser.parse_args()
    try:
        return check(args.parts, args.models, args.rlc, args.standard)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
