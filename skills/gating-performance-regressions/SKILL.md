---
name: gating-performance-regressions
description: Use when adding a performance test tier or regression guard to a test suite, measuring latency, throughput, memory, idle CPU or scaling of a service or CLI, choosing performance budgets that will not flake in CI, or when a verification gate names a perf tier that has no tests.
---

# Gating Performance Regressions

## Overview

A perf tier inside a gate is a tripwire, not a benchmark. It records a baseline on every run and fails only when something is broken or has changed shape. Tight thresholds on a shared runner turn the tier into noise people learn to ignore. Numbers meant for publication or comparison follow `building-trustworthy-benchmarks` instead.

## What to measure (most revealing first)

| Measure | Reveals |
|---|---|
| Request latency on one persistent connection (p50, p95, p99), then the same request through the CLI | per-request cost against process-start and connect cost |
| Cold start to first successful request; restart with saved state | startup and recovery work |
| Cost per object: time to create and destroy N, plus memory, threads and descriptors, and their return to baseline | leaks and per-object overhead |
| Idle CPU with objects open | polling and busy-waiting |
| Bulk throughput, and other clients' latency while it runs | head-of-line blocking |
| Scaling curves at 1, 10, 100, 1000 | superlinear code paths |
| Durable-write throughput and wake-up delay | sync cost, missed notifications |

## Rules

1. **Record every run**, pass or fail. Append to a results file under the build output directory and print one line per metric. Store core count and load average with the numbers.
2. **Budgets are generous**: about ten times the quiet-machine median, or an absolute bound that means "broken" (an idle daemon using half a core). Write the derivation next to each budget (`sizing-limits-from-measurement`).
3. **Assert ratios for scaling**: cost at 1000 over cost at 100 stays under a bound. Ratios survive slow runners; absolute times do not.
4. **One scale knob**: an environment variable that loosens every absolute budget, for slow CI.
5. **Never measure a debug build.** Locate the release binaries explicitly.
6. **Measure on a quiet machine; prove the budgets on a busy one.** Check load before a measuring run and say which numbers were taken under load.
7. **Keep it short**: the whole tier in a few minutes, load bounded, everything stopped afterwards.
8. **A measurement that shows a product problem is a finding.** Keep the assertion of correct behaviour as a strict expected-failure tied to the finding ID.
9. **Trace it to code.** "Receive is 40 times slower at depth 5000" is half a finding; the scan responsible is the other half.
10. **Report missing instrumentation** (no counters, no metrics endpoint) as improvement work.

## Baseline table

`metric · median · p95 · budget · load when measured · build`

It goes in the report, and it is what the next run is compared against.

## Common mistakes

- Thresholds set at the measured value plus ten percent.
- Timing a debug build, or a run sharing the machine with compilers.
- Measuring only the happy path at size one.
- Budgets with no recorded derivation, so nobody dares change them.
- A perf tier that asserts nothing, or one that prints nothing when it passes.
- Treating a passing tripwire as a performance claim (`making-verifiable-claims`).

Where this tier sits among the others: `layered-verification-gates`. Attacking correctness rather than speed: `writing-adversarial-qa-tests`.
