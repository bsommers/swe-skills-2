---
name: getting-started
description: Use when a user has just cloned a repository and wants to get set up, install dependencies, verify the environment, and run it for the first time, or when invoked via /getting-started or /eng start.
---

# Getting Started

## Overview

Turn a freshly cloned repository into a verified, running local environment without blind execution or unwanted system-wide changes. Available as `/getting-started` or `/eng start` (`quickstart`, `setup`), and via `templates/commands/getting-started.md` for command-only harnesses.

## Procedure

1. **Safety gate (read-only first).**
   Check whether the repository is already trusted. If unfamiliar or untrusted, run a quick static triage (`vetting-unfamiliar-repos`): inspect `.git/hooks/`, install or build hooks (`Makefile`, `postinstall`, `build.rs`, `setup.py`, `scripts/`), prebuilt binaries, and unexpected outbound network or credential reads before executing anything.

2. **Locate or derive the Getting Started contract.**
   Search for onboarding docs in priority order:
   1. `docs/GETTING_STARTED.md` or `docs/getting-started.md`
   2. `docs/usermanual/01-getting-started.md` or `docs/user-guide/01-getting-started.md`
   3. `## Getting Started` or `## Quickstart` in `README.md`
   4. `docs/running.md`, `CONTRIBUTING.md`, `AGENTS.md`, or `CLAUDE.md`

   If none exists, derive exact bootstrap commands strictly from manifests and scripts (`flake.nix`, `pyproject.toml`, `package.json`, `Cargo.toml`, `go.mod`, `Makefile`, `justfile`, `scripts/install.sh` or `install.sh`, `scripts/verify.sh`, `.env.example`). Never invent flags or targets.

3. **Preflight environment check (read-only).**
   Verify required runtimes, compilers, and minimum versions (plus local VMs or tools via `using-local-tool-registry` or `nix-environments` when needed). Report what is present, what is missing, and the exact fix command. Never install global packages or edit `$HOME` dotfiles or shell rc files without asking.

4. **Configure & install.**
   Check env templates (such as `.env.example` — never read, print, or commit real secrets). Present exact setup and install commands preferring project-local scopes (`--local`, virtualenv, `node_modules`, Nix devShell), and confirm before running commands with network downloads or host side effects.

5. **Verify & first run.**
   Run the fastest verification gate (the project's `scripts/verify.sh --quick`, `<tool> doctor`, or unit tests) and report the exact command and pass/fail/skip output (`making-verifiable-claims`). Then run or display one minimal working first-run command (`--help`, `init`, sample invocation, or dev server start).

6. **Hand off next steps & close doc gaps.**
   Give 2–3 concrete next steps (key entrypoints, full test command, docs index, and companion repos such as `<project>-examples` or plugins when part of a split ecosystem; `curating-github-repos`). If the repository lacked a Getting Started doc or any documented command failed, offer to create or repair `docs/GETTING_STARTED.md` or `README.md` (`references/getting-started-doc-contract.md`, `writing-user-guides`).

## Rules

- Read-only inspection before trusting or executing an unfamiliar clone.
- Confirm before installing dependencies or mutating system state.
- Prefer project-local or user-local (`--local`) installs over global installs.
- State only observed command outputs and file paths; never fabricate undocumented steps.

## Common mistakes

- Running `make`, `npm install`, or `install.sh` on a fresh clone before checking hooks and scripts.
- Modifying global toolchains when a virtualenv, local prefix, or Nix flake is present.
- Stopping at "dependencies installed" without running a verify check and first-run command.
- Silently working around broken quickstart docs instead of offering to update them.
