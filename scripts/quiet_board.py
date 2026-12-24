"""Offline review and planning. No AD process is started or controlled."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import struct

from read_ad import extract
from board_data import load, exports, write, evidence
from board_plan import Planner
from board_review import inspect_board
from board_view import render
from launches import scan


def plan_bytes(info, ops):
    if not re.fullmatch("[0-9]{17}",info["SnapshotId"]) or info["Source"] != "AD":
        raise ValueError("只接受本机原生快照")
    if not info["Board"].lower().endswith(".work.pcbdoc") or not 1 <= len(ops) <= 500:
        raise ValueError("必须有有效候选并使用 .work.PcbDoc 副本")
    # Never allow a ref or a net name to introduce an additional plan record.
    rows = [["ADPLAN1",info["SnapshotId"]]] + ops
    lines = []
    for row in rows:
        cells = [f"{x:.8f}" if isinstance(x,float) else str(x) for x in row]
        if any(not re.fullmatch("[ -~]+",x) or not x.strip() for x in cells):
            raise ValueError("原生操作仅接受可打印 ASCII 位号和网名")
        lines.append("\t".join(cells))
    return ("\r\n".join(lines)+"\r\n").encode("ascii")


def delta(current, old):
    rows = []
    for key in ("Board","Frame","OriginX_mm","OriginY_mm","Source"):
        if current["info"].get(key) != old["info"].get(key):
            raise ValueError("前后快照板名、原点、坐标系或采集方式不同")
    for name in ("components","pads","tracks","arcs","vias","outline","contours","polygons","rules"):
        def group(snapshot):
            return Counter(tuple((k,v) for k,v in r.items() if k != "Id") for r in snapshot.get(name,[]))
        a,b = group(old),group(current)
        for verb, records in (("-",a-b),("+",b-a)):
            for row,n in records.items():
                rows.append([name,verb,n,json.dumps(dict(row),ensure_ascii=False)])
    return rows


def evaluate(source, out, goals=None, previous=None, prepare=False, encoding="gbk"):
    if out.exists() or (source.is_dir() and source.resolve() in out.resolve().parents):
        raise ValueError("用独立的全新输出目录，不能写入快照")
    if source.is_file():
        snap = out/"snapshot"
        extract(source,snap,encoding)
        if source.suffix.lower()==".schdoc":
            (out/"README.txt").write_text("已提取符号、引脚、标签和参数。原始坐标。须另核编译网表、ERC 和跨页关系。",encoding="utf-8")
            return 0
    else:
        snap = source
    board = load(snap)
    info = board["info"]
    goals = goals if goals is not None else {}
    if goals:
        if set(goals) - set("board snapshot_id frame orientation chips blocked clearance_mm edge_mm stitch moves routes unmapped_evidence".split()):
            raise ValueError("目标有未知字段")
        if (goals["board"],goals["snapshot_id"],goals["frame"]) != (info["Board"],info["SnapshotId"],info["Frame"]):
            raise ValueError("目标文件不属于当前板、快照或坐标系")
    if info.get("UnresolvedRefs") and any(goals.get(k) for k in ("stitch","moves","routes")):
        raise ValueError("元件位号不明确，需 AD 原生数据后再规划变更")
    issues = inspect_board(board,goals)
    if info.get("UnresolvedRefs"):
        issues.append(("位号", "来源冲突、重复或缺失，请核对 AD 实际位号。"+info["UnresolvedRefs"]))
    issues.extend(scan(board,goals.get("chips", [])))
    blocking = list(issues)
    ops, coverage = [], []
    if any(goals.get(k) for k in ("stitch","moves","routes")):
        planner = Planner(board,goals)
        ops,notes = planner.plan(goals)
        coverage = planner.coverage
        issues.extend(notes)
    if previous:
        before = load(previous)
        if before["info"]["Source"] != info["Source"]:
            raise ValueError("前后快照需使用相同的采集方式")
        changes = delta(board,before)
    out.mkdir(parents=True,exist_ok=source.is_file())
    if previous:
        write(out/"delta.csv","Table Change Count Fields",changes)
    unmapped = exports(board,out)
    if unmapped:
        issues.append(("端点",f"{unmapped} 个空网、无位号或无脚号对象需查 unmapped.csv"))
        if not evidence(goals.get("unmapped_evidence")):
            blocking.append(issues[-1])
    counts = {"器件":len(board["components"]), "焊盘":len(board["pads"]),
              "线段":len(board["tracks"]), "过孔":len(board["vias"]),
              "待查":len(issues), "候选动作":len(ops)}
    reduced = sum(abs(complex(*op[3:5])-complex(*op[5:7])) -
                  abs(complex(*op[8:10])-complex(*op[10:12])) for op in ops if op[0]=="TRACK")
    report = dict(snapshot=info, stitch_coverage=coverage, track_reduction_mm=round(reduced,6), counts=counts, issues=issues, proposals=ops,
                  orientation=[o["ref"] for o in goals.get("orientation",[])],
                  launches=goals.get("chips",[]), input_goals=goals, production_verified=False)
    if previous:
        report["before"] = before["info"]
        report["changed_rows"] = len(changes)
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    render(out,board,report)
    if prepare:
        if source.is_file() or source.name != info["Board"]+".snapshot" or (source/"apply.lock").exists():
            raise ValueError("需对应原生工作副本的全新快照")
        if blocking:
            raise ValueError("预筛仍有待查项，请先复核 review.html")
        (out/"plan.tsv").write_bytes(plan_bytes(info,ops))
    return int(bool(issues))


def main(argv=None):
    p = argparse.ArgumentParser(description="不启动 AD，离线生成快照、坐标、端点、双面预览与候选变更")
    p.add_argument("source",type=Path,help="PcbDoc / SchDoc / ADSNAP1 快照目录")
    p.add_argument("out",type=Path,help="全新输出目录")
    p.add_argument("--intent",type=Path,help="独立方向、区域和位置约束 JSON")
    p.add_argument("--before",type=Path,help="前一版同坐标系快照目录")
    p.add_argument("--encoding",choices=["gbk","cp1252","utf-8"],default="gbk")
    p.add_argument("--prepare-plan",action="store_true",help="仅对原生 .work 板快照另存操作建议文件，不应用")
    p.add_argument("--quiet",action="store_true")
    a = p.parse_args(argv)
    try:
        g = None
        if a.intent:
            g = json.loads(a.intent.read_text(encoding="utf-8-sig"))
            if not isinstance(g,dict) or not g or a.source.suffix.lower()==".schdoc":
                raise ValueError("需要 PCB 目标对象")
        if a.source.suffix.lower()==".schdoc" and (a.before or a.prepare_plan):
            raise ValueError("原理图只支持清点")
        rc = evaluate(a.source,a.out,g,a.before,a.prepare_plan,a.encoding)
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, csv.Error,
            struct.error, OverflowError) as e:
        p.error(f"未完成检查，请勿使用部分结果。{e}")
    if not a.quiet:
        print(f"离线结果 {a.out}，{'有待复核项' if rc else '已处理'}，未启动 AD、未修改原工程。")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
