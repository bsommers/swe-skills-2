---
name: running-agents-in-cvm
description: Use when delegating work to subagents or unattended coding agents and permission prompts, approve keystrokes or tool-permission requests are slowing the session; when a task should run inside cvm so those approvals are already skipped; when locating cvm through the tool registry or build-tooling; or when asked to "use cvm" or run agents in a sandbox.
---

# Running Agents in cvm

## Overview

Unattended agent work runs inside `cvm` (Code Virtual Machine). It starts one coding agent (claude, agy, codex, cursor) headless in an isolated container or VM, and `cvm --agent` adds that agent's skip-approvals flag inside the sandbox, so the run does not stop for approve prompts. Those flags apply to the agent process in the sandbox. The sandbox agent sees only the copied directory and the task prompt.

Find the checkout with both locators below on every run, and keep the `remote:` line so a later session can clone it.

## Find it

1. Registry (path, entry points, remote): `python3 ~/src/swe-skills-2/scripts/tool-registry.py show cvm`.
2. Build tooling: `~/src/tools/build-tooling/bin/build-tooling where cvm`. Stdout is the checkout path. Stderr `remote:` is the stable address (the live `origin`, otherwise the catalog remote). A missing checkout still prints `remote:`. Clone that remote:
   `git clone git@github.com:bsommers/cvm.git ~/src/ai/projects/cvm`
   Page: `https://github.com/bsommers/cvm` (private). Expected checkout: `~/src/ai/projects/cvm`, entry point `cvm`.
3. If `where` itself is missing: `git clone git@github.com:bsommers/build-tooling.git ~/src/tools/build-tooling`, then repeat step 2.
4. Refresh only when the tree is clean: `git -C ~/src/ai/projects/cvm status -sb`. If it has local edits that are not yours, leave them, run from it as is, and say so. If clean: `git -C ~/src/ai/projects/cvm pull --ff-only`.
5. `~/src/ai/projects/cvm/cvm --help` confirms it runs. A backend needs `docker`, `podman`, or `/dev/kvm` (`--backend auto` picks one).

## Run one agent task

`cvm --agent` adds the skip flags. The sandbox agent runs as the unprivileged `ubuntu` user (UID 1000), which is what lets those flags take effect. The argv of record is `docs/running.md` and `lib/agents/*.sh` in the checkout:

| `--agent` | What cvm starts in the sandbox |
|---|---|
| `claude` (default) | `claude --dangerously-skip-permissions --no-session-persistence -p` |
| `agy` | `agy -p … --dangerously-skip-permissions` |
| `codex` | `codex exec --dangerously-bypass-approvals-and-sandbox --skip-git-repo-check` |
| `cursor` | `cursor-agent -p --force --output-format text` |

For cursor, `--force` is what leaves propose-only mode. Match `--agent` to the harness you are delegating. `--budget` is claude-only; agy, codex and cursor refuse it.

```bash
CVM=~/src/ai/projects/cvm/cvm
$CVM --agent claude --model claude-sonnet-5-5 --budget 2.00 \
     --network allow-agent-only --dir <project> --out <outdir> "<self-contained task>"
```

| Flag | Use |
|---|---|
| `--dir` | Copies the project into the sandbox. The sandbox works on a copy, never the host tree. |
| `--out` | Copies the result back to a **new** directory. Review it, then merge. |
| `--budget USD` | Hard spend cap (claude only). Always set it for claude. |
| `--network` | `allow-agent-only` for most tasks, `none` for pure local work (docker and podman only). |
| `--model` | Pass the model explicitly (the repo rule for subagents). |
| `-k` | Keep the workspace to inspect after the run. |

Long-lived work: `cvm spinup --name <n>`, then `cvm run <n> "<task>"`, with `cvm snapshot`, `cvm branch` and `cvm restore` for rollback. Fleet: `cvm serve-mcp` exposes sandbox tools over MCP.

## Rules

1. **The task prompt is the whole context.** The agent sees only the copied directory and your prompt, not this conversation. State the goal, files, verify command and what not to touch (`orchestrating-subagents`).
2. **Host credentials are copied in.** cvm stages only the selected agent's login for the run and deletes it after. Tell the user before the first run on a machine, and never run it against a directory containing secrets.
3. **Results come back as files, not commits.** Diff `--out` against the source, run the verify gate on the host, then merge. Commit and push stay with the user's approval.
4. **Spend and network are the user's call.** State the budget cap and network policy before the first paid run; do not raise them silently.
5. **One writer per tree.** Parallel agents each get their own `--out`; merge sequentially (`orchestrating-subagents`).
6. **Not for host-bound work.** Local displays, GPU, `om1` or the user's installed tools do not exist inside the sandbox; run those steps on the host.
7. **Do not edit cvm to suit a run.** Fix cvm in its own repo and its own commit.

## Shortcut: `cvmx` and separate tokens

`scripts/cvmx <dir> <new-out-dir> "<task>"` (in the cvm repo; copy to `~/.local/bin` on each host) applies the agreed defaults (`claude-sonnet-5-5`, `--budget 2.00`, `--network allow-agent-only`), loads the token from `~/.cvm-env` or `~/.config/cvm/claude.token.cvm.env`, and refuses an existing out dir.

- **Separate token per remote host or guest.** Run `claude setup-token` once on the host (mode `0600`) and stage it as `~/.cvm-env` for the user that runs cvm. Do not copy `.credentials.json` to another machine: two machines sharing one refresh token can log each other out. Tokens draw on plan usage, not API billing, unless `ANTHROPIC_API_KEY` is set.
- **Backend by host type.** Bare metal: a VM backend (`kvm`, `apple_vz`) when available. Inside a VM guest (lin-devvm, win-devvm, fedora-vms): `--backend podman` (rootless; avoid adding the agent user to the docker group) to avoid a VM inside a VM.
- **Judge success by `--out`, not the exit code.** Rootless podman can leave subuid-owned files that cvm cannot delete, printing `rm: Permission denied` and exiting 1 after a good run.
- **macOS:** do not symlink `cvm` into `PATH` (it cannot find `lib/`); use an `exec` wrapper script.
- **Large trees:** `--dir` copies everything; stage a small subset into a scratch directory first.

## Common mistakes

- Running with no `--budget` on claude, or with `--network unrestricted` by default.
- Pointing `--out` at the source directory, which overwrites it.
- Expecting the agent to know the conversation, CLAUDE.md of another repo, or the host's MCP tools.
- Treating the sandbox result as verified without a host-side test run.
- Hardcoding `/home/<user>` in committed docs; use `~/src/ai/projects/cvm`.
- Resolving cvm from memory or from `~/src/infra/cvm`. Use the registry and `build-tooling where cvm`, and clone the `remote:` line when the checkout is missing.
- Adding the skip flags on the host command line. `cvm --agent` adds them inside the sandbox.
