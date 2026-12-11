"""python -m thot verify|identify|bind|store|inft-plan — see docs/thot.md.

Exit codes for verify: 0 verified, 1 findings, 2 refused."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from thot import manifest as m

LEDGER = Path(__file__).resolve().parents[1] / "data" / "thot_ledger.jsonl"


def _verify(a) -> int:
    paths = dict(p.split("=", 1) for p in a.path or [])
    r = m.verify(Path(a.file).read_bytes(), root=Path(a.root) if a.root else None,
                 parent_raw=Path(a.parent).read_bytes() if a.parent else None,
                 paths={k: Path(v) for k, v in paths.items()})
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        if r["refused"]:
            print(f"REFUSED: {r['refused']}")
        for x in r["checked"]:
            print(f"  checked      {x}")
        for x in r["not_verified"]:
            print(f"  not verified {x}")
        for x in r["findings"]:
            print(f"  FINDING      {x}")
        if not r["refused"]:
            scope = "structure and identity" + (", facet bytes" if a.root else "") + \
                    (", parent" if any(c.startswith("V6") for c in r["checked"]) else "")
            print(("VERIFIED " if r["ok"] else "NOT VERIFIED ") + r["identity"]["cid"] + f"  (checked: {scope})")
    return 2 if r["refused"] else (0 if r["ok"] else 1)


def _identify(a) -> int:
    raw = Path(a.file).read_bytes()
    print(json.dumps({"manifest": m.identity(m.parse(raw)), "file": m.file_identity(raw)}, indent=2))
    return 0


def _bind(a) -> int:
    """CONFIG (JSON): {"root": ".", "bundle": {...}, "facets": {"persona": "path", ...},
    "absent": [{"facet":..,"state":"absent","reason":..}], "locator": "...@<commit>",
    "locator_holds": [...], "custom": [...], "license": "MIT"}"""
    cfg = json.loads(Path(a.config).read_text())
    root = Path(cfg.get("root", ".")) if Path(cfg.get("root", ".")).is_absolute() \
        else Path(a.config).parent / cfg.get("root", ".")
    facets = [m.facet_entry(lab, p, (root / p).read_bytes()) for lab, p in cfg["facets"].items()]
    try:
        doc = m.bind(bundle=cfg["bundle"], facets=facets, absent=cfg.get("absent", []),
                     locator=cfg["locator"], locator_holds=cfg.get("locator_holds", list(cfg["facets"])),
                     custom=cfg.get("custom"), license=cfg.get("license", "MIT"),
                     relations=cfg.get("relations"))
    except ValueError as e:
        print(f"REFUSED: {e}")
        return 2
    out = m.dumps(doc)
    if a.out:
        Path(a.out).write_bytes(out)
        print(f"wrote {a.out}: {doc['identity']['cid']}")
    else:
        sys.stdout.write(out.decode())
    return 0


def _store(a) -> int:
    """Upload a verified manifest's file bytes, then append the receipt to data/thot_ledger.jsonl.
    The manifest itself is not changed: its rung stays as bound (§6 — a stored rung is a new bind)."""
    raw = Path(a.file).read_bytes()
    r = m.verify(raw)
    if r["refused"] or r["findings"]:   # structure and identity; facet bytes are not re-read here
        print(f"REFUSED: the manifest does not verify ({r['refused'] or r['findings'][0]})")
        return 2
    from thirdparty.storage import store_sync
    res = store_sync(a.to, raw, Path(a.file).name)
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "manifest": r["identity"]["cid"],
           "file": m.file_identity(raw), "to": a.to, "result": res}
    if res.get("ok"):
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with LEDGER.open("a") as fh:
            fh.write(json.dumps(rec) + "\n")
    print(json.dumps(rec, indent=2))
    return 0 if res.get("ok") else 1


def _inft(a) -> int:
    from thot.inft import plan
    raw = Path(a.file).read_bytes()
    r = m.verify(raw, root=Path(a.root) if a.root else None)
    if r["refused"] or r["findings"]:
        print(f"REFUSED: the manifest does not verify ({r['refused'] or r['findings'][0]})")
        return 2
    try:
        out = plan(m.parse(raw), owner=a.owner, token_uri=a.token_uri, storage_uri=a.storage_uri)
    except ValueError as e:
        print(f"REFUSED: {e}")
        return 2
    print(json.dumps(out, indent=2))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m thot", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify", help="verify a manifest offline (§8)")
    v.add_argument("file")
    v.add_argument("--root", help="directory holding the facet files (step 1)")
    v.add_argument("--path", action="append", metavar="FACET=FILE", help="a facet stored elsewhere")
    v.add_argument("--parent", help="P's manifest file, to verify bundle.parent (§7 V6)")
    v.add_argument("--json", action="store_true")
    v.set_defaults(fn=_verify)
    i = sub.add_parser("identify", help="the manifest identity and the file identity (§2)")
    i.add_argument("file")
    i.set_defaults(fn=_identify)
    b = sub.add_parser("bind", help="write a manifest from a bundle config")
    b.add_argument("config")
    b.add_argument("--out")
    b.set_defaults(fn=_bind)
    s = sub.add_parser("store", help="upload a verified manifest (arweave, lighthouse, pinata) and ledger it")
    s.add_argument("file")
    s.add_argument("--to", required=True, choices=["arweave", "lighthouse", "pinata"])
    s.set_defaults(fn=_store)
    n = sub.add_parser("inft-plan", help="an UNSIGNED plan to bind a verified manifest to an iNFT (never sent)")
    n.add_argument("file")
    n.add_argument("--root", help="directory holding the facet files")
    n.add_argument("--owner")
    n.add_argument("--token-uri")
    n.add_argument("--storage-uri")
    n.set_defaults(fn=_inft)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
