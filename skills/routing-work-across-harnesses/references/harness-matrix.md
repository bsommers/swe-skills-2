# Harness matrix

**Status: checked against official docs on 2026-11-15** (sources at the bottom). Cells marked *unverified* could not be confirmed. Re-check when a harness ships a major release. `install.sh --agy` uses `agy plugin install`, else falls back to the CLI skills dir. Last verified: 2026-12-12 (verified against Grok Build 2.0.15 [unified]).

| Harness | Project skills | User skills | Subagents | Model per subagent | Instruction file | Notes |
|---|---|---|---|---|---|---|
| Claude Code | `.claude/skills/` | `~/.claude/skills/` | Agent/Task tool; `.claude/agents/*.md` | `model` arg or agent frontmatter (`haiku`/`sonnet`/`opus`/`fable`), full IDs, or `inherit`; `CLAUDE_CODE_SUBAGENT_MODEL` overrides | `CLAUDE.md` | Native `/code-review <level>`; plugin via `.claude-plugin/` |
| Antigravity (`agy`) | `.agents/skills/` | `~/.gemini/config/skills/` (app), `~/.gemini/antigravity-cli/skills/` (CLI; the CLI does not read `~/.agents/skills/`), or `agy plugin install` | `.agents/agents/<name>.md`; global `~/.gemini/config/agents/`; plugin `agents/` (repo templates: `templates/agy/agents`) | frontmatter `model`: `inherit` (default), `flash`, `pro` | `GEMINI.md`, `AGENTS.md`, `.agents/rules/*.md` | `agy plugin validate .` |
| opencode | `.opencode/skills/` (also reads `.claude/skills`, `.agents/skills`) | `~/.config/opencode/skills/` | `.opencode/agents/*.md`, mode `subagent` | `model: provider/model` in agent file or `opencode.json` | `AGENTS.md` | Custom commands in `.opencode/commands/` (singular `command/` is legacy). Model may carry a `#variant` suffix |
| pi | `.pi/skills/`, `.agents/skills/` | `~/.pi/agent/skills/` | none built in; run lenses sequentially, or launch `pi -p` per lens from a script | `--model` per process (`provider/id`, optional `:thinking`) | `AGENTS.md`, `CLAUDE.md` | Minimal harness; keep prompts self-contained. Skill paths verified against pi docs (configuration.md, skills.md); prompt templates (slash commands) in `.pi/prompts/` and `~/.pi/agent/prompts/`; `--thinking` overrides a `:thinking` suffix |
| Cursor / **Grok Build** | `.grok/skills/`, `.agents/skills/`, `.cursor/skills/`, `.claude/skills/` (plus `commands/*.md`; requires folder trust in Grok Build TUI) | `~/.grok/skills/`, `~/.agents/skills/`, `~/.cursor/skills/`, `~/.claude/skills/`, or `grok plugin install` (`grok plugin validate .`) | `spawn_subagent` tool (`general-purpose`, `explore`, `plan`); custom `.grok/agents/*.md`, `~/.grok/agents/*.md` (plus `.cursor/agents/` & `.claude/agents/` via compat); personas/roles in `.grok/personas/*.toml`, `.grok/roles/*.toml`, or `config.toml`; `isolation: worktree` | `spawn_subagent` `model` arg, agent frontmatter `model:`, persona/role `model`, or `[subagents.models]` in `~/.grok/config.toml` (defaults to `inherit`; `[features] subagent_model_inheritance = true` restricts overrides on xAI-only catalogs) | `AGENTS.md`, `CLAUDE.md`, `.grok/rules/*.md`, `.cursor/rules/*.mdc` (`alwaysApply: true` or `globs`/`description`), `.cursorrules` | `grok` (2.0+ unified CLI; `cursor-agent`, `agent`, `gork` symlink to `agent-host`). Inspect config with `grok inspect`, models with `grok models`, validate plugin with `grok plugin validate .`. **Context shrink:** Grok Build TUI supports `/compact` (auto-compacts at 85%), `/new` (`/clear`), `/context`, `/session-info`; Cursor Agents Window desktop uses checkpoint + New Chat. **Hooks:** Grok Build TUI runs Claude-style matcher groups in `.grok/hooks/*.json` / `~/.grok/hooks/*.json` (`install-hooks.py --grok` / `--grok-user`; requires folder trust `--trust` / `/hooks-trust`; `SessionStart` is passive via `systemMessage` and fires on `new`/`load` only, not compaction; `UserPromptSubmit` discards stdout on allow; `PreCompact` is observe-only). Flat `.cursor/hooks.json` entries (`--cursor`) are for Cursor Agents Window and are skipped by Grok Build TUI (`[features] cursor_hook_entries` is off by default and only covers `preToolUse` Shell). Headless: `grok -p "<prompt>" --always-approve` (alias `--yolo` / `--permission-mode bypassPermissions`, `--output-format plain|json|stream-json`; legacy `--force` and `text` still work as aliases). Detect via `SWE_HARNESS=cursor\|grok\|build`. |

## Tier to model suggestions

Aliases are starting points; set real IDs in harness config. Review them when models change.

| Tier | Claude Code | agy | opencode / pi | Cursor / Grok Build |
|---|---|---|---|---|
| fast | `haiku` | `flash` | cheapest configured model | cheapest model ID you have |
| standard | `sonnet` | `flash` or `pro` | mid-tier configured model | `inherit` |
| frontier | `opus` (or the strongest available) | `pro` | strongest configured model | strongest selectable (often Grok 4.7 / Opus) |

## Commands

The portable entries are `/eng health` and `/getting-started` (`/eng start`) where skills load. Where only prompts are supported, copy `templates/commands/repo-health.md` or `templates/commands/getting-started.md` into the harness's command directory, or paste `skills/reviewing-repo-health/references/prompt.md` / `skills/getting-started/references/prompt.md`.

Grok Build TUI supports `/compact` and `/new` (`/clear`); Cursor Agents Window desktop uses checkpoint + New Chat (see `compacting-context-safely`).

## Tool & output conventions

Skills stay harness-agnostic; apply these native mechanics when executing any skill in this library:

| Harness | File / Search / Shell Tools | Slash Args & Output |
|---|---|---|
| Claude Code | `Read`, `Edit`, `Write`, `Grep`, `Glob`, `Bash` | `$ARGUMENTS` for skill/command args; concise streamed markdown |
| Antigravity (`agy`) | `read_file`, `edit_file`, `write_file`, `run_command` | `ArtifactMetadata` for large user-facing reports (`write_file`); Mermaid renders natively |
| Grok Build / Cursor | Native file/grep/terminal tools; `@file` / `@codebase` in desktop | Grok Build TUI (`grok`) supports `/compact`, `/new`, `$ARGUMENTS`; Agents Window uses inline diffs |
| opencode / pi | Native read/edit/bash tools | Self-contained prompts in `.opencode/commands/` or `.pi/prompts/`; sequential runs on `pi` |
| Universal / POSIX CLI | `rg`/`grep`, `find`, POSIX shell, editor | Write reports/plans directly to `docs/` or repo root markdown files |

## Sources (2026-11-15; Grok Build 2.0.15 local CLI & user guide verified 2026-12-12)

code.claude.com/docs/en/skills, /sub-agents; antigravity.google/docs/subagents.md, /plugins.md, /rules; codelabs.developers.google.com/getting-started-with-antigravity-skills; opencode.ai/docs/skills, /agents, /commands; github.com/badlogic/pi-mono (packages/coding-agent/docs); docs.grok.com/build/agents-window/skills, /features/hooks; grok.com/news/cursor-is-now-grok-build.
