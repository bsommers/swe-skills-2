#!/usr/bin/env python3
"""Tests for the standing-order loop CLI (loopctl.py)."""
import contextlib
import datetime as dt
import fcntl
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "running-standing-order-loops" / "scripts" / "loopctl.py"
_SPEC = importlib.util.spec_from_file_location("loopctl_under_test", SCRIPT)
loopctl = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(loopctl)


class LoopCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve() / "repo"
        self.repo.mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SWE_SKILLS_LOOP", "GIT_"))}
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        old = os.getcwd()
        os.chdir(self.repo)
        self.addCleanup(os.chdir, old)
        self.git("init", "-q", "-b", "feat/x")
        self.commit("one")
        self.d = self.repo / ".git" / "agent-loop"

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t", *args],
                       check=True, capture_output=True)

    def commit(self, text):
        (self.repo / "f").write_text(text)
        self.git("add", "f")
        self.git("commit", "-q", "-m", text)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = loopctl.main(list(args))
        return code, out.getvalue().strip(), err.getvalue().strip()

    def ok(self, *args):
        code, out, err = self.run_cli(*args)
        self.assertEqual(code, 0, f"{args}: {out} {err}")
        return out

    def grant(self, *extra, allow="push,pr-open,pr-edit,merge"):
        with mock.patch.object(loopctl, "is_interactive", return_value=True), \
                mock.patch("builtins.input", return_value="yes"):
            return self.ok("grant", "--hours", "2", "--allow", allow, *extra)

    def state(self):
        return json.loads((self.d / "state.json").read_text())


class StateCase(LoopCase):
    def test_state_dir_resolution(self):
        self.assertEqual(loopctl.state_dir(), self.d)
        os.environ["SWE_SKILLS_LOOP_DIR"] = "elsewhere"
        self.assertEqual(loopctl.state_dir(), self.repo / "elsewhere")
        del os.environ["SWE_SKILLS_LOOP_DIR"]
        with tempfile.TemporaryDirectory() as plain:
            self.assertEqual(loopctl.state_dir(plain), Path(plain).resolve() / ".agent-loop")

    def test_modes_and_atomic_write(self):
        self.ok("init")
        self.assertEqual(self.d.stat().st_mode & 0o777, 0o700)
        self.assertEqual((self.d / "state.json").stat().st_mode & 0o777, 0o600)
        before = (self.d / "state.json").read_text()
        with mock.patch.object(loopctl.os, "replace", side_effect=OSError("boom")):
            self.assertEqual(self.run_cli("add", "x")[0], 1)
        self.assertEqual((self.d / "state.json").read_text(), before)
        self.assertEqual([p.name for p in self.d.glob("*.tmp")], [])

    def test_transaction_holds_lock(self):
        with loopctl.transaction(self.d):
            with open(self.d / "state.lock") as fh, self.assertRaises(BlockingIOError):
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_parallel_adds_do_not_collide(self):
        procs = [subprocess.Popen([sys.executable, str(SCRIPT), "add", f"t{i}"],
                                  stdout=subprocess.DEVNULL) for i in range(8)]
        for p in procs:
            self.assertEqual(p.wait(), 0)
        self.assertEqual(len({t["id"] for t in self.state()["tasks"]}), 8)

    def test_status_words(self):
        self.assertEqual(self.ok("status", "--porcelain"), "idle none")
        self.ok("add", "a")
        self.assertEqual(self.ok("status", "--porcelain"), "work none")
        self.ok("wait", "T1", "--minutes", "5")
        self.assertEqual(self.ok("status", "--porcelain"), "waiting none")
        self.ok("ask", "q?", "--options", "a|b", "--recommend", "a", "--class", "owner", "--blocks", "T1")
        self.assertEqual(self.ok("status", "--porcelain"), "blocked none")
        self.ok("drop", "T1", "--why", "no")
        self.assertEqual(self.ok("status", "--porcelain"), "done none")


