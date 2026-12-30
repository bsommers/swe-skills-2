# Shared brief template

One file, written once by the orchestrator, read first by every agent. It carries every rule that
is common to the cast, so each role prompt can be short and the rules cannot drift between agents.
Replace the angle-bracket placeholders; delete sections that do not apply.

```markdown
# Shared brief for every agent on the <project> review and QA run (<date>)

Binding for all agents. Your own prompt gives your role; this gives the common rules.

## The project
<repo path> — <language, size, one-paragraph description of what it is and its main parts>.
The branch was just updated to <commit>. Orientation, in this order: <handoff notes, agent
instructions, architecture doc, testing doc, the gate script, earlier reviews, current plans>.
The earlier reviews list known issues: do not re-report one as new. Do check whether what they
call fixed really is fixed, and report a regression or an unfinished fix as such.

## Change under review
- Change, author and revision: <proposal, authoring agent, base and head IDs>
- Review question: <affected user, expected behavior, failure to look for>
- Reviewer: <actual participant, perspective, allowed observations and write scope>
- Decision owner: <authorized party and decision scope, or unresolved>
- Evidence: <criterion, reproducer, artifact identity, outcome and remaining uncertainty>

For example, a designer traces a keyboard path, an operator checks a stale reading and a technical writer reproduces the published steps. Record which participant actually checked each claim. Three personas played by one author still supply one source. If independent review is required and unavailable, leave it open.

Send disagreements to the coordinator with both observations and the smallest check that could resolve them. Record the chosen resolution and who authorized it. A new revision reopens affected checks. A completion marker, passing test or recommendation cannot grant write, merge or publication permission.

## Shared directory
`SW=<shared directory outside the repo>`
- `$SW/roster` — every agent's name, one per line.
- `$SW/findings/<you>.md` — your log. Append to it as you go (after each finding or finished
  piece of work), not only at the end. The coordinator reads it while you work.
- `$SW/inbox/<you>.md` — requests from the coordinator. Read it between tasks (about every
  ten minutes of work), act on what is reasonable, and note in your log what you did about each.
- `$SW/work/<you>/` — your private scratch: isolated service state, proofs of concept, logs.
- `$SW/done/<you>` — create this empty file as your very last action.

## Finding format (in your log)
### <AGENT>-<nn> <one-line title>
- severity: critical | high | medium | low | info
- confidence: confirmed (reproduced or proven from the code path) | likely | speculative
- where: path/to/file:LINE (repo-relative)
- scenario: concrete input or state -> wrong result
- evidence: test name, command and trimmed output, or the code path traced
- fix: the smallest change that would close it

Only report what you have checked against the actual code. Try to reproduce anything you can
cheaply. A finding you could not confirm is `likely` or `speculative`, never `confirmed`. Say
plainly when something you examined turned out to be fine.

## What you may change
- Reviewers: nothing in the repo. Write only under `$SW`.
- QA agents: add new test files only, at the paths your prompt assigns. No edits to product
  code, build manifests, scripts, CI, existing tests or docs. If a test needs a product change
  to be possible, log that as a finding instead.
- Coordinator: only <the plan directory>.
- Nobody commits, pushes, branches, stashes, resets or otherwise changes git state.
- Nothing written into the repo may contain machine names, addresses, home-directory paths,
  user names or tokens. Repo-relative paths only.

## Running the product safely
The build under test is at <where the installed or built binaries are>.
- Every service instance you start gets its own state: <the environment variables or flags
  that relocate its data directory and socket>, under `$SW/work/<you>/`. Set them for every
  client command too. Never touch the user's real state directory.
- Stop only processes you started, by PID. Stop all of them before you finish.
- Never launch <anything that costs money, calls a paid API, or starts another agent>. Use
  <the harmless built-in alternative>, or a stub script of the same name on a private `PATH`.
- Never run <commands that change the machine: service installers, system-wide installs,
  uninstalls, remote connections>. <Dry-run and private-prefix forms> are fine.
- Listeners on loopback only. No network access beyond <what is explicitly allowed>.
- Keep load bounded: <object count, memory, seconds per stress run>. No windows.

## Builds and tests
<Where builds run and the exact commands: how to sync your own copy, the environment to load,
how to run one named target.> Other agents add files to the same tree while you work, so always
build a named target and expect unrelated files to appear. Pipe build output through `tail` or
`grep`. If the build host is unreachable, <the fallback, and say so in your log>. No retry loops.

## Tests you add (QA agents)
- Deterministic and self-contained: temp dirs, own service on a temp endpoint, bounded timeouts,
  poll for a condition instead of sleeping, stop what you start even on failure. Copy the harness
  pattern in <the best existing test file>.
- Must pass the gate's format and lint checks for test code.
- Assert the correct behaviour. When a test fails because the product is wrong, keep the
  assertion, mark it as a known-failing reproducer naming the finding ID (<the framework's
  ignore-with-reason or strict expected-failure form>), and log the finding. Never weaken an
  assertion to get green, and never delete a failing reproducer.
- Do not assume the checkout is a version-controlled repository, or any fixed location.
- Run each new file at least three times before calling it stable. A flaky test is a finding
  (in the test or in the product): work out which.

## Reporting
Keep your own output short. Your log carries the detail; your final message is a brief summary:
counts by severity, files added, what you could not finish.
```

## Notes for the orchestrator

- Put the brief in the shared directory, not in the repo, so it never ships.
- The safety section is the part to write most carefully: list the specific commands of this
  product that touch real state, spend money or leave the machine. Agents follow a named
  prohibition far more reliably than a general warning.
- When a rule changes mid-run (a late joiner, a discovered hazard), edit the brief and append a
  dated notice to the affected inboxes; agents do not re-read the brief on their own.
- The finding format is what makes the coordinator's merge mechanical. Keep it identical for
  every agent.
