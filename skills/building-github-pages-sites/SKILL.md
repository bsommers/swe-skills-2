---
name: building-github-pages-sites
description: Use when creating, styling, or deploying an accompanying GitHub Pages showcase and documentation site for a repository, syncing it with README and docs/ content, or configuring GitHub Actions / docs/ publishing.
---

# Building GitHub Pages Sites

## Overview

An accompanying GitHub Pages site turns a repository's documentation, architecture diagrams, and interactive examples into a browsable web showcase. Build a fast, zero-dependency (or static-artifact) site in `docs/index.html` (with `docs/.nojekyll`) that stays synchronized with `README.md` and `docs/`.

## Core Rules

1. **Zero-friction publishing layout (`docs/index.html` + `docs/.nojekyll`).**
   - Place the landing page at `docs/index.html` and add an empty `docs/.nojekyll` file so GitHub Pages serves `docs/assets/`, `docs/diagrams/`, and underscored files directly without Jekyll preprocessing failures.
   - If a build step is used, add `.github/workflows/pages.yml` using `actions/upload-pages-artifact` and `actions/deploy-pages` pinned cleanly (`hardening-ci-workflows`).
2. **Cohesive visual design (`showcasing-graphics-in-docs` & `designing-logos-and-icons`).**
   - Default to a **futuristic obsidian-black background (`#050811`) with a light-blue neon cyber grid (`#00e5ff` / `#38bdf8`)** unless the user specifies another theme.
   - Include CSS grid background overlays, glowing HUD cards, high-contrast typography, responsive mobile/desktop breakpoints, and `prefers-reduced-motion` support.
   - **HUD theme / skin selector (when the hub has more than one look):** monospace `// LABEL` tabs that set `html[data-skin]`, persist via `localStorage`, FOUC-guard in `<head>`, and optional `site-skin-change` for demos. Ship `references/style-selector.js` → `docs/assets/js/style-selector.js`; follow `references/hud-style-selector.md`. Align skin ids with any in-app theme map so playground and Pages stay in sync.
3. **Required site sections:**
   - **Hero Header:** Brand logo (`assets/logo.svg`), concise value proposition, live version & capability counters, quick-install copy button, and direct links to the GitHub repo and User Manual.
   - **Visual Architecture & Graphic Examples Showcase:** Interactive gallery displaying the rendered SVG/PNG diagrams (`rendering-graphic-examples`) with zoom/preview and explanations.
   - **Interactive Capability / Skill Explorer:** Live search input and category filter pills so visitors can filter all skills, CLI commands, or `/eng` shortcuts instantly.
   - **Runnable Examples & Quickstart:** Copy-pasteable terminal recipes with one-click copy buttons.
   - **Documentation Hub Cards:** Direct links to `purpose.md`, `architecture.md`, `running.md`, `how-to.md`, `EVIDENCE.md`, `TESTING.md`, and `usermanual/`.
   - **Full-fidelity Markdown render (required):** The hub renders every `.md` **on the Pages site** the way github.com does, not only as links. Ship the TypeScript viewer `references/md-viewer.ts`, bundled with esbuild into `docs/assets/js/md-viewer.js` with pinned dependencies and no runtime CDN. It must render all of the following: GFM tables, task lists and strikethrough; GitHub heading anchors and a TOC; footnotes; `> [!NOTE]` alerts; highlighted code with copy buttons; Mermaid; KaTeX math; front matter; and sanitized raw HTML (`<details>`, `<kbd>`, `<img width>`). Sanitize with DOMPurify before inserting into the DOM, and run Mermaid after sanitizing. Rewrite relative `.md` links to `?doc=` deep links, resolve images against the `.md` file's own directory, and send `../` paths outside the site to GitHub blob URLs.
   - **Raw Markdown link (required):** Every hub entry and the viewer toolbar expose **View raw** (`raw.githubusercontent.com`), **Download .md** (`download` attribute), View on GitHub, and Copy Markdown. Nobody should need View Source.
   - **Prove fidelity:** Run the headless smoke test against `references/md-fidelity-fixture.md`, covering every element plus an XSS and path-traversal check. Do not claim "renders Markdown" from a plain-paragraph doc.
4. **Bidirectional linking & metadata.**
   - Link to the GitHub Pages site (`docs/index.html` / live Pages URL) from the root `README.md` and `docs/README.md`.
   - Include `<link rel="icon" type="image/svg+xml" href="assets/icon.svg">` and OpenGraph meta tags (`og:title`, `og:description`, `og:image` pointing to `assets/logo.png`).
5. **Single-source synchronization (`keeping-docs-in-sync`).**
   - Derive skill counts, version numbers, and catalog entries from the repository manifests and `skills/` directory, and verify in automated tests that `docs/index.html` has no broken relative asset links (including `assets/js/md-viewer.js` when present).

## Reference

- Complete HTML5/CSS/JS neon-grid GitHub Pages template and link-checker snippet: `references/github-pages-template.md`
- Markdown viewer coverage contract, build, host markup, CSS and smoke test: `references/markdown-viewer.md`. The source is `references/md-viewer.ts`, and the test document is `references/md-fidelity-fixture.md`.
- Multi-skin HUD tabs: `references/hud-style-selector.md` and portable `references/style-selector.js`.

## Common Mistakes

- **Missing `docs/.nojekyll`:** GitHub Pages runs Jekyll by default, which silently ignores directories or files starting with `_` and can break relative paths.
- **Broken relative asset paths:** Using `/docs/assets/logo.svg` instead of `assets/logo.svg` inside `docs/index.html` breaks when served from `https://<user>.github.io/<repo>/`.
- **Static wall of text:** Copying `README.md` verbatim without interactive search, category filters, or visual showcase cards.
- **Raw-only docs hub:** The hub links `.md` files with no in-page renderer and no View raw or Download control. GitHub Pages is not a Markdown viewer by itself.
- **"Plain marked" viewer:** Plain `marked` plus DOMPurify leaves Mermaid blocks as code, alerts as blockquotes and `$$` as literal text. It also breaks images in subfolder docs. Use the full pipeline in `md-viewer.ts`.
- **Chrome-only skins:** Changing `data-skin` without matching CSS variables, or using a different `localStorage` key on hub vs playground on the same origin, so demos and Pages diverge.
