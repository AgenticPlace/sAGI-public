"""Canonical filesystem locations for the sAGI runtime.

All paths derive from the repo root (the parent of kernel/), so the process
CWD does not matter. BODY_DIR is the only tree the self-coding loop may write.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]      # the repo root
KERNEL_DIR = ROOT / "kernel"                     # protected — approval-gated
BODY_DIR = ROOT / "body"                         # mutable — self-editable
PROMPTS_DIR = BODY_DIR / "prompts"
DATA_DIR = ROOT / "data"
ITERATIONS_DIR = DATA_DIR / "iterations"         # isolated candidate edits
BACKUPS_DIR = DATA_DIR / "backups"               # pre-edit file snapshots
JOURNAL_FILE = DATA_DIR / "journal.jsonl"        # self-edit history

for _d in (DATA_DIR, ITERATIONS_DIR, BACKUPS_DIR):
    _d.mkdir(parents=True, exist_ok=True)
