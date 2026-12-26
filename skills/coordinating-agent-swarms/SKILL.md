---
name: coordinating-agent-swarms
description: Use when several agents are producing findings or tests in parallel and something must watch them while they work, such as merging duplicate findings, forwarding a suspected bug to another agent for a reproducer, steering agents that cannot message each other, or turning many agents' logs into one prioritized improvement plan.
---

# Coordinating Agent Swarms

## Overview

Parallel agents cannot see each other. Left alone they report the same bug three times, miss the bug that sits between two scopes, and hand the orchestrator a pile of unmerged reports. A coordinator is one more agent whose only job is to read the others' logs while they work, connect them, and write the plan. It is cheap (text in, text out; standard tier) and it keeps raw findings out of the orchestrator's context.

## Channels

Plain files in a shared directory outside the repo. No agent-to-agent messaging is needed.

| Path | Writer | Purpose |
|---|---|---|
| `roster` | orchestrator | agent names, one per line; the coordinator waits on this list |
| `findings/<agent>.md` | that agent, append-only | findings and progress, written as the work happens |
| `inbox/<agent>.md` | coordinator, append-only | dated, specific requests the agent reads between tasks |
| `done/<agent>` | that agent | empty marker, its last action |
| `findings/main.md` | orchestrator | baseline results, notices, late joiners |

## The cycle

1. **Before the first cycle**, read prior reviews and plans, so known issues are not reported as new.
2. **Wait, then read only what is new.** One command sleeps a few minutes and prints log sizes and markers; keep a byte offset per log and read from it.
3. **Triage.** Merge duplicates, group by root cause (`clustering-failures-by-root-cause`), and open the cited lines for every high-severity finding. Record the ones that do not hold up.
4. **Cross-pollinate through inboxes.** A reviewer's suspected bug goes to a tester as a reproducer request (finding ID, file, line, scenario). A tester's unexplained failure goes to a reviewer to root-cause. Overlap is called off. A few requests per agent per cycle, each actionable as written.
5. **Log the cycle**: what arrived, what was asked, and what slowed agents down (missing seams, misleading docs, flaky infrastructure). Those process learnings are plan input.
6. **Update the plan** whenever a cycle brought something material.
7. **Stop** when every roster name has a marker, or at a fixed time limit. Then read every log in full and finalize.

## Deliverables

- **Improvement plan.** Recommendation first. Then work in priority order, grouped by root cause; each item carries evidence (finding IDs, file and line), the action, the acceptance test (the reproducer to re-enable, or the test to write), effort and dependencies. Then milestones, process and tooling improvements, what was examined and found sound, and the questions only the owner can decide. To plan toward a grade, load `planning-grade-a-uplift`.
- **Findings register.** One row per distinct finding after merging (severity, confidence, location, reproducer), then an inventory of the tests added and the baseline result.

## Rules

- The coordinator **reads, steers and writes documents**. It runs no builds, starts no processes and edits no code.
- It writes in **one directory**, and never in another agent's log.
- **Every number matches the logs.** Unconfirmed items are labelled; disagreement between agents is stated, not averaged (`making-verifiable-claims`).
- **Severity is not inflated**, and a finding that failed the spot-check is dropped with a note.
- A request **never asks an agent to break its own rules**.
- Outside input (a review someone else left in the tree) is cited as unverified until checked.

## Common mistakes

- Starting the coordinator after the agents finish: it becomes a summarizer and the cross-pollination never happens.
- Re-reading every log in full on each cycle.
- Vague requests ("look deeper at auth").
- Organizing the plan by agent instead of by root cause.
- A hard-coded agent count that a late joiner silently breaks.
- Letting the orchestrator read raw logs as well, which defeats the point.

The cast this role belongs to: `running-review-and-qa-swarms`.
