"""Check one symbol/footprint pair using four independent CSV lists."""

import argparse
import csv
from collections import Counter
from pathlib import Path


def read_rows(path, columns):
    """Keep identifiers as strings, including leading zeroes and ball letters."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = [s.strip() for s in next(reader, [])]
        if not set(columns) <= set(header) or len(header) != len(set(header)):
            raise ValueError(f"{path.name} 需要无重复表头，包含 {','.join(columns)}")
        indices = [header.index(name) for name in columns]
        rows = []
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError(f"{path.name} 第 {reader.line_num} 行列数不符")
            values = tuple(row[i].strip() for i in indices)
            for key, value in zip(columns, values):
                if not value and key != "ExpectedPin":
                    raise ValueError(f"{path.name} 第 {reader.line_num} 行 {key} 为空")
            rows.append(values)
        if not rows:
            raise ValueError(f"{path.name} 无数据行")
        return rows


def check(folder):
    spec = read_rows(folder / "datasheet.csv", ["Pad", "Name", "ExpectedPin"])
    symbol = read_rows(folder / "schlib.csv", ["Pin", "Name"])
    mapping = read_rows(folder / "pinmap.csv", ["Pin", "Pad"])
    pads = read_rows(folder / "pcblib.csv", ["Pad"])

    errors = []
    names = {}
    owners = {}
    counts = Counter()
    for pad, name, pin in spec:
        pin = pin or pad
        if owners.setdefault(pad, pin) != pin:
            errors.append(f"datasheet 同一 Pad {pad} 指向不同 Pin")
        if names.setdefault(pin, name) != name:
            errors.append(f"datasheet 同一 Pin {pin} 对应不同功能")
        counts[pad] += 1

    seen = set()
    for pin, name in symbol:
        if pin in seen:
            errors.append(f"SchLib 重复 Pin {pin}")
        seen.add(pin)
        if pin not in names:
            errors.append(f"SchLib 多出 Pin {pin} ({name})")
        elif names[pin] != name:
            errors.append(f"SchLib Pin {pin} 应为 {names[pin]}，实为 {name}")
    for pin in sorted(names.keys() - seen):
        errors.append(f"SchLib 缺少 Pin {pin} ({names[pin]})")

    expected = {(pin, pad) for pad, pin in owners.items()}
    actual = Counter(mapping)
    for pin, pad in sorted(expected - actual.keys()):
        errors.append(f"Pin Map 缺少 Pin {pin} ({names[pin]}) → Pad {pad}")
    for (pin, pad), count in actual.items():
        if (pin, pad) not in expected:
            errors.append(f"Pin Map 非预期 Pin {pin} → Pad {pad}")
        if count > 1:
            errors.append(f"Pin Map 重复 Pin {pin} → Pad {pad} 共 {count} 次")

    physical = Counter(pad for (pad,) in pads)
    for pad in sorted(counts.keys() | physical.keys()):
        if counts[pad] != physical[pad]:
            errors.append(f"PcbLib Pad {pad} 实体数应为 {counts[pad]}，实为 {physical[pad]}")

    print(f"{folder.name}  符号引脚 {len(symbol)}  映射 {len(mapping)}  实体焊盘 {len(pads)}")
    for error in errors:
        print(f"[差异] {error}")
    if errors:
        return 1
    print("[通过] 四表一致。仍需核对原始资料、焊盘位置、网络与 NC/EP 接法。")
    return 0


def main():
    parser = argparse.ArgumentParser(description="按单个器件与封装组合核对四张 CSV 表")
    parser.add_argument("folder", type=Path, help="四表所在目录，详见 references/pins.md")
    args = parser.parse_args()
    try:
        return check(args.folder)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
