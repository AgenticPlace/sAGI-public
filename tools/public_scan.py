#!/usr/bin/env python3
"""Scan a built public tree for private repository names. Exit 1 on any hit.

    python tools/public_scan.py TREE [--repos tools/repos.txt]

The private names come from this development repository's tools/repos.txt (visibility column), so no network
is needed. Two checks:
  1. owner/name of every private repository, as a whole word, in every text file;
  2. the bare names of private cryptoAGI repositories, as whole words, in the docs people read
     (README.md, CHANGELOG.md, ROADMAP.md, llms.txt, docs/), except names that are ordinary words.
ACCEPTED lists the names the operator accepted (Savante review of v1.0.1, finding 11): provenance in
hash-bound persona / THOT / canon files, and this repository's own development name."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACCEPTED = {"AgenticPlace/sAGI", "AgenticPlace/DeltaVerse", "cryptoAGI/daio", "cryptoAGI/bankonOSML",
            "cryptoAGI/dmind"}
# bare cryptoAGI names that are ordinary words or standards, not identifying on their own
GENERIC = {"888", "arweave", "iso", "NFC", "oracle", "RWX", "space", "victory", "x402"}
READ_DOCS = ("README.md", "CHANGELOG.md", "ROADMAP.md", "llms.txt", "USAGE.md", "TECHNICAL.md", "DEPLOYMENT.md")


def private_names(repos: Path) -> list:
    out = []
    for line in repos.read_text().splitlines():
        f = line.split("\t")
        if len(f) > 1 and f[1] == "private":
            out.append(f[0])
    return out


def scan(tree: Path, names: list) -> list:
    hits = []
    full = [n for n in names if n not in ACCEPTED]
    full_re = re.compile(r"(?<![\w.-])(" + "|".join(map(re.escape, sorted(full, key=len, reverse=True)))
                         + r")(?![\w-]|\.\w)") if full else None
    bare = sorted({n.split("/", 1)[1] for n in names if n.startswith("cryptoAGI/")}
                  - GENERIC - {a.split("/", 1)[1] for a in ACCEPTED if a.startswith("cryptoAGI/")}, key=len, reverse=True)
    bare_re = re.compile(r"(?<![\w./-])(" + "|".join(map(re.escape, bare)) + r")(?![\w-]|\.\w)") if bare else None
    maps = set()
    try:                                  # the generated maps hold only public repositories' own data
        import json
        if json.loads((tree / "docs" / "repos.json").read_text()).get("public_only") is True:
            maps = {"docs/repos.json", "docs/REPOS.md", "tools/repos.txt"}
    except (OSError, ValueError):
        pass
    for p in sorted(tree.rglob("*")):
        if not p.is_file() or ".git" in p.relative_to(tree).parts or p.relative_to(tree).as_posix() in maps:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        rel = p.relative_to(tree).as_posix()
        doc = rel in READ_DOCS or rel.startswith("docs/")
        for i, line in enumerate(text.splitlines(), 1):
            for m in (full_re.finditer(line) if full_re else ()):
                hits.append(f"{rel}:{i}: {m.group(1)}")
            if doc and bare_re:
                for m in bare_re.finditer(line):
                    hits.append(f"{rel}:{i}: {m.group(1)} (bare cryptoAGI name)")
    return hits


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tree")
    ap.add_argument("--repos", default=str(ROOT / "tools" / "repos.txt"))
    a = ap.parse_args(argv)
    names = private_names(Path(a.repos))
    if not names:
        print(f"REFUSED: {a.repos} lists no private repositories (a public-only list cannot drive this scan)")
        return 2
    hits = scan(Path(a.tree), names)
    for h in hits:
        print(h)
    print(f"{len(hits)} private name(s) in {a.tree} ({len(names)} private repositories checked)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
