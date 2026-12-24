"""Generate isolated, review-only alternatives. No writes to the input or to AD."""
import math
from board_data import EPS, DBU, ends, xy, pt, fmt, number, segment_gap, inside, distance, evidence


def rectangle(box):
    x, y, u, v = map(number, box)
    if u <= x or v <= y:
        raise ValueError("禁区应为 [左,下,右,上]")
    a,b,c,d = complex(x,y),complex(u,y),complex(u,v),complex(x,v)
    return [(a,b),(b,c),(c,d),(d,a)]


def pad_radius(p):
    return max(math.hypot(p["Width_mm"],p["Height_mm"]),p["Hole_mm"])/2


class Planner:
    def __init__(self, board, goals):
        self.board = board
        self.edges = list(map(ends,board.get("contours") or board["outline"]))
        self.keepouts = [rectangle(b) for b in goals["blocked"]]
        self.gap = number(goals["clearance_mm"])
        self.edge = number(goals["edge_mm"])
        if not self.edges or self.gap < .15 or self.edge < .30:
            raise ValueError("缺板框或候选净距小于常规下限")
        self.extra = []
        self.changes = []
        self.coverage = []
        self.issues = []
        self.refs = {c["Ref"]:c for c in board["components"]}

    def blocked(self, a, b, radius, ignore=(), ref=None):
        if not inside(a,self.edges) or min(segment_gap(a,b,x,y) for x,y in self.edges) < radius + self.edge:
            return "板边或开窗"
        d = radius + self.gap
        for edges in self.keepouts:
            if inside(a,edges) or any(segment_gap(a,b,x,y) <= d for x,y in edges):
                return "禁区"
        for p in self.board["pads"]:
            if p["Ref"] != ref and distance(xy(p),a,b) < d+pad_radius(p):
                return "焊盘"
        for v in self.board["vias"]:
            if distance(xy(v),a,b) < d+v["Diameter_mm"]/2:
                return "已有过孔"
        for t in self.board["tracks"]:
            if t["Id"] not in ignore and segment_gap(a,b,*ends(t)) < d+t["Width_mm"]/2:
                return "已有线段"
        for arc in self.board["arcs"]:
            if distance(xy(arc),a,b) < d+arc["Width_mm"]/2+arc["Radius_mm"]:
                return "弧线包络"
        if any(segment_gap(a,b,x,y) < d+r for x,y,r in self.extra):
            return "其他候选"
        return ""

    def stitch(self, row):
        a, b = pt(row["start"]), pt(row["end"])
        pitch = number(row.get("pitch_mm", 3.0))
        hole, diam = number(row.get("hole_mm",.30)), number(row.get("diameter_mm",.50))
        if (row.get("net") != "GND" or not evidence(row["copper_evidence"])
                or hole < .30 or diam < .50 or diam-hole < .20-EPS
                or pitch < diam+self.gap or abs(b-a)/pitch > 5000):
            raise ValueError("仅在已确认上下同域 GND 的区间试算，检查孔环、节距和数量")
        ground_layers = {t["Layer"] for k in ("polygons","tracks","pads")
                         for t in self.board[k] if t["Net"] == "GND"}
        if not {"F","B"} <= ground_layers:
            raise ValueError("缺少两面 GND 对象，需在 AD 中另核地平面和同域实铜")
        steps = math.ceil(abs(b-a)/pitch)
        placed = []
        for i in range(steps+1):
            z = a+(b-a)*i/max(1,steps)
            reason = self.blocked(z,z,diam/2)
            if reason:
                self.issues.append(("GND "+str(fmt(z)), "跳过孔位，检查缝隙及实际连通性 / "+reason))
                continue
            self.extra.append((z,z,diam/2))
            self.changes.append(["VIA","GND",*fmt(z),hole,diam])
            placed.append(z)
        self.coverage.append({
            "start": fmt(a), "end": fmt(b), "pitch_mm": pitch, "proposed": len(placed),
            "skipped": steps+1-len(placed),
            "first_offset_mm": round(abs(placed[0]-a),6) if placed else None,
            "last_offset_mm": round(abs(placed[-1]-b),6) if placed else None,
            "max_candidate_pitch_mm": max((round(abs(v-u),6) for u,v in zip(placed,placed[1:])),
                                          default=None)
        })

    def move(self,row):
        ref = row["ref"]
        c = self.refs[ref]
        orig = xy(c)
        pads = [p for p in self.board["pads"] if p["Ref"] == ref]
        limit = number(row["radius_mm"])
        if (c["Locked"] != "0" or not pads or c["Side"] not in ("F","B")
                or any(abs(xy(p)-orig)+pad_radius(p) > limit for p in pads)):
            raise ValueError(f"{ref} 已锁定、无焊盘或安全半径不含焊盘")
        for p in pads:
            for t in self.board["tracks"]:
                if distance(xy(p),*ends(t)) <= pad_radius(p)+t["Width_mm"]/2:
                    self.issues.append((ref,"已有线段接近或连接，取消移动以免断线"))
                    return
            if any(abs(xy(p)-xy(v)) <= pad_radius(p)+v["Diameter_mm"]/2 for v in self.board["vias"]):
                self.issues.append((ref,"已有盘中孔或邻近过孔，取消移动"))
                return
            if any(abs(xy(p)-xy(t)) <= pad_radius(p)+t["Width_mm"]/2+t["Radius_mm"]
                   for t in self.board["arcs"]):
                self.issues.append((ref,"弧线包络与原焊盘重叠，取消移动"))
                return
        links = []
        for key,other,pin in row["links"]:
            src, = [p for p in pads if p["Pad"] == key]
            dst, = [p for p in self.board["pads"] if p["Ref"] == other and p["Pad"] == pin]
            if not src["Net"] or src["Net"] != dst["Net"] or other == ref:
                raise ValueError("布局目标必须连接同网异件焊盘")
            links.append(xy(dst)-xy(src)+orig)
        if not links:
            raise ValueError("缺少布局目标")
        cost = lambda z: sum(abs(z-l) for l in links)
        allowed = [z for z in map(pt,row["origins"]) if not self.blocked(z,z,limit,ref=ref)]
        best = min([orig]+allowed,key=cost)
        if cost(orig)-cost(best) <= EPS:
            self.issues.append((ref,"无可用且缩短飞线的候选"))
            return
        self.extra.append((best,best,limit))
        self.changes.append(["MOVE",ref,c["Side"],*fmt(orig),c["Rotation_deg"],*fmt(best)])

    def shorten(self,row):
        # A two-segment, isolated 45-degree dogleg between fixed outer endpoints.
        ids = row["ids"]
        byid = {r["Id"]:r for r in self.board["tracks"]}
        t,u = (byid[x] for x in ids)
        pair = [t,u]
        if (t is u or not t["Net"] or t["Layer"] not in ("F","B") or t["Layer"] != u["Layer"]
                or t["Net"] != u["Net"] or t["Width_mm"] != u["Width_mm"]
                or any(r["Locked"] != "0" for r in pair)):
            raise ValueError("须为同面同网同宽的两段独立未锁定铜线")
        common, = set(ends(t)).intersection(ends(u))
        a,b = (next((v for v in ends(r) if v != common),common) for r in pair)
        radius = t["Width_mm"]/2
        # Allow exactly one unchanged continuation at each far end, never a tap.
        neighbours = {}
        for tr in self.board["tracks"]:
            if tr["Id"] in ids or tr["Net"] != t["Net"] or tr["Layer"] != t["Layer"]:
                continue
            for outer in (a,b):
                if outer not in ends(tr):
                    continue
                if outer in neighbours or common in ends(tr) or a in ends(tr) and b in ends(tr):
                    self.issues.append((str(ids),"端点存在分支或重合"))
                    return
                opposite = next((q for q in ends(tr) if q != outer),outer)
                neighbours[outer] = tr,opposite
        if set(neighbours) != {a,b}:
            self.issues.append((str(ids),"两外端均需唯一同网直线续接，跳过焊盘首段和悬线"))
            return
        def unsafe(outer, bend, new):
            adj,opposite = neighbours[outer]
            if self.blocked(outer,bend,radius,ignore=[*ids,adj["Id"]]):
                return True
            if abs(outer-opposite) < EPS or abs(outer-bend) < EPS:
                return True
            v = (bend-outer)/(outer-opposite)
            return v.real/abs(v) < (math.sqrt(.5)-EPS if new else -EPS)
        if (a == b or common in (a,b) or unsafe(a,common,False) or unsafe(b,common,False)):
            self.issues.append((str(ids),"原走线可能搭接、分支或邻近其他对象，保持原状"))
            return
        delta = b-a
        diag = complex(math.copysign(1,delta.real), math.copysign(1,delta.imag))
        diag *= min(abs(delta.real),abs(delta.imag))
        mids = [a+diag,b-diag] if diag and diag != delta else [(a+b)/2]
        old = abs(a-common)+abs(b-common)
        for z in mids:
            if (old-abs(a-z)-abs(b-z) <= DBU or min(abs(a-z),abs(b-z)) < .01
                    or unsafe(a,z,True) or unsafe(b,z,True)):
                continue
            for r in pair:
                x,y = ends(r)
                j,k = (z if x == common else x), (z if y == common else y)
                self.changes.append(["TRACK",r["Net"],r["Layer"],*fmt(x),*fmt(y),r["Width_mm"],*fmt(j),*fmt(k)])
                self.extra.append((j,k,radius))
            return
        self.issues.append((str(ids),"无满足筛选条件的更短 45° 组合"))

    def plan(self, goals):
        targets = [r["ref"] for r in goals.get("moves",[])]
        track_ids = [n for r in goals.get("routes",[]) for n in r["ids"]]
        if len(targets)!=len(set(targets)) or len(track_ids)!=len(set(track_ids)):
            raise ValueError("同一对象不得重复提交操作")
        if any(other in targets for r in goals.get("moves",[]) for _,other,_ in r["links"]):
            raise ValueError("布局距离参照物必须保持不动")
        for key,method in (("moves",self.move),("routes",self.shorten),("stitch",self.stitch)):
            for row in goals.get(key,[]):
                if not evidence(row.get("evidence")):
                    raise ValueError("每项候选须有独立的区域、结构或布线依据")
                method(row)
        if len(self.changes)>500:
            raise ValueError("超过单批 500 条操作，请分区域复核")
        return self.changes, self.issues
