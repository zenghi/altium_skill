from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import shutil
import struct
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

from board_data import load
from board_plan import Planner
from board_review import inspect_board
from quiet_board import delta, evaluate, plan_bytes
from read_ad import pcb, schematic

EX = Path(__file__).resolve().parents[1] / "assets/quiet/example"
SNAP = EX/"demo.snapshot"


def rec(raw):
    return struct.pack("<I",len(raw))+raw


class Streams(dict):
    def openstream(self,key):
        return BytesIO(self[key])

    def exists(self,key):
        return key in self

    def get_size(self,key):
        return len(self[key])


class Binary(unittest.TestCase):
    def test_schematic(self):
        blob = rec(b"Schematic v5")+rec(b"|RECORD=1|LIBREFERENCE=TEST")+rec(
            b"|RECORD=2|OWNERINDEX=0|DESIGNATOR=1|NAME=VCC")+rec(b"|RECORD=34|OWNERINDEX=0|TEXT=U1")
        result = schematic(Streams(FileHeader=blob),"utf8")
        self.assertEqual(result[1][3:7], ["U1",None,"1","VCC"])

    def test_recover_designator_and_isolate_duplicates(self):
        data = bytearray(230)
        data[41] = 1
        component = rec(b"|X=5mil|Y=10mil|LAYER=TOP")
        def label(i):
            data[7] = i
            return b"\x05"+rec(data)+rec(b"\x02C1")
        blob = Streams({"Board6/Data":rec(b"|VX0=0mil|VY0=0mil|VX1=1mil|VY1=0mil|VX2=1mil|VY2=1mil"),
                        "Components6/Data":component, "Texts6/Data":label(0)})
        self.assertEqual(pcb(blob,"utf8")["components"][0][0],"C1")
        blob["Components6/Data"] += component
        blob["Texts6/Data"] += label(1)
        out = pcb(blob,"utf8")
        self.assertIn("UnresolvedRefs",dict(out["metadata"]))
        self.assertEqual([r[0] for r in out["components"]],["",""])

    def test_streams(self):
        via = bytearray(74)
        struct.pack_into("<iiiiBB",via,13,10000,20000,200000,120000,1,32)
        blob = Streams({"Vias6/Data":b"\x03"+rec(via),"Vias6/Header":b"\1",
            "Board6/Data":rec(b"|VX0=0mil|VY0=0mil|VX1=1mil|VY1=0mil|VX2=1mil|VY2=1mil"),
            "Nets6/Data":rec(b"|NAME=GND")})
        self.assertEqual(pcb(blob,"utf8")["vias"][0],[0,"GND",.0254,.0508,.3048,.508,"F","B"])
        blob["Vias6/Header"]=b"\2"
        self.assertRaises(ValueError,pcb,blob,"utf8")
        blob["Vias6/Data"]=b"\x03\xff\xff\xff\x7f"
        self.assertRaises(ValueError,pcb,blob,"utf8")


