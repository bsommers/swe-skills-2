---
status: IN PROGRESS — needs resume
next: `gh pr view 24 --json state,statusCheckRollup && gh pr list --head feat/capturing-tooling-private-security`
depends: []
---

# Handoff — swe-skills-2 — 2026-12-03

**Status:** IN PROGRESS — needs resume  
**For:** next agent(s) taking over merge, WIP skills, and any follow-ups  
**Harness note:** Grok Build shrink = checkpoint then **New Chat** (never Claude `/compact`).

## What landed / is landing

| Item | Where | Action needed |
|---|---|---|
| Grok Build detect/install/hooks + skill wording | PR #24 `fix/grok-build-harness-validity` @ `fc95004` | Review/merge when CI green |
| `capturing-reusable-tooling` + `repo-index.py` | Branch `feat/capturing-tooling-private-security` | Push + PR if not already; then merge after or with #24 |
| Private vuln reporting in `establishing-github-hygiene` | Same feature branch | Included above |
| Draft skills (unwired) | `.wip/skills/live-ui-feedback`, `.wip/skills/machine-readable-architecture` | Finish wiring **or** delete; do not commit half-wired |

## Resume commands

```bash
cd ~/src/swe-skills-2
git status -sb
gh pr checks 24
gh pr list --author @me --state open
python3 scripts/lint-skills.py --words
scripts/verify.sh
```

After pulling main with both merges:

```bash
python3 scripts/repo-index.py config
python3 scripts/repo-index.py search "skills"
python3 scripts/tool-registry.py show prov-vms
```

## Do not

- Commit `.wip/` (gitignored) until skills are fully catalogued (router, README, EVIDENCE, TESTING, Pages).
- Suggest `/compact` on Grok Build / Cursor Agents Window.
- Merge as `nonont1010` (use `gh auth switch --user bsommers` if needed).

## Open product questions

- Keep library default repo-index owner as `bsommers` in `docs/repo-index.defaults.json`, or empty default + require config for forks?
- Promote `live-ui-feedback` / `machine-readable-architecture` into first-class skills this milestone?

## Evidence snapshot

- Last local gate on feature branch: `scripts/verify.sh` → all checks passed.
- PR #24 checks: `lint-and-test` pass (as of handoff authoring).
