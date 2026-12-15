# Portable prompt: getting started after cloning

Paste into any harness (Claude Code, agy, opencode, pi, Cursor / Grok Build) that does not load skills.

```text
Help me get started with this freshly cloned repository. Focus: $ARGUMENTS

1. Safety gate (read-only first): If this repo is untrusted or unfamiliar, inspect .git/hooks/, install/build scripts, package postinstall hooks, and entrypoints statically before executing anything. Report any risks first.
2. Locate or derive setup docs: Check docs/GETTING_STARTED.md, docs/usermanual/01-getting-started.md, README.md (## Getting Started / ## Quickstart), docs/running.md, and AGENTS.md. If missing, derive exact steps strictly from manifests and scripts (do not invent flags).
3. Preflight check (read-only): Check required runtimes, tools, and versions on this machine. Report what is ready, what is missing, and exact fix commands without installing global packages or editing shell rc files unasked.
4. Configure & install: Check .env.example (never print real secrets). Show exact local-first setup commands and ask before running commands with downloads or host side effects.
5. Verify & first run: Run the fastest verify command (e.g. scripts/verify.sh --quick, doctor, or unit tests), report exact pass/fail output, and run or show one minimal working first-run command.
6. Next steps & doc gaps: Give 2-3 concrete next steps. If Getting Started docs were missing or broken, offer to add or fix docs/GETTING_STARTED.md or README.md.
```
