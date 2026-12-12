---
status: COMPLETE
next: wait for a named cvm task + `--budget` + `--network` before any agent run; leave `skills/live-ui-feedback/` and `skills/machine-readable-architecture/` unwired unless asked
depends: []
---

# Checkpoint — cvm locators committed — 2026-12-11

Re-verified after `5719e18` push. Working tree clean except the two parked-unwired skill dirs restored as untracked.

**Status:** COMPLETE
**Branch:** `feat/wire-wip-skills` @ `5719e18` (matches `origin/feat/wire-wip-skills`)
**Working Tree:** clean for tracked files. Untracked only: `skills/live-ui-feedback/`, `skills/machine-readable-architecture/` (intentionally unwired).

## 1. Goal & Context

Locate cvm through the tool registry and build-tooling, record its GitHub remote, and update `running-agents-in-cvm` so unattended agent work runs inside cvm with skip-approvals inside the sandbox.

## 2. Done (With Evidence)

- Commit `5719e18` (`docs(cvm): wire registry/build-tooling locators into running-agents-in-cvm`) on `feat/wire-wip-skills`, pushed to `origin`.
- Nine tracked files: skill, registry script/seed, CHANGELOG, TESTING, EVIDENCE, CHECKPOINT, HANDOFF.
- Locators: `python3 scripts/tool-registry.py show cvm` prints path + `Remote: github.com/bsommers/cvm`. `build-tooling where cvm` prints checkout path on stdout and `remote: git@github.com:bsommers/cvm.git` on stderr.
- Pre-commit required parking the two unwired skill dirs (lint coverage/router errors) and removing an absolute `/home/...` path from this file; dirs were restored after the push.

## 3. Failed / Blocked (With Root Cause)

- First commit attempt failed pre-commit: absolute home path in CHECKPOINT + lint treating untracked `live-ui-feedback` / `machine-readable-architecture` as wired skills. Fixed without adding those skills to the router.

## 4. State That May Have Changed

- `~/src/ai/projects/cvm` remains dirty on `main` with unrelated local edits. Do not pull, commit, or "fix" them for a run.
- Open PR #28 is `feat/registry-darkos-agents`, not this branch.

## 5. Explicit Authorizations & Scope

- Commit + push of this skill/registry edit: done (user asked commit/push, then continue autonomously).
- Not authorized: a paid cvm agent run (needs named task, budget, network policy), wiring the two untracked skills, or `scripts/install.sh`.

## 6. Next Steps (Exact Commands In Order)

1. `git -C ~/src/swe-skills-2 status -sb` — expect clean tracked tree at `5719e18`, two untracked skill dirs only.
2. Stop unless the user names a cvm task, `--budget`, and `--network`. Then follow `skills/running-agents-in-cvm/SKILL.md`.
3. Do not stage `skills/live-ui-feedback/` or `skills/machine-readable-architecture/` unless asked to wire them.
