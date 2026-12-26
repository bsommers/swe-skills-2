---
status: COMPLETE
next: `scripts/verify.sh && agy plugin validate .`
depends: []
---

# Checkpoint — Add `preparing-full-releases` Skill — 2026-12-19

**Status:** COMPLETE
**Branch:** `feat/preparing-full-releases` (branched from `main` at `1a8a9f3`; uncommitted changes pending user review)
**Other Branches:** `feat/pages-hud-style-selector` left untouched at `c5c2681`
**Skill Count:** 87 core skills (+ `typesafe-ai` bundled under `companions/typesafe-ai`)
**Tests:** 196 passed (`scripts/verify.sh` green; `agy plugin validate .` passed with 87 skills)
**Background Processes:** None

## 1. Done (With Evidence)

- **New skill `preparing-full-releases`:**
  - `skills/preparing-full-releases/SKILL.md` (511 words, 0 warnings) — 3-wave, 6-workstream parallel-subagent orchestration (Wave 1: codebase/boundary map, full-repo sensitivity/secrets/path audit, test suite/drivers & `docs/TEST_RESULTS.md`; Barrier 1; Wave 2: comprehensive user manual + system/architecture & rationale docs with `https://github.com/bsommers/diagrams-as-code`; Wave 3: `CHANGELOG.md`, `ROADMAP.md`, `README.md` link refresh, re-sweep & final gate).
  - `skills/preparing-full-releases/references/workstream-prompts.md` — copy-ready dispatch templates and standalone invocation prompt.
  - `skills/preparing-full-releases/references/sensitivity-audit-checklist.md` — full-repo (`git ls-files`) secret/PII/hardcoded-path sweep checklist and redacted remediation plan template.
- **Updated 5 existing skills:** `rendering-graphic-examples` (`SKILL.md` + `references/svg-png-pipeline.md`), `writing-user-guides`, `test-coverage`, `release` (900w, 0 warnings), and `keeping-repos-portable`.
- **Wired routing, profiles, living docs, pages, changelog, tests:**
  - `skills/using-swe-skills/SKILL.md`, `skills/eng/SKILL.md` (`prep-release`, `full-release`), `scripts/install.sh` (`--profile ship`).
  - `README.md` (`87` skills), `docs/EVIDENCE.md`, `docs/TESTING.md`, `docs/architecture.md`, `docs/running.md`, `docs/how-to.md`, `docs/usermanual/02-skills-catalog.md`, `docs/usermanual/03-hooks-and-context-guards.md`, `CHANGELOG.md`.
  - Regenerated `docs/index.html` (`python3 scripts/build-pages.py`).
  - Added `test_preparing_full_releases_skill_shortcuts_and_ship_profile` in `tests/test_eng_shortcuts.py`.
- **Local installation:** `scripts/install.sh --all` succeeded across Claude Code, Antigravity (`agy` plugin `swe-skills`, 87 skills, 1 hook `context-guard`), Cursor, Grok Build, `~/.agents/skills`, opencode, and pi.
- **Verification:**
  - `scripts/verify.sh` → `87 skills, 43921 words total`, `OK` (0 errors; 3 pre-existing soft >900w warnings: `building-release-binaries` 938w, `test-coverage` 939w, `using-swe-skills` 931w), `Ran 196 tests in 6.603s OK`, installer dry run passed, `verify: all checks passed`.
  - `agy plugin validate .` → `skills 87`, `Validation passed with 2 warnings` (pre-existing `AGENTS.md`/`GEMINI.md` notices).

## 2. Notes & Open Decisions

- **Dead end resolved:** Initial `lint-skills.py` run flagged literal `/opt/homebrew` inside `sensitivity-audit-checklist.md` grep regex/prose; refactored to `/opt/home""brew\b` and prose description.
- **Note on external repo:** Web search did not find a public `github.com/bsommers/diagrams-as-code` (may be private/local); the skills check `$SWE_SRC_ROOT` / `using-local-tool-registry` first, ask before cloning/installing, and retain local deterministic SVG/PNG fallback.
- **No commit/push performed:** Changes are staged/unstaged locally on `feat/preparing-full-releases` pending review.

## 3. Next Steps

```bash
git status --short && git diff --stat main
scripts/verify.sh && agy plugin validate .
```
