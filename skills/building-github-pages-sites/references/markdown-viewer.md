# Full-Fidelity Markdown Viewer for the Documentation Hub

GitHub Pages serves `.md` files as plain text. A docs hub has to render them the way github.com does, and also hand over the raw file. `md-viewer.ts` in this folder is the full source. It was verified in headless Chrome against `md-fidelity-fixture.md`; see the smoke test below.

## What "faithful" means: the coverage contract

| Element | Library / mechanism |
|---|---|
| GFM tables (alignment), task lists, strikethrough, autolinks | `marked` (`gfm: true`) |
| Heading anchors with GitHub slugs, plus on-page TOC | `marked-gfm-heading-id` (`getHeadingList()`) |
| Footnotes `[^1]` | `marked-footnote` |
| Alerts `> [!NOTE]` / TIP / IMPORTANT / WARNING / CAUTION | `marked-alert` (SVG icons, so sanitize with the SVG profile) |
| Fenced code with syntax highlighting and a Copy button | `marked-highlight` + `highlight.js/lib/common` |
| ```` ```mermaid ```` diagrams | custom `code` renderer → `<pre class="mermaid">` → `mermaid.run()` **after** sanitizing, `securityLevel: "strict"`, lazy `import()` |
| Math `$…$`, `$$…$$` | `marked-katex-extension` + `katex.min.css` + fonts (MathML profile) |
| YAML front matter | stripped and shown as a table, as GitHub does |
| Raw HTML: `<details>`, `<kbd>`, `<sub>`, `<sup>`, `<img width>`, `<picture>` | kept by DOMPurify `ADD_TAGS`/`ADD_ATTR` |
| `<script>`, `on*=`, `javascript:` URLs, `<iframe>`, `<style>`, `<form>` | removed by DOMPurify, which must run **before** DOM insertion |
| Relative `.md` links | rewritten to `?doc=<path>#anchor` and opened in the viewer, with history push/pop |
| Relative images / `srcset` | resolved against the **.md file's directory**, not `index.html` |
| Links above the Pages root (`../src/x.rs`) | rewritten to `github.com/OWNER/REPO/blob/BRANCH/...` (images → `raw.githubusercontent.com`) |
| Path traversal `?doc=../../x.md`, schemes, absolute paths | rejected by `normalizeDocPath` |

Leave none of these to "plain marked". Earlier hubs that only ran `marked` plus DOMPurify showed Mermaid blocks as code, alerts as plain blockquotes, `$$` as literal text, and broke every relative image inside a subfolder.

## Raw Markdown controls (required on every document)

Toolbar ids that `md-viewer.ts` fills in on each open:

- `#md-raw`: **View raw** → `https://raw.githubusercontent.com/OWNER/REPO/BRANCH/docs/<path>`, or the same-origin path when `data-repo` is empty.
- `#md-download`: **Download .md** → same-origin `<path>` with `download="<name>.md"`.
- `#md-github`: **View on GitHub** (blob URL).
- `#md-copy`: **Copy Markdown** (the source text that was fetched).

Hub cards also carry a sibling raw link: `<button data-md="purpose.md">Purpose</button> <a href="purpose.md" download>raw</a>`. Never nest an `<a>` inside another `<a>`.

## Build: TypeScript, bundled, pinned, no CDN at runtime

Keep the source at `site-src/md-viewer.ts`, or `docs/assets/js/src/` if the repo has no frontend dir. Bundle with esbuild so that versions live in a lockfile and the page works offline and under a strict CSP:

