---
name: capturing-reusable-tooling
description: Use when planning or building features that invent helpers, harnesses, generators, or scripts; when tempted to leave tooling only in chat or a throwaway path; when deciding whether a capability belongs in a sibling repo under the local src root; or when consulting a configurable remote repo index before reinventing.
---

# Capturing Reusable Tooling

## Overview

**Hard rule:** while specifying, planning, and building, **save tooling you create**. Learn and reuse first; invent second; promote general capabilities to sibling repos when they outgrow the current tree. Harness-agnostic (Claude Code, `agy`, Grok Build): disk + forge CLI (`gh`, `glab`, `tea`) + shell.

Companion: discover already-indexed local VMs/CLIs via `using-local-tool-registry`. Shape new CLIs with `building-small-cli-tools`; new repos with `scaffolding-new-projects`; product-level repo splits (core vs. examples, datasets, SDKs, plugins) and lifecycle curation with `curating-github-repos`.

## Hard rules

1. **Consult the index before inventing.** Remote owner index + local siblings + tool registry. Do not reinvent a converter, sandbox wrapper, or CI helper that already exists.
2. **Persist every reusable helper on disk in the same change.** Scripts under `scripts/` (or `tools/`), with `--help`, exit codes, and at least one failure-path test. Chat-only snippets and `/tmp` one-offs are not done.
3. **Promote when the capability is general.** If others (or a future repo) would need the same tool, create a **sibling checkout** under `$SWE_SRC_ROOT` (default `~/src`), not a nested private copy. Ask before creating a remote repo (`gh repo create`, `glab repo create`) or pushing (`committing-and-releasing-cleanly`).
4. **Refresh discovery after capture.** Run `python3 ${TOOL_REGISTRY_SKILL_DIR}/scripts/tool-registry.py update` (via `using-local-tool-registry`, or inspect `$SWE_SRC_ROOT` manually) so the next session finds it.

## Procedure (plan → build)

1. **Resolve index config** — `python3 ${SKILL_DIR}/scripts/repo-index.py config` (owner/host/src_root). Override with `--owner`, `SWE_REPO_INDEX_OWNER`, `SWE_SRC_ROOT`, or `~/.config/swe-skills/repo-index.json` (manual fallback: inspect `$SWE_SRC_ROOT` and `gh api user` / forge CLI directly).
2. **Search before design** — `python3 ${SKILL_DIR}/scripts/repo-index.py search "<capability>"` and `python3 ${TOOL_REGISTRY_SKILL_DIR}/scripts/tool-registry.py recommend --task "..." --phase plan|build` (or `ls` `$SWE_SRC_ROOT` + forge repo list). Prefer clone/adapt over rewrite.
3. **Name the tooling in the plan/spec** — Under global constraints or tasks: path, purpose, in-repo vs sibling, verify command (`planning-with-contracts`).
4. **Build the tool as a first-class deliverable** — Same PR/phase as the feature that needs it when practical; never "we'll clean the script up later."
5. **Decide home** — In-repo if project-specific; sibling under `$SWE_SRC_ROOT/<name>` if reusable across repos (criteria in `references/sibling-and-index.md`). Scaffold the sibling; wire the consumer via path, submodule policy, or documented install — keep paths portable (`keeping-repos-portable`).
6. **Close the loop** — Registry update; mention the tool in README or `docs/`; hand off path in `docs/CHECKPOINT.md` if the session ends mid-promotion.

## Common mistakes

- Shipping the feature while leaving the helper as a pasted shell block or an ignored scratch file.
- Skipping the remote/local index and rebuilding a sibling capability from memory.
- Nesting a second product inside the current repo instead of a sibling under the src root.
- Hardcoding another operator's GitHub login or absolute machine paths into committed skill/docs text.
- Creating remotes or pushing without an explicit ask.
