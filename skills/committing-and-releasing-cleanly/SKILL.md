---
name: committing-and-releasing-cleanly
description: Use when starting a change branch, delivering a pull request through merge, about to commit, push, tag a version, or cut a release; when a working tree mixes unrelated changes; or when unsure whether an action is safe to run without asking.
---

# Committing and Releasing Cleanly

## Overview

Commits are the unit of review and rollback. Keep them **atomic, verified, and explained**; treat anything outward-facing (push, tag, publish) as needing explicit permission. If the project has its own release skill or checklist, follow that over this.

## Start on a branch

Before editing, inspect status, remotes, the intended base and repository policy. Fetch the base and create a focused branch from it or reuse the task branch. Preserve unrelated changes and unpublished commits in place. Use a separate worktree when needed.

## Commit

1. **Verify first:** the full local gate is green (`layered-verification-gates`); docs and changelog updated (`keeping-docs-in-sync`).
2. **One logical change per commit.** Separate refactors from behavior changes; split a mixed tree into clean commits (stage by hunk). Stage files by name and read `git status` first; `git add -A` sweeps in caches and local settings.
3. **Conventional messages:** `type(scope): subject`, types `feat fix test refactor docs ci chore`. Subject in imperative mood, ≤ 72 chars; body explains **why**, and what was verified.
4. **Never commit** secrets, absolute paths, build output, or unexplained hash-pin changes.
5. **Never bypass hooks** or checks to get a commit through.

## Branch and PR

- Default to git with GitHub as the remote (`gh` for PRs, `gh pr checks`, and releases); on other hosts, use the repo's forge CLI (`glab`, `tea`).
- **Conserve hosted CI minutes (`running-local-ci`):** Run the full verification suite and any cross-OS VM checks locally (`using-local-tool-registry`) before pushing. Push once per verified milestone or PR; never push WIP or unverified commits unless explicitly overridden by the user.
- PR description: summary, why, how verified (commands + results), risks, follow-ups. For grouping issues into PRs and the full template, load `writing-pull-requests`.
- Push the verified branch with upstream tracking. Check the remote SHA against the local commit. Open or update one PR against the intended base and confirm its head matches.

## Review through merge

1. Use `pr-review` on the full base-to-head diff. Record the reviewed SHA. Resolve findings, rerun gates and repeat review after changes. Never substitute self-review for required independent approval.
2. Verify required checks, approvals, resolved discussions and mergeability for the current revision. Investigate missing checks. Stop on unresolved blockers and report the PR link and reason.
3. Merge using the project method or queue. Pin the reviewed head (GitHub example, `gh pr merge NUMBER --match-head-commit SHA`). If the head changed, review again. Never bypass protections.
4. Wait for a queued merge. Verify merged state and the resulting merge or squash commit on the fetched base. Report the PR URL, checks and resulting SHA. Treat release and deployment as separate actions.

## Release

1. Pre-release gate: full suite, clean-clone run, security scan, docs check.
2. Choose the semver bump from the change list: breaking → major, feature → minor, fix → patch.
3. Update changelog and version; tag; publish (`gh release create <tag> --notes-file <changelog-excerpt>`, or forge equivalent).
4. Multiple remotes (authoritative + org mirror): sync **both** with the project's sync script and verify.

## Ask before you act

Follow explicit task scope and standing permissions. Ask only for missing authority before pushing, opening a PR, merging, publishing, deleting, rewriting history, spending money or touching other repos. A push alone grants no merge authority.

## Quick recovery

Wrong commit not yet pushed → `git reset --soft HEAD~1` and redo. Already pushed → new commit that fixes forward; don't rewrite shared history without agreement.

## Common mistakes

- "wip" commits pushed to CI.
- Message says "fix stuff".
- Version bumped without changelog.
- Force-pushing over a teammate's work.
- Releasing from a dirty tree.

## Milestone documentation gate

Before each milestone commit, apply `keeping-docs-in-sync`. Inspect the staged manuals, architecture diagrams, flowcharts and operator procedures against changed behavior. Record example and diagram checks or explain why no documentation changed. Include updated documents in the commit. When authorized to push, verify the destination branch contains that commit and report any discrepancy.
