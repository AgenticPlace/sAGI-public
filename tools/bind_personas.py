"""Bind a sagi.thot_manifest/1 for every persona in personas/registry.json marked "thot": "sagi".

The locator is this repository at HEAD (github.com/AgenticPlace/sAGI@<commit>), and a facet is listed in
locator_holds only if its bytes at HEAD hash to what is bound (THOT §6). So: commit the persona files
first, then run this, then commit the manifests. Re-running with no facet change at a new HEAD re-binds
generation 1 only with --rebind (allowed while the rung is `referenced` and the manifest is unpublished, §7 G4);
by default an existing manifest is kept. A facet change must become generation 2, which this tool refuses to
write over generation 1 (§7 G5).

    python tools/bind_personas.py [--check]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from thot import manifest as m  # noqa: E402

HOST = "github.com/AgenticPlace/sAGI"
CUSTOM_FACETS = {
    "x-sagi.engine": "the persona's engine requirements, run by sAGI (personas/<name>/engine.py: before/after/SELF_EDIT)",
    "x-sagi.knowledge": "what the persona knows: a RAGE knowledge record (sagi.rage_knowledge/1) naming the pinned "
                        "corpus it retrieves from: sources, sha256 and CIDs, licences, passage count and digest, "
                        "and the search standard (ragesearch/1)",
}


def git(*a: str) -> bytes:
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, check=True).stdout


def bytes_at_head(rel: str) -> bytes | None:
    try:
        return git("show", f"HEAD:{rel}")
    except subprocess.CalledProcessError:
        return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="only verify existing manifests")
    ap.add_argument("--rebind", action="store_true",
                    help="re-bind unchanged personas at HEAD too (only before their manifests are published)")
    ap.add_argument("--next", metavar="NAME",
                    help="bind NAME's next generation (parent = the current manifest, kept as <manifest>.g<N>.json)")
    ap.add_argument("--reason", default="", help="the parent_reason for --next (required with it)")
    a = ap.parse_args(argv)
    reg = json.loads((ROOT / "personas" / "registry.json").read_text())
    head = git("rev-parse", "HEAD").decode().strip()
    bad = 0
    for e in reg["personas"]:
        if e.get("thot") != "sagi":
            continue
        d = ROOT / "personas" / e["dir"]
        out = d / e["manifest"]
        if a.check:
            parent = None
            if out.exists():
                g = json.loads(out.read_text())["bundle"]["generation"]
                pf = out.with_name(f"{out.stem.removesuffix('.thot')}.thot.g{g - 1}.json")
                parent = pf.read_bytes() if g > 1 and pf.exists() else None
            r = m.verify(out.read_bytes(), root=d, parent_raw=parent) if out.exists() else {"ok": False, "refused": "missing"}
            print(f"{e['name']:10} {'ok' if r['ok'] else r['refused'] or r['findings'][:1]}")
            bad += not r["ok"]
            continue
        data = (d / e["persona"]).read_bytes()
        files = {"persona": e["persona"], **e.get("facets_extra", {})}
        holds = [lab for lab, p in files.items()
                 if (at := bytes_at_head(os.path.normpath(f"personas/{e['dir']}/{p}"))) is not None
                 and at == (d / p).read_bytes()]
        if a.next == e["name"]:
            if not out.exists() or not a.reason.strip():
                print(f"{e['name']}: --next needs an existing manifest and a --reason")
                bad += 1
                continue
            raw = out.read_bytes()
            old = json.loads(raw)
            g = old["bundle"]["generation"]
            out.with_name(f"{out.stem.removesuffix('.thot')}.thot.g{g}.json").write_bytes(raw)   # the parent, kept
            added = {x["facet"]: x["added_in"] for x in old["facets"]}
            facets = [m.facet_entry(lab, p, (d / p).read_bytes(), added_in=added.get(lab, g + 1))
                      for lab, p in files.items()]
            custom = [{"facet": lab, "path": p, "description": CUSTOM_FACETS.get(lab, "a custom facet")}
                      for lab, p in files.items() if lab not in m.CORE_ORDER]
            doc = m.bind(
                bundle={**old["bundle"], "generation": g + 1, "parent": old["identity"]["cid"],
                        "parent_reason": a.reason.strip()},
                facets=facets, custom=custom,
                absent=[x for x in old["absent"] if x["facet"] not in files],
                locator=f"{HOST}@{head}", locator_holds=holds, license=e["license"])
            out.write_bytes(m.dumps(doc))
            print(f"{e['name']:10} generation {g + 1} {doc['identity']['cid']}  parent {old['identity']['cid']}  holds={holds}")
            continue
        if out.exists():
            old = json.loads(out.read_text())
            if old["facets"][0]["sha256"] != hashlib.sha256(data).hexdigest():
                print(f"{e['name']}: REFUSED: the persona changed since generation {old['bundle']['generation']}; "
                      "bind it as the next generation (THOT §7 G2/G5)")
                bad += 1
            elif not a.rebind:
                print(f"{e['name']:10} kept     {old['identity']['cid']}")   # published manifests are never rewritten
            if old["facets"][0]["sha256"] != hashlib.sha256(data).hexdigest() or not a.rebind:
                continue
        name = json.loads(data).get("name", e["name"])
        doc = m.bind(
            bundle={"id": f"sagi.{e['name']}", "officer": name, "generation": 1, "parent": None,
                    "parent_reason": f"genesis: the first manifest of {e['name']} in sAGI's persona set; "
                                     f"source {e['source']}"},
            facets=[m.facet_entry("persona", e["persona"], data)],
            absent=[{"facet": k, "state": "absent", "reason": "not authored for this persona; it ships as a .persona only"}
                    for k in m.CORE_ORDER if k != "persona"],
            locator=f"{HOST}@{head}", locator_holds=holds, license=e["license"])
        out.write_bytes(m.dumps(doc))
        print(f"{e['name']:10} {doc['identity']['cid']}  holds={holds}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
