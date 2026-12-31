---
name: preparing-repos-for-agents
description: Use when a new or existing repository needs a project `verify` skill, short product, design and threat-model pages that agents can consult, or both; when agents call work done without running it, reopen settled decisions, or over- or under-protect code; or when asked to make a repo agent-ready.
---

# Preparing Repos for Agents

## Overview

An agent works well alone when it can **check its own work** and **look up what the owner would decide**. This sets up both: `.claude/skills/verify/SKILL.md`, and `docs/PRODUCT.md`, `docs/DESIGN.md` and `docs/SECURITY.md`, linked from the agent file. A script makes the structure; you write the content from evidence; the owner corrects it.

## Recipe

1. **Work apart.** In an existing repo use a branch or worktree. Read its agent file, README, CI workflows and gate scripts first.
2. **Create the structure:**

   ```bash
   python3 scripts/repo_starter.py init <repo> --dry-run   # then without --dry-run
   ```

   It never overwrites a file. It adds links to the agent file, and a `.gitignore` exception when `.claude/` is ignored. Use `--only verify` for a small or throwaway repo.
3. **Fill every `FILL-IN`.**

   | File | New repo | Existing repo |
   |---|---|---|
   | `verify` | with the first runnable code; `init` skips it until then, so run it again | from CI and the gate; run each command before writing it down |
   | `PRODUCT.md`, `DESIGN.md` | short, from what the owner said, before building | from code and docs; mark guesses `(inferred)` |
   | `SECURITY.md` | what will be trusted, and what will not | trace each defense to code and a test |

   Keep each page under about 60 lines. Link to existing docs instead of repeating them. Where a page of that name already exists, extend it rather than adding a second.
4. **Check the structure:** `python3 scripts/repo_starter.py check <repo>` must exit 0.
5. **Prove the verify skill.** In a scratch copy or worktree, follow it on unchanged code: it must pass. Then plant one realistic defect per kind of check, and confirm that each fails for the expected reason. If one slips through, check that it changed behavior before blaming the check: another layer may cover it. Remove the defects.
6. **Hand over.** List the `(inferred)` lines and ask the owner to correct the pages. The status line says "owner review pending" until they have; only then change it. Commit when asked.

## What makes each page useful

- **verify:** using the changed thing, not only running tests; traps such as ports, real data and known flakes; what to report.
- **PRODUCT:** principles in priority order, so conflicts have an answer; what is not a goal.
- **DESIGN:** rules a reviewer could apply, and decisions not to reopen, each with its reason.
- **SECURITY:** who is trusted, accepted risks, and **what not to defend against**, which prevents needless protection.

## Common mistakes

- Writing commands from the README without running them.
- Generic principles ("write clean code") that settle no argument.
- Claiming a defense that no code or test shows.
- Calling the skill proven because the clean run passed.
- Marking the pages reviewed on the owner's behalf.
- Making `docs/SECURITY.md` the only security file: GitHub then shows the threat model as the reporting policy. Keep that policy in `.github/SECURITY.md` (`establishing-github-hygiene`).

Related: `writing-agent-context-files` (the agent file itself), `layered-verification-gates` (building a gate when there is none), `scaffolding-new-projects` (layout of a new repo).
