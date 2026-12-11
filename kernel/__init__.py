"""sAGI kernel — the protected core.

Guarantees the two invariants the self-modifying system must never lose:
(1) it can receive an input, and (2) it can show a response — plus the ability
to roll back. The kernel is off-limits to the autonomous self-coding loop;
changes here require human approval (see kernel.governor).
"""

from pathlib import Path as _Path

try:
    __version__ = (_Path(__file__).resolve().parents[1] / "VERSION").read_text().strip()
except OSError:  # running from an unusual layout; the VERSION file is the source of truth
    __version__ = "0.0.0"
