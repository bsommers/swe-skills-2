#!/usr/bin/env python3
"""Check the supplied organization profile template without making network calls."""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

TARGETS = {"public": (".github", "PUBLIC"), "members": (".github-private", "PRIVATE")}
LINK = re.compile(r"(!?)\[([^\[\]\n]*)\]\(([^()\s]+)\)")


def check(root, metadata, owner, audience):
    repo, visibility = TARGETS[audience]
    if not isinstance(metadata, dict) or (
        str(metadata.get("nameWithOwner")).lower() != f"{owner}/{repo}".lower()
        or metadata.get("visibility") != visibility
    ):
        raise ValueError("Wrong owner, repository or visibility for selected audience")
    profile = root / "profile"
    readme = profile / "README.md"
    if profile.is_symlink() or readme.is_symlink():
        raise ValueError("Use a regular profile directory and README")
    text = readme.read_text(encoding="utf-8")
    if "{{" in text or not re.search(r"^# \S", text, re.MULTILINE):
        raise ValueError("Replace template tokens and provide a heading")
    if re.search(r"[\[\]<>]", LINK.sub("", text)):
        raise ValueError("Use simple inline Markdown links and images only")
    for image, label, target in LINK.findall(text):
        if not label.strip():
            raise ValueError("Missing link label or image description")
        if image:
            if not re.fullmatch(r"assets/[\w.-]+\.(?:png|svg|jpg|gif|webp)", target):
                raise ValueError("Use an image in profile/assets")
            path = profile / target
            if (
                path.parent.is_symlink()
                or path.is_symlink()
                or not path.is_file()
                or not path.stat().st_size
            ):
                raise ValueError("Missing, linked or empty image")
        else:
            url = urlsplit(target)
            if (
                url.scheme != "https"
                or not url.hostname
                or url.username is not None
                or "\\" in target
            ):
                raise ValueError("Use HTTPS links without credentials")
            if audience == "public" and ".github-private" in url.path.lower().split(
                "/"
            ):
                raise ValueError("Member profile link on public page")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("owner")
    parser.add_argument("audience", choices=TARGETS)
    args = parser.parse_args()
    try:
        check(Path.cwd(), json.load(sys.stdin), args.owner, args.audience)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Profile check failed: {exc}\n")
    print("Profile template and repository metadata passed offline checks")


if __name__ == "__main__":
    main()
