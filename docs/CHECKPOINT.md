---
status: COMPLETE
next: `scripts/verify.sh && agy plugin validate .`
depends: []
---

# Checkpoint — 85 Skills, PRs #24/#25/#26 Landed, cvm & build-tooling Wired — 2026-12-11

**Status:** COMPLETE
**Branch:** `feat/wire-wip-skills` (ready to merge into `main`)
**Skill Count:** 85 skills

## 1. Goal & Context
Land open PRs #26 (`feat/pages-full-markdown-viewer`), #24 (`fix/grok-build-harness-validity`), and #25 (`feat/capturing-tooling-private-security`) onto `main`, wire the two `.wip/skills/` drafts (`live-ui-feedback`, `machine-readable-architecture`) alongside `running-agents-in-cvm` and `build-tooling` registry metadata, and reconcile stale worktrees.

## 2. Done (With Evidence)
- **PR #26 (`12cc3b4`)** merged to `main`: full-fidelity Markdown viewer (`md-viewer.ts`, Mermaid/KaTeX/alerts/GFM/sanitized HTML) and raw links in `building-github-pages-sites`.
- **PR #24 (`4c55aa1`)** rebased onto `main`, verified (`scripts/verify.sh` + CI `lint-and-test`), and merged: Grok Build harness validity across `detect-harness.py`, `context_guard.py`, `install.sh`, and skills.
- **PR #25 (`7db1bfc`)** rebased onto `main`, verified (`scripts/verify.sh` + CI `lint-and-test`), and merged: `capturing-reusable-tooling` (`scripts/repo-index.py`), private vulnerability reporting in `establishing-github-hygiene`, and `prov-vms` in tool registry.
- **Wired 85 skills on `feat/wire-wip-skills`:**
  - Moved and sanitized `skills/live-ui-feedback/` (`tailon-live-feedback` → `live-feedback`) and `skills/machine-readable-architecture/`.
  - Integrated `running-agents-in-cvm` (`37ba394`, `5719e18`), added `/eng` shortcuts (`cvm`, `live-ui`, `uifeedback`, `c4`, `arch-model`), curated `build-tooling` in `scripts/tool-registry.py` and `docs/tool-registry.seed.json` (`21` curated tools), and cross-referenced `cvm` subagent execution in `orchestrating-subagents`.
  - Updated `README.md`, `docs/EVIDENCE.md`, `docs/TESTING.md`, `scripts/install.sh`, `docs/architecture.md`, `docs/how-to.md`, `docs/purpose.md`, `docs/running.md`, `docs/usermanual/`, `CHANGELOG.md`, and regenerated `docs/index.html` (`scripts/build-pages.py`).

## 3. Next Steps
```bash
scripts/verify.sh && agy plugin validate .
```
