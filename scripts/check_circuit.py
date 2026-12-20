"""Schematic estimates with explicit worst-case inputs. No EDA integration required."""
import argparse
from decimal import Decimal as D, DecimalException
import json
import math


def number(value):
    try:
        x = D(value)
    except DecimalException:
        raise argparse.ArgumentTypeError("需要数值") from None
    if not x.is_finite() or (x and not -24 <= x.adjusted() <= 24):
        raise argparse.ArgumentTypeError("需要有限数值，请核对单位和数量级")
    return x


def require(condition, message):
    if not condition:
        raise ValueError(message)


def logic(a):
    require(a.noise_v >= 0 and a.voh_min > a.vol_max, "复核输出高低电平和干扰预算")
    high = a.voh_min - a.vih_min - a.noise_v
    low = a.vil_max - a.vol_max - a.noise_v
    return {"高电平余量_V": high, "低电平余量_V": low}, [
        label for label, value in (("高电平余量不足", high), ("低电平余量不足", low))
        if value < 0
    ]


def adc(a):
    require(1 <= a.bits <= 64 and 0 < a.error_lsb < 2**a.bits,
            "位数应在 1 到 64，建立误差应大于 0 LSB 且小于满幅")
    require(min(a.r_ohm, a.c_pf, a.clock_mhz, a.cycles) > 0, "电阻、电容、时钟与采样周期须为正")
    tau = a.r_ohm * a.c_pf / 1000  # ohms and pF to ns
    minimum = tau * (D(2**a.bits) / a.error_lsb).ln()
    cycles = minimum * a.clock_mhz / 1000
    window = a.cycles * 1000 / a.clock_mhz
    return {"时间常数_ns": tau, "最短采样_ns": minimum, "最少周期": cycles,
            "配置窗口_ns": window, "剩余时间_ns": window - minimum}, (
        ["采样窗口不足"] if window < minimum else []
    )


def i2c(a):
    require(0 <= a.vol_max < a.vmin <= a.vmax and 0 <= a.vil_max, "检查供电、VOL 和 VIL")
    require(min(a.tr_ns, a.c_pf, a.iol_ma) > 0, "上升时间上限、电容、灌电流须为正")
    require(min(a.source_leak_ua, a.sink_leak_ua) >= 0, "漏电流输入正幅值或零")
    for r, t in a.pullup:
        require(r > 0 and 0 <= t < 100, "每个上拉电阻应为正，公差百分数应在 [0,100) 内")

    def parallel(direction):
        return 1 / sum(1 / (r * (1 + direction * t / 100)) for r, t in a.pullup)

    rmin, rmax = parallel(-1), parallel(1)
    extra_current = a.source_leak_ua / 1000  # mA into low bus
    need = (a.vmax - a.vol_max) * 1000 / rmin + extra_current
    final = a.vmin - a.sink_leak_ua * rmax / 1_000_000
    # For constant opposing leakage, the RC asymptote drops below the pull-up rail.
    remaining = final - D("0.7") * a.vmin
    rise = None
    if remaining > 0:
        rise = rmax * a.c_pf / 1000 * (1 + D("0.4") * a.vmin / remaining).ln()
    errors = []
    if need > a.iol_ma:
        errors.append("低电平所需灌电流超限")
    if a.vol_max > a.vil_max:
        errors.append("低电平门限不满足")
    if final <= a.vih_min:
        errors.append("稳态高电平无法在有限时间内跨过门限")
    if rise is None:
        errors.append("无法达到上拉电压的 70%")
    elif rise > a.tr_ns:
        errors.append("30% 到 70% 上升时间超限")
    return {"并联最小_Ω": rmin, "并联最大_Ω": rmax, "所需灌电流_mA": need,
            "低电平余量_V": a.vil_max - a.vol_max, "稳态高电平下界_V": final,
            "高电平余量_V": final - a.vih_min, "上升时间_ns": rise}, errors


def main(argv=None):
    parser = argparse.ArgumentParser(description="仅核给定条件下的电气模型，详见 references/calculations.md")
    commands = parser.add_subparsers(dest="mode", required=True)
    modes = {
        "logic": (logic, "数字电平，单位 V", "voh-min vol-max vih-min vil-max noise-v"),
        "adc": (adc, "满幅阶跃下单极点建立时间", "r-ohm c-pf error-lsb clock-mhz cycles"),
        "i2c": (i2c, "同轨无源上拉，30% 到 70%", "vmin vmax vol-max iol-ma vih-min vil-max "
                "sink-leak-ua source-leak-ua c-pf tr-ns"),
    }
    for name, (_, brief, fields) in modes.items():
        cmd = commands.add_parser(name, help=brief, description=brief)
        for key in fields.split():
            cmd.add_argument("--" + key, type=number, required=True)
        if name == "adc":
            cmd.add_argument("--bits", type=int, required=True)
        if name == "i2c":
            cmd.add_argument("--pullup", nargs=2, action="append", required=True, type=number,
                             metavar=("OHM", "TOL_PERCENT"), help="上拉阻值与公差百分数，多个上拉重复此项")
        cmd.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.mode != "adc":
            require(args.vil_max < args.vih_min, "VIL(max) 应低于 VIH(min)")
        values, errors = modes[args.mode][0](args)
        values = {k: float(v) if v is not None else None for k, v in values.items()}
        require(all(v is None or math.isfinite(v) for v in values.values()), "结果超限")
    except (DecimalException, ValueError, OverflowError) as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps({"mode": args.mode, "values": values, "errors": errors}, ensure_ascii=False))
    else:
        for key, value in values.items():
            print(key, "无法达到" if value is None else format(value, ".8g"))
        print("条件不满足 | " + "，".join(errors) if errors else "给定模型内满足条件，仍需核对实物和手册边界")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
