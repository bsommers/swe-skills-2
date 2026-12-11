---
name: running-agents-in-cvm
description: Use when delegating work to subagents or unattended coding agents and the permission prompts, approve keystrokes or tool-permission requests are slowing the session; when a task is risky, long-running or needs isolation; or when asked to "use cvm" or run agents in a sandbox.
---

# Running Agents in cvm

## Overview

`cvm` (Code Virtual Machine) runs a coding agent (claude, agy, codex, cursor) headless inside an isolated container or VM. The agent runs with permissions pre-granted *inside* the sandbox (claude gets `--dangerously-skip-permissions`), so there are no approve prompts, and the host is not exposed. Use it for delegated work you would otherwise babysit.

- Local checkout: `~/src/ai/projects/cvm` (entry point `cvm`).
- Remote: `https://github.com/bsommers/cvm` (`git@github.com:bsommers/cvm.git`).
- Registry entry: `python3 scripts/tool-registry.py show cvm`.

## Find and refresh it

1. `python3 scripts/tool-registry.py show cvm` (path, entry points). If the checkout is missing: `git clone git@github.com:bsommers/cvm.git ~/src/ai/projects/cvm`.
2. Refresh only when the tree is clean: `git -C ~/src/ai/projects/cvm status -sb`. If it has local edits that are not yours, leave them, run from it as is, and say so. If clean: `git -C ~/src/ai/projects/cvm pull --ff-only`.
3. `~/src/ai/projects/cvm/cvm --help` confirms it runs. Check `docker`, `podman` or `/dev/kvm` exists for a backend (`--backend auto` picks one).

## Run one agent task

```bash
CVM=~/src/ai/projects/cvm/cvm
$CVM --agent claude --model claude-sonnet-5-5 --budget 2.00 \
     --network allow-agent-only --dir <project> --out <outdir> "<self-contained task>"
```

| Flag | Use |
|---|---|
| `--dir` | Copies the project into the sandbox. The sandbox works on a copy, never the host tree. |
| `--out` | Copies the result back to a **new** directory. Review it, then merge. |
| `--budget USD` | Hard spend cap (claude only). Always set it. |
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

## Common mistakes

- Running with no `--budget`, or with `--network unrestricted` by default.
- Pointing `--out` at the source directory, which overwrites it.
- Expecting the agent to know the conversation, CLAUDE.md of another repo, or the host's MCP tools.
- Treating the sandbox result as verified without a host-side test run.
- Hardcoding `/home/<user>` in committed docs; use `~/src/ai/projects/cvm`.
