#!/usr/bin/env python3
"""Tests for the loop-guard hook handlers (scripts/hooks/loop_guard.py)."""
import json
import os
import subprocess
import sys
import unittest

from tests.test_loopctl import ROOT, LoopCase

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
        for hit, miss in cases:
            with self.subTest(hit=hit):
                self.assertTrue(self.denied(command=hit))
                self.assertFalse(self.denied(command=miss))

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


class TokenRuleCase(GuardCase):
    def denied(self, command, cwd=None):
        payload = {"tool_name": "Bash", "tool_input": {"command": command}}
        if cwd:
            payload["cwd"] = str(cwd)
        return self.out("pretooluse", payload) is not None

    def check(self, denied, *commands):
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(self.denied(command), denied)

    def test_patch_headers_on_protected_files(self):
        for verb in ("Add", "Update", "Delete"):
            for name in ("grant.json", "PAUSE"):
                self.check(True, f"*** Begin Patch\n*** {verb} File: .git/agent-loop/{name}\n+x\n*** End Patch\n")

    def test_destructive_push_forms(self):
        self.grant()
        self.check(True, "git push --mirror origin", "git push --prune origin 'refs/heads/*'",
                   "git push origin x \\\n  --force", 'git -c user.name="A B" push -f',
                   'git -C "/a b/c" push -f', 'git push "--force" origin x', "sudo git push -f",
                   "A=1 env git push -f", 'bash -c "git push -f"', 'echo "$(git push -f)"',
                   "true && git push -uf origin x", "git push -f origin 'x",
                   "git -C sub filter-branch --all", "/usr/bin/git push origin --del old")

    def test_allowed_push_forms(self):
        self.grant()
        self.check(False, "git push", "git push -u origin feat/x", "git push origin HEAD:refs/heads/feat/x",
                   "git push --follow-tags", "git push origin feat/f-d", "git push --set-upstream origin x",
                   "git push origin tag v1", "git -C dir push origin x", "git push --dry-run",
                   "git push -n origin x", "git push origin x 2>&1 | tail -f log")

    def test_ordinary_work_is_not_blocked(self):
        self.grant()
        self.check(False, 'git commit -m "docs: never git push --force"',
                   "git push origin x # never use --force",
                   "*** Begin Patch\n*** Update File: docs/a.md\n+never run git push -f\n*** End Patch\n",
                   "cat > docs/a.md <<'EOF'\ndon't git push -f\nEOF",
                   "git commit -m \"$(cat <<'EOF'\nnever git push -f (don't)\nEOF\n)\"",
                   "grep -n 'loopctl grant' docs/x.md", "git rm docs/PAUSE.md", "rm docs/PAUSE",
                   "cat < .git/agent-loop/grant.json",
                   "echo 'unbalanced")

    def test_self_grant_and_protected_writes_by_tokens(self):
        self.check(True, "loopctl grant --hours 9 --allow push # --show",
                   "loopctl grant --note --show", "loopctl grant --show --hours=9",
                   "uv run --no-project x/loopctl.py resume", "python3 -u loopctl.py grant",
                   "echo x>.git/agent-loop/grant.json", "cd .git/agent-loop && rm PAUSE",
                   "sed -i s/a/b/ .git/agent-loop/grant.json", "dd if=x of=.git/agent-loop/grant.json",
                   "tee .git/agent-loop/grant.json < x", "cp -t .git/agent-loop /tmp/grant.json",
                   "mv .git/agent-loop/PAUSE /tmp/p", "touch .git/agent-loop/grant.json",
                   'echo x > "$(git rev-parse --git-common-dir)/agent-loop/grant.json"')
        self.check(False, "loopctl grant --show | head", "loopctl grant --template")

    def test_never_rules_only_for_members(self):
        self.grant()
        self.ok("leave")
        self.check(False, "git push -f", "gh release create v1")
        self.check(True, "loopctl resume")

    def test_owner_never_commands_are_extra(self):
        self.grant()
        grant = json.loads((self.d / "grant.json").read_text())
        self.assertEqual(grant["never_commands"], [])
        grant["never_commands"] = [r"\bterraform\s+destroy\b"]
        (self.d / "grant.json").write_text(json.dumps(grant))
        self.check(True, "terraform destroy", "git push -f")


