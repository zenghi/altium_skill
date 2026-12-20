"""Generate one rectangular STEP envelope in mm. No CAD libraries required."""
import argparse
import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path


def mm(raw):
    try:
        n = Decimal(raw)
    except InvalidOperation:
        raise argparse.ArgumentTypeError("请填写以 mm 为单位的十进制数") from None
    if (not n.is_finite() or n.copy_abs() > 10000 or n.as_tuple().exponent < -6):
        raise argparse.ArgumentTypeError("范围 ±10000 mm，最多六位小数")
    return n


def real(n):
    value = format(n, "f")
    return value if "." in value else value + "."


def make_step(x, y, z_min, z_max, cx, cy):
    """Right-handed model, +Z out of the board on the top side."""
    if min(x, y, z_max-z_min) < Decimal("0.00001"):
        raise ValueError("各轴尺寸必须至少为 0.00001 mm，且 MaxZ 必须高于 MinZ")
    lines = []

    def add(expr):
        ref = "#" + str(len(lines)+1)
        lines.append(f"{ref}={expr};")
        return ref

    app = add("APPLICATION_CONTEXT('automotive design')")
    add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,{app})")
    product_context = add(f"PRODUCT_CONTEXT('',{app},'mechanical')")
    product = add(f"PRODUCT('ENVELOPE','ENVELOPE','Simplified rectangular body',({product_context}))")
    form = add(f"PRODUCT_DEFINITION_FORMATION('','',{product})")
    context = add(f"PRODUCT_DEFINITION_CONTEXT('part definition',{app},'design')")
    definition = add(f"PRODUCT_DEFINITION('design','',{form},{context})")
    shape = add(f"PRODUCT_DEFINITION_SHAPE('','',{definition})")
    length = add("(LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.))")
    angle = add("(NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.))")
    solid = add("(NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT())")
    tol = add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-7),{length},'distance_accuracy_value','')")
    rep = add(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3) GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT(({tol})) "
              f"GLOBAL_UNIT_ASSIGNED_CONTEXT(({length},{angle},{solid})) REPRESENTATION_CONTEXT('','3D'))")
    pts = []
    for z in (z_min, z_max):
        for i, j in ((-1,-1), (1,-1), (1,1), (-1,1)):
            coords = (cx+i*x/2, cy+j*y/2, z)
            pts.append(add("CARTESIAN_POINT('',(" + ",".join(map(real, coords)) + "))"))

    def direction(v):
        return add("DIRECTION('',(" + ",".join(map(real, v)) + "))")

    faces = []
    # Ordered counterclockwise as seen from outside.
    for indices, normal, xdir in (
        ((0,3,2,1), (0,0,-1), (1,0,0)), ((4,5,6,7), (0,0,1), (1,0,0)),
        ((0,1,5,4), (0,-1,0), (1,0,0)), ((1,2,6,5), (1,0,0), (0,1,0)),
        ((2,3,7,6), (0,1,0), (-1,0,0)), ((3,0,4,7), (-1,0,0), (0,-1,0))):
        loc = add(f"AXIS2_PLACEMENT_3D('',{pts[indices[0]]},{direction(normal)},{direction(xdir)})")
        plane = add(f"PLANE('',{loc})")
        loop = add("POLY_LOOP('',(" + ",".join(pts[i] for i in indices) + "))")
        bound = add(f"FACE_OUTER_BOUND('',{loop},.T.)")
        faces.append(add(f"FACE_SURFACE('',({bound}),{plane},.T.)"))
    shell = add("CLOSED_SHELL('',(" + ",".join(faces) + "))")
    body = add(f"FACETED_BREP('ENVELOPE',{shell})")
    model = add(f"FACETED_BREP_SHAPE_REPRESENTATION('',({body}),{rep})")
    add(f"SHAPE_DEFINITION_REPRESENTATION({shape},{model})")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    return "\n".join(["ISO-10303-21;", "HEADER;",
                     "FILE_DESCRIPTION(('Simplified rectangular component envelope in mm'),'2;1');",
                     f"FILE_NAME('envelope.step','{stamp}',('altium-pcb'),(''),'altium-pcb','altium-pcb','');",
                     "FILE_SCHEMA(('AUTOMOTIVE_DESIGN'));", "ENDSEC;", "DATA;",
                     *lines, "ENDSEC;", "END-ISO-10303-21;", ""])


def main(argv=None):
    p = argparse.ArgumentParser(description="按有依据的尺寸输出单个长方体 STEP，单位 mm，拒绝覆盖")
    p.add_argument("out", type=Path)
    for param in ("x", "y", "z-min", "z-max"):
        p.add_argument("--"+param, type=mm, required=True)
    p.add_argument("--cx", type=mm, default=Decimal(0))
    p.add_argument("--cy", type=mm, default=Decimal(0))
    a = p.parse_args(argv)
    if a.out.suffix.lower() not in (".step", ".stp"):
        p.error("输出文件须以 .step 或 .stp 结尾")
    try:
        result = make_step(a.x, a.y, a.z_min, a.z_max, a.cx, a.cy)
        with a.out.open("x", encoding="ascii", newline="\n") as f:
            f.write(result)
    except (OSError, ValueError) as exc:
        p.error(str(exc))
    print(f"已生成 {a.out}。仅为长方体包络，仍需在 PcbLib 放置、核位置和高度并复测。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
