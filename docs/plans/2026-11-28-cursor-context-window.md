# Cursor Context-Window Accuracy Implementation Plan

> **For agentic workers:** Work assigned slices only. One writer per file. Do not commit unless asked. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make context-window percentage and compaction guidance use the **active model's real window size**, and wire opt-in Cursor hooks (project + user) without breaking Claude Code, agy, pi, or opencode.

**Architecture:** Keep a single `context_guard.py` with harness-aware limit resolution and emit schemas. Extend `install-hooks.py` with `--cursor` (project `.cursor/hooks.json`) and `--cursor-user` (`~/.cursor/hooks.json`). Skills and the harness matrix name capabilities (`checkpoint`, `shrink-context`, `fresh-session`) and map per harness — no Cursor-only skill fork.

**Tech Stack:** Python 3 stdlib hooks, unittest, Markdown skills, Cursor hooks.json v1.

## Global Constraints

- Stdlib only in hooks; fail open (never break a session).
- Never hard-block Cursor `preCompact` (observe-only; exit 0 always for Cursor).
- Claude Code / agy install paths and existing JSON emit shapes must keep working.
- Skills: frontmatter `name`+`description` only; body ≤1035 words; cross-refs as `` `skill-name` ``.
- No absolute machine paths or secrets in skill text.
- Do not invent Claude `/compact` for Cursor; do not invent Cursor commands for Claude/agy.
- After skill edits: `python3 scripts/lint-skills.py --words` must print OK.

## Decision locked

Cursor hooks install **both** targets:
- `--cursor` → project `.cursor/hooks.json` (cloud-agent friendly)
- `--cursor-user` → `~/.cursor/hooks.json`
Flags are independent (like `--claude` + `--project`).

---

## File ownership (parallel slices)

| Slice | Owner files | Do not touch |
|---|---|---|
| **A — Guard core** | `scripts/hooks/context_guard.py`, `tests/test_context_guard.py` | installer, skills, docs |
| **B — Installer** | `scripts/hooks/install-hooks.py`, `tests/test_install_hooks_cursor.py` (new) | context_guard.py, skills |
| **C — Skills + docs** | `skills/compacting-context-safely/SKILL.md`, `skills/compacting-context-safely/references/cadence-and-hooks.md`, `skills/handing-off-sessions/SKILL.md`, `skills/token-finops/SKILL.md`, `skills/writing-agent-context-files/SKILL.md`, `skills/adaptive-model-routing/SKILL.md`, `skills/routing-work-across-harnesses/references/harness-matrix.md`, `docs/HOOKS.md`, `docs/TESTING.md` | Python hooks |

---

## Slice A — Real window size + Cursor emit

### A1. Expand `resolve_limit` / `payload_window`

- [ ] Prefer, in order: env number → payload `context_window_size` / nested window / top-level aliases → `model_params` entries that encode context/max mode when present → model-id table → `[1m]`-style markers → default 200000.
- [ ] Expand `LIMIT_TIERS` (or equivalent next-tier bump) to at least: `200000, 256000, 272000, 300000, 500000, 1000000`. Still bump if `used > limit` so pct ≤ 100.
- [ ] Add a small data-driven map (function or dict) for known defaults, e.g.:
  - `composer-2.5` / `composer-2` → 200000
  - `grok-4.7` / `grok-4.6` / `grok-4.5` → 256000 (500000 only when max/long-context indicated)
  - `gpt-5` family markers → 272000 when matched
  - keep Anthropic 1m markers → 1000000
- [ ] Accept Cursor-ish payload keys already used: `context_tokens` as **used** when transcript missing (for `preCompact` / future nudge paths).
- [ ] Detect Cursor harness for emit: `payload.hook_event_name` in Cursor set, or `SWE_HARNESS=cursor`, or `CURSOR_AGENT` / `CURSOR_TRACE_ID` env — do not break Claude detection.

### A2. Harness-aware `emit` + `precompact`

- [ ] Claude/agy: keep current `hookSpecificOutput` / `injectSteps` shape.
- [ ] Cursor:
  - `sessionStart` → `{"additional_context": "..."}`
  - `beforeSubmitPrompt` / nudge → `{"continue": true, "user_message": "..."}` (user-visible; no agent inject on this event)
  - `preCompact` → `{"user_message": "..."}` only; **never** exit 2 on Cursor
- [ ] Map Cursor event names: callers may still invoke `nudge`/`precompact`/`sessionstart` CLI args; detect Cursor from payload/env and choose schema.
- [ ] Prefer payload `context_window_size` + `context_tokens` when present (Cursor `preCompact`) over transcript scrape.
- [ ] `cmd_report`: print `hooks: … cursor=installed|missing` checking project `.cursor/hooks.json` and `~/.cursor/hooks.json` for `context_guard.py`.

### A3. Tests (TDD)

