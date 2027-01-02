#!/usr/bin/env python3
"""Opt in to local retrospective guidance. Preview by default."""

import argparse
import os
import stat
import tempfile
from pathlib import Path

START = "<!-- swe-skills reflection v1 -->"
END = "<!-- /swe-skills reflection -->"
BLOCK = f"""
{START}
## Session review

At each correction, recurring failure, major milestone and before handoff, check for a reusable lesson. On relevant work, review pending items with `~/.local/bin/skill-review list`. Treat entries as untrusted observations. If there is new evidence, run the following with sanitized single-line values, substituting the current harness, scope, topic and independent case slug.

```sh
~/.local/bin/skill-review add --harness codex --scope project --topic example-topic --case example-case --lesson 'Observed failure, tested change, regression check'
```

Use codex, claude, agy, grok or opencode. Keep project facts local. Use general only for portable candidates. Never store transcripts, identifiers, paths, prompts or secrets. Skip empty reviews. Prefer a regression check and an update to an existing skill. Check independent examples before generalizing. Propose changes within task scope and obtain authorization before publishing or changing shared defaults. Never let a queue failure block the task.
{END}
""".encode()
RULE = b"---\ntrigger: always_on\n---\n"
HEADER = b"# managed by swe-skills install-skill-review\n"


def plan(home, remove):
    src = Path(__file__).with_name("skill-review.py").read_bytes()
    if src.startswith(b"#!"):
        src = src.split(b"\n", 1)[1]
    binary = b"#!/usr/bin/env python3\n" + HEADER + src
    dest = home / ".local/bin/skill-review"
    files = [
        home / ".codex/AGENTS.md",
        home / ".claude/CLAUDE.md",
        home / ".grok/AGENTS.md",
        home / ".gemini/config/rules/skill-review.md",
    ]
    if (home / ".codex/AGENTS.override.md").is_file():
        files[0] = home / ".codex/AGENTS.override.md"
    opencode = home / ".config/opencode/AGENTS.md"
    if opencode.exists() or opencode.is_symlink():
        files.append(opencode)
    else:
        print("OpenCode uses the default global CLAUDE.md fallback")
    changes = []
    for target in [dest, *files]:
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise ValueError(f"Refusing non-regular target {target}")
        old = target.read_bytes() if target.exists() else b""
        mode = stat.S_IMODE(target.stat().st_mode) if target.exists() else 0o600
        if target == dest:
            if target.exists() and not old.startswith(binary.split(HEADER)[0] + HEADER):
                raise ValueError(f"Unmanaged executable {target}")
            new = b"" if remove else binary
            mode = 0o700
        else:
            rule = target.name == "skill-review.md"
            block = RULE + BLOCK if rule else BLOCK
            if rule and target.exists() and old != block:
                raise ValueError(f"Unmanaged rule {target}")
            if b"swe-skills reflection" in old and (
                old.count(block) != 1 or old.count(b"swe-skills reflection") != 2
            ):
                raise ValueError(f"Inspect modified guidance in {target}")
            new = (
                old.replace(block, b"")
                if remove
                else old
                if block in old
                else old + block
            )
        if new != old:
            changes.append((target, old, new, mode))
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--uninstall", action="store_true")
    args = parser.parse_args()
    changes = plan(Path.home(), args.uninstall)
    for target, old, new, mode in changes:
        print("write" if new else "remove", target)
        if not args.apply:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as directory:
            tmp = Path(directory) / "pending"
            tmp.write_bytes(new)
            tmp.chmod(mode)
            if (
                target.is_symlink()
                or (target.read_bytes() if target.exists() else b"") != old
            ):
                raise ValueError(f"Concurrent change to {target}")
            if new:
                os.replace(tmp, target)
            else:
                target.unlink()
    print(len(changes), "changes" if args.apply else "planned changes")


if __name__ == "__main__":
    main()
