"""sAGI's personas. sAGI is the engine; a .persona is an identity the engine can carry.

    from personas import names, load, prompt_for
    names()                 # every registered persona
    load("savante")         # the registry entry + the parsed .persona
    prompt_for("suntsu")    # the text sAGI adds to its prompt to speak as that persona
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

HERE = Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def registry() -> Dict[str, Any]:
    return json.loads((HERE / "registry.json").read_text(encoding="utf-8"))


def names() -> List[str]:
    return [p["name"] for p in registry()["personas"]]


def entry(name: str) -> Dict[str, Any]:
    for p in registry()["personas"]:
        if p["name"] == name:
            return p
    raise KeyError(f"no persona {name!r}; known: {', '.join(names())}")


def path(name: str) -> Path:
    e = entry(name)
    return HERE / e["dir"] / e["persona"]


def manifest_path(name: str) -> Optional[Path]:
    e = entry(name)
    if not e.get("manifest"):
        return None
    p = HERE / e["dir"] / e["manifest"]
    return p if p.exists() else None


def load(name: str) -> Dict[str, Any]:
    return {**entry(name), "data": json.loads(path(name).read_text(encoding="utf-8"))}


def prompt_for(name: str) -> str:
    """The persona section of sAGI's system prompt. Uses the persona's own system_prompt
    when it has one; otherwise builds one from the boardroom fields."""
    d = load(name)["data"]
    if isinstance(d.get("system_prompt"), str) and d["system_prompt"].strip():
        body = d["system_prompt"].strip()
    else:
        parts = [f"You are {d.get('name', name)}" + (f", {d['role'].replace('_', ' ')}" if d.get("role") else "") + "."]
        for k in ("description", "communication_style"):
            if d.get(k):
                parts.append(f"{k.replace('_', ' ').capitalize()}: {d[k]}")
        if d.get("expertise_areas"):
            parts.append("Expertise: " + ", ".join(x.replace("_", " ") for x in d["expertise_areas"]))
        body = "\n".join(parts)
    return (f"Persona: {name}. The sAGI engine is carrying this persona; its rules above still hold "
            f"(recovery, storage, honesty).\n{body}")


def engine(name: Optional[str]):
    """The persona's engine requirements: a module with before(text) -> dict, after(answer, ctx) -> str and
    SELF_EDIT (bool), named by the registry's `engine` field; None for personas that only change the prompt."""
    if not name:
        return None
    mod = entry(name).get("engine")
    if not mod:
        return None
    import importlib
    return importlib.import_module(mod)
