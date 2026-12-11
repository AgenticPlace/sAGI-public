"""The Elasticsearch leg: a topic's passages in an Elasticsearch index, searched by Elasticsearch's own BM25.

    SAGI_ES_URL=http://127.0.0.1:9200 python -m rage es-push health     bulk-index the topic (index sagi-rage-health)
    python -m rage search health "burn" --legs bm25,dense,es

Elasticsearch scores with Lucene's BM25 (the same idf, k1 1.2, b 0.75 as ragesearch/1), but it keeps field
lengths in a lossy one-byte form and its statistics per shard, so its numbers are close to the words leg's,
not equal. It is a leg of its own: fused by rank, never by score, and named in every answer.

Settings: SAGI_ES_URL (no default: the leg is off without it), SAGI_ES_KEY (an API key, sent as
"Authorization: ApiKey ..."), SAGI_ES_PREFIX (default sagi-rage-). Only the stdlib HTTP client is used. The
title counts twice, as in ragesearch (title^2)."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Callable, Dict, List, Optional

from rage import ingest as ing
from rage.index import Index

BULK = 1000


def configured() -> bool:
    return bool((os.environ.get("SAGI_ES_URL") or "").strip())


class ESError(RuntimeError):
    def __init__(self, msg: str, code: int = 0):
        super().__init__(msg)
        self.code = code


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):   # the key never follows a redirect
        raise RuntimeError(f"Elasticsearch answered with a redirect ({code}); not followed while a key is set")


def _base() -> str:
    """SAGI_ES_URL, checked: http(s) only, no user:password in it (the key goes in SAGI_ES_KEY), and with a key
    plain http only to this machine. Errors never repeat the URL."""
    from urllib.parse import urlsplit
    u = (os.environ.get("SAGI_ES_URL") or "").strip().rstrip("/")
    if not u:
        raise RuntimeError("SAGI_ES_URL is not set")
    s = urlsplit(u)
    if s.scheme not in ("http", "https") or not s.hostname:
        raise RuntimeError("SAGI_ES_URL must be an http(s) address")
    if s.username or s.password:
        raise RuntimeError("SAGI_ES_URL holds a user name or password: put the key in SAGI_ES_KEY instead")
    if (os.environ.get("SAGI_ES_KEY") or "").strip() and s.scheme == "http" \
            and s.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise RuntimeError("SAGI_ES_KEY is not sent over plain http to another machine: use https")
    return u


def index_name(topic: str) -> str:
    return (os.environ.get("SAGI_ES_PREFIX") or "sagi-rage-") + topic


def _call(method: str, path: str, body=None, ndjson: bool = False, timeout: float = 30):
    data = None
    headers = {}
    if body is not None:
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        headers["Content-Type"] = "application/x-ndjson" if ndjson else "application/json"
    key = (os.environ.get("SAGI_ES_KEY") or "").strip()
    if key:
        headers["Authorization"] = "ApiKey " + key
    base = _base()
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    opener = urllib.request.build_opener(_NoRedirect) if key else urllib.request.build_opener()
    try:
        with opener.open(req, timeout=timeout) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise ESError(f"Elasticsearch answered {e.code}", e.code) from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"Elasticsearch unreachable ({str(e.reason).replace(base, 'SAGI_ES_URL')[:120]})") from None
    return json.loads(raw) if raw else {}


def push(topic: str, say: Callable[[str], None] = print) -> Dict[str, int]:
    """(Re)create the topic's index and bulk-load every passage, with the passage id as the document id."""
    ix = Index(ing.index_path(topic))
    name = index_name(topic)
    try:
        _call("DELETE", f"/{name}")
    except ESError as e:
        if e.code != 404:
            raise
    _call("PUT", f"/{name}", {"settings": {"index": {"similarity": {"default": {"type": "BM25", "k1": 1.2, "b": 0.75}}}},
                              "mappings": {"properties": {"title": {"type": "text"}, "text": {"type": "text"},
                                                          "source": {"type": "keyword"}, "ref": {"type": "keyword"},
                                                          "url": {"type": "keyword", "index": False}}}})
    n, errors = 0, 0
    rows = ix.db.execute("SELECT pid, title, text, source, ref, url FROM passages ORDER BY pid")
    while True:
        part = rows.fetchmany(BULK)
        if not part:
            break
        lines = []
        for pid, title, text, source, ref, url in part:
            lines.append(json.dumps({"index": {"_index": name, "_id": str(pid)}}))
            lines.append(json.dumps({"title": title, "text": text, "source": source, "ref": ref, "url": url},
                                    ensure_ascii=False))
        r = _call("POST", "/_bulk", "\n".join(lines) + "\n", ndjson=True, timeout=120)
        errors += sum(1 for it in r.get("items", []) if (it.get("index") or {}).get("error"))
        n += len(part)
    _call("POST", f"/{name}/_refresh")
    say(f"{topic}: {n:,} passages pushed to {name} ({errors} errors)")
    return {"pushed": n, "errors": errors}


def search(topic: str, q: str, k: int = 30) -> List[tuple]:
    """[(pid, score)] from Elasticsearch, best first."""
    r = _call("POST", f"/{index_name(topic)}/_search",
              {"size": k, "_source": False, "query": {"multi_match": {"query": q, "fields": ["title^2", "text"]}}},
              timeout=15)
    return [(int(h["_id"]), float(h.get("_score") or 0.0)) for h in r.get("hits", {}).get("hits", [])]
