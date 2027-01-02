---
name: introspecting-live-agent-sessions
description: Use when monitoring live or recent coding-agent session logs incrementally to extract sanitized tool workflows and failure-to-fix patterns into candidate skill stubs without duplicating work or leaking secrets.
---

# Introspecting Live Agent Sessions

## Overview

Live session introspection watches agent transcript roots incrementally and promotes repeated, sanitized workflows into candidate skill stubs. Unlike retrospective analysis in `abstracting-lessons-from-sessions`, it maintains a cursor so each pass processes only newly appended records.

## Five-Stage Loop

Run the deterministic pipeline in order on every cycle:

1. **build (`build_index`)**: Walk configured log roots without following symlinks, collecting eligible `.jsonl` and `.json` files with size, modification timestamp, and format metadata.
2. **save (`save_cursor`)**: Persist byte offsets, file sizes, and seen item counts atomically via temp-file write and replace to `state.json`.
3. **extract (`extract_events`)**: Read bounded new lines or array entries from the saved offset, normalizing tool calls, command verbs, retries, and failure markers into redacted event summaries.
4. **infer (`infer_candidates`)**: Group events per session to detect recurring tool sequences and failure-to-fix pairs meeting `--min-count`, deduplicating candidates by deterministic slug.
5. **persist (`persist_candidates`)**: Merge sanitized candidates into `candidates.jsonl` and write draft Markdown skill stubs into the `--out` directory.

## Privacy and Sanitization Boundaries

- **Local state only**: Store cursors, intermediate indexes, and raw candidate queues under `~/.local/state/session-introspector/` outside versioned repositories.
- **No raw prompts or secrets**: Drop user prompt text; redact PEM private keys, Bearer/Basic headers, API key assignments, known token prefixes, long hex strings, and high-entropy base64 tokens before summarizing.
- **No personal paths**: Normalize home directory prefixes to `~/` in summaries and never embed machine-specific paths, hostnames, or credentials in shared skill stubs.
- **Human review gate**: Draft stubs in `--out` remain unpromoted until reviewed and generalized.

## CLI Usage

Run a single incremental pass with JSON output:

```bash
python3 ${SKILL_DIR}/scripts/session_watcher.py \
  --once \
  --root ~/.codex/sessions \
  --state ~/.local/state/session-introspector/state.json \
  --out ~/.local/state/session-introspector/candidates \
  --json
```

Run a bounded polling loop (for example, 10 cycles every 30 seconds):

```bash
python3 ${SKILL_DIR}/scripts/session_watcher.py \
  --interval 30 \
  --max-cycles 10 \
  --min-count 2 \
  --root ~/.claude/projects \
  --root ~/.codex/sessions \
  --state ~/.local/state/session-introspector/state.json \
  --out ~/.local/state/session-introspector/candidates
```

| Flag | Purpose |
| --- | --- |
| `--once` | Execute one `build -> save -> extract -> infer -> persist` pass and exit |
| `--interval` | Seconds to wait between polling cycles (default `5`) |
| `--max-cycles` | Stop after `M` cycles when running without `--once` |
| `--root` | Session log directory to scan (repeatable; skips symlinks) |
| `--state` | Path to incremental cursor `state.json` |
| `--out` | Output directory for `candidates.jsonl` and `<slug>.md` stubs |
| `--min-count` | Minimum occurrences required before emitting a candidate |
| `--json` | Print machine-readable cycle summary to stdout |

## Common Mistakes

- Following symlinks in log directories, causing duplicate reads or directory loops.
- Writing `state.json` in place without temp-file replacement, corrupting offsets on interruption.
- Emitting raw command arguments or environment dumps without secret redaction.
- Promoting a single-session observation before reaching `--min-count` across sessions.
