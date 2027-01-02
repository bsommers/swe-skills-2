"""Tests for introspecting-live-agent-sessions skill and session_watcher.py."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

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


def test_skill_md_frontmatter_and_portability():
    text = SKILL_MD.read_text(encoding="utf-8")
    assert text.startswith("---\nname: introspecting-live-agent-sessions\n")
    assert "description: Use when " in text
    for stage in ("build", "save", "extract", "infer", "persist"):
        assert stage in text
    assert "${SKILL_DIR}/scripts/session_watcher.py" in text


def test_incremental_cursor_advancement_no_duplicate_rereads(tmp_path):
    logs_dir = tmp_path / "logs"
    state_path = tmp_path / "state" / "state.json"
    out_dir = tmp_path / "out"
    session_file = logs_dir / "codex-session.jsonl"

    initial_records = [
        {"type": "response_item", "payload": {"type": "function_call", "name": "read_file", "arguments": "{}"}},
        {"type": "response_item", "payload": {"type": "function_call", "name": "edit_file", "arguments": "{}"}},
    ]
    _write_jsonl(session_file, initial_records)

    first = session_watcher.run_cycle([logs_dir], state_path, out_dir, min_count=1)
    assert first["indexed_files"] == 1
    assert first["events_extracted"] == 2
    assert state_path.exists()

    # Re-running with no changes must extract 0 events and index 0 files.
    second = session_watcher.run_cycle([logs_dir], state_path, out_dir, min_count=1)
    assert second["indexed_files"] == 0
    assert second["events_extracted"] == 0

    # Appending one new line reads only that single new record.
    _append_jsonl(
        session_file,
        [{"type": "response_item", "payload": {"type": "function_call", "name": "run_command", "arguments": '{"CommandLine": "pytest tests/"}'}}],
    )
    third = session_watcher.run_cycle([logs_dir], state_path, out_dir, min_count=1)
    assert third["indexed_files"] == 1
    assert third["events_extracted"] == 1


def test_secret_redaction_strips_keys_tokens_pem_and_long_hex_base64():
    pem_begin = "-----BEGIN " + "RSA PRIVATE KEY-----"
    pem_end = "-----END " + "RSA PRIVATE KEY-----"
    pem_secret = f"{pem_begin}\nMIIEowIBAAKCAQEAtestsecretdata\n{pem_end}"
    b64_token = "QWxhZGRpbjpvcGVuIHNlc2FtZSBhYmNkZWZnaGlqa2xtbm9wcXJzdHV2d3h5ejEyMzQ1Njc4OTA="
    hex_secret = "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4"
    openai_tok = "sk" + "-proj-abcdefghijklmnopqrstuvwxyz123456"
    gh_tok = "ghp" + "_1234567890abcdef1234567890abcdef1234"
    sample_home = "/" + "home" + "/alice"
    sample = (
        f"Authorization: Bearer supersecret_bearer_token_12345 "
        f"api_key='{openai_tok}' "
        f"{gh_tok} "
        f"hex={hex_secret} "
        f"b64={b64_token} "
        f"path={sample_home}/secret/project "
        f"{pem_secret}"
    )

    redacted = session_watcher.redact_text(sample)
    assert "supersecret_bearer_token_12345" not in redacted
    assert openai_tok not in redacted
    assert gh_tok not in redacted
    assert hex_secret not in redacted
    assert b64_token not in redacted
    assert "MIIEowIBAAKCAQEAtestsecretdata" not in redacted
    assert sample_home not in redacted
    assert "[REDACTED_PEM]" in redacted
    assert "[REDACTED_HEX]" in redacted


def test_recurring_pattern_inference_and_candidate_persistence(tmp_path):
    logs_dir = tmp_path / "logs"
    state_path = tmp_path / "state.json"
    out_dir = tmp_path / "out"

    # Claude-format session with repeated failure -> edit_file recovery and repeated workflow.
    fake_key = "sk" + "-1234567890abcdef123456"
    fake_home = "/" + "home" + "/alice"
    records = [
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "pytest tests/"}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "is_error": True, "content": f"FAILED tests/test_a.py api_key={fake_key}"}]}},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "edit_file", "input": {"file_path": f"{fake_home}/repo/a.py"}}]}},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "pytest tests/"}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "is_error": True, "content": "FAILED tests/test_b.py " + "Bearer" + " tokensecret123456789"}]}},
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
    assert summary["candidates_inferred"] >= 1

    queue_file = out_dir / "candidates.jsonl"
    assert queue_file.exists()
    queue_lines = [json.loads(line) for line in queue_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    slugs = [item["slug"] for item in queue_lines]
    assert len(slugs) == len(set(slugs))
    assert any(s.startswith("fix-") for s in slugs)

    # Verify secrets and personal paths never leak into persisted JSONL or Markdown stubs.
    queue_text = queue_file.read_text(encoding="utf-8")
    assert fake_key not in queue_text
    assert "tokensecret123456789" not in queue_text
    assert fake_home not in queue_text

    stubs = list(out_dir.glob("*.md"))
    assert stubs
    for stub in stubs:
        stub_text = stub.read_text(encoding="utf-8")
        assert stub_text.startswith("---\nname: ")
        assert fake_key not in stub_text


def test_symlink_skipping(tmp_path):
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    outside_dir = tmp_path / "outside"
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
    assert paths == [os.path.abspath(str(real_log))]


def test_cli_once_exits_zero_with_valid_json(tmp_path):
    logs_dir = tmp_path / "logs"
    state_path = tmp_path / "state" / "state.json"
    out_dir = tmp_path / "out"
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
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["indexed_files"] == 1
    assert data["events_extracted"] == 4
    assert data["candidates_inferred"] >= 1
    assert Path(data["queue_path"]).exists()