class NextCase(LoopCase):
    def test_order_blocking_and_exit_codes(self):
        self.assertEqual(self.run_cli("next")[0], 4)
        self.ok("add", "first")
        self.ok("add", "second")
        self.ok("ask", "q?", "--options", "a|b", "--recommend", "b", "--class", "owner", "--blocks", "T1")
        self.assertEqual(self.ok("next"), "T2 second")
        self.ok("done", "T2", "--evidence", "ok")
        self.assertEqual(self.run_cli("next")[:2], (3, "blocked: D1"))
        self.ok("answer", "D1", "a")
        self.assertEqual(self.ok("next"), "T1 first")
        self.ok("wait", "T1", "--minutes", "30", "--until", "CI")
        code, out, _ = self.run_cli("next")
        self.assertEqual(code, 6)
        self.assertIn("waiting until", out)

    def test_elapsed_wait_is_runnable(self):
        self.ok("add", "a")
        self.ok("wait", "T1", "--minutes", "0")
        self.assertEqual(self.ok("next"), "T1 a")

    def test_doing_first_and_foreign_claim_skipped(self):
        for title in ("a", "b", "c"):
            self.ok("add", title)
        self.ok("start", "T1", "--as", "other")
        self.ok("start", "T3", "--as", "me")
        self.assertEqual(self.ok("next", "--as", "me"), "T3 c")
        self.assertEqual(self.ok("next", "--as", "new"), "T2 b")
        self.assertEqual(self.run_cli("start", "T1", "--as", "me")[0], 1)

    def test_stale_claim_is_ignored(self):
        self.ok("add", "a")
        self.ok("start", "T1", "--as", "other")
        self.assertEqual(self.run_cli("next", "--as", "me")[0], 6)
        later = loopctl.now() + dt.timedelta(minutes=121)
        with mock.patch.object(loopctl, "now", return_value=later):
            self.assertEqual(self.ok("next", "--as", "me"), "T1 a")
        os.environ["SWE_SKILLS_LOOP_LEASE_MINUTES"] = "0"
        self.assertEqual(self.ok("next", "--as", "me"), "T1 a")

    def test_prompt_and_md(self):
        self.grant("--note", "go", "--take-recommended")
        self.ok("add", "a")
        self.ok("ask", "Which?", "--options", "x|y", "--recommend", "y", "--class", "owner")
        self.ok("ask", "Name?", "--options", "n|m", "--recommend", "n", "--class", "reversible")
        prompt = self.ok("next", "--prompt")
        self.assertNotIn("Taken", prompt)
        self.assertIn("Task T1: a", prompt)
        self.assertIn("loopctl may", prompt)
        md = self.ok("status", "--md")
        self.assertIn("1. D1 Which? Options: y (recommended), x", md)
        self.assertIn("D2 Name? -> n", md)


class DecisionCase(LoopCase):
    ASK = ("ask", "q?", "--options", "a|b", "--recommend", "a", "--blocks", "T1", "--class")

    def test_auto_take_needs_active_grant(self):
        self.ok("add", "t")
        self.assertEqual(self.ok(*self.ASK, "reversible"), "D1 open")
        self.grant()  # no --take-recommended
        self.assertEqual(self.ok(*self.ASK, "reversible"), "D2 open")
        self.grant("--take-recommended")
        self.assertEqual(self.ok(*self.ASK, "reversible"), "D3 taken: a")
        self.assertEqual(self.ok(*self.ASK, "owner"), "D4 open")
        self.assertEqual(self.state()["tasks"][0]["blocked_by"], ["D1", "D2", "D4"])
        self.ok("answer", "D3", "b")  # veto
        self.assertEqual(self.state()["decisions"][2]["by"], "owner")
        self.assertEqual(self.run_cli("answer", "D3", "a")[0], 1)


class GrantCase(LoopCase):
    def test_refuses_without_terminal(self):
        code, _, err = self.run_cli("grant", "--hours", "1", "--allow", "push")
        self.assertEqual(code, 2)
        self.assertIn("only the owner can grant", err)
        self.assertFalse((self.d / "grant.json").exists())

    def test_needs_typed_yes(self):
        with mock.patch.object(loopctl, "is_interactive", return_value=True), \
                mock.patch("builtins.input", return_value="y"):
            self.assertEqual(self.run_cli("grant", "--hours", "1", "--allow", "push")[0], 2)
        self.assertFalse((self.d / "grant.json").exists())

    def test_show_revoke_template(self):
        self.assertIn("never_commands", json.loads(self.ok("grant", "--template")))
        self.grant()
        self.assertEqual(json.loads(self.ok("grant", "--show"))["status"], "active")
        self.ok("grant", "--revoke")
        self.assertEqual(self.ok("grant", "--show"), "grant: none")

    def test_expiry_and_pause(self):
        self.grant()
        later = loopctl.now() + dt.timedelta(hours=3)
        with mock.patch.object(loopctl, "now", return_value=later):
            self.assertEqual(loopctl.grant_status(self.d), "expired")
        self.ok("pause")
        self.assertEqual(loopctl.grant_status(self.d), "paused")
        self.assertEqual(self.run_cli("resume")[0], 2)
        with mock.patch.object(loopctl, "is_interactive", return_value=True), \
                mock.patch("builtins.input", return_value="yes"):
            self.ok("resume")
        self.assertEqual(loopctl.grant_status(self.d), "active")