```bash
npm i -D typescript esbuild
npm i marked@15 marked-gfm-heading-id@4 marked-footnote@1 marked-alert@2 marked-highlight@2 \
      highlight.js@11 marked-katex-extension@5 katex@0.16 dompurify@3 mermaid@11
npx tsc --noEmit -p .        # strict, lib: ES2022 + DOM, moduleResolution: Bundler
npx esbuild site-src/md-viewer.ts --bundle --format=esm --splitting --minify --target=es2022 \
  --outdir=docs/assets/js --entry-names=md-viewer --chunk-names=chunks/[name]-[hash]
cp node_modules/katex/dist/katex.min.css docs/assets/css/ && cp -r node_modules/katex/dist/fonts docs/assets/css/
cp node_modules/highlight.js/styles/github-dark.min.css docs/assets/css/hljs.css
```

Measured: the entry is about 227 KB minified. Mermaid sits in split chunks of about 3.6 MB that load only when a document has a diagram. Commit the built `docs/assets/js/` output, or build it in `pages.yml` before `upload-pages-artifact` (see `hardening-ci-workflows` for pinning). A no-build fallback is acceptable only for tiny sites: the same module in JS, importing exact-version `https://cdn.jsdelivr.net/npm/<pkg>@<x.y.z>/+esm` URLs.

## Host markup and styling

```html
<link rel="stylesheet" href="assets/css/github-markdown-dark.css"> <!-- github-markdown-css, vendored -->
<link rel="stylesheet" href="assets/css/hljs.css">
<link rel="stylesheet" href="assets/css/katex.min.css">
<section id="md-viewer" hidden data-repo="OWNER/REPO" data-branch="main" data-docs-root="docs/">
  <header class="md-toolbar">
    <span id="md-title"></span>
    <a id="md-raw" target="_blank" rel="noopener">View raw</a>
    <a id="md-download" download>Download .md</a>
    <a id="md-github" target="_blank" rel="noopener">View on GitHub</a>
    <button id="md-copy" type="button">Copy Markdown</button>
  </header>
  <nav id="md-toc" aria-label="On this page"></nav>
  <article id="md-body" class="markdown-body"></article>
</section>
<script type="module" src="assets/js/md-viewer.js"></script>
```

```css
.markdown-body li:has(> input[type=checkbox]) { list-style: none; }   /* GitHub hides task bullets */
.markdown-body pre { position: relative; }
.md-copy-code { position: absolute; top: .5rem; right: .5rem; }
.markdown-body pre.mermaid { background: transparent; text-align: center; }
.md-error { color: #f87171; }
```

To fit the neon theme, override only the `github-markdown-css` custom properties (`--bgColor-default`, `--fgColor-accent`). Do not restyle individual elements, because that drifts from GitHub's look.

## Verification: headless smoke test (run in CI or before publishing)

Copy `md-fidelity-fixture.md` into `docs/`, plus its two link targets: `docs/guide/intro.md` (with a `## Step two` heading) and any `docs/img/dot.svg`. Then serve `docs/` over HTTP (`fetch` fails on `file://`), and load `index.html?doc=md-fidelity-fixture.md` in Playwright/Chromium. Wait for `pre.mermaid svg`, then assert inside `#md-body`:

- `table.front-matter tr` ≥ 1, `th[align]` (or `th[style]`) ≥ 3, `del`, `kbd`, `sub`, `input[type=checkbox][disabled]` = 2
- `.markdown-alert-warning svg`, `section[data-footnotes] li`, `code.language-python span.hljs-keyword`
- `pre.mermaid svg`, `.katex-display`, `math`, `details summary`, `button.md-copy-code`
- **zero** `script`, `[onerror]`, `a[href^="javascript"]`, `window.PWNED` undefined, and no `pageerror` or `dialog` events
- the `Guide` link has href `?doc=guide%2Fintro.md#step-two`, and clicking it then going back restores the fixture
- the `source` link points at `github.com/.../blob/main/src/main.rs`
- `?doc=../../etc/passwd.md` leaves `#md-viewer` hidden
- `#md-raw` is a `raw.githubusercontent.com` URL, and `#md-download[download]` is set

Pure helpers (`normalizeDocPath`, `resolveRelative`, `splitFrontMatter`, `renderMarkdown`) are exported for unit tests under jsdom or happy-dom.
