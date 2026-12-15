---
name: using-local-tool-registry
description: Use when starting or optimizing planning, build, execution, cross-platform testing, or release cycles to discover and leverage locally installed engineering tools, VM sandboxes, cross-OS dev VMs, local CI runners, and static analyzers.
---

# Using the Local Tool Registry

## Overview

Before writing throwaway harness scripts, skipping cross-OS tests, or burning remote CI minutes, query the centralized **Local Tool Registry** (`scripts/tool-registry.py`). It indexes locally installed engineering tools, VM/container sandboxes, cross-OS dev VMs, local CI runners, and static analyzers across configured workspace roots so agent sessions can accelerate every lifecycle phase (`plan`, `build`, `execute`, `test`, `ci`, `release`). When you invent new helpers, persist and promote them with `capturing-reusable-tooling` (`scripts/repo-index.py`).

## Core Rules

1. **Query the registry at the start of planning, testing, and release.**
   ```bash
   # Recommend tools for the current task & phase
   python3 scripts/tool-registry.py recommend --task "<task description>" --phase test

   # Search by keyword, category, or lifecycle phase
   python3 scripts/tool-registry.py search vm --phase test
   python3 scripts/tool-registry.py list --available-only
   python3 scripts/tool-registry.py show <tool-name>
   python3 scripts/repo-index.py search <keyword>
   ```
2. **Match discovered local VMs and tools to the engineering lifecycle:**
   - **Planning & Code Intelligence (`plan`):** Use discovered graph/AST analyzers and benchmark suites to map dependencies and baselines before touching code.
   - **Isolated Execution, Sandboxing & Branching (`build`, `execute`):** Use a local sandbox runner (e.g., `cvm` via `running-agents-in-cvm`) for untrusted code, risky migrations, or parallel subagents inside isolated KVM/QEMU, Firecracker, Apple VZ, Seatbelt, Podman, or Docker sandboxes with snapshot/branch rollback.
   - **Cross-Platform OS Verification (`test`, `release`):** Use locally provisioned Windows, Linux distro, and BSD VMs discovered in the registry to verify OS-specific drivers (`designing-plugin-contracts`) and build cross-OS release binaries (`building-release-binaries`).
   - **Local CI & Security Gates (`ci`, `test`):** Use local workflow mirrors and SAST/SARIF analyzers discovered in the registry before pushing to hosted CI (`running-local-ci`).
3. **Keep the registry fresh (`update`).**
   - When new repositories or tools are cloned or installed, refresh the user-level index (`~/.local/share/swe-skills/tool-registry.json`):
     ```bash
     python3 scripts/tool-registry.py update
     # Pass --root <dir> (repeatable) or set SWE_SRC_ROOT for custom workspace roots
     ```

## Reference

- Complete CLI usage and tool-category discovery guide: `references/local-tools-and-vm-catalog.md`

## Common Mistakes

- **Skipping Windows/BSD/distro tests:** Marking cross-OS tests as "can only test in GitHub CI" when local VMs or sandboxes are registered.
- **Running risky commands on the host:** Executing destructive system/process tests directly on the host instead of inside an isolated sandbox or snapshot branch.
- **Hardcoding machine-specific paths or private repo URLs:** Always discover tools via `scripts/tool-registry.py` or `command -v` rather than baking personal checkout paths into committed skills (`keeping-repos-portable`).
