"""Tolerant JSON extraction from LLM output (adapted from mindX utils.json_extract).

LLMs frequently wrap JSON in prose, markdown fences, or <think>…</think> blocks.
extract_json strips that scaffolding and recovers the first valid JSON object/array.
It NEVER raises — callers get None on genuine failure.
"""
from __future__ import annotations

import json
import re
from typing import Any, Optional

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)


def _balanced_span(text: str, open_ch: str, close_ch: str) -> Optional[str]:
    """First balanced open_ch…close_ch substring (string-aware), or None."""
    start = text.find(open_ch)
    if start == -1:
        return None
    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            if escape:
                escape = False
            elif c == "\\":
                escape = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return None


def extract_json(raw: Any) -> Optional[Any]:
    """Best-effort parse of JSON embedded in arbitrary LLM text. Never raises."""
    if raw is None:
        return None
    if isinstance(raw, (dict, list)):
        return raw
    text = str(raw).strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        pass
    cleaned = _THINK_RE.sub("", text).strip()
    if cleaned != text:
        try:
            return json.loads(cleaned)
        except (ValueError, TypeError):
            pass
    m = _FENCE_RE.search(cleaned)
    if m:
        inner = m.group(1).strip()
        try:
            return json.loads(inner)
        except (ValueError, TypeError):
            cleaned = inner
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        span = _balanced_span(cleaned, open_ch, close_ch)
        if span:
            try:
                return json.loads(span)
            except (ValueError, TypeError):
                continue
    return None
