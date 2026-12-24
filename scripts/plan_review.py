"""Build a combined, version-specific review worksheet from independent topics."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPTIONAL = ("power", "mcu", "usb", "bus", "analog", "rf", "emc", "highspeed", "safety")
FIELDS = ["ID", "Topic", "Stage", "DesignAction", "FailureExample", "Verification", "Guide"]
NOTES = ["Target", "SourceAndRevision", "Observed", "Evidence", "Status", "Retest"]


def topics(text):
    chosen = {word.strip().lower() for word in text.split(",")}
    if "all" in chosen:
        chosen.remove("all")
        chosen.update(OPTIONAL)
    invalid = chosen - set(OPTIONAL) - {"base"}
    if invalid:
        raise argparse.ArgumentTypeError(f"未知模块 {sorted(invalid)}。可选 base,all," + ",".join(OPTIONAL))
    return chosen | {"base"}


def checks(chosen):
    with (ROOT / "assets/knowledge/checks.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != FIELDS:
            raise ValueError("规则表头不符")
        known = set()
        rows = []
        for row in reader:
            if (None in row or not all(row.values()) or row["ID"] in known
                    or row["Topic"] not in topics("all")
                    or not (ROOT / "references" / (row["Guide"] + ".md")).is_file()):
                raise ValueError(f"检查库第 {reader.line_num} 行不完整或引用缺失")
            known.add(row["ID"])
            if row["Topic"] in chosen:
                rows.append(dict(row, Status="待验证"))
    if chosen != {r["Topic"] for r in rows}:
        raise ValueError("缺少所选模块的检查内容")
    return rows


def save(rows, path):
    with path.open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS + NOTES)
        writer.writeheader()
        writer.writerows(rows)
    print(f"已生成 {len(rows)} 个待核项 | {path}")


def main():
    p = argparse.ArgumentParser(description="合并通用和专项检查，供改版或首次开工")
    p.add_argument("--topics", default="base", type=topics, help="以逗号分隔 " + ",".join(OPTIONAL) + " 或 all")
    p.add_argument("--out", type=Path, help="另存新的 CSV，默认仅显示")
    args = p.parse_args()
    try:
        rows = checks(args.topics)
        if args.out:
            save(rows, args.out)
        else:
            for r in rows:
                print("{ID} {Stage} | {DesignAction} | 易错 {FailureExample} | 核查 {Verification} | references/{Guide}.md".format(**r))
    except (ValueError, OSError, csv.Error) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
