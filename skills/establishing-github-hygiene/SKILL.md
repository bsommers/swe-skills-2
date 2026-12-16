---
name: establishing-github-hygiene
description: Use when scaffolding or hardening a GitHub repository's community files and settings — adding CODE_OF_CONDUCT.md or CONTRIBUTING.md, SECURITY.md, enabling private vulnerability reporting, configuring branch protection on main, or applying GitHub hygiene defaults for an existing or new repo.
---

# Establishing GitHub Hygiene

## Overview

Repo layout is not enough. GitHub-facing conventions — community docs, SHA-pinned CI, clean-env verification, protected defaults, and safe collaboration settings — prevent drive-by breakage and set contributor expectations. Suggest and apply these on new scaffolds and when auditing existing remotes. Portable across Claude Code, `agy`, and Grok Build (all use `gh` + files on disk). Workflow file trust boundaries stay in `hardening-ci-workflows`; release inventory in `producing-sboms`; repo topology, splitting, and ongoing curation in `curating-github-repos`.

**Ask before changing org/repo settings** (`gh`, admin UI). Writing community files in the tree is fine when the user asked to scaffold or harden.

## 1. Community files (spellings matter)

Propose these at repo root (or under `.github/` where GitHub expects them; see `references/community-files.md` for templates and contract checks):

| File | Purpose |
|---|---|
| `CODE_OF_CONDUCT.md` | Behavior norms; prefer [Contributor Covenant](https://www.contributor-covenant.org/) with a private report path |
| `CONTRIBUTING.md` | Build/test gate, PR size, merge style, commit conventions, and when to open issues |
| `SECURITY.md` | Private vuln reporting path (see §5); scope, GitHub Security Advisories, not a public bug form |
| `CHANGELOG.md` | Human-readable release notes (`Keep a Changelog`), updated alongside feature/hygiene PRs |
| `LICENSE` | Explicit license matching manifest fields (`package.json`, `pyproject.toml`, `Cargo.toml`); confirm with the owner before adding |
| `.github/ISSUE_TEMPLATE/` | Structured YAML forms (`bug-report.yml`, `feature-request.yml`) plus `config.yml` (`blank_issues_enabled: false` + private security link) |
| `.github/PULL_REQUEST_TEMPLATE.md` | What/why summary and local verification + security/portability checklist |
| `.github/CODEOWNERS` | Default review routing (e.g. `* @<owner>`) |
| `.github/dependabot.yml` | Weekly grouped updates for GitHub Actions and package ecosystems |

Link `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `CHANGELOG.md`, and `LICENSE` from `README.md`. Use exact GitHub filenames (`CODE_OF_CONDUCT.md`, not `CODE-OF-CONDUCT.md`).

## 2. Clean-clone CI & landing order

Before enabling branch protection or pushing CI:

1. **Simulate a clean runner locally:** Run the repo's verify script (`./scripts/verify.sh` by convention, or the project's test/lint gate) with an isolated `HOME` (`HOME=$(mktemp -d) ./scripts/verify.sh`). Offline smoke/unit tests must pass with zero personal `$HOME` dotfiles/keys and use `TMPDIR` / OS `tmpdir()` fallbacks rather than machine-local scratch paths.
2. **Pin CI workflow actions and enforce contracts:** Pin every `uses:` in `.github/workflows/*.yml` to a verified 40-char commit SHA (`hardening-ci-workflows`) and verify required hygiene files + SHA pins in integration tests.
3. **Push before enforcing `enforce_admins`:** Land initial hygiene, community files, and CI workflow commits on `main` **before** enabling PR-only + `enforce_admins` protection; otherwise the bootstrap push itself is rejected.

## 3. Branch protection & multi-account `gh` hygiene

For every writable GitHub remote, protect `main` (or default branch) using `${SKILL_DIR}/scripts/setup_repo_protections.sh` or the manual `gh api` commands in `references/branch-protection.md`:

1. Require pull requests before merge; set `--approvals 0` for solo repos (still enforces PR + checks) or `>= 1` for teams; dismiss stale reviews on new commits.
2. Require status checks to pass (`--check <job-name>`) with strict up-to-date branch policy matching real CI job names.
3. Block force-pushes and branch deletion; prefer squash-only merges (`--squash-only`) and `--delete-branch-on-merge`.
4. **Multi-account `gh` safety:** When multiple GitHub accounts are logged into `gh`, pass `--gh-user <owner>` (or save and restore the prior active account via an `EXIT` trap) so other repos are not affected afterward.
5. **Private Free-tier HTTP 403 fallback:** GitHub Free returns HTTP 403 (`Upgrade to GitHub Pro or make this repository public`) for branch rulesets/protection on private repos. Apply permitted settings first (merge style, `delete_branch_on_merge`, `vulnerability-alerts`), record the 403 cleanly, and print the exact retry command for when the repo becomes public or Pro.

## 4. Other hygiene checklist

- **Secret scanning + push protection** on public/GHAS repos; never commit `.env`, keys, or hardcoded `/home/<user>` paths (`hardening-trust-boundaries`, `keeping-repos-portable`).
- **Dependabot vulnerability alerts** enabled alongside `.github/dependabot.yml` only once CI is green.
- **Tags/releases** only from protected history (`producing-sboms`, `release`).
- For scaffolds: after layout (`scaffolding-new-projects`), add community files and print protection + private-reporting commands as **next steps** even if settings cannot be applied yet.

## 5. Private security reporting (opt-in)

**Default offer on every GitHub scaffold/harden:** private reporting, not public issues for vulns.

1. **Ask** whether to enable GitHub **private vulnerability reporting** (admin setting) and whether a fallback contact exists.
2. **Write `SECURITY.md`** (root or `.github/SECURITY.md`) that forbids public issue reports, points at the private GitHub flow when enabled, and lists only a real fallback contact — never invent an email (`references/private-security-reporting.md`).
3. **Enable when authorized:** `gh api -X PUT repos/OWNER/REPO/private-vulnerability-reporting` (same reference for status/disable).
4. **Wire docs:** `CONTRIBUTING.md` and issue templates redirect security reports to `SECURITY.md`; do not add a “security bug” public issue type without that redirect.

Skip only if the user declines or the host is not GitHub; still leave a `SECURITY.md` stub with `[DECISION NEEDED]` contact rather than silence.

## Common mistakes

- Misspelling `CODE_OF_CONDUCT.md` or omitting `.github/ISSUE_TEMPLATE/config.yml`.
- Shipping without `SECURITY.md`, or telling people to file vulns as public issues.
- Enabling private reporting in the UI but never documenting it (or the reverse).
- Enabling `enforce_admins` before pushing the initial CI/hygiene commits to `main`.
- Offline smoke tests relying on a developer's `$HOME` key file or machine-local `TMPDIR`, failing on GitHub Actions.
- Switching `gh auth switch` to a repo's owner without restoring the user's previous active account.
- Failing hard on private-repo HTTP 403 branch rulesets instead of applying repo settings + vulnerability alerts and printing the retry command.
