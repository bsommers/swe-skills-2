# Checkpoint — repo-health / swe-skills-2 — updated 2026-11-21 (after #16)

**Status:** No open PRs. `main` = 1ccd1ac (#16, docs-only harness-matrix verification). Latest release **v0.20.0** (tag at 433b9cf); #16 is unreleased docs, no release planned.
**Main checkout** (repo root): on `main`, clean except this untracked file (written only for the context guard).
**Worktrees:** `/datanapps/worktrees/swe-skills-2-companions` (branch feat/security-skills-companion) belongs to the companion-pack session; leave it.

## Done this session
- Released v0.19.0 and v0.20.0 (use `&&` for release chains; `gh pr merge` has no `-q`).
- #16: verified pi (`.pi/skills`, `~/.pi/agent/skills`, `.pi/prompts`, `--model provider/id[:thinking]`) and opencode (`model: provider/model#variant`) against official docs; Cursor `.cursor/commands/` is not documented (matrix says so; skills are the equivalent).

## Open
- `using-swe-skills` ~994 words (>900 soft, <1035 hard): trimming needs a lint change, since lint requires every skill name in SKILL.md.
- Pressure scenarios in docs/TESTING.md not run against live agents (token cost; needs approval).

## Next
Ask the user which open item to do next (suggested: router trim).
