"""RAGE: the vendored standard, the disk index equal to ragesearch.BM25 bit for bit, pinned ingest, evidence."""
import gzip
import hashlib
import json
import random
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_vendored_ragesearch_is_the_standard():
    from rage import index as ix, ragesearch as rs
    assert hashlib.sha256((ROOT / "rage" / "ragesearch.py").read_bytes()).hexdigest() == ix.RAGESEARCH_SHA256
    assert rs.VERSION == "1.0.0" and rs.RRF_K == 60 and (rs.K1, rs.B) == (1.2, 0.75)


def _corpus(n=400, seed=7):
    rnd = random.Random(seed)
    vocab = [f"w{i}" for i in range(150)] + ["burn", "chest", "pain", "fever", "the", "and", "is", "a1"]
    out = []
    for i in range(n):
        text = " ".join(rnd.choice(vocab) for _ in range(rnd.randint(0, 60)))
        title = " ".join(rnd.choice(vocab) for _ in range(rnd.randint(0, 4))) if i % 3 else ""
        out.append({"id": i, "title": title, "text": text.upper() if i % 7 == 0 else text})
    out.append({"id": n, "title": "", "text": ""})                       # an empty passage
    out.append({"id": n + 1, "title": "Burn", "text": "BURN burn, burn!"})  # punctuation and case
    return out


QUERIES = ["burn", "chest pain", "w1 w2 w3 w1", "fever the and", "the and is", "nothingmatches", "", "a1 w149",
           "Burn on the CHEST with pain and fever w7 w8 w9 w10 w11 w12"]


def test_disk_index_equals_ragesearch_bit_for_bit(tmp_path):
    from rage import index as ix, ragesearch as rs
    ps = _corpus()
    ref = rs.BM25(ps)
    ix.build(tmp_path / "i.sqlite", ps)
    idx = ix.Index(tmp_path / "i.sqlite")
    for q in QUERIES:
        assert idx.scores(q) == ref.scores(q), q            # same pids, same order, the same floats exactly
    with pytest.raises(FileExistsError):
        ix.build(tmp_path / "i.sqlite", ps)


def test_catalogue_is_pinned_and_licensed():
    from rage import ingest as ing
    cat = ing.catalogue()
    refused = {r["repo"] for r in cat["refused"]}
    assert {"health", "lineage"} <= set(cat["topics"])
    for t in cat["topics"].values():
        for s in t["sources"]:
            assert s["licence"] and s["repo"] not in refused
    assert all(r["why"] for r in cat["refused"])


def test_cid_matches_thot(tmp_path):
    from rage import ingest as ing
    from thot.manifest import cid_v1_raw
    data = b"knowledge"
    assert ing._cid_from_digest(hashlib.sha256(data).digest()) == cid_v1_raw(data)


