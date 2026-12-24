"""Draw offline inspection views. Never output manufacturing layers or a purported iBOM."""
from html import escape
import math
from board_data import xy, ends, pt, number


def svg(board, changes, bottom, blocked):
    edges = [ends(t) for t in board["outline"]]
    points = [p for e in edges for p in e]
    left,right = min(p.real for p in points),max(p.real for p in points)
    low,high = min(p.imag for p in points),max(p.imag for p in points)
    width,height = right-left,high-low
    if min(width,height) <= 0:
        raise ValueError("无有效外框尺寸")
    side = "B" if bottom else "F"
    def x(p):
        return right-p.real if bottom else p.real-left
    def y(p):
        return high-p.imag
    def point(p):
        return f"{x(p):.6f},{y(p):.6f}"
    def path(ring):
        return "M"+" L".join(point(a) for a,b in ring)+" Z"
    def label(p, text, color="#f4f7ec",size=1.05):
        out.append(f'<text x="{x(p)}" y="{y(p)}" fill="{color}" font-size="{size}" '
                   f'text-anchor="middle" font-family="sans-serif">{escape(text)}</text>')
    def wire(a,b,w,stroke):
        out.append(f'<path d="M{point(a)} L{point(b)}" stroke="{stroke}" fill="none" stroke-width="{w}"/>')
    def disk(z,r,color):
        out.append(f'<circle cx="{x(z)}" cy="{y(z)}" r="{r}" fill="{color}"/>')
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1 -1 {width+2} {height+4}" stroke-linecap="round">',
           '<title>离线几何预览 · '+side+'</title>']
    rings = {}
    for r in board.get("contours",[]):
        rings.setdefault(r["Contour"],[]).append(ends(r))
    shape = " ".join(map(path,rings.values())) if rings else path(edges)
    out.append(f'<path d="{shape}" fill="#103843" stroke="#79aba7" fill-rule="evenodd" stroke-width="0.12"/>')
    for box in blocked:
        l,b,r,t = map(number,box)
        a = point(complex(l,t))
        out.append(f'<path d="M{a} H{x(complex(r,b))} V{y(complex(r,b))} H{x(complex(l,t))} Z" '
                   'fill="#f07b6e" fill-opacity=".13" stroke="#f69a86" '
                   'stroke-width=".09" stroke-dasharray=".33 .3"/>')
    for r in board["tracks"]:
        if r["Layer"]==side:
            wire(*ends(r),r["Width_mm"],"#f19759" if not bottom else "#89b8ff")
    for r in board["arcs"]:
        if r["Layer"] != side:
            continue
        span = (r["End_deg"]-r["Start_deg"])%360 or 360
        steps = max(2,math.ceil(span/6))
        line = []
        for i in range(steps+1):
            a = math.radians(r["Start_deg"]+span*i/steps)
            line.append(point(xy(r)+r["Radius_mm"]*complex(math.cos(a),math.sin(a))))
        out.append(f'<polyline points="{" ".join(line)}" stroke="#74b3cd" fill="none" stroke-width="{r["Width_mm"]}"/>')
    for v in board["vias"]:
        disk(xy(v),v["Diameter_mm"]/2,"#e3b46a")
        disk(xy(v),v["Hole_mm"]/2,"#051f26")
    for r in board["pads"]:
        if r["Layer"] not in (side,"M"):
            continue
        z,w,h = xy(r),r["Width_mm"],r["Height_mm"]
        ang = r["Rotation_deg"]*(1 if bottom else -1)
        title = escape(r["Ref"]+"."+r["Pad"]+" · "+r["Net"])
        out.append(f'<rect x="{x(z)-w/2}" y="{y(z)-h/2}" width="{w}" height="{h}" fill="#efce8e" '
                   f'transform="rotate({ang} {x(z)} {y(z)})"><title>{title}</title></rect>')
        if r["Hole_mm"]:
            disk(z,r["Hole_mm"]/2,"#051f26")
        if r["Pad"] in ("1","A1","+","K"):
            disk(z,min(w,h)*.16,"#9f303d")
    for c in board["components"]:
        if c["Side"]==side:
            label(xy(c),c["Ref"],size=max(.55,min(width/52,1.15)))
    for op in changes:
        green = "#67f5a4"
        if op[0]=="VIA":
            disk(pt(op[2:4]),op[5]/2,green)
            disk(pt(op[2:4]),op[4]/2,"#051f26")
        elif op[0]=="TRACK" and op[2]==side:
            wire(pt(op[8:10]),pt(op[10:12]),op[7],green)
        elif op[0]=="MOVE" and op[2]==side:
            wire(pt(op[3:5]),pt(op[6:8]),.12,green)
            label(pt(op[6:8]),op[1],green)
    label(complex((left+right)/2,low-1.8),("BOTTOM / mirrored" if bottom else "TOP")+
          "   •   REVIEW ONLY   •   mm", "#4f7382", min(width/30,1))
    return "\n".join(out+["</svg>"])


