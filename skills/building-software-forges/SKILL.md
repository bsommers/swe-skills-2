---
name: building-software-forges
description: Use when building a forge, factory or content pipeline that turns a short description into finished products (games, music, documents, sites, assets), especially when paid generative models do part of the work; when adding a stage, provider, check or persona to one; or when its costs, repeats or quality are out of control.
---

# Building Software Forges

## Overview

A forge turns one short source file into a finished product, over and over. One demo is easy. The work is in paying once, noticing bad output, and remaking one part alone.

## Build in this order

1. **Make one real product end to end** before generalizing. Reuse what sibling repos already do (`capturing-reusable-tooling`).
2. **One source file per product.** Generate everything else, and never edit generated files.
3. **Kinds and styles are data files.** A new kind should need no code.
4. **One small interface per vendor**, in one file, with a **realistic fake**: same shapes, sizes and failures, free and offline. All tests use it.
5. **Name each output by a hash of everything that shaped it.** Unchanged inputs are never bought again. Changing a shared prompt changes every name, so do it on purpose.
6. **Show the price, require a limit, then buy one** before buying many. Retry a paid call only when you know it was not billed.
7. **Remake parts, not products.** Keep old takes, and let a person choose.
8. **Fail when nothing was produced.** An empty success is the most expensive bug.
9. **Judge in three layers:** code for what can be measured (length, loudness, size); a model that has *not* seen the request for what is in the output; a person for whether it is good. Compare every field you asked for.
10. **Look at every output** before calling a batch done.

Start as one process with plain files.

## When it becomes a factory

With several products or agents, describe **lines** of **stations**, each with a machine, input, output and check, and one responsible **persona**. Seven kinds cover most factories: owner, director, supervisor, maker, inspector, analyst, toolmaker.

- A maker never approves its own work.
- Only the owner approves spending above the limit, publishing, and changes to the rules.
- An inspector sees the output, not the maker's reasons.
- Write what each persona must **not** do.

## Before calling it done

- [ ] A run with the fake builds a whole product offline
- [ ] A second run buys nothing
- [ ] Changing one part remakes only that part
- [ ] Each check has failed on a planted fault
- [ ] The spending limit stops a run, and it can resume

## Common mistakes

- A generic engine built before the first product.
- A fake that always succeeds, so failures are first met with real money.
- Telling the judge what was asked for; it then hears or sees it.
- Autonomy granted all at once. Allow it for one station at a time, from its record.

If a `forge-guidance` checkout exists under `$SWE_SRC_ROOT`, read its `building-forges.md` and `factories.md` for the evidence, and copy its `personas/`.
