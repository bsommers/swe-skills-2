# Sandbox Runner Adapters

Use the runner available on the host. Prefer container/VM primitives directly; use wrapper CLIs like `cvm` only when already installed.

## 1. Docker / Rootless Podman (universal container sandbox)

Stage a clean workspace copy and run an unprivileged container with explicit network and mount bounds:

```bash
WORK="$(mktemp -d)" && OUT="$(mktemp -d)"
cp -a <project>/. "$WORK/"
# Use --network=none for local build/test, or bridge/allowlist when the agent needs API access
podman run --rm --userns=keep-id --network=none \
  -v "$WORK:/workspace:rw" -w /workspace \
  -e ANTHROPIC_API_KEY \
  <agent-image> \
  claude --dangerously-skip-permissions --no-session-persistence -p "<self-contained task>"
rsync -a --exclude .git "$WORK/" "$OUT/"
```

- Inside an existing VM guest, prefer rootless `podman` (`--userns=keep-id`) over KVM to avoid nested virtualization.
- Judge success by inspecting `$OUT` against `<project>`; rootless `podman` cleanup can leave subuid-owned temp files and return non-zero after a valid run.

## 2. Devcontainer CLI

When a repo ships `.devcontainer/devcontainer.json` (audit `postCreateCommand` / `initializeCommand` first for untrusted repos; `vetting-unfamiliar-repos`):

```bash
devcontainer up --workspace-folder "$WORK"
devcontainer exec --workspace-folder "$WORK" <headless-agent-command>
```

## 3. VM / MicroVM Runners (KVM, QEMU, Apple VZ)

Use VM-backed sandboxes on bare metal when kernel isolation, custom OS targets, or snapshot/rollback is required (`using-local-tool-registry`):
- Boot from an immutable base image or overlay disk, copy `$WORK` in, run the headless agent as an unprivileged guest user, export diffs/patches back to `$OUT`, and destroy or revert the snapshot after review.

## 4. Optional Wrapper Adapter (`cvm`)

If `cvm` is installed on `$PATH` (discoverable via `${TOOL_REGISTRY_SKILL_DIR}/scripts/tool-registry.py show cvm`):

| `--agent` | Headless command inside sandbox |
|---|---|
| `claude` (default) | `claude --dangerously-skip-permissions --no-session-persistence -p` |
| `agy` | `agy -p ... --dangerously-skip-permissions` |
| `codex` | `codex exec --dangerously-bypass-approvals-and-sandbox --skip-git-repo-check` |
| `cursor` / `grok` | `grok -p --always-approve --output-format plain` (legacy: `cursor-agent -p --force --output-format text`) |

```bash
cvm --agent <agent> --model <tier-or-id> --budget 2.00 \
    --network allow-agent-only --dir <project> --out <new-outdir> "<self-contained task>"
```

- `--budget` applies to `claude` only (`agy`, `codex`, `cursor`/`grok` reject it).
- Long-lived sessions: `cvm spinup --name <n>`, `cvm run <n> "<task>"`, plus `cvm snapshot`, `cvm branch`, `cvm restore`.
- When wrapping a CLI that resolves sibling `lib/` relative to `$0`, use an `exec` wrapper script on `$PATH` rather than a symlink.