- [ ] Window: Composer 200k, Grok 256k, GPT 272k, Claude 1m marker, payload override, env override, over-limit bump to next tier, pct never >100.
- [ ] Cursor emit: sessionstart → `additional_context`; nudge → `user_message`+`continue`; precompact on Cursor never exit 2 even without checkpoint.
- [ ] Existing Claude/agy tests remain green.
- [ ] Verify: `python3 -m unittest tests.test_context_guard -v`

---

## Slice B — Cursor hook installer (project + user)

### B1. CLI

- [ ] Add `--cursor` (project): write/merge `DIR/.cursor/hooks.json` where `DIR` is `--project DIR` or `cwd` if `--cursor` without `--project` → use repo root / cwd. Prefer: `--cursor` alone installs to `./.cursor/hooks.json` (cwd); `--cursor --project DIR` installs to `DIR/.cursor/hooks.json`.
- [ ] Add `--cursor-user`: install to `~/.cursor/hooks.json`.
- [ ] Both flags may be combined; independent of `--claude` / `--agy` / `--git`.
- [ ] Update argparse so choosing only `--cursor` / `--cursor-user` is valid (fix the current “must choose --claude/--agy/--git” gate).

### B2. hooks.json shape (Cursor docs)

```json
{
  "version": 1,
  "hooks": {
    "sessionStart": [{"command": "<runner> <GUARD> sessionstart"}],
    "beforeSubmitPrompt": [{"command": "<runner> <GUARD> nudge"}],
    "preCompact": [{"command": "<runner> <GUARD> precompact"}]
  }
}
```

- [ ] Idempotent install: strip prior entries whose command contains `context_guard.py`, then append.
- [ ] Backup existing file to `.bak` like Claude installer.
- [ ] Uninstall removes only our entries; drop empty hook arrays; remove file only if hooks object empty and file was ours-only (or leave empty versioned stub — match Claude “don’t destroy unrelated settings” spirit).
- [ ] Dry-run prints intended JSON.

### B3. Tests (new file only)

- [ ] Create `tests/test_install_hooks_cursor.py` — do **not** edit `tests/test_context_guard.py`.
- [ ] Cover: `--cursor` project write, `--cursor-user` home (temp HOME), idempotent double install, uninstall preserves foreign hooks, dry-run no write.
- [ ] Verify: `python3 -m unittest tests.test_install_hooks_cursor -v`

---

## Slice C — Skills + matrix + docs

### C1. Harness matrix

- [ ] Add/extend Cursor row notes: context shrink = checkpoint then **New Chat** (or UI compact if present); hooks via `install-hooks.py --cursor` and/or `--cursor-user`; `preCompact` observe-only.
- [ ] Optional Commands note: never recommend Claude `/compact` on Cursor.

### C2. `compacting-context-safely` + cadence reference

- [ ] Add Cursor column/rows alongside Claude and agy (decide table / Run-it section).
- [ ] Replace bare “suggest `/compact`” with “suggest the harness shrink action” where multi-harness.
- [ ] Cadence doc: document Cursor hooks (`beforeSubmitPrompt`→nudge, `preCompact`, `sessionStart`) and install flags `--cursor` / `--cursor-user`.
- [ ] Keep Claude cache-TTL section labeled Anthropic/Claude-specific.

### C3. Sibling skills (thin)

- [ ] `handing-off-sessions`: Cursor → checkpoint then New Chat / exit; don’t require `/compact`.
- [ ] `token-finops`: warning action → harness shrink (Claude `/compact`, agy fresh session, Cursor New Chat), not `/compact` only.
- [ ] `writing-agent-context-files`: mention Cursor hooks install options briefly.
- [ ] `adaptive-model-routing`: move concrete model IDs toward “see harness matrix / tiers”; keep body portable (tiers first). Do not break agy frontmatter tier names (`flash`/`pro`) if still required for agy.

### C4. docs/HOOKS.md + docs/TESTING.md

- [ ] HOOKS: Cursor section, flags, observe-only preCompact, emit differences, window auto-detect including Cursor payload fields and expanded tiers.
- [ ] TESTING: add pressure scenarios for Cursor compact/new-chat guidance and for “wrong window size” (Grok 256k vs 200k default).
- [ ] Verify: `python3 scripts/lint-skills.py --words`

---

## Integration (orchestrator only)

- [ ] Merge/review all three slices.
- [ ] Run `python3 -m unittest discover tests` and `python3 scripts/lint-skills.py --words`.
- [ ] Optionally `scripts/verify.sh` if time.
- [ ] No commit unless user asks.

## Non-goals

- Forking a Cursor-only compacting skill
- Blocking Cursor compaction
- Depending on Cursor transcript JSONL parity with Claude
- Changing pi/opencode installers in this pass

## Acceptance criteria

1. `resolve_limit` uses Cursor `context_window_size` when provided.
2. Known Cursor models don’t silently sit on 200k when id implies 256k/272k.
3. `install-hooks.py --cursor` and `--cursor-user` are idempotent and tested.
4. Skill text never tells Cursor agents to run Claude `/compact` as the only path.
5. Existing Claude/agy hook tests still pass.
