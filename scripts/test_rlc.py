"""Synthetic RLC checks, independent of any real model files."""
import contextlib
import io
import unittest
from pathlib import Path
from unittest.mock import patch

if __package__:
    from .check_models import check
else:
    from check_models import check

EX = Path(__file__).resolve().parent.parent / "assets/models/example"
PATHS = [EX / n for n in ("parts.csv", "models.csv", "rlc.csv")]
PARTS, MODELS, RLC = (p.read_text(encoding="utf-8") for p in PATHS)


class RLCModels(unittest.TestCase):
    def run_case(self, expected, parts=PARTS, models=MODELS, rlc=RLC):
        output = io.StringIO()
        streams = [io.StringIO(s) for s in (parts, models, rlc)]
        with patch.object(Path, "open", side_effect=streams), contextlib.redirect_stdout(output):
            result = check(*PATHS)
        self.assertEqual(expected, result, output.getvalue())

    def test_pcb_library_and_step(self):
        self.run_case(0)
        step = RLC.replace("USER_PCBLIB", "USER_STEP")
        self.run_case(1, rlc=step)
        self.run_case(0, models=MODELS.replace("BODY", "STEP"), rlc=step)

    def test_coverage(self):
        empty = RLC.splitlines()[0]
        self.run_case(1, rlc=empty)
        self.run_case(1, rlc=RLC + RLC.splitlines()[1])
        for family in ("C", "L"):
            parts = PARTS.replace("R1 R2", family + "8")
            self.run_case(1, parts, rlc=empty)
            self.run_case(1, parts)
            self.run_case(0, parts, rlc=RLC.replace(",R,", f",{family},"))
        custom = PARTS.replace("R1 R2", "FB1")
        self.run_case(0, custom, rlc=RLC.replace(",R,", ",L,"))
        self.run_case(1, custom, rlc=RLC.replace("R_body", "?"))

    def test_mismatch(self):
        for a, b in (("Demo drawing", "Alt"), (",A,R_body", ",B,R_body"),
                     (",A,DEMO-R", ",B,DEMO-R"), ("DEMO-R", "ALT-R"),
                     ("R_body", "Other"), ("Mock package drawing A p2", ""),
                     ("0.55", "0.56"), ("0.85", "nan"), ("USER_PCBLIB", "?")):
            with self.subTest(field=a):
                self.run_case(1, rlc=RLC.replace(a, b))

    def test_explicit_identity(self):
        lines = MODELS.splitlines()
        augmented = "\n".join(line + suffix for line, suffix in zip(
            lines, (",ModelID,ModelRev", ",,", ",Demo drawing,A", ",,")))
        self.run_case(0, models=augmented)
        self.run_case(1, models=augmented.replace(",Demo drawing,A", ",Demo drawing,B"))

    def test_exception(self):
        exception = RLC.replace("USER_PCBLIB", "EXCEPTION")
        self.run_case(1, rlc=exception)
        self.run_case(0, rlc=exception.strip() + "Mock approval E23")


if __name__ == "__main__":
    unittest.main(verbosity=2)
