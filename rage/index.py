"""A disk-backed BM25 index that scores exactly as ragesearch/1 (rage/ragesearch.py, vendored unchanged).

ragesearch.BM25 holds every passage in memory. A corpus of tens of thousands of passages would cost sAGI
hundreds of megabytes of RAM in every process, so this index keeps the same numbers in SQLite:

    passages(pid, title, text, source, ref, url, len)   pid = 0, 1, 2 ... in ingestion order
    terms(term, df, pids, tfs)                          postings packed as uint32 / uint16 arrays
    meta(key, value)                                    n, total_len, ragesearch version and sha256

and computes the score with ragesearch's own formula, constants and tokeniser, in the same order of operations:
for each passage, a sum over the query terms in query order, starting from 0.0. The tests check that scores and
ranking are equal to ragesearch.BM25 bit for bit, not approximately. Ties keep ingestion order, as Python's
stable sort does in ragesearch.

The title counts twice (ragesearch: f"{title} {title} {text}")."""
from __future__ import annotations

import hashlib
import math
import sqlite3
from array import array
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from rage import ragesearch as rs

RAGESEARCH_SHA256 = "de4f95f7de4ce4c9d16dc1cf289f0e9f47dc4471837188266fde4c9ef1ed08c8"
SCHEMA = "sagi.rage_index/1"


def ragesearch_sha256() -> str:
    return hashlib.sha256(Path(rs.__file__).read_bytes()).hexdigest()


def _doc_tokens(p: Dict) -> List[str]:
    t = p.get("title", "") or ""
    return rs.toks(f"{t} {t} {p.get('text', '')}")


def build(path: Path, passages: Iterable[Dict]) -> Dict[str, int]:
    """Write a new index at `path` (refuses to overwrite). Each passage: {"text", "title"?, "source"?, "ref"?,
    "url"?}. Returns {"n", "terms", "total_len"}. The file is written beside `path` and renamed into place, so a
    half-built index is never read."""
    if ragesearch_sha256() != RAGESEARCH_SHA256:
        raise RuntimeError("rage/ragesearch.py is not the ragesearch/1 reference (sha256 differs)")
    path = Path(path)
    if path.exists():
        raise FileExistsError(path)
    tmp = path.with_name(path.name + ".part")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.executescript("""
        PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE passages(pid INTEGER PRIMARY KEY, title TEXT, text TEXT, source TEXT, ref TEXT, url TEXT,
                              len INTEGER NOT NULL);
        CREATE TABLE terms(term TEXT PRIMARY KEY, df INTEGER NOT NULL, pids BLOB NOT NULL, tfs BLOB NOT NULL)
                           WITHOUT ROWID;
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);""")
    post: Dict[str, tuple] = {}
    n = total = 0
    rows = []
    for p in passages:
        tf: Dict[str, int] = {}
        for w in _doc_tokens(p):
            tf[w] = tf.get(w, 0) + 1
        ln = sum(tf.values())
        for w, f in tf.items():
            e = post.get(w)
            if e is None:
                e = post[w] = (array("I"), array("H"))
            e[0].append(n)
            e[1].append(min(f, 65535))
        rows.append((n, p.get("title") or "", p.get("text") or "", p.get("source") or "", p.get("ref") or "",
                     p.get("url") or "", ln))
        n += 1
        total += ln
        if len(rows) >= 5000:
            db.executemany("INSERT INTO passages VALUES (?,?,?,?,?,?,?)", rows)
            rows = []
    if rows:
        db.executemany("INSERT INTO passages VALUES (?,?,?,?,?,?,?)", rows)
    db.executemany("INSERT INTO terms VALUES (?,?,?,?)",
                   ((w, len(e[0]), e[0].tobytes(), e[1].tobytes()) for w, e in sorted(post.items())))
    meta = {"schema": SCHEMA, "n": n, "total_len": total, "ragesearch_version": rs.VERSION,
            "ragesearch_sha256": RAGESEARCH_SHA256, "byteorder": __import__("sys").byteorder}
    db.executemany("INSERT INTO meta VALUES (?,?)", ((k, str(v)) for k, v in meta.items()))
    db.commit()
    db.close()
    tmp.rename(path)
    return {"n": n, "terms": len(post), "total_len": total}


class Index:
    """Read-only access to an index built by `build`."""

    def __init__(self, path: Path):
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        self.db = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, check_same_thread=False)
        self.meta = dict(self.db.execute("SELECT key, value FROM meta"))
        if self.meta.get("schema") != SCHEMA:
            raise ValueError(f"{self.path} is not a {SCHEMA} index")
        if self.meta.get("byteorder") != __import__("sys").byteorder:
            raise ValueError(f"{self.path} was built on a machine of another byte order: rebuild it")
        self.n = int(self.meta["n"])
        self.avg = (int(self.meta["total_len"]) / self.n) if self.n else 1.0

    def close(self) -> None:
        self.db.close()

    def scores(self, q: str) -> List[tuple]:
        """[(pid, score)] of every passage holding at least one query term, best first: ragesearch.BM25.scores."""
        words = rs.query_terms(q)
        if not words or not self.n:
            return []
        acc: Dict[int, float] = {}
        lens: Dict[int, int] = {}
        for w in words:                                   # query order, as ragesearch sums them
            row = self.db.execute("SELECT df, pids, tfs FROM terms WHERE term = ?", (w,)).fetchone()
            if not row:
                continue
            df = row[0]
            pids, tfs = array("I"), array("H")
            pids.frombytes(row[1])
            tfs.frombytes(row[2])
            idf = math.log(1 + (self.n - df + 0.5) / (df + 0.5))
            missing = [i for i in pids if i not in lens]
            for k in range(0, len(missing), 900):
                part = missing[k:k + 900]
                lens.update(self.db.execute(
                    f"SELECT pid, len FROM passages WHERE pid IN ({','.join('?' * len(part))})", part))
            for i, f in zip(pids, tfs):
                acc[i] = acc.get(i, 0.0) + idf * f * (rs.K1 + 1) / (f + rs.K1 * (1 - rs.B + rs.B * lens[i] / self.avg))
        out = [(i, s) for i, s in acc.items() if s > 0]
        out.sort(key=lambda x: (-x[1], x[0]))
        return out

    def passage(self, pid: int) -> Optional[Dict]:
        r = self.db.execute("SELECT pid, title, text, source, ref, url FROM passages WHERE pid = ?",
                            (pid,)).fetchone()
        return dict(zip(("pid", "title", "text", "source", "ref", "url"), r)) if r else None

    def search(self, q: str, k: int = 6) -> List[Dict]:
        return [dict(self.passage(i), score=round(s, 4)) for i, s in self.scores(q)[:k]]
