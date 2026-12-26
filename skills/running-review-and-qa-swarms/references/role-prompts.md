# Role prompts

One prompt per agent. Each is short because the shared brief (`shared-brief.md`) carries the
common rules. Every prompt has the same skeleton:

```
You are `<name>`, <role> on a multi-agent review of <repo> (<language>, <commit>).
First read <shared brief path> in full: it is binding. Record your start time
(`date +%s > $SW/work/<name>/start`). Budget about <N> minutes; when you reach it, finish
what you are on and write up.

Goal: <one or two sentences; what "success" is for this role>.
<Who covers the neighbouring ground, so this agent stays in its lane.>
<Scope: files or surfaces.>
<Lenses or test areas, most valuable first.>
<How to confirm or run things.>
Write to $SW/findings/<name>.md as you go, IDs `<PREFIX>-01`, ... End the log with what you
examined and found sound and what you did not get to. Then `touch $SW/done/<name>`.
Your final message: under 200 words.
```

Tiers are abstract (fast / standard / frontier): map them to the models your harness offers.
Suggested budgets: reviewers 40 minutes, QA 50, performance 45, coordinator 80 (hard stop).

## Reviewers (read-only; they try to break it, not describe it)

The focus list for each lens, the finding format and the rules on earlier reviews live in
`running-multi-lens-audits` (`references/adversarial-lenses.md`). Paste the matching list into
the prompt and add what is specific to this codebase.

### Security reviewer — frontier tier, prefix `SEC`
Goal: find security defects that are exploitable or realistically harmful, and prove them where
it is cheap. State the threat model in the prompt. Proofs run against an isolated instance;
proof-of-concept scripts stay in the scratch directory and are cited from the finding. Give any
size or count probe an explicit ceiling.

### Runtime reviewer — standard tier, prefix per component
Goal: real bugs in the long-running core: data loss, deadlock, crash, leak, wrong result.
Name the two or three largest state-holding files, to be read completely. Ask it to verify the
fixes that earlier reviews claim and to judge the items they left open.

### Contract reviewer — standard tier, prefix per surface
Goal: places where the surfaces disagree with each other, with the core, or with the docs:
wrong results, silent truncation, misleading exit codes, a documented command that fails.
Name every surface (CLI, tool server, UIs, client library) and the gate script.

## QA engineers (add test files only; finding bugs matters more than test count)

### Integration QA — standard tier, prefix `QAI`
Owns new test files beside the service's existing integration tests, plus one shared helper
module. Reads the existing integration test file end to end first (its harness is the pattern,
its cases are what not to duplicate) and the full operation list. Then one file per area, built
and run before starting the next: protocol robustness; a table of every operation against every
role; lifecycle edges; queue or mailbox semantics; snapshot and journal recovery; concurrency
under mixed load with timeouts. Reproducer requests from the coordinator take priority.

### Library QA — standard tier, prefix `QAL`
Owns new test files in each library crate or package. Reads sources and existing unit tests
first. Areas: serialization round trips for every message type and strictness on bad input;
layout or planning invariants over all sizes; parsers with table-driven valid and invalid
documents plus a seeded mutation loop (no new dependencies: a small deterministic generator in
the test file, seed printed on failure); name and path validation; emulators and decoders on
truncated and corrupt input; process spawning with descriptor counts before and after; client
behaviour against a fake server (late start, reply cap, close mid-reply, version mismatch).

### Black-box QA — standard tier, prefix `QAE`
Owns the shared fixtures file and the system, security, crash-recovery and load tiers. Exercises
the INSTALLED artifact as a user and as an automated client would. Fixtures: explicit binary
discovery (environment variable, then build output, then build once; never silently from
`PATH`), an isolated instance with guaranteed teardown, a command runner capturing exit code and
both streams, a client for each machine interface. Files in order: every documented workflow
verbatim; every tool or RPC with valid and invalid arguments; terminal UI through a
pseudo-terminal; permissions and credentials; hard kill mid-activity then restart, corrupt
state files, stale socket and lock; bounded load with memory, thread and descriptor counts
before and after. Runs everything in two places: against the local install, and against a
release build on the build host.

### Performance QA — standard tier, prefix `QAP`
Owns the perf tier. See `gating-performance-regressions` for what to measure and how to set
budgets. Uses the shared fixtures read-only and keeps its helpers in its own tier directory.
Logs a baseline table for the coordinator and says which numbers were taken under load.

## Coordinator — standard tier

Reads, steers and writes documents; runs nothing. See `coordinating-agent-swarms`. Its prompt
names every agent with its lens, the log and marker paths, the cycle length (about four
minutes), the stop condition (every roster name has a marker, or the time limit), the single
directory it may write in, and the two deliverables: the improvement plan and the findings
register. Tell it that it may be resumed later with late findings.

## Orchestrator's own duties

- Baseline before launch; post it to `findings/main.md`.
- Append notices there when something changes: a late joiner, a hazard, files in the tree that
  the run did not create.
- After the markers: wire new tests into the gate, rerun the gate on a clean copy with
  version-control metadata present, spot-check the critical findings, report with counts that
  match the register, and say what was not verified.
