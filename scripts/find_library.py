"""Search the paired standalone and integrated altium_lib snapshots offline."""
import argparse
import csv
from pathlib import Path
import re

INDEX = Path(__file__).resolve().parents[1] / "assets/knowledge/altium_lib.csv"
INTLIB_INDEX = INDEX.with_name("altium_intlib.csv")
SOURCES = ("standalone", "integrated", "all")


def load_indexes(folder=None):
    """Validate both tables before returning any candidates, even for a filtered query."""
    revision = None
    tables = {}
    for source, path in (("standalone", INDEX), ("integrated", INTLIB_INDEX)):
        if folder is not None:
            path = folder / path.name
        if not path.is_file():
            raise ValueError(f"缺少封装索引 {path.name}，请同步更新两份索引")
        fields = ["LibraryPath", "Footprint", "ModelIDMarkers", "SourceRev"]
        if source == "integrated":
            fields.insert(1, "Member")
        rows = []
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            if reader.fieldnames != fields:
                raise ValueError(f"{path.name} 索引表头不符")
            for row in reader:
                if (None in row or not all(v and v.strip() for v in row.values())
                        or not re.fullmatch(r"[0-9]+", row["ModelIDMarkers"])
                        or not re.fullmatch(r"[0-9a-f]{40}", row["SourceRev"])):
                    raise ValueError(f"{path.name} 第 {reader.line_num} 行索引字段无效")
                if revision is None:
                    revision = row["SourceRev"]
                elif revision != row["SourceRev"]:
                    raise ValueError(f"{path.name} 第 {reader.line_num} 行版本不一致，请同步更新两份索引")
                rows.append(row)
        if not rows:
            raise ValueError(f"{path.name} 索引为空")
        tables[source] = rows
    return tables


def search(query, exact=False, source="all"):
    key = query.strip().casefold()
    if not key:
        raise ValueError("请提供料号或封装关键词")
    if source not in SOURCES:
        raise ValueError("来源必须为 standalone、integrated 或 all")
    for kind, rows in load_indexes().items():
        if source not in ("all", kind):
            continue
        for row in rows:
            name = row["Footprint"].casefold()
            if name == key or (not exact and (key in name or key in row["LibraryPath"].casefold()
                                               or key in row.get("Member", "").casefold())):
                yield row


def main(argv=None):
    parser = argparse.ArgumentParser(description="离线检索 zenghi/altium_lib 的 PcbLib 和 IntLib 封装")
    parser.add_argument("query")
    parser.add_argument("--exact", action="store_true", help="仅匹配完整封装名，忽略大小写")
    parser.add_argument("--source", choices=SOURCES, default="all",
                        help="standalone 独立库，integrated 集成库，默认 all 先列独立库")
    args = parser.parse_args(argv)
    try:
        hits = list(search(args.query, args.exact, args.source))
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        parser.error(str(exc))
    for row in hits:
        path = row["LibraryPath"]
        if "Member" in row:
            path += " > " + row["Member"]
        print(f"{path} | {row['Footprint']} | 模型 ID 标记 {row['ModelIDMarkers']} | {row['SourceRev']}")
    print(f"候选 {len(hits)} 条。仍须核对实际版本、极性、首脚与 3D。")
    return int(not hits)


if __name__ == "__main__":
    raise SystemExit(main())
