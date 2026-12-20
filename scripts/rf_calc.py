"""Quasi-static first estimates and ideal lumped L-matches. Standard library only."""
import argparse
from decimal import Decimal
from itertools import product
import math
from pathlib import Path

ETA = 376.730313668  # ohms, free-space wave impedance


def bounded(value, lo, hi, name):
    if not lo <= value <= hi:
        raise ValueError(f"{name} 超出本工具范围 [{lo}, {hi}]")
    return value


def agm(x):
    a, b = 1.0, x
    for _ in range(32):
        a, b = (a + b) / 2, math.sqrt(a * b)
        if abs(a - b) < 1e-15:
            return a
    raise ValueError("椭圆积分未收敛")


def ratio(k):
    # Complete elliptic integrals K(k) / K(k'), with modulus k.
    if not 0 < k < 1:
        raise ValueError("共面几何超出数值范围")
    return agm(k) / agm(math.sqrt((1 - k) * (1 + k)))


def line(dk, height, width, gap=None):
    """Uniform external trace, vanishing metal thickness, no solder mask."""
    bounded(dk, 1, 25, "Dk")
    bounded(height, 0.001, 20, "H (mm)")
    u = bounded(width / height, 0.02, 12, "W/H")
    if gap is None:
        # Hammerstad-Jensen quasi-static microstrip
        a = (1 + math.log((u**4 + (u / 52)**2) / (u**4 + 0.432)) / 49
             + math.log1p((u / 18.1)**3) / 18.7)
        b = 0.564 * ((dk - 0.9) / (dk + 3))**0.053
        ee = (dk + 1 + (dk - 1) * (1 + 10/u)**(-a * b)) / 2
        f = 6 + (math.tau - 6) * math.exp(-(30.666 / u)**0.7528)
        z_air = ETA / math.tau * math.log(f / u + math.hypot(1, 2/u))
    else:
        # Conductor-backed symmetric CPW, infinite side grounds and backing plane.
        g = bounded(gap / height, 0.01, 100, "S/H")
        half = math.pi * u / 4
        air = ratio(u / (u + 2*g))
        sub = ratio(math.tanh(half) / math.tanh(half + math.pi * g / 2))
        ee = (air + dk * sub) / (air + sub)
        z_air = ETA / (2 * (air + sub))
    return z_air / math.sqrt(ee), ee


def synthesize(dk, height, target, gap=None):
    low, high = 0.02001, 11.999
    if not line(dk, height, high*height, gap)[0] <= target <= line(dk, height, low*height, gap)[0]:
        raise ValueError("指定阻抗不在本模型可反解区间，检查参数")
    for _ in range(55):
        middle = (high + low) / 2
        if line(dk, height, middle * height, gap)[0] > target:
            low = middle
        else:
            high = middle
    return height * (low + high) / 2


def print_line(a):
    if (a.mode == "gcpw") != (a.gap_mm is not None):
        raise ValueError("gcpw 必须填 --gap-mm，microstrip 不接受同层侧地参数")
    w, h, s = a.width_mm, a.h_mm, a.gap_mm
    if w is None:
        w = synthesize(a.dk, h, a.target_ohm, s)
    z, ee = line(a.dk, h, w, s)
    print(f"{a.mode} | Dk {a.dk:g} | H {h:g} mm | W {w:.5f} mm"
          + (f" | S {s:g} mm" if s is not None else ""))
    print(f"准静态初估 Z0 {z:.3f} Ω | 有效介电常数 {ee:.4f}")
    if a.delta_w_mm is not None:
        delta = bounded(a.delta_w_mm, 1e-9, w*0.99, "线宽偏差 (mm)")
        for dw in (-delta, delta):
            changed = line(a.dk, h, w+dw, s)[0]
            print(f"仅改变 W 至 {w+dw:.5f} mm，固定其他条件，Z0 {changed:.3f} Ω")
    print("零铜厚、无阻焊、理想无限地、无频散。需用实际叠层和工艺公差求解并由板厂复核。")


def networks(load, z0):
    """Yield (source-side shunt B, series X, load-side shunt B), at one frequency."""
    r, x = load.real, load.imag
    if r <= 0 or z0 <= 0:
        raise ValueError("仅接受正实部的无源负载和正实参考阻抗")
    result = []
    # Input shunt followed by series: Re(1 / (ZL + jX)) = 1/Z0.
    if r <= z0:
        for sign in (1, -1):
            total_x = sign * math.sqrt(r * (z0 - r))
            result.append((total_x / (r*z0), total_x - x, 0.0))
    # Series followed by load shunt: Re(1 / (YL + jB)) = Z0.
    g, b = (1/load).real, (1/load).imag
    if g <= 1/z0:
        for sign in (1, -1):
            total_b = sign * math.sqrt(g * (1/z0 - g))
            result.append((0.0, total_b*z0/g, total_b - b))
    return list(dict.fromkeys(result))


