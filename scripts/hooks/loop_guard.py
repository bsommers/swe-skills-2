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
import shlex
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RULES = HERE / "loop_rules.py"
LOOPCTL = HERE.parent.parent / "skills" / "running-standing-order-loops" / "scripts" / "loopctl.py"
NOTIFY_TIMEOUT = 10
DURABLE = ("This grant is the owner's durable authorization and stays valid across compaction until it "
           "expires; chat approvals outside it are still expired.")

def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


loopctl = rules = None  # loaded in main(), inside its error guard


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
    head = loopctl.work_snapshot(cwd, directory)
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
            # per member, so idle agents do not reset each other's stall count
            member = next(m for m in state["members"] if m.get("tree") == tree)
            mark = loopctl.marker(state, head)
            member["stalled"] = member.get("stalled", 0) + 1 if mark == member.get("marker") else 0
            member["marker"] = mark
            if member["stalled"] < budget.get("max_stalled", 3):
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

OWNER_ONLY = "only the owner can grant, resume, or change grant.json and PAUSE"
TRIPWIRE_REASON = ("this touches the grant or loop state: only plain reads are allowed, so run the read on "
                   "its own line (for example `loopctl grant --show`). Only the owner can grant or resume")
NEVER_REASON = "the standing-order grant never allows this command; ask the owner"


def protected(path, names, cwd, directory):
    """Whether `path` is one of `names` inside the real state dir."""
    path = os.path.expandvars(os.path.expanduser(path))
    if "$" in path:  # cannot be resolved here; judge by what it spells
        return Path(path).name in names and ("agent-loop" in path or "LOOP_DIR" in path)
    target = (Path(cwd) / path).resolve()
    return target.name in names and target.parent == directory.resolve()


def never_applies(cwd, directory, grant):
    """The never list binds only a member worktree under an active grant."""
    if loopctl.grant_status(directory, grant) != "active":
        return False
    state = loopctl.load_state(directory)
    return bool(state) and loopctl.is_member(state, loopctl.worktree(cwd))


def patch_reason(text, cwd, directory):
    if any(rules.marked(p) or protected(p, rules.BOTH, cwd, directory) for p in rules.patch_files(text)):
        return OWNER_ONLY
    return None


UNPARSED_REASON = "the command cannot be tokenised and mentions git with a force word; ask the owner"
SHELL_TOOLS = ("bash", "shell", "run_shell_command", "run_command", "run_terminal_cmd")


def owner_reason(parsed, command, cwd, directory):
    """Why the command is the owner's alone, else None."""
    here = cwd
    for c in parsed:
        code = rules.inline_code(c.argv) or c.text
        if code and (rules.owner_text(code) or rules.marked(code)):
            return TRIPWIRE_REASON
        if rules.self_granting(c.argv, rules.runs_arguments(c.argv)) or rules.find_removes(c.argv):
            return OWNER_ONLY
        if any(protected(p, names, here, directory) for p, names in rules.writes(c.argv, c.redirects)):
            return OWNER_ONLY
        name = rules.base(c.argv[0]) if c.argv else ""
        if name == "cd" and len(c.argv) > 1:
            here = str(Path(here) / os.path.expandvars(os.path.expanduser(c.argv[1])))
        elif name == "apply_patch" and patch_reason(command, here, directory):
            return OWNER_ONLY
    # fail closed: beside the grant file or the state dir, only plain reads run
    if any(map(rules.names_marker, parsed)) and not all(map(rules.plain_read, parsed)):
        return TRIPWIRE_REASON
    return None


def command_reason(command, cwd, directory):
    try:
        scripts = rules.flatten(command)
        parsed = list(rules.commands(scripts))
    except (ValueError, RecursionError):
        scripts, parsed = [], None
    reason = owner_reason(parsed, command, cwd, directory) if parsed is not None else None
    # ANSI-C quoting is beyond this tokeniser, so such text is also judged as a whole
    if not reason and (parsed is None or "$'" in command):
        text = command.replace("\\\n", "")
        if rules.owner_text(text) or rules.marked(text):
            reason = TRIPWIRE_REASON
    if reason:
        return reason
    grant = loopctl.load_grant(directory)
    if not never_applies(cwd, directory, grant):
        return None
    if parsed is None:
        return UNPARSED_REASON if rules.looks_destructive(command) else None
    for c in parsed:
        code = rules.inline_code(c.argv) or c.text
        if rules.destructive(c.argv, rules.runs_arguments(c.argv)) or (code and rules.looks_destructive(code)):
            return NEVER_REASON
    extra = grant.get("never_commands") or []  # the owner's own additions
    if any(re.search(pattern, script) for pattern in extra for script in scripts):
        return NEVER_REASON
    return None


def deny_reason(payload):
    cwd = payload_cwd(payload)
    directory = loopctl.state_dir(cwd)
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return None
    path = tool_input.get("file_path")
    if isinstance(path, str) and path:
        target = (Path(cwd) / path).resolve()
        if target.name in rules.BOTH and target.parent == directory.resolve():
            return f"{target.name} belongs to the owner; agents may not write it"
    command = tool_input.get("command")
    tool = str(payload.get("tool_name") or "").lower()
    if isinstance(command, list):
        words = [str(c) for c in command]
        if words[:1] == ["apply_patch"]:
            return patch_reason("\n".join(words[1:]), cwd, directory)
        shell = len(words) == 3 and rules.base(words[0]) in ("sh", "bash", "zsh") and words[1] in ("-c", "-lc")
        command = words[2] if shell else shlex.join(words)
    if not isinstance(command, str):
        return None
    if "apply_patch" in tool:  # a patch: only its file headers count
        return patch_reason(command, cwd, directory)
    lines = command.strip().split("\n")
    if lines[0].strip() == "*** Begin Patch" and lines[-1].strip() == "*** End Patch":
        # a shell would run a patch's lines, so only another tool's patch skips the shell checks
        reason = patch_reason(command, cwd, directory)
        if reason or tool not in SHELL_TOOLS:
            return reason
    return command_reason(command, cwd, directory)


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
    global loopctl, rules
    try:
        rules = rules or load_module("loop_rules_for_guard", RULES)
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
