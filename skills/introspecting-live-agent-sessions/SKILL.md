---
name: introspecting-live-agent-sessions
description: Use when monitoring active or completed multi-agent sessions and swarms to catch stalls, failures, and retry loops mid-flight, extract reusable tooling, and infer sanitized candidate skills across harnesses.
---

# Introspecting Live Agent Sessions

## Overview

Post-hoc retrospectives (`abstracting-lessons-from-sessions`) run after work ends. Live introspection watches active and completed transcripts in a bounded loop during multi-agent execution so stalls, retry spirals, reusable helpers, and candidate skills are captured while context is still fresh.

## The Build → Save → Extract → Infer → Persist Loop

1. **Build & Save:** Run workers in isolated sandboxes or worktrees (`running-agents-in-sandboxes`, `coordinating-agent-swarms`) and persist transcripts plus helper scripts to disk instead of throwaway chat (`capturing-reusable-tooling`).
2. **Observe:** Poll session logs on a bounded cadence with a hard cycle limit (`--watch --interval 30 --max-cycles 20`). Track active `RUNNING` steps and flag a session as stalled when a running step or pending turn exceeds `--stall-seconds` of tail inactivity.
3. **Extract:** Normalize multi-harness JSONL logs (Antigravity `transcript.jsonl` / `transcript_full.jsonl`, Claude Code, and Codex) into deterministic metrics: step counts, durations, tool histograms, non-zero exit codes, failed tool calls, and repeated retry signatures.
4. **Infer:** Surface recurring patterns (helper script creation, test timeouts, path/secret hygiene fixes, multi-format adapters, or engine-specific pipelines) and emit candidate `SKILL.md` skeletons once a signal recurs (`--draft-dir`).
5. **Persist:** Review drafts, tighten rules against concrete evidence, verify with repo tests and linters, and commit only curated, sanitized skills—never raw logs.

```bash
python3 ${SKILL_DIR}/scripts/session_watcher.py \
  --logs ./logs/transcript_full.jsonl \
  --once --stall-seconds 180 \
  --out ./out/introspection.json \
  --draft-dir ./out/candidate-skills
```

For continuous swarm supervision, replace `--once` with `--watch --interval 30 --max-cycles 20`.

## Privacy & Sanitization Gate

Transcripts contain private workspace paths, identifiers, and credentials. Before writing any report, draft, or PR:

- Strip home directories (`/home/<user>`, `/Users/<user>`, Windows user paths), UUIDs, IPv4 addresses, URL basic-auth credentials, and secret tokens (`ghp_`, `gho_`, `AIza`, `sk-`, PEM keys, named secrets).
- Never commit raw transcripts or unsanitized excerpts. Verify generated JSON and drafts contain zero machine-local paths (`keeping-repos-portable`).

## Repository Routing Rule

Route every promoted skill to the right library before opening a PR:

- **General engineering library (e.g., `swe-skills-2`):** Domain-agnostic software engineering, debugging, verification, security, CLI, and multi-agent orchestration patterns reusable across any language or codebase.
- **Domain or engine skill repository:** Engine-, asset-, or stack-specific workflows (game engines, sprite/asset pipelines, domain ontologies, or vendor SDKs) that only apply inside one ecosystem.

## Common Mistakes

- Running an unbounded watcher loop without `--max-cycles` (`supervising-autonomous-sessions`).
- Writing raw transcripts or unredacted host paths into committed reports or skill drafts.
- Promoting a single transient typo into a skill before observing recurrence across steps or sessions.
- Mixing engine-specific asset recipes into a general engineering skill library instead of routing them to the domain skill repo.
