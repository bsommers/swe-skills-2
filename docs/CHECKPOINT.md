---
status: COMPLETE
next: `scripts/verify.sh && agy plugin validate .`
depends: []
---

# Checkpoint — 85 Skills, PRs #24–#30 & cvmx Rollout Lessons — 2026-12-12

**Status:** COMPLETE
**Branch:** `docs/cvm-skill-cvmx-main` (ready to merge into `main`)
**Skill Count:** 85 skills
**Curated Registry Tools:** 23 tools (incl. `cvm`, `build-tooling`, `darkos`, `agent-clis`)

## 1. Goal & Context
Land all open/pending PRs (#24, #25, #26, #28, #30, and salvaged #29), wire `live-ui-feedback` and `machine-readable-architecture` alongside `running-agents-in-cvm` and `build-tooling` registry metadata, and reconcile the stale companion worktree.

## 2. Done (With Evidence)
- **PRs #26 (`12cc3b4`), #24 (`4c55aa1`), #25 (`7db1bfc`), #30 (`261aedd`), and #28 (`3cb8030`)** rebased, locally verified, CI-verified, and merged to `main`.
- **85 skills wired:** `live-ui-feedback`, `machine-readable-architecture`, `running-agents-in-cvm` (with `cvmx` wrapper, per-host `setup-token`, rootless podman in VM guests, `--out` verification, macOS `exec`-wrapper, and large-tree staging lessons from PR #29).
- **Tool registry & locators:** `scripts/tool-registry.py` and `docs/tool-registry.seed.json` include 23 curated tools (`cvm` with `github.com/bsommers/cvm`, `build-tooling` with `github.com/bsommers/build-tooling`, `darkos`, `agent-clis`), repeatable `--root`, and `~/darkos` scanning.
- **Worktree cleanup:** Removed merged `/datanapps/worktrees/swe-skills-2-companions` (`feat/security-skills-companion`).

## 3. Next Steps
```bash
scripts/verify.sh && agy plugin validate .
```
