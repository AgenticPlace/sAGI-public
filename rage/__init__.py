"""RAGE in sAGI: retrieval augmented generative engine over pinned, openly licensed corpora, by topic.

    python -m rage topics                 # what can be ingested, with licences
    python -m rage ingest health          # fetch (pinned, verified), index, write the knowledge record
    python -m rage search health "burn on the hand"
    python -m rage status

A persona engine asks for evidence with `evidence(topic, query)`. When the topic is not ingested it gets None
and says so in its prompt; with SAGI_RAGE_AUTO=1 the first such call starts the ingest in the background (one
per topic per process), and evidence arrives from a later answer. Evidence is searched through every leg that runs
(rage/fuse.py): words (ragesearch/1's BM25 from a disk index, rage/index.py, ranked as Savante, bankML and browseML
do), meaning (rage/dense.py: the question goes to the embedder at SAGI_EMBED_URL, local Ollama by default) and
Elasticsearch (rage/es.py: only when SAGI_ES_URL is set, and the question goes there), joined by rank.
`legs=["bm25"]` keeps a search on this machine; `budget` caps its time, falling back to words alone."""
from __future__ import annotations

import os
import threading
from typing import Dict, List, Optional

from rage import ingest as _ing
from rage.index import Index

_open: Dict[str, Index] = {}
_auto: Dict[str, Dict] = {}
_lock = threading.Lock()


def topics() -> Dict:
    return _ing.catalogue()["topics"]


def ingested(topic: str) -> bool:
    try:
        return _ing.index_path(topic).is_file()
    except _ing.Refused:
        return False


def _index(topic: str) -> Optional[Index]:
    with _lock:
        ix = _open.get(topic)
        if ix is None and ingested(topic):
            ix = _open[topic] = Index(_ing.index_path(topic))
        return ix


def search(topic: str, query: str, k: int = 6) -> List[Dict]:
    ix = _index(topic)
    return ix.search(query, k) if ix else []


def auto_state(topic: str) -> Optional[Dict]:
    return _auto.get(topic)


def _start_auto(topic: str) -> None:
    with _lock:
        if topic in _auto:
            return
        st = _auto[topic] = {"state": "running", "error": None}

    def run():
        try:
            _ing.ingest(topic, say=lambda m: None)
            st["state"] = "done"
        except Exception as e:                      # reported by evidence(), never raised into an answer
            st.update(state="failed", error=str(e))

    threading.Thread(target=run, name=f"rage-ingest-{topic}", daemon=True).start()


def _fused(topic: str, query: str, k: int, legs: Optional[List[str]], budget: Optional[float]) -> Dict:
    from rage import fuse                        # every leg asked for (words, meaning, Elasticsearch), words widened
    run = lambda lg: fuse.envelope(query, topic, lg, k, queries=fuse.variants(query, [topic]))  # noqa: E731
    if legs == ["bm25"] or not budget:
        return run(legs)
    box: Dict = {}
    th = threading.Thread(target=lambda: box.setdefault("env", run(legs)), name="rage-evidence", daemon=True)
    th.start()
    th.join(budget)
    if "env" in box:
        return box["env"]
    env = run(["bm25"])                          # the slow legs keep going in the background; words answer now
    env["legs"]["slow"] = {"ok": False, "n": 0, "ms": budget * 1000,
                           "error": f"meaning/Elasticsearch took over {budget:g} s: words alone this time"}
    return env


def evidence(topic: str, query: str, k: int = 6, legs: Optional[List[str]] = None,
             budget: Optional[float] = None) -> Dict:
    """{"hits": [...], "note": str|None}. hits is empty when the topic is not ingested (note says why and what
    to do), or when nothing matched. `legs` limits the legs (["bm25"]: nothing leaves the machine, milliseconds);
    `budget` (seconds) caps the whole search and falls back to words alone past it."""
    if ingested(topic):
        try:
            env = _fused(topic, query, k, legs, budget)
            hits = [{"title": r.get("title") if r.get("title") != (r.get("text") or "").split("\n", 1)[0][:120] else "",
                     "text": r.get("text") or r.get("snippet") or "", "source": r.get("source"), "ref": r.get("ref"),
                     "url": r.get("url"), "ranks": r.get("ranks")} for r in env["results"][:k]]
            failed = [f"{n}: {lg.get('error')}" for n, lg in env["legs"].items() if not lg["ok"] and n != "es"]
            return {"hits": hits, "note": None, "legs": {n: lg["ok"] for n, lg in env["legs"].items()},
                    "legs_failed": failed}
        except Exception as e:
            return {"hits": [], "note": f"the {topic} corpus could not be searched: {e}"}
    if os.environ.get("SAGI_RAGE_AUTO") == "1":
        _start_auto(topic)
        st = _auto[topic]
        if st["state"] == "failed":
            return {"hits": [], "note": f"ingesting the {topic} corpus failed: {st['error']}"}
        return {"hits": [], "note": f"the {topic} corpus is being ingested now; evidence from a later answer"}
    return {"hits": [], "note": f"the {topic} corpus is not ingested (run `python -m rage ingest {topic}`, "
                                f"or set SAGI_RAGE_AUTO=1)"}
