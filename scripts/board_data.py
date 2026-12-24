"""Common offline geometry for validated snapshots. All XY coordinates in absolute mm."""
from pathlib import Path
import csv
import math
import re
from read_ad import SCHEMA, write

EPS = 1e-7
# The DBU for common AD board coordinates is 0.00000254 mm.
DBU = .00000254


def number(x):
    if isinstance(x, bool) or not math.isfinite(float(x)) or abs(float(x)) > 1e6:
        raise ValueError(f"无效数值 {x!r}")
    return float(x)


def pt(a):
    x, y = a
    return complex(number(x), number(y))


def xy(r, idx=""):
    return complex(r[f"X{idx}_mm"], r[f"Y{idx}_mm"])


def ends(r):
    return xy(r, 1), xy(r, 2)


def fmt(z):
    return [round(z.real, 8), round(z.imag, 8)]


def distance(p, a, b):
    if a == b:
        return abs(p-a)
    t = max(0, min(1, ((p-a)/(b-a)).real))
    return abs(p - (a + t*(b-a)))


def cross(a, b, c):
    return ((b-a).conjugate()*(c-a)).imag


def segment_gap(a, b, c, d):
    if cross(a,b,c)*cross(a,b,d) < 0 and cross(c,d,a)*cross(c,d,b) < 0:
        return 0
    return min(distance(a,c,d), distance(b,c,d), distance(c,a,b), distance(d,a,b))


def inside(z, edges):
    count = 0
    for a, b in edges:
        if (a.imag > z.imag) != (b.imag > z.imag):
            t = (z.imag-a.imag)/(b.imag-a.imag)
            count += (a+t*(b-a)).real > z.real
    return count % 2 == 1


def evidence(s):
    return isinstance(s,str) and s.strip().upper() not in {"","?","-","N/A","TBD","NONE","UNKNOWN","待核","待定","待验证"}


def table(folder, name, fields, escaped):
    with (folder/(name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        if reader.fieldnames != fields.split():
            raise ValueError(f"{name} 字段不符")
        for r in reader:
            if None in r or None in r.values():
                raise ValueError(f"{name} 列数错误")
            for k, v in r.items():
                if k.endswith(("_mm", "_deg")) and not (name == "polygons" and not v):
                    r[k] = number(v)
                    if k in ("Width_mm","Height_mm","Radius_mm","Diameter_mm") and r[k] <= 0:
                        raise ValueError(f"{name} 非正尺寸 {k}")
                elif escaped and "\\u" in v:
                    r[k] = re.sub(r"\\u([0-9A-Fa-f]{4})", lambda m: chr(int(m[1],16)), v
                                  ).encode("utf-16","surrogatepass").decode("utf-16")
            yield r


def load(folder):
    folder = Path(folder)
    if (folder/"COMPLETE.txt").read_text(encoding="utf-8-sig").strip() != "ADSNAP1":
        raise ValueError("快照不完整")
    meta = list(table(folder, "metadata", SCHEMA["metadata"], False))
    info = {r["Key"]:r["Value"] for r in meta}
    if info.get("Source") == "AD":
        info = {r["Key"]:r["Value"] for r in table(folder,"metadata",SCHEMA["metadata"],True)}
    if (len(info) != len(meta) or info["Schema"] != "ADSNAP1" or info["Frame"] != "AD_ABSOLUTE_MM"
            or info["Source"] not in ("AD","OLE6","DEMO") or not info["SnapshotId"]):
        raise ValueError("快照元数据不兼容")
    data = {k:list(table(folder,k,v,info["Source"] == "AD")) for k,v in SCHEMA.items() if k != "metadata"}
    if len(data["outline"]) < 3:
        raise ValueError("缺少外框")
    data["info"] = info
    if (folder/"contours.csv").exists():
        data["contours"] = list(table(folder,"contours","Contour "+SCHEMA["outline"],False))
    for name, rows in data.items():
        if name in ("info", "pads", "contours"):
            continue
        if name == "components" and info["Source"] == "OLE6" and info.get("UnresolvedRefs"):
            rows = [r for r in rows if r["Ref"]]
        key = "Ref" if name == "components" else "Id"
        if len({r[key] for r in rows}) != len(rows) or any(not r[key] for r in rows):
            raise ValueError(f"{name} 缺标识或标识重复，需 AD 回读")
    return data


def exports(data, dest):
    frame = data["info"]["SnapshotId"]
    sides = {c["Ref"]:c["Side"] for c in data["components"]}
    points = [[frame,c["Ref"],"@REF",c["Side"],*fmt(xy(c)),c["Rotation_deg"]] for c in data["components"] if c["Ref"]]
    nets, gaps = [], []
    for p in data["pads"]:
        ref, pin, net = p["Ref"], p["Pad"], p["Net"]
        side = sides.get(ref)
        if ref and pin and side in ("F","B"):
            points.append([frame,ref,pin,side,*fmt(xy(p)),""])
        if net and ref and pin:
            nets.append([net,ref,pin])
        else:
            gaps.append([ref,pin,net,*fmt(xy(p))])
    write(dest/"actual.csv","Frame Designator Pad Side X_mm Y_mm Angle_deg",points)
    write(dest/"actual-nets.csv","Net Designator Pin",nets)
    write(dest/"unmapped.csv","Ref Pad Net X_mm Y_mm",gaps)
    return len(gaps)
