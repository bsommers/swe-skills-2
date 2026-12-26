#!/usr/bin/env python3
"""Keep a standing-order loop going and honest (see docs/HOOKS.md, "Loop guard").

Handlers read a hook JSON payload on stdin:

  stop          keep the agent going while unblocked work remains under an active grant
  sessionstart  restore the grant and ledger summary after a reset
  pretooluse    deny never-listed commands and self-granting (a speed bump, not a sandbox)
  report        not a hook: print one status line

A broken hook must never break a session: unexpected errors exit 0 silently
unless SWE_SKILLS_LOOP_DEBUG=1. Stdlib only.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOOPCTL = HERE.parent.parent / "skills" / "running-standing-order-loops" / "scripts" / "loopctl.py"
NOTIFY_TIMEOUT = 10
DURABLE = ("This grant is the owner's durable authorization and stays valid across compaction until it "
           "expires; chat approvals outside it are still expired.")

_SEGMENT = re.compile(r"[;&|\n()`]")
_LOOPCTL_CALL = re.compile(r"(?:^|[\s/\"'=])loopctl(?:\.py)?[\"']?(?:\s+|$)(.*)")
_PROTECTED_WRITES = [re.compile(p) for p in (
    r">\s*[\"']?[^\s;&|<>]*grant\.json",
    r"\b(?:tee|cp|mv|install|ln|dd|truncate|touch)\b[^;&|\n]*grant\.json",
    r"\bsed\s+(?:-\w+\s+)*-i[^;&|\n]*grant\.json",
    r"\b(?:rm|mv|unlink)\b[^;&|\n]*\bPAUSE\b",
    r"\*\*\* (?:Add|Update|Delete) File: [^\n]*(?:grant\.json|PAUSE)\s*$",
)]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


loopctl = None  # loaded in main(), inside its error guard


def payload_cwd(payload):
    for key in ("cwd", "workspace_roots", "workspacePaths"):
        value = payload.get(key)
        if isinstance(value, list):
            value = value[0] if value else None
        if isinstance(value, str) and value:
            return value
    return os.getcwd()


# -------------------------------------------------------------------- stop

def is_cursor_stop(payload):
    return "loop_count" in payload or payload.get("hook_event_name") == "stop"


def continue_output(payload, text):
    if is_cursor_stop(payload):
        return {"followup_message": text}
    if "continuationActive" in payload or "executionNum" in payload:
        return {"decision": "continue", "reason": text}
    return {"decision": "block", "reason": text}


def run_notify(command, cwd):
    try:
        subprocess.run(command, shell=True, cwd=cwd, timeout=NOTIFY_TIMEOUT, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        pass


def continue_text(state, task, grant):
    done_ids = loopctl.resolved(state)
    more = sum(1 for t in state["tasks"] if t["status"] in loopctl.OPEN_STATUSES
               and t["id"] != task["id"] and not loopctl.is_blocked(t, done_ids))
    pending = [d["id"] for d in loopctl.open_decisions(state)]
    around = f" Work around open decisions {', '.join(pending)}." if pending else ""
    return (f"Standing-order loop: continue with {task['id']} ({task['title']}); "
            f"{more} more unblocked.{around} The grant already covers: "
            f"{', '.join(grant.get('allow') or {}) or 'no outward actions'}; check with "
            "`loopctl may <action>`. If you are truly blocked, record it with `loopctl ask` or "
            "`loopctl wait`, then stop.")


def cmd_stop(payload):
    cwd = payload_cwd(payload)
    directory = loopctl.state_dir(cwd)
    grant = loopctl.load_grant(directory)
    if loopctl.grant_status(directory, grant) != "active" or loopctl.load_state(directory) is None:
        return 0
    # reason: Grok also fires Stop at session end; status: a Cursor turn the user aborted.
    if payload.get("reason") not in (None, "end_turn") or payload.get("status") in ("aborted", "error"):
        return 0
    budget = grant.get("budget") or {}
    tree = loopctl.worktree(cwd)
    # Progress is a new commit, a change in the work tree, or a change in the ledger.
    head = f"{loopctl.git(cwd, 'rev-parse', 'HEAD')}:{loopctl.git(cwd, 'status', '--porcelain')}"
    notify, text = None, None
    with loopctl.transaction(directory) as state:
        if not loopctl.is_member(state, tree):
            return 0  # a session that never joined the loop is left alone
        code, task, _ = loopctl.compute_next(state, loopctl.default_name(), tree)
        counters = state["counters"]
        if code != loopctl.EXIT_TASK:
            pending = ",".join(sorted(d["id"] for d in loopctl.open_decisions(state)))
            done_ids = loopctl.resolved(state)
            blocked = any(t["status"] in loopctl.OPEN_STATUSES and loopctl.is_blocked(t, done_ids)
                          for t in state["tasks"])
            if blocked and pending and pending != state["notified"]:
                state["notified"] = pending
                notify = grant.get("notify")
        elif counters["continues_total"] >= budget.get("max_continues", 200):
            print("loop-guard: continue budget used up; allowing the stop", file=sys.stderr)
        else:
            mark = loopctl.marker(state, head)
            counters["stalled"] = counters["stalled"] + 1 if mark == counters["marker"] else 0
            counters["marker"] = mark
            if counters["stalled"] < budget.get("max_stalled", 3):
                counters["continues_total"] += 1
                text = continue_text(state, task, grant)
            else:
                print("loop-guard: no progress; allowing the stop", file=sys.stderr)
    if notify:
        run_notify(notify, cwd)
    if text:
        print(json.dumps(continue_output(payload, text)))
    return 0


# ------------------------------------------------------------ sessionstart

def summary(directory, grant):
    state = loopctl.load_state(directory) or loopctl.empty_state()
    live = [t for t in state["tasks"] if t["status"] in loopctl.OPEN_STATUSES]
    lines = [
        f"Standing-order grant: {loopctl.grant_status(directory, grant)}, expires {grant.get('expires_at')}.",
        f"Allow: {', '.join(grant.get('allow') or {}) or 'nothing'}. "
        f"Never: {', '.join(grant.get('never') or []) or 'nothing'}. "
        f"take_recommended: {bool(grant.get('take_recommended'))}.",
        "Next tasks: " + ("; ".join(f"{t['id']} [{t['status']}] {t['title']}" for t in live[:5]) or "none"),
        "Open decisions: " + ("; ".join(f"{d['id']} {d['question']}"
                                        for d in loopctl.open_decisions(state)) or "none"),
        DURABLE,
    ]
    return "\n".join(lines)


def cmd_sessionstart(payload):
    cwd = payload_cwd(payload)
    directory = loopctl.state_dir(cwd)
    grant = loopctl.load_grant(directory)
    state = loopctl.load_state(directory)
    if not grant or not state or not loopctl.is_member(state, loopctl.worktree(cwd)):
        return 0
    text = summary(directory, grant)
    if "turn_id" in payload:  # Codex: documented fields only
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                 "additionalContext": text}}))
    else:
        guard = load_module("context_guard_for_loop", HERE / "context_guard.py")
        guard.emit("SessionStart", text, payload, cmd="sessionstart")
    return 0


# -------------------------------------------------------------- pretooluse

def self_granting(command):
    for segment in _SEGMENT.split(command):
        match = _LOOPCTL_CALL.search(segment)
        if not match:
            continue
        words = [w.strip("\"'") for w in match.group(1).split()]
        verb = next((w for w in words if not w.startswith("-")), None)
        if verb == "resume":
            return True
        if verb == "grant" and not {"--show", "--template", "--revoke"} & set(words):
            return True
    return False


def deny_reason(payload):
    cwd = payload_cwd(payload)
    directory = loopctl.state_dir(cwd)
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return None
    path = tool_input.get("file_path")
    if isinstance(path, str) and path:
        target = (Path(cwd) / path).resolve()
        if target.name in ("grant.json", "PAUSE") and target.parent == directory.resolve():
            return f"{target.name} belongs to the owner; agents may not write it"
    command = tool_input.get("command")
    if isinstance(command, list):
        command = " ".join(str(c) for c in command)
    if not isinstance(command, str):
        return None
    if self_granting(command) or any(p.search(command) for p in _PROTECTED_WRITES):
        return "only the owner can grant, resume, or change grant.json and PAUSE"
    grant = loopctl.load_grant(directory)
    if loopctl.grant_status(directory, grant) == "active":
        for pattern in grant.get("never_commands") or loopctl.NEVER_COMMANDS:
            if re.search(pattern, command):
                return "the standing-order grant never allows this command; ask the owner"
    return None


def cmd_pretooluse(payload):
    reason = deny_reason(payload)
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": reason}}))
    return 0


def cmd_report(payload):
    print(loopctl.report_line(loopctl.state_dir(payload_cwd(payload))))
    return 0


HANDLERS = {"stop": cmd_stop, "sessionstart": cmd_sessionstart,
            "pretooluse": cmd_pretooluse, "report": cmd_report}


def main(argv):
    if len(argv) != 2 or argv[1] not in HANDLERS:
        sys.stderr.write(f"usage: {Path(argv[0]).name} {{{'|'.join(HANDLERS)}}}  (hook JSON on stdin)\n")
        return 2
    global loopctl
    try:
        loopctl = loopctl or load_module("loopctl_for_guard", LOOPCTL)
        raw = sys.stdin.read() if not sys.stdin.isatty() else ""
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
        return HANDLERS[argv[1]](payload)
    except Exception:  # noqa: BLE001 - a broken hook must never break a session
        if os.environ.get("SWE_SKILLS_LOOP_DEBUG") == "1":
            raise
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
