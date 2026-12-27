#!/usr/bin/env python3
"""Tests for loop-drive.sh with a stub harness; no real agent CLI is run."""
import os
import subprocess
import unittest

from tests.test_loopctl import ROOT, SCRIPT, LoopCase

DRIVER = SCRIPT.parent / "loop-drive.sh"


class DriverCase(LoopCase):
    def drive(self, *args, stub="exit 0"):
        bin_dir = self.repo.parent / "bin"
        bin_dir.mkdir(exist_ok=True)
        fake = bin_dir / "claude"
        fake.write_text(f"#!/bin/sh\n{stub}\n")
        fake.chmod(0o755)
        env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
        return subprocess.run(["bash", str(DRIVER), "--claude", *args], capture_output=True,
                              text=True, env=env, timeout=60)

    def test_exit_codes(self):
        self.assertEqual(self.drive().returncode, 0)
        self.ok("add", "a")
        self.assertEqual(self.drive().returncode, 5)
        self.grant()
        self.assertEqual(self.drive().returncode, 4)
        self.assertEqual(self.drive("--max-iterations", "1").returncode, 6)
        r = self.drive(stub=f"python3 '{ROOT / 'scripts' / 'loopctl.py'}' done T1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.ok("add", "b")
        self.ok("ask", "q?", "--options", "a|b", "--recommend", "a", "--class", "owner", "--blocks", "T2")
        r = self.drive()
        self.assertEqual(r.returncode, 3)
        self.assertIn("1. D1 q?", r.stdout)

    def test_dry_run_and_extra_args(self):
        self.grant()
        self.ok("add", "a")
        r = self.drive("--dry-run", "--continue", "--", "--model", "x", stub="exit 99")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout, r"^DRY: claude -c -p ")
        self.assertTrue(r.stdout.rstrip().endswith("--model x"))
        self.assertNotIn("skip-permissions", r.stdout)

    def test_usage(self):
        self.assertEqual(self.drive("--nope").returncode, 2)


if __name__ == "__main__":
    unittest.main()
