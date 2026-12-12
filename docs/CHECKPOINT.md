---
status: IN PROGRESS — needs resume
next: `git status -sb && git diff --stat`
depends: []
---

# Checkpoint — cvm locators in running-agents-in-cvm — 2026-12-11

Re-verified 21:49 -0500. Still `37ba394` with the same nine modified files and two untracked skill directories.

**Status:** IN PROGRESS — needs resume
**Branch:** `feat/wire-wip-skills` @ `37ba394` (matches `origin/feat/wire-wip-skills`)
**Working Tree:** nine modified tracked files, uncommitted. Two untracked skill directories that are not part of this edit.

## 1. Goal & Context

The user said: find and use the tool registry and build-tooling under `~/src`, target cvm's remote so it can always be found, add a skill under `~/src/swe-skills-2/`, and run unattended work in cvm so permission prompts are skipped inside the sandbox. cvm is at `~/src/ai/projects/cvm` and `https://github.com/bsommers/cvm`.

## 2. Done (With Evidence)

- `running-agents-in-cvm` already existed (`37ba394`, "Add running-agents-in-cvm skill"). It was extended. No second skill was added.
- Verified locators: `python3 ~/src/swe-skills-2/scripts/tool-registry.py show cvm` → path `~/src/ai/projects/cvm`, remote `github.com/bsommers/cvm`. `~/src/tools/build-tooling/bin/build-tooling where cvm` → stdout path `~/src/ai/projects/cvm`, stderr `remote: git@github.com:bsommers/cvm.git`, exit 0.
- build-tooling `main` @ `92f800c` matches `origin/main`. That commit is `fix: point cvm at its checkout and GitHub remote`.
- PRs #24 and #25 from the 2026-12-03 checkpoint are merged (`4c55aa1`, `7db1bfc`). Do not try to merge them again. Open PR #28 is branch `feat/registry-darkos-agents`, not this branch.

## 3. Failed / Blocked (With Root Cause)

- Nothing failing in the skill edit. It is uncommitted because the user has not asked for a commit.
- A paid cvm run was not started. The skill requires a named task, a budget, and a network policy first. Editing the skill that describes cvm on the host is the work that was asked for.

## 4. State That May Have Changed

Uncommitted skill/registry edit, keep together if the user asks to commit:

- `skills/running-agents-in-cvm/SKILL.md`
- `skills/using-local-tool-registry/SKILL.md` (`where cvm`; stdout path, stderr `remote:`)
- `CHANGELOG.md` (Unreleased Changed bullet)
- `docs/TESTING.md` and `docs/EVIDENCE.md` (the skill's own rows)
- `scripts/tool-registry.py` and `docs/tool-registry.seed.json` (`remote` field, `show` prints it, entrypoint is `cvm` at the repo root rather than `bin/cvm`)
- `docs/CHECKPOINT.md` and `docs/HANDOFF.md` (this handoff)

Untracked, do not add unless the user asks (the 2026-12-03 handoff left these unwired):

- `skills/live-ui-feedback/`
- `skills/machine-readable-architecture/`

`~/src/ai/projects/cvm` has unrelated local edits. Do not pull, commit, or edit that tree to suit a run.

## 5. Explicit Authorizations & Scope

- Permitted: update the existing cvm skill and the registry locator it depends on.
- Not permitted yet: commit, push, `scripts/install.sh`, or a cvm agent run.
- Skip-approvals is inside the sandbox only: claude `--dangerously-skip-permissions`, agy the same, codex `--dangerously-bypass-approvals-and-sandbox`, cursor `cursor-agent -p --force`. The guest is `ubuntu` UID 1000.

## 6. Next Steps (Exact Commands In Order)

1. `git status -sb && git diff --stat` from `~/src/swe-skills-2`. Expect the nine tracked files above, plus the two untracked directories.
2. If the user asks to commit: stage those nine files. Leave the two untracked skill directories out. Do not push unless asked.
3. If the user names a task to run in cvm: state budget and network, then follow `skills/running-agents-in-cvm/SKILL.md`. Do not launch one before that.
