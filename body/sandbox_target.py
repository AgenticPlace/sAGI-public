"""body.sandbox_target — a designed-safe self-edit target (MUTABLE).

Imports nothing from the rest of the system and is imported by no live path, so
sAGI can practise self-edits here with zero blast radius. Analogous to mindX's
sentinel_target. It has no invariant contract, so any edit that imports cleanly
may be promoted.
"""

VERSION = 1


def describe() -> str:
    return f"sandbox_target v{VERSION}"


def greet() -> str:
    return "hello from sAGI"