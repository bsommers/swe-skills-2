#!/usr/bin/env python3
"""Set up a repository's `verify` skill and its product, design and threat-model pages.

Usage:
  repo_starter.py init  [REPO] [--only verify|docs] [--dry-run]   create what is missing; never overwrites
  repo_starter.py check [REPO] [--only verify|docs]               exit 1 while anything is unfinished

Writes only inside REPO and runs nothing from it (`git check-ignore` is its only command). Standard library only.
Exit codes: 0 done, 1 check found problems, 2 cannot run.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent.parent / "references" / "templates"
VERIFY = ".claude/skills/verify/SKILL.md"
DOCS = {
    "docs/PRODUCT.md": "what we are building, and what wins when goals conflict",
    "docs/DESIGN.md": "design rules, and settled decisions",
    "docs/SECURITY.md": "what is trusted, what is not, and where not to over-protect",
}
MARKER = "FILL-IN"
HEADING = "## Checking and deciding"
VERIFY_LINE = "Use the `verify` skill before calling a change done."


class StarterError(Exception):
    pass


def read(path: Path) -> str:
    # newline="" keeps CRLF files as they are
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def find(root: Path, rel: str) -> Path | None:
    """The existing file at rel, ignoring case, so docs/design.md counts as docs/DESIGN.md."""
    here = root
    for part in Path(rel).parts:
        if not here.is_dir():
            return None
        names = {p.name: p for p in here.iterdir()}
        match = names.get(part) or next((p for n, p in sorted(names.items()) if n.lower() == part.lower()), None)
        if match is None:
            return None
        here = match
    return here


def inside(root: Path, path: Path) -> Path:
    real = path.resolve()
    if not real.is_relative_to(root):
        raise StarterError(f"{path.relative_to(root)} is a link to somewhere outside the repository; not writing there")
    return real


def commands(root: Path) -> list[str]:
    """Check commands the repository already has: its own gate if there is one, otherwise the toolchain's."""
    gates = [f"scripts/{n}" for n in ("verify.sh", "ci-local.sh", "check.sh", "test.sh") if (root / "scripts" / n).is_file()]
    for name, tool in (("Makefile", "make"), ("justfile", "just")):
        f = root / name
        if f.is_file():
            targets = re.findall(r"^(verify|check|ci|test|lint)\b[^:=\n]*:(?!=)", read(f), re.M)
            gates += [f"{tool} {t}" for t in dict.fromkeys(targets)]
    if gates:
        return gates
    found: list[str] = []
    if (root / "Cargo.toml").is_file():
        found += ["cargo clippy --all-targets -- -D warnings", "cargo test"]
    if (root / "package.json").is_file():
        try:
            scripts = json.loads(read(root / "package.json")).get("scripts", {})
        except (ValueError, AttributeError):
            scripts = {}
        found += [f"npm run {s}" for s in ("typecheck", "lint", "build", "test") if s in scripts]
    if (root / "go.mod").is_file():
        found += ["go vet ./...", "go test ./..."]
    if (root / "pyproject.toml").is_file() or (root / "setup.py").is_file():
        uses_pytest = (root / "pyproject.toml").is_file() and "pytest" in read(root / "pyproject.toml")
        unittest = "python3 -m unittest discover" + (" -s tests" if (root / "tests").is_dir() else "")
        found.append("python3 -m pytest" if uses_pytest else unittest)
    return found


def wanted(only: str | None) -> list[str]:
    return ([VERIFY] if only != "docs" else []) + (list(DOCS) if only != "verify" else [])


def agent_file(root: Path) -> Path:
    """Where the links go: CLAUDE.md, unless it defers to AGENTS.md or does not exist."""
    claude, agents = root / "CLAUDE.md", root / "AGENTS.md"
    if agents.is_file() and (not claude.is_file() or "AGENTS.md" in read(claude)):
        return agents
    return claude


def ignored(root: Path, rel: str) -> bool:
    try:
        r = subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--no-index", rel], capture_output=True)
    except FileNotFoundError:
        return False
    return r.returncode == 0


def unignore(text: str) -> str | None:
    """Narrow a rule for all of .claude/ so that its skills are tracked; None when there is no such rule."""
    new, n = re.subn(r"^(/?)\.claude/?\*?[ \t]*(\r?)$", r"\1.claude/*\2\n!\1.claude/skills/\2", text, flags=re.M)
    return new if n else None


