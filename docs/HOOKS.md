# Context-guard hooks (opt-in)

The `compacting-context-safely` skill only helps if it loads at the right moment, and an agent
is a poor judge of how full its own context is. These hooks let the harness fire it instead.
Nothing here is active until you install it.

| Hook | Event | Behavior |
|---|---|---|
| `nudge` | `UserPromptSubmit` | Reads token usage, assistant turn count, and last-turn timestamp from the transcript. Fires a **periodic checkpoint reminder** every `12` turns without a fresh `<20m` checkpoint (`SWE_SKILLS_CHECKPOINT_CADENCE_TURNS`), and fires a **full compaction nudge** past a window threshold (default 70%) **or** when resuming after an idle gap (default 30 min with ≥30k tokens, where the 5-min prompt cache has expired). |
| `preinvocation` | `PreInvocation` (agy) | Runs before model generation in Antigravity. Fires a **periodic checkpoint reminder** every `25` steps without a fresh `<20m` checkpoint (`SWE_SKILLS_CHECKPOINT_CADENCE_STEPS`), and fires a **session-reset nudge** when session steps (default 50), transcript size, or idle gap (default 30 min) exceeds limits. |
| `pretooluse` | `PreToolUse` (agy) | Intercepts `invoke_subagent` calls. Evaluates prompt and role complexity, automatically overwriting `Model` (`pro`, `flash`, `flash_lite`) to conserve tokens. |
| `precompact` | `PreCompact` | On a **manual** `/compact` with no checkpoint touched in the last 20 min, exits 2 to block and says what to do. On **auto**-compaction it never blocks: the window is already full and the agent gets no turn to checkpoint, so blocking would stall the session. |
| `sessionstart` | `SessionStart` (`compact`, `clear`, `resume`) — also Grok Build `SessionStart` (`new`, `load`) & Cursor `sessionStart` | Injects the newest checkpoint plus verify-continuity instructions. Claude/agy: `hookSpecificOutput` / inject steps. Grok Build TUI: `{"systemMessage": "..."}`. Cursor Agents Window: JSON `additional_context`. With no checkpoint after a reset, says so and tells the agent to ask rather than reconstruct. |
| `pre-commit` | Git `pre-commit` | Blocks git commits containing absolute home paths, unmasked secrets/keys, manifest version mismatches, skill linter failures, or a duplicate `docs/CHANGELOG.md` (`git_pre_commit.py`). |

`scripts/hooks/context_guard.py report` prints current use and the checkpoint it found — useful in a
status line or when checking configuration.

## Install

```bash
scripts/hooks/install-hooks.py --claude              # ~/.claude/settings.json
scripts/hooks/install-hooks.py --claude --project .  # this repo's .claude/settings.json
scripts/hooks/install-hooks.py --agy                 # Antigravity (SessionStart and PreInvocation)
scripts/hooks/install-hooks.py --grok                # project .grok/hooks/context-guard.json (Grok Build 2.0+ TUI)
scripts/hooks/install-hooks.py --grok-user           # ~/.grok/hooks/context-guard.json (Grok Build 2.0+ TUI)
scripts/hooks/install-hooks.py --cursor              # project .cursor/hooks.json (Cursor Agents Window)
scripts/hooks/install-hooks.py --cursor-user         # user .cursor/hooks.json (Cursor Agents Window)
scripts/hooks/install-hooks.py --git                 # .git/hooks/pre-commit
```

Without `--project`, `--claude` writes `$CLAUDE_CONFIG_DIR/settings.json` when that variable is set.

Add `--dry-run` to preview, `--uninstall` to remove. Hooks default to executing via `uv run` if `uv` is found on `PATH` (configurable via `--uv` or `--no-uv`). Installing is idempotent, backs up an existing
`settings.json`, and leaves hooks you added yourself alone.

For `agy`, the plugin must be re-imported before the new hooks register (installing over an existing
import updates the files but not the recorded components):

```bash
scripts/hooks/install-hooks.py --agy
agy plugin uninstall swe-skills && agy plugin install .   # components become [skills, hooks]
```

Check with `agy plugin list`. agy copies the plugin, so re-run this after changing `hooks.json`; the
copied hook command still points at this repo's script, so edits to `context_guard.py` take effect
immediately.

**Antigravity (`agy`) context guard.** `agy` loads plugin hooks from a root `hooks.json` and supports
`SessionStart` and `PreInvocation` (it has no in-place `/compact` or `PreCompact`). `--agy` installs
both hooks: `PreInvocation` monitors step count (default 50) and transcript size, injecting an
ephemeral checkpoint reminder when context grows large, while `SessionStart` injects the newest
checkpoint on startup or reset. `--agy` writes `hooks.json` at the plugin root and gitignores it,
so installing the plugin never turns hooks on for someone who did not ask.

