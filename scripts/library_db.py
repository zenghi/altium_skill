"""Offline, read-only ingestion of AD libraries, with a separate SQLite cache."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sqlite3
import struct
import sys
import tempfile
import zlib

SUFFIXES = {".pcblib", ".schlib", ".intlib"}
SCHEMA = 1
STATES = ("pending", "verified", "error", "fixed", "blocked")
DDL = (
    "CREATE TABLE files(path TEXT PRIMARY KEY,sha256 TEXT NOT NULL,revision TEXT NOT NULL)",
    """CREATE TABLE items(id INTEGER PRIMARY KEY AUTOINCREMENT,
        path TEXT REFERENCES files ON DELETE CASCADE,member TEXT,kind TEXT,name TEXT,
        mpn TEXT,gaps TEXT,details TEXT,state TEXT NOT NULL DEFAULT 'pending',
        evidence TEXT,reviewed_mpn TEXT,reviewed_revision TEXT)""",
    "CREATE INDEX item_name ON items(name COLLATE NOCASE)",
    "CREATE INDEX item_mpn ON items(mpn COLLATE NOCASE)",
    """CREATE TABLE issues(path TEXT REFERENCES files ON DELETE CASCADE,
        member TEXT,object TEXT,reason TEXT)""",
)


def blocks(data, start=0):
    """Decode AD 24-bit record lengths and the flag byte."""
    while start < len(data):
        if start + 4 > len(data):
            raise ValueError("记录头截断")
        length = int.from_bytes(data[start:start+3], "little")
        end = start + 4 + length
        if end > len(data):
            raise ValueError("记录长度超界")
        yield data[start+3], data[start+4:end]
        start = end


def params(blob):
    rec = {}
    for value in blob.rstrip(b"\0").split(b"|"):
        key, sep, raw = value.partition(b"=")
        if not sep:
            continue
        tag = key.decode("ascii", errors="ignore").upper()
        if tag.startswith("%UTF8%"):
            rec[tag[6:]] = raw.decode("utf8", errors="replace")
        else:
            rec.setdefault(tag, raw.decode("gbk", errors="replace"))
    return rec


def short(data, pos):
    if pos >= len(data) or pos + 1 + data[pos] > len(data):
        raise ValueError("短字符串截断")
    end = pos + 1 + data[pos]
    return data[pos+1:end].decode("gbk", errors="replace"), end


def pin(blob):
    if blob[:4] != b"\x02\0\0\0":
        raise ValueError("未知二进制引脚记录")
    _, p = short(blob, 12)
    length, x, y = struct.unpack_from("<hhh", blob, p+3)
    name, end = short(blob, p+13)
    number, _ = short(blob, end)
    return dict(number=number, name=name, part=struct.unpack_from("<h", blob, 5)[0],
                mode=blob[7], x_raw=x, y_raw=y, length_raw=length,
                direction_code=blob[p+2] & 3)


def symbol(data):
    name, mpn = "", ""
    pins, links, gaps = [], [], []
    for flag, blob in blocks(data):
        if flag == 1:
            pins.append(pin(blob))
            continue
        if flag:
            raise ValueError("未知符号记录")
        record = params(blob)
        kind = record.get("RECORD")
        if kind == "1":
            name = record.get("LIBREFERENCE", "")
        elif kind == "41" and record.get("NAME", "").upper() in {
                "MPN", "MANUFACTURER PART NUMBER", "MANUFACTURER PART",
                "BOM_MANUFACTURER PART", "PART NUMBER"}:
            candidate = record.get("TEXT", "").strip()
            if candidate not in ("", "*", "?"):
                if mpn and mpn != candidate:
                    gaps.append("多个候选料号")
                mpn = candidate
        elif kind == "45" and record.get("MODELTYPE", "").upper() == "PCBLIB":
            links.append({k: record[k] for k in (
                "MODELNAME", "MODELDATAFILE0", "MODELDATAFILEENTITY0", "ISCURRENT") if k in record})
        elif kind == "2":
            gaps.append("存在未解析文本引脚")
    if not pins:
        gaps.append("未提取引脚")
    if not links:
        gaps.append("无封装引用")
    if not mpn:
        gaps.append("缺明确料号字段")
    return name, mpn, gaps, dict(pins=pins, links=links)


def pad(label, record):
    if len(record) not in {170, 180, 185, 194, 202}:
        raise ValueError("未验证的焊盘格式")
    x, y, w, h, mw, mh, bw, bh, hole = (
        round(v * 0.00000254, 8) for v in struct.unpack_from("<9i", record, 13))
    angle = struct.unpack_from("<d", record, 52)[0]
    if not math.isfinite(angle) or hole < 0:
        raise ValueError("焊盘数据异常")
    return dict(number=short(label, 0)[0], layer_code=record[0], x_mm=x, y_mm=y,
                top_mm=[w, h], middle_mm=[mw, mh], bottom_mm=[bw, bh],
                hole_mm=hole, rotation_deg=angle, shape_codes=list(record[49:52]))


def footprint(data, parameters, count, embedded=None):
    props = params(parameters[4:])
    pads, models, gaps = [], [], []
    if len(data) < 4:
        raise ValueError("封装头截断")
    offset = 4 + int.from_bytes(data[:4], "little")
    for _ in range(count):
        if offset >= len(data):
            raise ValueError("图元缺失")
        kind = data[offset]
        offset += 1
        if kind not in {1, 2, 3, 4, 5, 6, 11, 12}:
            raise ValueError(f"未知图元 {kind}")
        sub = []
        reader = blocks(data, offset)
        for _ in range({2: 6, 5: 2}.get(kind, 1)):
            value = next(reader, None)
            if not value:
                raise ValueError("图元子记录缺失")
            sub.append(value[1])
            offset += 4 + len(sub[-1])
        if kind == 2:
            pads.append(pad(sub[0], sub[4]))
        if kind == 12:
            # Read only body records. Unused space in text records can look like MODELID.
            blob = sub[0]
            start = blob.find(b"V7_LAYER=")
            if start < 0:
                gaps.append("未知实体格式")
                continue
            fields = params(re.split(rb"[\x00-\x1f]", blob[start:], maxsplit=1)[0])
            keys = ("V7_LAYER", "MODELID", "MODEL.NAME", "MODEL.EMBED", "STANDOFFHEIGHT",
                    "OVERALLHEIGHT", "MODEL.2D.X", "MODEL.2D.Y", "MODEL.2D.ROTATION",
                    "MODEL.3D.ROTX", "MODEL.3D.ROTY", "MODEL.3D.ROTZ", "MODEL.3D.DZ",
                    "MODEL.MODELTYPE")
            model = {k: fields[k] for k in keys if k in fields}
            if model.get("V7_LAYER") == "MECHANICAL1":
                gaps.append("3D 占 M1，核查迁移")
            if model.get("MODEL.MODELTYPE") == "1":
                if model.get("MODEL.EMBED") != "TRUE":
                    gaps.append("外链模型待核")
                else:
                    idx = (embedded or {}).get(model.get("MODELID"))
                    if idx is None:
                        gaps.append("未匹配内嵌流")
                    else:
                        model["stream"] = idx
            models.append(model)
    if offset != len(data):
        raise ValueError("封装记录边界异常")
    if not pads:
        gaps.append("未提取焊盘")
    if any(not p["number"] for p in pads):
        gaps.append("存在无编号焊盘")
    if not models:
        gaps.append("未见模型绑定，另查简化实体")
    if any(not m.get("MODELID") for m in models):
        gaps.append("模型编号缺失")
    return props.get("PATTERN"), "", gaps, dict(
        height=props.get("HEIGHT"), pads=pads, models=models)


def unpack(data):
    if data[:1] == b"\0":
        return data[1:]
    if data[:1] != b"\x02":
        raise ValueError("未知集成库压缩格式")
    dec = zlib.decompressobj()
    raw = dec.decompress(data[1:], 256 * 1024 * 1024)
    if not dec.eof or dec.unused_data:
        raise ValueError("集成库流损坏或超过 256 MiB")
    return raw


def ingest(db, path, source, olefile, member=""):
    suffix = Path(member or path).suffix.lower()
    found = 0

    def issue(obj, error):
        db.execute("INSERT INTO issues VALUES (?,?,?,?)", (path, member, obj, str(error)[:300]))

    try:
        with olefile.OleFileIO(io.BytesIO(source)) as lib:
            embedded = {}
            if suffix == ".pcblib" and lib.exists("Library/Models/Data"):
                for i, (_, raw) in enumerate(blocks(lib.openstream("Library/Models/Data").read())):
                    mid = params(raw).get("ID")
                    if mid and lib.exists(f"Library/Models/{i}"):
                        embedded[mid] = i if mid not in embedded else None
            for stream in lib.listdir():
                if suffix == ".intlib":
                    if Path(stream[-1]).suffix.lower() not in {".pcblib", ".schlib"}:
                        continue
                    found += 1
                    try:
                        nested = unpack(lib.openstream(stream).read())
                        ingest(db, path, nested, olefile, "/".join(stream))
                    except (zlib.error, ValueError, OSError) as error:
                        issue("/".join(stream), error)
                    continue
                is_pcb = suffix == ".pcblib"
                if len(stream) != 2 or stream[-1] != ("Parameters" if is_pcb else "Data"):
                    continue
                found += 1
                folder = stream[0]
                try:
                    data = lib.openstream([folder, "Data"]).read()
                    if is_pcb:
                        title = lib.openstream(stream).read()
                        count = int.from_bytes(lib.openstream([folder, "Header"]).read(), "little")
                        result = footprint(data, title, count, embedded)
                    else:
                        result = symbol(data)
                    name, mpn, gaps, details = result
                    if not name:
                        name = folder
                        gaps.append("名称取自存储目录")
                    payload = json.dumps(details, ensure_ascii=False, allow_nan=False)
                    if "\ufffd" in name + mpn + payload:
                        gaps.append("字符编码待核")
                    db.execute("INSERT INTO items(path,member,kind,name,mpn,gaps,details) VALUES (?,?,?,?,?,?,?)",
                               (path, member, "pcb" if is_pcb else "sch", name, mpn,
                                "，".join(dict.fromkeys(gaps)), payload))
                except (ValueError, OSError, IndexError, struct.error) as error:
                    issue(folder, error)
            if not found:
                issue("", "未找到支持的库记录")
    except (ValueError, OSError, IndexError, struct.error, TypeError) as error:
        issue("", error)


def sync(db, root, revision, prune=False, rebuild=False, module=None):
    if module is None:
        import olefile as module
    if not revision.strip():
        raise ValueError("请提供实际库版本")
    paths = {p.relative_to(root).as_posix(): p for p in root.rglob("*")
             if p.suffix.lower() in SUFFIXES and p.is_file() and not p.is_symlink()}
    if not paths:
        raise ValueError("没有发现库，原索引保持不变")
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("PRAGMA user_version").fetchone()[0]:
            for ddl in DDL:
                db.execute(ddl)
            db.execute(f"PRAGMA user_version={SCHEMA}")
        old = dict(db.execute("SELECT path,sha256 FROM files"))
        missing = old.keys() - paths.keys()
        if missing and not prune:
            raise ValueError(f"缺少 {len(missing)} 份旧文件。核准目录和删除记录后再用 --prune 同步")
        for path in missing:
            db.execute("DELETE FROM files WHERE path=?", (path,))
        changed = 0
        for key in sorted(paths):
            data = paths[key].read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if old.get(key) == digest and not rebuild:
                db.execute("UPDATE files SET revision=? WHERE path=?", (revision, key))
                continue
            changed += 1
            db.execute("DELETE FROM files WHERE path=?", (key,))
            db.execute("INSERT INTO files VALUES (?,?,?)", (key, digest, revision))
            ingest(db, key, data, module)
    return dict(parsed=changed, unchanged=len(paths)-changed, removed=len(missing))


def measure(db, root, item_id, number):
    """Read one embedded STEP in memory and measure the source geometry, before AD transforms."""
    import olefile
    import cadquery as cq
    from OCP.BRepBndLib import BRepBndLib
    from OCP.Bnd import Bnd_Box

    row = db.execute("SELECT * FROM items JOIN files USING(path) WHERE id=? AND kind='pcb'",
                     (item_id,)).fetchone()
    if not row:
        raise ValueError("没有对应封装")
    root = root.resolve()
    path = (root / row["path"]).resolve()
    if root not in path.parents:
        raise ValueError("路径超出库目录")
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != row["sha256"]:
        raise ValueError("版本已变，请先同步")
    models = json.loads(row["details"])["models"]
    if not 1 <= number <= len(models) or "stream" not in models[number-1]:
        raise ValueError("请指定可用的内嵌模型序号，从 1 起")
    model = models[number-1]
    if row["member"]:
        with olefile.OleFileIO(io.BytesIO(source)) as container:
            source = unpack(container.openstream(row["member"]).read())
    with olefile.OleFileIO(io.BytesIO(source)) as lib:
        stream = "Library/Models/" + str(model["stream"])
        step = unpack(b"\x02" + lib.openstream(stream).read())
    if b"ISO-10303-21;" not in step[:200]:
        raise ValueError("流未识别为 STEP")
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "body.step"
        file.write_bytes(step)
        shape = cq.Compound.makeCompound(cq.importers.importStep(str(file)).vals())
        if not shape.isValid() or not shape.Solids():
            raise ValueError("STEP 未读取到有效实体")
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(shape.wrapped, box, False, False)
        coords = box.Get()
    return dict(id=item_id, revision=row["revision"], sha256=row["sha256"], model=model,
                raw_bbox_mm=coords, raw_size_mm=[round(b-a, 6) for a, b in zip(coords[:3], coords[3:])],
                note="原始 STEP 包络，未应用 AD 旋转、偏移和安装公差")


def report(db):
    summary = {}
    for table in ("files", "items", "issues"):
        summary[table] = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    summary["by_kind"] = dict(db.execute("SELECT kind,count(*) FROM items GROUP BY kind"))
    summary["by_state"] = dict(db.execute("SELECT state,count(*) FROM items GROUP BY state"))
    summary["with_gaps"] = db.execute("SELECT COUNT(*) FROM items WHERE gaps<>''").fetchone()[0]
    summary["first_issues"] = [dict(row) for row in db.execute("SELECT * FROM issues LIMIT 20")]
    return summary


def export_index(db, dest, *, integrated=False):
    """Export one inventory. A footprint's identity includes its IntLib member."""
    revisions = [row[0] for row in db.execute("SELECT DISTINCT revision FROM files")]
    if len(revisions) != 1 or not re.fullmatch(r"[0-9a-f]{40}", revisions[0]):
        raise ValueError("发布索引需要单一完整的源库 Git 提交号")
    if db.execute("SELECT 1 FROM issues LIMIT 1").fetchone():
        raise ValueError("库读取有错误，请先用 report 核对")
    rows, seen, members = [], set(), set()
    suffix = "%.intlib" if integrated else "%.pcblib"
    for path, member, name, details, gaps in db.execute("""
            SELECT path,member,name,details,gaps FROM items
            WHERE kind='pcb' AND lower(path) LIKE ? ORDER BY path,member,id""", (suffix,)):
        if (integrated and not member.lower().endswith(".pcblib")) or (not integrated and member):
            raise ValueError(f"封装库成员路径异常 {path} / {member}")
        key = (path, member, name) if integrated else (path, name)
        if ("未知实体格式" in gaps or "字符编码待核" in gaps
                or any(not s.strip() or re.search(r"[\x00-\x1f\ufffd]", s) for s in key)):
            raise ValueError(f"封装未可靠解析 {key}")
        if key in seen:
            raise ValueError(f"同一库成员内封装重复 {key}")
        seen.add(key)
        members.add((path, member))
        # Text primitives can contain leftover MODELID bytes. Only count body fields.
        data = json.loads(details)
        models = data.get("models") if isinstance(data, dict) else None
        if not isinstance(models, list) or not all(isinstance(m, dict) for m in models):
            raise ValueError(f"封装模型记录异常 {key}")
        markers = sum(bool(m.get("MODELID")) for m in models)
        rows.append((*key, markers, revisions[0]))
    if not rows:
        raise ValueError("未找到 IntLib 内的 PCB 封装" if integrated else "未找到独立 PcbLib 封装")
    source = ("LibraryPath", "Member") if integrated else ("LibraryPath",)
    with dest.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow((*source, "Footprint", "ModelIDMarkers", "SourceRev"))
        writer.writerows(rows)
    stats = dict(files=len({p for p, _ in members}), footprints=len(rows), revision=revisions[0])
    if integrated:
        stats["members"] = len(members)
    return stats


