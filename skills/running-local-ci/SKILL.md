---
name: running-local-ci
description: Use when running CI checks, validating branches before push or PR, configuring GitHub Actions triggers, or testing across OS targets while conserving hosted GitHub Actions CI minutes as a standing rule.
---

# Running Local CI & Conserving Hosted CI Minutes

## Overview

**Standing Rule:** Execute CI checks **locally** as much as possible and conserve hosted CI minutes (GitHub Actions, GitLab CI, etc.) unless the user explicitly overrides this rule. Hosted CI is a final confirmation gate—never a scratchpad for iterative debugging.

## Core Rules

1. **Conserve hosted CI minutes by default (Standing Rule).**
   - Never push unverified or intermediate "let's see if CI passes" commits to remote branches unless the user explicitly instructs you to run remote CI.
   - Batch work locally, run the full local CI gate to 100% green, and push once per completed milestone or PR (`committing-and-releasing-cleanly`).
2. **Run the complete CI pipeline locally before any push.**
   - Execute the repository's verification runner (`scripts/verify.sh` by convention, or the project's equivalent test/lint command such as `make test`, `pytest`, `cargo test`, `npm test`), linters, formatters, typecheckers, unit/integration tests, and security scans locally first (`layered-verification-gates`).
   - Use a local workflow mirror (e.g., `act`, `gitlab-ci-local`, or a local runner discovered via `using-local-tool-registry`) to run workflow steps directly on the local machine before pushing.
3. **Use local VMs for multi-OS CI matrix jobs (`using-local-tool-registry`).**
   - Instead of pushing to hosted CI to test Windows, Linux, or BSD targets:
     - **Windows / macOS / Linux distros / BSD:** Run tests inside locally provisioned VMs or clean-room container/microVM sandboxes discovered via `${TOOL_REGISTRY_SKILL_DIR}/scripts/tool-registry.py search vm --phase test` (manual fallback: inspect Docker/Podman/VM tools on `$PATH`; `running-agents-in-sandboxes`).
   - Shut down background VMs once verification finishes to free host CPU/RAM.
4. **Configure `.github/workflows/*.yml` for minimal minute consumption (`hardening-ci-workflows`).**
   - Always set `concurrency` with `cancel-in-progress: true` so superseded pushes cancel immediately:
     ```yaml
     concurrency:
       group: ${{ github.workflow }}-${{ github.ref }}
       cancel-in-progress: true
     ```
   - Set explicit job `timeout-minutes:` (e.g., `10` or `15`) so hung jobs never burn 360 minutes.
   - Gate heavy multi-OS matrix, fuzzing, or E2E jobs to release tags (`v*`), `workflow_dispatch`, or relevant `paths:` filters—or keep full matrix runs manual when local verification mirrors CI.

## Reference

- Local CI mirroring script template, VM runner hierarchy, and workflow throttling patterns: `references/local-ci-and-vm-runners.md`

## Common Mistakes

- **"Push-and-pray" debugging:** Pushing 5 commits in a row to fix linter or Windows path issues on hosted CI instead of running the local verify command (`scripts/verify.sh` or project test suite) or local VMs first.
- **Missing `cancel-in-progress: true`:** Letting 3 obsolete workflow runs finish in parallel when a branch is updated.
- **No `timeout-minutes` on jobs:** A single deadlocked test burning 6 hours of hosted runner quota.
- **Leaving heavy VMs running idle:** Forgetting to stop local test VMs or self-hosted runners after local CI completes.
