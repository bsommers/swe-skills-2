# Periodic Checkpoint & Compaction Cadence (Hooks + Self-Check)

Agents judge their own context fullness poorly. Combine **automated lifecycle hooks** (`${SWE_SKILLS_ROOT}/scripts/hooks/context_guard.py` when installed from a `swe-skills` checkout) with **agent self-checks at natural task boundaries** so checkpoints stay fresh and context is compacted/reset before quality degrades or cold-cache penalties hit.

---

## 1. Automated Hook Triggers (`${SWE_SKILLS_ROOT}/scripts/hooks/context_guard.py`)

Install hooks across harnesses so the runtime monitors turn/step cadence, token percentage, and idle gaps automatically (if running standalone without a checkout, follow §2 manually):

```bash
python3 ${SWE_SKILLS_ROOT}/scripts/hooks/install-hooks.py --claude --agy --git
# Grok Build 2.0+ TUI (.grok/hooks/context-guard.json; requires folder trust --trust or /hooks-trust):
python3 ${SWE_SKILLS_ROOT}/scripts/hooks/install-hooks.py --grok                # ./.grok/hooks/context-guard.json
python3 ${SWE_SKILLS_ROOT}/scripts/hooks/install-hooks.py --grok --project .    # explicit project path
python3 ${SWE_SKILLS_ROOT}/scripts/hooks/install-hooks.py --grok-user           # ~/.grok/hooks/context-guard.json
# Cursor Agents Window (desktop; flat .cursor/hooks.json entries are skipped by Grok Build TUI):
python3 ${SWE_SKILLS_ROOT}/scripts/hooks/install-hooks.py --cursor              # ./.cursor/hooks.json
python3 ${SWE_SKILLS_ROOT}/scripts/hooks/install-hooks.py --cursor --project .  # explicit project path
python3 ${SWE_SKILLS_ROOT}/scripts/hooks/install-hooks.py --cursor-user         # ~/.cursor/hooks.json
# If using Antigravity (agy), re-register plugin hooks:
agy plugin uninstall swe-skills && agy plugin install .
```

| Trigger | Threshold (Env Override) | Hook Event | Action Fired |
|---|---|---|---|
| **Periodic Turn Cadence (Claude)** | Every `12` assistant turns without a fresh `<20m` checkpoint (`SWE_SKILLS_CHECKPOINT_CADENCE_TURNS=12`) | `UserPromptSubmit` (`nudge`) | Injects periodic checkpoint reminder; on phase switch, suggest harness shrink (Claude `/compact`). |
| **Periodic Turn Cadence (Agents Window)** | Same turn cadence when transcript/hook payload is available | `beforeSubmitPrompt` (`nudge`) | Emits `user_message` + `continue: true` to refresh `docs/CHECKPOINT.md`; suggest **New Chat** after checkpoint. |
| **Grok Build TUI Cadence & Threshold** | `UserPromptSubmit` discards stdout on allow; rely on natural-boundary checks + `/context`, `/session-info`, and `context_guard.py report` | Self-check / `report` | Refresh `docs/CHECKPOINT.md` before `/compact` (same task) or `/new` / `/clear` (clean slate). |
| **Periodic Step Cadence (`agy`)** | Every `25` steps without a fresh `<20m` checkpoint (`SWE_SKILLS_CHECKPOINT_CADENCE_STEPS=25`) | `PreInvocation` (`preinvocation`) | Injects ephemeral reminder to refresh `docs/CHECKPOINT.md` at the next stable boundary. |
| **Context Window Ceiling (Claude / Agents Window)** | `>= 70%` of resolved window, then every `+10%` (`SWE_SKILLS_CONTEXT_PCT=70`); may supply `context_window_size` / `context_tokens` / `context_usage_percent` | `UserPromptSubmit` (Claude) or `beforeSubmitPrompt` (Agents Window) | Mandates pre-flight checkpoint + harness shrink (Claude `/compact` or `/clear`; Agents Window New Chat). |
| **Step / Transcript Ceiling (`agy`)** | `>= 50` steps (then `+15`) or `>= 500 KB` transcript (`SWE_SKILLS_AGY_STEP_LIMIT=50`) | `PreInvocation` (`preinvocation`) | Mandates immediate `docs/CHECKPOINT.md` refresh + advising user to start a fresh session (`/exit`, `Ctrl+D`, or New Chat). |
| **Cold Prompt-Cache Resume (Claude)** | `>= 30 min` idle with `>= 30k` tokens / `>= 15` steps (`SWE_SKILLS_IDLE_MINUTES=30`) | `UserPromptSubmit` / `PreInvocation` | Flags Anthropic 12.5x expired prompt-cache rebuild cost; checkpoint then harness shrink. |
| **Uncheckpointed Manual Compact (Claude)** | No checkpoint modified in `< 20 min` (`SWE_SKILLS_CHECKPOINT_FRESH_MINUTES=20`) | `PreCompact` (`precompact`) | Exits `2` to block manual Claude `/compact` until `docs/CHECKPOINT.md` is written. |
| **Grok Build TUI & Agents Window `PreCompact` (observe-only)** | Same freshness check when user/UI compacts | `PreCompact` / `preCompact` (`precompact`) | Observe-only (Grok Build TUI drops `systemMessage` on `PreCompact`; Agents Window emits `user_message` only) — **always exit 0**. |
| **Post-Reset / Startup Continuity** | Checkpoint `< 12h` old on startup, or any age after reset | `SessionStart` (`sessionstart`) | Claude/agy: `hookSpecificOutput`; Grok Build TUI: `{"systemMessage": "..."}` on `new`/`load` (not compaction); Agents Window: `additional_context`. |

---

## 2. Agent Self-Check Cadence (When to Check & Suggest Without Waiting for a Nudge)

Even before a hook threshold fires (or in environments where hooks are not yet installed), check context status and refresh `docs/CHECKPOINT.md` at **every natural boundary**:

1. **At session start or project setup:**
   Run `python3 ${SWE_SKILLS_ROOT}/scripts/hooks/context_guard.py report` (if hooks are installed). If `hooks:` shows `missing` for the active harness, recommend `install-hooks.py` flags above (Grok Build TUI → `--grok` / `--grok-user`; Agents Window → `--cursor` / `--cursor-user`).
2. **After every completed phase, milestone, commit, or `/release`:**
   Refresh `docs/CHECKPOINT.md` while tests are green, and suggest the harness shrink action before the next phase.
3. **At phase transitions (`using-swe-skills`):**
   When shifting from **Planning → Implementation → Verification/Review → Release**, checkpoint and compact/reset so stale phase skills and exploration logs do not replay on every tool turn.
4. **Every ~10–15 turns / ~25 tool steps during deep debugging or multi-file implementation:**
   Run `python3 ${SWE_SKILLS_ROOT}/scripts/hooks/context_guard.py report` (or self-check turn/step count manually). If `recommendation:` is `CHECKPOINT_DUE` or `COMPACT_OR_RESET_NOW`, write/update `docs/CHECKPOINT.md` immediately and surface the compaction/reset recommendation to the user.
5. **Before any pause > 5–15 minutes:**
   Write `docs/CHECKPOINT.md`, stop background watchers, and suggest harness shrink (Claude: avoid the 5-minute Anthropic cache cliff; Grok Build TUI: `/compact` or `/new`; Agents Window: New Chat after checkpoint).
