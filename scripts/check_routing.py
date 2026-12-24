"""Read-only screen for pad launches and ordered track centerlines. Python 3.9+."""
import argparse
import csv
import math
from pathlib import Path

PADS = ("Frame Route Net Pad Layer Kind X_mm Y_mm Exit_deg Depth_mm Face_mm "
        "Lead_mm Tol_mm EndX_mm EndY_mm EndLayer Source").split()
TRACKS = "Frame Route Net Seq Layer X1_mm Y1_mm X2_mm Y2_mm Width_mm".split()
EPS = 1e-9  # Numerical noise in mm or direction calculations, not a design rule.


def heading(delta, angle, tolerance):
    """Snap to the nearest pad-relative 45° heading only within coordinate error."""
    length = abs(delta)
    unit = delta / length
    step = math.pi / 4
    nearest = angle + step * round((math.atan2(delta.imag, delta.real) - angle) / step)
    axis = complex(math.cos(nearest), math.sin(nearest))
    lateral = abs((delta / axis).imag)
    # If the tolerance already covers the 22.5° sector boundary, a tiny jog
    # could pass as straight. Only trust an exact direction in that case.
    if lateral <= tolerance and (length * math.sin(step/2) > tolerance or abs(unit - axis) <= EPS):
        return axis, True
    return unit, False


def rows(path, fields):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        data = csv.DictReader(stream, strict=True)
        if sorted(data.fieldnames or []) != sorted(fields):
            raise ValueError(f"{path} 表头与模板不符")
        for row in data:
            if None in row or any(not v or not v.strip() for v in row.values()):
                raise ValueError(f"{path} 第 {data.line_num} 行列数不符或有空项")
            row = {k: v.strip() for k, v in row.items()}
            for k in fields:
                if k.endswith(("_mm", "_deg")):
                    value = float(row[k])
                    if not math.isfinite(value) or abs(value) > 1e6:
                        raise ValueError(f"{row['Route']} 的 {k} 超出数值范围")
                    row[k] = value
            yield row


def screen(pad, tracks):
    name = pad["Route"]
    depth, face, lead, tol = (pad[k + "_mm"] for k in ("Depth", "Face", "Lead", "Tol"))
    if min(depth, face, lead) <= 0 or not 0 <= tol < min(depth/2, face/2, lead):
        raise ValueError(f"{name} 核查焊盘尺寸、有效盘外直段和坐标容差")
    if pad["Kind"] not in ("POWER", "SIGNAL", "CHIP"):
        raise ValueError(f"{name} Kind 需填 CHIP、POWER 或 SIGNAL")
    angle = math.radians(pad["Exit_deg"] % 360)
    axis = complex(math.cos(angle), math.sin(angle))
    center = complex(pad["X_mm"], pad["Y_mm"])
    end = complex(pad["EndX_mm"], pad["EndY_mm"])
    required = depth/2 + lead
    tolerance = tol + EPS
    first_width = tracks[0]["Width_mm"]
    min_width, min_seq = first_width, 1
    old_layer, old_dir, tail = pad["Layer"], None, None
    prefix = True
    straight = length = 0.0
    turns = changes = 0
    issues = []
    octilinear = True
    for i, t in enumerate(tracks, 1):
        a = complex(t["X1_mm"], t["Y1_mm"])
        b = complex(t["X2_mm"], t["Y2_mm"])
        delta = b - a
        if (t["Seq"] != str(i) or t["Net"] != pad["Net"] or abs(delta) <= EPS
                or t["Width_mm"] <= 0 or (tail is not None and abs(a-tail) > EPS)):
            raise ValueError(f"{name} 第 {i} 段核查顺序、网络、线宽、零长度或端点连续性")
        if t["Width_mm"] < min_width:
            min_width, min_seq = t["Width_mm"], i
        if i == 1:
            if t["Layer"] != pad["Layer"]:
                raise ValueError(f"{name} 首层与焊盘层不符")
            offset = ((a-center)/axis).imag
            if abs(offset) < EPS:
                offset = 0.0
            if abs(offset) > tolerance:
                issues.append("起线偏心")
            elif abs(a-center) > tolerance:
                issues.append("未从焊盘中心起线")
            if pad["Kind"] == "CHIP":
                if abs(first_width-face) > EPS:
                    issues.append("芯片首段未等宽，核对特殊扇出依据")
                if lead < 0.20 - EPS:
                    issues.append("芯片盘外目标小于常规 0.20 mm")
            if pad["Kind"] == "POWER" and abs(first_width-face) > EPS:
                issues.append("电源首段未等宽，核载流或记录例外")
        changed = t["Layer"] != old_layer
        changes += int(changed)
        direction, aligned = heading(delta, angle, tolerance)
        octilinear = octilinear and aligned
        if old_dir is not None and abs(direction-old_dir) > EPS:
            turns += 1
            if not changed and (direction/old_dir).real < math.cos(math.pi/4)-EPS:
                issues.append(f"第 {i} 段大角度转向或折返")
        local = (b-center)/axis
        if prefix:
            if (changed or not aligned or abs(t["Width_mm"]-first_width) > EPS
                    or abs(direction-axis) > EPS or abs(local.imag) > tolerance):
                prefix = False
            else:
                straight = local.real
        length += abs(delta)
        tail, old_layer, old_dir = b, t["Layer"], direction

    if abs(tail-end) > tolerance or old_layer != pad["EndLayer"]:
        issues.append("目标端点或终层不符")
    if pad["Kind"] == "POWER" and first_width - min_width > EPS:
        issues.append(f"电源第 {min_seq} 段比首段窄，核缩颈、压降与温升")
    if straight + tolerance < required:
        issues.append("未沿中心轴保持首宽直出至要求位置")
    if changes > int(pad["Layer"] != pad["EndLayer"]):
        issues.append("检查额外换层")
    # In pad coordinates, the mandatory lead ends at (required, 0).
    # The remaining unobstructed octilinear bound ignores all obstacles.
    vec = (end-center)/axis - required
    small, large = sorted((abs(vec.real), abs(vec.imag)))
    bound = required + large + (math.sqrt(2)-1)*small
    forward = vec.real > tolerance
    if not octilinear:
        issues.append("存在相对出线轴非 45° 倍数的线段")
    elif forward:
        # Sideways and rearward targets can require extra turns and length
        # simply to comply with the maximum 45° turn constraint.
        if length > bound + tolerance:
            issues.append("可能绕行，核查避障与电气约束")
        simple_turns = 1 if vec.real + tolerance >= abs(vec.imag) else 2
        if turns > simple_turns:
            issues.append("复核多余拐点")
    return dict(offset=offset, lead=max(0.0, straight-depth/2), width=first_width,
                min_width=min_width, min_seq=min_seq, forward=forward,
                length=length, bound=bound if octilinear else None,
                changes=changes, turns=turns, issues=issues)


