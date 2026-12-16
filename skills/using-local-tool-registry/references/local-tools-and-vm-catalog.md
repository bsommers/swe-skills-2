# Local Tool Registry & Category Discovery Reference

## 1. CLI Commands (`${SKILL_DIR}/scripts/tool-registry.py`)

If the script is unavailable (e.g. prompt-only session), inspect `command -v` and `$SWE_SRC_ROOT` directly.

| Command | Purpose |
|---|---|
| `python3 ${SKILL_DIR}/scripts/tool-registry.py update` | Scans configured workspace roots (`$SWE_SRC_ROOT` or `--root <dir>`), merges curated entries, and writes `~/.local/share/swe-skills/tool-registry.json`. |
| `python3 ${SKILL_DIR}/scripts/tool-registry.py update --write-seed` | Also refreshes the portable repository seed catalog (`docs/tool-registry.seed.json`). |
| `python3 ${SKILL_DIR}/scripts/tool-registry.py recommend --task "..."` | Scores and recommends the best local tools/VMs for a free-text task and `--phase`. |
| `python3 ${SKILL_DIR}/scripts/tool-registry.py search <terms>` | Ranked search across tool names, tags, categories, lifecycle phases, and entrypoints. |
| `python3 ${SKILL_DIR}/scripts/tool-registry.py list --available-only` | Lists all tools verified present on the current machine. |
| `python3 ${SKILL_DIR}/scripts/tool-registry.py show <name>` | Prints full entrypoints, supported platforms, and tags for one tool. |

## 2. Tool Categories by Lifecycle Phase

Query any category with `python3 ${SKILL_DIR}/scripts/tool-registry.py search --category <category>` or `list --available-only`:

| Category | Lifecycle Phase | Typical Role & Discovery Check |
|---|---|---|
| `vm-sandbox` | `build`, `execute`, `test` | Isolated container/devcontainer/microVM/KVM sandboxes (`running-agents-in-sandboxes`). |
| `cross-platform-vm` | `test`, `release` | Local Windows, Linux distro, and BSD guest VMs for native compiler, driver, and portability verification. |
| `local-ci` | `ci`, `test` | Local CI workflow mirrors (e.g. `act`, container runners) and disposable self-hosted runners (`running-local-ci`). |
| `static-analysis` | `plan`, `test`, `ci` | Local SAST, taint analysis, and SARIF security gates. |
| `benchmark-eval` | `plan`, `test` | Synthetic vulnerability corpora, AST complexity, and statistical reproducibility suites. |
| `cli-automation` | `build`, `execute` | Headless CLI wrappers for desktop, media, CAD, and developer tools. |
| `code-intelligence` | `plan`, `review` | Dependency graph, symbol call-path, and knowledge-graph indexers. |
