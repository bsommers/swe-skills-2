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

    def test_grok_project_install_idempotent_and_uninstall(self):
        grok_path = self.proj / ".grok" / "hooks" / "context-guard.json"
        r = self.install("--grok", "--project", str(self.proj), "--no-uv")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(grok_path.exists())
        data = self.load(grok_path)
        hooks = data["hooks"]
        self.assertIn("SessionStart", hooks)
        self.assertIn("PreCompact", hooks)
        self.assertNotIn("matcher", hooks["SessionStart"][0])
        self.assertIn("sessionstart", hooks["SessionStart"][0]["hooks"][0]["command"])
        self.assertIn("precompact", hooks["PreCompact"][0]["hooks"][0]["command"])

        before = grok_path.read_text(encoding="utf-8")
        self.install("--grok", "--project", str(self.proj), "--no-uv")
        self.assertEqual(json.loads(before), self.load(grok_path))

        r_un = self.install("--uninstall", "--grok", "--project", str(self.proj), "--no-uv")
        self.assertEqual(r_un.returncode, 0, r_un.stderr)
        self.assertFalse(grok_path.exists())

    def test_grok_uninstall_preserves_foreign_hooks(self):
        grok_path = self.proj / ".grok" / "hooks" / "context-guard.json"
        grok_path.parent.mkdir(parents=True)
        foreign = {"hooks": [{"type": "command", "command": "echo foreign"}]}
        grok_path.write_text(
            json.dumps({"hooks": {"SessionStart": [foreign]}}),
            encoding="utf-8",
        )
        self.install("--grok", "--project", str(self.proj), "--no-uv")
        self.assertEqual(len(self.load(grok_path)["hooks"]["SessionStart"]), 2)
        self.install("--uninstall", "--grok", "--project", str(self.proj), "--no-uv")
        hooks = self.load(grok_path)["hooks"]
        self.assertEqual(hooks["SessionStart"], [foreign])
        self.assertNotIn("PreCompact", hooks)

    def test_grok_user_install_and_dry_run(self):
        r_dry = self.install("--grok", "--project", str(self.proj), "--dry-run", "--no-uv")
        self.assertEqual(r_dry.returncode, 0)
        self.assertIn("DRY:", r_dry.stdout)
        self.assertIn("SessionStart", r_dry.stdout)
        self.assertFalse((self.proj / ".grok" / "hooks" / "context-guard.json").exists())

        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, "HOME": home}
            user_hooks = Path(home) / ".grok" / "hooks" / "context-guard.json"
            r = self.install("--grok-user", "--no-uv", cwd=str(self.proj), env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(user_hooks.exists())
            data = self.load(user_hooks)
            self.assertIn("SessionStart", data["hooks"])
            self.assertIn("PreCompact", data["hooks"])


if __name__ == "__main__":
    unittest.main()