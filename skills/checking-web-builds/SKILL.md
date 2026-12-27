---
name: checking-web-builds
description: Use when a web front end's production build (dist/, build/, out/) is about to ship or be served, after changing a bundler config, dependency or code split, when a bundle grows or a lazy chunk loads up front, or when a build might contain secrets, source maps, development code or missing files.
---

# Checking Web Builds

## Overview

A build that exits 0 can still ship a development bundle, an API key, or a page that points at a missing file. Check the output folder itself, because that is what users get.

## Run it

```bash
npm run build
node ${SKILL_DIR}/scripts/build-check.mjs dist --lazy charts
```

It needs Node 20 or later and no packages. Exit code: 0 pass, 1 problems, 2 could not run. `--help` lists the options.

| Check | Finds |
|---|---|
| `secret` | API keys, tokens and private keys; the value is never printed |
| `home-path` | paths from the build computer |
| `source-map` | shipped maps, which expose the original source |
| `dev-leftover` | React development code, the Vite dev client, localhost addresses |
| `missing-file` | references to files that are not in the build |
| `third-party` | hosts the page loads from; accept each with `--allow-host` |
| `too-big`, `grew` | gzipped size over a limit, or over an earlier `--json` report |
| `not-lazy` | an optional chunk that loads up front, or was merged into the main file |
| `html` | missing doctype, language, viewport or title |

## Rules

1. **Treat a found secret as leaked.** Rotate it, then remove it. Variables with a public prefix such as `VITE_` or `NEXT_PUBLIC_` are copied into the bundle by design.
2. **Name every optional feature with `--lazy`.** One ordinary import elsewhere silently pulls a lazy chunk into the first load.
3. **Set size limits from a measurement** (`sizing-limits-from-measurement`). Save a report with `--json`, commit it, and compare with `--baseline`. Update it on purpose, with a reason.
4. **Put it in the gate** straight after the build (`layered-verification-gates`), so it checks the same files that ship.
5. **Then open the built app**, not the dev server, with `sweeping-web-uis`. Wrong base paths and missing polyfills only show there.

## Limits

It reads references in HTML, CSS and `import` statements. It does not see file names assembled at run time, server-rendered pages, or known-vulnerable packages (`dependency-audit`). It matches well-known key formats only, so a pass does not prove that no secret is present.

## Common mistakes

- Checking the dev server and assuming the build is the same.
- Raising a size limit to pass without finding what grew.
- Reporting raw size when users download gzipped files, or the reverse.
- Deleting a source map but leaving the comment that points to it.