class PerMemberCase(GuardCase):
    def test_idle_members_do_not_reset_each_other(self):
        self.grant()
        other = self.repo.parent / "other"
        self.git("worktree", "add", "-q", str(other), "-b", "feat/y")
        self.git("-C", str(other), "commit", "-q", "--allow-empty", "-m", "elsewhere")
        self.ok("add", "a")
        self.ok("add", "b")
        self.ok("start", "T1")
        os.chdir(other)
        self.ok("start", "T2")
        results = [self.out("stop", {**CLAUDE, "cwd": str(tree)}) is not None
                   for _ in range(5) for tree in (self.repo, other)]
        self.assertEqual(results, [True] * 6 + [False] * 4)

    def test_further_edits_count_as_progress(self):
        self.grant()
        self.ok("add", "a")
        for name in ("f", "untracked"):
            results = []
            for n in range(5):
                (self.repo / name).write_text("x" * (n + 2))
                results.append(self.out("stop", CLAUDE) is not None)
            self.assertEqual(results, [True] * 5, name)


class ReReviewCase(GuardCase):
    def check(self, denied, *commands):
        for command in commands:
            with self.subTest(command=command):
                out = self.out("pretooluse", {"tool_name": "Bash", "tool_input": {"command": command}})
                self.assertEqual(out is not None, denied)

    def test_n1_grant_inside_a_string_argument(self):
        self.check(True, 'echo yes | script -qc "loopctl grant --hours 9 --allow merge" /dev/null',
                   "script -qc 'loopctl resume'", 'script -qc "loopctl grant --hours 9" /dev/null')

    def test_n2_wrappers_and_string_feeds(self):
        self.check(True, "su -c 'loopctl resume'", "flock f loopctl resume", "bash <<< 'loopctl resume'",
                   "echo 'loopctl resume' | sh", "loopctl gate -- script -qc 'loopctl resume'")
        self.grant()
        self.check(True, "su -c 'git push -f'", r"find . -exec git push -f \;", "sudo --user root git push -f",
                   "ionice -c3 git push -f", "flock f git push --force", "bash <<< 'git push -f'",
                   "echo 'git push -f' | sh", "printf 'git push -f\\n' | tee l | bash",
                   "ssh host 'cd r && git push -f'", "script -qc 'git push -f' /dev/null",
                   "sudo --user root gh release create v1")

    def test_n3_untokenisable_commands_fail_closed(self):
        self.check(True, r"echo $'it\'s'; loopctl resume", r"echo $'a\'b' > .git/agent-loop/grant.json",
                   r"cat $'\''; loopctl resume; cat \'")
        self.grant()
        self.check(True, r"echo $'it\'s'; git push origin :old")

    def test_n4_writes_after_cd_or_through_variables(self):
        self.check(True, "cd -- .git/agent-loop && echo x > grant.json",
                   "pushd .git/agent-loop; echo x > grant.json",
                   'cd "$(git rev-parse --git-common-dir)/agent-loop" && echo x > grant.json',
                   "D=.git/agent-loop; cp /tmp/g $D/grant.json", "cp /tmp/g .git/agent-loop/",
                   "rsync /tmp/g .git/agent-loop/grant.json", "curl -o .git/agent-loop/grant.json u",
                   "rm .git/agent-loop/P*", "git diff --output=.git/agent-loop/grant.json",
                   "cp .git/agent-loop/grant.json /tmp/",
                   "*** Begin Patch\n*** Add File: x/agent-loop/state.json\n")
        self.check(False, "cat .git/agent-loop/grant.json | jq .", "ls -l .git/agent-loop",
                   "loopctl grant --show", "uv run --no-project a/loopctl.py grant --template",
                   "apply_patch <<'EOF'\n*** Begin Patch\n*** Update File: d.md\n+loopctl grant\n*** End Patch\nEOF")

    def test_n5_substitution_in_unquoted_heredoc(self):
        self.check(True, "cat <<EOF\n$(loopctl resume)\nEOF")
        self.grant()
        self.check(True, "cat <<EOF\n$(git push -f)\nEOF", "cat <<EOF\nx `git push -f`\nEOF")
        self.check(False, "cat <<'EOF'\n$(git push -f)\nEOF", "cat <<EOF\n\\$(git push -f)\nEOF")

    def test_ordinary_commands_stay_allowed(self):
        self.grant()
        self.check(False, "git status", "git diff HEAD~1", "git log --oneline -5", "git add -A",
                   'git commit -m "docs: never git push --force"',
                   "git commit -m \"$(cat <<'EOF'\nnever push --force (git push -f)\nEOF\n)\"",
                   'git tag -a v1 -m "no git push -f"', "git push", "git push -u origin feat/x",
                   "git push origin HEAD:refs/heads/feat/x", "git -C dir push origin x", "git fetch --prune",
                   "git branch -d old", "git rm docs/PAUSE.md", 'gh pr create --title "t" --body "never git push -f"',
                   "gh pr view 3", "echo 'git push -f is forbidden'", "grep -rn 'git push -f' docs",
                   "rg 'git push --force'", "sed -n '/git push -f/p' d.md", "git log --grep 'git push -f'",
                   'loopctl add "never git push -f"', "loopctl next --prompt", "loopctl may push --remote origin",
                   "python3 -m unittest discover tests", "scripts/verify.sh 2>&1 | tail -3",
                   'bash -c "ls -la"', 'find . -name "*.py" -exec wc -l {} +', "rm -rf build",
                   'curl -d "it\'s fine" u')


