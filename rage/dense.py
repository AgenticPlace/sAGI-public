"""The dense (meaning) leg: passages embedded by a local model, searched by cosine similarity.

    python -m rage embed health [--limit N] [--first SOURCE_ID]     fill the vectors, resumable
    python -m rage search health "burned my hand"                   all legs, fused by rank (RRF)

The embedder is Ollama's /api/embed (SAGI_EMBED_URL, default http://127.0.0.1:11434) with SAGI_EMBED_MODEL
(default all-minilm: 384 dimensions, 45 MB, about 4.5 passages a second on this laptop's CPU; bge-m3, the model
mindX uses, managed 0.13 to 0.32 here, which is days for the health corpus). The model and its dimension are
part of the store's identity: vectors of two models are never mixed (the RAGE rule), so each model has its own
file, <topic>/dense-<model>-<dims>.sqlite, and a store refuses vectors of another model digest.

Vectors are normalised, then kept as int8 with one scale per row (as drAIML 2.0 ships its index): 384 bytes a
passage. The text embedded is the title and the passage, cut at 1,000 characters (the model reads 256 tokens).
Each row keeps sha256(model || dims || text), so a changed passage is embedded again and an unchanged one never.

A store that is only partly filled still answers: the leg says how many passages it covers ("note"), and rank
fusion lets the words leg carry the rest. numpy is needed to search (requirements-rage.txt); without it the leg
fails and says so, and the other legs still answer."""
from __future__ import annotations

import hashlib
import json
import os
import time
import re
import sqlite3
import threading
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional

from rage import ingest as ing
from rage.index import Index

TEXT_CAP = 1000
BATCH = 32
MIN_FREE_MB = 300
WAITS, WAIT_S = 20, 30          # a long fill waits up to 10 minutes per batch for memory or the embedder
SCHEMA = "sagi.rage_dense/1"
_cache: Dict[str, "Store"] = {}
_qcache: Dict[str, list] = {}
_lock = threading.Lock()


def model() -> str:
    return (os.environ.get("SAGI_EMBED_MODEL") or "all-minilm").strip()


def url() -> str:
    return (os.environ.get("SAGI_EMBED_URL") or "http://127.0.0.1:11434").rstrip("/")


def _free_mb() -> Optional[int]:
    try:
        for line in open("/proc/meminfo"):
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    except OSError:
        return None
    return None


