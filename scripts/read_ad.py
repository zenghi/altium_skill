"""Read-only, bounded subset of version-6 OLE PCB and FileHeader schematic streams."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
from io import BytesIO
import math
from pathlib import Path
import re
import struct

SCHEMA = {
    "components": "Ref Footprint Side X_mm Y_mm Rotation_deg Locked",
    "pads": "Ref Pad Net Layer X_mm Y_mm Width_mm Height_mm Rotation_deg Hole_mm",
    "tracks": "Id Net Layer X1_mm Y1_mm X2_mm Y2_mm Width_mm Locked",
    "arcs": "Id Net Layer X_mm Y_mm Radius_mm Start_deg End_deg Width_mm",
    "vias": "Id Net X_mm Y_mm Hole_mm Diameter_mm FromLayer ToLayer",
    "outline": "Id X1_mm Y1_mm X2_mm Y2_mm",
    "rules": "Id Name Kind Scope1 Scope2",
    "polygons": "Id Net Layer Left_mm Bottom_mm Right_mm Top_mm",
    "metadata": "Key Value",
}
TYPES = {"Pads6": 2, "Tracks6": 4, "Vias6": 3, "Arcs6": 1, "Texts6": 5}
SCALE = 0.00000254  # 1/10000 mil


def write(path, fields, rows):
    with path.open("x", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(fields.split())
        w.writerows(rows)


def decode(raw, encoding):
    return raw.rstrip(b"\0").decode(encoding, errors="strict")


def props(raw, encoding):
    result = {}
    for item in raw.rstrip(b"\0").split(b"|"):
        if b"=" not in item:
            continue
        k, v = item.split(b"=", 1)
        key = k.decode("ascii", "replace").upper()
        if key.startswith("%UTF8%"):
            result[key[6:]] = decode(v, "utf-8")
        elif key not in result:
            result[key] = decode(v, encoding)
    return result


def block(f):
    size, = struct.unpack("<I", f.read(4))
    if size > 64 * 1024 * 1024:
        raise ValueError("未知记录长度或编码")
    raw = f.read(size)
    if len(raw) != size:
        raise ValueError("记录被截断")
    return raw


def records(ole, name, encoding):
    key = name + "/Data"
    if not ole.exists(key):
        if ole.exists(name + "/Header") and any(ole.openstream(name + "/Header").read()):
            raise ValueError(name + " 缺失数据")
        return
    if ole.get_size(key) > 256 * 1024 * 1024:
        raise ValueError(name + " 数据流超限")
    data = ole.openstream(key).read()
    f = BytesIO(data)
    count = 0
    while f.tell() < len(data):
        count += 1
        if name in TYPES:
            if f.read(1) != bytes([TYPES[name]]):
                raise ValueError(f"{name} 第 {count} 个对象类型不兼容")
            if name == "Texts6":
                item, text = block(f), block(f)
                if len(item) >= 123 and item[41] and text and len(text) == text[0]+1:
                    owner = struct.unpack_from("<H", item, 7)[0]
                    if owner != 65535:
                        yield owner, decode(text[1:], encoding)
            elif name == "Pads6":
                parts = [block(f) for _ in range(6)]
                if not parts[0] or len(parts[0]) != parts[0][0] + 1:
                    raise ValueError("焊盘编号格式不支持")
                yield decode(parts[0][1:], encoding), parts[4]
            else:
                yield block(f)
        else:
            if name == "Rules6":
                f.read(2)
            yield props(block(f), encoding)
    if ole.exists(name + "/Header"):
        expected = int.from_bytes(ole.openstream(name + "/Header").read(), "little")
        if count != expected:
            raise ValueError(f"{name} 记录数 {count} 与头部 {expected} 不符")


def mil(s):
    if not s.lower().endswith("mil"):
        raise ValueError(f"不支持的坐标单位 {s!r}")
    return round(float(s[:-3]) * 0.0254, 9)


def coords(b, n):
    return [round(v * SCALE, 9) for v in struct.unpack_from("<" + "i"*n, b, 13)]


def vertices(p):
    indices = sorted(int(k[2:]) for k in p if re.fullmatch(r"VX\d+", k))
    return [(mil(p[f"VX{i}"]), mil(p[f"VY{i}"])) for i in indices]


def layer(i):
    return {1: "F", 32: "B", 74: "M"}.get(i, f"L{i}")


def pcb(ole, enc):
    def read(name):
        return records(ole, name + "6", enc)

    out = {k: [] for k in SCHEMA}
    board, = read("Board")
    meta = out["metadata"]
    meta.extend([("OriginX_mm", mil(board.get("ORIGINX", "0mil"))),
                 ("OriginY_mm", mil(board.get("ORIGINY", "0mil")))])
    vv = vertices(board)
    if len(vv) < 3:
        raise ValueError("无可识别的板框")
    for i, (a, z) in enumerate(zip(vv, vv[1:] + vv[:1])):
        if a != z:
            out["outline"].append([i, *a, *z])
    nets = [p["NAME"] for p in read("Nets")]
    refs = []
    labels = defaultdict(set)
    for owner, label in read("Texts"):
        if label.strip() and not label.startswith(".") and "?" not in label:
            labels[owner].add(label.strip())
    unresolved = []
    for i, p in enumerate(read("Components")):
        source = p.get("SOURCEDESIGNATOR", "").strip()
        ref = next(iter(labels[i])) if len(labels[i]) == 1 else source
        if len(labels[i]) > 1 or "?" in ref:
            ref = ""
        if source and labels[i] and source != ref:
            unresolved.append(f"#{i} {source} / {sorted(labels[i])}")
        refs.append(ref)
        side = {"TOP": "F", "BOTTOM": "B"}.get(p["LAYER"], "?")
        out["components"].append([ref, p.get("PATTERN", ""), side, mil(p["X"]), mil(p["Y"]),
                                  float(p.get("ROTATION", "0")) % 360, int(p.get("LOCKED") != "FALSE")])

    counts = Counter(ref.upper() for ref in refs)
    for i, ref in enumerate(refs):
        if not ref or counts[ref.upper()] != 1:
            unresolved.append(f"#{i} {ref or '?'}")
            # Never fabricate a usable reference or merge identical auxiliary objects.
            refs[i] = ""
            out["components"][i][0] = ""
            out["components"][i][-1] = 1
    if unresolved:
        meta.append(("UnresolvedRefs", " | ".join(unresolved)))

    def netid(i):
        return "" if i == 65535 else nets[i]

    def net(b):
        return netid(struct.unpack_from("<H", b, 3)[0])

    for name, b in read("Pads"):
        owner = struct.unpack_from("<H", b, 7)[0]
        x, y, w, h, _, _, bw, bh, hole = coords(b, 9)
        if b[0] == 32:
            w, h = bw, bh
        rot = struct.unpack_from("<d", b, 52)[0]
        out["pads"].append(["" if owner == 65535 else refs[owner], name, net(b),
                            layer(b[0]), x, y, w, h, rot, hole])
    for i, b in enumerate(read("Tracks")):
        # Preserve geometry but exclude keepouts, polygon and component graphics from edits.
        excluded = b[2] == 2 or b[1] & 2 or b[5:9] != b'\xff'*4
        out["tracks"].append([i, net(b), layer(b[0]), *coords(b, 5),
                              int(bool(excluded) or not (b[1] & 4))])
    for i, b in enumerate(read("Vias")):
        x, y, d, hole = coords(b, 4)
        out["vias"].append([i, net(b), x, y, hole, d, layer(b[29]), layer(b[30])])
    for i, b in enumerate(read("Arcs")):
        start, end, width = struct.unpack_from("<ddi", b, 25)
        out["arcs"].append([i, net(b), layer(b[0]), *coords(b, 3), start, end, round(width*SCALE, 9)])
    for i, p in enumerate(read("Rules")):
        out["rules"].append([i, p.get("NAME"), p.get("RULEKIND"), p.get("SCOPE1EXPRESSION"),
                             p.get("SCOPE2EXPRESSION")])
    for i, p in enumerate(read("Polygons")):
        v = vertices(p)
        if v:
            xs, ys = zip(*v)
            box = (min(xs), min(ys), max(xs), max(ys))
        else:
            box = ("",)*4
        n = p.get("NET", "")
        out["polygons"].append([i, netid(int(n)) if n.isdigit() else n, {"TOP":"F","BOTTOM":"B"}.get(p.get("LAYER"),p.get("LAYER")), *box])
    meta.append(("Limits", "V6 legacy layer ids, text/source refs, nominal pad/via sizes, outline chords, "
                 "polygon vertex boxes only. No cutouts, planes, 3D, rule evaluation or connectivity."))
    return out


def schematic(ole, enc):
    if ole.get_size("FileHeader") > 256 * 1024 * 1024:
        raise ValueError("SchDoc 数据流超限")
    data = ole.openstream("FileHeader").read()
    f = BytesIO(data)
    if b"Schematic" not in block(f):
        raise ValueError("不支持的 SchDoc 头部")
    rows = []
    while f.tell() < len(data):
        p = props(block(f), enc)
        if "RECORD" not in p:
            raise ValueError("SchDoc 记录格式未知")
        rows.append(p)
    names = {r.get("OWNERINDEX"): r.get("TEXT") for r in rows if r["RECORD"] == "34"}
    return [[i, r["RECORD"], r.get("OWNERINDEX"), names.get(str(i) if r["RECORD"] == "1"
             else r.get("OWNERINDEX")), r.get("LIBREFERENCE"), r.get("DESIGNATOR"), r.get("NAME"),
             r.get("TEXT"), r.get("LOCATION.X"), r.get("LOCATION.Y")] for i, r in enumerate(rows)
            if r["RECORD"] in {"1", "2", "17", "18", "25", "34", "41"}]


def extract(source, dest, encoding="gbk"):
    try:
        import olefile
    except ImportError:
        raise ValueError("二进制读取需要 olefile 0.47，可改用 AD 导出快照") from None
    if source.suffix.lower() not in (".pcbdoc", ".schdoc") or source.stat().st_size > 512*1024**2:
        raise ValueError("仅支持 512 MiB 以内的 PcbDoc / SchDoc")
    raw = source.read_bytes()
    fingerprint = hashlib.sha256(raw).hexdigest()
    with olefile.OleFileIO(BytesIO(raw), raise_defects=olefile.DEFECT_INCORRECT) as ole:
        if source.suffix.lower() == ".schdoc":
            rows = schematic(ole, encoding)
            dest.mkdir(parents=True)
            write(dest/"schematic.csv", "Index Record Owner Ref Library Pin Name Text RawX RawY", rows)
            (dest/"source.sha256").write_text(fingerprint, encoding="ascii")
            return
        out = pcb(ole, encoding)
    out["metadata"].extend([("Schema", "ADSNAP1"), ("Source", "OLE6"), ("Board", source.name),
                            ("Frame", "AD_ABSOLUTE_MM"), ("SnapshotId", fingerprint)])
    dest.mkdir(parents=True)
    for k, v in out.items():
        if any(isinstance(x, float) and not math.isfinite(x) for row in v for x in row):
            raise ValueError(f"{k} 含非法数值")
        write(dest/(k + ".csv"), SCHEMA[k], v)
    (dest/"COMPLETE.txt").write_text("ADSNAP1\n", encoding="ascii")


def main():
    p = argparse.ArgumentParser(description="只读解析已保存的 AD 文档子集，不启动 AD")
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--encoding", choices=["gbk", "cp1252", "utf-8"], default="gbk")
    args = p.parse_args()
    try:
        extract(args.source, args.dest, args.encoding)
    except (KeyError, IndexError, OSError, ValueError, struct.error, TypeError) as e:
        p.error(f"未取得可信快照，核对格式或使用 AD 只读导出。{e}")


if __name__ == "__main__":
    main()
