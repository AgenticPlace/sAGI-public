"""RAGE search over sAGI's corpora: several legs at once, fused by rank (ragesearch/1), and an agent mode.

Legs, each timed and reported, never failing the search:
    bm25    ragesearch/1's BM25 over the disk index (rage/index.py), equal to the reference bit for bit
    dense   meaning: cosine over the topic's embedded passages (rage/dense.py), with its coverage noted
    es      Elasticsearch's BM25 over the topic's index (rage/es.py), when SAGI_ES_URL is set

`envelope(q, corpus, legs, k)` returns the standard response (RAGESEARCH.md §3), so the RAGEbar reads sAGI the
way it reads mindX's service. A corpus is a topic (health, lineage) or "all".

**Agent mode** (`mode=agent`, `agent(q, ...)`): retrieval first, generation second, every step in the answer.
  1. route: which topics hold the query's words (BM25 hit mass), unless the corpus is named;
  2. widen: variants of the query from the index's own vocabulary (burned → burn, burns), so the words leg finds
     what the person meant, not only what they typed;
  3. retrieve: every leg on every variant, all fused by rank;
  4. answer: when a model is given (`generate`), it answers from the top passages and cites them as [n]; the
     passages are returned either way. Without a model the agent stops at step 3 and says so."""
from __future__ import annotations

import time
from typing import Callable, Dict, List, Optional

from rage import dense, es
from rage import ingest as ing
from rage import ragesearch as rs
from rage.index import Index

LEGS = ("bm25", "dense", "es")
_ix: Dict[str, Index] = {}


def _index(topic: str) -> Optional[Index]:
    if topic not in _ix:
        p = ing.index_path(topic)
        if not p.is_file():
            return None
        _ix[topic] = Index(p)
    return _ix[topic]


def topics_ingested() -> List[str]:
    try:
        return [t for t in ing.catalogue()["topics"] if ing.index_path(t).is_file()]
    except ing.Refused:
        return []


def health() -> Dict:
    """What the service says about itself (the RAGEbar's diagnostics read this)."""
    docs, passages, dense_n = {}, {}, {}
    for t in topics_ingested():
        ix = _index(t)
        docs[t] = passages[t] = ix.n
        st = dense.open_store(t)
        dense_n[t] = st.count() if st else 0
    return {"service": "ragesearch", "standard": "ragesearch/1", "version": rs.VERSION, "engine": "sAGI rage",
            "documents": docs, "passages": passages, "dense_passages": dense_n, "model": dense.model(),
            "legs": [l for l in LEGS if l != "es" or es.configured()], "modes": ["search", "agent"],
            "elasticsearch": es.configured()}


def _item(topic: str, ix: Index, pid: int) -> Dict:
    p = ix.passage(pid)
    text = p["text"] or ""
    url = p["url"] if (p["url"] or "").lower().startswith(("https://", "http://")) else None   # never javascript:
    return {"title": p["title"] or (text.split("\n", 1)[0][:120]), "url": url,
            "snippet": text[:300], "text": text[:1000], "corpus": topic, "kind": "passage", "source": p["source"],
            "ref": p["ref"]}


def _run_legs(topic: str, queries: List[str], want: List[str], k: int):
    """Every wanted leg over every query; returns ({leg: Leg}, items). Ids are 'topic:pid'."""
    ix = _index(topic)
    legs, items = {}, {}
    if ix is None:
        return legs, items
    for name in want:
        lg = rs.Leg(name, {"bm25": "BM25 k1=1.2 b=0.75 (ragesearch/1, disk index)",
                           "dense": f"cosine over {dense.model()} vectors",
                           "es": "Elasticsearch BM25 (title^2, text)"}.get(name, name))
        try:
            ranked: List[List[int]] = []
            note = None
            if name == "bm25":
                ranked = [[pid for pid, _ in ix.scores(q)[:k]] for q in queries]
            elif name == "dense":
                st = dense.open_store(topic)
                if st is None:
                    raise RuntimeError(f"no passages embedded yet: python -m rage embed {topic}")
                dense.check_build(st)
                ranked = [[pid for pid, _ in st.search(dense.query_vector(q), k)] for q in queries]
                c = st.count()
                if c < ix.n:
                    note = f"covers {c:,} of {ix.n:,} passages so far"
            elif name == "es":
                if not es.configured():
                    raise RuntimeError("SAGI_ES_URL is not set")
                ranked = [[pid for pid, _ in es.search(topic, q, k)] for q in queries]
            # several queries within one leg: fused by rank too, so the leg is still one ranking
            fused = rs.rrf({str(i): r for i, r in enumerate(ranked)}) if len(ranked) > 1 else \
                [{"id": pid} for pid in (ranked[0] if ranked else [])]
            ids = [f"{topic}:{e['id']}" for e in fused][:k]
            for i in ids:
                if i not in items:
                    items[i] = _item(topic, ix, int(i.split(":", 1)[1]))
            legs[name] = lg.done(ids, note)
        except Exception as e:                  # a leg that fails drops out of the fusion and says why
            legs[name] = lg.fail(e)
    return legs, items


