---
name: preparing-full-releases
description: Use when preparing a repository for a full release using coordinated parallel subagents across codebase mapping, full-repo sensitivity and hardcoded-path audits, user and architecture documentation with diagrams-as-code, changelog/roadmap/README link refresh, and full test-suite execution and reporting.
---

# Preparing Full Releases

## Overview

A full-release campaign turns working code into a verified, documented, sanitized release candidate before tagging (`release`, `committing-and-releasing-cleanly`). Coordinate six disjoint workstreams across three waves via parallel subagents (`orchestrating-subagents`, `routing-work-across-harnesses`). When a harness lacks subagents, execute the same waves sequentially and persist each handoff file to disk before starting the next.

## Wave & Coordination Table

| Wave | Workstream | Companion skills | Owned output |
|---|---|---|---|
| **1 (parallel)** | **1. Codebase & boundary map** | `code-architecture-review`, `architecture-best-practices`, `machine-readable-architecture` | `docs/assessments/codebase-map.md` |
| **1 (parallel)** | **2. Full-repo sensitivity, secrets & path audit** | `reviewing-code-security`, `hardening-trust-boundaries`, `keeping-repos-portable` | `docs/assessments/sensitivity-remediation-plan.md` |
| **1 (parallel)** | **6. Test suite, drivers & full results** | `test-coverage`, `designing-exhaustive-test-cases`, `layered-verification-gates`, `running-local-ci` | Updated test drivers/tests + `docs/TEST_RESULTS.md` |
| **Barrier 1** | Orchestrator review | Verify map truth, sign off/remediate P0–P1 audit items, confirm baseline tests | Unblocks Wave 2 |
| **2 (parallel)** | **3. User documentation & user's manual** | `writing-user-guides`, `getting-started`, `rendering-graphic-examples` | `docs/usermanual/`, `docs/GETTING_STARTED.md`, `docs/running.md`, `docs/how-to.md` + `diagrams-as-code` visuals |
| **2 (parallel)** | **4. System, architecture & rationale docs** | `defending-architecture-decisions`, `machine-readable-architecture`, `writing-user-guides`, `rendering-graphic-examples` | `docs/architecture.md`, `docs/purpose.md`, ADRs + `diagrams-as-code` visuals |
| **3 (integrate)** | **5. Release package & link refresh** | `release`, `keeping-docs-in-sync`, `establishing-github-hygiene`, `auditing-doc-alignment` | `CHANGELOG.md`, `ROADMAP.md`, `README.md`, verified links, final gate + refreshed `docs/TEST_RESULTS.md` |

## Core Rules

1. **Disjoint write ownership:** Assign one writer per file path; give each committing subagent its own `git worktree` and branch (`orchestrating-subagents`). Never let two agents edit `README.md` or shared docs concurrently.
2. **Coordinate via files, not chat:** Wave 2 reads `docs/assessments/codebase-map.md` as the single source of truth; Wave 3 integrates Wave 1 and Wave 2 outputs and verifies cross-links.
3. **Full-repo sensitivity sweep:** Workstream 2 inspects **every tracked file** (`git ls-files`) for secrets, credentials, PII, private hostnames/emails, SSH remotes, and hardcoded home or machine paths—never only the latest diff (`references/sensitivity-audit-checklist.md`).
4. **Diagrams via `diagrams-as-code`:** Workstreams 3 and 4 generate user-manual and system/architecture diagrams with `https://github.com/bsommers/diagrams-as-code` (check local `$SWE_SRC_ROOT` via `using-local-tool-registry`; confirm before cloning or installing). Retain deterministic SVG/PNG fallbacks (`rendering-graphic-examples`) when offline or unavailable.
5. **Never leak secrets into plans:** Redact matched values in `docs/assessments/sensitivity-remediation-plan.md`; record file, line, category, severity, remediation, and rotation/history-scrub steps if previously committed.
6. **Verify claims & confirm outward actions:** Cite observed commands, environment, pass/fail/skip totals, and coverage (`making-verifiable-claims`). Re-run the sensitivity sweep and full test gate after Wave 3 edits. Hand off tagging, pushing, and publishing to `release` / `committing-and-releasing-cleanly` and ask before any push or tag.

## References

- Subagent dispatch templates and standalone invocation prompt: `references/workstream-prompts.md`
- Full-repo sensitivity, secrets, and hardcoded-path checklist + remediation template: `references/sensitivity-audit-checklist.md`

## Common Mistakes

- Launching all six agents at once with overlapping writes to `README.md` or `CHANGELOG.md`.
- Running a diff-only secret check instead of scanning every tracked file.
- Hand-drawing architecture diagrams that contradict `docs/assessments/codebase-map.md`.
- Omitting links to `docs/TEST_RESULTS.md`, `ROADMAP.md`, `CHANGELOG.md`, user manual, or architecture docs from `README.md` and other release/index docs (`docs/README.md`, user/architecture docs).
- Tagging, pushing, or rewriting git history without explicit user confirmation.
