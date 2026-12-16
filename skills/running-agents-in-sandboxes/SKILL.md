---
name: running-agents-in-sandboxes
description: Use when delegating work to subagents or unattended coding agents and permission prompts or tool-permission requests are slowing the session; when a task should run inside an isolated container, devcontainer, or VM sandbox so approvals stay contained; or when asked to run agents in a sandbox.
---

# Running Agents in Sandboxes

## Overview

Unattended agent work runs inside an isolated container, devcontainer, or VM sandbox so host files, credentials, and approvals stay contained. A sandbox starts one coding agent (`claude`, `agy`, `codex`, `grok` / `cursor-agent`) headless inside isolation with skip-approval flags enabled **only inside the sandbox**. The sandboxed agent sees only the staged directory and the task prompt.

## 1. Choose a sandbox runner

Check `$PATH` or `${TOOL_REGISTRY_SKILL_DIR}/scripts/tool-registry.py search vm` (`using-local-tool-registry`; manual fallback: `command -v docker podman devcontainer qemu-system-x86_64`) and pick the strongest available isolation:

| Runner / Backend | Best for | Trade-offs |
|---|---|---|
| **Rootless Podman / Docker** | Fast local builds, Linux toolchains, running inside a VM guest (avoids nested virt) | Shared kernel; enforce `--network none` or allowlist egress; drop caps |
| **Devcontainer CLI** (`devcontainer`) | Projects with `.devcontainer/devcontainer.json` and reproducible toolchains | Requires Docker/Podman daemon; check post-create hooks before trusting |
| **VM / microVM** (KVM, QEMU, Apple VZ) | Kernel isolation, untrusted builds, OS-specific testing | Heavier startup; avoid nested KVM inside an existing VM guest |
| **Wrapper CLI** (e.g. `cvm` if installed) | Single-command workspace copy-in/copy-out, agent flag mapping, spend caps | Optional local tool; fall back to container/VM commands if absent |

See `references/adapters.md` for concrete commands per runner (`docker`/`podman`, `devcontainer`, VM runners, and optional `cvm` adapter flags).

## 2. Core execution contract

1. **Stage a clean copy-in / copy-out workspace.** Copy (or mount a disposable worktree of) the project into the sandbox (`--dir` or a temp copy) and write outputs to a **new** directory (`--out` or exported patch/tree). Never point output directly at the host working tree.
2. **Enable skip-approval flags only inside isolation.** Run headless agent CLIs with non-interactive approval flags (`claude --dangerously-skip-permissions -p`, `codex exec --dangerously-bypass-approvals-and-sandbox`, `grok -p --always-approve`, `agy -p --dangerously-skip-permissions`) strictly inside the container/VM, never on the host.
3. **Cap spend and network.** Set explicit spend limits where supported (e.g. `--budget` for `claude`), default to `--network none` for pure local code/test work or an agent-only allowlist when API calls are required, and confirm paid caps/network policy with the user before the first run.
4. **Verify on the host before merging.** Inspect the diff between the exported output and the source tree, run the project's verify gate on the host, then commit only with the user's approval.

## Rules

1. **The task prompt is the whole context.** State goal, files, verify command, and constraints; the sandboxed agent does not see this conversation or host MCP tools.
2. **Auth & secrets hygiene.** Stage only the selected agent's auth/API key (`0600`) for the run and remove it after. Tell the user before the first run on a machine, never mount directories holding unrelated secrets, and **never copy interactive OAuth refresh-token files across hosts** (use a dedicated per-host token or API key).
3. **One writer per tree.** Parallel agents each get their own isolated workspace and output directory; merge sequentially (`orchestrating-subagents`).
4. **Not for host-bound work.** Local displays, GPUs, and host-only services/tools do not exist inside the sandbox; run those steps on the host.
5. **Large trees:** Stage only the minimal subset needed into a scratch directory before copying into the sandbox.

## Common mistakes

- Running an agent without a spend cap or leaving `--network` unrestricted by default.
- Writing sandbox outputs straight over the host source directory.
- Judging success solely by container exit code (rootless `podman` subuid cleanup can exit non-zero after a valid run — inspect the exported diff).
- Treating sandbox output as verified without a host-side test run.
- Passing skip-approval flags directly on the host instead of inside the sandbox.
