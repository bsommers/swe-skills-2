#!/usr/bin/env python3
"""Opt-in installer for the context-guard hooks (see docs/HOOKS.md).

Claude Code: merges UserPromptSubmit / PreCompact / SessionStart entries into a
settings.json (user-level by default, or a project's .claude/settings.json).
Antigravity (agy): writes a plugin-root hooks.json with SessionStart and PreInvocation entries
and gitignores it, so installing the plugin never activates hooks for anyone who did not ask for them.

Usage:
  scripts/hooks/install-hooks.py --claude [--project DIR] [--dry-run] [--uninstall]
  scripts/hooks/install-hooks.py --agy    [--dry-run] [--uninstall]
  scripts/hooks/install-hooks.py --grok   [--project DIR] [--dry-run] [--uninstall]
  scripts/hooks/install-hooks.py --grok-user [--dry-run] [--uninstall]
  scripts/hooks/install-hooks.py --cursor [--project DIR] [--dry-run] [--uninstall]
  scripts/hooks/install-hooks.py --cursor-user [--dry-run] [--uninstall]
  scripts/hooks/install-hooks.py --loop --claude|--grok|--grok-user|--cursor|--cursor-user|--agy|--codex|--codex-user
                                   [--project DIR] [--dry-run] [--uninstall]
--loop adds only the standing-order loop-guard entries (opt-in). A plain --uninstall removes everything
this installer added; --loop --uninstall removes only the loop-guard entries.
--claude without --project honours $CLAUDE_CONFIG_DIR.
Stdlib only; idempotent; existing settings are backed up next to the file.
"""
import argparse
import json
import os
import shlex
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GUARD = ROOT / "scripts" / "hooks" / "context_guard.py"
ROUTER = ROOT / "scripts" / "hooks" / "model_router.py"
GIT_GUARD = ROOT / "scripts" / "hooks" / "git_pre_commit.py"
# our entries are recognised by path suffix (any checkout), never by file name alone
MARK = "/scripts/hooks/context_guard.py"
ROUTER_MARK = "/scripts/hooks/model_router.py"
LOOP_GUARD = ROOT / "scripts" / "hooks" / "loop_guard.py"
LOOP_MARK = "/scripts/hooks/loop_guard.py"
CONTEXT_MARKS = (MARK, ROUTER_MARK)
ALL_MARKS = (MARK, ROUTER_MARK, LOOP_MARK)
AGY_HOOKS = ROOT / "hooks.json"
GIT_HOOK = ROOT / ".git" / "hooks" / "pre-commit"


def resolve_runner(use_uv=None):
    if use_uv is True:
        return "uv run --no-project"
    if use_uv is False:
        return sys.executable
    if shutil.which("uv"):
        return "uv run --no-project"
    return sys.executable


def entry(cmd, runner="uv run --no-project"):
    return {"type": "command", "command": f"{runner} {GUARD} {cmd}"}


def router_entry(cmd, runner="uv run --no-project"):
    return {"type": "command", "command": f"{runner} {ROUTER} {cmd}"}


def cursor_entry(cmd, runner="uv run --no-project"):
    return {"command": f"{runner} {GUARD} {cmd}"}


def claude_hooks(runner="uv run --no-project"):
    return {
        "UserPromptSubmit": [{"hooks": [entry("nudge", runner)]}],
        "PreCompact": [{"matcher": "manual", "hooks": [entry("precompact", runner)]},
                       {"matcher": "auto", "hooks": [entry("precompact", runner)]}],
        # startup/resume included too: the handler only speaks up there when a
        # checkpoint is fresh (SWE_SKILLS_CHECKPOINT_FRESH_HOURS).
        "SessionStart": [{"matcher": m, "hooks": [entry("sessionstart", runner)]}
                         for m in ("startup", "compact", "clear", "resume")],
    }


def agy_hooks(runner="uv run --no-project"):
    # agy hooks.json maps hook names to event configurations.
    # SessionStart and PreInvocation are flat handler lists; PreToolUse is grouped.
    return {
        "context-guard": {
            "SessionStart": [entry("sessionstart", runner)],
            "PreInvocation": [entry("preinvocation", runner)],
            "PreToolUse": [
                {
                    "matcher": "invoke_subagent",
                    "hooks": [router_entry("pretooluse", runner)],
                }
            ],
        }
    }


