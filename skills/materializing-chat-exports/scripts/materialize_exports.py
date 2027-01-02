#!/usr/bin/env python3
"""Normalize heterogeneous AI chat exports into a deterministic, redacted directory.

Supports JSONL transcripts, JSON conversation dumps, and Markdown chat logs.
Reads inputs strictly read-only, skips symlinks, redacts common secrets before
writing, computes SHA-256 provenance hashes, and writes all outputs atomically.

Usage:
  materialize_exports.py --input PATH --out DIR [--format md|jsonl|both]
                         [--redact | --no-redact] [--json]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "swe-skills.chat-export-index/1"
SUPPORTED_EXTENSIONS = {".jsonl", ".json", ".md", ".markdown", ".txt"}

# Redact private keys, common provider tokens, Bearer headers, and named secret fields.
PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)",
    re.S,
)
TOKEN_RE = re.compile(
    r"\b(?:sk|pk|rk)[-_][A-Za-z0-9_-]{12,}"
    r"|\bgh[pousr]_[A-Za-z0-9]{16,}"
    r"|\bgithub_pat_[A-Za-z0-9_]{16,}"
    r"|\bglpat-[A-Za-z0-9_-]{16,}"
    r"|\bAIza[0-9A-Za-z_-]{20,}"
    r"|\bya29\.[0-9A-Za-z_-]{16,}"
    r"|\bxox[a-z]-[0-9A-Za-z-]{10,}"
    r"|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"
    r"|\bhf_[A-Za-z0-9]{16,}"
    r"|\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]*",
)
BEARER_RE = re.compile(r"(\b(?:Bearer|Basic)\s+)[A-Za-z0-9._~+/=-]{8,}", re.I)
NAMED_SECRET_RE = re.compile(
    r"""((?:api[_-]?key|secret[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|secret|token|password|passwd|authorization)["']?\s*[:=]\s*)"""
    r"""("[^"\n]*"|'[^'\n]*'|(?:bearer\s+|basic\s+)?[^\s"',;\n]+)""",
    re.I,
)

MD_HEADING_RE = re.compile(
    r"^#{1,6}\s+(user|assistant|system|human|ai|model|tool)\b(?:\s*\(([^)]+)\))?(?:\s*[:\-]\s*(.*))?$",
    re.I,
)
MD_BOLD_RE = re.compile(
    r"^\*\*(user|assistant|system|human|ai|model|tool)\s*:?\*\*\s*:?\s*(.*)$",
    re.I,
)
MD_PLAIN_RE = re.compile(
    r"^(user|assistant|system|human|ai|model|tool)\s*:\s*(.*)$",
    re.I,
)

ROLE_ALIASES = {
    "user": "user",
    "human": "user",
    "prompt": "user",
    "assistant": "assistant",
    "ai": "assistant",
    "model": "assistant",
    "bot": "assistant",
    "system": "system",
    "developer": "system",
    "tool": "tool",
    "function": "tool",
}


def redact_text(text: str) -> str:
    """Replace private keys, tokens, Bearer credentials, and named secrets with [REDACTED]."""
    text = PRIVATE_KEY_RE.sub("[REDACTED]", text)
    text = BEARER_RE.sub(r"\1[REDACTED]", text)
    text = TOKEN_RE.sub("[REDACTED]", text)
    text = NAMED_SECRET_RE.sub(r"\1[REDACTED]", text)
    return text


def normalize_role(raw: Any) -> str:
    """Map heterogeneous speaker labels to canonical role names."""
    if not isinstance(raw, str):
        return "unknown"
    cleaned = raw.strip().lower()
    if cleaned in ROLE_ALIASES:
        return ROLE_ALIASES[cleaned]
    sanitized = re.sub(r"[^a-z0-9_-]+", "_", cleaned).strip("_")
    return sanitized or "unknown"


def extract_text(value: Any) -> str:
    """Flatten string, list-of-blocks, or dict message payloads into plain text."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        parts = [extract_text(item) for item in value]
        return "\n".join(p for p in parts if p)
    if isinstance(value, dict):
        btype = value.get("type")
        if btype == "thinking":
            return ""
        if btype == "tool_use":
            name = value.get("name") or "tool"
            return f"[tool_use: {name}]"
        for key in ("text", "content", "value", "message", "parts"):
            if key in value and value[key] is not None:
                extracted = extract_text(value[key])
                if extracted:
                    return extracted
        return ""
    return str(value)


def normalize_turn(record: dict[str, Any], idx: int) -> dict[str, Any] | None:
    """Convert one raw dict turn into a canonical message dict, or None if empty."""
    nested = record.get("message") if isinstance(record.get("message"), dict) else None
    author = record.get("author") if isinstance(record.get("author"), dict) else None

    raw_role = (
        record.get("role")
        or (nested.get("role") if nested else None)
        or (author.get("role") if author else None)
        or record.get("speaker")
        or record.get("sender")
        or record.get("type")
    )

    content_val = None
    if nested is not None and "content" in nested:
        content_val = nested.get("content")
    else:
        for key in ("content", "text", "message", "parts", "body"):
            if key in record and record[key] is not None:
                content_val = record[key]
                break

    text = extract_text(content_val).strip()
    if not text:
        return None

    turn: dict[str, Any] = {
        "index": idx,
        "role": normalize_role(raw_role),
        "content": text,
    }
    ts = record.get("timestamp") or record.get("created_at") or record.get("create_time")
    if ts is not None and str(ts).strip():
        turn["timestamp"] = str(ts).strip()
    return turn


def parse_jsonl(raw_text: str) -> list[list[dict[str, Any]]]:
    """Parse JSONL lines into a single session of normalized turns."""
    turns: list[dict[str, Any]] = []
    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        turn = normalize_turn(obj, len(turns))
        if turn is not None:
            turns.append(turn)
    return [turns] if turns else []


def _turns_from_list(items: list[Any]) -> list[dict[str, Any]]:
    turns: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        turn = normalize_turn(item, len(turns))
        if turn is not None:
            turns.append(turn)
    return turns


def parse_json_dump(raw_text: str) -> list[list[dict[str, Any]]]:
    """Parse JSON conversation objects or message arrays into one or more sessions."""
    data = json.loads(raw_text)
    if isinstance(data, dict):
        for key in ("messages", "turns", "items", "events", "conversation"):
            seq = data.get(key)
            if isinstance(seq, list):
                turns = _turns_from_list(seq)
                return [turns] if turns else []
        return []
    if isinstance(data, list):
        if data and all(
            isinstance(x, dict) and any(k in x for k in ("messages", "turns"))
            and not any(k in x for k in ("role", "content", "text"))
            for x in data
        ):
            sessions: list[list[dict[str, Any]]] = []
            for conv in data:
                seq = conv.get("messages") if isinstance(conv.get("messages"), list) else conv.get("turns")
                if isinstance(seq, list):
                    turns = _turns_from_list(seq)
                    if turns:
                        sessions.append(turns)
            return sessions
        turns = _turns_from_list(data)
        return [turns] if turns else []
    return []


def parse_markdown(raw_text: str) -> list[list[dict[str, Any]]]:
    """Parse heading- or bold-delimited Markdown chat logs into normalized turns."""
    turns: list[dict[str, Any]] = []
    current_role: str | None = None
    current_ts: str | None = None
    buf: list[str] = []
    in_fence = False

    def flush() -> None:
        nonlocal buf, current_role, current_ts
        if current_role is not None:
            body = "\n".join(buf).strip()
            if body:
                turn: dict[str, Any] = {
                    "index": len(turns),
                    "role": normalize_role(current_role),
                    "content": body,
                }
                if current_ts:
                    turn["timestamp"] = current_ts
                turns.append(turn)
        buf = []
        current_ts = None

    for line in raw_text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            if current_role is not None:
                buf.append(line)
            continue
        if not in_fence:
            m = MD_HEADING_RE.match(line)
            if m:
                flush()
                current_role = m.group(1)
                current_ts = m.group(2).strip() if m.group(2) else None
                inline = (m.group(3) or "").strip()
                if inline:
                    buf.append(inline)
                continue
            m = MD_BOLD_RE.match(line) or MD_PLAIN_RE.match(line)
            if m:
                flush()
                current_role = m.group(1)
                inline = (m.group(2) or "").strip()
                if inline:
                    buf.append(inline)
                continue
        if current_role is not None:
            buf.append(line)

    flush()
    return [turns] if turns else []


def detect_and_parse(path: Path, raw_text: str) -> tuple[str, list[list[dict[str, Any]]]]:
    """Infer format by extension (with JSON/JSONL fallback) and return (format_name, sessions)."""
    ext = path.suffix.lower()
    if ext == ".jsonl":
        return "jsonl", parse_jsonl(raw_text)
    if ext == ".json":
        try:
            return "json", parse_json_dump(raw_text)
        except ValueError:
            return "jsonl", parse_jsonl(raw_text)
    return "markdown", parse_markdown(raw_text)


def sanitize_slug(rel_path: str, sha_prefix: str, part: int | None = None) -> str:
    """Build a collision-free, path-safe session identifier."""
    stem = str(Path(rel_path).with_suffix("")).replace("/", "-")
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-.") or "session"
    suffix = f"--{part:03d}" if part is not None else ""
    return f"{safe}--{sha_prefix}{suffix}"


def atomic_write_text(dest: Path, content: str) -> None:
    """Atomically write UTF-8 text to dest using a sibling temporary file."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp-", dir=str(dest.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, dest)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def discover_inputs(input_path: Path) -> tuple[list[tuple[str, Path]], list[dict[str, str]]]:
    """Collect regular supported files under input_path without traversing symlinks."""
    skipped: list[dict[str, str]] = []
    if input_path.is_symlink():
        return [], [{"path": input_path.name, "reason": "symlink"}]
    if not input_path.exists():
        raise FileNotFoundError(f"Input path does not exist: {input_path}")
    if input_path.is_file():
        if input_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            return [], [{"path": input_path.name, "reason": "unsupported_extension"}]
        return [(input_path.name, input_path)], []

    files: list[tuple[str, Path]] = []
    for dirpath, dirnames, filenames in os.walk(input_path, topdown=True, followlinks=False):
        dp = Path(dirpath)
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            sub = dp / d
            if sub.is_symlink():
                skipped.append({"path": sub.relative_to(input_path).as_posix(), "reason": "symlink"})
            else:
                kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            fpath = dp / fname
            rel = fpath.relative_to(input_path).as_posix()
            if fpath.is_symlink():
                skipped.append({"path": rel, "reason": "symlink"})
                continue
            if fpath.suffix.lower() not in SUPPORTED_EXTENSIONS:
                skipped.append({"path": rel, "reason": "unsupported_extension"})
                continue
            files.append((rel, fpath))

    files.sort(key=lambda item: item[0])
    skipped.sort(key=lambda item: item["path"])
    return files, skipped


def render_markdown(
    session_id: str,
    source_path: str,
    source_sha256: str,
    turns: list[dict[str, Any]],
    redacted: bool,
) -> str:
    """Render normalized turns as deterministic Markdown."""
    lines = [
        f"# Session: {session_id}",
        "",
        f"- Source: `{source_path}`",
        f"- Source SHA-256: `{source_sha256}`",
        f"- Messages: {len(turns)}",
        f"- Redacted: {'true' if redacted else 'false'}",
        "",
    ]
    for turn in turns:
        label = turn["role"].capitalize()
        ts = turn.get("timestamp")
        heading = f"## {label} ({ts})" if ts else f"## {label}"
        lines.extend([heading, "", turn["content"], ""])
    return "\n".join(lines)


def render_jsonl(session_id: str, turns: list[dict[str, Any]]) -> str:
    """Render normalized turns as deterministic JSONL."""
    out_lines = []
    for turn in turns:
        row = {"session_id": session_id, **turn}
        out_lines.append(json.dumps(row, sort_keys=True, ensure_ascii=False))
    return ("\n".join(out_lines) + "\n") if out_lines else ""


def materialize(
    input_path: Path,
    out_dir: Path,
    fmt: str = "both",
    redact: bool = True,
) -> dict[str, Any]:
    """Materialize all supported chat exports from input_path into out_dir."""
    if out_dir.is_symlink():
        raise ValueError(f"Output path must not be a symlink: {out_dir}")

    files, skipped = discover_inputs(input_path)
    out_resolved = out_dir.resolve()
    sessions_meta: list[dict[str, Any]] = []
    total_messages = 0

    for rel_path, fpath in files:
        if fpath.is_symlink():
            skipped.append({"path": rel_path, "reason": "symlink"})
            continue
        raw_bytes = fpath.read_bytes()
        source_sha256 = hashlib.sha256(raw_bytes).hexdigest()
        raw_text = raw_bytes.decode("utf-8", errors="replace")

        source_format, parsed_sessions = detect_and_parse(fpath, raw_text)
        if not parsed_sessions:
            skipped.append({"path": rel_path, "reason": "empty_or_unparsed"})
            continue

        multi = len(parsed_sessions) > 1
        for idx, turns in enumerate(parsed_sessions):
            session_id = sanitize_slug(rel_path, source_sha256[:12], idx + 1 if multi else None)
            clean_turns: list[dict[str, Any]] = []
            roles: dict[str, int] = {}
            for turn in turns:
                content = redact_text(turn["content"]) if redact else turn["content"]
                clean_turn = {**turn, "content": content}
                clean_turns.append(clean_turn)
                roles[clean_turn["role"]] = roles.get(clean_turn["role"], 0) + 1

            outputs: dict[str, str] = {}
            if fmt in ("md", "both"):
                md_rel = f"sessions/{session_id}.md"
                md_dest = (out_dir / md_rel).resolve()
                if out_resolved not in md_dest.parents:
                    raise ValueError(f"Refusing to write outside output root: {md_dest}")
                md_text = render_markdown(session_id, rel_path, source_sha256, clean_turns, redact)
                atomic_write_text(md_dest, md_text)
                outputs["md"] = md_rel

            if fmt in ("jsonl", "both"):
                jl_rel = f"sessions/{session_id}.jsonl"
                jl_dest = (out_dir / jl_rel).resolve()
                if out_resolved not in jl_dest.parents:
                    raise ValueError(f"Refusing to write outside output root: {jl_dest}")
                jl_text = render_jsonl(session_id, clean_turns)
                atomic_write_text(jl_dest, jl_text)
                outputs["jsonl"] = jl_rel

            total_messages += len(clean_turns)
            sessions_meta.append(
                {
                    "message_count": len(clean_turns),
                    "outputs": outputs,
                    "roles": dict(sorted(roles.items())),
                    "session_id": session_id,
                    "source_format": source_format,
                    "source_path": rel_path,
                    "source_sha256": source_sha256,
                }
            )

    skipped.sort(key=lambda item: (item["path"], item["reason"]))
    index_data: dict[str, Any] = {
        "format": fmt,
        "redacted": redact,
        "schema": SCHEMA_VERSION,
        "session_count": len(sessions_meta),
        "sessions": sessions_meta,
        "skipped": skipped,
        "skipped_count": len(skipped),
        "total_messages": total_messages,
    }
    atomic_write_text(out_dir / "index.json", json.dumps(index_data, indent=2, sort_keys=True) + "\n")
    return index_data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Normalize heterogeneous AI chat exports into a deterministic, redacted directory.",
    )
    parser.add_argument("--input", required=True, help="Source export file or directory")
    parser.add_argument("--out", required=True, help="Target directory for materialized outputs")
    parser.add_argument("--format", choices=("md", "jsonl", "both"), default="both", help="Output format")
    redact_group = parser.add_mutually_exclusive_group()
    redact_group.add_argument("--redact", dest="redact", action="store_true", help="Redact secrets (default)")
    redact_group.add_argument("--no-redact", dest="redact", action="store_false", help="Disable secret redaction")
    parser.set_defaults(redact=True)
    parser.add_argument("--json", action="store_true", help="Emit index JSON to stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        index_data = materialize(
            input_path=Path(args.input),
            out_dir=Path(args.out),
            fmt=args.format,
            redact=args.redact,
        )
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(index_data, indent=2, sort_keys=True))
    else:
        print(
            f"materialized {index_data['session_count']} session(s), "
            f"{index_data['total_messages']} message(s), "
            f"{index_data['skipped_count']} skipped -> {args.out}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
