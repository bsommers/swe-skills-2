#!/usr/bin/env python3
"""Tests for install-hooks.py --loop, run against temp dirs only."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "scripts" / "hooks" / "install-hooks.py"
FLAGS = {"--claude": ".claude/settings.json", "--codex": ".codex/hooks.json",
         "--grok": ".grok/hooks/context-guard.json", "--cursor": ".cursor/hooks.json"}
FOREIGN = {"hooks": [{"type": "command", "command": "echo notify"}]}


class InstallerBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.proj = Path(tmp.name)
        self.env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CONFIG_DIR", "CODEX_HOME")}
        self.env["HOME"] = str(self.proj / "home")

    def install(self, *args, script=INSTALLER, ok=True):
        if "--claude" in args and "--project" not in args and "CLAUDE_CONFIG_DIR" not in self.env:
            args = (*args, "--project", str(self.proj))
        r = subprocess.run([sys.executable, str(script), *args, "--no-uv"], capture_output=True,
                           text=True, cwd=str(self.proj), env=self.env)
        if ok:
            self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def load(self, rel):
        return json.loads((self.proj / rel).read_text(encoding="utf-8"))

    def count(self, rel, mark="loop_guard.py"):
        return (self.proj / rel).read_text(encoding="utf-8").count(mark)


class LoopInstallerCase(InstallerBase):
    def test_add_idempotent_and_uninstall_per_harness(self):
        expected = {"--claude": 3, "--codex": 3, "--grok": 2, "--cursor": 2}
        for flag, rel in FLAGS.items():
            with self.subTest(flag=flag):
                self.install("--loop", flag)
                first = self.load(rel)
                self.install("--loop", flag)
                self.assertEqual(self.load(rel), first)
                self.assertEqual(self.count(rel), expected[flag])
                self.assertEqual(self.count(rel, "context_guard.py"), 0)
                self.install("--loop", flag, "--uninstall")
                if (self.proj / rel).exists():
                    self.assertEqual(self.count(rel), 0)
        self.assertEqual(self.load(FLAGS["--cursor"]), {"version": 1})

    def test_shapes(self):
        self.install("--loop", "--cursor", "--codex", "--claude")
        self.assertEqual(self.load(FLAGS["--cursor"])["hooks"]["stop"][0]["loop_limit"], 10)
        self.assertEqual(self.load(FLAGS["--codex"])["hooks"]["PreToolUse"][0]["matcher"], "Bash|apply_patch")
        self.assertIn("Stop", self.load(FLAGS["--claude"])["hooks"])

    def test_without_loop_nothing_changes(self):
        for flag, rel in FLAGS.items():
            if flag != "--codex":
                self.install(flag)
                self.assertEqual(self.count(rel), 0)
        self.assertNotEqual(self.install("--codex", ok=False).returncode, 0)
        self.assertFalse((self.proj / FLAGS["--codex"]).exists())

    def test_plain_reinstall_keeps_loop_and_uninstalls_are_scoped(self):
        rel = FLAGS["--claude"]
        self.install("--claude")
        self.install("--loop", "--claude")
        self.install("--claude")
        self.assertEqual(self.count(rel), 3)
        context = self.count(rel, "context_guard.py")
        self.install("--loop", "--claude", "--uninstall")
        self.assertEqual((self.count(rel), self.count(rel, "context_guard.py")), (0, context))
        self.install("--loop", "--claude")
        self.install("--claude", "--uninstall")
        self.assertEqual(self.load(rel), {})

    def test_foreign_stop_hook_survives(self):
        path = self.proj / FLAGS["--claude"]
        path.parent.mkdir(parents=True)
        other = {"hooks": [{"type": "command", "command": "echo second"}]}
        path.write_text(json.dumps({"hooks": {"Stop": [FOREIGN, other]}}), encoding="utf-8")
        for _ in range(2):
            self.install("--loop", "--claude")
            stop = self.load(FLAGS["--claude"])["hooks"]["Stop"]
            self.assertEqual(stop[:2], [FOREIGN, other])
            self.assertEqual(len(stop), 3)
        self.install("--loop", "--claude", "--uninstall")
        self.assertEqual(self.load(FLAGS["--claude"])["hooks"], {"Stop": [FOREIGN, other]})

    def test_claude_config_dir(self):
        config = self.proj / "cfg"
        self.env["CLAUDE_CONFIG_DIR"] = str(config)
        self.install("--claude")
        self.install("--loop", "--claude")
        self.assertEqual(self.count("cfg/settings.json"), 3)
        self.assertGreater(self.count("cfg/settings.json", "context_guard.py"), 0)
        self.assertFalse((self.proj / "home" / ".claude").exists())

    def test_user_paths(self):
        self.install("--loop", "--codex-user", "--grok-user", "--cursor-user")
        for rel in (".codex/hooks.json", ".grok/hooks/context-guard.json", ".cursor/hooks.json"):
            self.assertGreater(self.count(f"home/{rel}"), 0)

    def test_dry_run_writes_nothing(self):
        r = self.install("--loop", "--claude", "--codex", "--project", str(self.proj), "--dry-run")
        self.assertIn("loop_guard.py", r.stdout)
        self.assertFalse((self.proj / ".claude").exists())
        self.assertFalse((self.proj / ".codex").exists())

    def test_agy_groups(self):
        # --agy writes into the plugin root, so run a copy of the installer from a temp tree
        script = self.proj / "plugin" / "scripts" / "hooks" / "install-hooks.py"
        script.parent.mkdir(parents=True)
        shutil.copy2(INSTALLER, script)
        rel = "plugin/hooks.json"
        self.install("--agy", script=script)
        self.install("--loop", "--agy", script=script)
        self.install("--agy", script=script)
        self.assertEqual(sorted(self.load(rel)), ["context-guard", "loop-guard"])
        self.assertIn("Stop", self.load(rel)["loop-guard"])
        self.install("--loop", "--agy", "--uninstall", script=script)
        self.assertEqual(sorted(self.load(rel)), ["context-guard"])
        self.install("--agy", "--uninstall", script=script)
        self.assertFalse((self.proj / rel).exists())


class OwnEntryCase(InstallerBase):
    def check(self, script, *args):
        rel = FLAGS["--claude"]
        path = self.proj / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        mine = {"hooks": [{"type": "command", "command": f"python3 /me/{script} stop"}]}
        path.write_text(json.dumps({"hooks": {"Stop": [mine]}}), encoding="utf-8")
        self.install(*args, "--claude")
        self.assertEqual(self.load(rel)["hooks"]["Stop"][0], mine)
        self.install(*args, "--claude", "--uninstall")
        self.assertEqual(self.load(rel)["hooks"], {"Stop": [mine]})

    def test_similar_loop_guard_name_survives(self):
        self.check("agent_loop_guard.py", "--loop")

    def test_entries_from_another_checkout_are_replaced(self):
        rel = FLAGS["--claude"]
        path = self.proj / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        old = [{"hooks": [{"type": "command", "command": f"python3 {cmd}"}]} for cmd in
               ("/old/scripts/hooks/loop_guard.py stop", "'/old co/scripts/hooks/loop_guard.py' stop",
                "/old/scripts/hooks/context_guard.py nudge", "/old/scripts/hooks/model_router.py pretooluse")]
        for args in (("--loop",), ()):
            with self.subTest(args=args):
                path.write_text(json.dumps({"hooks": {"Stop": old[:2], "UserPromptSubmit": old[2:]}}),
                                encoding="utf-8")
                self.install(*args, "--claude")
                stale = [c for c in ("loop_guard",) if args] or ["context_guard", "model_router"]
                text = path.read_text(encoding="utf-8")
                for name in stale:
                    self.assertNotRegex(text, f"/old[^\"]*{name}")
                self.install("--claude", "--uninstall")
                self.assertEqual(self.load(rel), {})

    def test_similar_context_guard_name_survives(self):
        self.check("my_context_guard.py")


if __name__ == "__main__":
    unittest.main()
