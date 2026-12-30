---
name: committing-and-releasing-cleanly
description: Use when about to commit, push, tag a version, or cut a release; when a working tree mixes unrelated changes; when checking whether a pull request or its artifacts can be closed out, or when unsure whether an action is safe to run without asking.
---

# Committing and Releasing Cleanly

## Overview

Commits are the unit of review and rollback. Keep them **atomic, verified, and explained**; treat anything outward-facing (push, tag, publish) as needing explicit permission. If the project has its own release skill or checklist, follow that over this.

## Commit

1. **Verify first:** the full local gate is green (`layered-verification-gates`); docs and changelog updated (`keeping-docs-in-sync`).
2. **One logical change per commit.** Separate refactors from behavior changes; split a mixed tree into clean commits (stage by hunk). Stage files by name and read `git status` first; `git add -A` sweeps in caches and local settings.
3. **Conventional messages:** `type(scope): subject`, types `feat fix test refactor docs ci chore`. Subject in imperative mood, ≤ 72 chars; body explains **why**, and what was verified.
4. **Never commit** secrets, absolute paths, build output, or unexplained hash-pin changes.
5. **Never bypass hooks** or checks to get a commit through.

## Branch and PR

- Default to git with GitHub as the remote (`gh` for PRs, `gh pr checks`, and releases); on other hosts, use the repo's forge CLI (`glab`, `tea`).
- Work on `feature/…`, `fix/…`, `refactor/…`; `main` stays green.
- **Conserve hosted CI minutes (`running-local-ci`):** Run the full verification suite and any cross-OS VM checks locally (`using-local-tool-registry`) before pushing. Push once per verified milestone or PR; never push WIP or unverified commits unless explicitly overridden by the user.
- PR description: summary, why, how verified (commands + results), risks, follow-ups. For grouping issues into PRs and the full template, load `writing-pull-requests`.
- For authorized merges, follow the project's merge strategy. Check dependent PRs before any authorized branch cleanup.

## Verify closure

For each PR, record the repository, intended target, reviewed head, required checks, decision and remaining blockers. Recheck the current head before merging. Revisit affected findings after a new push. When branches are stacked, verify the parent first, confirm the child's actual target and review the resulting diff and checks again.

After a merge, verify the forge's merged state and resulting commit on the intended branch. Squashing can change the commit ID. Check linked issues separately. For generated artifacts, tie each expected output to the producing revision, verification result and digest where available. Distinguish a local build from publication and deployment. Keep open follow-ups visible even when the PR has closed.

## Release

1. Pre-release gate: full suite, clean-clone run, security scan, docs check.
2. Choose the semver bump from the change list: breaking → major, feature → minor, fix → patch.
3. Update changelog and version; tag; publish (`gh release create <tag> --notes-file <changelog-excerpt>`, or forge equivalent).
4. Multiple remotes (authoritative + org mirror): sync **both** with the project's sync script and verify.

## Ask before you act

Confirm first, unless durably authorized, for: push, force-push, tag/publish, deleting branches or data, amending shared history, touching other repos, running anything that spends money. Approval for one push isn't approval for the next.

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
