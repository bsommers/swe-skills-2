---
name: writing-adversarial-qa-tests
description: Use when acting as a QA tester on existing code rather than building a feature, such as being asked to put a build through its paces, to write tests that try to break a service, library or installed binary, to fill missing integration, system, security, crash-recovery or load tiers, or when a new test fails and the cause might be the product.
---

# Writing Adversarial QA Tests

## Overview

A QA pass is not coverage work. The job is to make the product fail and to leave behind tests that keep catching it. `designing-exhaustive-test-cases` plans cases before a feature exists; this skill is for attacking what already ships. Bugs found matter more than tests written.

## Rules

1. **Read the existing tests first.** Copy their harness; do not duplicate their cases.
2. **Derive expectations from documented intent**, not from the implementation. A test that encodes current behaviour cannot find a bug in it.
3. **Add files, change nothing else.** No product code, manifests, scripts or existing tests. A test that needs a product change (a seam, a flag) is a finding (`designing-testable-seams`).
4. **Assert the correct behaviour, always.** When a test fails because the product is wrong, keep the assertion and mark the test as a known-failing reproducer tied to a finding ID: ignored with a reason, or expected-failure in strict mode so that a fix turns it red until the mark is removed. Never weaken an assertion; never delete a failing reproducer.
5. **Self-contained and deterministic**: temporary directories, its own service instance on a temporary endpoint, bounded timeouts, polling for a condition instead of sleeping, and stopping what it started even on failure (`engineering-for-determinism`).
6. **Three clean runs** before a file counts as stable, one of them on a loaded machine. A flaky test is a finding: work out whether the test or the product is at fault.
7. **Pass the gate's format and lint checks.** Warnings-as-errors applies to test code too.
8. **Assume nothing about the checkout**: not a version-controlled repository, not a fixed directory, no network, no installed copy on `PATH`.
9. **Log what made testing hard.** Missing seams, slow startup, unclear errors and undocumented behaviour are improvement work.

## Where to attack

| Tier | Try |
|---|---|
| Protocol and input | malformed, wrong-shaped, oversized, truncated, pipelined, binary, half-closed; the service must still answer the next client |
| Authorization | a table of every operation against every role, plus no credential and a wrong one |
| Lifecycle | operations on dead or unknown objects, double delete, zero and huge sizes, exit status |
| Queues and messaging | ordering, expiry, redelivery, stale tokens, exactly-once under concurrent consumers |
| Persistence | restart and hard kill mid-operation; truncated, corrupt and wrong-version state files |
| Concurrency | many clients, mixed operations, every reply well-formed, nothing hangs, nothing leaks |
| Black-box system | every documented command run verbatim against the installed artifact; exit codes; errors on stderr |
| Security | file and socket modes after real use, credentials enforced, traversal names refused on every surface |
| Load | bounded floods and churn; memory, threads and descriptors return to baseline |

## Black-box tests

- **Find the binaries explicitly**: an environment variable, then the build output directory, then build once. Never fall back silently to whatever is on `PATH`; that tests a stale install.
- **Private state for every instance**, with a short socket path (Unix socket paths have a length limit).
- **Stub anything that costs money or leaves the machine** (agent CLIs, remote hosts, service installers) with a script of the same name on a private `PATH`.
- **Drive terminal UIs through a pseudo-terminal.** Open no windows.

## Report

Per file: tests, passing, known-failing, run time, stability. Per bug: a finding naming its reproducer. Put files where the gate discovers them (`layered-verification-gates`); performance checks follow `gating-performance-regressions`.

## Common mistakes

- Chasing test count while the bug list stays empty.
- Loosening an assertion until it is green.
- Fixing the product bug in passing, so the finding vanishes from the record.
- Sleeping for fixed times.
- Leaving service instances running.
- Tests that pass only inside a git checkout or only on the author's machine.
