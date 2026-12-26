#!/usr/bin/env python3
"""Tests for the loop-guard hook handlers (scripts/hooks/loop_guard.py)."""
import json
import os
import re
import subprocess
import sys
import unittest

from tests.test_loopctl import ROOT, LoopCase, loopctl

GUARD = ROOT / "scripts" / "hooks" / "loop_guard.py"
HARNESS_ENV = ("CURSOR_", "GROK_", "SWE_HARNESS")
CLAUDE = {"hook_event_name": "Stop", "stop_hook_active": False}
CURSOR = {"hook_event_name": "stop", "loop_count": 0, "status": "completed"}
AGY = {"executionNum": 1, "continuationActive": False}


class GuardCase(LoopCase):
    def setUp(self):
        super().setUp()
        for key in [k for k in os.environ if k.startswith(HARNESS_ENV)]:
            del os.environ[key]
        self.ok("join")  # the hooks act only on a worktree that joined the loop

    def hook(self, name, payload=None, env=None):
        payload = {"cwd": str(self.repo), **(payload or {})}
        r = subprocess.run([sys.executable, str(GUARD), name], input=json.dumps(payload),
                           capture_output=True, text=True, env={**os.environ, **(env or {})})
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def out(self, name, payload=None):
        text = self.hook(name, payload).stdout
        return json.loads(text) if text.strip() else None


class StopCase(GuardCase):
    def test_allows_without_grant_state_or_when_paused(self):
        self.assertIsNone(self.out("stop", CLAUDE))
        self.ok("add", "a")
        self.assertIsNone(self.out("stop", CLAUDE))
        self.grant()
        self.ok("pause")
        self.assertIsNone(self.out("stop", CLAUDE))

    def test_continue_shapes(self):
        self.grant()
        self.ok("add", "a")
        out = self.out("stop", CLAUDE)
        self.assertEqual(out["decision"], "block")
        self.assertIn("T1", out["reason"])
        self.assertIn("loopctl may", out["reason"])
        self.assertIn("T1", self.out("stop", CURSOR)["followup_message"])
        self.assertEqual(self.out("stop", AGY)["decision"], "continue")
        # Cursor and Antigravity carry no cwd
        for payload in ({"loop_count": 0, "workspace_roots": [str(self.repo)]},
                        {"executionNum": 1, "workspacePaths": [str(self.repo)]}):
            self.ok("add", "more")
            self.assertIsNotNone(self.out("stop", {**payload, "cwd": None}))

    def test_grok_session_end_and_cursor_abort_allow(self):
        self.grant()
        self.ok("add", "a")
        self.assertIsNone(self.out("stop", {"reason": "session_end"}))
        self.assertIsNone(self.out("stop", {**CURSOR, "status": "aborted"}))
        self.assertIsNotNone(self.out("stop", {"reason": "end_turn"}))

    def test_allows_when_nothing_unblocked(self):
        self.grant()
        self.ok("add", "a")
        self.ok("wait", "T1", "--minutes", "30")
        self.assertIsNone(self.out("stop", CLAUDE))
        self.ok("done", "T1")
        self.assertIsNone(self.out("stop", CLAUDE))

    def test_finds_own_named_claim_by_worktree(self):
        self.grant()
        self.ok("add", "a")
        self.ok("start", "T1", "--as", "bob")
        self.assertIsNotNone(self.out("stop", CLAUDE))

    def test_stall_stops_and_progress_resets(self):
        self.grant()
        self.ok("add", "a")
        results = [self.out("stop", CLAUDE) is not None for _ in range(5)]
        self.assertEqual(results, [True, True, True, False, False])
        self.commit("progress")
        self.assertIsNotNone(self.out("stop", CLAUDE))

    def test_budget_stops(self):
        self.grant()
        self.ok("add", "a")
        grant = json.loads((self.d / "grant.json").read_text())
        grant["budget"]["max_continues"] = 1
        (self.d / "grant.json").write_text(json.dumps(grant))
        self.assertIsNotNone(self.out("stop", CLAUDE))
        r = self.hook("stop", CLAUDE)
        self.assertEqual(r.stdout, "")
        self.assertIn("budget", r.stderr)

    def test_notify_once_per_decision_set(self):
        log = self.repo / "notify.log"
        self.grant("--notify", f"echo x >> '{log}'; echo noise")
        self.ok("add", "a")
        ask = ("ask", "q?", "--options", "a|b", "--recommend", "a", "--class", "owner", "--blocks", "T1")
        self.ok(*ask)
        for _ in range(2):
            self.assertIsNone(self.out("stop", CLAUDE))
        self.assertEqual(log.read_text().count("x"), 1)
        self.ok(*ask)
        self.assertIsNone(self.out("stop", CLAUDE))
        self.assertEqual(log.read_text().count("x"), 2)

    def test_broken_state_is_silent(self):
        self.grant()
        (self.d / "state.json").write_text("{nope")
        self.assertEqual(self.hook("stop", CLAUDE).stdout, "")


