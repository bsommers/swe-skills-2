---
name: producing-sboms
description: Use when producing or refreshing a Software Bill of Materials (SBOM), building a software inventory during planning or CI, examining a repository for packages and native libraries across ecosystems, or choosing SPDX vs CycloneDX output for compliance or release artifacts.
---

# Producing SBOMs

## Overview

An SBOM is a **machine-readable inventory** of what ships or builds: direct and transitive components, versions, and (when available) licenses and purls. Harness-agnostic (Claude Code, `agy`, Grok Build): run generators in the shell and write artifacts to the repo. It is not a vulnerability report — hand CVE/license triage to `dependency-audit` after the inventory exists.

Default formats: **CycloneDX JSON** (tooling/CI) or **SPDX JSON** (procurement/compliance). Prefer one format per consumer; emit both only when required.

## Modes

| Mode | When | Output |
|---|---|---|
| **Spec / plan inventory** | Architecture or contracts phase; before deps harden | Human inventory in the plan (`docs/plans/` or SPEC): ecosystems, expected packages, native libs, containers — mark `[UNKNOWN]` where unresolved (`writing-intent-briefs`) |
| **Repo examine** | "What do we depend on?" / audit prep / onboarding | Generate SBOM from the tree; summarize component counts by ecosystem |
| **Build / release** | CI, packaging, or `release` artifacts | Attach SBOM next to the binary/image; regenerate from the **same** lockfile/commit as the build |

## Procedure

1. **Detect surfaces** — manifests and lockfiles (`package.json`/`package-lock.json`/`pnpm-lock.yaml`/`yarn.lock`, `pyproject.toml`/`requirements*.txt`/`Pipfile.lock`/`poetry.lock`/`uv.lock`, `Cargo.toml`/`Cargo.lock`, `go.mod`/`go.sum`, `pom.xml`/`build.gradle*`, `Gemfile.lock`, `composer.lock`, `*.csproj`/`packages.lock.json`), vendored/`third_party` trees, C/C++ pkg-config or CMake `find_package` deps, container/base images, and git submodules.
2. **Choose generator** — Prefer a **multi-ecosystem** tool when several stacks coexist (`syft`, `cdxgen`). Use ecosystem-native generators when fidelity matters (e.g. feature-aware Rust). Commands: `references/ecosystem-generators.md`.
3. **Scope the BOM** — State product name/version, whether **dev/test** deps are included, and target platform/features when the build is selective. Omit secrets and private URLs from component metadata.
4. **Write artifacts** — e.g. `sbom.cdx.json` / `sbom.spdx.json` at repo root or under `dist/` / next to the release asset. Record generator name+version and git commit in the document or adjacent sidecar note.
5. **Verify** — Component count > 0 for non-empty projects; spot-check 2–3 known direct deps; if a validator exists (`cyclonedx-cli validate`, SPDX tools), run it. Claim only what the file contains (`making-verifiable-claims`).
6. **Wire CI (build mode)** — Generate on the release job from the locked tree; fail the job if generation fails when SBOM is a release gate. Do not commit stale SBOMs that disagree with the current lockfile unless the project treats them as checked-in policy with a refresh script.

## Boundaries

- **Inventory here; risk elsewhere.** After the SBOM exists, `dependency-audit` (or Grype/OSV against the BOM) owns CVE/license decisions.
- **Untrusted trees:** Generating via build-system plugins may execute package scripts — for unfamiliar repos, prefer lockfile-only scanners or finish `vetting-unfamiliar-repos` first.
- **Native / C libraries:** Record soname or pkg-config identity and version when known; mark `[UNKNOWN]` rather than inventing coordinates.
- **Spec mode does not fake versions.** Planned inventory lists intended packages; resolved versions wait for lockfiles or the first generate step.

## Common mistakes

- Treating `npm ls` / `pip freeze` paste as a standards SBOM.
- Generating from an unlocked or dirty tree for a release artifact.
- Mixing runtime and unbounded monorepo workspace members without stating scope.
- Skipping transitive deps or container base layers when those ship to users.
- Duplicating full CVE playbooks inside this skill instead of linking `dependency-audit`.