def envelope(q: str, corpus: str = "all", legs: Optional[List[str]] = None, k: int = 10,
             queries: Optional[List[str]] = None) -> Dict:
    want = [l for l in (legs or ["bm25", "dense"] + (["es"] if es.configured() else [])) if l in LEGS]
    tops = topics_ingested() if corpus in ("all", "", None) else [corpus]
    merged: Dict[str, rs.Leg] = {}
    items: Dict[str, Dict] = {}
    for t in tops:
        lg, it = _run_legs(t, queries or [q], want, max(k, 30))
        items.update(it)
        for name, leg in lg.items():          # one leg per name across topics: rankings interleaved by rank
            m = merged.get(name)
            if m is None:
                merged[name] = leg
            elif leg.ok:
                if m.ok:
                    m.ids = [e["id"] for e in rs.rrf({"a": m.ids, "b": leg.ids})]
                    m.note = "; ".join(x for x in (m.note, leg.note) if x) or None
                else:
                    merged[name] = leg
    env = rs.envelope(q, list(merged.values()), items, {"name": corpus or "all", "topics": tops}, k)
    if not tops:
        env["note"] = "no corpus is ingested: python -m rage ingest health"
    return env


def variants(q: str, topic_list: List[str], cap: int = 3) -> List[str]:
    """Other forms of the query's words that the corpus actually uses (from the index's own term list):
    burned → burn, burns; no stemming library, nothing invented."""
    terms = rs.query_terms(q)
    alts: Dict[str, List[str]] = {}
    for w in terms:
        stem = w
        for suf in ("ing", "ed", "es", "s", "ly"):
            if len(w) > len(suf) + 3 and w.endswith(suf):
                stem = w[: -len(suf)]
                break
        cands = [c for c in {stem, stem + "s", stem + "ed", stem + "ing", stem + "e", stem[:-1] if stem.endswith("e") else stem}
                 if c != w and len(c) > 2]
        found = []
        for t in topic_list:
            ix = _index(t)
            if ix is None:
                continue
            for c in sorted(cands):
                if c not in found and ix.db.execute("SELECT 1 FROM terms WHERE term = ?", (c,)).fetchone():
                    found.append(c)
        if found:
            alts[w] = found[:2]
    out = [q]
    if alts:
        out.append(" ".join(alts.get(w, [w])[0] for w in terms))
        out.append(" ".join([w for w in terms] + [a for v in alts.values() for a in v]))
    return list(dict.fromkeys(out))[:cap]


def route(q: str) -> List[str]:
    """The ingested topics that hold the query's words, most first (all of them when none do)."""
    mass = []
    for t in topics_ingested():
        sc = _index(t).scores(q)[:20]
        mass.append((sum(s for _, s in sc), t))
    hit = [t for m, t in sorted(mass, reverse=True) if m > 0]
    return hit or [t for _, t in mass]


def agent(q: str, corpus: str = "all", legs: Optional[List[str]] = None, k: int = 6,
          generate: Optional[Callable[[str, str], str]] = None) -> Dict:
    """RAGE search, agent mode. `generate(system, user)` returns a model's answer; None stops after retrieval."""
    steps = []
    t0 = time.monotonic()
    tops = route(q) if corpus in ("all", "", None) else [corpus]
    steps.append({"step": "route", "topics": tops, "ms": round((time.monotonic() - t0) * 1000, 1)})
    vs = variants(q, tops)
    steps.append({"step": "widen", "queries": vs})
    envs = [envelope(q, t, legs, max(k, 10), queries=vs) for t in tops[:2]]
    env = envs[0]
    if len(envs) > 1:                          # two topics: their fused lists fused again, by rank
        items = {r["id"]: r for e in envs for r in e["results"]}
        order = rs.rrf({f"t{i}": [r["id"] for r in e["results"]] for i, e in enumerate(envs)})
        env = dict(env, results=[dict(items[e["id"]], rrf=e["rrf"]) for e in order][:max(k, 10)],
                   legs={f"{t}:{n}": v for t, e in zip(tops, envs) for n, v in e["legs"].items()})
    steps.append({"step": "retrieve", "legs": {n: {"ok": v["ok"], "n": v["n"]} for n, v in env["legs"].items()},
                  "results": len(env["results"])})
    top = env["results"][:k]
    answer = None
    if generate and top:
        notes = "\n".join(f"[{i}] {r['title']}: {r['snippet']}" for i, r in enumerate(top, 1))
        system = ("Answer from the numbered passages below. Cite each passage you use as [n]. If they do not answer "
                  "the question, say so plainly and do not invent facts.\n" + notes)
        try:
            answer = generate(system, q)
            steps.append({"step": "answer", "ok": True})
        except Exception as e:
            steps.append({"step": "answer", "ok": False, "error": str(e)[:200]})
    elif not generate:
        steps.append({"step": "answer", "ok": False, "error": "no model: retrieval only"})
    env = dict(env, mode="agent", agent={"steps": steps, "answer": answer,
                                         "citations": [{"n": i, "id": r["id"], "title": r["title"], "url": r.get("url"),
                                                        "source": r.get("source"), "ref": r.get("ref")}
                                                       for i, r in enumerate(top, 1)]})
    return env