def cursor_hooks(runner="uv run --no-project"):
    return {
        "sessionStart": [cursor_entry("sessionstart", runner)],
        "beforeSubmitPrompt": [cursor_entry("nudge", runner)],
        "preCompact": [cursor_entry("precompact", runner)],
    }


def grok_hooks(runner="uv run --no-project"):
    """Claude-style matcher-group JSON for Grok Build 2.0+ TUI (.grok/hooks/*.json)."""
    return {
        "SessionStart": [{"hooks": [entry("sessionstart", runner)]}],
        "PreCompact": [{"hooks": [entry("precompact", runner)]}],
    }


def loop_entry(cmd, runner="uv run --no-project"):
    return {"type": "command", "command": f"{runner} {shlex.quote(str(LOOP_GUARD))} {cmd}"}


def loop_hooks(harness, runner="uv run --no-project"):
    """Loop-guard entries in the settings shape of `harness`."""
    command = {name: loop_entry(name, runner) for name in ("stop", "sessionstart", "pretooluse")}
    if harness == "cursor":
        return {"stop": [{"command": command["stop"]["command"], "loop_limit": 10}],
                "sessionStart": [{"command": command["sessionstart"]["command"]}]}
    if harness == "agy":
        return {"loop-guard": {"SessionStart": [command["sessionstart"]], "Stop": [command["stop"]]}}
    hooks = {"Stop": [{"hooks": [command["stop"]]}],
             "SessionStart": [{"hooks": [command["sessionstart"]]}]}
    matcher = {"claude": "Bash|Write|Edit|MultiEdit|NotebookEdit", "codex": "Bash|apply_patch"}.get(harness)
    if matcher:  # Grok's PreToolUse contract is unverified, so it gets none
        hooks["PreToolUse"] = [{"matcher": matcher, "hooks": [command["pretooluse"]]}]
    return hooks


def is_ours(hook, marks):
    command = str(hook.get("command", ""))
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    return any(word.endswith(marks) for word in words)


def strip_cursor_ours(entries, marks=CONTEXT_MARKS):
    return [e for e in (entries or []) if not is_ours(e, marks)]


def strip_ours(groups, marks=CONTEXT_MARKS):
    """Drop only the groups this installer added; leave the user's own hooks alone."""
    kept = []
    for g in groups:
        hooks = [h for h in g.get("hooks", []) if not is_ours(h, marks)]
        if hooks:
            kept.append({**g, "hooks": hooks})
        elif not g.get("hooks"):
            kept.append(g)
    return kept


def plan(context, harness, loop, uninstall, runner):
    """(entries to append, marks to strip first) for one install or uninstall run."""
    if uninstall:
        return {}, (LOOP_MARK,) if loop else ALL_MARKS
    if loop:
        return loop_hooks(harness, runner), (LOOP_MARK,)
    return context, CONTEXT_MARKS


def merge(hooks, add, marks, strip=strip_ours):
    """Append `add`, first removing our marked entries; foreign hooks keep their order."""
    for event in list(dict.fromkeys([*add, *hooks])):
        current = hooks.get(event) or []
        kept = strip(current, marks)
        if event not in add and kept == current:
            continue
        hooks[event] = kept + add.get(event, [])
        if not hooks[event]:
            hooks.pop(event)
    return hooks


