"""Inspect passive one-port Touchstone v1 sweeps without interpolation."""

import argparse
import cmath
import json
import math
import re
from decimal import Decimal
from pathlib import Path


UNIT_POWER = {"HZ": -6, "KHZ": -3, "MHZ": 0, "GHZ": 3}  # convert to MHz
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def number(text):
    if not NUMBER.fullmatch(text):
        raise ValueError(f"需要有限数值，收到 {text!r}")
    try:
        value = Decimal(text)
    except ArithmeticError as error:
        raise ValueError("数值超出可表示范围") from error
    if not math.isfinite(float(value)) or (value and not float(value)):
        raise ValueError("数值超出浮点范围")
    return value


def options(line):
    tokens = line[1:].upper().split()
    units = set(tokens) & UNIT_POWER.keys()
    formats = set(tokens) & {"MA", "DB", "RI"}
    if (len(tokens) != 5 or len(units) != 1 or len(formats) != 1
            or "S" not in tokens or "R" not in tokens[:-1]):
        raise ValueError("请显式给出单位、S、格式、R 和阻抗，例如 # MHz S DB R 50")
    z0 = float(number(tokens[tokens.index("R") + 1]))
    if z0 <= 0:
        raise ValueError("端口参考阻抗必须为正实数")
    return units.pop(), formats.pop(), z0


def point(freq, a, b, fmt, z0):
    if fmt == "RI":
        gamma = complex(a, b)
        mag = abs(gamma)
    else:
        mag = 10 ** (a / 20) if fmt == "DB" else a
        if mag < 0 or (fmt == "DB" and (mag == 0 or (mag == 1 and a != 0))):
            raise ValueError("幅值为负或 dB 换算超出精度")
        # Preserve exact open and short circuits even at whole rotations.
        angle = math.remainder(b, 360)
        gamma = (mag * (1j ** int(angle / 90)) if angle % 90 == 0
                 else cmath.rect(mag, math.radians(angle)))
    db = a if fmt == "DB" else 20 * math.log10(mag) if mag else -math.inf
    vswr = None if mag > 1 else math.inf if mag == 1 else (1 + mag) / (1 - mag)
    if gamma == 1:
        resistance, reactance = math.inf, None
    else:
        impedance = z0 * ((1 + gamma) / (1 - gamma))
        resistance, reactance = impedance.real, impedance.imag
        if not (math.isfinite(resistance) and math.isfinite(reactance)):
            raise ValueError("阻抗换算超出精度")
    return dict(mhz=freq, s11_db=db, return_loss_db=-db, vswr=vswr,
                r_ohm=resistance, x_ohm=reactance, active_or_error=mag > 1)


def read_s1p(path):
    if path.suffix.lower() != ".s1p":
        raise ValueError("仅支持 Touchstone v1 单端口 .s1p 文件")
    points = []
    header = None
    with path.open(encoding="utf-8-sig") as stream:
        for index, raw in enumerate(stream, 1):
            line = raw.partition("!")[0].strip()
            if not line:
                continue
            try:
                if line.startswith("#"):
                    if header:
                        raise ValueError("重复选项行，须提供单次扫频")
                    header = options(line)
                    unit, fmt, z0 = header
                    continue
                if line.startswith("[") or not header:
                    raise ValueError("只接受以 # 选项行开头的 v1 单端口数据")
                tokens = line.split()
                if len(tokens) != 3:
                    raise ValueError("每行应为频率及两个 S11 数据值")
                freq = number(tokens[0]).scaleb(UNIT_POWER[unit])
                if freq < 0 or not math.isfinite(float(freq)) or (freq and not float(freq)):
                    raise ValueError("频率为负或超出浮点范围")
                if points and freq <= points[-1]["mhz"]:
                    raise ValueError("频率必须严格递增，禁止重复、倒序或拼接扫频")
                a, b = (float(number(value)) for value in tokens[1:])
                points.append(point(freq, a, b, fmt, z0))
            except (ValueError, ArithmeticError) as error:
                raise ValueError(f"第 {index} 行 {error}") from error
    if not points:
        raise ValueError("缺少 S11 采样数据")
    return unit, fmt, z0, points


