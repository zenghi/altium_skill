"""Offline launch preflight for user-designated conventional rectangular SMD pads."""
from collections import Counter, defaultdict
import cmath
import math

from board_data import DBU, ends, segment_gap, xy

TOL = 2 * DBU + 1e-9
MIN_LEAD = 0.20


def arc_contact(arc, local, limit):
    """Return whether a same-layer arc meets the launch axis before the limit."""
    center, radius = local(xy(arc)), arc["Radius_mm"]
    start, stop = arc["Start_deg"], arc["End_deg"]
    for angle in (start, stop):
        v = local(xy(arc) + cmath.rect(radius, math.radians(angle)))
        if -TOL <= v.real <= limit and abs(v.imag) <= TOL:
            return True
    if abs(center.imag) > radius + TOL:
        return False
    offset = math.sqrt(max(0.0, radius * radius - center.imag ** 2))
    sweep = (stop - start) % 360 or 360
    rotation = cmath.phase(local(1) - local(0))
    for dx in (-offset, offset):
        if -TOL <= center.real + dx <= limit:
            angle = math.degrees(math.atan2(-center.imag, dx) - rotation)
            if (angle - start) % 360 <= sweep + 1e-7:
                return True
    return False


def pad_check(pad, tracks, vias, arcs):
    origin = xy(pad)
    # Require a unique track endpoint at the pad center. Mid-span hits need review.
    starts = []
    for track in tracks:
        a, b = ends(track)
        if min(abs(a-origin), abs(b-origin)) <= TOL:
            starts.append((track, b if abs(a-origin) <= TOL else a))
    if not starts:
        return ["未找到居中直出的同网线端，查偏移、未布线、直连铜面或弧形起线"]
    if len(starts) > 1:
        return ["焊盘中心有分叉或重复线，逐支复核"]
    track, end = starts[0]
    if abs(end-origin) <= 4*TOL:
        return ["首段过短，无法可靠判轴"]
    # Dimensions are local pad sizes. XY and rotation already reflect board side.
    theta = math.radians(pad["Rotation_deg"])
    turn = round((cmath.phase(end-origin) - theta) / (math.pi/2))
    axis = cmath.rect(1, theta + turn*math.pi/2)
    depth, face = pad["Width_mm"], pad["Height_mm"]
    if turn % 2:
        depth, face = face, depth

    def local(z):
        return (z-origin) / axis

    issues = []
    if abs(track["Width_mm"]-face) > DBU+1e-9:
        issues.append(f"首宽 {track['Width_mm']:g} mm，应与出线边 {face:g} mm 等宽")
    if abs(local(end).imag) > TOL:
        issues.append("首段偏轴或斜切，检查出线方向")
        return issues
    required = depth / 2 + MIN_LEAD
    limit = required - TOL
    if any(-TOL <= local(xy(v)).real < limit and abs(local(xy(v)).imag) <= TOL for v in vias):
        issues.append("盘内或盘外 0.20 mm 直出完成前有过孔，核换层和孔跨")
    if any(arc_contact(a, local, limit) for a in arcs):
        issues.append("直出区含相接弧线，核弧度和切点")
    intervals = []
    for t in tracks:
        a, b = map(local, ends(t))
        if a.real > b.real:
            a, b = b, a
        if a.real >= limit or b.real < -TOL or segment_gap(0j, complex(limit-TOL), a, b) > TOL:
            continue
        if (a.real < -TOL or abs(a.imag) > TOL or abs(b.imag) > TOL
                or b.real <= a.real + TOL):
            issues.append("直出区有转角、横穿、分叉或碎段，逐段复核")
            continue
        if abs(t["Width_mm"]-face) > DBU+1e-9:
            if t is not track:
                issues.append("盘外直出完成前变宽或缩颈")
            continue
        intervals.append((a.real, b.real))
    extent = 0.0
    for a, b in sorted(intervals):
        if a > extent + TOL:
            break
        if a < extent - TOL:
            issues.append("直出段重叠，查重复线或分叉")
        extent = max(extent, b)
    if extent < limit:
        issues.append(f"居中等宽盘外直段 {max(0, extent-depth/2):.5f} mm，要求至少 0.20 mm")
    return list(dict.fromkeys(issues))


def scan(board, refs):
    """Return (location, review reason) pairs. Never infer which components to inspect."""
    if not isinstance(refs, (list, tuple)) or any(not isinstance(r, str) or not r.strip() for r in refs):
        raise ValueError("首段筛查需要明确的位号列表")
    refs = list(dict.fromkeys(refs))
    if not refs:
        return []
    pads, tracks, vias, arcs = (defaultdict(list) for _ in range(4))
    for p in board["pads"]:
        pads[p["Ref"]].append(p)
    for t in board["tracks"]:
        tracks[t["Net"], t["Layer"]].append(t)
    for v in board["vias"]:
        for layer in {v["FromLayer"], v["ToLayer"]}:
            vias[v["Net"], layer].append(v)
    for a in board["arcs"]:
        arcs[a["Net"], a["Layer"]].append(a)
    issues = []
    for ref in refs:
        if not pads[ref]:
            issues.append((ref, "快照无该位号焊盘"))
        counts = Counter(p["Pad"] for p in pads[ref])
        for p in pads[ref]:
            label = f"{ref}.{p['Pad']}"
            key = p["Net"], p["Layer"]
            if (not p["Pad"] or counts[p["Pad"]] != 1 or not p["Net"] or p["Layer"] not in ("F", "B")
                    or p["Hole_mm"] != 0 or p.get("Shape", "RECT").upper() not in {"RECT", "RECTANGLE"}):
                issues.append((label, "非普通贴片、空网或编号不唯一，按实际焊盘专核"))
                continue
            for reason in pad_check(p, tracks[key], vias[key], arcs[key]):
                issues.append((label, reason))
    return issues