class Board(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.g = json.loads((EX/"intent.json").read_text(encoding="utf8"))
        self.b = load(SNAP)

    def plan(self):
        return Planner(self.b,self.g).plan(self.g)

    def test_example(self):
        out = self.path/"review"
        self.assertEqual(evaluate(SNAP,out,self.g,SNAP),0)
        for f in ("top.svg","bottom.svg"):
            ET.parse(out/f)
        self.assertFalse((out/"plan.tsv").exists())
        r = json.loads((out/"report.json").read_text(encoding="utf8"))
        self.assertFalse(r["production_verified"])
        self.assertEqual(r["changed_rows"],0)
        self.assertEqual(len(r["proposals"]),39)
        self.assertAlmostEqual(r["track_reduction_mm"],5.79899,places=5)
        self.assertEqual(r["stitch_coverage"][0]["max_candidate_pitch_mm"],3)
        self.assertEqual(r["proposals"][0][-2:],[9,20])
        self.assertEqual(r["proposals"][1][-2:],[25,13])
        self.assertRaises(ValueError,evaluate,SNAP,out,self.g)
        self.assertRaises(ValueError,evaluate,SNAP,self.path/"blocked",self.g,None,True)

    def test_native_candidate(self):
        p = self.path/"测试.work.PcbDoc.snapshot"
        shutil.copytree(SNAP,p)
        m = p/"metadata.csv"
        stamp = "20261224010502000"
        m.write_text(m.read_text(encoding="utf8").replace("DEMO.work",r"\u6D4B\u8BD5.work")
                     .replace("Source,DEMO","Source,AD").replace("DEMO_A01",stamp),encoding="utf8")
        self.g.update(board="测试.work.PcbDoc",snapshot_id=stamp)
        out = self.path/"new"
        self.assertEqual(evaluate(p,out,self.g,prepare=True),0)
        self.assertTrue((out/"plan.tsv").read_bytes().startswith(("ADPLAN1\t"+stamp+"\r\nMOVE").encode()))
        self.assertFalse((p/"plan.tsv").exists())
        self.assertRaises(ValueError,plan_bytes,load(p)["info"],[["MOVE","U1\nVIA"]])
        self.g.update(snapshot_id="stale")
        self.assertRaises(ValueError,evaluate,p,self.path/"old",self.g)
        (p/"COMPLETE.txt").write_text("INCOMPLETE",encoding="ascii")
        self.assertRaises(ValueError,load,p)

    def test_mirrored(self):
        self.b["pads"][0]["X_mm"]=14
        self.b["pads"][1]["X_mm"]=14
        self.b["pads"][2]["X_mm"]=10
        self.b["pads"][2]["Net"]="wrong"
        issues = str(inspect_board(self.b,self.g))
        self.assertIn("镜像",issues)
        self.assertIn("wrong",issues)

    def test_polarity(self):
        o = self.g["orientation"][0]
        del o["pins"]["3"]
        self.assertIn("共线",str(inspect_board(self.b,self.g)))
        o["marks"][0].update(expected=[2,2],actual=[2,2])
        self.assertEqual(inspect_board(self.b,self.g),[])
        o["marks"][0].update(actual=[-2,-2])
        self.assertIn("3D Pin 1",str(inspect_board(self.b,self.g)))

    def test_narrow_ring(self):
        self.b["vias"][0]["Hole_mm"]=.4
        self.assertIn("孔环",str(inspect_board(self.b,self.g)))

    def test_exclusions(self):
        self.g["blocked"].append([1,1,6,4])
        ops,issues=self.plan()
        self.assertTrue(any("禁区" in reason for _,reason in issues))
        self.assertFalse(any(r[0]=="VIA" and r[2:4]==[2,2] for r in ops))
        self.g["stitch"][0]["copper_evidence"]="?"
        self.assertRaises(ValueError,self.plan)
        self.g["stitch"][0].update(copper_evidence="test",hole_mm=.2)
        self.assertRaises(ValueError,self.plan)

    def test_stitch_gap_and_edges(self):
        self.g["blocked"].extend([[1,1,3,3],[10,1,12,3]])
        planner = Planner(self.b,self.g)
        planner.plan(self.g)
        row = planner.coverage[0]
        self.assertEqual((row["first_offset_mm"],row["last_offset_mm"]),(3,0))
        self.assertEqual(row["max_candidate_pitch_mm"],6)
        self.assertEqual(row["skipped"],2)

    def test_bad_moves(self):
        self.g["moves"]*=2
        self.assertRaises(ValueError,self.plan)
        self.g["moves"].pop()
        self.b["components"][1]["Locked"]="1"
        self.assertRaises(ValueError,self.plan)

    def test_branch_and_stale_origin(self):
        self.b["tracks"].append(dict(self.b["tracks"][0],Id="extra",X1_mm=25,Y1_mm=6))
        ops,issues=self.plan()
        self.assertFalse(any(r[0]=="TRACK" for r in ops))
        self.assertTrue(issues)
        old=deepcopy(self.b)
        old["contours"]=[dict(old["outline"][0],Contour="1")]
        self.assertEqual(len(delta(self.b,old)),1)
        old["info"]["OriginX_mm"]="1"
        self.assertRaises(ValueError,delta,self.b,old)


if __name__ == "__main__":
    unittest.main()