## Grok Build (2.0+ TUI)

`--grok` merges Claude-style matcher-group `SessionStart` and `PreCompact` entries into `.grok/hooks/context-guard.json` (project), and `--grok-user` writes `~/.grok/hooks/context-guard.json` (user). Project hooks require folder trust (`grok --trust` or `/hooks-trust`).

- **`SessionStart`** omits Claude-specific matchers (Grok Build sends `source: "new"` or `"load"` and does not fire `SessionStart` on compaction) and emits `{"systemMessage": "..."}` (the only field Grok Build reads on `SessionStart`).
- **`PreCompact`** is observe-only (`systemMessage` is dropped; always exits `0`).
- **`UserPromptSubmit`** in Grok Build discards stdout on allow (cannot inject allow-time nudges), so check `/context`, `/session-info`, and `context_guard.py report` at natural boundaries.
- Flat `.cursor/hooks.json` entries (`--cursor`) are for Cursor Agents Window; Grok Build 2.0+ TUI skips them by default (`[features] cursor_hook_entries` is off and only covers `preToolUse` Shell).

## Cursor Agents Window (desktop)

`--cursor` merges `sessionStart`, `beforeSubmitPrompt`, and `preCompact` entries into `.cursor/hooks.json` (project). `--cursor-user` does the same under the user config. Flags are independent and combinable with `--claude` / `--agy` / `--grok`.

| CLI arg | Cursor event | Emit shape |
|---|---|---|
| `sessionstart` | `sessionStart` | `{"additional_context": "..."}` |
| `nudge` | `beforeSubmitPrompt` | `{"continue": true, "user_message": "..."}` (user-visible; no silent agent inject) |
| `precompact` | `preCompact` | `{"user_message": "..."}` only — **observe-only**, always exit 0 (never exit 2) |

`preCompact` may carry `context_window_size` and `context_tokens` in the hook payload; the guard prefers those over transcript scraping when computing percent used. Manual compaction is not blocked on Cursor (unlike Claude Code manual `/compact` without a fresh checkpoint).

`context_guard.py report` includes `cursor=installed|missing` for project and user hook files.

### Window auto-detect (all harnesses)

Resolution order: explicit env (`SWE_SKILLS_CONTEXT_LIMIT` number) → payload `context_window_size` (and nested window aliases) → `model_params` (dict **or** Cursor `[{id,value}]` list) → model-id / `model_id` defaults → `[1m]`-style markers → default **200000**. When Cursor (or another harness) sends `context_usage_percent`, that value is preferred for % nudges over recomputing from tokens÷limit. Tier bumps when use exceeds limit use expanded steps (e.g. 200k → 256k → 272k → 300k → 500k → 1M) so reported percent never exceeds 100. Known examples: Composer ~200k; Grok ~256k (500k with max/long-context); GPT-5 ~272k (1M with Max); Claude Opus 4.7+/5.x ~300k (1M with Max); Anthropic `[1m]` markers → 1M.

## Loop guard (opt-in, `--loop`)

`loop_guard.py` serves `running-standing-order-loops`. It does nothing without a grant the owner wrote with `loopctl grant`.

```bash
scripts/hooks/install-hooks.py --loop --claude        # or --codex, --codex-user, --grok, --grok-user,
scripts/hooks/install-hooks.py --loop --cursor        #    --cursor, --cursor-user, --agy (with --project DIR)
scripts/hooks/install-hooks.py --loop --claude --uninstall   # removes only the loop-guard entries
```

