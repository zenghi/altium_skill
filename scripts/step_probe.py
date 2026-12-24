"""Offline STEP envelope check. Apply explicit fixed-axis rotations, then translation."""
import argparse
import itertools
import json
import math
from pathlib import Path
import sys

AXES = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}
ORDERS = tuple("".join(x) for x in itertools.permutations(AXES))


def finite(raw):
    x = float(raw)
    if not math.isfinite(x):
        raise ValueError("仅接受有限数")
    return x


def transform(shape, rotation, order, offset):
    if order not in ORDERS or len(rotation) != 3 or len(offset) != 3:
        raise ValueError("旋转顺序应为 XYZ 的一个排列，旋转和偏移各三项")
    angles = dict(zip(AXES, map(finite, rotation)))
    for key in order:
        if angles[key]:
            shape = shape.rotate((0, 0, 0), AXES[key], angles[key])
    return shape.translate(tuple(map(finite, offset)))


def compare(box, target, tol):
    x, y, z, x2, y2, z2 = map(finite, box)
    limits = tuple(map(finite, target))
    if (len(limits) != 4 or min(limits[:2]) <= 0 or limits[3] <= limits[2]
            or finite(tol) < 0 or min(x2-x, y2-y, z2-z) <= 0):
        raise ValueError("无效尺寸、Z 范围或公差")
    result = {}
    for key, actual, expected in zip(("SizeX", "SizeY", "MinZ", "MaxZ"), (x2-x, y2-y, z, z2), limits):
        delta = actual - expected
        result[key] = dict(actual_mm=actual, target_mm=expected, delta_mm=delta,
                           within_tolerance=abs(delta) <= tol + 1e-9)
    return result


def measure(path, rotation, order, offset):
    import cadquery as cq
    from OCP.BRepBndLib import BRepBndLib
    from OCP.Bnd import Bnd_Box

    def bounds(obj):
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(obj.wrapped, box, False, False)
        return tuple(map(finite, box.Get()))

    if not path.is_file() or path.suffix.lower() not in {".step", ".stp"}:
        raise ValueError("请提供现有 STEP 文件")
    parts = cq.importers.importStep(str(path)).vals()
    if not parts:
        raise ValueError("STEP 无几何")
    shape = cq.Compound.makeCompound(parts)
    solids = len(shape.Solids())
    if not solids or not shape.isValid():
        raise ValueError("STEP 无实体或几何无效")
    placed = transform(shape, rotation, order, offset)
    return dict(solids=solids, raw_bbox_mm=bounds(shape), placed_bbox_mm=bounds(placed))


def main(argv=None):
    parser = argparse.ArgumentParser(description="测量 STEP，按指定坐标变换后核对安装包络")
    parser.add_argument("step", type=Path)
    parser.add_argument("--rotation", type=finite, nargs=3, required=True, metavar=("RX", "RY", "RZ"))
    parser.add_argument("--order", choices=ORDERS, required=True)
    parser.add_argument("--offset", type=finite, nargs=3, required=True, metavar=("DX", "DY", "DZ"))
    parser.add_argument("--target", type=finite, nargs=4, required=True, metavar=("X", "Y", "MINZ", "MAXZ"))
    parser.add_argument("--tol", type=finite, required=True, help="统一绝对公差 mm")
    args = parser.parse_args(argv)
    try:
        data = measure(args.step, args.rotation, args.order, args.offset)
        checks = compare(data["placed_bbox_mm"], args.target, args.tol)
        data.update(checks=checks, offset_mm=args.offset, rotation_deg_xyz=args.rotation,
                    order=args.order, tolerance_mm=args.tol,
                    note="固定轴右手旋转后平移，须核 AD 姿态、XY 定位及装配方向")
        print(json.dumps(data, ensure_ascii=False, allow_nan=False))
        return int(any(not v["within_tolerance"] for v in checks.values()))
    except ImportError:
        parser.error("需安装可选 CadQuery 及 OCP 后端")
    except (OSError, ValueError, RuntimeError, TypeError, IndexError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
