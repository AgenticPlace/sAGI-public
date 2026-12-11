"""sagi.thot_manifest/1: canonical form, identities, roots, verification and binding.

Implements cryptoAGI/sagi engine/THOT_MANIFEST.md (§2 identities, §3 structural fields, §3a the closed
algorithm vocabulary, §5 bundle_root + the 64-leaf Merkle tree, §6 rung from evidence, §7 lineage,
§8 verification), checked against the spec's published test vectors. Offline only: nothing here
touches the network (§7 V7)."""
from __future__ import annotations

import base64
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from thot.keccak import keccak256

SCHEMA = "sagi.thot_manifest/1"
CANON = "json.dumps(sort_keys=True, separators=(',',':'), ensure_ascii=False).encode('utf-8')"
GIT_BLOB = "sha1 over b'blob <len>\\x00' + bytes (git's own object id; used only to name the referenced voice)"
ALGORITHMS: Dict[str, str] = {
    "facet_digest": "sha256", "cid": "cidv1-raw-sha2-256-base32", "bundle_root": "keccak256",
    "merkle_leaf": "keccak256", "merkle_pad": "keccak256", "identity_thot": "sha256",
    "identity_content_root": "keccak256", "canonicalisation": CANON,
}
CONDITIONAL = {"doctrine_root": "keccak256", "git_blob": GIT_BLOB}
IDENTITY_SCOPE = ("cid", "identity_thot", "identity_content_root", "canonicalisation")
# facet_registry.json `core` key order (cryptoAGI/sagi engine/facet_registry.json, 2026-09-14)
CORE_ORDER = ["persona", "agent", "model", "prompt", "tool", "skill", "voaice", "faice", "attribute",
              "verse.xml", "aiml", "reputation", "agency"]
CUSTOM_RE = re.compile(r"^x-[a-z0-9]+\.[a-z0-9_]+$")
PAD = keccak256(b"")
LEAVES = 64
RUNGS = ("referenced", "committed", "stored", "attested")
CID_RE = re.compile(r"^bafkrei[a-z2-7]{52}$")
HEX64 = re.compile(r"^0x[0-9a-f]{64}$")
LOCATOR_RE = re.compile(r"^[^/\s]+/[^/\s]+/[^/@\s]+@[0-9a-f]{40}$")


class Refusal(Exception):
    """§3a / §8 step 0: the manifest is refused before anything is verified."""