def load_settings(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        print(f"error: {path} is not valid JSON; fix it first", file=sys.stderr)
        return None


def save(path, settings, uninstall, dry, loop):
    body = json.dumps(settings, indent=2) + "\n"
    verb = "uninstall from" if uninstall else "install into"
    if dry:
        print(f"DRY: would {verb} {path}:\n{body}")
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    path.write_text(body, encoding="utf-8")
    name = "loop-guard" if loop else "context-guard"
    print(f"{f'removed {name} hooks from' if uninstall else f'wrote {name} hooks to'} {path}")
    return 0


def install_grouped(path, context, harness, uninstall, dry, runner, loop, drop_empty=False):
    """Matcher-group JSON: Claude Code settings.json, Grok and Codex hooks files."""
    if uninstall and (loop or drop_empty) and not path.exists():
        return 0
    settings = load_settings(path, {})
    if settings is None:
        return 1
    add, marks = plan(context, harness, loop, uninstall, runner)
    hooks = merge(settings.get("hooks") or {}, add, marks)
    if hooks:
        settings["hooks"] = hooks
    else:
        settings.pop("hooks", None)
    if uninstall and drop_empty and not settings:
        if dry:
            print(f"DRY: would remove {path}")
        elif path.exists():
            path.unlink()
            print(f"removed {path}")
        return 0
    return save(path, settings, uninstall, dry, loop)


def install_claude(path, uninstall, dry, runner="uv run --no-project", loop=False):
    return install_grouped(path, claude_hooks(runner), "claude", uninstall, dry, runner, loop)


def install_grok(path, uninstall, dry, runner="uv run --no-project", loop=False):
    """Install/uninstall Grok Build 2.0+ TUI matcher-group hooks into .grok/hooks/*.json."""
    return install_grouped(path, grok_hooks(runner), "grok", uninstall, dry, runner, loop, drop_empty=True)


def install_codex(path, uninstall, dry, runner="uv run --no-project", loop=False):
    """Codex CLI hooks.json; only the loop guard has Codex entries."""
    rc = install_grouped(path, {}, "codex", uninstall, dry, runner, loop, drop_empty=True)
    if not uninstall and not dry and rc == 0:
        print("Codex skips new hooks until you trust them: run /hooks inside codex")
    return rc


def install_agy(uninstall, dry, runner="uv run --no-project", loop=False):
    gitignore = ROOT / ".gitignore"
    line = "/hooks.json\n"
    settings = {}
    if AGY_HOOKS.exists():
        try:
            settings = json.loads(AGY_HOOKS.read_text(encoding="utf-8"))
        except ValueError:
            if loop:
                print(f"error: {AGY_HOOKS} is not valid JSON; fix it first", file=sys.stderr)
                return 1
    add, _ = plan(agy_hooks(runner), "agy", loop, uninstall, runner)
    if uninstall:
        for group in ("loop-guard",) if loop else ("context-guard", "loop-guard"):
            settings.pop(group, None)
        if not AGY_HOOKS.exists():
            return 0
        if not settings:
            if dry:
                print(f"DRY: would remove {AGY_HOOKS}")
            else:
                AGY_HOOKS.unlink()
                print(f"removed {AGY_HOOKS}")
            return 0
    settings.update(add)
    body = json.dumps(settings, indent=2) + "\n"
    if dry:
        print(f"DRY: would write {AGY_HOOKS}:\n{body}")
        return 0
    AGY_HOOKS.write_text(body, encoding="utf-8")
    current = gitignore.read_text(encoding="utf-8") if gitignore.exists() else ""
    if not uninstall and line.strip() not in [l.strip() for l in current.splitlines()]:
        gitignore.write_text(current + ("" if current.endswith("\n") or not current else "\n") + line, encoding="utf-8")
    print(f"wrote {AGY_HOOKS} (gitignored; agy loads a plugin's hooks from its root)")
    return 0


def install_cursor(path, uninstall, dry, runner="uv run --no-project", loop=False):
    if uninstall and loop and not path.exists():
        return 0
    settings = load_settings(path, {"version": 1})
    if settings is None:
        return 1
    settings.setdefault("version", 1)
    add, marks = plan(cursor_hooks(runner), "cursor", loop, uninstall, runner)
    hooks = merge(settings.get("hooks") or {}, add, marks, strip=strip_cursor_ours)
    if hooks:
        settings["hooks"] = hooks
    else:
        settings.pop("hooks", None)
    return save(path, settings, uninstall, dry, loop)


def install_git(uninstall, dry, runner="uv run --no-project"):
    hook_script = f"#!/usr/bin/env bash\nexec {runner} {GIT_GUARD}\n"
    if uninstall:
        if dry:
            print(f"DRY: would remove {GIT_HOOK}")
        elif GIT_HOOK.exists():
            GIT_HOOK.unlink()
            print(f"removed {GIT_HOOK}")
        return 0
    if dry:
        print(f"DRY: would write {GIT_HOOK}:\n{hook_script}")
        return 0
    GIT_HOOK.parent.mkdir(parents=True, exist_ok=True)
    if GIT_HOOK.exists():
        shutil.copy2(GIT_HOOK, GIT_HOOK.with_suffix(GIT_HOOK.suffix + ".bak"))
    GIT_HOOK.write_text(hook_script, encoding="utf-8")
    GIT_HOOK.chmod(0o755)
    print(f"installed git pre-commit hook to {GIT_HOOK}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--claude", action="store_true", help="install into Claude Code settings.json")
    ap.add_argument("--agy", action="store_true", help="install into the Antigravity plugin root")
    ap.add_argument("--git", action="store_true", help="install git pre-commit hook into .git/hooks/pre-commit")
    ap.add_argument("--cursor", action="store_true", help="install into project .cursor/hooks.json")
    ap.add_argument("--cursor-user", action="store_true", help="install into ~/.cursor/hooks.json")
    ap.add_argument("--grok", action="store_true", help="install into project .grok/hooks/context-guard.json for Grok Build 2.0+ TUI")
    ap.add_argument("--grok-user", action="store_true", help="install into ~/.grok/hooks/context-guard.json for Grok Build 2.0+ TUI")
    ap.add_argument("--codex", action="store_true", help="install into project .codex/hooks.json (needs --loop)")
    ap.add_argument("--codex-user", action="store_true", help="install into the user Codex hooks.json (needs --loop)")
    ap.add_argument("--loop", action="store_true", help="add the opt-in standing-order loop-guard hooks")
    ap.add_argument("--uv", dest="use_uv", action="store_const", const=True, default=None,
                    help="use 'uv run' to execute hooks (default if uv is on PATH)")
    ap.add_argument("--no-uv", dest="use_uv", action="store_const", const=False, default=None,
                    help="use sys.executable instead of 'uv run'")
    ap.add_argument("--project", metavar="DIR", help="project-level instead of user-level (Claude Code)")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    codex = a.codex or a.codex_user
    other = a.claude or a.agy or a.cursor or a.cursor_user or a.grok or a.grok_user or codex
    if not (other or a.git):
        ap.error("choose --claude, --agy, --git, --grok, --grok-user, --cursor, --cursor-user, "
                 "--codex, and/or --codex-user")
    if a.loop and not other:
        ap.error("--loop has no git hook; choose a harness flag")
    if codex and not (a.loop or a.uninstall):
        ap.error("--codex and --codex-user only install the loop guard; add --loop")
    runner = resolve_runner(a.use_uv)
    rc = 0
    if a.claude:
        config = os.environ.get("CLAUDE_CONFIG_DIR")
        user_dir = Path(config).expanduser() if config else Path.home() / ".claude"
        path = (Path(a.project).expanduser() / ".claude" if a.project else user_dir) / "settings.json"
        rc |= install_claude(path, a.uninstall, a.dry_run, runner, a.loop)
    if a.agy:
        rc |= install_agy(a.uninstall, a.dry_run, runner, a.loop)
    if a.git and not a.loop:
        rc |= install_git(a.uninstall, a.dry_run, runner)
    if a.cursor:
        base = Path(a.project).expanduser() if a.project else Path.cwd()
        path = base / ".cursor" / "hooks.json"
        rc |= install_cursor(path, a.uninstall, a.dry_run, runner, a.loop)
    if a.cursor_user:
        path = Path.home() / ".cursor" / "hooks.json"
        rc |= install_cursor(path, a.uninstall, a.dry_run, runner, a.loop)
    if a.grok:
        base = Path(a.project).expanduser() if a.project else Path.cwd()
        path = base / ".grok" / "hooks" / "context-guard.json"
        rc |= install_grok(path, a.uninstall, a.dry_run, runner, a.loop)
    if a.grok_user:
        path = Path.home() / ".grok" / "hooks" / "context-guard.json"
        rc |= install_grok(path, a.uninstall, a.dry_run, runner, a.loop)
    if a.codex:
        base = Path(a.project).expanduser() if a.project else Path.cwd()
        rc |= install_codex(base / ".codex" / "hooks.json", a.uninstall, a.dry_run, runner, a.loop)
    if a.codex_user:
        home = os.environ.get("CODEX_HOME")
        base = Path(home).expanduser() if home else Path.home() / ".codex"
        rc |= install_codex(base / "hooks.json", a.uninstall, a.dry_run, runner, a.loop)
    return rc


if __name__ == "__main__":
    sys.exit(main())
