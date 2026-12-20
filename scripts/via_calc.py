"""Compare DC drops across uniform cylindrical copper via barrels."""
import argparse
import json
import math


NOTE = ("仅估算指定孔壁温度下的直流孔铜。各方案独立，假设同组各孔均流。"
        "不含进出铜、接触和高频效应，不能判定载流能力、温升或可制造性。")


def positive(raw):
    value = float(raw)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("尺寸、电流和材料参数必须是有限正数")
    return value


def compare(args):
    if not -100 <= args.temp_c <= 200:
        raise ValueError("线性近似在本工具中仅用于 −100 至 200 °C 的工程估算")
    # Effective resistivity in nΩ·m. The temperature input is barrel temperature.
    rho = args.rho20_nohm_m * (1 + args.alpha_ppm * 1e-6 * (args.temp_c - 20))
    t = args.plating_um / 1000
    cases = []
    for inner, count in args.via:
        d = positive(inner)
        n = int(count)
        if n < 1:
            raise ValueError("并联孔数须为正整数")
        # Axial conduction area π[(d/2 + t)² − (d/2)²], in mm².
        area = math.pi * t * (d + t)
        single = rho * 1e-3 * args.span_mm / area  # nΩ·m × mm / mm² → mΩ
        equivalent = single / n
        current = args.current_a / n
        drop = args.current_a * equivalent
        loss = drop * args.current_a
        ratio = equivalent / cases[0]["group_mohm"] if cases else 1.0
        values = (rho, area, single, equivalent, current, drop, loss, ratio)
        if not all(math.isfinite(x) and x > 0 for x in values):
            raise ValueError("计算超出范围，请复核温度、材料和单位")
        cases.append(dict(hole_mm=d, count=n, area_per_via_mm2=area,
                          single_mohm=single, group_mohm=equivalent,
                          ideal_per_via_a=current, drop_mv=drop,
                          group_loss_mw=loss, ratio_to_first=ratio))
    return {"span_mm": args.span_mm, "plating_um": args.plating_um,
            "temp_c": args.temp_c, "current_a": args.current_a,
            "rho20_nohm_m": args.rho20_nohm_m, "alpha_ppm": args.alpha_ppm,
            "rho_nohm_m": rho, "cases": cases, "note": NOTE}


def main(argv=None):
    p = argparse.ArgumentParser(description=NOTE, allow_abbrev=False)
    p.add_argument("--span-mm", type=positive, required=True, help="载流层间的轴向跨度 mm")
    p.add_argument("--plating-um", type=positive, required=True, help="最小孔铜厚度 µm")
    p.add_argument("--temp-c", type=float, required=True, help="假设孔壁温度 °C")
    p.add_argument("--current-a", type=positive, required=True, help="通过该组孔的总直流电流幅值 A")
    p.add_argument("--via", action="append", required=True, nargs=2,
                   metavar=("HOLE_MM", "COUNT"), help="最小成品孔内径 mm 与并联数，重复添加备选方案")
    p.add_argument("--rho20-nohm-m", type=positive, default=17.241,
                   help="20 °C 电阻率 nΩ·m，默认 17.241")
    p.add_argument("--alpha-ppm", type=positive, default=3930.0,
                   help="20 °C 温度系数 ppm/K，默认 3930")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        data = compare(args)
    except (ValueError, OverflowError, ZeroDivisionError) as exc:
        p.error(f"请核对输入与单位，孔数用整数填写。{exc}")
    if args.json:
        print(json.dumps(data, ensure_ascii=False, allow_nan=False))
    else:
        print(f"跨度 {args.span_mm:g} mm，孔铜 {args.plating_um:g} µm，孔壁 {args.temp_c:g} °C，"
              f"总电流 {args.current_a:g} A，电阻率 {data['rho_nohm_m']:.7g} nΩ·m")
        print("孔径mm × 孔数 | 单孔mΩ | 并联mΩ | 理想每孔A | 压降mV | 总损耗mW | 相对首组电阻")
        for c in data["cases"]:
            print("{hole_mm:g} × {count} | {single_mohm:.6g} | {group_mohm:.6g} | "
                  "{ideal_per_via_a:.6g} | {drop_mv:.6g} | {group_loss_mw:.6g} | "
                  "{ratio_to_first:.3%}".format(**c))
        print(NOTE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
