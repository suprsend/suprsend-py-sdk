#!/usr/bin/env python3
"""Release helper driven by the RELEASED_VERSION file.

Usage:
  release_notes.py changelog <tag> [--output dist/CHANGELOG.md]
  release_notes.py update    <tag>

RELEASED_VERSION holds a single line: RELEASED_VERSION=<semver>
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

VERSION_FILE = Path(__file__).resolve().parent.parent / "RELEASED_VERSION"
REPO_URL = "https://github.com/suprsend/suprsend-py-sdk"
SEMVER = re.compile(r"v?([0-9]+)\.([0-9]+)\.([0-9]+)")


def parse(v):
    m = SEMVER.fullmatch(v)
    if not m:
        sys.exit(f"error: '{v}' is not a plain semver (X.Y.Z)")
    return tuple(int(x) for x in m.groups())


def fmt(t):
    return "v" + ".".join(map(str, t))


def read_released():
    text = VERSION_FILE.read_text().strip()
    m = re.fullmatch(r"RELEASED_VERSION=(\S+)", text)
    if not m:
        sys.exit(f"error: {VERSION_FILE} must contain RELEASED_VERSION=<semver>")
    return parse(m.group(1))


def existing_tags():
    out = subprocess.run(["git", "tag", "--list", "v*"], check=True,
                         capture_output=True, text=True).stdout.split()
    return [parse(t) for t in out if SEMVER.fullmatch(t)]


def commits(prev_tag, new_tag):
    out = subprocess.run(
        ["git", "log", "--pretty=format:- %s", f"{prev_tag}..{new_tag}"],
        check=True, capture_output=True, text=True,
    ).stdout
    return out


def cmd_changelog(args):
    prev, new = read_released(), parse(args.tag)
    if new <= prev:
        sys.exit(f"error: {fmt(new)} is not greater than released {fmt(prev)}")

    lines = [f"Release {fmt(new)}", "", "Changes:", commits(fmt(prev), args.tag)]

    # Only add the link for the first release of a new minor/major line. Decide from
    # existing tags (not just the file) so a stale RELEASED_VERSION can't cause repeats.
    others = [t for t in existing_tags() if t != new]
    older = [t for t in others if t < new]
    compare_from = None
    if not any(t[0] == new[0] for t in others) and older:
        # new major (both differ -> major wins): from the previous major's .0.0
        compare_from = fmt((max(older)[0], 0, 0))
    elif not any(t[:2] == new[:2] for t in others) and older:
        # new minor: from the last release before it
        compare_from = fmt(max(older))
    if compare_from:
        lines += ["", f"Full Changelog: {compare_from}...{fmt(new)}"]

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print(out.read_text())


def cmd_update(args):
    new = parse(args.tag)
    if new <= read_released():
        sys.exit(f"error: {fmt(new)} is not greater than the released version")
    VERSION_FILE.write_text(f"RELEASED_VERSION={'.'.join(map(str, new))}\n")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("changelog")
    c.add_argument("tag")
    c.add_argument("--output", default="dist/CHANGELOG.md")
    c.set_defaults(fn=cmd_changelog)
    u = sub.add_parser("update")
    u.add_argument("tag")
    u.set_defaults(fn=cmd_update)
    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
