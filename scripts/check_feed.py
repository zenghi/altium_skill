"""单层、单端、无有意分支的 RF 匹配段中心线预筛。仅依赖标准库。"""

import argparse
import csv
import math
import re
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path


def table(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        if next(reader, None) != fields.split():
            raise ValueError(f"{path} 表头不符")
        for row in reader:
            if len(row) != len(fields.split()) or not all(x.strip() for x in row):
                raise ValueError(f"{path} 第 {reader.line_num} 行缺项或多列")
            yield [x.strip() for x in row]


def coord(s):
    # 整数几何，不将两条相距很小的平行线吸附到一起。
    if not re.fullmatch(r"-?[0-9]{1,8}(?:\.[0-9]{1,9})?", s):
        raise ValueError(f"坐标 {s!r} 应为十进制 mm，最多九位小数")
    a, _, b = s.lstrip("-").partition(".")
    return (-1 if s.startswith("-") else 1) * int(a + b.ljust(9, "0"))


def cross(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def on(a, b, p):
    return cross(a, b, p) == 0 and all(min(x, y) <= z <= max(x, y)
                                       for x, y, z in zip(a, b, p))


def analyze(points, tracks):
    roles = defaultdict(list)
    for role, ref, point in points:
        roles[role].append((ref, point))
    if len(roles["START"]) != 1 or len(roles["END"]) != 1:
        raise ValueError("每个网络须各有一个 START 与 END")
    start, end = roles["START"][0][1], roles["END"][0][1]
    if len(set(p for _, _, p in points)) != len(points):
        raise ValueError("检查点坐标重合，请检查输入")
    issues = []
    if roles["VIA"]:
        issues.append("存在信号过孔")
    graph = defaultdict(set)
    for a, b in tracks:
        if a == b:
            raise ValueError("零长度线段")
        graph[a].add(b)
        graph[b].add(a)
    for (i, (a, b)), (j, (c, d)) in combinations(enumerate(tracks, 1), 2):
        # 两线共享端点可直通或转弯，但不能回折重叠。
        if {a, b} == {c, d}:
            issues.append(f"段 {i}/{j} 重复")
        elif any(on(x, y, p) and p not in (x, y) for x, y, p in
                 ((a, b, c), (a, b, d), (c, d, a), (c, d, b))):
            issues.append(f"段 {i}/{j} 有 T 接或重叠")
        elif cross(a, b, c)*cross(a, b, d) < 0 and cross(c, d, a)*cross(c, d, b) < 0:
            issues.append(f"段 {i}/{j} 十字相交")
    for p in {start, end} | set(graph):
        degree = len(graph.get(p, ()))
        if degree != (1 if p in (start, end) else 2):
            issues.append(f"({p[0]/1e9:g},{p[1]/1e9:g}) 连接度 {degree}，检查支线或断点")
    visited, todo = set(), [start]
    while todo:
        p = todo.pop()
        if p not in visited:
            visited.add(p)
            todo.extend(graph.get(p, ()))
    if end not in visited or set(graph) - visited:
        issues.append("端口不通或另有孤段")
    for ref, p in roles["SHUNT"]:
        if not any(on(x, y, p) for x, y in tracks):
            issues.append(f"{ref} 信号焊盘中心未落在走线上")
    return issues


def check(points_file, tracks_file):
    points, tracks, layers = defaultdict(list), defaultdict(list), defaultdict(set)
    frames, seen = set(), set()
    for frame, net, layer, role, ref, x, y in table(points_file, "Frame Net Layer Role Ref X_mm Y_mm"):
        if ref in seen or role not in {"START", "END", "SHUNT", "VIA"}:
            raise ValueError(f"重复检查点或未知角色 {ref} {role}")
        seen.add(ref)
        frames.add(frame)
        layers[net].add(layer)
        points[net].append((role, ref, (coord(x), coord(y))))
    for frame, net, layer, x, y, u, v in table(tracks_file, "Frame Net Layer X1_mm Y1_mm X2_mm Y2_mm"):
        frames.add(frame)
        layers[net].add(layer)
        tracks[net].append(((coord(x), coord(y)), (coord(u), coord(v))))
    if len(frames) != 1 or not points or set(points) != set(tracks):
        raise ValueError("两表需使用同一基准、相同的非空网络集合")
    failed = False
    for net, entries in points.items():
        issues = analyze(entries, tracks[net])
        if len(layers[net]) != 1:
            issues.append("存在换层或面别冲突")
        length = sum(math.dist(a, b) for a, b in tracks[net]) / 1e9
        print(f"{net} 线段 {len(tracks[net])}，全部线长 {length:.6f} mm")
        for msg in issues:
            print(f"[复核] {net} {msg}")
        failed |= bool(issues)
    print("仅检查所列中心线和检查点。仍需核实完整铜、接地、阻抗与实测。")
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("points", type=Path)
    parser.add_argument("tracks", type=Path)
    args = parser.parse_args()
    try:
        return check(args.points, args.tracks)
    except (ValueError, OSError, csv.Error) as e:
        print(f"[输入无效] {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
