"""Ingest a topic: fetch each pinned source, verify it, parse it into passages, build the BM25 index, and write
the topic's knowledge record (sagi.rage_knowledge/1).

    information  the pinned files, as published (sources.json)
    knowledge    the verified, indexed corpus, and its record: which bytes, which licence, how many passages,
                 a digest of the passages, the search standard that ranks them. A persona that draws on a
                 topic binds the record as its THOT facet x-sagi.knowledge, so its manifest says what it knows.

Everything is local: files and index go to ~/.local/share/sagi/rage/<topic>/ (SAGI_RAGE_DIR), never into the
repository. Downloads are public Hugging Face files at a fixed revision; nothing is uploaded. A source that is
already on disk with the right sha256 is not fetched again. RAGE_SOURCE_DIR=<dir> takes files from a local
folder instead of the network (named <id>.<basename of path>), still checked against the pins."""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import shutil
import urllib.request
from pathlib import Path
from typing import Callable, Dict, Iterator, List, Optional

from rage import index as ix
from rage import ragesearch as rs

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
SOURCES = ROOT / "sources.json"
KNOWLEDGE_DIR = ROOT / "knowledge"
KNOWLEDGE_SCHEMA = "sagi.rage_knowledge/1"
MARGIN = 400 * 1024 * 1024          # keep this much disk free after an ingest
INDEX_FACTOR = 8                    # an index takes up to ~8x the compressed download (measured: health 6.4x)
UA = {"User-Agent": "sagi-rage (+https://github.com/AgenticPlace/sAGI-public)"}


class Refused(Exception):
    pass


def catalogue(path: Path = SOURCES) -> Dict:
    doc = json.loads(Path(path).read_text())
    if doc.get("schema") != "sagi.rage_sources/1":
        raise Refused(f"{path}: not a sagi.rage_sources/1 catalogue")
    for name, t in doc["topics"].items():
        for s in t["sources"]:
            for k in ("id", "repo", "revision", "path", "bytes", "sha256", "format", "licence"):
                if k not in s:
                    raise Refused(f"{name}/{s.get('id')}: missing {k}")
            if len(s["revision"]) != 40 or len(s["sha256"]) != 64:
                raise Refused(f"{name}/{s['id']}: revision and sha256 must be full hashes")
            if s["format"] not in PARSERS:
                raise Refused(f"{name}/{s['id']}: unknown format {s['format']}")
    return doc


def home() -> Path:
    d = os.environ.get("SAGI_RAGE_DIR")
    p = Path(d).expanduser() if d else Path.home() / ".local" / "share" / "sagi" / "rage"
    p = p.resolve()
    if p == REPO or REPO in p.parents:
        raise Refused(f"{p} is inside the sAGI repository: corpora are kept outside it")
    return p


def topic_dir(topic: str) -> Path:
    return home() / topic


def index_path(topic: str) -> Path:
    return topic_dir(topic) / "index.sqlite"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _url(s: Dict) -> str:
    kind = "datasets/" if s.get("kind", "dataset") == "dataset" else ""
    return f"https://huggingface.co/{kind}{s['repo']}/resolve/{s['revision']}/{s['path']}"


def _local_name(s: Dict) -> str:
    return f"{s['id']}.{Path(s['path']).name.lstrip('.')}"


