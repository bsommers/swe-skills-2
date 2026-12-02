---
name: establishing-github-hygiene
description: Use when scaffolding or hardening a GitHub repository's community files and settings — adding CODE_OF_CONDUCT.md or CONTRIBUTING.md, configuring branch protection on main, or applying GitHub hygiene and best-practice defaults for an existing or new repo.
---

# Establishing GitHub Hygiene

## Overview

Repo layout is not enough. GitHub-facing conventions — community docs, protected defaults, and safe collaboration settings — prevent drive-by breakage and set contributor expectations. Portable across Claude Code, `agy`, and Grok Build (all use `gh` + files on disk). Workflow trust boundaries stay in `hardening-ci-workflows`; release inventory in `producing-sboms`.

**Ask before changing org/repo settings** (`gh`, admin UI). Writing files in the tree is fine when the user asked to scaffold or harden.

## 1. Community files (spellings matter)

Propose these at repo root (or under `.github/` where GitHub expects them):

| File | Purpose |
|---|---|
| `CODE_OF_CONDUCT.md` | Behavior norms; prefer [Contributor Covenant](https://www.contributor-covenant.org/) with a real contact path |
| `CONTRIBUTING.md` | How to build/test, PR size, commit/PR expectations, when to open issues |
| `SECURITY.md` | How to report vulns; enable private vulnerability reporting when available |
| `LICENSE` | Already required for clarity; do not invent a license — confirm with the owner |
| `.github/ISSUE_TEMPLATE/` + `PULL_REQUEST_TEMPLATE.md` | Structured bugs/features; checklist for tests and docs |
| `.github/CODEOWNERS` | Review routing for critical paths (optional until ownership is clear) |

Link `CODE_OF_CONDUCT.md` and `CONTRIBUTING.md` from the README. Use the exact filenames GitHub documents (`CODE_OF_CONDUCT.md`, not `CODE-OF-CONDUCT.md`).

## 2. Branch protection on `main` (minimum)

For every writable GitHub remote, protect at least `main` (or the default branch):

1. Require a pull request before merge (no direct push for ordinary contributors).
2. Require status checks to pass; name the real required jobs (e.g. `lint-and-test`); prefer "require branches to be up to date".
3. Block force-pushes and branch deletion.
4. Require at least one approving review when there is more than one active maintainer; dismiss stale reviews on new commits.
5. Restrict who can push/merge to admins or a release role when the team is larger.

Exact `gh` / Rulesets steps: `references/branch-protection.md`. Prefer **rulesets** on modern orgs; classic branch protection is fine for small personal repos.

## 3. Other hygiene checklist

Suggest (and enable when authorized):

- **Default branch** named `main`; delete head branches on merge.
- **Merge style:** pick one default (squash or merge commits) and document it in `CONTRIBUTING.md`.
- **Secret scanning + push protection** on GitHub Advanced Security / available plans; never commit `.env` or keys (`hardening-trust-boundaries`).
- **Dependabot or Renovate** for manifests and Actions pins; group noisy updates.
- **Hardened CI** on PRs (`hardening-ci-workflows`, `running-local-ci`) — required checks must match jobs that actually run on forks safely (`pull_request`, not `pull_request_target` for untrusted code).
- **Tags/releases** only from protected history; attach SBOMs when shipping binaries (`producing-sboms`, `release`).
- **Discussions vs Issues** — use Issues for actionable defects; avoid unbounded support threads with no triage path.
- For scaffolds: after layout (`scaffolding-new-projects`), add the community files and print the branch-protection commands as **next steps** even if settings cannot be applied yet.

## Common mistakes

- Misspelling `CODE_OF_CONDUCT.md` or burying it where GitHub will not surface it.
- Empty `CONTRIBUTING.md` that restates the README with no test/PR gate.
- Protecting `main` with required checks that do not exist or never run on fork PRs.
- Allowing force-push "for emergencies" without an admin-only exception path.
- Enabling Dependabot without CI, so broken bumps land silently.
- Changing org rulesets without saying what will block current maintainers.
