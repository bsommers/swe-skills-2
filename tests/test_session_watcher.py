"""Unit tests for skills/introspecting-live-agent-sessions/scripts/session_watcher.py."""

from __future__ import annotations

import json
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
                            {"name": "write_file", "args": {"Path": "/home/alice/project/scripts/a.py"}},
                            {"name": "write_file", "args": {"Path": "/Users/bob/project/scripts/b.py"}},
                        ],
                    },
                    {
                        "step_index": 1,
                        "type": "GENERIC",
                        "status": "DONE",
                        "created_at": "2026-06-01T10:00:10Z",
                        "exit_code": 1,
                        "content": (
                            f"Host 192.168.42.17 failed for /home/alice/repo and /Users/bob/work "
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
                "/home/alice",
                "/Users/bob",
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
                self.assertNotIn("/home/alice", draft_text)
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


if __name__ == "__main__":
    unittest.main()
