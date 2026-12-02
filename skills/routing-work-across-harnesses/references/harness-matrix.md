# Harness matrix

**Status: checked against official docs on 2026-11-15** (sources at the bottom). Cells marked *unverified* could not be confirmed. Re-check when a harness ships a major release. `install.sh --agy` uses `agy plugin install`, else falls back to the CLI skills dir. Last verified: 2026-12-01 (Grok Build rename + skill/hook paths).

| Harness | Project skills | User skills | Subagents | Model per subagent | Instruction file | Notes |
|---|---|---|---|---|---|---|
| Claude Code | `.claude/skills/` | `~/.claude/skills/` | Agent/Task tool; `.claude/agents/*.md` | `model` arg or agent frontmatter (`haiku`/`sonnet`/`opus`/`fable`), full IDs, or `inherit`; `CLAUDE_CODE_SUBAGENT_MODEL` overrides | `CLAUDE.md` | Native `/code-review <level>`; plugin via `.claude-plugin/` |
| Antigravity (`agy`) | `.agents/skills/` | `~/.gemini/config/skills/` (app), `~/.gemini/antigravity-cli/skills/` (CLI; the CLI does not read `~/.agents/skills/`), or `agy plugin install` | `.agents/agents/<name>.md`; global `~/.gemini/config/agents/`; plugin `agents/` (repo templates: `templates/agy/agents`) | frontmatter `model`: `inherit` (default), `flash`, `pro` | `GEMINI.md`, `AGENTS.md`, `.agents/rules/*.md` | `agy plugin validate .` |
| opencode | `.opencode/skills/` (also reads `.claude/skills`, `.agents/skills`) | `~/.config/opencode/skills/` | `.opencode/agents/*.md`, mode `subagent` | `model: provider/model` in agent file or `opencode.json` | `AGENTS.md` | Custom commands in `.opencode/commands/` (singular `command/` is legacy). Model may carry a `#variant` suffix |
| pi | `.pi/skills/`, `.agents/skills/` | `~/.pi/agent/skills/` | none built in; run lenses sequentially, or launch `pi -p` per lens from a script | `--model` per process (`provider/id`, optional `:thinking`) | `AGENTS.md`, `CLAUDE.md` | Minimal harness; keep prompts self-contained. Skill paths verified against pi docs (configuration.md, skills.md); prompt templates (slash commands) in `.pi/prompts/` and `~/.pi/agent/prompts/`; `--thinking` overrides a `:thinking` suffix |
| Cursor / **Grok Build** | Agents Window: `.cursor/skills/`, `.agents/skills/`; TUI: `.grok/skills/` | Agents Window: `~/.cursor/skills/`, `~/.agents/skills/`; TUI: `~/.grok/skills/`, `~/.agents/skills/` | `.cursor/agents/*.md` (Agents Window) | frontmatter `model`: `inherit` (default) or a model ID | `.cursor/rules/*.mdc`, `AGENTS.md` | Cursor rebranded to Grok Build (2026-11-30); Agents Window still reads `.cursor/` paths. Install: `install.sh --cursor --agents` (window) and/or `--grok` (TUI). **Context shrink:** checkpoint then **New Chat** — no Claude `/compact`. **Hooks:** `.cursor/hooks.json` still honored; TUI also reads `.grok/hooks/`; `install-hooks.py --cursor` / `--cursor-user`; `preCompact` observe-only. Detect as `SWE_HARNESS=cursor\|grok\|build`. |

## Tier to model suggestions

Aliases are starting points; set real IDs in harness config. Review them when models change.

| Tier | Claude Code | agy | opencode / pi | Cursor / Grok Build |
|---|---|---|---|---|
| fast | `haiku` | `flash` | cheapest configured model | cheapest model ID you have |
| standard | `sonnet` | `flash` or `pro` | mid-tier configured model | `inherit` |
| frontier | `opus` (or the strongest available) | `pro` | strongest configured model | strongest selectable (often Grok 4.7 / Opus) |

## Commands

The portable entry is `/eng health` where skills load. Where only prompts are supported, copy `templates/commands/repo-health.md` into the harness's command directory or paste `skills/reviewing-repo-health/references/prompt.md`.

**Do not** tell a Grok Build / Cursor agent that Claude Code's `/compact` is the only way to shrink context; use checkpoint + New Chat (see `compacting-context-safely`).

## Sources (2026-11-15; Grok Build paths 2026-12-01)

code.claude.com/docs/en/skills, /sub-agents; antigravity.google/docs/subagents.md, /plugins.md, /rules; codelabs.developers.google.com/getting-started-with-antigravity-skills; opencode.ai/docs/skills, /agents, /commands; github.com/badlogic/pi-mono (packages/coding-agent/docs); docs.grok.com/build/agents-window/skills, /features/hooks; grok.com/news/cursor-is-now-grok-build.
