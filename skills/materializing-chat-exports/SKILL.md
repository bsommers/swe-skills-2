---
name: materializing-chat-exports
description: Use when converting heterogeneous AI chat or session exports (JSONL transcripts, JSON conversation dumps, or Markdown chat logs) into a normalized, redacted, tool-ready directory with provenance hashes.
---

# Materializing Chat Exports

## Overview

Raw chat exports arrive in incompatible shapes (JSONL event streams, nested JSON dumps, or Markdown logs) and often contain live credentials or symlinks. Materialize them into a deterministic, redacted, tool-ready directory before running downstream analysis (`abstracting-lessons-from-sessions`) or handoff workflows (`handing-off-sessions`).

## Procedure

1. Identify the source export file or directory and choose a dedicated output directory.
2. Run the materializer script:
   ```bash
   python3 "${SKILL_DIR}/scripts/materialize_exports.py" \
     --input <raw-exports-path> \
     --out <materialized-dir> \
     --format both \
     --redact \
     --json
   ```
3. Inspect `<materialized-dir>/index.json` to verify:
   - `session_count`, `total_messages`, and per-session `source_sha256` hashes.
   - `skipped` entries (such as symlinks or unsupported files).
4. Point downstream readers at `<materialized-dir>/sessions/` (`*.md` for human or LLM reading, `*.jsonl` for structured filtering).

## Supported Input Formats

- **JSONL (`.jsonl`)**: One JSON object per line with `role` or `type` and `content`, `text`, `message`, or `parts`.
- **JSON (`.json`)**: A list of turn objects, a conversation object with `messages` or `turns`, or a list of conversation objects.
- **Markdown (`.md`, `.markdown`, `.txt`)**: Role-delimited transcripts using headings (`## User`, `## Assistant`) or bold prefixes (`**User:**`, `**Assistant:**`), ignoring headings inside fenced code blocks.

## Safety Rules

- **Read-only on sources**: Never modify, move, or delete files inside `--input`.
- **No symlink traversal**: Skip symlinked files and symlinked directories during discovery; record them under `skipped` in `index.json`.
- **Redact before writing**: Keep `--redact` enabled (default) so private keys, Bearer tokens, API keys, and named secrets are replaced with `[REDACTED]` before any output file is written. Use `--no-redact` only in isolated, non-sensitive local debugging.
- **Atomic writes**: Write outputs to temporary files in the target directory, sync, and rename atomically via `os.replace` so partial outputs never appear.
- **Deterministic output**: Repeated runs over identical inputs produce byte-for-byte identical `index.json` and session files.