def describe(net, mhz):
    w = math.tau * mhz * 1e6
    parts = []
    for i, v in enumerate(net):
        if v == 0:
            continue
        loc = ("源侧并地", "串联", "负载侧并地")[i]
        reactance = v if i == 1 else -1/v
        if reactance > 0:
            parts.append(f"{loc} L={reactance/w*1e9:.5g} nH")
        else:
            parts.append(f"{loc} C={-1e12/(w*reactance):.5g} pF")
    return " → ".join(parts) or "直连"


def input_z(load, net, f_ratio=1, multipliers=(1, 1, 1)):
    # +X series L and +B shunt C scale with f. Negative terms scale inversely.
    sh_in, xs, sh_out = (v * (f_ratio*m if v >= 0 else 1/(f_ratio*m))
                          for v, m in zip(net, multipliers))
    z = 1 / (1/load + 1j*sh_out) + 1j*xs
    return 1 / (1/z + 1j*sh_in)


def worst(points, net, center, z0, tol=0):
    corners = [[1 - tol, 1 + tol] if value and tol else [1] for value in net]
    worst_mag, freq = -1, None
    for factors in product(*corners):
        for mhz, load in points:
            z = input_z(load, net, mhz/center, factors)
            mag = abs((z-z0)/(z+z0))
            if mag > worst_mag:
                worst_mag, freq = mag, mhz
    db = 20 * math.log10(worst_mag) if worst_mag else -math.inf
    return f"{db:.2f} dB @ {freq:g} MHz" if db > -200 else "理想零反射（数值精度内）"


def valid_load(r, x):
    bounded(r, 1e-6, 1e7, "负载实部 Ω")
    bounded(x, -1e7, 1e7, "负载虚部 Ω")
    return complex(r, x)


def print_match(a):
    center = bounded(float(a.mhz), 1e-6, 1e6, "设计频率 MHz")
    tol = bounded(a.tolerance_pct, 0, 50, "容差 %") / 100
    if a.s1p is not None:
        from check_s11 import read_s1p
        if a.z0 is not None or not a.band_mhz:
            raise ValueError("文件模式需填 --band-mhz，参考阻抗固定取自文件")
        lo, hi = a.band_mhz
        if not 0 < lo <= a.mhz <= hi or lo == hi:
            raise ValueError("设计点须在正频率区间内")
        _, _, z0, raw = read_s1p(a.s1p)
        rows = {p["mhz"]: valid_load(p["r_ohm"], p["x_ohm"]) for p in raw
                if lo <= p["mhz"] <= hi}
        if not {lo, hi, a.mhz}.issubset(rows):
            raise ValueError("带边和设计频率都要有实际采样点")
        pts = [(float(f), z) for f, z in rows.items()]
        load = rows[a.mhz]
    else:
        if a.z0 is None or a.band_mhz:
            raise ValueError("单点负载需填 --z0，不可声明扫频区间")
        z0 = a.z0
        load = valid_load(*a.load_ohm)
        pts = [(center, load)]
    bounded(z0, 0.001, 1e5, "参考阻抗 Ω")
    print(f"源 → 天线 | {center:g} MHz | 参考 {z0:g} Ω | 负载 {load:.6g} Ω | {len(pts)} 点")
    print("直连最差 S11", worst(pts, (0, 0, 0), center, z0))
    for net in networks(load, z0):
        if not any(net):
            continue
        result = input_z(load, net)
        if abs(result - z0) > 1e-7*z0:
            raise ValueError("回代误差过大，停止推荐")
        print(f"{describe(net, center)} | 设计点回代 {result.real:.4f}{result.imag:+.4f}j Ω"
              f" | 标称最差 {worst(pts, net, center, z0)}")
        if tol:
            print(f"  各元件 ±{a.tolerance_pct:g}% 端点组合最差 {worst(pts, net, center, z0, tol)}")
    print("仅理想集中参数候选。无损模型，未计焊盘、Q、SRF 或板间差异，带内只比较已有采样点。")


def main():
    p = argparse.ArgumentParser(description="外层单端传输线初算与天线 L 匹配初选")
    sub = p.add_subparsers(dest="cmd", required=True)
    line_parser = sub.add_parser("line", help="求线宽或特性阻抗")
    line_parser.add_argument("--mode", choices=("microstrip", "gcpw"), required=True)
    line_parser.add_argument("--dk", type=float, required=True)
    line_parser.add_argument("--h-mm", type=float, required=True)
    line_parser.add_argument("--gap-mm", type=float)
    line_parser.add_argument("--delta-w-mm", type=float)
    args = line_parser.add_mutually_exclusive_group(required=True)
    args.add_argument("--width-mm", type=float)
    args.add_argument("--target-ohm", type=float)
    match = sub.add_parser("match", help="根据单点阻抗或已校准的天线 .s1p 计算")
    match.add_argument("--mhz", type=Decimal, required=True)
    match.add_argument("--z0", type=float)
    match.add_argument("--band-mhz", type=Decimal, nargs=2)
    match.add_argument("--tolerance-pct", type=float, default=0)
    g = match.add_mutually_exclusive_group(required=True)
    g.add_argument("--s1p", type=Path)
    g.add_argument("--load-ohm", type=float, nargs=2, metavar=("R", "X"))
    try:
        a = p.parse_args()
        (print_line if a.cmd == "line" else print_match)(a)
    except (ValueError, ArithmeticError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
