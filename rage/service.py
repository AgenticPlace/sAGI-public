"""The ragesearch/1 HTTP service over sAGI's corpora, for the RAGEbar.

    GET /health                                   what is ingested, embedded and which legs run
    GET /search?q=&k=&corpus=&legs=&mode=agent    the standard response; mode=agent adds the agent's steps

One handler, `handle(path, params, generate=None)`, serves both:
  - `python -m rage serve [--port 4036]`: stdlib only, on 127.0.0.1 (refuses any other address);
  - sAGI's own web app, which mounts it at /ragesearch (body/ui.py) and gives agent mode sAGI's model.

CORS is sent only for the origins listed in SAGI_RAGE_ORIGINS (comma separated); the sAGI page itself is same
origin and needs none. Nothing is logged but the request line's path; queries stay on the machine unless a
leg is pointed elsewhere (SAGI_EMBED_URL, SAGI_ES_URL)."""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from rage import fuse

MAX_K = 50


def handle(path: str, params: Dict[str, str], generate: Optional[Callable[[str, str], str]] = None) -> Tuple[int, Dict]:
    path = "/" + path.strip("/").split("/")[-1] if path.strip("/") else "/"
    if path == "/health":
        return 200, fuse.health()
    if path != "/search":
        return 404, {"error": "not found: /health or /search"}
    q = (params.get("q") or "").strip()[:500]
    if not q:
        return 400, {"error": "q is required"}
    try:
        k = max(1, min(MAX_K, int(params.get("k") or 10)))
    except ValueError:
        return 400, {"error": "k must be a number"}
    corpus = (params.get("corpus") or "all").strip()
    known = fuse.topics_ingested()
    if corpus not in ("all", *known):
        # the RAGEbar's own corpus names (articles, self, deltaverse) mean "everything here"
        corpus = "all"
    legs = [l for l in (params.get("legs") or "").split(",") if l in fuse.LEGS] or None
    if (params.get("mode") or "") == "agent":
        return 200, fuse.agent(q, corpus, legs, min(k, 10), generate=generate)
    return 200, fuse.envelope(q, corpus, legs, k)


def _origins():
    return {o.strip().rstrip("/") for o in (os.environ.get("SAGI_RAGE_ORIGINS") or "").split(",") if o.strip()}


class _Handler(BaseHTTPRequestHandler):
    generate = None

    def _send(self, code: int, body: Dict) -> None:
        raw = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        origin = (self.headers.get("Origin") or "").rstrip("/")
        if origin and origin in _origins():
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        params = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            code, body = handle(u.path, params, type(self).generate)
        except Exception as e:                 # a failure is an answer, never a dropped connection
            code, body = 500, {"error": str(e)[:200]}
        self._send(code, body)

    def log_message(self, fmt, *args):     # the path only: a query is the person's words
        print(f"rage: {self.command} {urlparse(self.path).path}")


def serve(port: int = 4036, host: str = "127.0.0.1") -> None:
    if host not in ("127.0.0.1", "::1", "localhost"):
        raise SystemExit("refusing: the RAGE service listens on loopback only")
    srv = ThreadingHTTPServer((host, port), _Handler)
    print(f"ragesearch/1 on http://{host}:{port}/health  (corpora: {', '.join(fuse.topics_ingested()) or 'none'})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
