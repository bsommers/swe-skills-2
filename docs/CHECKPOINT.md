---
status: COMPLETE
next: `scripts/verify.sh && agy plugin validate .`
depends: []
---

# Checkpoint — Skill Generalization & Portability Overhaul — 2026-12-15

**Status:** COMPLETE
**Branch:** `main` (synced with `origin/main`)
**Skill Count:** 86 core skills (+ `typesafe-ai` bundled under `companions/typesafe-ai`)
**Tests:** 195 passed (`scripts/verify.sh` green; `agy plugin validate .` passed with 86 skills)
**Working Tree:** Clean
**Background Processes:** None

## 1. Goal & Context

Execute all 6 generalization and portability improvements identified in the prior audit:
1. Co-locate skill helper scripts under `skills/<name>/scripts/` (`${SKILL_DIR}`) with pure-manual fallbacks and backwards-compatible `scripts/` shims; frame `scripts/verify.sh` as a convention rather than a requirement.
2. Decouple single-vendor / niche tool skills (`typesafe-ai` → bundled companion pack; `running-agents-in-cvm` → `running-agents-in-sandboxes`; Graphify / OpenGSD / Superpowers decoupled from `code-architecture-review`, `adaptive-model-routing`, `supervising-autonomous-sessions`, and `live-ui-feedback`).
3. Remove hardcoded model IDs and stale pricing tables from `skills/token-finops/SKILL.md` in favor of abstract tiers (`fast`/`standard`/`frontier`), user-supplied rate cards, live pricing URLs, and `references/rate-card-examples.md`.
4. Centralize per-harness tool and output conventions in `skills/routing-work-across-harnesses/references/harness-matrix.md`, removing the 4 `AGENT_TUNING.md` files and duplicated per-harness tables across 8 skills.
5. Generalize OS and host-platform assumptions (`/opt/homebrew` → `$(brew --prefix)` / `$(dirname "$(command -v bats)")`, cross-OS `gh` install hints, Linux/Windows tool pairings, and host-agnostic forge notes).
6. Enforce generalization rules (`~/src/<subdir>`, `git@<host>:<owner>/<repo>`, concrete model IDs outside `harness-matrix.md`, `/opt/homebrew`, unportable bare script paths) in `scripts/lint-skills.py` with unit tests.

## 2. Done (With Evidence)

- **Item 1 (Skill-local scripts & convention framing):** Moved `doc-claims.py`, `detect-harness.py`, `review-kickoff.py`, `setup_repo_protections.sh`, `tool-registry.py`, `repo-index.py`, and `chain-session.sh` into their owning `skills/<name>/scripts/` directories; updated `tool-registry.py` and `repo-index.py` seed/defaults discovery with standalone fallbacks; preserved backwards-compatible shims in `scripts/`; updated skill references to `${SKILL_DIR}/scripts/...` / `${SWE_SKILLS_ROOT}/scripts/hooks/...` with pure-manual fallbacks; framed `scripts/verify.sh` as a convention.
- **Item 2 (Vendor & niche-tool decoupling):** Moved `typesafe-ai` into `companions/typesafe-ai/skills/typesafe-ai` and wired bundled companion support into `companions.json`, `scripts/lint-skills.py`, `scripts/install.sh`, `skills/using-swe-skills/SKILL.md`, and `tests/test_companions.py`. Renamed `running-agents-in-cvm` → `running-agents-in-sandboxes` with `references/adapters.md` (Docker/Podman, `devcontainer`, KVM/VMs, and optional `cvm` adapter). Replaced `check_graphify.sh` with `check_code_graph.sh` and removed Graphify/OpenGSD/Superpowers coupling from `code-architecture-review`, `adaptive-model-routing`, `supervising-autonomous-sessions`, and `live-ui-feedback`.
- **Item 3 (`token-finops`):** Replaced concrete model IDs and dollar rate tables in `skills/token-finops/SKILL.md` with abstract tiers (`fast`/`standard`/`frontier`), user-supplied rate cards / live provider pricing lookup, and `skills/token-finops/references/rate-card-examples.md`.
- **Item 4 (Centralized harness conventions):** Added `## Tool & output conventions` to `skills/routing-work-across-harnesses/references/harness-matrix.md`, deleted the 4 `AGENT_TUNING.md` files, and replaced repeated per-harness tables in `api-contract-audit`, `dependency-audit`, `refactor-execute`, `pr-review`, `code-architecture-review`, `github-issues-script`, `release`, and `test-coverage`.
- **Item 5 (OS & git-host generalization):** Updated `BASH_COVERAGE_NOTES.md`, `agent-autonomy-and-permissions.md`, `CREATE_ISSUES_TEMPLATE.sh`, and host-agnostic forge notes in `building-release-binaries`, `capturing-reusable-tooling`, `committing-and-releasing-cleanly`, `drafting-issue-reports`, `layered-verification-gates`, `pr-review`, `running-local-ci`, and `writing-pull-requests`.
- **Item 6 (Linter & living docs sync):** Added 5 generalization checks to `scripts/lint-skills.py` and unit tests in `tests/test_lint_skills.py`; synced `README.md`, `docs/EVIDENCE.md`, `docs/TESTING.md`, `docs/running.md`, `docs/purpose.md`, `docs/how-to.md`, `docs/architecture.md`, `docs/usermanual/`, `CHANGELOG.md`, and regenerated `docs/index.html` (`scripts/build-pages.py`).
- **Verification:** `scripts/verify.sh` (`86 skills, 43297 words total`, `OK`, `Ran 195 tests`, isolated installer dry run passed) and `agy plugin validate .` (`skills 86`, `Validation passed with 2 warnings`).

## 3. Next Steps

```bash
scripts/verify.sh && agy plugin validate .
```
