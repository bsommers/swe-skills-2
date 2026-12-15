---
name: vetting-unfamiliar-repos
description: Use when handed an unfamiliar, newly cloned, or untrusted repository and asked what it does, whether it is safe to build or run, or for a static safety check before executing its code, binaries, installers, or tests.
---

# Vetting Unfamiliar Repos

## Overview

Answer two questions strictly through static, read-only inspection: **what does this repository do**, and **is it safe to build or run (and under what conditions)**?

**Iron rule:** Never build, run tests, execute repository binaries or scripts, invoke package installs, or mount a repository's MCP servers, hooks, or plugins before delivering the safety verdict.

## Workflow

1. **Surface & provenance pass**
   Inspect top-level layout, git remotes and recent log, `.git/hooks/` (flag any non-sample hook), prebuilt binaries or shared libraries, README / `SECURITY.md`, package manifests (`go.mod`, `package.json`, `Cargo.toml`, `pyproject.toml`, lockfiles, local `replace` or patch overrides), build/install scripts (`Makefile`, `scripts/`), and main entrypoints.

2. **Three parallel static audit tracks**
   Dispatch read-only subagents in parallel (`orchestrating-subagents`), or run sequentially if subagents are unavailable. Search recipes and templates live in `references/triage-checklist.md`.
   - **Track A — Network, telemetry, updates & credentials** (`auditing-egress-and-telemetry`): verify telemetry defaults and `DO_NOT_TRACK` handling, startup phone-home or update checks, outbound domains/IPs, lazy model or asset downloads, and reads of sensitive paths or environment dumps (`~/.ssh`, `~/.aws`, keychains, `.env`, full `os.Environ` captures).
   - **Track B — Execution, hooks, FFI & obfuscation** (`auditing-privilege-and-writes`): check `init()` or import-time side effects, process spawning (`exec`, `spawn`, `sh -c`), repo-config-driven command or plugin execution gates, CGO/FFI/`unsafe`, build or install hooks (`build.rs`, `postinstall`, `setup.py`), committed binaries, and obfuscation (encoded payload + exec, long opaque blobs, hidden or bidi Unicode).
   - **Track C — Persistence, listeners & side effects** (`auditing-privilege-and-writes`): inspect CLI root pre/post hooks and `install`, `init`, or daemon commands for `$HOME`, shell rc, IDE/agent config, git hook, or service manager (systemd, launchd, schtasks) writes; default bind addresses (Unix socket vs loopback vs all interfaces), auth/Origin/CORS guards, and symlink/path confinement.

3. **Verify every candidate at the call site**
   Read surrounding code before reporting. Separate real sinks from SAST rule definitions, path-escape guards, docs/comments, test fixtures, and opt-in gated features. Hand off to `dependency-audit` or `hardening-ci-workflows` when manifests or CI workflows warrant deeper inspection.

4. **Deliver the two-part verdict** (`making-verifiable-claims`)
   - **What it does:** purpose, architecture, entrypoints, primary capabilities, build and runtime requirements.
   - **Safety verdict** (`Safe to build/run` | `Safe with caveats` | `Do not run`): table of audited areas with `file:line` evidence, concrete caveats (opt-in egress, lazy downloads, global config mutations, listener/write trust boundaries), and **what was not verified** (e.g., transitive CVEs, full file-by-file review, runtime execution). Once safe (or caveats accepted), hand off to `getting-started` to bootstrap and verify.

## Common Mistakes

- Running `make`, `go test`, `npm test`, or the repo's binary/MCP server to explore before vetting.
- Trusting README or `SECURITY.md` claims ("no telemetry", "offline") without verifying defaults and lazy downloads.
- Reporting SAST rules, path guards, or test fixtures as malicious without reading the call site.
- Missing repo-local execution traps (`.git/hooks/`, `Makefile`, `postinstall`, repo-local plugin or transform configs).
- Declaring a repo "safe" without listing checked surfaces and unverified gaps.
