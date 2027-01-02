---
name: bootstrapping-new-repos
description: Use when taking one or more new repositories from an empty directory to published GitHub repos complete with layout, community hygiene, brand logos, SVG/PNG diagrams, docs, GitHub Pages, verified initial commit, and cross-linked companion READMEs.
---

# Bootstrapping New Repos

## Overview

Ship every new repository on day one as a complete, verified, published GitHub project rather than a bare code dump. Run each step in order and repeat identically for every repo in a multi-repo suite.

## End-to-End Procedure

1. **Scaffold layout and hygiene.** Apply `scaffolding-new-projects` to create `src/`, `tests/`, `docs/`, `input/`, `output/`, `.gitignore`, and a composable verification runner. Add community and governance files (`LICENSE`, `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, issue/PR templates, Dependabot) per `establishing-github-hygiene`, and agent readiness metadata per `preparing-repos-for-agents`.
2. **Generate cohesive visual assets.** Create a hero banner (`docs/assets/logo.svg` and `.png`), square icon (`assets/logo.svg` and `.png`), and category icons with `designing-logos-and-icons`. Render architecture and workflow diagrams as both self-contained `.svg` and rasterized `.png` files via `rendering-graphic-examples`. Validate XML structure, PNG headers, and contrast at small sizes.
3. **Write docs and GitHub Pages.** Author `README.md` linking the hero logo, diagrams, quickstart, docs, and community files. Add `docs/GETTING_STARTED.md`, `docs/architecture.md`, and `docs/how-to.md`. Build an accompanying showcase site at `docs/index.html` with `docs/.nojekyll` using `building-github-pages-sites`, and verify every relative image and document link resolves.
4. **Initialize git and verify locally.** Run `git init -b main`. Audit `.gitignore`, staged file paths, and diffs for stray artifacts, secrets, or hardcoded machine paths. Execute the repo verification gate (`layered-verification-gates`) and confirm all checks pass, then make a clean initial commit following `committing-and-releasing-cleanly`.
5. **Create public GitHub repo and push.** Confirm remote creation is authorized, then publish with:
   ```bash
   gh repo create <owner>/<repo> --public --source=. --remote=origin --push
   gh repo edit <owner>/<repo> --description "<summary>" --add-topic "<topic>"
   ```
   Verify remote `HEAD` matches local `HEAD` and spot-check rendered `README.md` links and images on GitHub.
6. **Repeat and cross-link companion repos.** For multi-repo projects, run steps 1–5 identically for each repository. Apply `curating-github-repos` to keep boundaries crisp and add a companion table or links section to every `README.md` pointing to sibling repos.

## Common mistakes

- Pushing source code before community files, visuals, docs, or GitHub Pages exist.
- Creating a GitHub remote or changing repo visibility without explicit confirmation.
- Shipping `.svg` assets without `.png` counterparts or with broken relative links.
- Forgetting `docs/.nojekyll` when publishing static docs through GitHub Pages.
- Leaving `README.md` quickstarts or verification gates unrun before the initial commit.
- Failing to cross-link companion repositories in multi-repo projects.
