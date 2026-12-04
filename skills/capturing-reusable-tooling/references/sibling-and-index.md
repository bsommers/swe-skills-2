# Sibling repos and configurable index

## Config resolution

| Field | Order (first wins) |
|---|---|
| `owner` | `--owner` → `SWE_REPO_INDEX_OWNER` → `~/.config/swe-skills/repo-index.json` → `docs/repo-index.defaults.json` → `gh api user` login |
| `src_root` | `--src-root` → `SWE_SRC_ROOT` → user config → library defaults → `~/src` |
| `host` | `--host` → `SWE_REPO_INDEX_HOST` → user/config defaults → `github.com` |

Example user config:

```json
{
  "host": "github.com",
  "owner": "your-user-or-org",
  "src_root": "~/src"
}
```

Commands:

```bash
python3 scripts/repo-index.py config
python3 scripts/repo-index.py list
python3 scripts/repo-index.py search "sbom cyclonedx"
python3 scripts/repo-index.py missing
python3 scripts/repo-index.py local
python3 scripts/tool-registry.py update
```

## When to keep tooling in-repo

- Tied to this product's schemas, secrets shape, or deploy topology.
- One consumer forever; extraction cost exceeds reuse value.
- Thin wrapper that only calls an already-indexed external tool.

## When to create a sibling under `$SWE_SRC_ROOT`

- Second repo (or clear second consumer) needs the same capability.
- The helper is a product of its own: CLI name, README, tests, version.
- Keeping it nested would force unrelated clone/CI weight on this repo.
- License or release cadence should diverge from the current project.

## Sibling recipe

1. Confirm no remote/local match via `repo-index.py search` and `tool-registry.py search`.
2. Ask before creating a GitHub remote.
3. `mkdir` under `$SWE_SRC_ROOT`, then `scaffolding-new-projects` + `building-small-cli-tools`.
4. Document how consumers find it (registry entry, install path with `~`, or package name) — never absolute `/home/...` paths.
5. `python3 scripts/tool-registry.py update` from the skills checkout that owns the registry.

## Boundaries

- `using-local-tool-registry` = find existing local VMs/analyzers/CLIs.
- This skill = capture what you invent + consult remote index + promote siblings.
- Do not auto-clone the entire remote index; search and fetch what the task needs.
