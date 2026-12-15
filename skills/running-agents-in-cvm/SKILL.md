---
name: running-agents-in-cvm
description: Use when delegating work to subagents or unattended coding agents and permission prompts or tool-permission requests are slowing the session; when a task should run inside a cvm sandbox so approvals are handled inside isolation; or when asked to run agents in a sandbox.
---

# Running Agents in cvm

## Overview

Unattended agent work runs inside an isolated container or VM sandbox runner (`cvm` or equivalent). It starts one coding agent (`claude`, `agy`, `codex`, `cursor`/`grok`) headless in isolation, and `--agent` adds that agent's skip-approvals flag inside the sandbox so the run does not stop for approve prompts. The sandbox agent sees only the copied directory and the task prompt.

## Find it

1. Check `command -v cvm` or query the local tool registry (`using-local-tool-registry`: `python3 scripts/tool-registry.py show cvm`).
2. If using a local checkout, verify clean state before refreshing (`git -C <cvm-dir> status -sb`; pull `--ff-only` only when clean, otherwise run as-is and say so).
3. Confirm `<cvm> --help` runs and a backend (`docker`, `podman`, or `/dev/kvm`; `--backend auto` picks one) is available.

## Run one agent task

`cvm --agent` adds the skip flags inside the sandbox as an unprivileged guest user (`lib/agents/*.sh` in the sandbox runner):

| `--agent` | What the sandbox runner starts |
|---|---|
| `claude` (default) | `claude --dangerously-skip-permissions --no-session-persistence -p` |
| `agy` | `agy -p … --dangerously-skip-permissions` |
| `codex` | `codex exec --dangerously-bypass-approvals-and-sandbox --skip-git-repo-check` |
| `cursor` / `grok` | `grok -p --always-approve --output-format plain` (or `cursor-agent -p --force --output-format text` on legacy images; check the runner's `lib/agents/`) |

Match `--agent` to the harness you are delegating. `--budget` is `claude`-only; `agy`, `codex`, and `cursor`/`grok` refuse it.

```bash
cvm --agent <agent> --model <model-id> --budget 2.00 \
    --network allow-agent-only --dir <project> --out <new-outdir> "<self-contained task>"
```

| Flag | Use |
|---|---|
| `--dir` | Copies the project into the sandbox. Never mutates the host tree directly. |
| `--out` | Copies the result back to a **new** directory. Diff and verify before merging. |
| `--budget USD` | Hard spend cap (`claude` only). Always set it for `claude`. |
| `--network` | `allow-agent-only` for most tasks, `none` for pure local work (docker/podman). |
| `--model` | Pass the model explicitly. |
| `-k` | Keep the workspace to inspect after the run. |

Long-lived work: `cvm spinup --name <n>`, `cvm run <n> "<task>"`, plus `cvm snapshot`, `cvm branch`, and `cvm restore` for rollback.

## Rules

1. **The task prompt is the whole context.** State the goal, files, verify command, and constraints; the sandboxed agent does not see this conversation.
2. **Auth & secrets hygiene.** Sandbox runners stage only the selected agent's auth for the run and delete it after. Tell the user before the first run on a machine, never pass directories containing secrets, and **never copy interactive OAuth refresh-token files across hosts** (use a dedicated per-host token or API key with `0600` permissions via the runner's documented auth/env config).
3. **Results come back as files, not commits.** Diff `--out` against the source, run the verify gate on the host, then merge. Commit and push stay with the user's approval.
4. **Spend and network are the user's call.** State budget caps and network policy before the first paid run; never raise them silently.
5. **One writer per tree.** Parallel agents each get their own `--out`; merge sequentially (`orchestrating-subagents`).
6. **Not for host-bound work.** Local displays, GPUs, and host-only services/tools do not exist inside the sandbox; run those steps on the host.
7. **Do not edit the sandbox runner inline.** Fix runner bugs in its own repo and commit.

## Operational notes

- **Backend by host type:** Prefer VM backends (`kvm`, `apple_vz`) on bare metal. Inside a VM guest, use rootless containers (`--backend podman`) to avoid nested virtualization.
- **Judge success by `--out`, not solely exit code:** Rootless `podman` can leave subuid-owned files that cleanup cannot delete, exiting non-zero after a valid run.
- **Wrapper vs symlink:** When a sandbox CLI resolves sibling `lib/` paths relative to `$0`, use an `exec` wrapper script on `PATH` rather than a symlink.
- **Large trees:** `--dir` copies the whole directory; stage a minimal subset into a scratch directory first.

## Common mistakes

- Running `claude` with no `--budget`, or using `--network unrestricted` by default.
- Pointing `--out` at the source directory, overwriting it.
- Expecting the sandboxed agent to know conversation history or host MCP tools.
- Treating `--out` as verified without a host-side test run.
- Copying interactive OAuth refresh credentials across machines instead of issuing a per-host token.
- Passing skip-approval flags manually on the host when `cvm --agent` adds them inside the sandbox.
