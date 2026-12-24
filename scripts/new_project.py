"""Create a draft work area next to AD source files. Never fabricate CAD files."""
import argparse
import re
from pathlib import Path
import shutil
from plan_review import checks, save, topics

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def component(value):
    invalid = re.search(r'[<>:"/\\|?*\x00-\x1f]', value)
    reserved = re.match(r"(?i)^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\.|$)", value)
    if invalid or reserved or not value.strip() or value[-1] in (".", " "):
        raise argparse.ArgumentTypeError(f"请用适合 Windows 的单个目录名 {value!r}")
    return value


def create(root, rev, variant, chosen):
    rows = checks(chosen)
    values = {"board": component(root.name), "rev": rev, "variant": variant,
              "topics": ", ".join(sorted(chosen))}
    root.mkdir(parents=True, exist_ok=False)
    review = root / "Review"
    release = review / rev / variant
    outputs = root / "Outputs" / rev / variant
    pin_template = review / "pins" / "_template"
    for directory in (root / "AD", root / "Library/Documents", root / "Library/Models/RLC",
                      release, pin_template, *(outputs / name for name in
                      ("Fab", "Assembly", "IBOM", "Evidence"))):
        directory.mkdir(parents=True, exist_ok=True)
    for src in (ASSETS / "project").glob("*.csv"):
        dest = release if src.name == "assembly.csv" else review
        shutil.copyfile(src, dest / src.name)
    shutil.copyfile(ASSETS / "knowledge/mechanical_layers.csv", review / "layer-plan.csv")
    shutil.copyfile(ASSETS / "project/layers.csv", review / "library-layers.csv")
    for src in (ASSETS / "pins").glob("*.csv"):
        shutil.copyfile(src, pin_template / src.name)
    save(rows, release / "checks.csv")
    shutil.copyfile(ASSETS / "nets/endpoints.csv", release / "expected.csv")
    shutil.copyfile(ASSETS / "release/manifest.csv", release / "manifest.csv")
    folders = ["placement", "routing", "silkscreen", "fabrication"]
    if "power" in chosen:
        folders.append("power")
    if "rf" in chosen:
        folders.extend(("rf", "clearance"))
        (outputs / "RF").mkdir()
    for folder in folders:
        (release / folder).mkdir()
        for src in (ASSETS / folder).glob("*.csv"):
            shutil.copyfile(src, release / folder / src.name)
    for dest in (root / "START.md", release / "review.md"):
        content = (ASSETS / "project" / dest.name).read_text(encoding="utf-8")
        content = re.sub(r"\{\{(board|rev|variant|topics)\}\}", lambda m: values[m[1]], content)
        dest.write_text(content, encoding="utf-8")
    print(f"已建立开工资料 {root / 'START.md'}")
    print(f"逐位号装配表 {release / 'assembly.csv'}")
    print("尚未创建 AD 原生文件。请在 AD 编辑器创建或导入受控工程。")


def main():
    p = argparse.ArgumentParser(description="初始化全新 PCB 工作目录，拒绝覆盖已有目录")
    p.add_argument("folder", type=Path, help="新目录名即板号")
    p.add_argument("--rev", type=component, default="A", help="硬件修订，默认 A")
    p.add_argument("--variant", type=component, default="Base", help="变体目录名，默认 Base")
    p.add_argument("--topics", type=topics, default="base",
                   help="逗号分隔专项 power,mcu,usb,bus,analog,rf,emc,highspeed,safety 或 all，默认 base")
    args = p.parse_args()
    try:
        create(args.folder.expanduser().absolute(), args.rev, args.variant, args.topics)
    except FileExistsError:
        p.error("目标已存在，未覆盖。现有工程应按需单独补充模板")
    except (ValueError, argparse.ArgumentTypeError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