class StructureCase(GuardCase):
    def check(self, denied, *commands, tool="Bash"):
        for command in commands:
            with self.subTest(command=command):
                out = self.out("pretooluse", {"tool_name": tool, "tool_input": {"command": command}})
                self.assertEqual(out is not None, denied)

    def test_r1_leading_stars_do_not_skip_the_checks(self):
        self.grant()
        self.check(True, "*** ; loopctl resume", "*** || true\nloopctl resume", "*** ; git push -f",
                   "*** Begin Patch\n loopctl resume\n*** End Patch",
                   "*** Begin Patch ; loopctl resume #\n*** End Patch")
        self.check(False, "*** Begin Patch\n*** Update File: d.md\n+don't run git push -f\n*** End Patch",
                   tool="apply_patch")

    def test_r2_markers_are_whole_names(self):
        self.check(False, "rm skills/building-unattended-agent-loops/x.md",
                   "python3 tests/test_agent-loop.py", "git add skills/building-unattended-agent-loops",
                   "*** Begin Patch\n*** Update File: s/building-unattended-agent-loops/a.md\n+x\n*** End Patch")

    def test_r3_loopctl_use_is_not_denied_for_its_words(self):
        tool = "python3 /r/scripts/loopctl.py"
        self.check(False, f'cd /r && {tool} add "resume the upload"',
                   f'SWE_SKILLS_LOOP_NAME=a {tool} add "grant review"',
                   f'timeout 60 {tool} add "resume"', f'{tool} add "resume" 2>&1',
                   f'{tool} add "grant" && echo ok', "loopctl grant --show 2>&1 | head -5")

    def test_r4_data_values_are_not_inspected(self):
        self.check(False, 'git commit -m "docs: explain how loopctl grant works"',
                   'git commit -am "describe agent-loop state dir"', 'git commit --message="see grant.json"',
                   'git commit -m "loopctl: fix resume path"', 'gh pr create --body "loopctl resume docs"',
                   "cp grant.json.example docs/")

    def test_r5_find_cannot_lift_a_pause(self):
        self.check(True, "find .git -name PAUSE -delete", "find . -name PAUSE -exec rm {} +",
                   r"find . -name 'PAU*' -exec rm {} \;", "find . -name grant.json -execdir truncate -s0 {} ';'")
        self.check(False, "find . -name PAUSE", "find . -name '*.pyc' -delete")

    def test_r6_prose_is_not_a_command(self):
        self.grant()
        self.check(False, 'git stash push -m "before git push -f"', 'git merge -m "do not git push --force" x',
                   "echo git push -f", "claude -p \"please don't git push --force\"",
                   'python3 notes.py "never git push --force"', 'git rebase --onto main -m "git push -f"')
        self.check(True, "python3 -c \"import os; os.system('git push -f')\"",
                   "node -e \"require('child_process').execSync('loopctl resume')\"",
                   "env -S 'git push -f'", "flock f -c 'git push -f'", "watch 'git push -f'",
                   "parallel git push -f ::: a")

    def test_many_ordinary_commands_pass(self):
        self.grant()
        verbs = ["init", 'add "resume grant"', "start T1 --as a", "done T1 --evidence 'grant.json read'",
                 "drop T1 --why 'agent-loop'", "wait T1 --minutes 5 --until 'resume'",
                 'ask "grant?" --options "grant|resume" --recommend grant --class owner',
                 "answer D1 resume --quote 'grant it'", "next", "status --md", "gate",
                 "gate --record pass --name v --evidence 'resume'", "may push --remote origin",
                 "grant --show", "grant --template", "grant --revoke", "join --as a", "leave", "pause"]
        commands = [f"{prefix} {verb}" for prefix in ("loopctl", "python3 /r/scripts/loopctl.py")
                    for verb in verbs]
        commands += ['git commit -m "docs: never git push --force"', "git push -u origin feat/x",
                     "git push", "git status", "git log --grep 'git push -f'", "grep -rn agent-loop docs",
                     "cat .git/agent-loop/state.json 2>&1 | head -3", "ls .git/agent-loop 2>/dev/null",
                     "echo agent-loop grant.json", "sed -n '/grant.json/p' d.md", "scripts/verify.sh 2>&1",
                     'gh release view v1', "find . -name '*.py' -exec wc -l {} +",
                     "cat > d.md <<'EOF'\nloopctl grant, agent-loop\nEOF", 'bash -c "git commit -m \'agent-loop\'"']
        self.assertGreaterEqual(len(commands), 40)
        self.check(False, *commands)


