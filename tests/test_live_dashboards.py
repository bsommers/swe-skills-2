"""Exercise the reusable replay tool without a server or wall clock."""

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "skills/building-live-dashboards/scripts/dashboard.py"
)
SPEC = importlib.util.spec_from_file_location("dashboard", SCRIPT)
dashboard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dashboard)


class DashboardReplay(unittest.TestCase):
    def cli(self, *args, data=b""):
        return subprocess.run(
            [sys.executable, "-I", str(SCRIPT), *args],
            input=data,
            capture_output=True,
            timeout=10,
            check=False,
        )

    def test_fixture_and_cli_contract(self):
        first = self.cli("fixture")
        self.assertEqual(first.returncode, 0)
        self.assertEqual(first.stdout, self.cli("fixture").stdout)
        normal = self.cli("check", "-", data=first.stdout)
        strict = self.cli("check", "-", "--require-complete", data=first.stdout)
        self.assertEqual(normal.returncode, 0)
        self.assertEqual(strict.returncode, 1)
        self.assertEqual(normal.stdout, strict.stdout)
        counts = json.loads(normal.stdout)
        for row in counts:
            self.assertEqual(row["expected"], 2)
            self.assertEqual(sum(row.values()) - row["expected"], 2)
        self.assertEqual([r["measured"] for r in counts], [2, 1, 1, 1, 2])
        self.assertEqual(counts[1]["unknown"], 1)
        self.assertEqual(counts[2]["stale"], 1)
        self.assertEqual(counts[3]["missing"], 1)

    def test_reject_late_response_after_absence_and_changed_replays(self):
        for replacement in ({"revision": 0}, {"revision": 1}, {"at": 99}):
            doc = dashboard.fixture()
            doc["frames"][-1]["samples"]["queue"].update(replacement)
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                dashboard.validate(doc)

    def test_rest_of_roster_can_go_missing(self):
        doc = dashboard.fixture()
        doc["frames"] = [{"now": 1, "samples": {}}]
        self.assertEqual(dashboard.validate(doc)[0]["missing"], 2)

    def test_invalid_clock_and_numbers(self):
        for field, value in (
            ("at", 101),
            ("at", None),
            ("revision", -1),
            ("value", True),
            ("value", float("nan")),
            ("value", "3"),
        ):
            doc = dashboard.fixture()
            doc["frames"][0]["samples"]["queue"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                dashboard.validate(doc)
        doc = dashboard.fixture()
        doc["frames"][3]["now"] = 100
        with self.assertRaises(ValueError):
            dashboard.validate(doc)

    def test_no_input_echo_or_partial_summary(self):
        for raw in (
            b'{"private":1,"private":2}',
            b"private",
            b"\xff",
            b" " * (dashboard.LIMIT + 1),
            b"[" * 2000,
            json.dumps(dict(dashboard.fixture(), private=True)).encode(),
        ):
            result = self.cli("check", "-", data=raw)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertNotIn(b"private", result.stderr)
            self.assertNotIn(b"Traceback", result.stderr)
