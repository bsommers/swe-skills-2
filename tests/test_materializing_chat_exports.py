"""Unit tests for materializing-chat-exports CLI and normalizers."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

TOOL = (
    Path(__file__).resolve().parent.parent
    / "skills/materializing-chat-exports/scripts/materialize_exports.py"
)

FAKE_OPENAI_KEY = "sk-" + "AbCdEf1234567890" * 2
FAKE_BEARER = "Bearer " + "tok_live_" + "xyz1234567890"
FAKE_PRIV_KEY = (
    "-----BEGIN " + "RSA PRIVATE KEY-----\n"
    "MIIBOgIBAAJBAKj34GkxFhD901234567890\n"
    "-----END " + "RSA PRIVATE KEY-----"
)


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_jsonl_normalization_and_sha256_provenance(tmp_path: Path) -> None:
    src = tmp_path / "exports"
    src.mkdir()
    jl_file = src / "session.jsonl"
    records = [
        {"role": "user", "content": "Hello world", "timestamp": "2026-01-01T00:00:00Z"},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "Hi there"}]}},
        {"role": "human", "text": "Follow up"},
    ]
    raw_bytes = ("\n".join(json.dumps(r) for r in records) + "\n").encode("utf-8")
    jl_file.write_bytes(raw_bytes)
    expected_sha = hashlib.sha256(raw_bytes).hexdigest()

    out = tmp_path / "out"
    res = _run_cli("--input", str(src), "--out", str(out), "--format", "both", "--json")
    assert res.returncode == 0, res.stderr

    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert json.loads(res.stdout) == index
    assert index["session_count"] == 1
    assert index["total_messages"] == 3

    meta = index["sessions"][0]
    assert meta["source_path"] == "session.jsonl"
    assert meta["source_sha256"] == expected_sha
    assert meta["message_count"] == 3
    assert meta["roles"] == {"assistant": 1, "user": 2}

    jsonl_lines = [
        json.loads(line)
        for line in (out / meta["outputs"]["jsonl"]).read_text(encoding="utf-8").splitlines()
    ]
    assert [row["role"] for row in jsonl_lines] == ["user", "assistant", "user"]
    assert [row["content"] for row in jsonl_lines] == ["Hello world", "Hi there", "Follow up"]

    md_text = (out / meta["outputs"]["md"]).read_text(encoding="utf-8")
    assert expected_sha in md_text
    assert "## User (2026-01-01T00:00:00Z)" in md_text
    assert "Hi there" in md_text


def test_json_conversation_normalization(tmp_path: Path) -> None:
    src = tmp_path / "exports"
    src.mkdir()
    (src / "obj_messages.json").write_text(
        json.dumps(
            {
                "id": "conv-1",
                "messages": [
                    {"role": "system", "content": "Be concise."},
                    {"role": "user", "content": "Status?"},
                    {"role": "model", "parts": [{"text": "All green."}]},
                ],
            }
        ),
        encoding="utf-8",
    )
    (src / "array_turns.json").write_text(
        json.dumps(
            [
                {"role": "user", "text": "Ping"},
                {"role": "ai", "text": "Pong"},
            ]
        ),
        encoding="utf-8",
    )

    out = tmp_path / "out"
    res = _run_cli("--input", str(src), "--out", str(out), "--format", "jsonl")
    assert res.returncode == 0, res.stderr

    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert index["session_count"] == 2
    assert index["total_messages"] == 5

    by_source = {s["source_path"]: s for s in index["sessions"]}
    assert set(by_source) == {"array_turns.json", "obj_messages.json"}
    assert "md" not in by_source["obj_messages.json"]["outputs"]

    obj_rows = [
        json.loads(line)
        for line in (out / by_source["obj_messages.json"]["outputs"]["jsonl"])
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert [r["role"] for r in obj_rows] == ["system", "user", "assistant"]
    assert obj_rows[2]["content"] == "All green."


def test_markdown_normalization_ignores_fenced_headings(tmp_path: Path) -> None:
    src = tmp_path / "exports"
    src.mkdir()
    (src / "chat.md").write_text(
        "\n".join(
            [
                "## User",
                "Explain headings:",
                "```markdown",
                "## Assistant",
                "Not a real turn split.",
                "```",
                "",
                "**Assistant:** Sure, here is an example.",
                "",
                "**User:** Thanks!",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    out = tmp_path / "out"
    res = _run_cli("--input", str(src), "--out", str(out), "--format", "jsonl")
    assert res.returncode == 0, res.stderr

    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert index["session_count"] == 1
    assert index["total_messages"] == 3

    rows = [
        json.loads(line)
        for line in (out / index["sessions"][0]["outputs"]["jsonl"])
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert [r["role"] for r in rows] == ["user", "assistant", "user"]
    assert "Not a real turn split." in rows[0]["content"]
    assert rows[1]["content"] == "Sure, here is an example."
    assert rows[2]["content"] == "Thanks!"


def test_secret_redaction_and_no_redact_flag(tmp_path: Path) -> None:
    src = tmp_path / "exports"
    src.mkdir()
    (src / "secrets.jsonl").write_text(
        json.dumps(
            {
                "role": "user",
                "content": f"Use {FAKE_OPENAI_KEY} and {FAKE_BEARER}\n{FAKE_PRIV_KEY}",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    out_redacted = tmp_path / "out_redacted"
    res = _run_cli("--input", str(src), "--out", str(out_redacted), "--format", "both")
    assert res.returncode == 0, res.stderr

    index = json.loads((out_redacted / "index.json").read_text(encoding="utf-8"))
    assert index["redacted"] is True
    session = index["sessions"][0]
    for rel in session["outputs"].values():
        text = (out_redacted / rel).read_text(encoding="utf-8")
        assert "AbCdEf1234567890" not in text
        assert "tok_live_" not in text
        assert "MIIBOgIBAAJBAKj34GkxFhD901234567890" not in text
        assert "[REDACTED]" in text

    out_raw = tmp_path / "out_raw"
    res_raw = _run_cli("--input", str(src), "--out", str(out_raw), "--format", "jsonl", "--no-redact")
    assert res_raw.returncode == 0, res_raw.stderr
    raw_index = json.loads((out_raw / "index.json").read_text(encoding="utf-8"))
    assert raw_index["redacted"] is False
    raw_out = (out_raw / raw_index["sessions"][0]["outputs"]["jsonl"]).read_text(encoding="utf-8")
    assert "AbCdEf1234567890" in raw_out


def test_deterministic_index_and_hash_stability(tmp_path: Path) -> None:
    src = tmp_path / "exports"
    src.mkdir()
    (src / "b.md").write_text("## User\nSecond\n## Assistant\nReply\n", encoding="utf-8")
    (src / "a.jsonl").write_text(json.dumps({"role": "user", "content": "First"}) + "\n", encoding="utf-8")

    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"
    assert _run_cli("--input", str(src), "--out", str(out1)).returncode == 0
    assert _run_cli("--input", str(src), "--out", str(out2)).returncode == 0

    idx1 = (out1 / "index.json").read_bytes()
    idx2 = (out2 / "index.json").read_bytes()
    assert idx1 == idx2

    parsed = json.loads(idx1.decode("utf-8"))
    assert [s["source_path"] for s in parsed["sessions"]] == ["a.jsonl", "b.md"]
    for s in parsed["sessions"]:
        for rel in s["outputs"].values():
            assert (out1 / rel).read_bytes() == (out2 / rel).read_bytes()


def test_skips_symlinks_without_reading_targets(tmp_path: Path) -> None:
    outside = tmp_path / "outside_secret.jsonl"
    outside.write_text(json.dumps({"role": "user", "content": "SHOULD_NOT_APPEAR"}) + "\n", encoding="utf-8")

    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    (outside_dir / "hidden.jsonl").write_text(
        json.dumps({"role": "user", "content": "DIR_SYMLINK_SECRET"}) + "\n",
        encoding="utf-8",
    )

    src = tmp_path / "exports"
    src.mkdir()
    (src / "valid.jsonl").write_text(json.dumps({"role": "user", "content": "Safe message"}) + "\n", encoding="utf-8")
    os.symlink(outside, src / "link.jsonl")
    os.symlink(outside_dir, src / "linked_dir")

    out = tmp_path / "out"
    res = _run_cli("--input", str(src), "--out", str(out), "--format", "both")
    assert res.returncode == 0, res.stderr

    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert index["session_count"] == 1
    assert index["skipped"] == [
        {"path": "link.jsonl", "reason": "symlink"},
        {"path": "linked_dir", "reason": "symlink"},
    ]
    all_written = "".join(p.read_text(encoding="utf-8") for p in out.rglob("*") if p.is_file())
    assert "SHOULD_NOT_APPEAR" not in all_written
    assert "DIR_SYMLINK_SECRET" not in all_written