def render(folder, board, report):
    changes, issues, counts = report["proposals"], report["issues"], report["counts"]
    goals = report["input_goals"]
    def names(values):
        return escape("、".join(values)) if values else "未指定，未检查"
    def measure(val):
        return f"{val:g}" if val is not None else "—"
    notes = []
    moves = [op for op in changes if op[0]=="MOVE"]
    for op in moves:
        notes.append(f"{escape(op[1])} 原点 ({op[3]:g}, {op[4]:g}) → ({op[6]:g}, {op[7]:g}) mm")
    if report["track_reduction_mm"]:
        nets = sorted(set(op[1] for op in changes if op[0]=="TRACK"))
        notes.append(f'{names(nets)} 所选线段合计缩短 {report["track_reduction_mm"]:.2f} mm')
    coverage = report["stitch_coverage"]
    if coverage:
        n = sum(r["proposed"] for r in coverage)
        missed = sum(r["skipped"] for r in coverage)
        notes.append(f"GND 建议新增 {n} 孔，跳过 {missed} 个位置")
    details = "".join(f"<li>{note}</li>" for note in notes)
    summary = f"<ul>{details}</ul>" if details else ""
    if coverage:
        rows = "".join(f"""<tr><td>{r['start']} → {r['end']}</td>
<td>{measure(r['pitch_mm'])}</td><td>{r['proposed']} / {r['skipped']}</td>
<td>{measure(r['max_candidate_pitch_mm'])}</td>
<td>{measure(r['first_offset_mm'])} / {measure(r['last_offset_mm'])}</td></tr>""" for r in coverage)
        summary += f"""<div class="scroll"><table><thead><tr><th>GND 区间 (mm)</th><th>试排间距</th>
<th>建议 / 跳过</th><th>最大中心距</th><th>首 / 尾空档</th></tr></thead>{rows}</table></div>
<p>各段只计新增候选，不含原有孔。横线表示数据不足。须核实区段间空档、禁区和重铺后实铜。</p>"""
    if summary:
        summary = '<section><h2>候选改动 · 尚未应用</h2>'+summary+'</section>'
    if "changed_rows" in report:
        summary += f'<section><a href="delta.csv">前后记录差异 · {report["changed_rows"]} 组</a></section>'
    views = []
    for bottom in [False,True]:
        drawing = svg(board,changes,bottom,goals.get("blocked",[]))
        (folder/("bottom.svg" if bottom else "top.svg")).write_text(drawing,encoding="utf-8")
        views.append(drawing)
    items = "".join(f'<tr><td>{escape(key)}</td><td>{escape(text)}</td></tr>' for key,text in issues)
    stats = "".join(f'<div>{key}<strong>{value}</strong></div>' for key,value in counts.items())
    source = escape(board["info"]["Board"])
    doc = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>离线检查 · {source}</title><style>
body{{font:16px/1.6 system-ui;background:#edf4f2;color:#183947;max-width:1160px;margin:auto;padding:22px}}
header,section{{padding:20px 24px;border-radius:14px;background:white;margin:16px 0}}header{{background:#103843;color:white}}
small{{color:#82d6c0;letter-spacing:2px}}h1,h2{{margin:4px 0}}h2{{font-size:19px}}
nav,main{{display:flex;gap:20px;flex-wrap:wrap}}nav div{{flex:1;min-width:72px}}strong{{display:block;font-size:24px}}
article{{flex:1;min-width:min(100%,360px)}}svg,table{{width:100%}}td{{border-top:1px solid #dbe7e5;padding:8px;vertical-align:top}}
th{{text-align:left;font-weight:550;padding:8px}}.scroll{{overflow:auto}}.scroll table{{min-width:680px}}
td:first-child{{color:#995526}}body{{overflow-wrap:anywhere}}table{{border-collapse:collapse}}code{{overflow-wrap:anywhere}}a{{color:#116762}}
</style><header><small>ALTIUM PCB / OFFLINE REVIEW</small><h1>{source}</h1><nav>{stats}</nav></header>
<section><h2>位置与路径预览</h2>绿色为建议，红色虚线为指定禁区，金色为焊盘包络，红点标记 1、A1、+ 或 K。右图为底面镜像。
<main><article>{views[0]}</article><article>{views[1]}</article></main>
未绘制实际铺铜、阻焊、器件轮廓或完整孔槽。请用 AD 检查真实连通性和装配方向。此图仅供评审。</section>
{summary}
<section><h2>复核记录</h2><p>方向核对　{names(report["orientation"])}　 · 　芯片首段　{names(report["launches"])}</p><table>{items}</table><p>只检查已提供的数据和目标。未执行 AD 的 ERC、DRC、实物装配或制造放行。</p>
<a href="report.json">检查明细与候选</a> · <a href="actual.csv">坐标</a> · <a href="actual-nets.csv">已知端点</a> · <a href="unmapped.csv">待核端点</a>
<p>快照 <code>{escape(board["info"]["SnapshotId"])}</code></p></section></html>"""
    (folder/"review.html").write_text(doc,encoding="utf-8")
