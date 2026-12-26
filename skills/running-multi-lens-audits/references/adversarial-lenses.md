# Adversarial lenses

Focus lists for lenses whose reviewer tries to break the target, not describe it. Paste the
relevant list into the lens prompt (procedure step 2). An adversarial reviewer is read-only: it
writes findings and proofs of concept in a scratch directory, and fixes nothing.

## Stance

- State the failure or threat model in the prompt. A reviewer told only "review this" writes a
  description; one told who the attacker is and what they hold writes findings.
- For every operation try: zero, the maximum, the maximum plus one, negative, fractional, the
  wrong type, twice in a row, two at once, and a hard kill half-way through.
- Enumerate, do not sample. "Every operation against every role" finds the default-allow gap
  that a spot check walks past.
- Prove what is cheap to prove, against an isolated instance with its own state. A size or count
  probe gets an explicit ceiling and a memory limit: an unbounded input can take the machine
  down with the target.

## Security lens

Example threat model: another local user or a less-trusted process holding a limited credential;
a network peer that can reach a listener; hostile bytes in data the product displays or relays;
hostile or corrupted files in its state directory; the installer and the CI and release workflows.

1. Authentication and authorization: credential generation, storage and comparison; what is
   reachable before authentication; the real permission matrix over every operation; escalation
   paths between roles.
2. Filesystem: permissions, umask windows, symlink and time-of-check races, traversal through
   every name or ID that becomes a file name.
3. Secrets at rest and in logs: what reaches child processes, state files, process lists and
   log lines.
4. Injection: every place untrusted text becomes a command line, a config file or a query,
   including configuration that a tool the product runs will itself execute.
5. Denial of service: every size, count and time bound; casts that wrap or panic; whether one
   handler's panic takes the service down.
6. Machine interfaces (RPC, tool servers): parsing, argument validation, credential handling.
7. Installer and workflows: destructive paths, action pinning, token permissions, script injection.

Test the project's own security claims; a documented boundary that does not hold is a finding.

## Runtime lens

For the long-running core. Read the two or three largest state-holding files completely.

1. Locks and async: ordering, and anything held across an await, blocking I/O, a spawn or a send.
2. Races between operations: delete against write, snapshot and restore; queue send, receive,
   expiry, acknowledge and requeue against each other and against restart.
3. Durability: what a hard kill at each step of a write leaves behind, and whether startup
   recovers, refuses to start, or silently discards the state.
4. Swallowed errors that turn a failure into reported success.
5. Panics on values from the wire, from disk or from a child process: one task, or the process?
6. Leaks and bounds: descriptors, threads, zombie children, unbounded queues and buffers.
7. Supervision and restart logic: counters, windows, and decisions made on stale state.
8. Time: wall clock against monotonic, behaviour on a clock jump.
9. Decoders on corrupt or truncated input.
10. Shutdown: cleanup, child processes, whether it can block for ever.

## Contract lens

Where the surfaces disagree with each other, with the core, or with the documents.

1. Cross-surface desync: for each operation, compare how every client (CLI, tool server, UIs)
   builds the request, validates arguments, applies limits and reports errors.
2. Documents against behaviour: run the documented commands verbatim, in the documented order;
   compare documented lists and counts with the real ones.
3. Wire contract: tagging and compatibility, unknown and missing fields, version negotiation,
   size caps on both sides, truncated replies.
4. Client library: timeouts against the longest legitimate wait, reconnect, start, stop and
   restart helpers, exit codes on every failure.
5. Parsers and planning logic: empty, single, huge and degenerate inputs.
6. Tooling: every way the verification gate can print PASS without running what it claims
   (a filter that matches nothing, a tier with no tests, a rerun that erases an earlier failure).

## Finding format

```
### <LENS>-<nn> <one-line title>
- severity: critical | high | medium | low | info
- confidence: confirmed | likely | speculative
- where: path/to/file:LINE (repo-relative)
- scenario: concrete input or state -> wrong result
- evidence: test name, command and trimmed output, or the code path traced
- fix: the smallest change that would close it
```

Severity is how bad it is if true; confidence is how sure the reviewer is that it is true. Keep
them apart. `confirmed` means reproduced, or proven from the code path line by line. A serious
defect the reviewer could not reproduce is `high` and `likely`, never `confirmed`, and never
downgraded in severity to hide the doubt. One identical format for every lens makes the merge
step mechanical.

## Earlier reviews

List every earlier review in the prompt, including one written the same day. The reviewer does
not re-report a known issue as new. It does open the code for each fix an earlier review claims,
and reports a regression or a half-finished fix as such, citing the earlier ID.

## Close with what held

Each lens ends its log with two lists: what was examined and found sound, and what was not
reached. Without them a short list of defects cannot be told apart from a review that looked at
little, and the next audit repeats the same ground.
