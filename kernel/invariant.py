"""kernel.invariant — the contract every self-edit must preserve (PROTECTED).

The sAGI invariant: the system must always be able to (1) take an input and
(2) show a response. In code terms that means the body must keep exposing:
  * body/ui.py    -> render(ctx)                 (the output channel)
  * body/mind.py  -> Mind.answer / Mind.classify (input handling)

check() loads a candidate file in isolation and verifies the relevant contract.
A candidate that would break input-or-output fails here and is never promoted.
"""
from __future__ import annotations

import importlib.util
import inspect
import time
from pathlib import Path
from typing import Tuple

# body-file basename -> required symbols and the minimum callable arity
_CONTRACTS = {
    "ui.py": {"render": ("function", 1)},                 # render(ctx)
    "mind.py": {"Mind": ("class", None)},                 # Mind class...
    "theme.py": {"apply": ("function", 0)},               # apply() — the visual expression
}
_METHOD_CONTRACTS = {"mind.py": {"Mind": ["answer", "classify"]}}


def _load(path: Path):
    name = f"_sagi_invariant_{int(time.time() * 1000)}"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check(target_basename: str, candidate_path: Path) -> Tuple[bool, str]:
    """Verify a candidate body file preserves the input/output contract for its
    role. Files with no declared contract only need to import cleanly."""
    try:
        mod = _load(Path(candidate_path))
    except Exception as e:
        return False, f"candidate import failed: {e}"

    contract = _CONTRACTS.get(target_basename)
    if not contract:
        return True, "no contract for this file (import ok)"

    for sym, (kind, arity) in contract.items():
        obj = getattr(mod, sym, None)
        if obj is None:
            return False, f"invariant broken: missing `{sym}`"
        if kind == "function":
            if not callable(obj):
                return False, f"invariant broken: `{sym}` not callable"
            params = [p for p in inspect.signature(obj).parameters.values()
                      if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
            if arity is not None and len(params) < arity:
                return False, f"invariant broken: `{sym}` must accept {arity} arg(s)"
        elif kind == "class" and not inspect.isclass(obj):
            return False, f"invariant broken: `{sym}` is not a class"

    for cls_name, methods in _METHOD_CONTRACTS.get(target_basename, {}).items():
        cls = getattr(mod, cls_name, None)
        for m in methods:
            if not callable(getattr(cls, m, None)):
                return False, f"invariant broken: `{cls_name}.{m}` missing"

    return True, "invariant preserved (input + output intact)"