def init(root: Path, only: str | None, dry: bool) -> int:
    def write(path: Path, text: str, what: str) -> None:
        target = inside(root, path)
        print(f"{'would ' if dry else ''}{what}: {path.relative_to(root)}")
        if not dry:
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "w", encoding="utf-8", newline="") as f:
                f.write(text)

    present: list[str] = []
    for rel in wanted(only):
        old = find(root, rel)
        if old is not None:
            print(f"keep: {old.relative_to(root)} (exists; extend it by hand if it lacks something)")
            present.append(str(old.relative_to(root)))
            continue
        if rel == VERIFY:
            cmds = commands(root)
            if not cmds:
                print(f"skip: {rel} (no build or test command found; run init again once there is code to run)")
                continue
            text = read(TEMPLATES / "verify-skill.md")
            text = text.replace("{{project}}", root.name).replace("{{commands}}", "\n".join(cmds))
        else:
            text = read(TEMPLATES / Path(rel).name)
        write(root / rel, text, "create")
        present.append(rel)

    has_verify = any(p.lower() == VERIFY.lower() for p in present)
    target = agent_file(root)
    old_text = read(target) if target.is_file() else ""
    links = [f"- [{p}]({p}): {DOCS[d]}" for d in DOCS for p in present if p.lower() == d.lower() and p not in old_text]
    lines = []
    if has_verify and not re.search(r"\bverify`? skill", old_text):
        lines += [VERIFY_LINE, ""]
    if links:
        lines += ["Read before deciding, not on every task:", "", *links, ""]
    if lines:
        eol = "\r\n" if "\r\n" in old_text else "\n"
        block = eol.join([HEADING, "", *lines])
        if re.search(rf"^{HEADING}[ \t]*\r?$", old_text, re.M):  # an earlier run's section: add to it
            new_text = re.sub(rf"^{HEADING}[ \t]*\r?\n(\r?\n)?", lambda _: block + eol, old_text, count=1, flags=re.M)
        else:
            new_text = (old_text.rstrip() if old_text else f"# {root.name}") + eol * 2 + block
        write(target, new_text, "link from" if old_text else "create")
    if target.name == "AGENTS.md" and not (root / "CLAUDE.md").exists():
        write(root / "CLAUDE.md", "@AGENTS.md\n", "create")

    flows = sorted(p for pat in ("*.yml", "*.yaml") for p in (root / ".github" / "workflows").glob(pat))
    if has_verify and flows:
        print("read for more checks: " + ", ".join(str(p.relative_to(root)) for p in flows))
    if has_verify and ignored(root, VERIFY):
        gi = root / ".gitignore"
        new = unignore(read(gi)) if gi.is_file() else None
        if new is None:
            print(f"warning: git ignores {VERIFY} by a rule this script does not change; see `git check-ignore -v {VERIFY}`")
        else:
            write(gi, new, "track .claude/skills/ in")
    return 0


def check(root: Path, only: str | None) -> int:
    problems: list[str] = []
    notes: list[str] = []
    target = agent_file(root)
    agent = read(target) if target.is_file() else ""
    if not agent:
        problems.append("no CLAUDE.md or AGENTS.md")
    if target.name == "AGENTS.md" and not (root / "CLAUDE.md").is_file():
        problems.append("no CLAUDE.md that points to AGENTS.md")
    for rel in wanted(only):
        path = find(root, rel)
        if path is None:
            if rel == VERIFY and only != "verify" and not commands(root):
                notes.append(f"{rel}: not yet, there is no code to check; run init again when there is")
            else:
                problems.append(f"{rel}: missing")
            continue
        name = str(path.relative_to(root))
        text = read(path)
        for n, line in enumerate(text.splitlines(), 1):
            if MARKER in line:
                problems.append(f"{name}:{n}: unfinished: {line.strip()[:90]}")
            for link in re.findall(r"\]\(([^)\s]+)\)", line):
                link = link.split("#")[0]
                if link and not re.match(r"[a-z][a-z0-9+.-]*:", link, re.I) and not (path.parent / link).exists():
                    problems.append(f"{name}:{n}: broken link: {link}")
        if rel == VERIFY:
            if not re.match(r"---\r?\nname: verify\r?\ndescription: \S", text):
                problems.append(f"{name}: frontmatter must start with name: verify and a description")
            if ignored(root, name):
                problems.append(f"{name}: ignored by git, so nobody else gets it")
            if agent and not re.search(r"\bverify`? skill", agent):
                problems.append(f"{target.name}: does not mention the verify skill")
        else:
            if agent and name not in agent:
                problems.append(f"{target.name}: does not link {name}")
            if "owner review pending" in text:
                notes.append(f"{name}: owner review pending")
            if "(inferred)" in text.replace("Lines marked (inferred)", ""):
                notes.append(f"{name}: has (inferred) lines for the owner to confirm")
    for p in problems:
        print(f"problem: {p}")
    for n in notes:
        print(f"note: {n}")
    print(f"check: {'FAIL' if problems else 'PASS'} ({len(problems)} problems, {len(notes)} notes)")
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Set up a repository's verify skill and decision pages.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("init", "check"):
        p = sub.add_parser(name)
        p.add_argument("repo", nargs="?", default=".")
        p.add_argument("--only", choices=("verify", "docs"))
        if name == "init":
            p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.repo).resolve()
    try:
        if not root.is_dir():
            raise StarterError(f"{a.repo} is not a directory")
        return init(root, a.only, a.dry_run) if a.cmd == "init" else check(root, a.only)
    except (StarterError, OSError, UnicodeDecodeError) as e:
        print(f"repo_starter: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