def analyze(pads_path, tracks_path):
    pads, groups = {}, {}
    frame = None
    for row in rows(pads_path, PADS):
        frame = frame or row["Frame"]
        key = row["Route"]
        if row["Frame"] != frame or key in pads:
            raise ValueError("坐标基准混用或路径编号重复")
        pads[key], groups[key] = row, []
    if not pads:
        raise ValueError("无焊盘目标")
    for row in rows(tracks_path, TRACKS):
        if row["Frame"] != frame or row["Route"] not in groups:
            raise ValueError("坐标基准不符或出现未登记的路径")
        groups[row["Route"]].append(row)
    missing = [k for k, v in groups.items() if not v]
    if missing:
        raise ValueError(f"缺少走线 {missing}")
    return [(pads[k], screen(pads[k], v)) for k, v in groups.items()]


def main():
    parser = argparse.ArgumentParser(description="预筛芯片焊盘出线、折角与路径长度")
    parser.add_argument("pads", type=Path)
    parser.add_argument("tracks", type=Path)
    args = parser.parse_args()
    try:
        results = analyze(args.pads, args.tracks)
    except (OSError, csv.Error, ValueError) as error:
        parser.error(str(error))
    count = 0
    for pad, s in results:
        count += int(bool(s["issues"]))
        bound = "无适用基准" if s["bound"] is None else f"空板参考 {s['bound']:.4f} mm"
        if s["bound"] is not None and not s["forward"]:
            bound += "（侧向或后方，仅展示下界）"
        print(f"{pad['Route']} {pad['Pad']} {pad['Net']} | 起点横偏 {s['offset']:.6f} mm | "
              f"有效盘外直段 {s['lead']:.4f} mm | 首宽 {s['width']:.4f} mm | "
              f"最窄 {s['min_width']:.6f} mm（第 {s['min_seq']} 段） | "
              f"平面长 {s['length']:.4f} mm | {bound} | 转向 {s['turns']} 换层 {s['changes']}")
        print("  " + ("、".join(s["issues"]) or "所列几何项未见差异"))
    print(f"{len(results)} 条路径，{count} 条待复核。未检查障碍物、实铜、过孔连通或回流。")
    return int(count > 0)


if __name__ == "__main__":
    raise SystemExit(main())
