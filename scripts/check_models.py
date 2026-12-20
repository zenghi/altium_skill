"""Compare one revision's independent parts list with its 3D register."""
import argparse
import csv
import math
from pathlib import Path

KEY = ("Footprint", "LibraryRev", "MPN")
SIZE = ("SizeX_mm", "SizeY_mm", "MinZ_mm", "MaxZ_mm")
FIELDS = KEY + ("BodyKind", "ModelRef", "Source") + SIZE + ("OrientationDatum", "ADCheck", "Evidence")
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


def check(parts, models):
    errors = []
    expected, seen = {}, set()
    for line, row in rows(parts, KEY):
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
        seen.add(key)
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
    for key in sorted(expected.keys() - seen):
        errors.append(f"缺少登记 {' / '.join(key)}")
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
    args = parser.parse_args()
    try:
        return check(args.parts, args.models)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
