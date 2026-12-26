# Full-Release Preparation Workstream Prompts

Copy-ready dispatch templates for the six coordinated subagents (`orchestrating-subagents`). Adjust model tiers to your active harness via `routing-work-across-harnesses` (`fast`, `standard`, `frontier`).

## Wave Protocol

1. Launch **Workstreams 1, 2, and 6** in parallel (disjoint files).
2. **Sync Barrier 1 (Orchestrator):**
   - Inspect `docs/assessments/codebase-map.md` and confirm module boundaries and entrypoints match the repo.
   - Review `docs/assessments/sensitivity-remediation-plan.md`: remediate P0/P1 findings (or record explicit user sign-off) before Wave 3 publishes docs.
   - Confirm baseline test results in `docs/TEST_RESULTS.md` (fix or triage failures before claiming readiness).
3. Launch **Workstreams 3 and 4** in parallel, grounded in `docs/assessments/codebase-map.md`.
4. Run **Workstream 5** to integrate `CHANGELOG.md`, `ROADMAP.md`, and `README.md`, verify relative links, re-run the sensitivity/path sweep on newly added docs, and re-run the full test gate (updating `docs/TEST_RESULTS.md` if anything changed).

When a harness has no subagents, execute Workstreams `1 -> 2 -> 6 -> [Barrier 1] -> 3 -> 4 -> 5` sequentially, persisting each owned output file to disk before moving on.

---

## Workstream 1 — Codebase & Boundary Map

```text
Task: Map the entire repository structure, module boundaries, entrypoints, dependencies, and assess code and repo organization.
Tier: frontier (architecture judgment)
Skills: code-architecture-review, architecture-best-practices, machine-readable-architecture
Inputs: repository root (read-only)
Owned files: docs/assessments/codebase-map.md (optional: architecture/model.json if repo uses C4)
Do not touch: README.md, docs/architecture.md, docs/usermanual/, tests/, source files
Acceptance:
- Directory tree and top-level component inventory with real file paths
- Entrypoints (CLI, API, hooks, scripts, plugins) and data/control flows
- Intra- and inter-module boundary assessment (coupling, cohesion, layering, cycles, dead code)
- Structural risks and release-blocking debt ranked P0/P1/P2
- Exact facts verified against files (no invented modules or planned services marked running)
Verify: confirm every cited file path exists in the repo.
Report: status · files written · top 5 findings · blockers (<=10 lines)
```

---

## Workstream 2 — Full-Repo Sensitivity, Secrets & Hardcoded-Path Audit

```text
Task: Review EVERY tracked file in the repository for sensitive content, secrets, credentials, PII, private remotes, and hardcoded paths/machine assumptions; produce a redacted remediation plan.
Tier: frontier (security judgment)
Skills: reviewing-code-security, hardening-trust-boundaries, keeping-repos-portable
Inputs: git ls-files output (every tracked file) + sensitivity-audit-checklist.md
Owned files: docs/assessments/sensitivity-remediation-plan.md
Do not touch: source files (plan only unless orchestrator authorizes fixes), README.md, docs/usermanual/
Acceptance:
- Coverage statement listing file count scanned, tools/patterns used, and skipped binary/generated files
- Redacted findings table: ID, severity, file:line, category, redacted match, exact remediation, verify command
- Checks for: secrets/keys/tokens, PII/personal emails/internal hosts, hardcoded home or OS paths, SSH remotes, unsafe local assumptions
- Git history note if any live secret was ever committed (rotation + history scrub require explicit user approval)
- Zero raw secret values echoed in the report
Verify: confirm every finding line number against disk and re-check the report itself contains no unredacted secret.
Report: status · files scanned · counts by severity · P0/P1 blockers (<=10 lines)
```

---

## Workstream 6 — Test Suite, Drivers & Comprehensive Test Results

```text
Task: Update test suite and test-suite drivers, execute the full test suite across available tiers, and write comprehensive test results.
Tier: standard (escalate to frontier for complex failures)
Skills: test-coverage, designing-exhaustive-test-cases, layered-verification-gates, running-local-ci
Inputs: existing tests/, test drivers/runners, CI config
Owned files: tests/, test driver scripts (repo-specific), docs/TEST_RESULTS.md (and docs/TEST_COVERAGE.md if generated)
Do not touch: README.md, CHANGELOG.md, docs/usermanual/, docs/architecture.md
Acceptance:
- Test drivers support composable execution and clean non-zero exits where practical
- Missing smoke/unit/integration/negative/portability tests added where gaps pose release risk
- Full test suite run locally; exact commands, environment (OS, runtime versions), timestamps, pass/fail/skip counts, and coverage recorded in docs/TEST_RESULTS.md
- Any skipped or environment-gated tier explicitly documented with reason
- Never weaken assertions, skip failing tests silently, or add sleeps to force green
Verify: run the repo's full verification driver and confirm output matches docs/TEST_RESULTS.md.
Report: status · files changed · pass/fail/skip totals · verify command · blockers (<=10 lines)
```

---

## Workstream 3 — Comprehensive User Documentation & User's Manual

