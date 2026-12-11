"""kernel.journal — append-only audit log of self-edits (PROTECTED).

Kept in the kernel so the self-coding loop cannot rewrite its own audit trail.
One JSON object per line in data/journal.jsonl.
"""
from __future__ import annotations

import json
from typing import Dict, List

from kernel.paths import JOURNAL_FILE


def write(entry: Dict) -> None:
    with JOURNAL_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def recent(n: int = 10) -> List[Dict]:
    if not JOURNAL_FILE.exists():
        return []
    lines = JOURNAL_FILE.read_text(encoding="utf-8").splitlines()
    out = []
    for line in lines[-n:]:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return list(reversed(out))
