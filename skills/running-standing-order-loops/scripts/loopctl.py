#!/usr/bin/env python3
"""State, grant and ledger for standing-order loops (see ../references/loop-protocol.md).

State is shared by every worktree of a repository: $SWE_SKILLS_LOOP_DIR, else
<git common dir>/agent-loop/, else <cwd>/.agent-loop/. Stdlib only.
"""
import argparse
import contextlib
import datetime as dt
import fcntl
import fnmatch
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_LEASE_MINUTES = 120
EXIT_TASK, EXIT_REFUSED, EXIT_USAGE, EXIT_BLOCKED, EXIT_DONE, EXIT_WAITING = 0, 1, 2, 3, 4, 6
ACTIONS = ("push", "pr-open", "pr-edit", "merge")
OPEN_STATUSES = ("todo", "doing", "waiting")
NEVER = ["force-push", "release", "publish", "delete-remote-branch", "history-rewrite"]
OWNER_NOTE = ("Note: agents that cooperate honour this grant; it is not a lock. Before you allow push or merge, "
              "protect the branch with required CI, and deny `loopctl grant` and `loopctl resume` in the "
              "harness permission rules (docs/HOOKS.md, \"Loop guard\").")
PLAIN_NAME = re.compile(r"(?![-+])(?!.*\.\.)[A-Za-z0-9._/-]+")
RULES = [
    "Before any outward step run `loopctl may <action>`: exit 0 means go and cite the clause; exit 1 means ask.",
    "Never write, widen or renew a grant, and never resume a pause. Only the owner can.",
    "Reversible with a recommended option: `loopctl ask ... --class reversible`, take it, continue. "
    "Irreversible, publishing, security, money, product direction, others' work: `--class owner`, "
    "then work on what it does not block.",
    "Run `loopctl gate` on the exact HEAD you will push or merge.",
    "Take work with `loopctl start ID --as NAME`; close it with `loopctl done ID --evidence ...`.",
    "Merge only the commit the gate saw (for example `gh pr merge --match-head-commit <sha>`).",
    "End the turn only when `loopctl next` exits 3, 4 or 6; close with `loopctl status --md`.",
]


class LoopError(Exception):
    pass


# ------------------------------------------------------------------ basics

def now():
    return dt.datetime.now(dt.timezone.utc)


def iso(t):
    return t.isoformat(timespec="seconds")


def parse_iso(text):
    try:
        t = dt.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def git(cwd, *args):
    """Stripped stdout of a git command, or None when it fails."""
    try:
        r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, errors="replace",
                           timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def state_dir(cwd=None):
    cwd = Path(cwd or os.getcwd()).resolve()
    env = os.environ.get("SWE_SKILLS_LOOP_DIR")
    if env:
        return (cwd / env).resolve()
    common = git(cwd, "rev-parse", "--git-common-dir")
    return (cwd / common).resolve() / "agent-loop" if common else cwd / ".agent-loop"


def worktree(cwd=None):
    cwd = Path(cwd or os.getcwd()).resolve()
    return git(cwd, "rev-parse", "--show-toplevel") or str(cwd)


def default_name():
    return os.environ.get("SWE_SKILLS_LOOP_NAME") or None


def agent_name(explicit, tree):
    return explicit or default_name() or f"agent@{Path(tree).name}"


def work_snapshot(cwd, d):
    """A digest of HEAD and the work tree, so that editing an already modified file counts too."""
    top = worktree(cwd)
    seen = [git(top, "rev-parse", "HEAD"), git(top, "status", "--porcelain"),
            git(top, "diff", "--no-ext-diff", "HEAD")]
    for name in (git(top, "ls-files", "--others", "--exclude-standard", "-z") or "").split("\0"):
        path = Path(top) / name
        if not name or d in path.parents:  # the loop's own files are not progress
            continue
        with contextlib.suppress(OSError):
            info = path.lstat()
            seen.append([name, info.st_size, info.st_mtime_ns])
    return hashlib.sha256(json.dumps(seen).encode()).hexdigest()


def ensure_dir(d):
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(d, 0o700)


