"""Unit tests for skills/introspecting-live-agent-sessions/scripts/session_watcher.py."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WATCHER = ROOT / "skills" / "introspecting-live-agent-sessions" / "scripts" / "session_watcher.py"

FAKE_GH = "ghp_" + "AbCd1234" * 4
FAKE_GHO = "gho_" + "XyZ98765" * 4
FAKE_AIZA = "AIza" + "SyB1234567890abcdefghij123456"
FAKE_SK = "sk-" + "proj9876543210abcdef"
FAKE_UUID = "84320ada-40fa-4018-8ebf-adec92444815"
FAKE_UUID_2 = "95431beb-510b-4129-9fc0-befd03555926"
HOME_ALICE = "/home/" + "alice"
USERS_BOB = "/Users/" + "bob"
HOME_USER = "/home/" + "user"
WIN_ALICE = "C:/Users/" + "alice"
WIN_BOB = "D:\\Users\\" + "bob"
FAKE_PEM = (
    "-----BEGIN " + "RSA PRIVATE KEY-----\n"
    "MIIEowIBAAKCAQEAtestfakekeybody1234567890\n"
    "-----END " + "RSA PRIVATE KEY-----"
)


def _write_jsonl(path: Path, records: list[dict], extra_raw: str = "") -> Path:
    lines = [json.dumps(r) for r in records]
    if extra_raw:
        lines.append(extra_raw)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


class TestSessionWatcher(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(WATCHER), *args],
            capture_output=True,
            text=True,
        )

    def test_parses_antigravity_and_claude_fixtures_with_failures_and_retries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            agy_log = _write_jsonl(
                tdir / "transcript_full.jsonl",
                [
                    {
                        "step_index": 0,
                        "type": "USER_INPUT",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:00Z",
                        "content": "Build a parser and slice godot sprite sheets.",
                    },
                    {
                        "step_index": 1,
                        "type": "PLANNER_RESPONSE",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:10Z",
                        "tool_calls": [
                            {"name": "run_command", "args": {"CommandLine": "pytest tests/unit"}},
                            {"name": "write_file", "args": {"Path": "scripts/helper.py"}},
                        ],
                    },
                    {
                        "step_index": 2,
                        "type": "GENERIC",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:20Z",
                        "exit_code": 1,
                        "content": "Command exited with code 1. Test timed out on retry 1.",
                    },
                    {
                        "step_index": 3,
                        "type": "PLANNER_RESPONSE",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:30Z",
                        "tool_calls": [
                            {"name": "run_command", "args": {"CommandLine": "pytest tests/unit"}},
                            {"name": "edit_file", "args": {"Path": "scripts/helper.py"}},
                        ],
                    },
                    {
                        "step_index": 4,
                        "type": "GENERIC",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:40Z",
                        "exit_code": 124,
                        "content": "Command exited with code 124. Timeout reached.",
                    },
                    {
                        "step_index": 5,
                        "type": "PLANNER_RESPONSE",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:01:00Z",
                        "content": "Finished diagnosing timeout.",
                    },
                ],
                extra_raw="{not-valid-json",
            )
            claude_log = _write_jsonl(
                tdir / "claude_session.jsonl",
                [
                    {
                        "type": "user",
                        "timestamp": "2026-06-01T11:00:00Z",
                        "message": {"content": "Parse multi-format JSONL transcripts."},
                    },
                    {
                        "type": "assistant",
                        "timestamp": "2026-06-01T11:00:15Z",
                        "message": {
                            "content": [
                                {"type": "tool_use", "name": "Bash", "input": {"command": "python3 -m unittest"}},
                            ]
                        },
                    },
                    {
                        "type": "user",
                        "timestamp": "2026-06-01T11:00:25Z",
                        "message": {
                            "content": [
                                {"type": "tool_result", "is_error": True, "content": "AssertionError: schema mismatch"},
                            ]
                        },
                    },
                    {
                        "type": "assistant",
                        "timestamp": "2026-06-01T11:00:45Z",
                        "message": {"content": [{"type": "text", "text": "Fixed the adapter."}]},
                    },
                ],
            )

            proc = self._run(
                "--logs", str(agy_log), str(claude_log),
                "--once",
                "--now", "2026-06-01T11:01:00Z",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)

            self.assertEqual(report["session_count"], 2)
            self.assertEqual(report["stalled_count"], 0)
            self.assertEqual(report["total_failures"], 3)

            by_fmt = {s["format"]: s for s in report["sessions"]}
            self.assertIn("antigravity", by_fmt)
            self.assertIn("claude", by_fmt)

            agy = by_fmt["antigravity"]
            self.assertEqual(agy["step_count"], 6)
            self.assertEqual(agy["malformed_lines"], 1)
            self.assertEqual(agy["duration_seconds"], 60.0)
            self.assertEqual(agy["tool_histogram"]["run_command"], 2)
            self.assertEqual(agy["failure_count"], 2)
            self.assertTrue(
                any(r["signature"] == "run_command:pytest tests/unit" and r["count"] == 2 for r in agy["retry_patterns"]),
                agy["retry_patterns"],
            )

            cl = by_fmt["claude"]
            self.assertEqual(cl["step_count"], 4)
            self.assertEqual(cl["failure_count"], 1)
            self.assertEqual(cl["tool_histogram"]["Bash"], 1)
            self.assertEqual(cl["state"], "completed")

    def test_stall_detection_running_and_idle_threshold(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            running_log = _write_jsonl(
                tdir / "running.jsonl",
                [
                    {
                        "step_index": 0,
                        "type": "PLANNER_RESPONSE",
                        "status": "RUNNING",
                        "created_at": "2026-06-01T10:00:00Z",
                        "tool_calls": [{"name": "run_command", "args": {"CommandLine": "sleep 999"}}],
                    }
                ],
            )
            idle_pending_log = _write_jsonl(
                tdir / "idle_pending.jsonl",
                [
                    {
                        "type": "assistant",
                        "timestamp": "2026-06-01T09:50:00Z",
                        "message": {
                            "content": [{"type": "tool_use", "name": "Bash", "input": {"command": "long-job"}}]
                        },
                    }
                ],
            )
            done_log = _write_jsonl(
                tdir / "done.jsonl",
                [
                    {
                        "step_index": 0,
                        "type": "PLANNER_RESPONSE",
                        "status": "DONE",
                        "created_at": "2026-06-01T09:00:00Z",
                        "content": "All tests passed.",
                    }
                ],
            )

            proc = self._run(
                "--logs", str(tdir),
                "--once",
                "--stall-seconds", "180",
                "--now", "2026-06-01T10:05:00Z",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)
            self.assertEqual(report["session_count"], 3)
            self.assertEqual(report["stalled_count"], 2)

            by_name = {Path(s["session_label"]).name: s for s in report["sessions"]}
            self.assertTrue(by_name["running.jsonl"]["stalled"])
            self.assertEqual(by_name["running.jsonl"]["stall_reason"], "running_step_idle_exceeded")
            self.assertTrue(by_name["idle_pending.jsonl"]["stalled"])
            self.assertEqual(by_name["idle_pending.jsonl"]["stall_reason"], "idle_exceeded")
            self.assertFalse(by_name["done.jsonl"]["stalled"])
            self.assertEqual(by_name["done.jsonl"]["state"], "completed")

    def test_redacts_home_paths_uuids_ipv4s_and_secrets_in_report_and_drafts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            leaky_dir = tdir / FAKE_UUID
            leaky_dir.mkdir()
            leaky_log = _write_jsonl(
                leaky_dir / "transcript.jsonl",
                [
                    {
                        "step_index": 0,
                        "type": "PLANNER_RESPONSE",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:00Z",
                        "tool_calls": [
                            {"name": "write_file", "args": {"Path": f"{HOME_ALICE}/project/scripts/a.py"}},
                            {"name": "write_file", "args": {"Path": f"{USERS_BOB}/project/scripts/b.py"}},
                        ],
                    },
                    {
                        "step_index": 1,
                        "type": "GENERIC",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:10Z",
                        "exit_code": 1,
                        "content": (
                            f"Host 192.168.42.17 failed for {HOME_ALICE}/repo and {USERS_BOB}/work "
                            f"uuid={FAKE_UUID} gh={FAKE_GH} gho={FAKE_GHO} google={FAKE_AIZA} "
                            f"openai={FAKE_SK} password=supersecretvalue"
                        ),
                    },
                ],
            )
            out_json = tdir / "out" / "report.json"
            draft_dir = tdir / "drafts"

            proc = self._run(
                "--logs", str(leaky_log),
                "--once",
                "--out", str(out_json),
                "--draft-dir", str(draft_dir),
                "--now", "2026-06-01T10:01:00Z",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report_text = out_json.read_text(encoding="utf-8")

            for forbidden in (
                HOME_ALICE,
                USERS_BOB,
                FAKE_UUID,
                "192.168.42.17",
                FAKE_GH,
                FAKE_GHO,
                FAKE_AIZA,
                FAKE_SK,
                "supersecretvalue",
            ):
                self.assertNotIn(forbidden, report_text, f"Leaked {forbidden} in report")

            self.assertIn("<HOME>", report_text)
            self.assertIn("<UUID>", report_text)
            self.assertIn("<IP>", report_text)
            self.assertIn("[REDACTED_TOKEN]", report_text)

            report = json.loads(report_text)
            self.assertTrue(report["drafts_written"], "Expected at least one candidate SKILL.md draft")
            for rel in report["drafts_written"]:
                draft_file = draft_dir / rel
                self.assertTrue(draft_file.is_file())
                draft_text = draft_file.read_text(encoding="utf-8")
                self.assertTrue(draft_text.startswith("---\nname: "))
                self.assertNotIn(HOME_ALICE, draft_text)
                self.assertNotIn(FAKE_UUID, draft_text)
                self.assertNotIn(FAKE_GH, draft_text)

    def test_deterministic_json_output_and_draft_routing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            log = _write_jsonl(
                tdir / "session.jsonl",
                [
                    {
                        "step_index": 0,
                        "type": "PLANNER_RESPONSE",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:00Z",
                        "content": "Exported godot .tscn scene and ran sprite slicing on canvas2d.",
                        "tool_calls": [
                            {"name": "write_file", "args": {"Path": "tools/slice.py"}},
                            {"name": "write_file", "args": {"Path": "tools/verify.py"}},
                        ],
                    },
                    {
                        "step_index": 1,
                        "type": "PLANNER_RESPONSE",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:30Z",
                        "content": "Updated godot .gd script and verified canvas2d output.",
                    },
                ],
            )
            out1 = tdir / "r1.json"
            out2 = tdir / "r2.json"
            drafts = tdir / "drafts"
            for out_path in (out1, out2):
                proc = self._run(
                    "--logs", str(log),
                    "--once",
                    "--out", str(out_path),
                    "--draft-dir", str(drafts),
                    "--now", "2026-06-01T10:01:00Z",
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(out1.read_text(encoding="utf-8"), out2.read_text(encoding="utf-8"))

            report = json.loads(out1.read_text(encoding="utf-8"))
            routes = {c["slug"]: c["route"] for c in report["candidate_skills"]}
            self.assertEqual(routes.get("recurring-script-creation"), "swe-skills-2")
            self.assertEqual(routes.get("domain-engine-pipeline"), "domain-skills")

    def test_watch_loop_terminates_after_max_cycles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            log = _write_jsonl(
                tdir / "live.jsonl",
                [
                    {
                        "step_index": 0,
                        "type": "PLANNER_RESPONSE",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:00Z",
                        "content": "Healthy step.",
                    }
                ],
            )
            out_json = tdir / "watch-report.json"
            proc = self._run(
                "--logs", str(log),
                "--watch",
                "--max-cycles", "2",
                "--interval", "0",
                "--out", str(out_json),
                "--now", "2026-06-01T10:00:30Z",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("cycle=")]
            self.assertEqual(len(lines), 2, proc.stdout)
            self.assertIn("cycle=1/2", lines[0])
            self.assertIn("cycle=2/2", lines[1])
            report = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(report["cycle"], 2)

    def test_codex_jsonl_call_id_correlation_turns_and_script_signal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            codex_log = _write_jsonl(
                tdir / "codex.jsonl",
                [
                    {
                        "type": "response_item",
                        "timestamp": "2026-06-01T12:00:00Z",
                        "payload": {
                            "type": "function_call",
                            "call_id": "call_shell_1",
                            "name": "shell",
                            "arguments": json.dumps({"command": "pytest tests/"}),
                        },
                    },
                    {
                        "type": "response_item",
                        "timestamp": "2026-06-01T12:00:05Z",
                        "payload": {
                            "type": "function_call",
                            "call_id": "call_write_1",
                            "name": "write_file",
                            "arguments": json.dumps({"path": "scripts/gen.py"}),
                        },
                    },
                    {
                        "type": "response_item",
                        "timestamp": "2026-06-01T12:00:10Z",
                        "payload": {
                            "type": "function_call",
                            "call_id": "call_patch_2",
                            "name": "apply_patch",
                            "arguments": json.dumps({"patch": "*** Update File: tools/run.sh\n+@@\n"}),
                        },
                    },
                    {
                        "type": "response_item",
                        "timestamp": "2026-06-01T12:00:15Z",
                        "payload": {
                            "type": "function_call_output",
                            "call_id": "call_shell_1",
                            "output": "Command exited with code 2\nAssertionError",
                        },
                    },
                    {
                        "type": "turn.failed",
                        "timestamp": "2026-06-01T12:00:20Z",
                        "error": "rate limit exceeded",
                    },
                    {
                        "type": "turn.completed",
                        "timestamp": "2026-06-01T12:00:30Z",
                        "content": "Recovered and finished.",
                    },
                ],
            )
            proc = self._run(
                "--logs", str(codex_log),
                "--once",
                "--now", "2026-06-01T12:01:00Z",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)
            sess = report["sessions"][0]
            self.assertEqual(sess["format"], "codex")
            self.assertEqual(sess["state"], "completed")
            self.assertFalse(sess["stalled"])
            self.assertEqual(sess["failure_count"], 2)
            # First failure must correlate to "shell" via call_id, not last tool "apply_patch".
            non_zero = [f for f in sess["failures"] if f["kind"] == "non_zero_exit"]
            self.assertEqual(len(non_zero), 1)
            self.assertEqual(non_zero[0]["tool"], "shell")
            self.assertEqual(non_zero[0]["exit_code"], 2)
            turn_fails = [f for f in sess["failures"] if f["kind"] == "turn_failed"]
            self.assertEqual(len(turn_fails), 1)
            sig_ids = {s["signal_id"]: s["count"] for s in sess["signals"]}
            self.assertEqual(sig_ids.get("recurring-script-creation"), 2)

    def test_active_non_stalled_running_vs_stalled_running_and_unindexed_completion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            _write_jsonl(
                tdir / "active_running.jsonl",
                [
                    {
                        "step_index": 0,
                        "type": "PLANNER_RESPONSE",
                        "status": "RUNNING",
                        "created_at": "2026-06-01T10:04:00Z",
                        "tool_calls": [{"name": "run_command", "args": {"CommandLine": "make build"}}],
                    }
                ],
            )
            _write_jsonl(
                tdir / "stalled_running.jsonl",
                [
                    {
                        "step_index": 0,
                        "type": "PLANNER_RESPONSE",
                        "status": "RUNNING",
                        "created_at": "2026-06-01T10:00:00Z",
                        "tool_calls": [{"name": "run_command", "args": {"CommandLine": "make hang"}}],
                    }
                ],
            )
            _write_jsonl(
                tdir / "unindexed_done.jsonl",
                [
                    {
                        "type": "PLANNER_RESPONSE",
                        "status": "RUNNING",
                        "created_at": "2026-06-01T10:00:00Z",
                        "content": "Working...",
                    },
                    {
                        "type": "PLANNER_RESPONSE",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:10Z",
                        "content": "Finished cleanly.",
                    },
                ],
            )

            proc = self._run(
                "--logs", str(tdir),
                "--once",
                "--stall-seconds", "180",
                "--now", "2026-06-01T10:05:00Z",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)
            by_name = {Path(s["session_label"]).name: s for s in report["sessions"]}

            self.assertEqual(by_name["active_running.jsonl"]["state"], "running")
            self.assertFalse(by_name["active_running.jsonl"]["stalled"])
            self.assertIsNone(by_name["active_running.jsonl"]["stall_reason"])

            self.assertEqual(by_name["stalled_running.jsonl"]["state"], "stalled")
            self.assertTrue(by_name["stalled_running.jsonl"]["stalled"])
            self.assertEqual(by_name["stalled_running.jsonl"]["stall_reason"], "running_step_idle_exceeded")

            self.assertEqual(by_name["unindexed_done.jsonl"]["state"], "completed")
            self.assertFalse(by_name["unindexed_done.jsonl"]["stalled"])
            self.assertEqual(report["stalled_count"], 1)

    def test_statusless_step_after_error_and_prose_exit_code_not_miscounted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            log = _write_jsonl(
                tdir / "prose_and_error.jsonl",
                [
                    {
                        "step_index": 0,
                        "type": "USER_INPUT",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:00Z",
                        "content": "Investigate why Command exited with code 1 happened yesterday.",
                    },
                    {
                        "step_index": 1,
                        "type": "PLANNER_RESPONSE",
                        "status": "ERROR",
                        "created_at": "2026-06-01T10:00:05Z",
                        "content": "Transient transport error.",
                    },
                    {
                        "step_index": 2,
                        "type": "PLANNER_RESPONSE",
                        "created_at": "2026-06-01T10:00:10Z",
                        "exit_code": True,
                        "content": "I explained that Command exited with code 1 is only prose here.",
                    },
                ],
            )
            proc = self._run(
                "--logs", str(log),
                "--once",
                "--now", "2026-06-01T10:00:20Z",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)
            sess = report["sessions"][0]
            # Only step 1's explicit ERROR should be counted; step 0/2 prose and bool exit_code ignored.
            self.assertEqual(sess["failure_count"], 1, sess["failures"])
            self.assertEqual(sess["failures"][0]["step"], 1)
            self.assertEqual(sess["failures"][0]["kind"], "step_error")

    def test_claude_tool_use_id_correlation_and_user_prompt_after_tool_result(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            log = _write_jsonl(
                tdir / "claude_corr.jsonl",
                [
                    {
                        "type": "assistant",
                        "timestamp": "2026-06-01T10:00:00Z",
                        "message": {
                            "content": [
                                {
                                    "type": "tool_use",
                                    "id": "tu_bash",
                                    "name": "Bash",
                                    "input": {"command": "pytest"},
                                },
                                {
                                    "type": "tool_use",
                                    "id": "tu_read",
                                    "name": "Read",
                                    "input": {"file_path": "README.md"},
                                },
                            ]
                        },
                    },
                    {
                        "type": "user",
                        "timestamp": "2026-06-01T10:00:10Z",
                        "message": {
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "tu_bash",
                                    "is_error": True,
                                    "content": "Command exited with code 1",
                                },
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "tu_read",
                                    "is_error": False,
                                    "content": "README body",
                                },
                            ]
                        },
                    },
                    {
                        "type": "user",
                        "timestamp": "2026-06-01T10:00:20Z",
                        "message": {
                            "content": [
                                {"type": "text", "text": "Please fix the failing test now."}
                            ]
                        },
                    },
                ],
            )
            proc = self._run(
                "--logs", str(log),
                "--once",
                "--stall-seconds", "180",
                "--now", "2026-06-01T10:05:00Z",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)
            sess = report["sessions"][0]
            self.assertEqual(sess["failure_count"], 1)
            self.assertEqual(sess["failures"][0]["tool"], "Bash")
            self.assertEqual(sess["failures"][0]["exit_code"], 1)
            # The user prompt right after tool_result must set pending user_input -> stalled after idle.
            self.assertTrue(sess["stalled"])
            self.assertEqual(sess["stall_reason"], "idle_exceeded")

    def test_routine_home_path_does_not_trigger_hygiene_signal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            log = _write_jsonl(
                tdir / "routine.jsonl",
                [
                    {
                        "step_index": 0,
                        "type": "PLANNER_RESPONSE",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:00Z",
                        "tool_calls": [
                            {"name": "read_file", "args": {"Path": f"{HOME_USER}/proj/file.py"}},
                            {"name": "read_file", "args": {"Path": f"{HOME_USER}/proj/other.py"}},
                        ],
                    },
                    {
                        "step_index": 1,
                        "type": "PLANNER_RESPONSE",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:10Z",
                        "content": f"Read {HOME_USER}/proj/file.py and verified module layout.",
                    },
                ],
            )
            proc = self._run(
                "--logs", str(log),
                "--once",
                "--now", "2026-06-01T10:00:20Z",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)
            sess = report["sessions"][0]
            sig_ids = {s["signal_id"] for s in sess["signals"]}
            self.assertNotIn("path-or-secret-leak-hygiene", sig_ids)
            self.assertNotIn(HOME_USER, proc.stdout)

    def test_redacts_pem_win_forward_slash_url_auth_and_distinguishes_uuid_workers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            dir1 = tdir / FAKE_UUID
            dir2 = tdir / FAKE_UUID_2
            dir1.mkdir()
            dir2.mkdir()
            log1 = _write_jsonl(
                dir1 / "transcript.jsonl",
                [
                    {
                        "step_index": 0,
                        "type": "GENERIC",
                        "status": "DONE",
                        "exit_code": 1,
                        "created_at": "2026-06-01T10:00:00Z",
                        "content": (
                            f"win1={WIN_ALICE}/work/app.py win2={WIN_BOB}\\repo "
                            f"url=https://deploy:s3cr3tPass@git.example.com/org/repo.git\n{FAKE_PEM}"
                        ),
                    }
                ],
            )
            log2 = _write_jsonl(
                dir2 / "transcript.jsonl",
                [
                    {
                        "step_index": 0,
                        "type": "PLANNER_RESPONSE",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:05Z",
                        "content": "Second worker finished.",
                    }
                ],
            )
            proc = self._run(
                "--logs", str(log1), str(log2),
                "--once",
                "--now", "2026-06-01T10:00:30Z",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            out = proc.stdout
            for forbidden in (
                WIN_ALICE,
                WIN_BOB,
                "deploy:s3cr3tPass",
                "s3cr3tPass",
                "MIIEowIBAAKCAQEAtestfakekeybody1234567890",
                FAKE_UUID,
                FAKE_UUID_2,
            ):
                self.assertNotIn(forbidden, out, f"Leaked {forbidden}")
            self.assertIn("win1=<HOME>/work/app.py", out)
            self.assertIn("[REDACTED_KEY]", out)
            self.assertIn("https://[REDACTED_CREDENTIALS]@git.example.com/org/repo.git", out)

            report = json.loads(out)
            self.assertEqual(report["session_count"], 2)
            labels = [s["session_label"] for s in report["sessions"]]
            ids = [s["session_id"] for s in report["sessions"]]
            self.assertEqual(len(set(labels)), 2, labels)
            self.assertEqual(len(set(ids)), 2, ids)

    def test_cli_validation_and_unreadable_file_handling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            valid_log = _write_jsonl(
                tdir / "ok.jsonl",
                [{"step_index": 0, "type": "PLANNER_RESPONSE", "status": "DONE", "content": "ok"}],
            )
            bad_cases = [
                ("--logs", str(valid_log), "--max-cycles", "0"),
                ("--logs", str(valid_log), "--interval", "-1"),
                ("--logs", str(valid_log), "--stall-seconds", "-1"),
                ("--logs", str(valid_log), "--min-signal-count", "0"),
                ("--logs", str(valid_log), "--now", "not-a-timestamp"),
                ("--logs", str(tdir / "does-not-exist.jsonl")),
            ]
            for args in bad_cases:
                proc = self._run(*args)
                self.assertEqual(proc.returncode, 2, f"Expected exit 2 for {args}, got {proc.returncode}: {proc.stderr}")

            if hasattr(os, "geteuid") and os.geteuid() != 0:
                locked = tdir / "locked.jsonl"
                locked.write_text('{"step_index": 0}\n', encoding="utf-8")
                os.chmod(locked, 0o000)
                try:
                    proc = self._run("--logs", str(locked), "--once")
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    report = json.loads(proc.stdout)
                    sess = report["sessions"][0]
                    self.assertEqual(sess["format"], "unreadable")
                    self.assertEqual(sess["state"], "error")
                    self.assertTrue(sess.get("error"))
                finally:
                    os.chmod(locked, 0o600)


if __name__ == "__main__":
    unittest.main()
