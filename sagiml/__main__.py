"""python -m sagiml list | status [--hash] | choose [ROLE] | fetch ID [--source hf|browseml|convert] |
                   serve ID [--listen HOST:PORT] [--upstream HOST:PORT] [--ctx N] [--dry-run] |
                   running | stop [--listen HOST:PORT]"""
from __future__ import annotations

import argparse
import json
import sys

import sagiml as s


def _bar(done: int, total: int) -> None:
    if total:
        sys.stderr.write(f"\r  {done / 1e6:8.1f} / {total / 1e6:.1f} MB")
        sys.stderr.flush()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m sagiml", description="sAGIML: verified local models for sAGI")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="the catalogue")
    st = sub.add_parser("status", help="present / pinned / fits, per model")
    st.add_argument("--hash", action="store_true", help="also verify sha256 of present files (slow the first time)")
    ch = sub.add_parser("choose", help="the model sAGI uses for a role on this machine")
    ch.add_argument("role", nargs="?", default="chat")
    f = sub.add_parser("fetch", help="make a model present, verified and pinned")
    f.add_argument("id")
    f.add_argument("--source", choices=["hf", "browseml", "convert"])
    sv = sub.add_parser("serve", help="start bankml serve behind the pin")
    sv.add_argument("id")
    sv.add_argument("--listen", default="127.0.0.1:18093")
    sv.add_argument("--ctx", type=int, default=4096)
    sv.add_argument("--upstream", help="the engine address behind the gateway (default: 18092 for :18093, else port+100)")
    sv.add_argument("--dry-run", action="store_true", help="print the command only")
    sp = sub.add_parser("stop", help="stop the servers sAGIML started (all, or --listen HOST:PORT)")
    sp.add_argument("--listen")
    sub.add_parser("running", help="the servers sAGIML started")
    a = ap.parse_args(argv)

    if a.cmd == "list":
        for m in s.models():
            tag = " (optional)" if m.get("optional") else ""
            print(f"{m['id']:20} {'/'.join(m['roles']):6} {m['bytes'] / 1e9:6.2f} GB  {m['engine']:12} "
                  f"{', '.join(x['kind'] for x in m['sources']):14} {m['title']}{tag}")
        return 0
    if a.cmd == "status":
        print(json.dumps(s.status(hash_files=a.hash), indent=1))
        return 0
    if a.cmd == "choose":
        try:
            m = s.choose(a.role)
        except LookupError as e:
            print(f"REFUSED: {e}")
            return 2
        print(m["id"])
        return 0
    if a.cmd == "fetch":
        r = s.fetch(a.id, source=a.source, progress=_bar)
        sys.stderr.write("\n")
        print(json.dumps(r, indent=1))
        return 0 if r["ok"] else 1
    if a.cmd == "serve":
        if a.dry_run:
            print(" ".join(s.serve_command(a.id, a.listen, a.ctx, upstream=a.upstream)))
            return 0
        r = s.serve(a.id, a.listen, a.ctx, upstream=a.upstream)
        print(json.dumps(r, indent=1))
        return 0 if r["ok"] else 1
    if a.cmd == "stop":
        print(json.dumps(s.stop(a.listen)))
        return 0
    if a.cmd == "running":
        print(json.dumps(s.running(), indent=1))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
