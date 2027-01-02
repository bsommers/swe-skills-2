---
name: building-live-dashboards
description: Use when building or revising a dashboard that combines changing measurements, when live totals disagree across panels, or when stale or missing readings appear healthy.
---

# Building live dashboards

Start with the operator's decision. What should they do if the value is high, missing, stale or disputed? Put the decision, units, scope and age together. Keep expensive history and diagnostic detail available on demand.

## Design the data path

1. Define each producer's stable identity, revision order, sample clock, expiry boundary, skew tolerance and replacement or delta semantics. Specify which roster supplies the denominator. A responsive server can return an expired observation.
2. Build a view model once per revision. Resolve aliases explicitly, deduplicate by stable identity and reject late revisions. Preserve prior revision checks across disappearances. Replace full snapshots and apply explicit removals to incremental feeds. Count distinct entities consistently across summary, chart and detail.
3. Separate a measured zero from unknown, expired and absent. Show coverage beside aggregates. Label partial sums and display unknown if nothing was measured. Keep per-source clocks independent. Recompute age even when the network stops.
4. Export the minimum fields each audience needs. Remove raw payloads and sensitive identifiers before publication. Use atomic replacement for files, bounded history and capped response sizes. Render untrusted labels as text. Keep administrative actions behind their own authorization.
5. Bound overlapping requests. Ignore responses for an older filter or revision. Isolate failures per panel, retain the last good sample with its actual age when useful, and retry with bounded backoff. Avoid announcing every refresh to screen readers.

## Exercise the result

Use the [practice guide](references/practice.md) to map a synthetic replay to the app's existing API. From this skill directory, run the standard-library helper.

```sh
python3 scripts/dashboard.py fixture > replay.json
python3 scripts/dashboard.py check replay.json
```

The deliberately degraded frames are valid. Add `--require-complete` when any missing measurement should fail the check.

Keep a single page mounted during replay. Check keyboard navigation, narrow screens, deep links, filters and zoom through failure and recovery. Show which views ignore filters. Reopen a hidden chart and verify its time window before clicking “live”. Follow `driving-browsers-for-qa` for browser evidence. Report the tested revisions, observed discrepancies and untested paths. Passing the data checker alone establishes no UI behavior.
