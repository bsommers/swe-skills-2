---
name: testing-workflow-improvements
description: Use when an agent is asked to improve its own tools or skills over repeated runs, when a workflow change seems faster or more reliable, or when a reusable lesson needs a regression test.
---

# Testing workflow improvements

## Overview

A workflow earns a permanent change by solving fresh cases while retaining earlier successes. Capture small improvements during the work so a future session can reproduce the decision.

## Procedure

1. Locate existing tools with `capturing-reusable-tooling`. Save the smallest failing example and baseline version before editing. Remove private details from any shared fixture.
2. Write down the suspected cause, one proposed change, the metric direction, a minimum useful gain, hard constraints and a stopping rule. Reserve fresh cases for confirmation. Keep the old tool runnable.
3. Add a regression test for the failure. Run baseline and candidate with matched inputs, budgets and seeds. Log every attempt, including timeouts, errors and rejected changes. A failed case stays visible even if a retry succeeds.
4. Compare one row per independent case. Keep repeated observations from one case together. Use the bundled helper when both versions have numeric scores.

   ```sh
   python3 "${SKILL_DIR}/scripts/paired.py" baseline.csv candidate.csv --key case --metric seconds --lower
   ```

   Read the worst regressions alongside the mean. A successful comparison only validates the pairing. Check the predeclared threshold, cost and safety constraints separately.
5. Confirm promising changes on the reserved cases. Stop on exhausted budget, failed integrity checks or a plateau. Use `building-unattended-agent-loops` for long jobs. Require new evidence before reopening a stopped search.
6. Keep the better verified version, test and invocation together. Link the tool where the next task starts. Record rejected alternatives and what would change the decision. Keep the prior version recoverable. Obtain authorization before publishing or changing shared defaults.

## Record for the next run

- Trigger, baseline revision, candidate revision and reproduction command
- Paired outcomes, failed attempts, exceptions and confirmation cases
- Decision, rollback path, remaining uncertainty and next discriminating test

## Common mistakes

- Dropping missing cases or selecting the best retry.
- Reusing a tuning set as independent confirmation.
- Promoting a new instruction after one favorable example.
- Treating saved logs as permission to publish them.

## Close the loop

If using the [private queue](../../docs/SKILL-REVIEW.md), keep observations pending while a fix is proposed. Check the deployed revision, capture any regression as a new case and resolve the original only after verifying the outcome. A change to the criteria for evaluating future changes needs independent review under the previous criteria.
