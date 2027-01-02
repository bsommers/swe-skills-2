"""Black-box private queue tests with no user state."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/skill-review.py"
ADD = (
    "add",
    "--harness",
    "codex",
    "--scope",
    "project",
    "--topic",
    "cold-cache",
    "--lesson",
)
LESSON = "A warm cache hid a failure. Clear it and verify a cold run."


class ReviewQueue(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.directory = self.root / "swe-skill-review"
        self.store = self.directory / "skill-review.sqlite3"

    def invoke(self, *args, ok=True):
        result = subprocess.run(
            [sys.executable, SCRIPT, *args],
            timeout=20,
            check=False,
            env=dict(os.environ, XDG_STATE_HOME=str(self.root)),
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stdout.strip() if ok else result.stderr

    def test_existing_context_guard_directory_is_untouched(self):
        shared = self.root / "swe-skills"
        shared.mkdir()
        shared.chmod(0o775)
        self.invoke(*ADD, LESSON)
        self.assertEqual(list(shared.iterdir()), [])
        self.assertEqual(shared.stat().st_mode & 0o777, 0o775)

    def test_lifecycle(self):
        self.assertEqual(json.loads(self.invoke("list", "--json")), [])
        key = self.invoke(*ADD, LESSON)
        self.assertIn(LESSON, self.invoke("list"))
        self.assertEqual(self.store.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.directory.stat().st_mode & 0o777, 0o700)
        self.invoke("resolve", key, "--outcome", "promoted")
        self.assertEqual(key, self.invoke(*ADD, "Duplicate"))
        self.invoke("resolve", key, "--outcome", "dismissed", ok=False)
        self.invoke("resolve", "999", "--outcome", "dismissed", ok=False)
        (row,) = json.loads(self.invoke("list", "--json"))
        self.assertEqual((row["lesson"], row["outcome"]), (LESSON, "promoted"))

    def test_concurrent_dedup(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            ids = list(
                pool.map(
                    lambda i: self.invoke(*ADD, LESSON, "--case", str(i % 4)), range(12)
                )
            )
        self.assertEqual(len(set(ids)), 4)
        self.assertEqual(len(json.loads(self.invoke("list", "--json"))), 4)

    def test_reject_private_data(self):
        for bad in (
            "token=example",
            "user: raw prompt",
            '{"role":"user"}',
            "/tmp/path",
            r"C:\path",
            "https://host",
            "one\ntwo",
            "x" * 501,
            "API_KEY: example",
            "ghp_" + "x" * 30,
        ):
            with self.subTest(bad=bad):
                self.assertNotIn(bad, self.invoke(*ADD, bad, ok=False))
        self.invoke(*ADD, LESSON, "--case", "../bad", ok=False)
        self.assertFalse(self.store.exists())

    def test_refuse_symlinks_and_shared_files(self):
        target = self.root / "external"
        target.mkdir()
        self.directory.symlink_to(target)
        self.invoke(*ADD, LESSON, ok=False)
        self.assertEqual(list(target.iterdir()), [])
        self.directory.unlink()
        self.directory.mkdir(mode=0o700)
        self.store.symlink_to(target / "missing")
        self.invoke(*ADD, LESSON, ok=False)
        self.store.unlink()
        self.store.touch()
        self.store.chmod(0o644)
        self.invoke(*ADD, LESSON, ok=False)
        self.assertEqual(self.store.stat().st_size, 0)