class MayCase(LoopCase):
    def refused(self, reason, *args):
        code, out, _ = self.run_cli("may", *args)
        self.assertEqual(code, 1, out)
        self.assertIn(reason, out)
        self.assertIn("ask the owner", out)

    def test_refusal_reasons(self):
        push = ("push", "--remote", "origin")
        self.refused("grant is none", *push)
        self.grant(allow="push,merge")
        self.refused("not allowed", "pr-open")
        self.refused("not allowed", "bogus")
        self.refused("never list", "release")
        self.refused("branch main does not match", *push, "--branch", "main")
        self.refused("remote up does not match", "push", "--remote", "up")
        self.refused("pass --remote", "push")
        self.refused("base dev does not match", "merge", "--base", "dev")
        self.refused("no gate", *push)
        self.ok("pause")
        self.refused("grant is paused", *push)

    def test_gate_tied_to_sha_and_clean_tree(self):
        self.grant()
        push = ("may", "push", "--remote", "origin")
        out = self.ok("gate", "--name", "v", "--", sys.executable, "-c", "print('fine')")
        self.assertRegex(out, r"^GATE v PASS \w{12} fine$")
        self.assertIn("gate v ran and passed", self.ok(*push))
        self.ok("may", "pr-edit")
        self.commit("two")
        self.refused("no gate", "push", "--remote", "origin")
        self.assertEqual(self.run_cli("gate", "--name", "v", "--", "false")[0], 1)
        self.refused("failed", "push", "--remote", "origin")
        (self.repo / "junk").write_text("x")
        self.ok("gate", "--name", "v", "--record", "pass", "--evidence", "elsewhere")
        self.refused("dirty tree", "push", "--remote", "origin")
        (self.repo / "junk").unlink()
        self.ok("gate", "--name", "v", "--record", "pass", "--evidence", "elsewhere")
        self.assertIn("recorded as passed (not run here)", self.ok(*push))

    def test_grant_reminds_the_owner_where_enforcement_lives(self):
        self.ok("init")
        self.assertIn("not a lock", self.grant())
        self.assertIn("not a lock", self.grant(allow="push"))
        self.assertNotIn("not a lock", self.grant(allow="pr-edit"))

    def test_grant_gate_must_be_run_not_recorded(self):
        check = f"{sys.executable} -c pass"
        self.grant("--gate", check)
        push = ("push", "--remote", "origin")
        self.ok("gate", "--name", "v", "--record", "pass", "--evidence", "elsewhere")
        self.refused("needs its own gate", *push)
        self.ok("gate", "--", sys.executable, "-c", "print(1)")
        self.refused("needs its own gate", *push)
        self.assertRegex(self.ok("gate"), r"PASS")
        self.ok("may", *push)
        self.commit("two")
        self.refused("no gate", *push)

    def test_gate_without_command_or_grant_gate_is_an_error(self):
        self.grant()
        self.assertEqual(self.run_cli("gate")[0], 1)

    def test_join_leave_and_answer_quote(self):
        self.assertIn("joined", self.ok("join", "--as", "a1"))
        self.assertEqual([m["by"] for m in self.state()["members"]], ["a1"])
        self.ok("join", "--as", "a2")
        self.assertEqual([m["by"] for m in self.state()["members"]], ["a2"])
        self.ok("leave")
        self.assertEqual(self.state()["members"], [])
        self.ok("ask", "q", "--options", "a|b", "--recommend", "a", "--class", "owner")
        self.ok("answer", "D1", "b", "--quote", "use b")
        self.assertEqual(self.state()["decisions"][0]["quote"], "use b")


