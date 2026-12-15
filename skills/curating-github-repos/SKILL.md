---
name: curating-github-repos
description: Use when creating, structuring, splitting, or curating GitHub repositories — deciding whether to keep code together or split core code from large examples, assets, datasets, plugins, or SDKs; migrating subtrees safely; or maintaining repo metadata, lifecycle states, and contributor routing.
---

# Curating GitHub Repositories

## Overview

Repository boundaries shape clone speed, CI cost, release cadence, and contributor onboarding. Default to **one repo while components evolve in lockstep**; split only when measurable friction outweighs cross-repo coordination cost. Pair with `scaffolding-new-projects` (directory layout), `establishing-github-hygiene` (community files and branch protections), and `capturing-reusable-tooling` (promoting internal scripts).

## 1. Keep-Together vs. Split Decision

| Keep in one repo when… | Split into a companion repo when… |
|---|---|
| Changes routinely span both trees in one PR | **Clone / asset weight:** large examples, media, datasets, or binaries bloat clones |
| Shared internal types or APIs break frequently | **CI / toolchain mismatch:** heavy optional runtimes slow core PR gates |
| Examples are small and serve as core smoke tests | **Cadence / license divergence:** independent SemVer releases or distinct licenses |
| One contributor pool and `CODEOWNERS` rule apply | **Audience / permission boundary:** external plugins, cookbooks, or separate maintainers |

- **The Examples Rule:** Keep **1–3 minimal, smoke-tested examples** inside the core repository so core CI proves the public API works end to end. Move large galleries, multi-service demos, heavy media assets, and community cookbooks into `<project>-examples` (or `<project>-cookbook`).
- Detailed split-vs-keep matrix and checklists live in `references/topology-and-curation-guide.md`.

## 2. Creating & Splitting Safely

1. **Confirm before creating or archiving remotes:** Always confirm visibility, naming, `gh repo create`, org settings, or `gh repo archive` (`committing-and-releasing-cleanly`).
2. **Preserve history when contributors care:** Extract subtrees with `git filter-repo` (preferred) or `git subtree split` instead of copy-paste drops; if starting fresh, record the source repo and origin commit SHA in the new `README.md`.
3. **Pin compatibility across split repos:** Companion repos (`-examples`, `-plugins`, `-sdk`) must pin a released core tag/version (or publish a compatibility table) and run scheduled or release-triggered CI against core releases so demos do not silently rot.
4. **Route contributors cleanly:** Update `README.md`, `CONTRIBUTING.md`, and `.github/ISSUE_TEMPLATE/config.yml` in both repos with a repository map explaining where issues and PRs belong. Equip each repo with its own `docs/GETTING_STARTED.md` or `## Getting Started` (`getting-started`, `writing-user-guides`).

## 3. Ongoing Curation & Lifecycle

- **Discoverability metadata:** Keep a concise description, consistent GitHub topics, homepage/docs link, predictable naming (`<project>`, `<project>-examples`, `<project>-<lang>`), and curated pinned repos.
- **Explicit lifecycle states:** Mark every repository as `active`, `experimental`, `maintenance-only`, or `archived`. Before archiving, add a status banner, successor link, and final release tag to `README.md`, and close or redirect open issues.
- **Periodic audit:** Check for repo bloat, unverified examples, or premature multi-repo sprawl during repository health reviews (`reviewing-repo-health`).

## Common mistakes

- Splitting tightly coupled modules prematurely and paying a two-PR tax on every API change.
- Moving *all* examples out of core, leaving core with no smoke-tested usage example.
- Letting `<project>-examples` float against core `main` with no CI until demos break.
- Extracting files without updating links, issue routing, or recording origin provenance.
- Leaving deprecated repos unarchived with active-looking READMEs.