def fetch(s: Dict, dest_dir: Path, say: Callable[[str], None] = print) -> Path:
    """The source file, verified against its pin (size and sha256). Refuses on any mismatch."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / _local_name(s)
    if dest.exists() and dest.stat().st_size == s["bytes"] and _sha256(dest) == s["sha256"]:
        return dest
    part = dest.with_name(dest.name + ".part")
    local = os.environ.get("RAGE_SOURCE_DIR")
    if local:
        shutil.copyfile(Path(local).expanduser() / _local_name(s), part)
    else:
        say(f"fetching {s['repo']}@{s['revision'][:8]}/{s['path']} ({s['bytes']:,} bytes)")
        req = urllib.request.Request(_url(s), headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
            got = 0
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                got += len(b)
                if got > s["bytes"]:
                    break
                f.write(b)
    size, digest = part.stat().st_size, _sha256(part)
    if size != s["bytes"] or digest != s["sha256"]:
        part.unlink(missing_ok=True)
        raise Refused(f"{s['id']}: got {size} bytes sha256 {digest[:12]}…, pinned {s['bytes']} {s['sha256'][:12]}…")
    part.rename(dest)
    return dest


# ---- parsers: file -> passages {"text", "title", "source", "ref", "url"} ------------------------------------

def _draiml_evidence(path: Path, s: Dict) -> Iterator[Dict]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        d = json.load(f)
    names = [x.get("repo", "?") for x in d["sources"]]
    for text, si, ref, url in d["passages"]:
        yield {"text": text, "title": "", "source": names[si] if 0 <= si < len(names) else s["id"],
               "ref": ref, "url": url}


def _qa_list(path: Path, s: Dict) -> Iterator[Dict]:
    for i, x in enumerate(json.loads(path.read_text(encoding="utf-8"))):
        q, a = (x.get("question") or "").strip(), (x.get("answer") or "").strip()
        if q and a:
            yield {"text": a, "title": q, "source": s["repo"], "ref": f"{s['id']}:{i}",
                   "url": f"https://huggingface.co/datasets/{s['repo']}"}


def _skill_history(path: Path, s: Dict) -> Iterator[Dict]:
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        x = json.loads(line)
        if x.get("question") and x.get("answer"):
            yield {"text": x["answer"], "title": x["question"], "source": s["repo"],
                   "ref": f"{s['id']}:{x.get('id', '')}", "url": f"https://huggingface.co/datasets/{s['repo']}"}


PARSERS = {"draiml-evidence": _draiml_evidence, "qa-list": _qa_list, "skill-history": _skill_history}


def _cid_from_digest(digest: bytes) -> str:
    import base64
    raw = b"\x01\x55\x12\x20" + digest          # CIDv1, raw codec, sha2-256 multihash
    return "b" + base64.b32encode(raw).decode().lower().rstrip("=")


def ingest(topic: str, *, cat: Optional[Dict] = None, say: Callable[[str], None] = print,
           write_record: bool = False) -> Dict:
    """Fetch, verify, index. Returns the knowledge record. With write_record, also writes it to
    rage/knowledge/<topic>.json (in the repository: it holds only public pins and digests, no corpus text)."""
    cat = cat or catalogue()
    if topic not in cat["topics"]:
        raise Refused(f"unknown topic {topic!r}; topics: {', '.join(cat['topics'])}")
    t = cat["topics"][topic]
    d = topic_dir(topic)
    d.mkdir(parents=True, exist_ok=True)
    need = sum(s["bytes"] for s in t["sources"]) * (1 + INDEX_FACTOR) + MARGIN
    free = shutil.disk_usage(d).free
    if free < need:
        raise Refused(f"not enough disk for {topic}: {free // 2**20} MiB free, {need // 2**20} MiB needed "
                      f"(including a {MARGIN // 2**20} MiB margin)")
    files = [(s, fetch(s, d / "sources", say)) for s in t["sources"]]
    counts: Dict[str, int] = {}
    pdigest = hashlib.sha256()

    def passages():
        for s, f in files:
            n = 0
            for p in PARSERS[s["format"]](f, s):
                n += 1
                pdigest.update(json.dumps([p["title"], p["text"], p["ref"]], ensure_ascii=False).encode() + b"\n")
                yield p
            counts[s["id"]] = n

    target = index_path(topic)
    fresh = target.with_name("index.new.sqlite")
    fresh.unlink(missing_ok=True)
    say(f"indexing {topic} …")
    stats = ix.build(fresh, passages())
    fresh.replace(target)
    rec = {
        "schema": KNOWLEDGE_SCHEMA,
        "$comment": "DERIVED OUTPUT of `python -m rage ingest`: regenerable, never hand-edited.",
        "topic": topic, "about": t["about"], "for_personas": t.get("for_personas", []),
        "sources": [{"id": s["id"], "repo": s["repo"], "revision": s["revision"], "path": s["path"],
                     "bytes": s["bytes"], "sha256": s["sha256"], "cid": _cid_from_digest(bytes.fromhex(s["sha256"])),
                     "licence": s["licence"], **({"attribution": s["attribution"]} if "attribution" in s else {}),
                     "passages": counts.get(s["id"], 0)} for s in t["sources"]],
        "passages": stats["n"], "terms": stats["terms"],
        "passages_sha256": pdigest.hexdigest(),
        "passages_rule": "sha256 over, per passage in ingestion order, json.dumps([title, text, ref], ensure_ascii=False) + '\\n'",
        "search": {"standard": "ragesearch/1", "version": rs.VERSION, "sha256": ix.RAGESEARCH_SHA256,
                   "leg": "bm25", "k1": rs.K1, "b": rs.B, "fusion": {"method": "rrf", "k": rs.RRF_K}},
    }
    (d / "knowledge.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n")
    if write_record:
        KNOWLEDGE_DIR.mkdir(exist_ok=True)
        (KNOWLEDGE_DIR / f"{topic}.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n")
    say(f"{topic}: {stats['n']:,} passages, {stats['terms']:,} terms → {target}")
    return rec
