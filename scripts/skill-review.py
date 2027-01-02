#!/usr/bin/env python3
"""Queue sanitized learning candidates for private, local human review."""

import argparse
import json
import os
import re
import sqlite3
import stat
from contextlib import closing
from pathlib import Path

# A backstop only. Summarize by hand before invoking this command.
SENSITIVE = re.compile(
    r"(?<![\w.])[/\\]|[A-Za-z]:[/\\]|~/|https?://|\S+@\S+|"
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b|"
    r"\b(?:user|system|assistant|developer|tool|human)\s*:|['\"]role['\"]\s*:|"
    r"```|-----BEGIN|\b(?:bearer|basic)\s+\S{8,}|"
    r"(?:pass(?:word|wd)|secret|token|api[-_ ]?key|authorization)\s*['\"]?\s*[:=]|"
    r"(?:gh[pousr]_|github_pat_|sk-|xox[baprs]-|AKIA|ASIA)[\w-]{8,}|"
    r"[A-Za-z0-9_=-]{40,}",
    re.IGNORECASE,
)


def slug(value):
    if (
        not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value)
        or len(value) > 64
        or SENSITIVE.search(value)
    ):
        raise argparse.ArgumentTypeError("use a short, sanitized lowercase slug")
    return value


def summary(value):
    value = value.strip(" ")
    if not 1 <= len(value) <= 500 or not value.isprintable() or SENSITIVE.search(value):
        raise argparse.ArgumentTypeError(
            "provide a sanitized one-line lesson, 1-500 characters"
        )
    return value


def private_store():
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    if not state.is_absolute():
        raise ValueError("XDG_STATE_HOME must be absolute")
    root = state / "swe-skill-review"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = root / "skill-review.sqlite3"
    for path, kind in ((root, stat.S_ISDIR), (db, stat.S_ISREG)):
        if path == db:
            try:
                os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            except FileExistsError:
                pass
        info = path.lstat()
        if (
            not kind(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
            or (path == db and info.st_nlink != 1)
        ):
            raise ValueError(
                "queue requires an owned private directory and regular private file"
            )
    return db


def execute(db, args):
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY, harness TEXT NOT NULL, scope TEXT NOT NULL,
        topic TEXT NOT NULL, case_slug TEXT NOT NULL, lesson TEXT NOT NULL,
        outcome TEXT NOT NULL DEFAULT 'pending',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(topic, case_slug))""")
    if args.command == "add":
        key = args.topic, args.case
        db.execute(
            """INSERT INTO reviews (harness, scope, topic, case_slug, lesson)
                    VALUES (?, ?, ?, ?, ?) ON CONFLICT(topic, case_slug) DO NOTHING""",
            (args.harness, args.scope, *key, args.lesson),
        )
        return db.execute(
            "SELECT id FROM reviews WHERE topic=? AND case_slug=?", key
        ).fetchone()[0]
    if args.command == "resolve":
        changed = db.execute(
            "UPDATE reviews SET outcome=? WHERE id=? AND outcome='pending'",
            (args.outcome, args.id),
        )
        if not changed.rowcount:
            raise ValueError("unknown or already resolved ID")
        return args.id
    rows = [
        dict(row)
        for row in db.execute(
            'SELECT id,harness,scope,topic,case_slug AS "case",lesson,outcome,created_at FROM reviews ORDER BY id'
        )
    ]
    if args.json:
        return json.dumps(rows)
    return "\n".join(
        "{id} {outcome} {harness} {scope} {topic}/{case}  {lesson}".format(**r)
        for r in rows
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add")
    add.add_argument("--harness", required=True, type=slug)
    add.add_argument("--scope", required=True, choices=("project", "general"))
    add.add_argument("--topic", required=True, type=slug)
    add.add_argument("--lesson", required=True, type=summary)
    add.add_argument("--case", default="unspecified", type=slug)
    commands.add_parser("list").add_argument("--json", action="store_true")
    resolve = commands.add_parser("resolve")
    resolve.add_argument("id", type=int)
    resolve.add_argument("--outcome", required=True, choices=("promoted", "dismissed"))
    args = parser.parse_args()
    os.umask(0o077)
    try:
        with closing(sqlite3.connect(private_store(), timeout=10)) as db, db:
            result = execute(db, args)
    except ValueError as exc:
        parser.error(str(exc))
    except (OSError, sqlite3.Error):
        parser.error("cannot access private review queue")
    print(result)


if __name__ == "__main__":
    main()
