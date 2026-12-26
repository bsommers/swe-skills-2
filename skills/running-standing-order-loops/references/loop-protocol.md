# Loop protocol

## Parts

| Part | Where | Writer |
|---|---|---|
| Grant | `grant.json` | the owner, via `loopctl grant` in a terminal |
| Ledger (tasks, decisions, gates, counters) | `state.json` | `loopctl` and the loop guard |
| Stop and session-start hooks | `scripts/hooks/loop_guard.py` | installed with `install-hooks.py --loop` |
| Outer driver | `loop-drive.sh` | run by the owner |

State directory, shared by all worktrees of a repository: `$SWE_SKILLS_LOOP_DIR`, else `<git common dir>/agent-loop/`, else `<cwd>/.agent-loop/`. It holds `state.json`, `grant.json`, `PAUSE` and `state.lock`. Writes to `state.json` are locked with `fcntl` (POSIX only) and atomic. Directory mode 0700, files 0600.

## Grant

```json
{"version": 1, "granted_at": "...", "expires_at": "...", "note": "owner's own words",
 "allow": {"push": {"branches": ["feat/*", "fix/*", "docs/*"], "remotes": ["origin"], "requires_gate": true},
           "pr-open": {"requires_gate": true}, "pr-edit": {},
           "merge": {"requires_gate": true, "base": ["main"]}},
 "take_recommended": true,
 "never": ["force-push", "release", "publish", "delete-remote-branch", "history-rewrite"],
 "never_commands": [],
 "budget": {"max_continues": 200, "max_stalled": 3},
 "notify": "", "gate": "scripts/verify.sh"}
```

`loopctl grant --template` prints it. The guard always applies its built-in never rules (forced, mirroring, pruning or deleting `git push`, `+refspec`, `gh release create|delete`, `gh repo delete`, `git filter-branch|filter-repo`), judged on program, verb and arguments (data such as commit messages is not read; unlisted string runners and obfuscated words get past: see `docs/HOOKS.md`); `never_commands` is the owner's extra list of regexes, empty by default. `--branches`, `--remotes` and `--base` take comma-separated globs. `grant --revoke` and `pause` need no terminal, because narrowing is always allowed. `notify` is a shell command run once per distinct set of open decisions when the loop blocks on them. A new grant resets the continue and stall counters.

Status is `none`, `expired`, `paused` or `active`.

`gate` (optional, `grant --gate CMD`) names the one check that counts. `loopctl gate` always runs at the worktree's top level. With `--gate`, `loopctl gate` without a command runs that check, and `may` accepts only a run of exactly that command on the commit, at this worktree's top level: a recorded gate or another command is refused. Without it, any passing gate record counts and the printed clause says whether it ran here or was only recorded.

`may` refuses when the grant is not active, the action is in `never` or missing from `allow`, a branch, remote or base is not a plain name (`A-Z a-z 0-9 . _ / -`, no `..`, no leading `-`) or does not match (the current branch is used when `--branch` is omitted; `--remote` and `--base` must be given when the clause limits them), or `requires_gate` is set and the newest gate record for the commit is missing, failed or ran on a dirty tree. The commit is the tip of the pushed branch for `push` (and for `pr-open --branch`), `--sha` or HEAD for `merge`. For `push` and `pr-open` a `--sha` must equal that branch tip. The terminal check of `grant` and `resume` can be defeated with a pseudo-terminal: see `docs/HOOKS.md` for host deny rules. `gate --record` trusts the caller: record only what really ran.

## State model

- Task: `id`, `title`, `status` (`todo|doing|waiting|done|dropped`), `blocked_by` (decision ids), `claim` (`by`, `at`, `tree`), `wake_at`, `evidence`, `created`, `closed`.
- Decision: `id`, `question`, `options`, `recommend`, `klass`, `status` (`open|taken|answered`), `answer`, `by` (`owner|default`), `at`, `quote` (the owner's words, from `answer --quote`).
- Gate: `name`, `sha`, `clean`, `exit`, `last_line`, `at`, `source` (`run|recorded`), `command`, `cwd`.
- Member: `tree`, `by`, `at`. A worktree joins with `loopctl join` (or its first `start`) and leaves with `loopctl leave`. The stop and session-start hooks act only on a member worktree, so other sessions in the same repository are left alone.

A task is unblocked when every decision in `blocked_by` is `taken` or `answered`. A claim older than `SWE_SKILLS_LOOP_LEASE_MINUTES` (default 120) is ignored. A waiting task becomes runnable once `wake_at` passes. The agent name is `--as`, else `$SWE_SKILLS_LOOP_NAME`, else `agent@<worktree directory name>` when claiming or joining. A fresh claim is yours only when name and worktree both match; `next` without a name counts a `doing` task claimed in the current worktree as yours. Each member keeps its own stall count (`stalled`, `marker`); the continue budget is shared.

`loopctl next` exit codes: 0 task, 3 blocked on the owner, 4 nothing left, 6 waiting (or all remaining work is claimed by others).

## Decision classes

| Class | Examples | Handling |
|---|---|---|
| `reversible` | naming, internal structure, which of two fixes to try first | taken at once when the active grant has `take_recommended`; the owner can veto with `answer` |
| `owner` | publishing, deleting, security posture, spend, product direction, others' work | stays open until the owner answers; other work continues |

## Harness support

Checked against official documentation and local `--help` on 2026-12-26. No row was tested in a live session.

| Harness | Stop hook | Continue output | Session start | Unverified |
|---|---|---|---|---|
| Claude Code | `Stop` | `{"decision":"block","reason":...}`; the harness caps consecutive continuations at 8, reset by a tool call | `additionalContext` | live behaviour |
| Codex CLI | `Stop` in `hooks.json` | same | `additionalContext` | live behaviour; new hooks are skipped until trusted with `/hooks` |
| Grok Build | `Stop` in `.grok/hooks/*.json` (folder trust) | same; cap 8 | reads only `systemMessage` | live behaviour; `PreToolUse` (not installed) |
| Cursor | `stop`, `loop_limit` 10 | `{"followup_message":...}` | `additional_context` | whether the Cursor CLI runs hooks |
| Antigravity | `Stop` in a `hooks.json` group | `{"decision":"continue","reason":...}` | as context guard | **all of it: documentation only** |

The `PreToolUse` deny is installed for Claude Code and Codex only.

## Driver

`loop-drive.sh --claude|--codex|--grok|--cursor|--agy [--continue] [--max-iterations N] [--as NAME] [--dry-run] [-- ARGS]`

| Exit | Meaning |
|---|---|
| 0 | nothing left (also `--help` and `--dry-run`) |
| 2 | usage error |
| 3 | blocked on open decisions (prints the owner page) |
| 4 | three runs without a change in tasks, decisions or HEAD |
| 5 | grant not active |
| 6 | iteration limit reached |

While only waiting tasks remain it sleeps, at most 15 minutes at a time. It never adds a permission-bypass flag.
