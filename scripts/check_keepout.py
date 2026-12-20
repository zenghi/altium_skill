"""Pre-screen listed axis-aligned keepouts and objects. Python 3.9+, stdlib only."""

import argparse
import csv
import re
import sys
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path


COPPER = {"FILL", "TRACK", "VIA", "PAD"}
BODIES = {"COMPONENT", "CASE", "SCREW", "BATTERY", "CABLE", "METAL"}
BOUNDS = "XMin XMax YMin YMax ZMin ZMax"
COLUMNS = {
    "setup": "Board Rev Variant Units XYDatum ZDatum LayerCount Layers Source",
    "keepouts": f"Zone Mode Layers Forbid {BOUNDS} Source",
    "objects": f"Object Kind Layers {BOUNDS} Source",
    "coverage": "Layer Kind Count Source",
    "exceptions": "Zone Object Layer Reason Source",
}


@dataclass(frozen=True)
class Envelope:
    name: str
    targets: frozenset  # (layer, object kind) pairs
    bounds: tuple       # closed intervals in X, Y, and optionally Z


def read_table(folder, name):
    path = folder / (name + ".csv")
    fields = COLUMNS[name].split()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = [s.strip() for s in next(reader, [])]
        if sorted(header) != sorted(fields):
            raise ValueError(f"{path.name} 表头应为 {','.join(fields)}，不可缺列、重复或增列")
        result = []
        for record in reader:
            if not record:
                continue
            where = f"{path.name} 第 {reader.line_num} 行"
            if len(record) != len(header):
                raise ValueError(f"{where} 列数错误")
            row = dict(zip(header, (s.strip() for s in record)))
            for key, value in row.items():
                if (value == "-" and key in ("ZMin", "ZMax")):
                    continue
                if value.upper() in {"", "-", "?", "TBD", "N/A", "UNKNOWN", "待定", "待核", "未知"}:
                    raise ValueError(f"{where} {key} 为空或未确认")
            result.append(row)
    if not result and name != "exceptions":
        raise ValueError(f"{path.name} 无数据行")
    return result


def tokens(raw, where):
    parts = [part.strip() for part in raw.split("|")]
    if any(not p or "*" in p or "?" in p for p in parts):
        raise ValueError(f"{where} 有空项或通配符")
    if len(set(p.casefold() for p in parts)) != len(parts):
        raise ValueError(f"{where} 有重复项")
    return parts


def setup(folder):
    rows = read_table(folder, "setup")
    if len(rows) != 1 or rows[0]["Units"] != "mm":
        raise ValueError("setup.csv 须仅有一条记录且 Units 为 mm")
    row = rows[0]
    layers = tokens(row["Layers"], "setup.csv Layers")
    if row["LayerCount"] != str(len(layers)):
        raise ValueError("setup.csv 铜层数量与有序层名表不符")
    if any(x.upper() in {"BOARD", "SPACE", "ALL", "TBD", "UNKNOWN", "N/A", "-", "未知", "待定"}
           for x in layers):
        raise ValueError("铜层名包含保留字或未定层")
    return row, layers


def targets(row, layers, is_zone, name):
    """Expand rule selectors. An object must explicitly name all layers it occupies."""
    selected = tokens(row["Layers"], name + " Layers")
    layer_set = set(selected)
    if is_zone and "BOARD" in layer_set:
        if layer_set - {"BOARD", "SPACE"}:
            raise ValueError(f"{name} BOARD 不可重复列出个别铜层")
        layer_set.remove("BOARD")
        layer_set.update(layers)
    unknown = layer_set - set(layers) - {"SPACE"}
    if unknown:
        raise ValueError(f"{name} 未知或非法层 {sorted(unknown)}")

    kinds = set()
    if is_zone:
        for item in tokens(row["Forbid"], name + " Forbid"):
            expanded = {"COPPER": COPPER, "BODY": BODIES}.get(item, {item})
            if kinds & expanded:
                raise ValueError(f"{name} 重复选择类别 {item}")
            kinds.update(expanded)
    else:
        kinds.add(row["Kind"])
    unknown = kinds - COPPER - BODIES
    if unknown:
        raise ValueError(f"{name} 未知类别 {sorted(unknown)}")
    if bool(kinds & BODIES) != ("SPACE" in layer_set) or bool(kinds & COPPER) != bool(layer_set - {"SPACE"}):
        raise ValueError(f"{name} 层与类别不对应，铜对象使用实际铜层，实体使用 SPACE")

    if not is_zone and kinds & COPPER:
        kind = row["Kind"]
        start = layers.index(selected[0])
        if selected != layers[start:start+len(selected)]:
            raise ValueError(f"{name} 必须从顶到底列出连续的占用铜层")
        if kind in {"TRACK", "FILL"} and len(selected) != 1:
            raise ValueError(f"{name} 每层走线或铺铜须独立列出")
        if kind == "VIA" and len(selected) < 2:
            raise ValueError(f"{name} 过孔至少跨两层")
    return frozenset((layer, kind) for layer in layer_set for kind in kinds
                     if (layer == "SPACE") == (kind in BODIES))


