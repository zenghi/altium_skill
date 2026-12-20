"""Search the pinned altium_lib standalone PcbLib inventory. No network needed."""
import argparse
import csv
from pathlib import Path

INDEX = Path(__file__).resolve().parents[1] / "assets/knowledge/altium_lib.csv"


def search(query, exact=False):
    key = query.strip().casefold()
    if not key:
        raise ValueError("请提供料号或封装关键词")
    with INDEX.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            name = row["Footprint"].casefold()
            if name == key or (not exact and (key in name or key in row["LibraryPath"].casefold())):
                yield row


def main():
    parser = argparse.ArgumentParser(description="检索 zenghi/altium_lib 独立封装库快照")
    parser.add_argument("query")
    parser.add_argument("--exact", action="store_true", help="仅匹配完整封装名，忽略大小写")
    args = parser.parse_args()
    try:
        hits = list(search(args.query, args.exact))
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        parser.error(str(exc))
    for row in hits:
        print("{LibraryPath} | {Footprint} | 模型 ID 标记 {ModelIDMarkers} | {SourceRev}".format(**row))
    print(f"候选 {len(hits)} 条。仍须核对实际版本、极性、首脚与 3D。缺项请继续查自有 IntLib。")
    return int(not hits)


if __name__ == "__main__":
    raise SystemExit(main())