| Handler | Behavior |
|---|---|
| `stop` | In a worktree that joined the loop (`loopctl join`), under an active grant with unblocked work, asks the harness to continue. Other sessions in the same repository are left alone. Allows the stop when the budget is used up, after 3 stops of that worktree without a change in tasks, decisions, HEAD or file contents, or when everything left is blocked or waiting (runs `notify` once per set of open decisions). |
| `sessionstart` | For a member worktree, injects grant status, allow and never lists, next tasks and open decisions. Silent without a grant. |
| `pretooluse` | Claude Code and Codex: in a member worktree with an active grant, denies the never rules (and the grant's own `never_commands`). Always applies the owner-only tripwire below. For patches only the file headers count; a header under `agent-loop/` is denied. |
| `report` | Not a hook: one status line. |

`--loop` adds only loop-guard entries, appended after hooks you already have. The installer recognises its entries by the script path ending in `scripts/hooks/<name>.py`, so entries from a moved or second checkout are replaced and hooks with similar names stay. By design, your own script at a path ending in `scripts/hooks/loop_guard.py` (or `context_guard.py`, `model_router.py`) counts as a checkout of this tool. A plain `--uninstall` removes both context-guard and loop-guard entries.

**What the guard inspects.** It judges structure, not words: program, verb and arguments of every command in the line, after `cd X &&`, `VAR=value`, keywords and these fixed lists:

- wrappers that run their trailing arguments: `sudo env nice ionice timeout flock nohup setsid stdbuf time command exec xargs parallel watch`, `uv|uvx|poetry|pipx run`, `find -exec|-execdir|-ok`, `loopctl gate -- CMD`;
- any other launcher, too: unless the program is a data carrier (`echo printf grep rg sed awk jq`) or `loopctl`, separate tokens `loopctl resume|grant` or `git push` with a destructive marker are denied among its arguments;
- programs that run a string: `bash|sh|zsh|dash -c`, `eval`, `su -c`, `script -c`, `git rebase -x`, `git submodule foreach` (flags also as `--flag=value`), `ssh HOST`, `watch "…"`, and whatever a pipe or here-string feeds a shell; also `$(…)`, backticks and unquoted here-documents;
- inline code (`python -c`, `perl -e`, `ruby -e`, `node -e`): also a here-document, here-string or pipe feeding an interpreter or shell; denied when it names `loopctl` with `grant` or `resume`, a path marker, or a destructive `git push`.

**Data is never inspected:** `git -m/--message`, `gh --title/--body/--notes`, the arguments of `echo printf grep rg sed awk jq`, the text arguments of `loopctl`, here-document text fed to anything else, `gh api -f/-F/--field/--raw-field` values, and whole quoted strings given to a program not listed above.

**Owner-only (always).** `loopctl resume`, and `loopctl grant` other than a lone `--show`, `--template` or `--revoke`; writes to the state dir's `grant.json` or `PAUSE`; a deleting or executing `find` that names either one (or a wildcard starting with literal text that matches, such as `PAU*`). **Path markers fail closed:** a command naming `grant.json` (whole file name) or `agent-loop` (whole path component) runs only if every part is a plain read (`cat head tail less wc ls stat file grep rg jq`, `git log|diff|show|grep|status|rev-parse|ls-files`) or `loopctl`, with no redirect to a file. So `cp .git/agent-loop/grant.json /tmp/` is denied; read it on its own line. Text that cannot be tokenised is judged as a whole.

**Unknown programs that take a command as one string, and obfuscated words, get past a text check** (such a launcher, a script file, an alias, a split name such as `loop''ctl`, a glob such as `.git/agent*`).

**Limits of the terminal check.** `loopctl grant` and `resume` ask for a terminal, and a pseudo-terminal (for example `script`) defeats that. On a harness without the `pretooluse` guard nothing else stands in the way, so add host permission rules that deny both. Claude Code, in `settings.json`:

```json
{"permissions": {"deny": ["Bash(loopctl grant:*)", "Bash(loopctl resume:*)",
                          "Bash(*loopctl.py grant*)", "Bash(*loopctl.py resume*)", "Bash(script:*)"]}}
```

These rules match text and also block `grant --show`; run that yourself.

**The `pretooluse` check is a speed bump, not a sandbox.** It reads a command's tokens (`loop_rules.py`), not a full shell. Enforce limits with host permissions and branch protection. Two consequences:

- *It can be dodged.* Words built at run time (variables, aliases, encoded text), a program it does not know that runs its arguments from a file, or a script written to disk and run later all pass. `state.json` (tasks, gate records) is the agents' own file, so `loopctl may` is a check that an honest agent runs, not a lock.
- *It sometimes refuses harmless commands.* Text fed to an interpreter on its standard input (`python3 - <<EOF`, `... | node`, also data for a script as in `python3 parse.py <<EOF`) is judged as text: it is refused if it mentions `loopctl` with `grant` or `resume`, or names `grant.json` or the `agent-loop` directory, and in a joined worktree if it holds the words `git` and `push` beside a force-like token (`-f`, `-d`, `+ref`, `:ref`). The same goes for a few commands that only mention those words in order, such as `man loopctl grant` or `gh search code loopctl resume`. A heredoc that only writes a file (`cat > NOTES.md <<'EOF'`), on a plain command line, is not read; on a line that also names an interpreter beside a group, a loop or a substitution, it is. When refused, write the file with the edit tool, or reword the command.

Errors exit 0 silently; set `SWE_SKILLS_LOOP_DEBUG=1` to see them. Per-harness support and what is unverified: `skills/running-standing-order-loops/references/loop-protocol.md`. Codex runs a new hook only after you trust it with `/hooks`.

## Configure

Environment variables, all optional:

| Variable | Default | Meaning |
|---|---|---|
| `SWE_SKILLS_CONTEXT_LIMIT` | `auto` | Context window in tokens, or `auto` (payload window, `model_params`, model-id table incl. Opus 300k / Max→1M, `[1m]` marker, default 200000; bump through tier ladder if use exceeds limit) |
| `SWE_SKILLS_CONTEXT_PCT` | `70` | First nudge at this percent used |
| `SWE_SKILLS_CONTEXT_PCT_STEP` | `10` | Re-nudge every N more percent |
| `SWE_SKILLS_IDLE_MINUTES` | `30` | Idle minutes before cold-cache resume nudge (`0` disables) |
| `SWE_SKILLS_IDLE_MIN_TOKENS` | `30000` | Minimum context tokens required to trigger idle resume nudge |
| `SWE_SKILLS_CHECKPOINT_CADENCE_TURNS` | `12` | Periodic checkpoint reminder every N assistant turns in Claude (`0` disables) |
| `SWE_SKILLS_CHECKPOINT_CADENCE_STEPS` | `25` | Periodic checkpoint reminder every N steps in `agy` (`0` disables) |
| `SWE_SKILLS_AGY_STEP_LIMIT` | `50` | Step count before agy reset nudge |
| `SWE_SKILLS_AGY_STEP_STEP` | `15` | Re-nudge agy every N more steps |
| `SWE_SKILLS_AGY_BYTES_LIMIT` | `500000` | Transcript bytes before agy nudge |
| `SWE_SKILLS_MODEL_ROUTER_ENABLED` | `1` | `0` disables adaptive model routing in hooks |
| `SWE_SKILLS_MODEL_ROUTER_DEFAULT_TIER` | `flash` | Fallback tier for standard tasks (`flash` / `flash_lite`) |
| `SWE_SKILLS_MODEL_ROUTER_DEBUG` | `0` | `1` prints router debug diagnostics to stderr |
| `SWE_SKILLS_CONTEXT_GUARD_BLOCK` | `1` | `0` stops blocking manual `/compact` |
| `SWE_SKILLS_CHECKPOINT_GLOBS` | see below | `:`-separated globs, relative to cwd |
| `SWE_SKILLS_CHECKPOINT_FRESH_MINUTES` | `20` | Checkpoint age the compaction guard accepts |
| `SWE_SKILLS_CHECKPOINT_FRESH_HOURS` | `12` | Checkpoint age injected at an ordinary session start |
| `SWE_SKILLS_CONTEXT_GUARD_DEBUG` | `0` | `1` prints internal errors to stderr |

Default checkpoint globs: `docs/plans/*checkpoint*.md`, `docs/plans/*handoff*.md`, `docs/checkpoints/*.md`, `docs/CHECKPOINT.md`, `docs/HANDOFF.md`,
`CHECKPOINT.md`, `HANDOFF.md`, `.claude/checkpoints/*.md`.

To chain multiple fresh CLI sessions automatically until a checkpoint or handoff reaches `**Status:** COMPLETE`:

```bash
scripts/chain-session.sh --claude              # or --agy, --grok
scripts/chain-session.sh --agy --max-sessions 5
```

## Notes and limits

- A hook that fails must not break a session, so unexpected errors exit 0 silently. Set
  `SWE_SKILLS_CONTEXT_GUARD_DEBUG=1` when something seems not to fire.
- Token use comes from the last main-thread assistant turn in the transcript; subagent
  (`isSidechain`) turns are ignored, since they don't consume the main window. The transcript is
  written asynchronously, so the reading can lag by a turn.
- The window size isn't always in the transcript. The guard auto-detects via payload fields (including Cursor `context_window_size` / `context_tokens` / `model_params` lists / `context_usage_percent`), model-id defaults, `[1m]` markers, else 200000; if observed use exceeds the limit it bumps along the tier ladder (percentages never exceed 100). Set `SWE_SKILLS_CONTEXT_LIMIT` to a number to force a size; `auto` is the default.
- The installed commands embed absolute paths to this repo and to the Python that ran the installer.
  Re-run the installer after moving the repo.
- Tests: `python3 -m unittest discover tests`.
