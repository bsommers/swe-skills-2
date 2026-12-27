#!/usr/bin/env python3
"""Print what happened in a Claude Code session: requests, replies, commands and errors, in order.

Requests typed while the agent was working are included. Times are as recorded, usually UTC.

Usage: session-timeline.py SESSION.jsonl [--only user,errors] [--chars 400] [--sidechains]
Kinds: user, assistant, tools, errors (default: all four)

Transcripts are private and can hold secrets. Common key formats are hidden, but not every secret has a
known format: read the output before you share it, and do not commit it.
Exit status: 0 printed something, 1 nothing matched, 2 the file could not be read.
"""

import argparse
import json
import re
import sys

KINDS = ("user", "assistant", "tools", "errors")
SECRETS = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)"
    r"|\b(?:sk|pk|rk)[-_][\w-]{16,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bglpat-[\w-]{16,}"
    r"|\bAIza[\w-]{30,}|\bya29\.[\w-]{20,}|\bxox[a-z]-[\w-]{10,}|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\bhf_\w{20,}"
    r"|\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]*",
    re.S,
)
NAMED = re.compile(
    r"""((?:api[_-]?key|secret|token|password|passwd|authorization)["']?\s*[:=]\s*)"""
    r"""("[^"]*"|'[^']*'|(?:bearer\s+|basic\s+)?[^\s"',;]+)""",
    re.I,
)
NOISE = re.compile(r"<(system-reminder|local-command-\w+|command-args|command-message)>.*?</\1>", re.S)
MACHINE = ("<task-notification", "<agent-message")


def hide(text):
    return NAMED.sub(r"\1[hidden]", SECRETS.sub("[hidden]", text))


def blocks(content):
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [b for b in content or [] if isinstance(b, dict)]


def plain(content):
    return "\n".join(str(b.get("text", "")) for b in blocks(content) if b.get("type") == "text")


def events(lines, sidechains=False):
    """Yield (time, kind, text). Unknown records are skipped, since the format grows."""
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict):
            continue
        queued = record.get("attachment")
        if isinstance(queued, dict) and queued.get("type") == "queued_command":
            # Typed while the agent was busy, so it was never stored as an ordinary message.
            record = {**record, "type": "user", "message": {"content": queued.get("prompt")}, "isMeta": queued.get("isMeta")}
        if record.get("type") not in ("user", "assistant"):
            continue
        if record.get("isMeta") or (record.get("isSidechain") and not sidechains):
            continue
        message = record.get("message")
        if not isinstance(message, dict):
            continue
        when, who = str(record.get("timestamp") or "")[:19], record["type"]
        for block in blocks(message.get("content")):
            kind, text = None, ""
            if block.get("type") == "text":
                kind, text = who, NOISE.sub("", str(block.get("text", "")))
                if record.get("isCompactSummary"):
                    text = "[summary written by the tool, not by the user] " + text
            elif block.get("type") == "tool_use":
                given = block.get("input") if isinstance(block.get("input"), dict) else {}
                about = next((given[k] for k in ("description", "file_path", "query", "skill", "command") if given.get(k)), "")
                kind, text = "tools", f"{block.get('name')}: {about}"
            elif block.get("type") == "tool_result" and block.get("is_error"):
                kind, text = "errors", plain(block.get("content"))
            if kind and text.strip() and not (kind == "user" and text.lstrip().startswith(MACHINE)):
                yield when, kind, text.strip()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("session")
    p.add_argument("--only", default=",".join(KINDS), help="comma-separated kinds")
    p.add_argument("--chars", type=int, default=400, help="cut each entry to this length; 0 keeps all")
    p.add_argument("--sidechains", action="store_true", help="include subagent messages")
    a = p.parse_args(argv)
    only = {k.strip() for k in a.only.split(",") if k.strip()}
    if not only or only - set(KINDS):
        p.error(f"--only takes {', '.join(KINDS)}")
    found = 0
    try:
        with open(a.session, encoding="utf-8", errors="replace") as f:
            for when, kind, text in events(f, a.sidechains):
                if kind not in only:
                    continue
                found += 1
                text = hide(text)  # before cutting, so half a key is never shown
                if a.chars and len(text) > a.chars:
                    text = text[: a.chars] + f" [+{len(text) - a.chars} characters]"
                body = text.replace("\n", "\n    ")
                print(f"{when} {kind.upper()}\n    {body}")
    except OSError as e:
        print(f"cannot read {a.session}: {e.strerror}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        sys.stderr.close()
        return 0
    if not found:
        print("nothing matched; is this a Claude Code session file?", file=sys.stderr)
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main())