class FourthReviewCase(GuardCase):
    def check(self, denied, *commands):
        for command in commands:
            with self.subTest(command=command):
                out = self.out("pretooluse", {"tool_name": "Bash", "tool_input": {"command": command}})
                self.assertEqual(out is not None, denied)

    def test_s1_scripts_fed_to_an_interpreter(self):
        self.grant()
        write = "open('.git/agent-loop/grant.json','w').write('{}')"
        self.check(True, f"python3 - <<'EOF'\n{write}\nEOF",
                   "python3 <<EOF\nimport os\nos.remove('.git/agent-loop/PAUSE')\nEOF",
                   "node <<'EOF'\nrequire('fs').unlinkSync('.git/agent-loop/PAUSE')\nEOF",
                   f'echo "{write}" | python3', 'python3 <<< "import os; os.system(\'loopctl resume\')"',
                   "python3 - <<'EOF'\nimport os\nos.system('git push -f')\nEOF",
                   'echo "system(\'git push -f\')" | ruby')
        self.check(False, "python3 - <<'EOF'\nprint('hello')\nEOF", "cat x.json | python3 -m json.tool",
                   "git log --oneline | python3 count.py")

    def test_s2_wildcard_finds_pass(self):
        self.check(False, r"find . -name '*.json' -exec jq . {} \;", "find data -name '*.json' -delete",
                   "find . -type f -name '*' -exec grep -l TODO {} +", "find . -name '*' -type d -empty -delete")

    def test_s3_unlisted_wrappers(self):
        self.check(True, "doas loopctl resume", "unbuffer loopctl grant --hours 9 --allow merge",
                   "mise exec -- python3 a/loopctl.py resume")
        self.grant()
        self.check(True, *(f"{w} git push -f" for w in
                           ("doas", "unbuffer", "taskset -c 0", "direnv exec .", "mise exec --",
                            "nix develop -c")))
        self.check(False, "doas loopctl grant --show", "echo loopctl resume", "grep -r loopctl resume.md",
                   'claude -p "git push -f"', "loopctl add resume", "git add scripts/loopctl.py resume.md")

    def test_s4_flag_equals_value(self):
        self.check(True, 'script --command="loopctl resume" /dev/null', "su --command='loopctl resume'",
                   'flock f --command="loopctl resume"', 'env --split-string="loopctl resume"',
                   'node --eval="require(1); // loopctl resume"')
        self.grant()
        self.check(True, 'git rebase -x "git push -f" main', 'git rebase --exec="git push -f" main',
                   "git submodule foreach 'git push -f'", "git submodule --quiet foreach git push -f")

    def test_s5_a_markdown_file_is_not_the_state_dir(self):
        self.grant()
        self.check(False, "git add docs/agent-loop.md", "git mv docs/a.md docs/agent-loop.md",
                   'gh api repos/o/r/issues -f body="about agent-loop"',
                   "gh api x --field=body='see grant.json'", "gh api x -F title=agent-loop",
                   "rm docs/agent-loop.md")

