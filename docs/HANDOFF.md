---
status: IN PROGRESS — needs resume
next: `git status -sb && git diff --stat`
depends: []
---

# Handoff — swe-skills-2 — 2026-12-11

Re-verified 21:49 -0500. Claims below still match `git status`.

**Status:** IN PROGRESS — needs resume
**For:** the next agent on `feat/wire-wip-skills`
**Harness:** Grok Build shrink is **New Chat**, not `/compact`.

## Supersedes the 2026-12-03 handoff

PRs #24 and #25 are merged. Do not run `gh pr checks 24` as the next step. Open PR #28 (`feat/registry-darkos-agents`) is a different branch.

## This session

`running-agents-in-cvm` now tells an agent to locate cvm with both the tool registry and `build-tooling where cvm`, and to run unattended work inside cvm so `cvm --agent` skips approvals in the sandbox. The edit is uncommitted on top of `37ba394`.

Commit boundary, if the user asks: the nine modified tracked files listed in `docs/CHECKPOINT.md`. Do not stage `skills/live-ui-feedback/` or `skills/machine-readable-architecture/`.

## Resume

`cd ~/src/swe-skills-2 && git status -sb && git diff --stat` and check the claims in `docs/CHECKPOINT.md` before editing.
