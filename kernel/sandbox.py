"""kernel.sandbox — the safety boundary (PROTECTED).

Guarantees a self-edit can only ever touch the mutable body, and validates a
candidate file before it is allowed anywhere near the live tree:
  * path containment  — realpath must be inside body/ (no symlink escape, no ../ )
  * size cap          — refuse absurdly large writes
  * syntax check      — py_compile
  * isolated import   — execute the candidate in a throwaway module namespace
"""
from __future__ import annotations

import importlib.util
import time
from pathlib import Path
from typing import Tuple

from kernel.paths import BODY_DIR

MAX_FILE_BYTES = 256 * 1024  # 256 KiB — a body source file should be far smaller


class SandboxViolation(Exception):
    """Raised when a target escapes the body or a candidate fails a hard gate."""


def resolve_body_target(target: str | Path) -> Path:
    """Resolve `target` and require it to live inside body/. Refuse anything else
    (this is what keeps the auto-loop out of kernel/ and off the rest of disk)."""
    body = BODY_DIR.resolve()
    p = Path(target)
    if not p.is_absolute():
        p = (BODY_DIR / p)
    real = p.resolve()
    if real != body and body not in real.parents:
        raise SandboxViolation(f"target escapes body/: {target}")
    if real.suffix != ".py":
        raise SandboxViolation(f"only .py body files are editable: {target}")
    return real


def check_size(text: str) -> None:
    if len(text.encode("utf-8")) > MAX_FILE_BYTES:
        raise SandboxViolation(f"candidate exceeds {MAX_FILE_BYTES} bytes")


def syntax_ok(text: str, filename: str = "<candidate>") -> Tuple[bool, str]:
    try:
        compile(text, filename, "exec")
        return True, "syntax ok"
    except SyntaxError as e:
        return False, f"syntax error: {e}"


def isolated_import(path: Path) -> Tuple[bool, str]:
    """Execute a candidate file in a throwaway namespace to catch import-time
    errors, without touching the live process's modules."""
    try:
        name = f"_sagi_candidate_{int(time.time() * 1000)}"
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # compiles + runs top-level
        return True, "isolated import ok"
    except Exception as e:
        return False, f"import raised: {e}"
