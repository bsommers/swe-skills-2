#!/usr/bin/env python3
"""Tests for Cursor hooks installation via install-hooks.py."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "scripts" / "hooks" / "install-hooks.py"
MARK = "context_guard.py"


class CursorInstallerCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.proj = Path(self.tmp.name)
        self.hooks_path = self.proj / ".cursor" / "hooks.json"
        self.addCleanup(self.tmp.cleanup)

    def install(self, *args, cwd=None, env=None):
        cmd = [sys.executable, str(INSTALLER), *args]
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=cwd or str(self.proj),
            env=env,
        )

    def load(self, path=None):
        path = path or self.hooks_path
        return json.loads(path.read_text(encoding="utf-8"))

    def ours_count(self, hooks):
        n = 0
        for entries in hooks.values():
            for e in entries:
                if MARK in str(e.get("command", "")):
                    n += 1
        return n

    def test_project_install(self):
        r = self.install("--cursor", "--project", str(self.proj), "--no-uv")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = self.load()
        self.assertEqual(data.get("version"), 1)
        hooks = data["hooks"]
        expected_suffix = {
            "sessionStart": "sessionstart",
            "beforeSubmitPrompt": "nudge",
            "preCompact": "precompact",
        }
        for event, suffix in expected_suffix.items():
            self.assertIn(event, hooks)
            ours = [e for e in hooks[event] if MARK in e.get("command", "")]
            self.assertEqual(len(ours), 1, event)
            self.assertIn(suffix, ours[0]["command"])
        self.assertEqual(self.ours_count(hooks), 3)
        self.assertFalse(self.hooks_path.with_suffix(self.hooks_path.suffix + ".bak").exists())
        r2 = self.install("--cursor", "--project", str(self.proj), "--no-uv")
        self.assertEqual(r2.returncode, 0)
        self.assertTrue(self.hooks_path.with_suffix(self.hooks_path.suffix + ".bak").exists())
        self.assertEqual(self.ours_count(self.load()["hooks"]), 3)

    def test_project_install_cwd_without_project(self):
        r = self.install("--cursor", "--no-uv", cwd=str(self.proj))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.hooks_path.exists())

    def test_cursor_user_install(self):
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, "HOME": home}
            user_hooks = Path(home) / ".cursor" / "hooks.json"
            r = self.install(
                "--cursor-user", "--no-uv",
                cwd=str(self.proj),
                env=env,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(user_hooks.exists())
            data = json.loads(user_hooks.read_text(encoding="utf-8"))
            self.assertEqual(self.ours_count(data["hooks"]), 3)

    def test_idempotent_double_install(self):
        self.install("--cursor", "--project", str(self.proj), "--no-uv")
        before = self.hooks_path.read_text(encoding="utf-8")
        self.install("--cursor", "--project", str(self.proj), "--no-uv")
        after = self.hooks_path.read_text(encoding="utf-8")
        self.assertEqual(json.loads(before), json.loads(after))
        self.assertEqual(self.ours_count(self.load()["hooks"]), 3)

    def test_uninstall_preserves_foreign_hooks(self):
        self.hooks_path.parent.mkdir(parents=True)
        foreign = {"command": "echo foreign-hook"}
        self.hooks_path.write_text(
            json.dumps({
                "version": 1,
                "hooks": {
                    "sessionStart": [foreign],
                    "beforeSubmitPrompt": [foreign],
                },
            }),
            encoding="utf-8",
        )
        self.install("--cursor", "--project", str(self.proj), "--no-uv")
        hooks = self.load()["hooks"]
        self.assertEqual(len(hooks["sessionStart"]), 2)
        self.install("--uninstall", "--cursor", "--project", str(self.proj), "--no-uv")
        hooks = self.load()["hooks"]
        self.assertEqual(hooks["sessionStart"], [foreign])
        self.assertEqual(hooks["beforeSubmitPrompt"], [foreign])
        self.assertNotIn("preCompact", hooks)
        self.assertEqual(self.ours_count(hooks), 0)

    def test_dry_run_no_write(self):
        r = self.install("--cursor", "--project", str(self.proj), "--dry-run", "--no-uv")
        self.assertEqual(r.returncode, 0)
        self.assertIn("DRY:", r.stdout)
        self.assertIn("sessionStart", r.stdout)
        self.assertFalse(self.hooks_path.exists())


if __name__ == "__main__":
    unittest.main()