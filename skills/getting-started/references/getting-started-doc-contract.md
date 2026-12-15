# Getting Started Documentation Contract

Producer skills (`writing-user-guides`, `scaffolding-new-projects`, `building-installers-and-onboarding`, `writing-agent-context-files`, `keeping-docs-in-sync`) emit a predictable Getting Started doc so `getting-started` can onboard users immediately after `git clone`.

## Discovery Order

`getting-started` searches in this order:
1. `docs/GETTING_STARTED.md` or `docs/getting-started.md`
2. `docs/usermanual/01-getting-started.md` or `docs/user-guide/01-getting-started.md`
3. `## Getting Started` or `## Quickstart` in `README.md`
4. `docs/running.md`, `CONTRIBUTING.md`, `AGENTS.md`, or `CLAUDE.md`

## Required Sections & Template

Include these five sections using relative repo links, placeholder-only secrets (`.env.example`), and verified commands:

```markdown
# Getting Started

## Prerequisites
- Runtime / toolchain with minimum version (plus read-only check command, e.g. `python3 --version`)
- Optional environment or Nix devShell (`nix develop`)

## Setup & Install
```bash
git clone <repo-url> && cd <repo-dir>
# Project-local or --local install steps (never hardcoded /home/<user> paths)
# Copy .env.example -> .env if configuration is needed
```

## Verify Installation
```bash
# Single fast verification command + expected green summary
scripts/verify.sh --quick
```

## First Run
```bash
# Minimal working command demonstrating the tool or app runs
```

## Next Steps & Troubleshooting
- Links to architecture, CLI reference, and full test suite
- Top 2–3 setup errors, causes, and remedies
```
