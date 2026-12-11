#!/usr/bin/env python3
"""Bump sAGI's release version by 0.0.1, rolling each digit over at 10.

    0.0.3 -> 0.0.4      0.0.9 -> 0.1.0      0.9.9 -> 1.0.0      1.9.9 -> 2.0.0

Usage:
    python scripts/bump_version.py --dry-run   # print the next version, change nothing
    python scripts/bump_version.py             # write the next version to VERSION
    python scripts/bump_version.py --tag       # tag the COMMITTED VERSION as vX.Y.Z (no bump)

Release = bump, update CHANGELOG, commit, then --tag. --tag refuses unless VERSION is committed and
unchanged, so a tag vX.Y.Z always points at a commit whose VERSION reads X.Y.Z.

The major digit is unbounded; minor and patch run 0-9.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION_FILE = ROOT / "VERSION"


def parse(text: str) -> tuple[int, int, int]:
    parts = text.strip().lstrip("v").split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"not a MAJOR.MINOR.PATCH version: {text!r}")
    major, minor, patch = (int(p) for p in parts)
    if minor > 9 or patch > 9:
        raise ValueError(f"minor and patch must be 0-9 under the rollover rule: {text!r}")
    return major, minor, patch


def bump(version: str) -> str:
    """Add 0.0.1 with carry at 10: patch rolls 9 -> 0 into minor, minor 9 -> 0 into major."""
    major, minor, patch = parse(version)
    patch += 1
    if patch == 10:
        patch, minor = 0, minor + 1
    if minor == 10:
        minor, major = 0, major + 1
    return f"{major}.{minor}.{patch}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="print the next version and change nothing")
    ap.add_argument("--tag", action="store_true", help="tag the committed VERSION as vX.Y.Z; does not bump")
    args = ap.parse_args(argv)

    current = VERSION_FILE.read_text().strip()
    if args.tag:
        return tag(current)
    nxt = bump(current)
    if args.dry_run:
        print(nxt)
        return 0
    VERSION_FILE.write_text(nxt + "\n")
    print(f"{current} -> {nxt}  (update CHANGELOG.md, commit, then: --tag)")
    return 0


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)


def tag(version: str) -> int:
    parse(version)
    committed = git("show", "HEAD:VERSION")
    if committed.returncode != 0 or committed.stdout.strip() != version:
        print(f"refusing: VERSION reads {version} but HEAD:VERSION reads {committed.stdout.strip() or '?'}; commit it first")
        return 1
    if git("status", "--porcelain", "--", "VERSION").stdout.strip():
        print("refusing: VERSION has uncommitted changes")
        return 1
    name = f"v{version}"
    if git("rev-parse", "-q", "--verify", f"refs/tags/{name}").returncode == 0:
        print(f"refusing: tag {name} already exists")
        return 1
    r = git("tag", "-a", name, "-m", f"sAGI {name}")
    if r.returncode != 0:
        print(r.stderr.strip())
        return r.returncode
    print(f"tagged {name} at {git('rev-parse', '--short', 'HEAD').stdout.strip()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
