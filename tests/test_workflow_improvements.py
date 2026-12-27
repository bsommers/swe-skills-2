import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/testing-workflow-improvements/scripts/paired.py"


class PairedTest(unittest.TestCase):
    def run_case(self, candidate):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a.csv", Path(tmp)/"b.csv"
            a.write_text("case,time\na,5\nb,4\n")
            b.write_text("case,time\n" + candidate)
            return subprocess.run([sys.executable, SCRIPT, a, b, "--key", "case",
                                   "--metric", "time", "--lower"], capture_output=True, text=True)

    def test_match_and_regression(self):
        result = self.run_case("b,5\na,2\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), dict(cases=2, mean_gain=1, wins=1,
                         regressions=1, gains={"a":3, "b":-1}))

    def test_incomplete_or_invalid(self):
        for data in ["a,4\n", "a,2\na,3\nb,4\n", "a,NaN\nb,4\n", ""]:
            self.assertEqual(self.run_case(data).returncode, 2)