class ReviewCase(LoopCase):
    PUSH = ("may", "push", "--remote", "origin")

    def refused(self, reason, *args):
        code, out, _ = self.run_cli(*args)
        self.assertEqual(code, 1, out)
        self.assertIn(reason, out)

    def test_push_checks_the_gate_of_the_pushed_branch(self):
        self.grant()
        self.git("checkout", "-q", "-b", "feat/bad")
        self.commit("ungated")
        self.git("checkout", "-q", "-b", "main", "feat/x")
        self.ok("gate", "--name", "v", "--", "true")
        self.refused("no gate", *self.PUSH, "--branch", "feat/bad")
        self.refused("cannot resolve", *self.PUSH, "--branch", "feat/none")
        self.assertIn("at ", self.ok(*self.PUSH, "--branch", "feat/x"))

    def test_merge_sha(self):
        self.grant()
        old = loopctl.git(self.repo, "rev-parse", "HEAD")
        self.ok("gate", "--name", "v", "--", "true")
        self.commit("two")
        merge = ("may", "merge", "--base", "main")
        self.refused("no gate", *merge)
        self.assertIn(old[:12], self.ok(*merge, "--sha", old))
        self.refused("cannot resolve", *merge, "--sha", "f" * 40)

    def test_gate_always_runs_at_the_top_level(self):
        (self.repo / "scripts").mkdir()
        (self.repo / ".gitignore").write_text("sub/\n")
        for root, code in ((self.repo, 1), (self.repo / "sub", 0)):
            script = root / "scripts" / "verify.sh"
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text(f"#!/bin/sh\nexit {code}\n")
            script.chmod(0o755)
        self.git("add", ".gitignore", "scripts")
        self.git("commit", "-q", "-m", "gate")
        self.grant("--gate", "scripts/verify.sh")
        os.chdir(self.repo / "sub")
        self.assertEqual(self.run_cli("gate")[0], 1)
        self.assertEqual(self.state()["gates"][-1]["cwd"], str(self.repo))
        self.refused("failed", *self.PUSH)

    def test_gate_from_elsewhere_does_not_satisfy_the_grant_gate(self):
        self.grant("--gate", "true")
        self.ok("gate")
        state = self.state()
        state["gates"][-1]["cwd"] = str(self.repo / "sub")
        (self.d / "state.json").write_text(json.dumps(state))
        self.refused("needs its own gate", *self.PUSH)

    def test_only_plain_names(self):
        self.grant()
        self.ok("gate", "--name", "v", "--", "true")
        for flag, value in (("--branch", "feat/x:main"), ("--branch", "feat/x..y"), ("--branch", "+feat/x"),
                            ("--remote", "origin x"), ("--base", "main:x")):
            with self.subTest(value=value):
                args = ("may", "merge", "--base", value) if flag == "--base" else \
                    (*self.PUSH, f"{flag}={value}")
                self.refused("not a plain name", *args)

    def test_fresh_claim_needs_same_name_and_tree(self):
        self.ok("add", "a")
        self.ok("start", "T1")
        self.assertEqual(self.state()["tasks"][0]["claim"]["by"], "agent@repo")
        other = self.repo.parent / "other"
        self.git("worktree", "add", "-q", str(other), "-b", "feat/y")
        os.chdir(other)
        self.assertEqual(self.run_cli("start", "T1")[0], 1)
        self.assertEqual(self.run_cli("start", "T1", "--as", "agent@repo")[0], 1)
        self.assertEqual(self.run_cli("next")[0], 6)
        self.assertEqual(self.run_cli("next", "--as", "agent@repo")[0], 6)


class BranchTipCase(LoopCase):
    def test_n6_sha_must_be_the_tip_of_the_branch(self):
        self.grant()
        old = loopctl.git(self.repo, "rev-parse", "HEAD")
        self.ok("gate", "--name", "v", "--", "true")
        self.git("checkout", "-q", "-b", "feat/bad")
        self.commit("ungated")
        for args in (("pr-open",), ("push", "--remote", "origin")):
            with self.subTest(args=args):
                code, out, _ = self.run_cli("may", *args, "--branch", "feat/bad", "--sha", old)
                self.assertEqual(code, 1, out)
                self.assertIn("not the tip", out)
                self.assertEqual(self.run_cli("may", *args, "--sha", old)[0], 1)
        self.ok("may", "merge", "--base", "main", "--sha", old)
        self.ok("may", "pr-open", "--branch", "feat/x", "--sha", old)


if __name__ == "__main__":
    unittest.main()
