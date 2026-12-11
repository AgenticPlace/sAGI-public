"""python -m rage topics | ingest TOPIC [--record] | embed TOPIC [--limit N] [--first SOURCE] |
   search TOPIC QUERY [-k N] [--legs bm25,dense,es] [--agent] | es-push TOPIC | serve [--port 4036] | status"""
from __future__ import annotations

import argparse
import json
import sys

import rage
from rage import ingest as ing


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m rage", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("topics")
    p = sub.add_parser("ingest")
    p.add_argument("topic")
    p.add_argument("--record", action="store_true",
                   help="also write rage/knowledge/<topic>.json in the repository (public pins and digests only)")
    p = sub.add_parser("embed", help="fill the dense leg's vectors (resumable)")
    p.add_argument("topic")
    p.add_argument("--limit", type=int)
    p.add_argument("--first", help="a source id to embed before the others, e.g. firstaidqa")
    p = sub.add_parser("search")
    p.add_argument("topic", help="a topic, or all")
    p.add_argument("query")
    p.add_argument("-k", type=int, default=6)
    p.add_argument("--legs", default=None, help="comma list of bm25, dense, es (default: all available)")
    p.add_argument("--agent", action="store_true", help="agent mode: route, widen the query, retrieve (no model)")
    p.add_argument("--json", action="store_true", help="print the ragesearch/1 response")
    p = sub.add_parser("es-push", help="bulk-index a topic into Elasticsearch (SAGI_ES_URL)")
    p.add_argument("topic")
    p = sub.add_parser("serve", help="the ragesearch/1 HTTP service on loopback, for the RAGEbar")
    p.add_argument("--port", type=int, default=4036)
    sub.add_parser("status")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "topics":
            cat = ing.catalogue()
            for name, t in cat["topics"].items():
                print(f"{name}: {t['about']}")
                for s in t["sources"]:
                    print(f"  {s['repo']}@{s['revision'][:8]}/{s['path']}  {s['bytes']:,} B  {s['licence']}")
            print("refused: " + ", ".join(f"{r['repo']} ({r['why']})" for r in cat["refused"]))
        elif a.cmd == "ingest":
            ing.ingest(a.topic, write_record=a.record)
        elif a.cmd == "embed":
            from rage import dense
            dense.fill(a.topic, limit=a.limit, first=a.first)
        elif a.cmd == "search":
            from rage import fuse
            legs = a.legs.split(",") if a.legs else None
            env = fuse.agent(a.query, a.topic, legs, a.k) if a.agent else fuse.envelope(a.query, a.topic, legs, a.k)
            if a.json:
                print(json.dumps(env, indent=1, ensure_ascii=False))
                return 0
            for name, lg in env["legs"].items():
                print(f"  leg {name}: " + (f"{lg['n']} in {lg['ms']} ms" if lg["ok"] else f"failed: {lg.get('error')}")
                      + (f" ({lg['note']})" if lg.get("note") else ""))
            if a.agent:
                print("  queries: " + " | ".join(env["agent"]["steps"][1]["queries"]))
            for i, h in enumerate(env["results"], 1):
                ranks = " ".join(f"{k} {v}" for k, v in h["ranks"].items()) if h.get("ranks") else ""
                print(f"[{i}] {h['rrf']}  {ranks}  {h.get('source')}  {h.get('ref')}\n    {(h['title'] + ' — ' + h['snippet'])[:260]}")
        elif a.cmd == "es-push":
            from rage import es
            es.push(a.topic)
        elif a.cmd == "serve":
            from rage import service
            service.serve(a.port)
        elif a.cmd == "status":
            print(f"corpora: {ing.home()}")
            for name in ing.catalogue()["topics"]:
                p = ing.index_path(name)
                rec = p.parent / "knowledge.json"
                if p.is_file() and rec.is_file():
                    r = json.loads(rec.read_text())
                    print(f"  {name}: {r['passages']:,} passages, {p.stat().st_size // 2**20} MiB, "
                          f"passages_sha256 {r['passages_sha256'][:16]}…")
                else:
                    print(f"  {name}: not ingested")
    except ing.Refused as e:
        print(f"REFUSED: {e}")
        return 2
    except (RuntimeError, ValueError, OSError) as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
