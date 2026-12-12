---
status: COMPLETE
next: wait for a named cvm task + `--budget` + `--network`; leave the two untracked skill dirs unwired unless asked
depends: []
---

# Handoff — swe-skills-2 — 2026-12-11

Re-verified after push of `5719e18`.

**Status:** COMPLETE
**For:** the next agent only if a cvm run or wiring the parked skills is requested
**Harness:** Grok Build shrink is **New Chat**, not `/compact`.

## What is done

- `running-agents-in-cvm` locates cvm via `tool-registry.py show cvm` and `build-tooling where cvm` (stdout path, stderr `remote:`), documents per-agent skip-approvals inside the sandbox, and is committed as `5719e18` on `feat/wire-wip-skills` (pushed).

## What is not done

- No cvm agent run. Needs a named task, `--budget` (claude), and `--network` from the user.
- `skills/live-ui-feedback/` and `skills/machine-readable-architecture/` remain untracked and unwired (pre-commit lint fails if they sit under `skills/` during a commit that does not wire them).

## Do not

- Re-open PRs #24/#25. Do not treat PR #28 as this branch.
- Edit or commit the dirty `~/src/ai/projects/cvm` tree to suit a run.
- Add host-side skip-approval flags; `cvm --agent` adds them in the guest.

## Resume

Only if asked to run in cvm or wire the parked skills. Otherwise nothing pending on this branch.
