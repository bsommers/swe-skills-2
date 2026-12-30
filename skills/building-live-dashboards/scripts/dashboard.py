"""Generate or validate deterministic full-snapshot dashboard replay data."""

import argparse
import json
import math
import re
import sys
from pathlib import Path

LIMIT = 1 << 20


def fixture():
    """Two independent producers. Ages use whole seconds on a synthetic clock."""
    return {
        "version": 1,
        "ttl": {"queue": 60, "latency": 30},
        "frames": [
            {
                "now": 100,
                "samples": {
                    "queue": {"at": 100, "revision": 1, "value": 0},
                    "latency": {"at": 100, "revision": 1, "value": 12},
                },
            },
            {
                "now": 160,
                "samples": {
                    "queue": {"at": 100, "revision": 1, "value": 0},
                    "latency": {"at": 160, "revision": 2, "value": None},
                },
            },
            {
                "now": 161,
                "samples": {
                    "queue": {"at": 100, "revision": 1, "value": 0},
                    "latency": {"at": 161, "revision": 3, "value": 8},
                },
            },
            {
                "now": 162,
                "samples": {"latency": {"at": 162, "revision": 4, "value": 9}},
            },
            {
                "now": 163,
                "samples": {
                    "queue": {"at": 163, "revision": 2, "value": 4},
                    "latency": {"at": 163, "revision": 5, "value": 11},
                },
            },
        ],
    }


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _fields(obj, names):
    _require(
        isinstance(obj, dict) and set(obj) == set(names), "unexpected record shape"
    )


def _integer(value):
    return type(value) is int and 0 <= value <= 2**53 - 1


def validate(doc):
    """Return coverage per frame. Reject invalid data even after a source disappears."""
    _fields(doc, ("version", "ttl", "frames"))
    _require(_integer(doc["version"]) and doc["version"] == 1, "unsupported version")
    ttl, frames = doc["ttl"], doc["frames"]
    _require(isinstance(ttl, dict) and 1 <= len(ttl) <= 256, "invalid roster")
    for key, limit in ttl.items():
        _require(
            isinstance(key, str) and re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", key),
            "use short synthetic labels",
        )
        _require(_integer(limit) and limit > 0, "invalid lifetime")
    _require(
        isinstance(frames, list) and 1 <= len(frames) <= 4096, "invalid frame count"
    )
    previous, summaries = {}, []
    clock = 0
    for frame in frames:
        _fields(frame, ("now", "samples"))
        now, samples = frame["now"], frame["samples"]
        _require(_integer(now) and now >= clock, "clock went backwards or is invalid")
        clock = now
        _require(
            isinstance(samples, dict) and samples.keys() <= ttl.keys(), "unknown source"
        )
        counts = {
            "expected": len(ttl),
            "missing": len(ttl) - len(samples),
            "stale": 0,
            "unknown": 0,
            "measured": 0,
        }
        for key, sample in samples.items():
            _fields(sample, ("at", "revision", "value"))
            at, revision, value = sample["at"], sample["revision"], sample["value"]
            _require(_integer(at) and at <= now, "invalid or future sample time")
            _require(_integer(revision), "invalid revision")
            _require(
                value is None or (type(value) in (int, float) and math.isfinite(value)),
                "invalid measurement",
            )
            prior = previous.get(key)
            if prior is not None and sample != prior:
                _require(
                    revision > prior["revision"] and at >= prior["at"],
                    "conflicting or regressed sample",
                )
            previous[key] = sample
            if now - at > ttl[key]:
                counts["stale"] += 1
            elif value is None:
                counts["unknown"] += 1
            else:
                counts["measured"] += 1
        summaries.append(counts)
    return summaries


def _unique(pairs):
    result = dict(pairs)
    _require(len(result) == len(pairs), "duplicate key")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("fixture", help="print the synthetic replay JSON")
    check = sub.add_parser("check", help="validate a replay and print frame coverage")
    check.add_argument("path", help="JSON file or - for stdin")
    check.add_argument(
        "--require-complete",
        action="store_true",
        help="exit 1 if any frame lacks a current measurement",
    )
    args = parser.parse_args(argv)
    if args.action == "fixture":
        print(json.dumps(fixture(), indent=2))
        return 0
    try:
        if args.path == "-":
            raw = sys.stdin.buffer.read(LIMIT + 1)
        else:
            with Path(args.path).open("rb") as stream:
                raw = stream.read(LIMIT + 1)
        _require(len(raw) <= LIMIT, "input exceeds 1 MiB")
        coverage = validate(json.loads(raw.decode("utf-8"), object_pairs_hook=_unique))
    except (OSError, RecursionError, UnicodeError, OverflowError, json.JSONDecodeError):
        print("Invalid dashboard replay or unreadable input.", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"Invalid dashboard replay: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(coverage))
    return int(
        args.require_complete and any(r["expected"] != r["measured"] for r in coverage)
    )


if __name__ == "__main__":
    sys.exit(main())
