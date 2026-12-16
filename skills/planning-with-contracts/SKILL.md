---
name: planning-with-contracts
description: Use when writing an implementation plan or spec for a multi-file change, before touching code on anything that spans several modules, or when a plan is being executed by an agent with no prior context.
---

# Planning With Contracts

## Overview

A plan is a contract between intent and code. Write **interfaces and constraints first**, then tasks that each end green. A plan should let a zero-context agent execute without asking what "done" means.

## Plan skeleton

1. **Goal** — 2–3 sentences: the deliverable, not the activity.
2. **Motivation (measured)** — numbers or observed failures that justify the work ("trial 2 spent 284k tokens and still failed"). No number → say so.
3. **Current → proposed architecture** — a small diagram; only what changes.
4. **Contracts** (for user-facing capabilities, include every surface per `designing-uniform-surfaces`) — exact types/signatures/schemas each task produces or consumes. Write these before tasks; they are the seams.
5. **Global constraints** — invariants the whole change must preserve: "batch and daemon modes stay byte-identical", "no new dependencies", "all N existing tests pass", "everything new is best-effort and must not take down a run". Name any new helpers here and keep them on disk (`capturing-reusable-tooling`).
6. **Exhaustive pre-build test matrix** (`designing-exhaustive-test-cases`) — before writing implementation tasks, specify all test cases across happy paths, boundary/equivalence partitions, negative/malformed/adversarial inputs, idempotency/concurrency, and dependency faults, mapped to suite tiers (`smoke`, `unit`, `integration`, `system`, `perf`, `stress`, `torture`, `security`) so they are wired into the project's verify gate (`scripts/verify.sh` by convention) and run after every build (`layered-verification-gates`).
7. **Tasks** — numbered, dependency-ordered. Each has: files touched, interface produced/consumed, **exhaustive failing tests written first**, verify command, and ends committable.
8. **Threat & failure model** — what can go wrong (bad input, dependency down, half-written state) and the mitigation or accepted risk.
9. **Verification plan** — exact post-build suite commands (e.g. `scripts/verify.sh` or the project's test runner) and the expected output/count.

## Task template (and plan skeleton)

See `references/plan-template.md` for a complete skeleton.

```markdown
### Task 3: <verb phrase>
**Files:** modify `a.py`, test `tests/unit/test_a.py`, `tests/integration/test_a_flow.py`
**Produces:** `NoProgressError(AgentFrameworkError)` with `.record`
- [ ] Write failing test cases from pre-build matrix (happy, boundary, negative, fault; state expected failure)
- [ ] Implement minimal change to satisfy contract
- [ ] Wire into post-build test suite and verify: `scripts/verify.sh --only test_a` → all pass
```

## Review the plan before executing

Run an adversarial pass (yourself in fresh context, or a subagent): edge cases, races, backward compatibility, performance cliffs, dependency cycles. Fix the plan, not the code, at this stage. Check no task depends on a later one and no step says "handle appropriately".

## Larger features: spec folder

`spec.md` (what/why) · `plan.md` · `research.md` (options tried, decisions) · `data-model.md` · `contracts/` · `tasks.md` · `quickstart.md` (how to see it work) · `checklists/`. One folder per feature, numbered.

## Keep an as-built record

Original specs go stale the day code diverges. Keep the plan as history and maintain a separate as-built description when it matters (see `handing-off-sessions`).

## Common mistakes

- Tasks phrased as activities ("improve error handling") rather than outputs.
- Contracts invented mid-implementation, so tasks disagree on shapes.
- No global constraints, so a refactor quietly changes a public entry point.
- Verification says "run tests" without the command or expected count.
