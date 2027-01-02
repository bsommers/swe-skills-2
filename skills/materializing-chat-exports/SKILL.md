---
name: materializing-chat-exports
description: Use when turning AI chat or design exports (.zip bundles, markdown specs, raw image downloads, or external cloud sheet/doc links) into clean, split, offline-reproducible Git repositories.
---

# Materializing Chat Exports

## Overview

Chat and design exports arrive as tangled bundles: monolithic transcripts, numbered `images/image-N.*` blobs, mixed PNG/WebP/GIF attachments, and live cloud links that rot or require auth. Turn them into deterministic, self-contained repositories through scripted ingestion rather than manual copying.

## Workflow

1. **Quarantine raw intake.** Drop original `.zip` archives, watermarked downloads, and full transcripts under an ignored `raw-inputs/` directory. Commit only curated assets, compact runtime copies, and manifests.
2. **Deduplicate and perceptually match media.** Hash files by SHA-256 first to collapse exact duplicates. When matching exported `images/image-N.*` files or `.gif` previews against higher-resolution PNG/WebP originals whose alpha channels differ, composite RGBA onto neutral mid-gray (`#808080`) before computing perceptual hashes or pixel distance; naive RGB comparison misfires on transparent backgrounds.
3. **Split specs and rewrite links mechanically.** Break monolithic markdown specs into focused topical documents under `docs/`. Rewrite every relative image and cross-document link with a script driven by the asset manifest—never hand-edit dozens of paths. Run an automated verifier confirming zero broken links and zero unreferenced orphan assets.
4. **Materialize external cloud references offline.** Replace brittle links to cloud spreadsheets, design tokens, or shared asset folders with local, regenerable artifacts:
   - Spreadsheets → deterministic generator script emitting `.xlsx`, `.csv`, `.json`, and `.md` views (`engineering-for-determinism`).
   - Style/palette specs → canonical JSON token file consumed by code and docs.
   - Cloud folders → local asset manifest with SHA-256 checksums.
   Keep original external URLs only as provenance metadata, never as runtime or build dependencies.
5. **Enforce pre-commit portability hygiene.** Before committing (`keeping-repos-portable`), verify:
   - CLI `argparse` defaults derive from `Path(__file__).resolve().parents[N]`, never hardcoded user paths.
   - Generated JSON indexes and manifests store repo-relative POSIX paths.
   - `raw-inputs/` is listed in `.gitignore`, and a clean-tree grep finds zero `/home/`, `/Users/`, or host-specific paths.

## Common mistakes

- Comparing PNG and WebP exports directly without compositing alpha onto mid-gray, causing false mismatches or wrong pairings.
- Committing multi-megabyte raw zip exports alongside sliced runtime assets instead of isolating `raw-inputs/`.
- Splitting markdown specs by hand and leaving broken `images/image-N.*` references behind.
- Treating external spreadsheet or cloud-folder URLs as live source of truth instead of generating reproducible offline tables and manifests.
- Leaving absolute ingestion paths inside generated manifests or script CLI defaults.