# ── §2 identities ───────────────────────────────────────────────────────────
def canonical(doc: Dict[str, Any]) -> bytes:
    body = {k: v for k, v in doc.items() if k != "identity"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def cid_v1_raw(data: bytes) -> str:
    mh = b"\x01\x55\x12\x20" + hashlib.sha256(data).digest()   # CIDv1 · raw · sha2-256 · 32 bytes
    return "b" + base64.b32encode(mh).decode("ascii").lower().rstrip("=")


def identity(doc: Dict[str, Any]) -> Dict[str, str]:
    c = canonical(doc)
    cid = cid_v1_raw(c)
    return {"thot": "thot:" + hashlib.sha256(c).hexdigest(), "cid": cid, "name": "thot-" + cid,
            "contentRoot": "0x" + keccak256(c).hex()}


def file_identity(raw: bytes) -> Dict[str, str]:
    """The stored object's identity: the file as written (§2 'two hashes'). Lives in a ledger."""
    return {"thot": "thot:" + hashlib.sha256(raw).hexdigest(), "cid": cid_v1_raw(raw)}


# ── §5 roots ────────────────────────────────────────────────────────────────
def facet_order(labels: List[str]) -> List[str]:
    core = [k for k in CORE_ORDER if k in labels]
    custom = sorted(x for x in labels if x not in CORE_ORDER)
    return core + custom


def roots(present: List[Tuple[str, str]]) -> Dict[str, Any]:
    """present: (label, sha256 hex) for every present facet, any order."""
    digest = dict(present)
    order = facet_order(list(digest))
    if len(order) > LEAVES:
        raise ValueError(f"{len(order)} present facets; a manifest holds at most {LEAVES}")
    records = [o.encode("utf-8") + b"\x1f" + digest[o].encode("ascii") for o in order]
    pre = b"".join(r + b"\x1e" for r in records)
    level = [keccak256(r) for r in records] + [PAD] * (LEAVES - len(records))
    while len(level) > 1:
        level = [keccak256(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
    return {"order": order, "bundle_root": "0x" + keccak256(pre).hex(), "preimage_bytes": len(pre),
            "merkle_root": "0x" + level[0].hex(), "populated": len(order)}


# ── §6 rung ─────────────────────────────────────────────────────────────────
def rung_of(evidence: Dict[str, Any]) -> str:
    if evidence.get("attestation"):
        return "attested"
    if evidence.get("dataTx"):
        return "stored"
    if evidence.get("commitTx"):
        return "committed"
    return "referenced"


# ── §8 step 0 + §3a ─────────────────────────────────────────────────────────
def _no_dupes(pairs):
    seen = {}
    for k, v in pairs:
        if k in seen:
            raise Refusal(f"duplicate key {k!r}")
        seen[k] = v
    return seen


def parse(raw: bytes) -> Dict[str, Any]:
    try:
        doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_dupes)
    except Refusal:
        raise
    except Exception as e:
        raise Refusal(f"not one JSON value: {e}")
    if not isinstance(doc, dict):
        raise Refusal("top level is not an object")
    return doc


def _g_holds(doc: Dict[str, Any]) -> bool:
    def walk(v) -> bool:
        if isinstance(v, dict):
            return any(k.startswith("git_blob") or walk(x) for k, x in v.items())
        if isinstance(v, list):
            return any(walk(x) for x in v)
        return False
    return any(walk(e) for key in ("facets", "custom") for e in (doc.get(key) or []))


def check_algorithms(doc: Dict[str, Any], scope: str = "full") -> List[str]:
    """Refuse per §3a rule 1. scope='identity' applies rule 3. Returns keys not verified."""
    if doc.get("schema") != SCHEMA:
        raise Refusal(f"schema is {doc.get('schema')!r}, not {SCHEMA!r}")
    alg = doc.get("algorithms")
    if not isinstance(alg, dict):
        raise Refusal("algorithms block missing or not an object")
    if "note" in alg and not isinstance(alg["note"], str):
        raise Refusal("algorithms.note is not a string")
    known = {**ALGORITHMS, **CONDITIONAL}
    extra = set(alg) - set(known) - {"note"}
    if extra:
        raise Refusal(f"unknown algorithms keys: {sorted(extra)}")
    if scope == "identity":
        for k in IDENTITY_SCOPE:
            if alg.get(k) != ALGORITHMS[k]:
                raise Refusal(f"algorithms.{k} is {alg.get(k)!r}; this verifier implements {ALGORITHMS[k]!r}")
        return sorted(k for k in alg if k not in IDENTITY_SCOPE and k != "note")
    need = dict(ALGORITHMS)
    if doc.get("doctrine_root") is not None:
        need["doctrine_root"] = CONDITIONAL["doctrine_root"]
    if _g_holds(doc):
        need["git_blob"] = GIT_BLOB
    for k in need:
        if k not in alg:
            raise Refusal(f"algorithms.{k} is required and missing")
    for k, v in alg.items():
        if k != "note" and v != known[k]:
            raise Refusal(f"algorithms.{k} is {v!r}; this verifier implements {known[k]!r}")
    return []


BUNDLE_ROOT_KEYS = {"value", "hash", "preimage_bytes", "order", "construction", "why", "note"}
MERKLE_KEYS = {"leaves", "leaf_rule", "padding", "populated", "root", "ternary_head", "ternary_head_index",
               "why", "note"}


def _malformed(doc: Dict[str, Any]) -> Optional[str]:
    """Structure the later steps rely on; a malformed manifest is refused, never crashed on."""
    for key in ("facets", "absent", "custom"):
        v = doc.get(key, [])
        if not isinstance(v, list) or not all(isinstance(e, dict) for e in v):
            return f"{key} is not a list of objects"
    for x in doc.get("facets", []):
        if not isinstance(x.get("facet"), str):
            return "a facets[] entry has no string `facet`"
        if x.get("state") == "present" and not isinstance(x.get("sha256"), str):
            return f"facet {x['facet']} has no string sha256"
    for key in ("bundle", "bundle_root", "merkle", "rung", "identity"):
        if key in doc and not isinstance(doc[key], dict):
            return f"{key} is not an object"
    ev = (doc.get("rung") or {}).get("evidence", {})
    if not isinstance(ev, dict):
        return "rung.evidence is not an object"
    h = ev.get("locator_holds", [])
    if not isinstance(h, list) or not all(isinstance(e, str) for e in h):
        return "rung.evidence.locator_holds is not a list of strings"
    return None


# ── §8 verification ─────────────────────────────────────────────────────────
def verify(raw: bytes, root: Optional[Path] = None, parent_raw: Optional[bytes] = None,
           paths: Optional[Dict[str, Path]] = None) -> Dict[str, Any]:
    """Verify a manifest's bytes. `root`: a directory holding the facet files (step 1);
    `parent_raw`: P's bytes for §7 V6; `paths`: facet label -> file, where a copy lives elsewhere. Returns {"ok", "refused", "findings", "checked", "not_verified"}."""
    out: Dict[str, Any] = {"ok": False, "refused": None, "findings": [], "checked": [], "not_verified": []}
    f, ck, nv = out["findings"], out["checked"], out["not_verified"]
    try:
        doc = parse(raw)
        check_algorithms(doc)
    except Refusal as e:
        out["refused"] = str(e)
        return out
    ck.append("step 0: duplicate keys, schema, algorithms (§3a)")

    bad = _malformed(doc)
    if bad:
        out["refused"] = f"malformed: {bad}"
        return out
    facets = [x for x in doc.get("facets", []) if x.get("state") == "present"]
    # step 1: facet bytes
    if root is None:
        nv.append("step 1: facet bytes (no facet directory given)")
    else:
        for x in facets:
            if x["facet"] in (paths or {}):
                p = Path(paths[x["facet"]])
            elif isinstance(x.get("path"), str):
                p = Path(root) / x["path"]
            else:
                p = None
            if "reference" in x and (p is None or not p.is_file()):
                nv.append(f"step 1: {x['facet']} is held by reference")
                continue
            if p is None:
                f.append(f"step 1: {x['facet']} has no path")
                continue
            if not p.is_file():
                f.append(f"step 1: {x['facet']}: {x.get('path')} not found")
                continue
            b = p.read_bytes()
            if len(b) != x.get("bytes") or hashlib.sha256(b).hexdigest() != x.get("sha256") \
                    or ("cid" in x and cid_v1_raw(b) != x["cid"]):
                f.append(f"step 1: {x['facet']}: bytes/sha256/cid differ from {x.get('path')}")
        ck.append("step 1: facet bytes")
    # steps 2-3: identity
    want = identity(doc)
    got = doc.get("identity") or {}
    for k in ("thot", "cid", "name", "contentRoot"):
        if got.get(k) != want[k]:
            f.append(f"step 3: identity.{k} is {got.get(k)!r}, recomputed {want[k]!r}")
    ck.append("steps 2-3: canonical form and identity")
    # step 4: structural fields S1-S11
    try:
        r = roots([(x["facet"], x["sha256"]) for x in facets])
    except (KeyError, ValueError) as e:
        f.append(f"step 4: {e}")
        r = None
    br, mk = doc.get("bundle_root") or {}, doc.get("merkle") or {}
    ev = (doc.get("rung") or {}).get("evidence") or {}
    if r:
        def same(a, b):
            return type(a) is type(b) and a == b
        checks = [("S1 bundle_root.value", br.get("value"), r["bundle_root"]),
                  ("S2 bundle_root.hash", br.get("hash"), doc["algorithms"]["bundle_root"]),
                  ("S3 bundle_root.order", br.get("order"), r["order"]),
                  ("S4 bundle_root.preimage_bytes", br.get("preimage_bytes"), r["preimage_bytes"]),
                  ("S5 merkle.root", mk.get("root"), r["merkle_root"]),
                  ("S6 merkle.leaves", mk.get("leaves"), LEAVES),
                  ("S7 merkle.populated", mk.get("populated"), r["populated"]),
                  ("S8 merkle.ternary_head", mk.get("ternary_head"), "persona"),
                  ("S9 merkle.ternary_head_index", mk.get("ternary_head_index"), 0)]
        for name, a, b in checks:
            if not same(a, b):
                f.append(f"step 4: {name} is {a!r}, must be {b!r}")
        if not isinstance(ev.get("locator"), str) or not LOCATOR_RE.match(ev["locator"]):
            f.append(f"step 4: S10 rung.evidence.locator {ev.get('locator')!r} is not <host>/<owner>/<repo>@<40 hex>")
        holds = ev.get("locator_holds")
        if not isinstance(holds, list) or len(set(holds)) != len(holds) or \
                [h for h in r["order"] if h in (holds or [])] != holds:
            f.append("step 4: S11 rung.evidence.locator_holds is not distinct present labels in bundle order")
        else:
            for x in facets:                                  # §3: at_locator MUST equal membership
                if "at_locator" in x and x["at_locator"] is not (x["facet"] in holds):
                    f.append(f"§3: {x['facet']}.at_locator is {x['at_locator']!r} but locator_holds says "
                             f"{x['facet'] in holds}")
        for blk, allowed in (("bundle_root", BUNDLE_ROOT_KEYS), ("merkle", MERKLE_KEYS)):
            extra = sorted(set(doc.get(blk) or {}) - allowed)
            if extra:
                f.append(f"§3: unexpected keys in {blk}: {extra}")
        ck.append("step 4: bundle_root, merkle, S1-S11")
    rung = (doc.get("rung") or {}).get("value")
    if rung != rung_of(ev):
        f.append(f"§6: rung is {rung!r} but the evidence earns {rung_of(ev)!r}")
    nv.append("step 5: derived facets reproduce from source (needs each facet's generator)")
    # step 6
    for a in doc.get("absent", []):
        if not a.get("reason"):
            f.append(f"step 6: absent facet {a.get('facet')} has no reason")
    declared = {c.get("facet") for c in doc.get("custom", [])}
    for x in facets:
        lab = x["facet"]
        if lab not in CORE_ORDER and (not CUSTOM_RE.match(lab) or lab not in declared):
            f.append(f"step 6: custom facet {lab!r} undeclared or not x-<owner>.<name>")
    ck.append("step 6: absent reasons, custom declarations")
    # step 7: lineage V1-V7
    b = doc.get("bundle") or {}
    gen, par = b.get("generation"), b.get("parent")
    if not (type(gen) is int and gen >= 1):
        f.append("V1: bundle.generation is not an integer >= 1")
    elif (gen == 1) != (par is None):
        f.append("V2: generation 1 exactly when parent is null")
    elif gen >= 2 and (not isinstance(par, str) or not CID_RE.match(par) or par == want["cid"]):
        f.append("V3: parent is not a bafkrei… CID distinct from this manifest's")
    if not isinstance(b.get("parent_reason"), str) or not b["parent_reason"].strip():
        f.append("V4: bundle.parent_reason is not a non-empty string")
    if "lineage" in doc:
        f.append("V5: top-level lineage key present")
    if isinstance(gen, int) and gen >= 2:
        if parent_raw is None:
            nv.append("V6: parent not verified (P's bytes not supplied)")
        else:
            try:
                pdoc = parse(parent_raw)
                pnv = check_algorithms(pdoc, scope="identity")
                nv.extend(f"V6: parent algorithms.{k} (identity-only scope, §3a rule 3)" for k in pnv)
                pcid = identity(pdoc)["cid"]
                pb = pdoc.get("bundle") or {}
                pg = pb.get("generation")
                if pcid != par or pb.get("id") != b.get("id") or not (type(pg) is int and pg == gen - 1):
                    out["refused"] = "V6: the supplied parent does not match bundle.parent / id / generation"
                    return out
                ck.append("V6: parent identity")
            except Refusal as e:
                out["refused"] = f"V6: parent refused: {e}"
                return out
    ck.append("step 7: lineage V1-V5")
    out["ok"] = not f
    out["identity"] = want
    return out


# ── binding ─────────────────────────────────────────────────────────────────
def facet_entry(label: str, path: str, data: bytes, added_in: int = 1) -> Dict[str, Any]:
    return {"facet": label, "path": path, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "cid": cid_v1_raw(data), "state": "present", "custom": label not in CORE_ORDER, "added_in": added_in}


def bind(*, bundle: Dict[str, Any], facets: List[Dict[str, Any]], absent: List[Dict[str, Any]],
         locator: str, locator_holds: List[str], custom: Optional[List[Dict[str, Any]]] = None,
         evidence: Optional[Dict[str, Any]] = None, license: str = "MIT",
         relations: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Build a manifest from facet entries (facet_entry) — deterministic, no clock, no salt (§2).
    Raises ValueError when the bundle can't make a valid manifest (e.g. no persona)."""
    labels = [x["facet"] for x in facets]
    if "persona" not in labels:
        raise ValueError("persona is a required facet (facet_registry.json) and the Merkle ternary head (S8)")
    if len(set(labels)) != len(labels):
        raise ValueError("a facet is listed twice")
    for lab in labels:
        if lab not in CORE_ORDER and not CUSTOM_RE.match(lab):
            raise ValueError(f"unnamespaced custom facet {lab!r} (must match x-<owner>.<name>)")
    r = roots([(x["facet"], x["sha256"]) for x in facets])
    ev = {"locator": locator, "locator_holds": [h for h in r["order"] if h in locator_holds],
          "locator_lacks": [h for h in r["order"] if h not in locator_holds],
          "commitTx": None, "dataTx": None, "attestation": None, **(evidence or {})}
    if not LOCATOR_RE.match(locator):
        raise ValueError("locator must be <host>/<owner>/<repo>@<40-hex commit>")
    doc: Dict[str, Any] = {
        "$comment": "DERIVED OUTPUT — regenerable, never hand-edited. Contains no digest of itself.",
        "schema": SCHEMA, "algorithms": dict(ALGORITHMS), "bundle": bundle,
        "facets": [{**x, "at_locator": x["facet"] in ev["locator_holds"]}
                   for x in sorted(facets, key=lambda x: r["order"].index(x["facet"]))],
        "absent": absent, "custom": custom or [],
        "bundle_root": {"value": r["bundle_root"], "hash": "keccak256", "preimage_bytes": r["preimage_bytes"],
                        "order": r["order"],
                        "construction": "concat over present facets — core in registry order, then custom by name — of (facet_utf8 + 0x1f + sha256_hex_ascii + 0x1e)"},
        "merkle": {"leaves": LEAVES, "leaf_rule": "keccak256(facet_utf8 || 0x1f || sha256_hex_ascii), in bundle_root order",
                   "padding": "keccak256(b'')", "populated": r["populated"], "root": r["merkle_root"],
                   "ternary_head": "persona", "ternary_head_index": 0},
        "rung": {"value": rung_of(ev), "evidence": ev},
        "license": license,
    }
    if relations:
        doc["relations"] = relations
    if _g_holds(doc):
        doc["algorithms"]["git_blob"] = GIT_BLOB
    ident = identity(doc)
    ident["canonical_bytes"] = len(canonical(doc))
    ident["construction"] = "sha256 / cid_v1_raw / keccak256 over canonical_bytes(manifest WITHOUT this identity block)"
    doc["identity"] = ident
    return doc


def dumps(doc: Dict[str, Any]) -> bytes:
    """The file form: pretty-printed, identity included (its own file identity differs, §2)."""
    return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
