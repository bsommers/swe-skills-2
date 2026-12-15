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
Stdlib only; idempotent; existing settings are backed up next to the file.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GUARD = ROOT / "scripts" / "hooks" / "context_guard.py"
ROUTER = ROOT / "scripts" / "hooks" / "model_router.py"
GIT_GUARD = ROOT / "scripts" / "hooks" / "git_pre_commit.py"
MARK = "context_guard.py"
ROUTER_MARK = "model_router.py"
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


def strip_cursor_ours(entries):
    return [e for e in (entries or []) if MARK not in str(e.get("command", ""))]


def strip_ours(groups):
    """Drop only the groups this installer added; leave the user's own hooks alone."""
    kept = []
    marks = (MARK, ROUTER_MARK)
    for g in groups:
        hooks = [h for h in g.get("hooks", []) if not any(m in str(h.get("command", "")) for m in marks)]
        if hooks:
            kept.append({**g, "hooks": hooks})
        elif not g.get("hooks"):
            kept.append(g)
    return kept


def install_claude(path, uninstall, dry, runner="uv run --no-project"):
    settings = {}
    if path.exists():
        try:
            settings = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            print(f"error: {path} is not valid JSON; fix it first", file=sys.stderr)
            return 1
    hooks = settings.get("hooks") or {}
    for event, groups in claude_hooks(runner).items():
        existing = strip_ours(hooks.get(event) or [])
        hooks[event] = existing if uninstall else existing + groups
        if not hooks[event]:
            hooks.pop(event)
    if hooks:
        settings["hooks"] = hooks
    else:
        settings.pop("hooks", None)
    body = json.dumps(settings, indent=2) + "\n"
    verb = "uninstall from" if uninstall else "install into"
    if dry:
        print(f"DRY: would {verb} {path}:\n{body}")
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    path.write_text(body, encoding="utf-8")
    print(f"{'removed context-guard hooks from' if uninstall else 'wrote context-guard hooks to'} {path}")
    return 0


def install_agy(uninstall, dry, runner="uv run --no-project"):
    gitignore = ROOT / ".gitignore"
    line = "/hooks.json\n"
    if uninstall:
        if dry:
            print(f"DRY: would remove {AGY_HOOKS}")
        elif AGY_HOOKS.exists():
            AGY_HOOKS.unlink()
            print(f"removed {AGY_HOOKS}")
        return 0
    body = json.dumps(agy_hooks(runner), indent=2) + "\n"
    if dry:
        print(f"DRY: would write {AGY_HOOKS}:\n{body}")
        return 0
    AGY_HOOKS.write_text(body, encoding="utf-8")
    current = gitignore.read_text(encoding="utf-8") if gitignore.exists() else ""
    if line.strip() not in [l.strip() for l in current.splitlines()]:
        gitignore.write_text(current + ("" if current.endswith("\n") or not current else "\n") + line, encoding="utf-8")
    print(f"wrote {AGY_HOOKS} (gitignored; agy loads a plugin's hooks from its root)")
    return 0


def install_cursor(path, uninstall, dry, runner="uv run --no-project"):
    settings = {"version": 1}
    if path.exists():
        try:
            settings = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            print(f"error: {path} is not valid JSON; fix it first", file=sys.stderr)
            return 1
    settings.setdefault("version", 1)
    hooks = settings.get("hooks") or {}
    for event, entries in cursor_hooks(runner).items():
        existing = strip_cursor_ours(hooks.get(event) or [])
        hooks[event] = existing if uninstall else existing + entries
        if not hooks[event]:
            hooks.pop(event)
    if hooks:
        settings["hooks"] = hooks
    else:
        settings.pop("hooks", None)
    body = json.dumps(settings, indent=2) + "\n"
    verb = "uninstall from" if uninstall else "install into"
    if dry:
        print(f"DRY: would {verb} {path}:\n{body}")
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    path.write_text(body, encoding="utf-8")
    print(f"{'removed context-guard hooks from' if uninstall else 'wrote context-guard hooks to'} {path}")
    return 0


def install_grok(path, uninstall, dry, runner="uv run --no-project"):
    """Install/uninstall Grok Build 2.0+ TUI matcher-group hooks into .grok/hooks/*.json."""
    settings = {}
    if path.exists():
        try:
            settings = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            print(f"error: {path} is not valid JSON; fix it first", file=sys.stderr)
            return 1
    elif uninstall:
        return 0
    hooks = settings.get("hooks") or {}
    for event, groups in grok_hooks(runner).items():
        existing = strip_ours(hooks.get(event) or [])
        hooks[event] = existing if uninstall else existing + groups
        if not hooks[event]:
            hooks.pop(event)
    if hooks:
        settings["hooks"] = hooks
    else:
        settings.pop("hooks", None)
    if uninstall and not settings:
        if dry:
            print(f"DRY: would remove {path}")
            return 0
        if path.exists():
            path.unlink()
            print(f"removed {path}")
        return 0
    body = json.dumps(settings, indent=2) + "\n"
    verb = "uninstall from" if uninstall else "install into"
    if dry:
        print(f"DRY: would {verb} {path}:\n{body}")
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    path.write_text(body, encoding="utf-8")
    print(f"{'removed context-guard hooks from' if uninstall else 'wrote context-guard hooks to'} {path}")
    return 0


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
    ap.add_argument("--uv", dest="use_uv", action="store_const", const=True, default=None,
                    help="use 'uv run' to execute hooks (default if uv is on PATH)")
    ap.add_argument("--no-uv", dest="use_uv", action="store_const", const=False, default=None,
                    help="use sys.executable instead of 'uv run'")
    ap.add_argument("--project", metavar="DIR", help="project-level instead of user-level (Claude Code)")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if not (a.claude or a.agy or a.git or a.cursor or a.cursor_user or a.grok or a.grok_user):
        ap.error("choose --claude, --agy, --git, --grok, --grok-user, --cursor, and/or --cursor-user")
    runner = resolve_runner(a.use_uv)
    rc = 0
    if a.claude:
        path = Path(a.project).expanduser() / ".claude" / "settings.json" if a.project \
            else Path.home() / ".claude" / "settings.json"
        rc |= install_claude(path, a.uninstall, a.dry_run, runner)
    if a.agy:
        rc |= install_agy(a.uninstall, a.dry_run, runner)
    if a.git:
        rc |= install_git(a.uninstall, a.dry_run, runner)
    if a.cursor:
        base = Path(a.project).expanduser() if a.project else Path.cwd()
        path = base / ".cursor" / "hooks.json"
        rc |= install_cursor(path, a.uninstall, a.dry_run, runner)
    if a.cursor_user:
        path = Path.home() / ".cursor" / "hooks.json"
        rc |= install_cursor(path, a.uninstall, a.dry_run, runner)
    if a.grok:
        base = Path(a.project).expanduser() if a.project else Path.cwd()
        path = base / ".grok" / "hooks" / "context-guard.json"
        rc |= install_grok(path, a.uninstall, a.dry_run, runner)
    if a.grok_user:
        path = Path.home() / ".grok" / "hooks" / "context-guard.json"
        rc |= install_grok(path, a.uninstall, a.dry_run, runner)
    return rc


if __name__ == "__main__":
    sys.exit(main())
