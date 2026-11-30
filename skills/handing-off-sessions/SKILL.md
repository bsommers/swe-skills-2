---
name: handing-off-sessions
description: Use when pausing or ending a work session, resuming after a break or context reset, transferring work to another agent or person, or preserving what was learned, including scratch tools and as-built specifications.
---

# Handing Off Sessions

## Overview

Context evaporates; files persist. Leave a record a **zero-context reader** can act on in minutes: what's done (with evidence), what failed (with cause), what changed underneath, and the exact next command.

## Pausing vs. ending a session (and periodic checkpoint cadence)

- **Periodic cadence during active work:** Do not wait until context is exhausted. Refresh `docs/CHECKPOINT.md` at every completed phase/commit/release boundary and whenever `context_guard.py` flags `CHECKPOINT_DUE` (every `12` turns in Claude or `25` steps in `agy` without a `<20 min` checkpoint; see `compacting-context-safely`).
- **Short break (<5 min) on Claude Code:** Leave the session open so the Anthropic 5-minute prompt cache stays warm.
- **Extended pause (>15–30 min) or switching tasks:** Write the checkpoint file below, terminate background watchers/daemons, then use the harness exit/shrink path: Claude `/compact`, `/clear`, or `/exit`; `agy` fresh session; **Cursor** checkpoint then **New Chat** (no `/compact` required).
- **Resuming after an uncompacted pause:** If `context_guard.py` flags idle resume, answer concisely, update the checkpoint, then shrink context (Claude compact/clear; Cursor New Chat) before deep multi-turn work.

## Checkpoint file (write before stopping)

See `references/checkpoint-template.md` for a standalone template.

```markdown
# Checkpoint — <topic> — 2026-09-19
**Status:** IN PROGRESS — needs resume  (or COMPLETE)
## Done (with evidence)
- Step 1 … `pytest tests/test_x.py` → 12 passed
## Failed / blocked (with root cause)
- Load returned 0 rows. Root cause: input files didn't exist when it ran.
## Bugs fixed this session (so they aren't reintroduced)
- `device_types.py`: `key: value` used where `key = value` was needed …
## State that may have changed
- `data/simulated-sites/` was empty when last checked — regenerate.
## Next steps (exact commands, in order)
1. `python -m generators.site_generator`
2. `pytest -q` → expect N passed
## Open questions
```

## Machine-readable header (for cross-repo coordinators)

Tools like `~/src/tools/coordinator` index every repo's checkpoint with plain parsing, no LLM. Keep it exact by putting a small frontmatter block at the top of `docs/CHECKPOINT.md` / `docs/HANDOFF.md` / `docs/STATUS.md` and refreshing it whenever the checkpoint changes:

```markdown
---
status: IN PROGRESS — needs resume     # one line; or COMPLETE
next: `pytest -q tests/unit`           # the single exact next command
depends: [other-repo, another]         # optional; names of repos this one waits on
---
```

- Keep the `**Status:**` line and a `## Next steps` heading (numbered prefixes like `## 6. Next Steps` are fine). The coordinator falls back to them, but frontmatter wins.
- Never let a checkpoint go stale against the last commit: if work landed after the checkpoint, update the checkpoint (`stale-status` gap in the coordinator).
- If `coordinator gaps` lists your repo, that is the cue to fix the checkpoint (or run `coordinator brief <repo>` and record `coordinator note <repo> --status ... --next ...`), not to write a long narrative.
- Do not make status docs depend on coordinator output (its status repo is derived data); `depends:` is for authored relationships only.

## Resuming & Chaining Sessions

1. Read the checkpoint (`docs/CHECKPOINT.md` or `docs/HANDOFF.md`), then **verify its state claims** (files, services, branch, versions). Trust nothing about state.
2. Rerun the baseline test command before continuing.
3. Update the checkpoint as you go.
4. **Chaining across sessions (`Checkpoint -> Compact -> Handoff -> /clear -> Next Session`):**
   - Write `docs/CHECKPOINT.md` with `**Status:** IN PROGRESS — needs resume`, compact with focus notes (`/compact keep: ...` in Claude Code), write or refresh `docs/HANDOFF.md` with synthesized findings and the exact next command, then `/clear` (or exit).
   - The `SessionStart` hook (`context_guard.py`) automatically injects the newest checkpoint or handoff file into the next session, or run `scripts/chain-session.sh` to automatically loop fresh CLI sessions until `**Status:** COMPLETE`.

## Journals

For sessions that discover things, keep a dated journal entry: intent, decisions, surprises/gotchas, hypotheses, dead ends. Dead ends prevent repeat work.

## Preserve incidental tools

Ad-hoc parsers, probes, repro harnesses, generators: keep them (`scripts/incidental/`, `tools/`), with a header:

```
# INCIDENTAL TOOL: <name> · <date>
# Context: <plan/issue/bug id>   Purpose: <why it exists>
# Usage: <exact command>          Archaeology: <assumptions, edge cases it revealed>
```
Include a shebang and `--help`. They record how the problem was actually understood.

## As-built rebuild spec

When a codebase must be reproducible by a fresh agent, write a spec **from the live source, not from memory or the original spec**:

- Purpose and **non-negotiable design properties** (a rebuild that drops these hasn't rebuilt it).
- Stack, versions, external services.
- Module map in dependency order, with signatures and defaults.
- The bugs found and fixed, so the "obvious" implementation isn't repeated.
- Verified numbers (module count, test count, date) and exact commands to confirm a rebuild.
- A *Divergence from the original spec* section.

## Common mistakes

- Handoff that says what was done but not what to run next.
- Checkpoint with no machine-readable `status:`/`next:` (invisible to the coordinator).
- Copying a stale "status" without re-verifying.
- Deleting scratch tools "for cleanliness".
- A rebuild spec written from the old prompt instead of the code.
