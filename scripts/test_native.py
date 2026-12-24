"""Static native-bridge contract tests. They do not execute Altium Designer."""
from pathlib import Path
import re
import unittest

if __package__:
    from .read_ad import SCHEMA
else:
    from read_ad import SCHEMA


BASE = Path(__file__).resolve().parents[1] / "native"
SRC = (BASE / "QuietPCB.pas").read_text("ascii")


class BridgeContract(unittest.TestCase):
    def test_schema(self):
        self.assertIn("DocumentPath=QuietPCB.pas", (BASE / "QuietPCB.PrjScr").read_text("ascii"))
        for name, header in SCHEMA.items():
            self.assertIn("'" + name + ".csv'", SRC)
            self.assertIn("'" + header.replace(" ", ",") + "'", SRC)
        for token in ("AD_ABSOLUTE_MM", "ADSNAP1", "Source,AD", "SnapshotId,", "ADPLAN1"):
            self.assertIn(token, SRC)
        self.assertIn("Contour,Id,X1_mm,Y1_mm,X2_mm,Y2_mm", SRC)

    def test_read_only_and_no_automatic_session(self):
        for token in ("showmessage", "messagedlg", "openobject", "saveobject", "shellexecute",
                      "executefile", "deletedirectory", "deletefile", "inputbox", "saveas"):
            self.assertNotIn(token, SRC.lower())
        before = SRC.split("procedure RunEdit(")[0]
        self.assertNotRegex(before, r"(?i)AddPCBObject|BeginModify|MoveByXY|RunProcess")
        self.assertEqual(re.findall(r"(?i)runprocess\('([^']+)'", SRC), ["WorkspaceManager:GenerateReport"])

    def test_quiet_ibom_contract(self):
        wrapper = (BASE / "QuietIBOM.js").read_text("ascii")
        self.assertNotRegex(wrapper, r"(?i)\b(?:main|startWin|showmessage|runapplication|shellexecute|deletefile)\(")
        self.assertIn("!config.PcbOutlineMech1", wrapper)
        self.assertIn("stream.SaveToFile(dest, 1)", wrapper)
        self.assertLess(wrapper.index("FileExists(dest)"), wrapper.index("parsePcb(config)"))

    def test_explicit_edit_guard_order(self):
        apply = SRC.split("procedure ApplyPlan;")[1].split("procedure GenerateLocalOutJob;")[0]
        tokens = ["'.WORK'", "'COMPLETE.txt'", "'plan.tsv'", "'ADPLAN1'", "Capture(B,Dir,Stamp,True)",
                  "ValidateRow(", "Note(Dir+'apply.lock'", "PCBServer.PreProcess", "RunEdit(",
                  "PCBServer.PostProcess", "IN_MEMORY_ONLY_REPOUR_DRC_REQUIRED"]
        offsets = [apply.index(t) for t in tokens]
        self.assertEqual(offsets, sorted(offsets))
        for token in ("not P.Moveable", "<> 'GND'", "ViaClear(", "if N = 1 then Result := Found",
                      "FieldsOK(Row,8,3)", "FieldsOK(Row,12,3)", "FieldsOK(Row,6,2)"):
            self.assertIn(token, SRC)
        self.assertLess(SRC.index("LOCAL_GENERATE_ONLY"), SRC.index("RunProcess("))


if __name__ == "__main__":
    unittest.main(verbosity=2)
