---
name: compacting-context-safely
description: Use when an agent's context window is filling up, auto-compaction is near, responses are slowing or forgetting earlier decisions, the task is switching to unrelated work, or before running /compact, /clear, or starting a fresh session mid-task.
---

# Compacting Context Safely

## Overview

Compaction and clearing are lossy: unwritten conversation state is lost. **Write it down, verify on disk, then shrink.** Every tool turn replays cumulative session history, multiplying token spend.

- **Claude Code:** Supports `/compact` (in-place) and `/clear`.
- **Antigravity (`agy`):** No `/compact`; shrink via fresh session from a checkpoint.
- **Grok Build TUI (`grok` / `cursor-agent` 2.0+):** Supports `/compact` (auto-compacts at 85%) and `/new` (`/clear`). `SessionStart` fires on `new`/`load` (not compaction), `PreCompact` is observe-only, and `UserPromptSubmit` discards stdout on allow.
- **Cursor Agents Window (desktop):** No `/compact`; shrink via checkpoint + **New Chat** (`sessionStart` injects it).

## Decide: keep, trim, compact, or clear

| Situation | Action |
|---|---|
| Room left (<12 turns / <25 steps since checkpoint) | Keep going |
| Periodic cadence (`>=12` turns or `>=25` steps without fresh `<20m` checkpoint) | Refresh `docs/CHECKPOINT.md` at next stable boundary (`references/cadence-and-hooks.md`) |
| Phase, milestone, commit, or release completed | Refresh `docs/CHECKPOINT.md` and trigger **harness shrink** (Claude `/compact`, `agy` fresh session, Grok Build TUI `/compact`/`/new`, Agents Window New Chat) |
| Bloat from large outputs or searches | **Trim upstream** first (primary defense in `agy`) |
| Same goal, history spent (`>=70%` window or `>=50` `agy` steps) | Checkpoint, then **harness shrink** or fresh session |
| Long pause (>15–30 min; Claude 5-min prompt cache TTL) | Checkpoint, stop background jobs, then shrink or exit (avoids 12.5x cold-cache rebuild) |
| Unrelated next task or polluted context | Checkpoint, then clear/reset (`/clear`, `/new`, or fresh session/New Chat) |
| Mid-edit, tests red, change unverified | Wait for stable point, or record unstable state first |

## Regular Cadence & Hooks (`context_guard.py`)

Enforce a **dual trigger** (hooks + natural-boundary self-checks; details in `references/cadence-and-hooks.md`):

1. **Install hooks (optional, requires a `swe-skills` checkout):** Check `python3 ${SWE_SKILLS_ROOT}/scripts/hooks/context_guard.py report`. If `missing`, run `${SWE_SKILLS_ROOT}/scripts/hooks/install-hooks.py` (`--claude`, `--agy`, `--grok`/`--grok-user`, `--cursor`/`--cursor-user`, `--git`). If hooks are unavailable (standalone skill install), rely on natural-boundary self-checks below.
2. **Automated cadence:** Hooks nudge on turns/steps/window/idle thresholds in Claude, `agy`, and Agents Window. In Grok Build TUI (`UserPromptSubmit` discards allow stdout), rely on natural-boundary self-checks, `context_guard.py report`, and `/context` or `/session-info`.
3. **Natural boundaries:** Refresh `docs/CHECKPOINT.md` and shrink after phases/commits/releases, domain switches (Planning → Build → Review), or 2+ dead ends.

## Trim upstream (cheapest)

- Offload wide searches, log reads, and build/test loops to subagents (`orchestrating-subagents`).
- Use quiet flags (`cargo test -q`, `pytest -q`, `npm test -s`), read bounded line ranges, and cap output (`| tail -50`).

## Pre-flight (before compact, clear, or reset)

1. **Reach a stable point** and record baseline verification output.
2. **Write a checkpoint** (`handing-off-sessions` format): goal in user's words, **decisions/corrections verbatim**, dead ends + root causes, working-tree/process/port state, authorizations (re-confirm outward-facing ones after reset), and exact next command.
3. **Protect uncommitted work:** commit only if allowed; never stash or reset to "clean up."
4. **Re-read checkpoint** cold: could a zero-context reader resume from it alone?
5. **Persist lasting lessons** to project context files (`writing-agent-context-files`).

## Run it

- **Claude Code:**
  - `/compact keep: goal, user decisions, files changed, failing test X, next step; checkpoint at docs/CHECKPOINT.md`.
  - `/clear` (or `${SKILL_DIR}/scripts/chain-session.sh --claude`, or start a fresh CLI session manually) with checkpoint on disk; `SessionStart` injects it.
- **Antigravity (`agy`):** Never suggest `/compact`. Write `docs/CHECKPOINT.md` / `docs/HANDOFF.md`, then `/exit` (`Ctrl+D`), New Chat, spawn `self`, or run `${SKILL_DIR}/scripts/chain-session.sh --agy`.
- **Grok Build TUI (`grok` / `cursor-agent` 2.0+):** Write `docs/CHECKPOINT.md` first (`PreCompact` is observe-only; compaction skips `SessionStart`), then run `/compact` (same task), `/new` / `/clear` (`SessionStart` injects via `systemMessage`), or `${SKILL_DIR}/scripts/chain-session.sh --grok`. Check usage with `/context` or `/session-info`.
- **Cursor Agents Window (desktop):** Never suggest `/compact`. Write `docs/CHECKPOINT.md`, then open **New Chat** (`sessionStart` injects it).
- Give the **exact harness shrink action** when you cannot reset directly.

## After: verify continuity

1. Re-read the checkpoint; verify branch, `git status`, and files match.
2. Rerun the baseline check.
3. Restate goal and next step in one line; **ask** if any user decision is missing rather than guessing.

A written standing grant is the one authorization that survives a reset (`running-standing-order-loops`).

## Common mistakes

- Recommending `/compact` in `agy` or Cursor Agents Window, or assuming Grok Build TUI `PreCompact` blocks compaction / `SessionStart` runs after `/compact`.
- Compacting mid-debug and retrying a failed approach, or trusting auto-summaries over checkpoints.
- Losing user corrections, treating pre-reset approvals as active, or orphaning background jobs.
- Resetting every few turns "to be safe."
