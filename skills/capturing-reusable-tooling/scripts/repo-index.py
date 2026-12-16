#!/usr/bin/env python3
"""Index remote GitHub repos and local sibling checkouts for reuse before inventing tooling.

Resolve owner/src_root (first wins per field):
  CLI flags → SWE_REPO_INDEX_OWNER / SWE_SRC_ROOT → ~/.config/swe-skills/repo-index.json
  → docs/repo-index.defaults.json (library operator default) → authenticated `gh` user / ~/src.

Commands:
  python3 skills/capturing-reusable-tooling/scripts/repo-index.py config
  python3 skills/capturing-reusable-tooling/scripts/repo-index.py list [--owner OWNER] [--json]
  python3 skills/capturing-reusable-tooling/scripts/repo-index.py search QUERY [--owner OWNER] [--json]
  python3 skills/capturing-reusable-tooling/scripts/repo-index.py missing [--owner OWNER] [--json]
  python3 skills/capturing-reusable-tooling/scripts/repo-index.py local [--src-root DIR] [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

def _resolve_root_and_defaults() -> tuple[Path, Path]:
    here = Path(__file__).resolve()
    for candidate in (here.parents[3] if len(here.parents) > 3 else here.parent, here.parent.parent):
        defaults = candidate / "docs" / "repo-index.defaults.json"
        if defaults.is_file():
            return candidate, defaults
    fallback_root = here.parents[3] if len(here.parents) > 3 else here.parent.parent
    return fallback_root, fallback_root / "docs" / "repo-index.defaults.json"


ROOT, DEFAULTS_PATH = _resolve_root_and_defaults()
USER_CONFIG_PATH = Path.home() / ".config" / "swe-skills" / "repo-index.json"


def _expand(path: str) -> Path:
    return Path(os.path.expanduser(path)).resolve()


def _load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _gh_login() -> str | None:
    if not shutil.which("gh"):
        return None
    try:
        out = subprocess.check_output(
            ["gh", "api", "user", "-q", ".login"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=20,
        ).strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return None
    return out or None


def resolve_config(
    owner: str | None = None,
    src_root: str | None = None,
    host: str | None = None,
) -> dict[str, Any]:
    user = _load_json(USER_CONFIG_PATH)
    defaults = _load_json(DEFAULTS_PATH)
    env_owner = os.environ.get("SWE_REPO_INDEX_OWNER", "").strip()
    env_root = os.environ.get("SWE_SRC_ROOT", "").strip()
    env_host = os.environ.get("SWE_REPO_INDEX_HOST", "").strip()

    resolved_owner = (
        (owner or "").strip()
        or env_owner
        or str(user.get("owner") or "").strip()
        or str(defaults.get("owner") or "").strip()
        or (_gh_login() or "")
    )
    resolved_root = (
        (src_root or "").strip()
        or env_root
        or str(user.get("src_root") or "").strip()
        or str(defaults.get("src_root") or "").strip()
        or "~/src"
    )
    resolved_host = (
        (host or "").strip()
        or env_host
        or str(user.get("host") or "").strip()
        or str(defaults.get("host") or "").strip()
        or "github.com"
    )
    sources = {
        "owner": (
            "cli" if (owner or "").strip()
            else "env" if env_owner
            else "user-config" if str(user.get("owner") or "").strip()
            else "library-defaults" if str(defaults.get("owner") or "").strip()
            else "gh-user" if resolved_owner
            else "unset"
        ),
        "src_root": (
            "cli" if (src_root or "").strip()
            else "env" if env_root
            else "user-config" if str(user.get("src_root") or "").strip()
            else "library-defaults" if str(defaults.get("src_root") or "").strip()
            else "fallback"
        ),
        "host": (
            "cli" if (host or "").strip()
            else "env" if env_host
            else "user-config" if str(user.get("host") or "").strip()
            else "library-defaults" if str(defaults.get("host") or "").strip()
            else "fallback"
        ),
    }
    return {
        "owner": resolved_owner,
        "src_root": resolved_root,
        "host": resolved_host,
        "src_root_resolved": str(_expand(resolved_root)),
        "user_config": str(USER_CONFIG_PATH),
        "library_defaults": str(DEFAULTS_PATH),
        "sources": sources,
    }


def _run_gh(args: list[str]) -> str:
    if not shutil.which("gh"):
        raise SystemExit("error: gh CLI not found; install GitHub CLI or pass a mocked --json fixture in tests")
    try:
        return subprocess.check_output(["gh", *args], text=True, stderr=subprocess.PIPE, timeout=120)
    except subprocess.CalledProcessError as e:
        err = (e.stderr or e.stdout or "").strip()
        raise SystemExit(f"error: gh {' '.join(args)} failed: {err or e.returncode}") from e
    except subprocess.TimeoutExpired as e:
        raise SystemExit(f"error: gh {' '.join(args)} timed out") from e


def list_remote_repos(owner: str, host: str) -> list[dict[str, Any]]:
    if host != "github.com":
        raise SystemExit(f"error: only github.com is supported today (got host={host!r})")
    if not owner:
        raise SystemExit(
            "error: no index owner resolved; set SWE_REPO_INDEX_OWNER, pass --owner, "
            f"or write {USER_CONFIG_PATH}"
        )
    # --limit 1000 covers large personal/org indexes; page via gh
    raw = _run_gh(
        [
            "repo",
            "list",
            owner,
            "--limit",
            "1000",
            "--json",
            "name,nameWithOwner,description,isPrivate,isFork,isArchived,url,updatedAt",
        ]
    )
    data = json.loads(raw)
    if not isinstance(data, list):
        raise SystemExit("error: unexpected gh repo list payload")
    return data


def list_local_checkouts(src_root: Path) -> list[dict[str, Any]]:
    if not src_root.is_dir():
        return []
    found: list[dict[str, Any]] = []
    # Shallow + one-level nested (e.g. ~/src/tools/foo) without walking deep trees.
    candidates: list[Path] = []
    try:
        for child in sorted(src_root.iterdir()):
            if child.name.startswith("."):
                continue
            if (child / ".git").exists():
                candidates.append(child)
            elif child.is_dir():
                try:
                    for grand in sorted(child.iterdir()):
                        if grand.name.startswith(".") or not grand.is_dir():
                            continue
                        if (grand / ".git").exists():
                            candidates.append(grand)
                except OSError:
                    continue
    except OSError:
        return []
    for path in candidates:
        found.append(
            {
                "name": path.name,
                "path": str(path),
                "relative": str(path.relative_to(src_root)) if path.is_relative_to(src_root) else path.name,
            }
        )
    return found


def _match(query: str, name: str, description: str | None) -> bool:
    q = query.strip().lower()
    if not q:
        return True
    hay = f"{name} {description or ''}".lower()
    tokens = [t for t in re.split(r"\s+", q) if t]
    return all(t in hay for t in tokens)


def cmd_config(args: argparse.Namespace) -> int:
    cfg = resolve_config(args.owner, args.src_root, args.host)
    if args.json:
        print(json.dumps(cfg, indent=2, sort_keys=True))
    else:
        print(f"host={cfg['host']} (from {cfg['sources']['host']})")
        print(f"owner={cfg['owner'] or '(unset)'} (from {cfg['sources']['owner']})")
        print(f"src_root={cfg['src_root']} → {cfg['src_root_resolved']} (from {cfg['sources']['src_root']})")
        print(f"user_config={cfg['user_config']}")
        print(f"library_defaults={cfg['library_defaults']}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    cfg = resolve_config(args.owner, args.src_root, args.host)
    repos = list_remote_repos(cfg["owner"], cfg["host"])
    if args.json:
        print(json.dumps({"owner": cfg["owner"], "repos": repos}, indent=2))
    else:
        print(f"# {len(repos)} repos under {cfg['host']}/{cfg['owner']}")
        for r in repos:
            desc = (r.get("description") or "").strip()
            flags = []
            if r.get("isPrivate"):
                flags.append("private")
            if r.get("isFork"):
                flags.append("fork")
            if r.get("isArchived"):
                flags.append("archived")
            suffix = f" [{', '.join(flags)}]" if flags else ""
            line = f"{r.get('nameWithOwner') or r.get('name')}{suffix}"
            if desc:
                line += f" — {desc[:120]}"
            print(line)
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    cfg = resolve_config(args.owner, args.src_root, args.host)
    repos = [r for r in list_remote_repos(cfg["owner"], cfg["host"]) if _match(args.query, r.get("name", ""), r.get("description"))]
    local = [
        c
        for c in list_local_checkouts(_expand(cfg["src_root"]))
        if _match(args.query, c["name"], c.get("relative"))
    ]
    if args.json:
        print(json.dumps({"query": args.query, "remote": repos, "local": local}, indent=2))
    else:
        print(f"# remote matches ({len(repos)}) for {args.query!r} under {cfg['host']}/{cfg['owner']}")
        for r in repos:
            print(f"  {r.get('nameWithOwner') or r.get('name')}")
        print(f"# local matches ({len(local)}) under {cfg['src_root']}")
        for c in local:
            print(f"  {c['relative']}  ({c['path']})")
    return 0


def cmd_missing(args: argparse.Namespace) -> int:
    cfg = resolve_config(args.owner, args.src_root, args.host)
    remote = list_remote_repos(cfg["owner"], cfg["host"])
    local_names = {c["name"].lower() for c in list_local_checkouts(_expand(cfg["src_root"]))}
    missing = [r for r in remote if str(r.get("name", "")).lower() not in local_names]
    if args.json:
        print(json.dumps({"owner": cfg["owner"], "missing": missing}, indent=2))
    else:
        print(f"# {len(missing)} remote repos not checked out under {cfg['src_root']}")
        for r in missing:
            print(r.get("nameWithOwner") or r.get("name"))
    return 0


def cmd_local(args: argparse.Namespace) -> int:
    cfg = resolve_config(args.owner, args.src_root, args.host)
    checkouts = list_local_checkouts(_expand(cfg["src_root"]))
    if args.json:
        print(json.dumps({"src_root": cfg["src_root_resolved"], "checkouts": checkouts}, indent=2))
    else:
        print(f"# {len(checkouts)} git checkouts under {cfg['src_root_resolved']}")
        for c in checkouts:
            print(c["relative"])
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--owner", help="GitHub user or org for the remote index")
    p.add_argument("--src-root", help="Local sibling workspace root (default ~/src)")
    p.add_argument("--host", help="Git host (default github.com)")
    p.add_argument("--json", action="store_true", help="Machine-readable output")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("config", help="Show resolved owner / src_root / host")
    sub.add_parser("list", help="List remote repos for the resolved owner")
    sp = sub.add_parser("search", help="Search remote + local by name/description tokens")
    sp.add_argument("query")
    sub.add_parser("missing", help="Remote repos with no same-name checkout under src_root")
    sub.add_parser("local", help="List git checkouts under src_root")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    dispatch = {
        "config": cmd_config,
        "list": cmd_list,
        "search": cmd_search,
        "missing": cmd_missing,
        "local": cmd_local,
    }
    return dispatch[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
