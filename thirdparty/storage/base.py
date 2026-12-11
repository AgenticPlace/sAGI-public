"""Shared pieces: the gitmind Source base (or a stand-in when gitmind is absent), and a
small multipart/JSON HTTP helper on the standard library."""
from __future__ import annotations

import asyncio
import json
import secrets
import urllib.error
import urllib.request
from typing import Any, Dict, Optional, Tuple

try:
    from gitmind import Source  # the interface gitmind replicates bundles to
except Exception:  # pragma: no cover - gitmind is a hard requirement of sAGI
    class Source:  # type: ignore[no-redef]
        name = "base"

        async def put(self, data: bytes, label: str) -> Dict[str, Any]:
            raise NotImplementedError

UA = "sAGI-storage/1"


def multipart(fields: Dict[str, str], filename: str, data: bytes,
              field: str = "file") -> Tuple[bytes, str]:
    b = "----sagi" + secrets.token_hex(8)
    out = bytearray()
    for k, v in fields.items():
        out += (f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n").encode()
    out += (f"--{b}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{filename}\"\r\n"
            "Content-Type: application/octet-stream\r\n\r\n").encode()
    out += data + f"\r\n--{b}--\r\n".encode()
    return bytes(out), f"multipart/form-data; boundary={b}"


def http(method: str, url: str, *, body: Optional[bytes] = None, headers: Optional[Dict[str, str]] = None,
         timeout: float = 120.0) -> Tuple[int, Any]:
    """Blocking request. Returns (status, parsed JSON or text). Never raises on HTTP errors."""
    req = urllib.request.Request(url, data=body, method=method, headers={"User-Agent": UA, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            code, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read()
    text = raw.decode("utf-8", "replace")
    try:
        return code, json.loads(text.strip().splitlines()[-1]) if text.strip() else None
    except (ValueError, IndexError):
        return code, text


async def ahttp(*args, **kw) -> Tuple[int, Any]:
    return await asyncio.to_thread(http, *args, **kw)


def fail(name: str, error: str) -> Dict[str, Any]:
    return {"name": name, "ok": False, "error": error[:200]}
