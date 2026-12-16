# GitHub Repository Topology & Curation Guide

## 1. Split-vs-Keep Matrix by Artifact Type

| Artifact | Default Home | Split Signal | Companion Naming & Coupling |
|---|---|---|---|
| **Core library / CLI + smoke examples** | Same repo | Keep 1–3 minimal smoke-tested examples in core always | `examples/` tested by the project gate (`scripts/verify.sh` by convention) |
| **Large examples, demos, cookbooks, media** | Split when heavy | Clone size, binary/media assets, or optional frameworks slow core CI | `<project>-examples`; pin core release tag + scheduled CI |
| **Datasets, benchmarks, large fixtures** | Split early | >50–100 MB assets, LFS churn, or distinct dataset licensing | `<project>-benchmarks` / `<project>-datasets`; pin schema version |
| **Plugins, extensions, drivers** | Keep until 3+ or external | External maintainers, separate release cycle, or heavy deps | `<project>-plugins` or per-plugin repo; test against driver contract |
| **Language SDKs / bindings** | Split when native toolchains diverge | Distinct package registries (`PyPI`, `crates.io`, `npm`) and CI matrices | `<project>-<lang>`; pin core API spec/version |
| **Docs / GitHub Pages showcase** | Keep in `docs/` (`building-github-pages-sites`) | Only split for multi-repo org portals | `<org>.github.io` or `<project>-docs` |
| **Internal scripts / helpers** | `scripts/` or sibling (`capturing-reusable-tooling`) | Second consumer or standalone CLI product | Sibling checkout under `$SWE_SRC_ROOT` |

## 2. History-Preserving Extraction Checklist

1. **Freeze & tag:** Ensure core `main` is green (project verify gate, e.g. `scripts/verify.sh`) and record the source commit SHA.
2. **Extract history:** Run `git filter-repo --path <subdir>/ --path-rename <subdir>/:` in a fresh clone (or `git subtree split --prefix=<subdir> -b <branch>`).
3. **Scaffold & harden:** Apply `scaffolding-new-projects`, `establishing-github-hygiene`, and `getting-started` (`docs/GETTING_STARTED.md`) in the extracted repo.
4. **Pin compatibility:** Lock the companion repo's dependency manifest to a released core tag/version and add CI verification against core releases.
5. **Update core & routing:** Replace `<subdir>/` in core with a short pointer `README.md` (or link in root `README.md`), update `.github/ISSUE_TEMPLATE/config.yml`, and verify both repos in clean environments (`HOME=$(mktemp -d) ./scripts/verify.sh`).

## 3. Cross-Repo Maintainer & Contributor Routing Template

Add a concise table to `README.md` and `CONTRIBUTING.md` in each repository:

```markdown
## Repository Map

| Repository | Owns | File issues / PRs here for… | Compatibility |
|---|---|---|---|
| `<project>` | Core library, CLI, 1–3 smoke examples | Core bugs, API changes, core docs | SemVer `vX.Y.Z` |
| `<project>-examples` | Full-stack demos, large assets, recipes | Example bugs, new showcase demos | Pinned to `<project> vX.Y` |
```

## 4. Repository Lifecycle & Archiving Checklist

- **Metadata:** Set GitHub description, lowercase topics, homepage URL, and social preview (`designing-logos-and-icons`).
- **States:** Label README status clearly (`Experimental`, `Active`, `Maintenance-only`, or `Archived`).
- **Pre-archive steps (confirm before running `gh repo archive`):**
  1. Add an archive banner at the top of `README.md` naming the successor repository or replacement.
  2. Cut or note the final release tag and ensure security reporting instructions stay clear.
  3. Redirect or close stale issues/PRs politely, then run `gh repo archive OWNER/REPO`.