def m1_review(db, dest):
    def cell(value):
        value = str(value)
        return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value

    total = bodies = 0
    with dest.open("x", encoding="utf-8-sig", newline="") as f:
        csvout = csv.writer(f)
        csvout.writerow(["ID","来源路径","集成库成员","封装","M1 实体数","模型名称或 ID",
                         "核查提示","迁移复核","处理证据","源文件 SHA256","源修订"])
        for item in db.execute("""SELECT * FROM items JOIN files USING(path)
                                   WHERE kind='pcb' ORDER BY path,member,name,id"""):
            models = [m for m in json.loads(item["details"]).get("models", [])
                      if m.get("V7_LAYER") == "MECHANICAL1"]
            if not models:
                continue
            total += 1
            bodies += len(models)
            names = [m.get("MODEL.NAME") or m.get("MODELID") or "未命名" for m in models]
            csvout.writerow(map(cell, [item["id"],item["path"],item["member"],item["name"],
                                      len(models)," | ".join(names),item["gaps"],"待核","",
                                      item["sha256"],item["revision"]]))
    return {"footprints":total, "bodies":bodies, "out":str(dest)}


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False, allow_nan=False))


def main(argv=None):
    parser = argparse.ArgumentParser(description="离线 AD 库缓存与逐项验收。只读源文件。")
    cmds = parser.add_subparsers(dest="action", required=True)
    update = cmds.add_parser("sync", help="扫描独立库及 IntLib，依赖 olefile")
    update.add_argument("root", type=Path)
    update.add_argument("db", type=Path)
    update.add_argument("--revision", required=True)
    update.add_argument("--prune", action="store_true", help="同步移除源库已删除的条目")
    update.add_argument("--rebuild", action="store_true", help="重读全部文件，并重置所有验收状态")
    query = cmds.add_parser("find", help="按完整名称或来源中的明确 MPN 精确检索")
    query.add_argument("db", type=Path)
    query.add_argument("name")
    query.add_argument("--kind", choices=["pcb", "sch"])
    query.add_argument("--details", action="store_true")
    cmds.add_parser("report", help="显示覆盖情况与读取错误").add_argument("db", type=Path)
    index = cmds.add_parser("export-index", help="从同一提交的数据库另存封装库索引")
    index.add_argument("db", type=Path)
    index.add_argument("output", type=Path)
    index.add_argument("--integrated", action="store_true", help="仅导出 IntLib 内的 PCB 封装，保留成员路径")
    m1 = cmds.add_parser("m1", help="另存可能占用 Mechanical 1 的 3D 实体清单")
    m1.add_argument("db", type=Path)
    m1.add_argument("output", type=Path)
    geometry = cmds.add_parser("measure", help="按需测量一个内嵌 STEP，另需 cadquery")
    geometry.add_argument("root", type=Path)
    geometry.add_argument("db", type=Path)
    geometry.add_argument("id", type=int)
    geometry.add_argument("--model", type=int, default=1, help="模型顺序，从 1 开始")
    review = cmds.add_parser("mark", help="记录单个库条目和受审料号的人工复核结论")
    review.add_argument("db", type=Path)
    review.add_argument("id", type=int)
    review.add_argument("state", choices=STATES)
    for field in ("sha256", "evidence", "mpn"):
        review.add_argument("--" + field, required=True)
    args = parser.parse_args(argv)
    try:
        path = args.db.resolve()
        if path.suffix.lower() not in {".db", ".sqlite", ".sqlite3"}:
            raise ValueError("请指定独立的 .sqlite 或 .db 文件")
        mode = {"sync": "rwc", "mark": "rw"}.get(args.action, "ro")
        if args.action == "sync" and args.root.resolve() in path.parents:
            raise ValueError("数据库请放在源库目录之外")
        db = sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if (version, tables) != (SCHEMA, {"files", "items", "issues", "sqlite_sequence"}):
                if version or tables or args.action != "sync":
                    raise ValueError("请使用此工具创建的对应版本数据库")
            if args.action == "sync":
                stats = sync(db, args.root, args.revision, args.prune, args.rebuild)
                stats.update(report(db))
                emit(stats)
                return int(bool(stats["issues"]))
            if args.action == "report":
                stats = report(db)
                emit(stats)
                return int(bool(stats["issues"]))
            if args.action == "export-index":
                emit(export_index(db, args.output, integrated=args.integrated))
                return 0
            if args.action == "m1":
                emit(m1_review(db, args.output))
                return 0
            if args.action == "measure":
                emit(measure(db, args.root, args.id, args.model))
                return 0
            if args.action == "mark":
                if any(not x.strip() or x.strip().upper() in {"?", "TBD", "-", "待核"}
                       for x in (args.evidence, args.mpn)):
                    raise ValueError("须给出明确料号和复核依据")
                with db:
                    res = db.execute("""UPDATE items SET state=?,evidence=?,reviewed_mpn=?,
                        reviewed_revision=(SELECT revision FROM files WHERE files.path=items.path)
                        WHERE id=? AND path IN (SELECT path FROM files WHERE sha256=?)""",
                        (args.state, args.evidence, args.mpn, args.id, args.sha256))
                    if res.rowcount != 1:
                        raise ValueError("条目或内容摘要已变化，请重新查库")
                emit(dict(id=args.id, state=args.state, mpn=args.mpn))
                return 0
            if not args.name.strip():
                raise ValueError("检索内容为空")
            rows = db.execute("""SELECT * FROM items JOIN files USING(path)
                WHERE (name=? COLLATE NOCASE OR mpn=? COLLATE NOCASE)
                AND (? IS NULL OR kind=?) ORDER BY path,member,id""",
                (args.name, args.name, args.kind, args.kind))
            found = False
            for row in rows:
                found = True
                item = dict(row)
                details = item.pop("details")
                if args.details:
                    item.update(json.loads(details))
                emit(item)
            return int(not found)
        finally:
            db.close()
    except ImportError:
        parser.error("sync、measure 需要 olefile 0.47，measure 另需 cadquery 和 OCP")
    except (ValueError, OSError, RuntimeError, sqlite3.Error, zlib.error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
