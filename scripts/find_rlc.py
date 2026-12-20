"""Look up a source footprint in the pinned R/C/L snapshot, without editing AD data."""
import argparse
import csv
import hashlib
import math
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / "assets/knowledge/rlc_catalog.csv"
USABLE = {"CANDIDATE", "CHECK_HEIGHT"}
DIMS = ("RawX_mm", "RawY_mm", "RawZ_mm")


def catalog():
    with CATALOG.open(encoding="utf-8-sig", newline="") as f:
        data = list(csv.DictReader(f, strict=True))
    required = {"Library", "SourceFootprint", "ModelID", "ModelRev", "LibrarySHA256",
                "Status", "Note", "LibraryHeight_mm", "Family", "EmbeddedSTEP", *DIMS}
    if not data or any(None in row or None in row.values() or not required <= row.keys()
                       or Path(row["Library"]).name != row["Library"] for row in data):
        raise ValueError("标准库索引缺失或格式错误")
    return data


def reference(entry):
    return entry["Library"] + "#" + entry["SourceFootprint"]


def verify_files(data, folder):
    hashes = {row["Library"]: row["LibrarySHA256"] for row in data}
    errors = 0
    for name, digest in sorted(hashes.items()):
        path = folder / name
        if not path.is_file():
            result = "缺少文件"
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            result = "与固定版本不同，重新核对来源及模型"
        else:
            print(f"[一致] {name}")
            continue
        print(f"[复核] {name}  {result}")
        errors += 1
    return int(bool(errors))


def lookup(data, name):
    matches = [r for r in data if r["SourceFootprint"] == name]
    if not matches:
        print(f"[未收录] {name}  请用完整源封装名，禁止按数字模糊匹配")
        return 1
    for row in matches:
        print(f"[{row['Status']}] {reference(row)}  {row['Note']}")
        if row["ModelID"]:
            print(f"  {row['EmbeddedSTEP']}  ModelID {row['ModelID']}")
            print(f"  原始 STEP XYZ {' × '.join(row[d] for d in DIMS)} mm，库 Height {row['LibraryHeight_mm']} mm")
    print(f"ModelRev {matches[0]['ModelRev']}  尚需逐料号核对及 AD 验证")
    return int(len(matches) != 1 or matches[0]["Status"] != "CANDIDATE")


def check_selection(data, row, model, dims, issue):
    """Check only unchanged standard bodies in their source orientation."""
    matches = [r for r in data if row["ModelRef"] == reference(r)]
    if len(matches) != 1 or matches[0]["Status"] not in USABLE:
        issue("无唯一可用的标准来源，复核原库条目或记录有据的例外")
        return
    source = matches[0]
    if row["Selection"] != "USER_PCBLIB" or model["BodyKind"] != "STEP":
        issue("三库中的标准绑定须为 USER_PCBLIB 和 STEP")
    if any(row[k] != source[k] for k in ("Family", "ModelID", "ModelRev")):
        issue("类别、模型 ID 或版本与指定三库不符")
    if any(r["SourceFootprint"] == row["Footprint"] for r in data) and row["Footprint"] != source["SourceFootprint"]:
        issue("项目沿用标准封装名但引用了另一个条目")
    x, y, low, high = dims
    if not all(math.isclose(length, float(source[key]), abs_tol=1e-5)
               for key, length in zip(DIMS, (x, y, high - low))):
        issue("包络与原始标准模型不一致，请核对轴向、尺寸及模型修订")
    if source["Status"] == "CHECK_HEIGHT":
        print(f"[高度复核] {row['ModelRef']}  {source['Note']}")


def main():
    parser = argparse.ArgumentParser(description="只读查询历史版本的三套 R/C/L 库或比对原文件 SHA-256")
    parser.add_argument("footprint", nargs="?", help="完整源封装名，例如 RES_0603")
    parser.add_argument("--verify-dir", type=Path, help="存放三套原始 PcbLib 的本地目录")
    args = parser.parse_args()
    if bool(args.footprint) == bool(args.verify_dir):
        parser.error("请指定源封装名或 --verify-dir 目录，二选一")
    try:
        data = catalog()
        if args.verify_dir:
            return verify_files(data, args.verify_dir)
        return lookup(data, args.footprint)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