def write_atomic(path, data):
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
            fh.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def empty_state():
    return {"version": 1, "tasks": [], "decisions": [], "gates": [], "members": [],
            "counters": {"continues_total": 0}, "notified": ""}


def load_state(d):
    """The stored state, or None when there is none. A corrupt file raises."""
    path = d / "state.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise LoopError(f"{path} is not valid JSON; fix or remove it")
    return {**empty_state(), **data}


@contextlib.contextmanager
def transaction(d):
    """Locked read-modify-write of state.json; nothing is written if the body raises."""
    ensure_dir(d)
    fd = os.open(d / "state.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        state = load_state(d) or empty_state()
        yield state
        write_atomic(d / "state.json", state)
    finally:
        os.close(fd)


# ------------------------------------------------------------------- grant

def load_grant(d):
    try:
        data = json.loads((d / "grant.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def grant_status(d, grant=None):
    grant = grant or load_grant(d)
    if not grant:
        return "none"
    expires = parse_iso(grant.get("expires_at"))
    if not expires or expires <= now():
        return "expired"
    return "paused" if (d / "PAUSE").exists() else "active"


def grant_template(hours=8, allow=ACTIONS, branches=None, remotes=None, base=None,
                   take_recommended=True, note="owner's own words", notify="", gate=""):
    clauses = {
        "push": {"branches": branches or ["feat/*", "fix/*", "docs/*"],
                 "remotes": remotes or ["origin"], "requires_gate": True},
        "pr-open": {"requires_gate": True},
        "pr-edit": {},
        "merge": {"requires_gate": True, "base": base or ["main"]},
    }
    start = now()
    return {"version": 1, "granted_at": iso(start), "expires_at": iso(start + dt.timedelta(hours=hours)),
            "note": note, "allow": {a: clauses[a] for a in allow},
            "take_recommended": take_recommended, "never": list(NEVER),
            "never_commands": [],
            "budget": {"max_continues": 200, "max_stalled": 3}, "notify": notify, "gate": gate}


def may(d, cwd, action, branch=None, remote=None, base=None, sha=None):
    """(allowed, one-line clause or reason)."""
    grant = load_grant(d)
    status = grant_status(d, grant)
    if status != "active":
        return False, f"grant is {status}"
    if action in (grant.get("never") or []):
        return False, f"{action} is in the never list"
    clause = (grant.get("allow") or {}).get(action)
    if clause is None:
        return False, f"{action} is not allowed by the grant"
    given = branch
    if not branch and (action == "push" or clause.get("branches") or (sha and action != "merge")):
        branch = git(cwd, "rev-parse", "--abbrev-ref", "HEAD")
    ref = "HEAD"
    if action == "merge":
        ref = f"{sha}^{{commit}}" if sha else ref
    elif given or sha or action == "push":  # the gate must be on the tip of what goes out
        ref = f"refs/heads/{branch}"
    for label, key, value in (("branch", "branches", branch), ("remote", "remotes", remote),
                              ("base", "base", base)):
        if value is not None and not PLAIN_NAME.fullmatch(value):
            return False, f"{label} {value} is not a plain name"
        globs = clause.get(key)
        if not globs:
            continue
        if not value:
            return False, f"pass --{label}; the grant limits it to {','.join(globs)}"
        if not any(fnmatch.fnmatchcase(value, g) for g in globs):
            return False, f"{label} {value} does not match {','.join(globs)}"
    commit = git(cwd, "rev-parse", "--verify", "--quiet", "--end-of-options", ref)
    if not commit and (sha or clause.get("requires_gate")):
        return False, f"cannot resolve {ref} to a commit"
    if sha and action != "merge" and git(cwd, "rev-parse", "--verify", "--quiet", "--end-of-options",
                                         f"{sha}^{{commit}}") != commit:
        return False, f"--sha {sha} is not the tip of {ref}"
    proof = f"; commit {commit}" if action == "merge" and commit else ""
    if clause.get("requires_gate"):
        state = load_state(d) or empty_state()
        records = [g for g in state["gates"] if g.get("sha") == commit]
        at = f"{ref} at {commit[:12]}"
        if not records:
            return False, f"no gate recorded for {at}"
        last = records[-1]
        if last.get("exit") != 0:
            return False, f"newest gate {last.get('name')} for {at} failed"
        if not last.get("clean"):
            return False, f"gate {last.get('name')} ran on a dirty tree"
        wanted = grant.get("gate")
        if wanted and (last.get("source") != "run" or last.get("command") != wanted
                       or last.get("cwd") != worktree(cwd)):
            return False, (f"the grant needs its own gate to run on {at}: "
                           f"`loopctl gate` in this worktree runs `{wanted}`")
        how = "ran and passed" if last.get("source") == "run" else "was recorded as passed (not run here)"
        proof = f"; gate {last.get('name')} {how} at {commit[:12]}"
        proof += f"; commit {commit}" if action == "merge" else ""
    detail = json.dumps(clause, sort_keys=True)
    return True, f"grant allows {action} {detail} until {grant.get('expires_at')}{proof}"


# ------------------------------------------------------------------ ledger

def next_id(items, prefix):
    return f"{prefix}{max((int(i['id'][1:]) for i in items), default=0) + 1}"


def find(items, ident):
    for item in items:
        if item["id"] == ident:
            return item
    raise LoopError(f"unknown id {ident}")


def resolved(state):
    return {d["id"] for d in state["decisions"] if d["status"] in ("taken", "answered")}


def is_blocked(task, done_ids):
    return any(b not in done_ids for b in task.get("blocked_by") or [])


def fresh_claim(task, at=None):
    claim = task.get("claim")
    if not claim:
        return None
    try:
        lease = float(os.environ.get("SWE_SKILLS_LOOP_LEASE_MINUTES", DEFAULT_LEASE_MINUTES))
    except ValueError:
        lease = DEFAULT_LEASE_MINUTES
    taken = parse_iso(claim.get("at"))
    if not taken or (at or now()) - taken > dt.timedelta(minutes=lease):
        return None
    return claim


def sleeping(task, at):
    wake = parse_iso(task.get("wake_at"))
    return task["status"] == "waiting" and wake is not None and wake > at


def _same_agent(claim, name, tree):
    """A claim is one's own only when both the name and the worktree match."""
    return claim.get("by") == name and (tree is None or claim.get("tree") == tree)


def compute_next(state, name=None, tree=None):
    """(exit code, task or None, wake_at or None) for the agent `name` in worktree `tree`."""
    at, done_ids = now(), resolved(state)
    live = [t for t in state["tasks"] if t["status"] in OPEN_STATUSES]
    if not live:
        return EXIT_DONE, None, None
    ready = [t for t in live if not is_blocked(t, done_ids) and not sleeping(t, at)]
    for task in ready:
        claim = task.get("claim") or {}
        mine = _same_agent(claim, name, tree) if name else (tree is not None and claim.get("tree") == tree)
        if task["status"] == "doing" and mine:
            return EXIT_TASK, task, None
    for task in ready:
        claim = fresh_claim(task, at)
        if not claim or (name and _same_agent(claim, name, tree)):
            return EXIT_TASK, task, None
    wakes = sorted((t for t in live if sleeping(t, at) and not is_blocked(t, done_ids)),
                   key=lambda t: parse_iso(t["wake_at"]))
    if wakes:
        return EXIT_WAITING, None, wakes[0]["wake_at"]
    if ready:  # everything runnable is claimed by another agent
        return EXIT_WAITING, None, None
    return EXIT_BLOCKED, None, None


def is_member(state, tree):
    """Whether worktree `tree` joined the loop. Only members are kept going by the stop hook."""
    return any(m.get("tree") == tree for m in state.get("members") or [])


def enrol(state, tree, name):
    members = state.get("members") or []
    old = next((m for m in members if m.get("tree") == tree), {})  # keeps its stall count
    state["members"] = [m for m in members if m.get("tree") != tree]
    state["members"].append({**old, "tree": tree, "by": name, "at": iso(now())})


def open_decisions(state):
    return [d for d in state["decisions"] if d["status"] == "open"]


def work_word(state):
    if not state or not state["tasks"]:
        return "idle"
    at, done_ids = now(), resolved(state)
    live = [t for t in state["tasks"] if t["status"] in OPEN_STATUSES]
    if not live:
        return "done"
    free = [t for t in live if not is_blocked(t, done_ids)]
    if any(not sleeping(t, at) for t in free):
        return "work"
    return "waiting" if free else "blocked"


def marker(state, head):
    seed = [[(t["id"], t["status"]) for t in state["tasks"]],
            [(d["id"], d["status"]) for d in state["decisions"]], head]
    return hashlib.sha256(json.dumps(seed).encode()).hexdigest()[:16]


def counts(state):
    done_ids = resolved(state)
    out = dict.fromkeys(("todo", "doing", "waiting", "blocked", "done"), 0)
    for t in state["tasks"]:
        key = t["status"]
        if key in OPEN_STATUSES and is_blocked(t, done_ids):
            key = "blocked"
        if key in out:
            out[key] += 1
    return out


def grant_line(d):
    grant = load_grant(d)
    status = grant_status(d, grant)
    if status == "none":
        return "grant: none"
    return (f"grant: {status}, expires {grant.get('expires_at')}, "
            f"allows {', '.join(grant.get('allow') or {}) or 'nothing'}")


def options_text(dec):
    rec = dec.get("recommend")
    opts = sorted(dec.get("options") or [], key=lambda o: o != rec)
    return ", ".join(f"{o} (recommended)" if o == rec else o for o in opts)


def render_md(d, state):
    lines = [grant_line(d), "", "## Tasks"]
    done_ids = resolved(state)
    for t in state["tasks"]:
        note = f" (blocked on {', '.join(b for b in t['blocked_by'] if b not in done_ids)})" \
            if t["status"] in OPEN_STATUSES and is_blocked(t, done_ids) else ""
        lines.append(f"- {t['id']} [{t['status']}] {t['title']}{note}")
    lines += ["", "## Decisions needed"]
    pending = open_decisions(state)
    for n, dec in enumerate(pending, 1):
        lines.append(f"{n}. {dec['id']} {dec['question']} Options: {options_text(dec)}")
    if not pending:
        lines.append("None.")
    taken = [x for x in state["decisions"] if x["status"] == "taken"]
    if taken:
        lines += ["", "## Taken by default (veto with `loopctl answer ID VALUE`)"]
        lines += [f"- {x['id']} {x['question']} -> {x['answer']}" for x in taken]
    return "\n".join(lines)


def render_prompt(d, state, task, name):
    lines = ["Continue the standing-order loop (skill: running-standing-order-loops).",
             grant_line(d), f"Task {task['id']}: {task['title']}"]
    if name:
        lines.append(f"Your agent name: {name}")
    pending = open_decisions(state)
    if pending:
        lines.append("Open decisions (work around them): "
                     + "; ".join(f"{x['id']} {x['question']}" for x in pending))
    return "\n".join(lines + ["Rules:"] + [f"- {r}" for r in RULES])


def report_line(d):
    state = load_state(d) or empty_state()
    grant = load_grant(d) or {}
    tally = ", ".join(f"{k} {v}" for k, v in counts(state).items())
    limit = (grant.get("budget") or {}).get("max_continues", "-")
    expires = f", expires {grant['expires_at']}" if grant.get("expires_at") else ""
    return (f"grant {grant_status(d)}{expires}; {tally}; open decisions {len(open_decisions(state))}; "
            f"continues {state['counters']['continues_total']}/{limit}")


# ---------------------------------------------------------------- commands

def cmd_init(a, d):
    with transaction(d):
        pass
    print(f"initialised {d}")


def cmd_add(a, d):
    blockers = [x.strip() for x in (a.blocked_by or "").split(",") if x.strip()]
    with transaction(d) as state:
        for b in blockers:
            find(state["decisions"], b)
        ident = next_id(state["tasks"], "T")
        state["tasks"].append({"id": ident, "title": a.title, "status": "todo", "blocked_by": blockers,
                               "claim": None, "wake_at": None, "evidence": "",
                               "created": iso(now()), "closed": None})
    print(ident)


def cmd_start(a, d):
    tree = worktree()
    name = agent_name(a.name, tree)
    with transaction(d) as state:
        task = find(state["tasks"], a.id)
        claim = fresh_claim(task)
        if task["status"] not in OPEN_STATUSES:
            raise LoopError(f"{a.id} is {task['status']}")
        if claim and not _same_agent(claim, name, tree):
            raise LoopError(f"{a.id} is claimed by {claim['by']} in {claim.get('tree')}")
        if is_blocked(task, resolved(state)):
            raise LoopError(f"{a.id} is blocked on a decision")
        task.update(status="doing", wake_at=None, claim={"by": name, "at": iso(now()), "tree": tree})
        enrol(state, tree, name)
    print(f"{a.id} doing by {name}")


def cmd_join(a, d):
    tree = worktree()
    name = agent_name(a.name, tree)
    with transaction(d) as state:
        enrol(state, tree, name)
    print(f"joined: {tree} as {name}")


def cmd_leave(a, d):
    tree = worktree()
    with transaction(d) as state:
        state["members"] = [m for m in state.get("members") or [] if m.get("tree") != tree]
    print(f"left: {tree}")


def close_task(d, ident, status, evidence):
    with transaction(d) as state:
        task = find(state["tasks"], ident)
        task.update(status=status, claim=None, wake_at=None, evidence=evidence or "", closed=iso(now()))
    print(f"{ident} {status}")


def cmd_done(a, d):
    close_task(d, a.id, "done", a.evidence)


def cmd_drop(a, d):
    close_task(d, a.id, "dropped", a.why)


def cmd_wait(a, d):
    wake = iso(now() + dt.timedelta(minutes=a.minutes))
    with transaction(d) as state:
        task = find(state["tasks"], a.id)
        if task["status"] not in OPEN_STATUSES:
            raise LoopError(f"{a.id} is {task['status']}")
        task.update(status="waiting", wake_at=wake, claim=None, until=a.until or "")
    print(f"{a.id} waiting until {wake}")


def cmd_ask(a, d):
    options = [o.strip() for o in a.options.split("|") if o.strip()]
    if a.recommend not in options:
        raise LoopError("--recommend must be one of --options")
    blocks = [x.strip() for x in (a.blocks or "").split(",") if x.strip()]
    grant = load_grant(d)
    take = (a.klass == "reversible" and grant_status(d, grant) == "active"
            and bool(grant.get("take_recommended")))
    with transaction(d) as state:
        tasks = [find(state["tasks"], t) for t in blocks]
        ident = next_id(state["decisions"], "D")
        state["decisions"].append({
            "id": ident, "question": a.question, "options": options, "recommend": a.recommend,
            "klass": a.klass, "status": "taken" if take else "open",
            "answer": a.recommend if take else None, "by": "default" if take else None,
            "at": iso(now())})
        if not take:
            for task in tasks:
                task["blocked_by"].append(ident)
    print(f"{ident} taken: {a.recommend}" if take else f"{ident} open")


def cmd_answer(a, d):
    with transaction(d) as state:
        dec = find(state["decisions"], a.id)
        if dec["status"] not in ("open", "taken"):
            raise LoopError(f"{a.id} is already {dec['status']}")
        dec.update(status="answered", answer=a.value, by=a.by, at=iso(now()), quote=a.quote or "")
    print(f"{a.id} answered: {a.value}")


def cmd_next(a, d):
    state = load_state(d) or empty_state()
    name = a.name or default_name()
    code, task, wake = compute_next(state, name, worktree())
    if a.json:
        print(json.dumps({"exit": code, "task": task, "wake_at": wake}))
    elif code == EXIT_TASK:
        print(render_prompt(d, state, task, name) if a.prompt else f"{task['id']} {task['title']}")
    elif code == EXIT_BLOCKED:
        print("blocked: " + ", ".join(x["id"] for x in open_decisions(state)))
    elif code == EXIT_DONE:
        print("done: nothing left")
    else:
        print(f"waiting until {wake}" if wake else "waiting: the rest is claimed by other agents")
    return code


def cmd_status(a, d):
    state = load_state(d)
    word, grant = work_word(state), grant_status(d)
    state = state or empty_state()
    if a.porcelain:
        print(f"{word} {grant}")
    elif a.json:
        wake = compute_next(state)[2]
        seconds = max(0, int((parse_iso(wake) - now()).total_seconds()) + 1) if wake else None
        print(json.dumps({"work": word, "grant": grant, "counts": counts(state),
                          "open_decisions": [x["id"] for x in open_decisions(state)],
                          "marker": marker(state, git(os.getcwd(), "rev-parse", "HEAD")),
                          "wake_in_seconds": seconds}))
    elif a.md:
        print(render_md(d, state))
    else:
        print(report_line(d))


def cmd_gate(a, d):
    cwd = git(os.getcwd(), "rev-parse", "--show-toplevel")
    sha = cwd and git(cwd, "rev-parse", "HEAD")
    if not sha:
        raise LoopError("gate needs a git commit")
    clean = git(cwd, "status", "--porcelain") == ""
    command = a.command[1:] if a.command[:1] == ["--"] else a.command
    source, text = "run", ""
    if a.record:
        if command or not a.evidence or not a.name:
            raise LoopError("--record needs --name and --evidence, and no command")
        name, code, output, source = a.name, 0 if a.record == "pass" else 1, a.evidence, "recorded"
    else:
        if not command:  # the gate the owner named in the grant
            text = (load_grant(d) or {}).get("gate") or ""
            command = shlex.split(text)
        if not command:
            raise LoopError("give a command after --, use --record, or have the owner grant with --gate")
        text = text or shlex.join(command)
        name = a.name or Path(command[0]).name
        try:
            r = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, errors="replace")
            code, output = r.returncode, r.stdout
        except OSError as exc:
            code, output = 127, str(exc)
    lines = [ln.strip() for ln in output.splitlines() if ln.strip()]
    last = (lines[-1] if lines else "")[:300]
    with transaction(d) as state:
        state["gates"] = state["gates"][-99:] + [
            {"name": name, "sha": sha, "clean": clean, "exit": code, "last_line": last, "at": iso(now()),
             "source": source, "command": text, "cwd": cwd}]
    dirty = "" if clean else " (dirty tree)"
    print(f"GATE {name} {'PASS' if code == 0 else 'FAIL'} {sha[:12]}{dirty} {last}".rstrip())
    return 0 if code == 0 else EXIT_REFUSED


def cmd_may(a, d):
    ok, why = may(d, os.getcwd(), a.action, a.branch, a.remote, a.base, a.sha)
    print(why if ok else f"no: {why}; ask the owner")
    return 0 if ok else EXIT_REFUSED


def is_interactive():
    return sys.stdin.isatty()


def confirm_owner(what):
    if not is_interactive():
        print(f"only the owner can {what}; run this in your own terminal", file=sys.stderr)
        return False
    try:
        return input(f"Type yes to {what}: ").strip() == "yes"
    except EOFError:
        return False


def split_list(text):
    return [x.strip() for x in (text or "").split(",") if x.strip()] or None


def cmd_grant(a, d):
    if a.template:
        print(json.dumps(grant_template(), indent=2))
        return 0
    if a.revoke:
        (d / "grant.json").unlink(missing_ok=True)
        print("grant revoked")
        return 0
    if a.show:
        grant = load_grant(d)
        print(json.dumps({"status": grant_status(d, grant), **grant}, indent=2) if grant else "grant: none")
        return 0
    allow = split_list(a.allow)
    if not a.hours or a.hours <= 0 or not allow:
        raise LoopError("grant needs --hours N and --allow")
    unknown = [x for x in allow if x not in ACTIONS]
    if unknown:
        raise LoopError(f"unknown action: {', '.join(unknown)}")
    grant = grant_template(a.hours, allow, split_list(a.branches), split_list(a.remotes),
                           split_list(a.base), a.take_recommended, a.note or "", a.notify or "",
                           a.gate or "")
    print(json.dumps(grant, indent=2))
    if {"push", "merge"} & set(allow):
        print(OWNER_NOTE)
    if not confirm_owner("grant"):
        return EXIT_USAGE
    with transaction(d) as state:  # a new grant starts a new budget
        state["counters"] = empty_state()["counters"]
        for member in state["members"]:
            member.pop("stalled", None)
            member.pop("marker", None)
        write_atomic(d / "grant.json", grant)
    paused = " (still paused; run resume)" if (d / "PAUSE").exists() else ""
    print(f"granted until {grant['expires_at']}{paused}")
    return 0


def cmd_pause(a, d):
    ensure_dir(d)
    os.close(os.open(d / "PAUSE", os.O_WRONLY | os.O_CREAT, 0o600))
    print("paused")


def cmd_resume(a, d):
    if not confirm_owner("resume"):
        return EXIT_USAGE
    (d / "PAUSE").unlink(missing_ok=True)
    print("resumed")
    return 0


def build_parser():
    ap = argparse.ArgumentParser(prog="loopctl", description=__doc__.splitlines()[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, func, help_text):
        p = sub.add_parser(name, help=help_text, allow_abbrev=False)
        p.set_defaults(func=func)
        return p

    add("init", cmd_init, "create the state dir")
    p = add("add", cmd_add, "add a task")
    p.add_argument("title")
    p.add_argument("--blocked-by")
    p = add("start", cmd_start, "claim a task")
    p.add_argument("id")
    p.add_argument("--as", dest="name")
    p = add("done", cmd_done, "close a task")
    p.add_argument("id")
    p.add_argument("--evidence")
    p = add("drop", cmd_drop, "abandon a task")
    p.add_argument("id")
    p.add_argument("--why", required=True)
    p = add("wait", cmd_wait, "park a task")
    p.add_argument("id")
    p.add_argument("--minutes", type=float, required=True)
    p.add_argument("--until")
    p = add("ask", cmd_ask, "record a decision")
    p.add_argument("question")
    p.add_argument("--options", required=True, help='"a|b"')
    p.add_argument("--recommend", required=True)
    p.add_argument("--class", dest="klass", choices=("reversible", "owner"), required=True)
    p.add_argument("--blocks", help="T1,T2")
    p = add("answer", cmd_answer, "record the owner's answer")
    p.add_argument("id")
    p.add_argument("value")
    p.add_argument("--by", choices=("owner",), default="owner")
    p.add_argument("--quote", help="the owner's own words, verbatim")
    p = add("next", cmd_next, "next unblocked task (exit 0, 3 blocked, 4 done, 6 waiting)")
    p.add_argument("--as", dest="name")
    p.add_argument("--prompt", action="store_true")
    p.add_argument("--json", action="store_true")
    p = add("status", cmd_status, "summary")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--porcelain", action="store_true")
    g.add_argument("--json", action="store_true")
    g.add_argument("--md", action="store_true")
    p = add("gate", cmd_gate, "run or record a check for HEAD")
    p.add_argument("--name")
    p.add_argument("--record", choices=("pass", "fail"))
    p.add_argument("--evidence")
    p.add_argument("command", nargs=argparse.REMAINDER)
    p = add("may", cmd_may, "is an outward action granted?")
    p.add_argument("action")
    p.add_argument("--branch")
    p.add_argument("--remote")
    p.add_argument("--base")
    p.add_argument("--sha", help="the commit to merge (default HEAD); else must be the branch tip")
    p = add("grant", cmd_grant, "owner only: grant authority")
    p.add_argument("--hours", type=float)
    p.add_argument("--allow", help=",".join(ACTIONS))
    p.add_argument("--branches")
    p.add_argument("--remotes", "--remote")
    p.add_argument("--base")
    p.add_argument("--take-recommended", action="store_true")
    p.add_argument("--note")
    p.add_argument("--notify")
    p.add_argument("--gate", help="the one check command that counts, e.g. scripts/verify.sh")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--show", action="store_true")
    g.add_argument("--revoke", action="store_true")
    g.add_argument("--template", action="store_true")
    p = add("join", cmd_join, "put this worktree's session in the loop")
    p.add_argument("--as", dest="name")
    add("leave", cmd_leave, "take this worktree out of the loop")
    add("pause", cmd_pause, "stop the loop")
    add("resume", cmd_resume, "owner only: lift a pause")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args, state_dir()) or 0
    except (LoopError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_REFUSED


if __name__ == "__main__":
    sys.exit(main())
