---
name: running-review-and-qa-swarms
description: Use when asked to review and test a whole codebase with several parallel agents at once, such as an adversarial review plus new tests, a pre-release shake-down, putting a fresh build through its paces, a request for reviewer, QA tester and coordinator roles running together under an agent-count cap, or a cross-agent review of a proposed change.
---

# Running Review and QA Swarms

## Overview

A review-and-QA swarm is a fixed cast working one codebase at once: adversarial reviewers who only read, QA engineers who only add tests, and a coordinator who watches both and writes the plan. It finds more than one reviewer does because each role has a single job and a single place it may write. The orchestrator keeps the baseline, the integration and the final claims.

## Cross-agent changes

Pin the author’s revision. Use the [shared brief](references/shared-brief.md) to assign independent reviewers and decision owners. A persona supplies a perspective. Only the applicable authorization identifies who can approve a change. For read-only PR work follow `pr-review` and skip the execution and test-writing sequence below.

## Sequence for authorized QA

1. **Baseline first.** Update, build, install and run the full gate before any agent starts, and record the result. Note which tiers of the gate hold no tests: an empty tier passes silently.
2. **Write one shared brief** as a file every agent reads first (`references/shared-brief.md`): orientation, shared directory, finding format, write scopes, safety rules for running the product, where builds run, test rules, reporting. Role prompts stay short and point at it.
3. **Create the shared directory** outside the repo: `roster` (one agent name per line), `findings/<agent>.md`, `inbox/<agent>.md`, `work/<agent>/`, `done/<agent>`.
4. **Launch the roster in one batch**, within the agent cap, from the prompts in `references/role-prompts.md`. Start the coordinator first, and have each reviewer read its inbox once more before it creates its marker: a fast reviewer otherwise finishes before any cross-request reaches it.
5. **Post your own results** (baseline, surprises, notices) to `findings/main.md`, which the coordinator reads.
6. **Integrate when every marker exists.** Wire the new tests into the gate (list its stages before and after), rerun the whole gate on a clean copy, then run the known-failing reproducers on their own, under a memory limit, and confirm that each still fails. Spot-check the top findings in the code yourself. Report counts taken from the logs and from that run, not from the agents' closing summaries.

## Roster

| Role | Looks for | May write | Tier |
|---|---|---|---|
| Security reviewer | exploitable defects against a stated threat model | shared directory | frontier |
| Runtime reviewer | deadlock, races, data loss, panics, leaks | shared directory | standard |
| Contract reviewer | surfaces that disagree with each other, the docs or the gate | shared directory | standard |
| Integration QA | service-level failures | new test files in its paths | standard |
| Library QA | unit-level failures, panics on hostile input | new test files in its paths | standard |
| Black-box QA | the installed artifact, used as a user would | new test files in its paths | standard |
| Performance QA | slow, superlinear, leaky, busy-waiting | new perf-tier files | standard |
| Coordinator | duplicates, root causes, gaps between agents | the plan directory | standard |

Scale down by merging lenses, never by dropping the baseline or the coordinator. Role detail: `running-multi-lens-audits` (reviewers), `writing-adversarial-qa-tests`, `gating-performance-regressions`, `coordinating-agent-swarms`. Delegation basics: `orchestrating-subagents`.

## Rules

- **Nobody fixes product code during the run.** Findings, tests and a plan are the output; a fix made mid-run changes what the other agents are measuring.
- **Write scope is a path pattern per agent**, stated in its prompt and disjoint from every other agent's. Nobody touches git state.
- **Isolated state for every process an agent starts**: private data directory and socket, stop only what it started, stubs in place of anything that costs money or acts outside the machine.
- **Agents build only named targets**: other agents' half-written files sit in the same tree.
- **The copy under test matches a real checkout**, version-control metadata included, or tests that inspect the repository fail for reasons unrelated to the code.
- **A late joiner** is added to `roster` and announced to the coordinator, which waits on the roster and not on a count.
- **Unknown files in the tree belong to someone else.** Leave them and tell the coordinator.
- **Every agent has a time budget** and logs as it goes, so an agent that stops early still leaves usable work.
- **Security findings stay out of public history** until triaged (`reviewing-code-security`).

## Common mistakes

- Launching before the baseline, then blaming pre-existing failures on the run.
- Retyping the rules into eight prompts, which then drift apart.
- Hard-coding "wait for six agents" and then adding a seventh.
- Every agent cold-building at once on one machine: stagger the builds or share a dependency cache.
- Reporting agent summaries as fact without rerunning the gate with the new tests in it.
- A brief that omits an earlier review, even one written the same day: agents rediscover it.
- A size or count probe with no ceiling, which can exhaust the machine the whole cast is using.