def envelopes(folder, layers, is_zone):
    name_key = "Zone" if is_zone else "Object"
    result = []
    seen = set()
    for row in read_table(folder, "keepouts" if is_zone else "objects"):
        name = row[name_key]
        if name.casefold() in seen or re.search(r"[|*?]", name):
            raise ValueError(f"{name_key} 名称重复或含通配符 {name}")
        seen.add(name.casefold())
        scope = targets(row, layers, is_zone, name)
        flat = row["ZMin"] == row["ZMax"] == "-"
        if is_zone and row["Mode"] != ("XY" if flat else "XYZ"):
            raise ValueError(f"{name} XY 须写 -,-，XYZ 须写两个 Z 界限")
        if not is_zone and row["Kind"] in BODIES and flat:
            raise ValueError(f"{name} 实体缺少 Z 范围")
        intervals = []
        for axis in ("XY" if flat else "XYZ"):
            pair = [row[axis + suffix] for suffix in ("Min", "Max")]
            if not all(re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", v) for v in pair):
                raise ValueError(f"{name} 的 {axis} 界限须为十进制 mm 数值")
            lo, hi = map(Decimal, pair)
            if lo >= hi:
                raise ValueError(f"{name} 的 {axis} 须满足 Min < Max")
            intervals.append((lo, hi))
        result.append(Envelope(name, scope, tuple(intervals)))
    return result


def coverage(folder, zones, objects):
    """A verified zero needs an explicit inventory count too."""
    required = set().union(*(zone.targets for zone in zones))
    actual = Counter(pair for obj in objects for pair in obj.targets)
    declared = {}
    for row in read_table(folder, "coverage"):
        key = (row["Layer"], row["Kind"])
        if key in declared or key not in required | actual.keys():
            raise ValueError(f"coverage.csv 重复或范围外的层与类别 {key}")
        if not re.fullmatch("[0-9]+", row["Count"]):
            raise ValueError(f"coverage.csv {key} 数量必须是非负整数")
        declared[key] = int(row["Count"])
    missing = (required | actual.keys()) - declared.keys()
    if missing:
        raise ValueError(f"coverage.csv 缺少 {sorted(missing)}，确无对象也须据实填 0")
    for key, count in declared.items():
        if actual[key] != count:
            raise ValueError(f"{key} 独立清点 {count}，对象表 {actual[key]}")
    if not required.intersection(actual):
        raise ValueError("禁区覆盖范围内没有任何同层同类对象，无法执行预筛")


def check(folder):
    info, layers = setup(folder)
    zones = envelopes(folder, layers, True)
    objects = envelopes(folder, layers, False)
    coverage(folder, zones, objects)
    allowed = {}
    for row in read_table(folder, "exceptions"):
        key = (row["Zone"], row["Object"], row["Layer"])
        if key in allowed:
            raise ValueError(f"重复特许 {key}")
        allowed[key] = row

    hits = {}
    for zone in zones:
        for obj in objects:
            common = zone.targets & obj.targets
            if not common:
                continue
            if len(zone.bounds) > len(obj.bounds):
                raise ValueError(f"{zone.name} 要核 XYZ，{obj.name} 缺少 Z 范围")
            # Closed intervals: even contact on a single edge requires review.
            overlap = [(max(a, c), min(b, d)) for (a, b), (c, d) in zip(zone.bounds, obj.bounds)]
            if any(lo > hi for lo, hi in overlap):
                continue
            bounds = " ".join(f"{axis}[{lo},{hi}]" for axis, (lo, hi) in zip("XYZ", overlap))
            for layer, kind in sorted(common):
                hits[zone.name, obj.name, layer] = (kind, bounds)
    stale = allowed.keys() - hits.keys()
    if stale:
        raise ValueError(f"特许未对应实际命中，检查对象、层、范围或过期记录 {sorted(stale)}")

    print(f"{info['Board']} / {info['Rev']} / {info['Variant']} | mm | {' > '.join(layers)}")
    print(f"XY 基准 {info['XYDatum']} | Z 基准 {info['ZDatum']} | 依据 {info['Source']}")
    for key, (kind, bounds) in hits.items():
        zone, obj, layer = key
        desc = f"{zone} × {obj} ({kind}, {layer}) {bounds} mm"
        if key in allowed:
            row = allowed[key]
            print(f"[特许] {desc} | {row['Reason']} | {row['Source']}")
        else:
            print(f"[冲突] {desc}")
    conflicts = len(hits) - len(allowed)
    status = "需复核" if conflicts else "预筛通过"
    print(f"[{status}] 禁区 {len(zones)}，对象 {len(objects)}，按层特许 {len(allowed)}，按层冲突 {conflicts}。"
          "仅核表内矩形包络，仍需核实际层覆盖、AD 几何、3D 和射频性能。")
    return int(bool(conflicts))


def main(argv=None):
    parser = argparse.ArgumentParser(description="按层预筛天线净空和结构禁区，见 references/keepout.md")
    parser.add_argument("folder", type=Path, help="含 setup、keepouts、objects、coverage、exceptions 五张 CSV 的目录")
    args = parser.parse_args(argv)
    try:
        return check(args.folder)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"[输入无效] {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