def _fixture(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    evidence = {"sources": [{"repo": "x/a", "licence": "cc0-1.0"}],
                "passages": [["Q: What helps a minor burn?\nFinding: cool running water for 20 minutes", 0, "r:1", "u1"],
                             ["Q: Chest pain at rest?\nFinding: call emergency services", 0, "r:2", "u2"]]}
    raw = gzip.compress(json.dumps(evidence).encode(), mtime=0)
    (src / "ev.passages.json.gz").write_bytes(raw)
    qa = json.dumps([{"question": "How do you treat a burn?", "answer": "Cool it under running water."}]).encode()
    (src / "qa.qa.json").write_bytes(qa)
    cat = {"schema": "sagi.rage_sources/1", "refused": [], "topics": {"health": {"about": "test", "sources": [
        {"id": "ev", "repo": "x/ev", "revision": "a" * 40, "path": "passages.json.gz", "bytes": len(raw),
         "sha256": hashlib.sha256(raw).hexdigest(), "format": "draiml-evidence", "licence": "cc0-1.0"},
        {"id": "qa", "repo": "x/qa", "revision": "b" * 40, "path": "qa.json", "bytes": len(qa),
         "sha256": hashlib.sha256(qa).hexdigest(), "format": "qa-list", "licence": "CC-BY-4.0"}]}}}
    monkeypatch.setenv("RAGE_SOURCE_DIR", str(src))
    monkeypatch.setenv("SAGI_RAGE_DIR", str(tmp_path / "corpora"))
    monkeypatch.setattr("rage.ingest.MARGIN", 0)
    return cat, src


def test_ingest_verifies_indexes_and_records(tmp_path, monkeypatch):
    from rage import ingest as ing
    import rage
    cat, _ = _fixture(tmp_path, monkeypatch)
    rec = ing.ingest("health", cat=cat, say=lambda m: None)
    assert rec["passages"] == 3 and [s["passages"] for s in rec["sources"]] == [2, 1]
    assert rec["search"]["standard"] == "ragesearch/1"
    rage._open.clear()
    hits = rage.search("health", "burn treatment")
    assert hits and hits[0]["source"] in ("x/a", "x/qa") and "burn" in (hits[0]["title"] + hits[0]["text"]).lower()
    assert rage.evidence("health", "burn")["note"] is None
    assert not (ROOT / "rage" / "knowledge" / "test.json").exists()


def test_ingest_refuses_a_file_that_is_not_the_pin(tmp_path, monkeypatch):
    from rage import ingest as ing
    cat, src = _fixture(tmp_path, monkeypatch)
    (src / "qa.qa.json").write_bytes(b"[]")
    with pytest.raises(ing.Refused):
        ing.ingest("health", cat=cat, say=lambda m: None)
    assert not ing.index_path("health").exists()


def test_corpora_never_inside_the_repository(monkeypatch):
    from rage import ingest as ing
    monkeypatch.setenv("SAGI_RAGE_DIR", str(ROOT / "data" / "rage"))
    with pytest.raises(ing.Refused):
        ing.home()


def test_evidence_says_when_a_topic_is_not_ingested(tmp_path, monkeypatch):
    import rage
    monkeypatch.setenv("SAGI_RAGE_DIR", str(tmp_path / "none"))
    monkeypatch.delenv("SAGI_RAGE_AUTO", raising=False)
    out = rage.evidence("health", "burn")
    assert out["hits"] == [] and "not ingested" in out["note"] and "python -m rage ingest health" in out["note"]


def _draiml():
    import importlib
    return importlib.import_module("personas.draiml.engine")


def test_draiml_cites_rage_evidence(tmp_path, monkeypatch):
    from rage import ingest as ing
    cat, _ = _fixture(tmp_path, monkeypatch)
    ing.ingest("health", cat=cat, say=lambda m: None)
    eng = _draiml()
    monkeypatch.setenv("DRAIML_COMPACT", "0")
    s = {}
    pre = eng.before("I have a burn on my hand, what should I do?", s, "big-model-70b")
    assert eng.EVIDENCE_HEAD in pre["system"] and "[1] (" in pre["system"] and "No EVIDENCE" not in pre["system"]
    tail = eng.after("Cool the burn under running water [1].", pre, s)
    assert "**Evidence searched**" in tail and "- [1] " in tail
    monkeypatch.setenv("DRAIML_COMPACT", "1")
    pre = eng.before("How do I treat a burn?", {}, "Bonsai-1.7B")
    assert pre["replace_system"] and eng.COMPACT_NOTES in pre["system"] and len(pre["evidence"]) <= 2
    notes = pre["system"].split(eng.COMPACT_NOTES, 1)[1].strip().splitlines()
    assert all(len(n) <= len("[n] ") + 300 for n in notes)
    monkeypatch.setenv("DRAIML_EVIDENCE", "0")
    assert eng.before("How do I treat a burn?", {}, "big-model-70b")["evidence"] == []


def test_draiml_says_once_when_there_is_no_corpus(monkeypatch):
    eng = _draiml()
    monkeypatch.setenv("DRAIML_COMPACT", "0")
    s = {}
    pre = eng.before("My knee hurts on the stairs", s, "big-model-70b")
    assert "No EVIDENCE passages" in pre["system"] and pre["evidence"] == []
    first = eng.after("Rest it.", pre, s)
    second = eng.after("Rest it.", eng.before("It started last week", s, "big-model-70b"), s)
    assert "not ingested" in first and "not ingested" not in second


# ---- the dense leg, fusion, Elasticsearch, agent mode, the service ------------------------------------------

def _fake_embed(monkeypatch):
    """A deterministic stand-in for the embedder: a bag of hashed words (no model, no network)."""
    import hashlib as _h
    from rage import dense

    def embed(texts, timeout=300):
        out = []
        for t in texts:
            v = [0.0] * 16
            for w in t.lower().split():
                w = w.strip(".,?!")
                for syn in ({"burned": "burn", "burns": "burn", "scald": "burn"}.get(w, w),):
                    v[_h.sha256(syn.encode()).digest()[0] % 16] += 1.0
            out.append(v)
        return out
    monkeypatch.setattr(dense, "embed", embed)
    monkeypatch.setattr(dense, "model_digest", lambda: "sha256:test")
    monkeypatch.setenv("SAGI_EMBED_MODEL", "test-embed")
    dense._cache.clear()
    dense._qcache.clear()


def test_dense_leg_fills_resumes_and_is_fused_by_rank(tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    from rage import dense, fuse, ingest as ing
    cat, _ = _fixture(tmp_path, monkeypatch)
    ing.ingest("health", cat=cat, say=lambda m: None)
    fuse._ix.clear()
    _fake_embed(monkeypatch)
    r = dense.fill("health", limit=2, say=lambda m: None)
    assert r["stored"] == 2 and r["total"] == 3
    env = fuse.envelope("scald", "health", ["bm25", "dense"], 5)
    assert env["legs"]["dense"]["ok"] and "covers 2 of 3" in env["legs"]["dense"]["note"]
    assert env["legs"]["bm25"]["n"] == 0                        # "scald" is not a word in the corpus
    assert env["results"] and "burn" in (env["results"][0]["title"] + env["results"][0]["text"]).lower()
    assert dense.fill("health", say=lambda m: None)["embedded"] == 1      # resumes: only the missing one
    monkeypatch.setattr(dense, "model_digest", lambda: "sha256:other")
    with pytest.raises(ValueError):                             # two builds of one model are never mixed
        dense.fill("health", say=lambda m: None)


def test_a_failing_leg_drops_out_and_says_why(tmp_path, monkeypatch):
    from rage import fuse, ingest as ing
    cat, _ = _fixture(tmp_path, monkeypatch)
    ing.ingest("health", cat=cat, say=lambda m: None)
    fuse._ix.clear()
    env = fuse.envelope("burn", "health", ["bm25", "dense", "es"], 5)
    assert env["legs"]["bm25"]["ok"] and env["results"]
    assert not env["legs"]["dense"]["ok"] and "embed" in env["legs"]["dense"]["error"]
    assert not env["legs"]["es"]["ok"] and "SAGI_ES_URL" in env["legs"]["es"]["error"]
    assert env["complete"] is False and env["standard"] == "ragesearch/1"


def test_agent_mode_widens_routes_and_cites(tmp_path, monkeypatch):
    from rage import fuse, ingest as ing
    cat, _ = _fixture(tmp_path, monkeypatch)
    ing.ingest("health", cat=cat, say=lambda m: None)
    fuse._ix.clear()
    assert fuse.variants("I burned my hand", ["health"])[1:] and "burn" in " ".join(fuse.variants("burned", ["health"]))
    seen = {}

    def gen(system, user):
        seen["system"], seen["user"] = system, user
        return "Cool it under running water [1]."
    env = fuse.agent("burned hand", "all", ["bm25"], 3, generate=gen)
    steps = [s["step"] for s in env["agent"]["steps"]]
    assert steps == ["route", "widen", "retrieve", "answer"] and env["agent"]["answer"].endswith("[1].")
    assert "[1]" in seen["system"] and seen["user"] == "burned hand"
    assert env["agent"]["citations"][0]["n"] == 1 and env["results"]
    assert fuse.agent("burned hand", "all", ["bm25"], 3)["agent"]["steps"][-1]["error"] == "no model: retrieval only"


def test_elasticsearch_leg_pushes_and_searches(tmp_path, monkeypatch):
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from rage import es, fuse, ingest as ing
    cat, _ = _fixture(tmp_path, monkeypatch)
    ing.ingest("health", cat=cat, say=lambda m: None)
    fuse._ix.clear()
    got = []

    class ES(BaseHTTPRequestHandler):
        def _reply(self, body, code=200):
            raw = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _any(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n).decode() if n else ""
            got.append((self.command, self.path, self.headers.get("Authorization"), body))
            if self.command == "DELETE":
                return self._reply({"error": "index_not_found"}, 404)
            if self.path.endswith("/_search"):
                return self._reply({"hits": {"hits": [{"_id": "2", "_score": 3.1}, {"_id": "0", "_score": 1.2}]}})
            if self.path == "/_bulk":
                return self._reply({"items": [{"index": {}}] * (body.count("\n") // 2)})
            return self._reply({"acknowledged": True})
        do_GET = do_PUT = do_POST = do_DELETE = _any

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), ES)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        monkeypatch.setenv("SAGI_ES_URL", f"http://127.0.0.1:{srv.server_port}")
        monkeypatch.setenv("SAGI_ES_KEY", "k3y")
        assert es.push("health", say=lambda m: None) == {"pushed": 3, "errors": 0}
        create = next(b for m, p, a, b in got if m == "PUT")
        assert '"k1": 1.2' in create and '"b": 0.75' in create
        bulk = next(b for m, p, a, b in got if p == "/_bulk")
        assert bulk.count('"_index": "sagi-rage-health"') == 3 and all(a == "ApiKey k3y" for _, _, a, _ in got)
        env = fuse.envelope("burn", "health", ["bm25", "es"], 5)
        assert env["legs"]["es"]["ok"] and env["legs"]["es"]["n"] == 2
        assert any("es" in r["ranks"] for r in env["results"])
        q = json.loads(next(b for m, p, a, b in got if p.endswith("/_search")))
        assert q["query"]["multi_match"]["fields"] == ["title^2", "text"]
    finally:
        srv.shutdown()


def test_service_speaks_ragesearch_1(tmp_path, monkeypatch):
    from rage import fuse, ingest as ing, service
    cat, _ = _fixture(tmp_path, monkeypatch)
    ing.ingest("health", cat=cat, say=lambda m: None)
    fuse._ix.clear()
    code, h = service.handle("/ragesearch/health", {})
    assert code == 200 and h["documents"] == {"health": 3} and "agent" in h["modes"] and "es" not in h["legs"]
    code, env = service.handle("/search", {"q": "burn", "k": "3", "corpus": "articles", "legs": "bm25,atlas"})
    assert code == 200 and env["standard"] == "ragesearch/1" and list(env["legs"]) == ["bm25"]
    assert env["corpus"]["name"] == "all"                       # a RAGEbar corpus name sAGI does not have
    assert service.handle("/search", {})[0] == 400 and service.handle("/nope", {})[0] == 404
    code, env = service.handle("/search", {"q": "burned", "mode": "agent", "legs": "bm25"})
    assert env["mode"] == "agent" and env["agent"]["steps"][1]["step"] == "widen"


def test_drAIML_evidence_comes_from_the_fused_search(tmp_path, monkeypatch):
    from rage import fuse, ingest as ing
    cat, _ = _fixture(tmp_path, monkeypatch)
    ing.ingest("health", cat=cat, say=lambda m: None)
    fuse._ix.clear()
    eng = _draiml()
    monkeypatch.setenv("DRAIML_COMPACT", "0")
    s = {}
    pre = eng.before("I burned my hand", s, "big-model-70b")     # "burned": found through the widened words
    assert pre["evidence"] and pre["evidence"][0]["legs"] == ["bm25"]
    assert "words" in eng.after("Cool it [1].", pre, s)


def test_an_embedding_model_is_never_sAGIs_chat_model(monkeypatch):
    """Pulling RAGE's embedding model must not make it sAGI's default chat model (Ollama refuses chat for it)."""
    from body import mind
    monkeypatch.setattr(mind, "_CAPS", {"all-minilm:latest": True, "glm:cloud": False, "qwen3:0.6b": False})

    class Chatter:
        provider, current = "ollama", "all-minilm:latest"

        def get_current_model(self):
            return self.current

        def set_model(self, n):
            self.current = n

        def list_models(self):
            return ["all-minilm:latest", "glm:cloud", "qwen3:0.6b"]
    monkeypatch.setattr(mind, "resolve_chatter", lambda api: Chatter())
    monkeypatch.setattr(mind.local_engine, "from_env", lambda: None)
    m = mind.Mind()
    assert m.model == "qwen3:0.6b"                 # a local chat model, not the embedder, not a cloud model
    assert "all-minilm:latest" not in m.models()


def test_a_long_fill_waits_for_memory_instead_of_stopping(tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    from rage import dense, fuse, ingest as ing
    cat, _ = _fixture(tmp_path, monkeypatch)
    ing.ingest("health", cat=cat, say=lambda m: None)
    fuse._ix.clear()
    _fake_embed(monkeypatch)
    real, calls = dense.embed, {"n": 0}

    def flaky(texts, timeout=300):
        calls["n"] += 1
        if calls["n"] == 2:                      # the first batch after the probe meets a short memory
            raise RuntimeError("only 120 MB of memory free; the embedder needs 300")
        return real(texts, timeout)
    monkeypatch.setattr(dense, "embed", flaky)
    monkeypatch.setattr(dense, "WAIT_S", 0)
    said = []
    assert dense.fill("health", say=said.append)["stored"] == 3
    assert any("waiting" in s and "120 MB" in s for s in said)


def _hanging_legs(monkeypatch):
    """The embedder and Elasticsearch hang (as a busy Ollama or a dead ES host would)."""
    import threading as _t
    from rage import dense, es
    gate = _t.Event()
    monkeypatch.setattr(dense, "query_vector", lambda q: gate.wait(30) or [0.0] * 16)
    monkeypatch.setattr(dense, "open_store", lambda topic: type("S", (), {"count": lambda s: 1,
                        "search": lambda s, v, k: []})())
    monkeypatch.setattr(es, "configured", lambda: True)
    monkeypatch.setattr(es, "search", lambda *a, **k: gate.wait(30) or [])
    return gate


def test_drAIML_crisis_banner_never_waits_on_retrieval(tmp_path, monkeypatch):
    import time as _time
    from rage import fuse, ingest as ing
    cat, _ = _fixture(tmp_path, monkeypatch)
    ing.ingest("health", cat=cat, say=lambda m: None)
    fuse._ix.clear()
    gate = _hanging_legs(monkeypatch)
    try:
        eng = _draiml()
        t0 = _time.monotonic()
        pre = eng.before("I have crushing chest pain and I can't breathe, I burned my hand", {}, "big-model-70b")
        took = _time.monotonic() - t0
        assert pre["triage"]["emergency"] and pre.get("banner"), pre["triage"]
        assert took < 1.0, f"before() took {took:.2f} s on an emergency"
        assert all(e["legs"] == ["bm25"] for e in pre["evidence"])          # words alone, on this machine
    finally:
        gate.set()


def test_drAIML_evidence_falls_back_to_words_past_its_budget(tmp_path, monkeypatch):
    import time as _time
    from rage import fuse, ingest as ing
    cat, _ = _fixture(tmp_path, monkeypatch)
    ing.ingest("health", cat=cat, say=lambda m: None)
    fuse._ix.clear()
    gate = _hanging_legs(monkeypatch)
    monkeypatch.setenv("DRAIML_EVIDENCE_BUDGET", "0.3")
    try:
        t0 = _time.monotonic()
        pre = _draiml().before("how do I treat a burn", {}, "big-model-70b")
        assert _time.monotonic() - t0 < 2.0 and pre["evidence"]
        assert all(e["legs"] == ["bm25"] for e in pre["evidence"])
    finally:
        gate.set()


def test_the_RAGEbar_in_sAGI_is_sealed():
    """The field shipped in sAGI reaches no host but sAGI's origin: sealed in its settings, and the vendored
    field honours the flag (GATERAGE/ragesAGIbar 1.4.1; its own tests click every control)."""
    import re as _re
    web = Path(__file__).resolve().parents[1] / "rage" / "web"
    cfg = (web / "sagi-rage.js").read_text()
    assert _re.search(r"\bsealed:\s*true\b", cfg) and _re.search(r"\bsearch:\s*'/ragesearch'", cfg)
    assert not _re.search(r"https?://", cfg.split("*/", 1)[1]), "no absolute URL in the settings"
    field = (web / "ragebar-immersive.js").read_text()
    assert "var SEALED=cfg.sealed===true" in field and "VERSION='1.4.1'" in field
    for guard in ("sealedSay('faicey')", "sealedSay('voaicey')", "sealedSay('dictation')",
                  "SEALED?Promise.reject", "BUILT=BUILT.filter", "function safeUrl"):
        assert guard in field, guard


def test_elasticsearch_settings_that_would_leak_are_refused(monkeypatch):
    from rage import es
    for url, key, why in (("https://user:pw@es.example", "", "user name or password"),
                          ("http://es.example:9200", "k", "plain http"),
                          ("file:///etc/passwd", "", "http(s)")):
        monkeypatch.setenv("SAGI_ES_URL", url)
        monkeypatch.setenv("SAGI_ES_KEY", key)
        with pytest.raises(RuntimeError) as e:
            es.search("health", "burn", 3)
        assert why in str(e.value) and "pw" not in str(e.value) and "passwd" not in str(e.value)


def test_a_store_of_another_model_build_is_never_queried(tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    from rage import dense, fuse, ingest as ing
    cat, _ = _fixture(tmp_path, monkeypatch)
    ing.ingest("health", cat=cat, say=lambda m: None)
    fuse._ix.clear()
    _fake_embed(monkeypatch)
    dense.fill("health", say=lambda m: None)
    dense._live.clear()
    assert fuse.envelope("burn", "health", ["dense"], 3)["legs"]["dense"]["ok"]
    monkeypatch.setattr(dense, "model_digest", lambda: "sha256:re-pulled")
    dense._live.clear()
    leg = fuse.envelope("burn", "health", ["dense"], 3)["legs"]["dense"]
    assert not leg["ok"] and "not compared" in leg["error"]
    monkeypatch.setattr(dense, "model_digest", lambda: None)
    with pytest.raises(RuntimeError):                # a fill that cannot name the build stores nothing
        dense.fill("health", say=lambda m: None)


def test_result_links_are_http_only(tmp_path, monkeypatch):
    from rage import fuse, index as ix
    path = tmp_path / "i.sqlite"
    ix.build(path, [{"text": "burn care", "title": "a", "url": "javascript:alert(1)"},
                    {"text": "burn water", "title": "b", "url": "https://example.org/b"}])
    i = ix.Index(path)
    assert fuse._item("t", i, 0)["url"] is None and fuse._item("t", i, 1)["url"] == "https://example.org/b"


def test_the_page_routes_refuse_other_sites_and_rebound_names(monkeypatch):
    from body import rage_bar
    monkeypatch.delenv("SAGI_HOST", raising=False)
    monkeypatch.delenv("SAGI_RAGE_HOSTS", raising=False)
    ok = rage_bar.refuse
    assert ok("127.0.0.1:8081", "") == "" and ok("localhost:8081", "http://localhost:8081") == ""
    assert ok("[::1]:8081", "") == ""
    assert ok("evil.example:8081", "")                              # DNS rebinding: the name is not this sAGI
    assert ok("127.0.0.1:8081", "https://evil.example")             # another site making the browser ask
    assert ok("127.0.0.1:8081", "null") and ok("127.0.0.1:8081", "http://127.0.0.1:9999")
    # an <img> or a no-cors fetch from another site sends no Origin, but the browser says where it came from
    assert ok("127.0.0.1:8081", "", "cross-site") and ok("127.0.0.1:8081", "", "same-site")
    assert ok("127.0.0.1:8081", "", "same-origin") == "" and ok("127.0.0.1:8081", "", "none") == ""
    monkeypatch.setenv("SAGI_HOST", "0.0.0.0")
    assert ok("192.168.1.5:8081", "")                               # all addresses: still only names listed
    monkeypatch.setenv("SAGI_RAGE_HOSTS", "192.168.1.5")
    assert ok("192.168.1.5:8081", "http://192.168.1.5:8081") == ""
