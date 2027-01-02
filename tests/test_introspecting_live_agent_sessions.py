"""Tests for introspecting-live-agent-sessions skill and session_watcher.py."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = (
    REPO_ROOT
    / "skills"
    / "introspecting-live-agent-sessions"
    / "scripts"
    / "session_watcher.py"
)
SKILL_MD = REPO_ROOT / "skills" / "introspecting-live-agent-sessions" / "SKILL.md"

sys.path.insert(0, str(SCRIPT_PATH.parent))
import session_watcher  # noqa: E402


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        for rec in records:
            handle.write(json.dumps(rec) + "\n")


def _append_jsonl(path: Path, records: list[dict]) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        for rec in records:
            handle.write(json.dumps(rec) + "\n")


class TestIntrospectingLiveAgentSessions(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp_path = Path(self._tmp.name)

    def test_skill_md_frontmatter_and_portability(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\nname: introspecting-live-agent-sessions\n"))
        self.assertIn("description: Use when ", text)
        for stage in ("build", "save", "extract", "infer", "persist"):
            self.assertIn(stage, text)
        self.assertIn("${SKILL_DIR}/scripts/session_watcher.py", text)

    def test_incremental_cursor_advancement_no_duplicate_rereads(self) -> None:
        logs_dir = self.tmp_path / "logs"
        state_path = self.tmp_path / "state" / "state.json"
        out_dir = self.tmp_path / "out"
        session_file = logs_dir / "codex-session.jsonl"

        initial_records = [
            {"type": "response_item", "payload": {"type": "function_call", "name": "read_file", "arguments": "{}"}},
            {"type": "response_item", "payload": {"type": "function_call", "name": "edit_file", "arguments": "{}"}},
        ]
        _write_jsonl(session_file, initial_records)

        first = session_watcher.run_cycle([logs_dir], state_path, out_dir, min_count=1)
        self.assertEqual(first["indexed_files"], 1)
        self.assertEqual(first["events_extracted"], 2)
        self.assertTrue(state_path.exists())

        # Re-running with no changes must extract 0 events and index 0 files.
        second = session_watcher.run_cycle([logs_dir], state_path, out_dir, min_count=1)
        self.assertEqual(second["indexed_files"], 0)
        self.assertEqual(second["events_extracted"], 0)

        # Appending one new line reads only that single new record.
        _append_jsonl(
            session_file,
            [{"type": "response_item", "payload": {"type": "function_call", "name": "run_command", "arguments": '{"CommandLine": "pytest tests/"}'}}],
        )
        third = session_watcher.run_cycle([logs_dir], state_path, out_dir, min_count=1)
        self.assertEqual(third["indexed_files"], 1)
        self.assertEqual(third["events_extracted"], 1)

    def test_secret_redaction_strips_keys_tokens_pem_and_long_hex_base64(self) -> None:
        pem_secret = "-----BEGIN " + "RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEAtestsecretdata\n-----END " + "RSA PRIVATE KEY-----"
        b64_token = "QWxhZGRpbjpvcGVuIHNlc2FtZSBhYmNkZWZnaGlqa2xtbm9wcXJzdHV2d3h5ejEyMzQ1Njc4OTA="
        hex_secret = "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4"
        fake_ghp = "ghp_" + "1234567890abcdef1234567890abcdef1234"
        fake_home = "/home/" + "alice"
        sample = (
            f"Authorization: Bearer supersecret_bearer_token_12345 "
            f"api_key='sk-proj-abcdefghijklmnopqrstuvwxyz123456' "
            f"{fake_ghp} "
            f"hex={hex_secret} "
            f"b64={b64_token} "
            f"path={fake_home}/secret/project "
            f"{pem_secret}"
        )

        redacted = session_watcher.redact_text(sample)
        self.assertNotIn("supersecret_bearer_token_12345", redacted)
        self.assertNotIn("sk-proj-abcdefghijklmnopqrstuvwxyz123456", redacted)
        self.assertNotIn(fake_ghp, redacted)
        self.assertNotIn(hex_secret, redacted)
        self.assertNotIn(b64_token, redacted)
        self.assertNotIn("MIIEowIBAAKCAQEAtestsecretdata", redacted)
        self.assertNotIn(fake_home, redacted)
        self.assertIn("[REDACTED_PEM]", redacted)
        self.assertIn("[REDACTED_HEX]", redacted)

    def test_recurring_pattern_inference_and_candidate_persistence(self) -> None:
        logs_dir = self.tmp_path / "logs"
        state_path = self.tmp_path / "state.json"
        out_dir = self.tmp_path / "out"

        # Claude-format session with repeated failure -> edit_file recovery and repeated workflow.
        fake_home = "/home/" + "alice"
        records = [
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "pytest tests/"}}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "is_error": True, "content": "FAILED tests/test_a.py api_key=sk-1234567890abcdef123456"}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "edit_file", "input": {"file_path": f"{fake_home}/repo/a.py"}}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "pytest tests/"}}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "is_error": True, "content": "FAILED tests/test_b.py Bearer tokensecret123456789"}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "edit_file", "input": {"file_path": f"{fake_home}/repo/b.py"}}]}},
        ]
        _write_jsonl(logs_dir / "claude-session.jsonl", records)

        # Also test Grok JSON array format in the same root.
        grok_file = logs_dir / "grok-session.json"
        grok_file.write_text(
            json.dumps(
                {
                    "messages": [
                        {"role": "assistant", "tool_name": "Bash", "command": "pytest tests/"},
                        {"role": "tool", "status": "error", "output": "Traceback error"},
                        {"role": "assistant", "tool_name": "edit_file"},
                    ]
                }
            ),
            encoding="utf-8",
        )

        summary = session_watcher.run_cycle([logs_dir], state_path, out_dir, min_count=2)
        self.assertGreaterEqual(summary["candidates_inferred"], 1)

        queue_file = out_dir / "candidates.jsonl"
        self.assertTrue(queue_file.exists())
        queue_lines = [json.loads(line) for line in queue_file.read_text(encoding="utf-8").splitlines() if line.strip()]
        slugs = [item["slug"] for item in queue_lines]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertTrue(any(s.startswith("fix-") for s in slugs))

        # Verify secrets and personal paths never leak into persisted JSONL or Markdown stubs.
        queue_text = queue_file.read_text(encoding="utf-8")
        self.assertNotIn("sk-1234567890abcdef123456", queue_text)
        self.assertNotIn("tokensecret123456789", queue_text)
        self.assertNotIn(fake_home, queue_text)

        stubs = list(out_dir.glob("*.md"))
        self.assertTrue(stubs)
        for stub in stubs:
            stub_text = stub.read_text(encoding="utf-8")
            self.assertTrue(stub_text.startswith("---\nname: "))
            self.assertNotIn("sk-1234567890abcdef123456", stub_text)

    def test_symlink_skipping(self) -> None:
        logs_dir = self.tmp_path / "logs"
        logs_dir.mkdir()
        outside_dir = self.tmp_path / "outside"
        outside_dir.mkdir()
        secret_log = outside_dir / "external.jsonl"
        _write_jsonl(secret_log, [{"tool_name": "Bash", "command": "ls"}])

        # Symlink file and symlink directory inside logs_dir must both be skipped.
        os.symlink(secret_log, logs_dir / "linked-file.jsonl")
        os.symlink(outside_dir, logs_dir / "linked-dir")

        real_log = logs_dir / "real.jsonl"
        _write_jsonl(real_log, [{"tool_name": "read_file"}])

        entries = session_watcher.build_index([logs_dir])
        paths = [e["path"] for e in entries]
        self.assertEqual(paths, [os.path.abspath(str(real_log))])

    def test_cli_once_exits_zero_with_valid_json(self) -> None:
        logs_dir = self.tmp_path / "logs"
        state_path = self.tmp_path / "state" / "state.json"
        out_dir = self.tmp_path / "out"
        _write_jsonl(
            logs_dir / "agy.jsonl",
            [
                {"step_index": 1, "tool_calls": [{"name": "read_file", "args": {}}]},
                {"step_index": 2, "tool_calls": [{"name": "edit_file", "args": {}}]},
                {"step_index": 3, "tool_calls": [{"name": "read_file", "args": {}}]},
                {"step_index": 4, "tool_calls": [{"name": "edit_file", "args": {}}]},
            ],
        )

        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT_PATH),
                "--once",
                "--root",
                str(logs_dir),
                "--state",
                str(state_path),
                "--out",
                str(out_dir),
                "--min-count",
                "2",
                "--json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["indexed_files"], 1)
        self.assertEqual(data["events_extracted"], 4)
        self.assertGreaterEqual(data["candidates_inferred"], 1)
        self.assertTrue(Path(data["queue_path"]).exists())


if __name__ == "__main__":
    unittest.main()
