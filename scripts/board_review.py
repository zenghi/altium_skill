"""Independent reference checks for physical pad orientation, nets and via sizing."""
from collections import defaultdict
import math
from board_data import DBU, fmt, pt, xy, number, cross, evidence


def orient(board, goals):
    groups, refs = defaultdict(list), {c["Ref"]:c for c in board["components"]}
    for p in board["pads"]:
        groups[(p["Ref"],p["Pad"])].append(p)
    seen = set()
    for g in goals:
        ref = g["ref"]
        if ref in seen or not evidence(g["evidence"]) or g["side"] not in ("F","B"):
            raise ValueError("重复方向目标或缺少依据、板面")
        seen.add(ref)
        tol = number(g["tolerance_mm"])
        pins = g["pins"]
        if tol < 0 or len(pins) < 2:
            raise ValueError("至少给出两个独立的手册基准和非负坐标容差")
        if ref not in refs:
            yield ref, "缺少元件"
            continue
        c = refs[ref]
        if c["Side"] != g["side"] or c["Footprint"] != g["footprint"]:
            yield ref, "板面或封装不符"
        if abs((c["Rotation_deg"] - number(g["angle_deg"]) + 180) % 360 - 180) > 1e-4:
            yield ref, "器件零度或旋转与目标不符"
        pairs = []
        for name, target in pins.items():
            hits = groups[(ref,name)]
            label = ref + "." + name
            if len(hits) != 1:
                yield label, "焊盘缺失或同号实体需分别核对"
                continue
            p = hits[0]
            if p["Layer"] not in (g["side"], "M"):
                yield label, "焊盘面不符"
            if not target["net"] or target["net"] != p["Net"]:
                yield label, f"实际网 {p['Net']} 与预期 {target['net']} 不一致"
            expect = pt(target["delta"])
            actual = xy(p) - xy(c)
            pairs.append((expect,actual))
            if abs(expect - actual) > tol + 1e-8:
                yield label, f"相对原点应为 {fmt(expect)}，实际 {fmt(actual)} mm"
        if len(pairs) < 2:
            continue
        for feature in g.get("marks", []):
            expect, actual = pt(feature["expected"]), pt(feature["actual"])
            if not evidence(feature.get("source")) or abs(actual-expect) > tol + 1e-8:
                yield ref, f"{feature['kind']} 基准缺证据或位置错误"
            else:
                pairs.append((expect,actual))
        expected, actual = zip(*pairs)
        a,b = expected[:2]
        if abs(a-b) <= 2*tol or abs(actual[1]-actual[0]) < 1e-8:
            yield ref, "首两点基线过短或重合"
            continue
        if not any(abs(cross(a,b,z)) > 2*tol*abs(b-a) for z in expected[2:]):
            yield ref, "共线基准仅可查两端方向，请另核非对称标记及实体朝向"
        elif any(cross(a,b,z)*cross(actual[0],actual[1],w) < 0
                 for z,w in pairs[2:] if abs(cross(a,b,z)) > 2*tol*abs(b-a)):
            yield ref, "三点绕向反转，疑似镜像"
        angle = math.degrees(math.atan2(((actual[1]-actual[0])/(b-a)).imag,
                                        ((actual[1]-actual[0])/(b-a)).real))
        if abs((actual[1]-actual[0])-(b-a)) > 2*tol + 1e-8:
            yield ref, f"首两脚方向偏差约 {angle:.1f}°，查反接或旋转"


def inspect_board(board, goals):
    issues = list(orient(board, goals.get("orientation", [])))
    for v in board["vias"]:
        if set([v["FromLayer"],v["ToLayer"]]) != {"F","B"}:
            issues.append(("Via "+v["Id"],"非常规孔跨，核工艺与报价"))
            continue
        hole,d = v["Hole_mm"],v["Diameter_mm"]
        if hole < .3-DBU or d < .5-DBU or d-hole < .2-2*DBU:
            issues.append(("Via "+v["Id"],f"{v['Net']} {fmt(xy(v))} 孔/盘 {hole:g}/{d:g} mm，检查孔环及下限"))
    for t in board["tracks"]:
        if t["Net"] and t["Layer"] in ("F","B") and t["Width_mm"] < .15-DBU:
            issues.append(("Track "+t["Id"],f"{t['Net']} 宽 {t['Width_mm']:g} mm，核特殊规则或低于常规下限"))
    return issues