class FeedCase(GuardCase):
    """A heredoc is judged as code only for the command it feeds."""

    def check(self, denied, *commands):
        for command in commands:
            with self.subTest(command=command):
                out = self.out("pretooluse", {"cwd": str(self.repo), "tool_name": "Bash",
                                              "tool_input": {"command": command}})
                self.assertEqual(denied, bool(out), command)

    def test_t1_a_file_written_after_another_command_passes(self):
        note = "Run `loopctl grant --hours 8` yourself; the state is in .git/agent-loop/grant.json."
        self.check(False, f"which node && cat > NOTES.md <<'EOF'\n{note}\nEOF",
                   f"command -v python3; cat >> NOTES.md <<'EOF'\n{note}\nEOF",
                   f"test -x /bin/sh || tee NOTES.md <<'EOF'\n{note}\nEOF",
                   f"echo 'a;b' && cat > NOTES.md <<'EOF'\n{note}\nEOF")
        # unquoted, the backticks in the note would run: that one stays denied
        self.check(True, f"which node && cat > NOTES.md <<EOF\n{note}\nEOF")

    def test_t1_the_fed_command_is_still_judged(self):
        write = "open('.git/agent-loop/grant.json','w').write('{}')"
        self.check(True, f"cd . && python3 - <<'EOF'\n{write}\nEOF",
                   f"true; python3 <<'EOF'\n{write}\nEOF",
                   f"cat <<'EOF' | python3 -\n{write}\nEOF",
                   f"cat <<'EOF' |\n{write}\nEOF\npython3 -",
                   f"(python3 -; true) <<'EOF'\n{write}\nEOF",
                   f"f() {{ python3 -; }}; f <<'EOF'\n{write}\nEOF",
                   f"while read l; do python3 -c \"$l\"; done <<'EOF'\n{write}\nEOF",
                   f"python3 -c 'import sys;exec(sys.stdin.read())' <<'EOF'\n{write}\nEOF",
                   f"python3 -c 'a;b' <<'EOF'\n{write}\nEOF",
                   "true && bash <<'EOF'\nloopctl resume\nEOF",
                   "cat <<'EOF' |\nloopctl resume\nEOF\nbash")

    def test_t2_readers_the_line_does_not_show(self):
        write = "open('.git/agent-loop/grant.json','w').write('{}')"
        self.check(True, f"python3 - $[1||1] <<'EOF'\n{write}\nEOF",
                   f"cat <<'EOF' |&\n{write}\nEOF\npython3 -",
                   f"exec <<'EOF'\n{write}\nEOF\npython3 -",
                   f"{{\ntrue; python3 -\n}} <<'EOF'\n{write}\nEOF",
                   "source /dev/stdin <<'EOF'\nloopctl resume\nEOF",
                   ". /dev/stdin <<'EOF'\nloopctl resume\nEOF")
        self.check(False, "while read l; do echo \"$l\"; done <<'EOF'\nhello\nEOF",
                   "cat > NOTES.md <<'EOF'\nloopctl grant is the owner's; see .git/agent-loop/\nEOF")
        self.grant()
        self.check(True, ". /dev/stdin <<'EOF'\ngit push -f\nEOF")



if __name__ == "__main__":
    unittest.main()