def analyze(path, band_mhz, limit_db, max_step_mhz, include_all=False):
    if band_mhz and not 0 <= band_mhz[0] < band_mhz[1]:
        raise ValueError("频段需满足 0 ≤ 下限 < 上限")
    if limit_db is not None and limit_db > 0:
        raise ValueError("请输入非正的 S11 dB 上限，例如 -10")
    if max_step_mhz is not None and max_step_mhz <= 0:
        raise ValueError("最大步进必须大于零")
    unit, fmt, z0, sweep = read_s1p(path)
    issues = []
    if not band_mhz:
        issues.append("未指定目标频段，仅展示全扫频")
    if limit_db is None:
        issues.append("未设置 S11 dB 上限")
    if max_step_mhz is None:
        issues.append("未设置最大采样步进")
    selected = [p for p in sweep if not band_mhz or band_mhz[0] <= p["mhz"] <= band_mhz[1]]
    if len(selected) < 2:
        issues.append(f"范围内仅有 {len(selected)} 个采样点")
    if band_mhz:
        for edge in band_mhz:
            if not any(p["mhz"] == edge for p in selected):
                issues.append(f"缺少 {edge} MHz 边界采样点")
    gaps = [(b["mhz"] - a["mhz"], a["mhz"], b["mhz"])
            for a, b in zip(selected, selected[1:])]
    gap, start, end = max(gaps, default=(None, None, None))
    if gap is not None and max_step_mhz is not None and gap > max_step_mhz:
        issues.append(f"{start} 至 {end} MHz 间隔 {gap} MHz 超出允许步进")
    abnormal = [p for p in sweep if p["active_or_error"]]
    if abnormal:
        issues.append(f"全扫频有 {len(abnormal)} 个 |S11| > 1 点，首个在 "
                      f"{abnormal[0]['mhz']} MHz，请核实有源行为或校准")
    over = [p for p in selected if band_mhz and limit_db is not None
            and not p["active_or_error"] and p["s11_db"] > limit_db]
    status = "fail" if over else "review" if issues else "pass"
    result = dict(status=status, file=str(path), unit=unit, format=fmt, z0_ohm=z0,
                  band_mhz=band_mhz, limit_db=limit_db, max_step_mhz=max_step_mhz,
                  sweep_count=len(sweep), selected_count=len(selected), largest_step_mhz=gap,
                  worst=max(selected, key=lambda p: p["s11_db"], default=None),
                  minimum=min(selected, key=lambda p: p["s11_db"], default=None),
                  over_count=len(over), first_over=over[0] if over else None,
                  abnormal_count=len(abnormal), issues=issues)
    if include_all:
        result["points"] = selected
    return result


def show_point(label, p):
    if p is None:
        return
    vswr = "不适用" if p["vswr"] is None else f"{p['vswr']:.8g}"
    z = "开路" if p["x_ohm"] is None else f"{p['r_ohm']:.8g}{p['x_ohm']:+.8g}j Ω"
    flag = " [有源或异常]" if p["active_or_error"] else ""
    print(f"{label} {p['mhz']} MHz  S11 {p['s11_db']:.10g} dB  "
          f"回波损耗 {p['return_loss_db']:.10g} dB  VSWR {vswr}  Z {z}{flag}")


def show(r):
    label = {"pass": "采样点通过", "fail": "存在超标点", "review": "待复核"}[r["status"]]
    print(f"[{label}] {r['file']}  {r['unit']} S {r['format']}  Z0 {r['z0_ohm']:g} Ω")
    band = "全扫频" if not r["band_mhz"] else " 至 ".join(map(str, r["band_mhz"])) + " MHz"
    print(f"{band}  范围内 {r['selected_count']} / {r['sweep_count']} 点")
    if r["largest_step_mhz"] is not None:
        print(f"最大实际步进 {r['largest_step_mhz']} MHz")
    if r["max_step_mhz"] is not None:
        print(f"允许最大步进 {r['max_step_mhz']} MHz")
    if r["band_mhz"] and r["limit_db"] is not None:
        print(f"S11 ≤ {r['limit_db']} dB  正常数据超标 {r['over_count']} 点")
    for item in r["issues"]:
        print(f"[复核] {item}")
    show_point("最差", r["worst"])
    show_point("最低", r["minimum"])
    if r["first_over"] != r["worst"]:
        show_point("首个超标", r["first_over"])
    for p in r.get("points", []):
        show_point("采样", p)
    print("仅核对离散单端口匹配数据。连续频带、辐射效率及 OTA 性能须另验。")


def json_safe(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, float) and math.isinf(value):
        return str(value)
    if isinstance(value, dict):
        return {k: json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [json_safe(v) for v in value]
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description="核对单端口无源网络 S11 离散采样点")
    parser.add_argument("file", type=Path, help="Touchstone v1 .s1p 文件")
    parser.add_argument("--band-mhz", nargs=2, type=number, metavar=("LOW", "HIGH"))
    parser.add_argument("--limit-db", type=number, help="S11 上限，例如 -10")
    parser.add_argument("--max-step-mhz", type=number, help="允许的最大相邻频率间隔")
    parser.add_argument("--all", action="store_true", help="列出范围内每个采样点")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)
    try:
        limit = float(args.limit_db) if args.limit_db is not None else None
        result = analyze(args.file, args.band_mhz, limit, args.max_step_mhz, args.all)
    except (ValueError, ArithmeticError, OSError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(json_safe(result), allow_nan=False, ensure_ascii=False, indent=2))
    else:
        show(result)
    return {"pass": 0, "fail": 1, "review": 3}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