```text
Task: Write a complete set of user documentation and a comprehensive chapter-by-chapter user's manual, with diagrams built using https://github.com/bsommers/diagrams-as-code.
Tier: standard
Skills: writing-user-guides, getting-started, rendering-graphic-examples
Inputs: docs/assessments/codebase-map.md, live CLI/manifests/config, docs/TEST_RESULTS.md
Owned files: docs/GETTING_STARTED.md, docs/running.md, docs/how-to.md, docs/usermanual/*, docs/assets/diagrams/user-* (or project diagram dir)
Do not touch: docs/architecture.md, docs/purpose.md, docs/assessments/, README.md, CHANGELOG.md
Acceptance:
- Complete onboarding contract (Prerequisites, Setup & Install, Verify, First Run, Troubleshooting) with commands tested against the repo
- Multi-chapter user's manual (getting started, concepts/catalog, configuration, workflows/recipes, extending, troubleshooting & FAQ) with TOC and relative backlinks
- Diagrams generated with https://github.com/bsommers/diagrams-as-code (check $SWE_SRC_ROOT via using-local-tool-registry first; ask user before cloning/installing; fall back to rendering-graphic-examples deterministic SVG/PNG script if offline)
- Every relative link and image path resolves on disk; zero absolute home paths
Verify: check all commands/flags exist and validate generated SVG/PNG files.
Report: status · chapters/diagrams written · link check result · blockers (<=10 lines)
```

---

## Workstream 4 — System & Architectural Documentation + Rationale

```text
Task: Write complete system and architectural documentation including design rationale and ADRs, with diagrams built using https://github.com/bsommers/diagrams-as-code.
Tier: frontier (architecture & rationale)
Skills: defending-architecture-decisions, machine-readable-architecture, writing-user-guides, rendering-graphic-examples
Inputs: docs/assessments/codebase-map.md, live source/contracts, existing ADRs/specs
Owned files: docs/architecture.md, docs/purpose.md, docs/adr/* (if created), architecture/* (if repo maintains C4 model), docs/assets/diagrams/arch-* (or project diagram dir)
Do not touch: docs/usermanual/, docs/GETTING_STARTED.md, docs/running.md, README.md, CHANGELOG.md
Acceptance:
- System context, layered architecture, component boundaries, lifecycle/data flows, and extension points grounded in codebase-map.md
- Design rationale covering key trade-offs, rejected alternatives, constraints, and threat/trust model
- Diagrams generated with https://github.com/bsommers/diagrams-as-code (check $SWE_SRC_ROOT via using-local-tool-registry first; ask user before cloning/installing; fall back to rendering-graphic-examples deterministic SVG/PNG script if offline)
- Explicit distinction between running components and planned/specified work
- Every cited path, component, and diagram node matches the live repo
Verify: validate SVG/PNG assets and schema-validate architecture/model.json if present.
Report: status · docs/diagrams written · schema/asset checks · blockers (<=10 lines)
```

---

## Workstream 5 — Full Release Package, Roadmap, README & Link Refresh

```text
Task: Prepare the full release package (CHANGELOG.md, ROADMAP.md, refreshed README.md) linking all user docs, architecture docs, and docs/TEST_RESULTS.md; verify all links and re-run the final gate.
Tier: standard
Skills: release, keeping-docs-in-sync, establishing-github-hygiene, auditing-doc-alignment
Inputs: outputs of Workstreams 1, 2, 3, 4, and 6
Owned files: README.md, CHANGELOG.md, ROADMAP.md, docs/README.md (and docs/index.html if generated)
Do not touch: git tags/pushes/remote releases (stop before outward actions and ask user)
Acceptance:
- CHANGELOG.md updated in Keep a Changelog format with computed SemVer recommendation
- ROADMAP.md reflects current release state, deferred items, and remediation follow-ups
- README.md refreshed with clear links to: User Manual, Getting Started, System Architecture & Rationale, ROADMAP.md, CHANGELOG.md, and docs/TEST_RESULTS.md
- Every relative link across README.md and docs/ verified to resolve on disk
- Counts/versions match manifests and docs/TEST_RESULTS.md
- Re-run sensitivity/path sweep over newly written docs and re-run full verification gate (refresh docs/TEST_RESULTS.md if files affecting tests changed)
Verify: report exact link-check, sensitivity-check, and full test-gate outputs.
Report: status · files updated · broken links (0) · final gate result · proposed tag (not pushed) (<=10 lines)
```

---

## Standalone Prompt (Harnesses Without Installed Skills)

Use this copy-paste prompt when starting from a bare harness:

```text
Load skills from $SWE_SRC_ROOT/swe-skills-2 (or https://github.com/bsommers/swe-skills-2):
start with preparing-full-releases and orchestrating-subagents.

Prepare this repository for a full release using 6 coordinated parallel subagents
(Workstreams 1, 2, 6 in Wave 1 -> Sync Barrier -> Workstreams 3, 4 in Wave 2 -> Workstream 5 in Wave 3):
1. Map the codebase and boundaries; assess code and repo structure -> docs/assessments/codebase-map.md
2. Review every tracked file for sensitive content, secrets, and hardcoded paths -> docs/assessments/sensitivity-remediation-plan.md
3. Write comprehensive user docs and user's manual using https://github.com/bsommers/diagrams-as-code
4. Write full system and architectural docs with design rationale using https://github.com/bsommers/diagrams-as-code
5. Prepare CHANGELOG.md, ROADMAP.md, refreshed README.md, and verify every link
6. Update test suite and drivers, run full tests, write docs/TEST_RESULTS.md, and link it from README.md

Stop before tagging, pushing, or publishing and show me the summary and remediation items.
```