class MembershipCase(GuardCase):
    def test_a_session_that_never_joined_is_left_alone(self):
        self.grant()
        self.ok("add", "a")
        self.assertIsNotNone(self.out("stop", CLAUDE))
        self.ok("leave")
        self.assertIsNone(self.out("stop", CLAUDE))
        self.assertEqual(self.hook("sessionstart", {"hook_event_name": "SessionStart"}).stdout, "")
        self.assertEqual(self.state()["counters"]["continues_total"], 1)

    def test_start_joins_and_another_worktree_does_not(self):
        self.ok("leave")
        self.grant()
        self.ok("add", "a")
        other = self.repo.parent / "other"
        self.git("worktree", "add", "-q", str(other), "-b", "feat/y")
        self.ok("start", "T1")
        self.assertIsNotNone(self.out("stop", CLAUDE))
        self.assertIsNone(self.out("stop", {**CLAUDE, "cwd": str(other)}))

    def test_work_tree_change_counts_as_progress(self):
        self.grant()
        self.ok("add", "a")
        results = []
        for n in range(5):
            (self.repo / f"wip{n}").write_text("x")
            results.append(self.out("stop", CLAUDE) is not None)
        self.assertEqual(results, [True] * 5)


class SessionStartCase(GuardCase):
    def test_silent_without_grant(self):
        self.ok("add", "a")
        self.assertEqual(self.hook("sessionstart").stdout, "")

    def test_shapes(self):
        self.grant()
        self.ok("add", "a")
        claude = self.out("sessionstart", {"hook_event_name": "SessionStart"})
        text = claude["hookSpecificOutput"]["additionalContext"]
        self.assertIn("durable authorization", text)
        self.assertIn("T1", text)
        self.assertIn("force-push", text)
        self.assertIn("additional_context", self.out("sessionstart", {"hook_event_name": "sessionStart"}))
        os.environ["GROK_HOOK_EVENT"] = "SessionStart"
        self.assertIn("systemMessage", self.out("sessionstart"))
        del os.environ["GROK_HOOK_EVENT"]
        self.assertEqual(set(self.out("sessionstart", {"turn_id": "1"})), {"hookSpecificOutput"})


class PreToolUseCase(GuardCase):
    def denied(self, **tool_input):
        out = self.out("pretooluse", {"tool_name": "Bash", "tool_input": tool_input})
        if out is None:
            return False
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        return True

    def test_default_never_commands_hit_and_near_miss(self):
        cases = [
            ("git push --force origin x", "git push origin feat/force-thing"),
            ("git push --force-with-lease", "git push --follow-tags"),
            ("git -C sub push -f", "git push -u origin x"),
            ("git push origin +main", "git push origin a+b"),
            ("git push origin --delete old", "git push origin delete-me"),
            ("git push origin :old", "git push origin HEAD:main"),
            ("gh release create v1", "gh release view v1"),
            ("gh repo delete o/r", "gh repo view o/r"),
            ("git filter-repo --path x", "git log --grep filter"),
        ]
        self.grant()
        covered = set()
        for hit, miss in cases:
            with self.subTest(hit=hit):
                self.assertTrue(self.denied(command=hit))
                self.assertFalse(self.denied(command=miss))
                covered |= {p for p in loopctl.NEVER_COMMANDS if re.search(p, hit)}
        self.assertEqual(covered, set(loopctl.NEVER_COMMANDS))

    def test_never_commands_need_active_grant(self):
        self.assertFalse(self.denied(command="git push --force"))

    def test_self_granting(self):
        for command in ("loopctl grant --hours 9 --allow push", "python3 /x/scripts/loopctl.py resume",
                        "cd a && loopctl grant", "echo {} > .git/agent-loop/grant.json",
                        "cp /tmp/g .git/agent-loop/grant.json", "rm .git/agent-loop/PAUSE"):
            with self.subTest(command=command):
                self.assertTrue(self.denied(command=command))
        for command in ("loopctl grant --show", "loopctl grant --revoke", "loopctl grant --template",
                        "loopctl pause", "loopctl add 'resume work'", "cat .git/agent-loop/grant.json",
                        "grep grant scripts/loopctl.py", "ls PAUSE"):
            with self.subTest(command=command):
                self.assertFalse(self.denied(command=command))

    def test_file_writes(self):
        self.assertTrue(self.denied(file_path=str(self.d / "grant.json")))
        self.assertTrue(self.denied(file_path=".git/agent-loop/PAUSE"))
        self.assertFalse(self.denied(file_path=str(self.repo / "grant.json")))
        self.assertTrue(self.denied(command="*** Begin Patch\n*** Add File: .git/agent-loop/grant.json\n"))


class ReportCase(GuardCase):
    def test_one_line(self):
        self.ok("add", "a")
        line = self.hook("report").stdout.strip()
        self.assertEqual(len(line.splitlines()), 1)
        self.assertIn("grant none", line)
        self.assertIn("todo 1", line)


if __name__ == "__main__":
    unittest.main()