def embed(texts: List[str], timeout: float = 300) -> List[List[float]]:
    """Ollama /api/embed. Refuses when the machine is short of memory (a model load could stall it)."""
    free = _free_mb()
    if free is not None and free < MIN_FREE_MB:
        raise RuntimeError(f"only {free} MB of memory free; the embedder needs {MIN_FREE_MB}")
    body = json.dumps({"model": model(), "input": texts, "keep_alive": "2m", "truncate": True}).encode()
    req = urllib.request.Request(url() + "/api/embed", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.load(r)["embeddings"]
    if len(out) != len(texts):
        raise RuntimeError(f"the embedder returned {len(out)} vectors for {len(texts)} texts")
    return out


def model_digest() -> Optional[str]:
    try:
        with urllib.request.urlopen(url() + "/api/tags", timeout=5) as r:
            for m in json.load(r).get("models", []):
                if m.get("name") in (model(), model() + ":latest"):
                    return m.get("digest")
    except Exception:
        return None
    return None


_live: Dict[str, tuple] = {}


def check_build(st: "Store") -> None:
    """Refuse a query whose vector would come from another build of the model than the store's (a re-pulled
    model, or SAGI_EMBED_URL pointing at another server): the two spaces are never compared. Asked of the
    embedder at most once a minute."""
    want = dict(st.db.execute("SELECT key, value FROM meta")).get("model_digest") or ""
    if not want:
        raise RuntimeError(f"{st.path.name} records no model build: remove it and embed again")
    now = time.monotonic()
    hit = _live.get(url() + st.model)
    if hit is None or now - hit[1] > 60:
        hit = _live[url() + st.model] = (model_digest(), now)
    if hit[0] is None:
        raise RuntimeError(f"the embedder at SAGI_EMBED_URL does not list {st.model}")
    if hit[0] != want:
        raise RuntimeError(f"the embedder's {st.model} is build {hit[0][:12]}…, the vectors are {want[:12]}…: "
                           "not compared (remove the store and embed again)")


def passage_text(title: str, text: str) -> str:
    return ((title + " — ") if title else "") + (text or "")


def _key(text: str, mdl: str, dims: int) -> str:
    return hashlib.sha256(f"{mdl}\x1f{dims}\x1f{text[:TEXT_CAP]}".encode()).hexdigest()


def _quantise(v: List[float]):
    n = sum(x * x for x in v) ** 0.5 or 1.0
    u = [x / n for x in v]
    m = max(abs(x) for x in u) or 1.0
    return m / 127.0, bytes((int(round(x / m * 127)) & 0xFF) for x in u)


def store_path(topic: str, mdl: str, dims: int) -> Path:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", mdl)
    return ing.topic_dir(topic) / f"dense-{slug}-{dims}.sqlite"


class Store:
    def __init__(self, path: Path, mdl: str, dims: int, digest: Optional[str] = None, create: bool = False):
        self.path, self.model, self.dims = Path(path), mdl, dims
        if not create and not self.path.is_file():
            raise FileNotFoundError(self.path)
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.executescript("""CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS vecs(pid INTEGER PRIMARY KEY, key TEXT NOT NULL, scale REAL NOT NULL,
                                            v BLOB NOT NULL);""")
        meta = dict(self.db.execute("SELECT key, value FROM meta"))
        if not meta:
            self.db.executemany("INSERT INTO meta VALUES (?,?)", [("schema", SCHEMA), ("model", mdl),
                                ("dims", str(dims)), ("model_digest", digest or "")])
            self.db.commit()
            meta = dict(self.db.execute("SELECT key, value FROM meta"))
        if meta.get("schema") != SCHEMA or meta.get("model") != mdl or meta.get("dims") != str(dims):
            raise ValueError(f"{self.path} holds vectors of {meta.get('model')}/{meta.get('dims')}, not {mdl}/{dims}")
        if digest and meta.get("model_digest") and meta["model_digest"] != digest:
            raise ValueError(f"{self.path} was filled by another build of {mdl} ({meta['model_digest'][:12]}…); "
                             "vectors of two models are never mixed: remove the file to embed again")
        self._mat = None

    def count(self) -> int:
        return self.db.execute("SELECT count(*) FROM vecs").fetchone()[0]

    def put(self, rows) -> None:
        self.db.executemany("INSERT OR REPLACE INTO vecs VALUES (?,?,?,?)", rows)
        self.db.commit()
        self._mat = None

    def matrix(self):
        import numpy as np
        if self._mat is None:
            pids, scales, blobs = [], [], []
            for pid, scale, v in self.db.execute("SELECT pid, scale, v FROM vecs ORDER BY pid"):
                pids.append(pid)
                scales.append(scale)
                blobs.append(v)
            m = np.frombuffer(b"".join(blobs), dtype=np.int8).reshape(len(pids), self.dims) if pids else \
                np.zeros((0, self.dims), dtype=np.int8)
            self._mat = (np.array(pids, dtype=np.int64), np.array(scales, dtype=np.float32), m)
        return self._mat

    def search(self, qvec: List[float], k: int = 30) -> List[tuple]:
        import numpy as np
        pids, scales, m = self.matrix()
        if not len(pids):
            return []
        q = np.asarray(qvec, dtype=np.float32)
        q /= (np.linalg.norm(q) or 1.0)
        sims = (m.astype(np.float32) @ q) * scales
        top = np.argsort(-sims, kind="stable")[:k]
        return [(int(pids[i]), float(sims[i])) for i in top]


def open_store(topic: str) -> Optional[Store]:
    """The topic's store for the current model, or None when nothing is embedded yet."""
    mdl = model()
    with _lock:
        for key, st in list(_cache.items()):
            if key.startswith(f"{topic}\x1f{mdl}\x1f"):
                return st
        d = ing.topic_dir(topic)
        slug = re.sub(r"[^A-Za-z0-9._-]+", "_", mdl)
        found = sorted(d.glob(f"dense-{slug}-*.sqlite")) if d.is_dir() else []
        if not found:
            return None
        dims = int(found[0].stem.rsplit("-", 1)[1])
        st = _cache[f"{topic}\x1f{mdl}\x1f{dims}"] = Store(found[0], mdl, dims)
        return st


def query_vector(q: str) -> List[float]:
    key = f"{model()}\x1f{q}"
    v = _qcache.get(key)
    if v is None:
        # a question waits for its vector at most SAGI_EMBED_QUERY_TIMEOUT seconds (15): past that the dense leg
        # says why and the other legs answer alone
        v = _qcache[key] = embed([q[:TEXT_CAP]], timeout=float(os.environ.get("SAGI_EMBED_QUERY_TIMEOUT") or 15))[0]
        if len(_qcache) > 256:
            _qcache.pop(next(iter(_qcache)))
    return v


def fill(topic: str, *, limit: Optional[int] = None, first: Optional[str] = None,
         say: Callable[[str], None] = print) -> Dict[str, int]:
    """Embed the topic's passages that have no vector yet (or whose text changed), BATCH at a time, committing
    each batch, so it can be stopped and resumed. `first` embeds one source's passages before the others."""
    ix = Index(ing.index_path(topic))
    mdl, digest = model(), model_digest()
    if not digest:
        raise RuntimeError(f"the embedder does not report a build for {mdl} (/api/tags): its vectors could not be "
                           "told from another build's, so none are stored")
    probe = embed(["dimension probe"])[0]
    dims = len(probe)
    st = Store(store_path(topic, mdl, dims), mdl, dims, digest, create=True)
    have = dict(st.db.execute("SELECT pid, key FROM vecs"))
    rows = ix.db.execute("SELECT pid, title, text, source, ref FROM passages ORDER BY pid").fetchall()
    if first:
        rows.sort(key=lambda r: (not (r[4] or "").startswith(first + ":") and r[3] != first, r[0]))
    todo = []
    for pid, title, text, _src, _ref in rows:
        t = passage_text(title, text)[:TEXT_CAP]
        k = _key(t, mdl, dims)
        if have.get(pid) != k:
            todo.append((pid, t, k))
    if limit is not None:
        todo = todo[:limit]
    done = 0
    for i in range(0, len(todo), BATCH):
        part = todo[i:i + BATCH]
        for attempt in range(WAITS + 1):
            try:
                vecs = embed([t for _, t, _ in part])
                break
            except Exception as e:             # short memory, or Ollama busy: wait for it rather than stop
                if attempt == WAITS:
                    say(f"{topic}: stopped after {st.count():,} of {ix.n:,} ({e}); run it again to go on")
                    raise
                say(f"{topic}: waiting {WAIT_S} s ({e})")
                time.sleep(WAIT_S)
        st.put([(pid, k, *_quantise(v)) for (pid, _t, k), v in zip(part, vecs)])
        done += len(part)
        if done % (BATCH * 10) == 0 or done == len(todo):
            say(f"{topic}: {st.count():,} of {ix.n:,} passages embedded ({mdl}, {dims} dims)")
    with _lock:
        for key in [k for k in _cache if k.startswith(f"{topic}\x1f")]:
            _cache.pop(key)
    return {"embedded": done, "total": ix.n, "stored": st.count(), "dims": dims}
