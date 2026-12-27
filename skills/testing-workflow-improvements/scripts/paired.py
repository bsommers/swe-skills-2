"""Compare two matched CSV files. Positive gains always indicate improvement."""
import argparse
import csv
import json
import math
import statistics


def read(path, key, metric):
    data = {}
    with open(path, newline="", encoding="utf-8-sig") as source:
        rows = csv.DictReader(source)
        header = rows.fieldnames or []
        if key == metric or header.count(key) != 1 or header.count(metric) != 1:
            raise ValueError("expected distinct unique key and metric columns")
        for row in rows:
            name = (row[key] or "").strip()
            value = float(row[metric] or "nan")
            if not name or name in data or not math.isfinite(value) or None in row:
                raise ValueError(f"invalid or duplicate case at line {rows.line_num}")
            data[name] = value
    if not data:
        raise ValueError("empty input")
    return data


def compare(before, after, lower):
    if before.keys() != after.keys():
        raise ValueError("case sets differ")
    gains = {k: (after[k] - before[k]) * (-1 if lower else 1) for k in sorted(before)}
    if not all(map(math.isfinite, gains.values())):
        raise ValueError("gain overflow")
    return dict(cases=len(gains), mean_gain=statistics.mean(gains.values()),
                wins=sum(v > 0 for v in gains.values()),
                regressions=sum(v < 0 for v in gains.values()), gains=gains)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline")
    parser.add_argument("candidate")
    parser.add_argument("--key", required=True)
    parser.add_argument("--metric", required=True)
    parser.add_argument("--lower", action="store_true", help="lower scores are better")
    args = parser.parse_args()
    try:
        before = read(args.baseline, args.key, args.metric)
        after = read(args.candidate, args.key, args.metric)
        print(json.dumps(compare(before, after, args.lower), allow_nan=False, indent=2))
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
