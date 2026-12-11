"""THOT with or without an iNFT.

Without: a verified manifest is already a THOT. Its name is its CID, anyone can verify it offline, and
nothing needs a chain. That is the default, and everything in sAGI works this way.

With: `plan()` writes the parameters an operator would use to bind a manifest to a token, as an
UNSIGNED plan. sAGI never signs or sends a transaction, and never mints: minting is the operator's
DEFER (Savante's charter; savante.persona `token.status` = not_yet_minted).

The calls named here are the ones the estate documents. Their contracts live in mindX, a private
repository, so check each ABI on chain before signing:
- THOTCommitmentRegistry.issueTHOT4096(root, ternaryHead, ternaryHeadIndex, cid, metadataURI)
  (cryptoAGI/sagi THOT_MANIFEST.md §5: root is the 64-leaf Merkle root, ternaryHead leaf 0 = persona)
- iNFT_7857.mintAgent(owner, tokenURI, storageURI, merkleRoot)  (ERC-7857; skills/arweave/references/inft-persona-path.md)
THOT §7: the genesis manifest stays attached to a token forever; later generations are reached through
the token's mutable metadata, never by changing what was attached."""
from __future__ import annotations

import re
from typing import Any, Dict, Optional

from thot.keccak import keccak256

ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}$")


def _leaf0(doc: Dict[str, Any]) -> str:
    """ternaryHead = leaf 0 = keccak256(record of the persona), recomputed from the manifest."""
    p = next(x for x in doc["facets"] if x.get("facet") == "persona" and x.get("state") == "present")
    return "0x" + keccak256(b"persona\x1f" + p["sha256"].encode("ascii")).hex()


def plan(doc: Dict[str, Any], *, owner: Optional[str] = None, token_uri: Optional[str] = None,
         storage_uri: Optional[str] = None) -> Dict[str, Any]:
    """Doc must already verify (the caller checks). Returns an unsigned plan; sends nothing."""
    if owner is not None and not ADDRESS.match(owner):
        raise ValueError("owner must be a 0x-prefixed 20-byte address")
    ident, mk = doc["identity"], doc["merkle"]
    gen = doc["bundle"]["generation"]
    missing = [k for k, v in (("owner", owner), ("token_uri", token_uri), ("storage_uri", storage_uri)) if not v]
    return {
        "schema": "sagi.inft_plan/1",
        "status": "plan: unsigned, not sent. Minting is the operator's DEFER.",
        "thot": {"cid": ident["cid"], "thot": ident["thot"], "contentRoot": ident["contentRoot"],
                 "bundle": doc["bundle"]["id"], "generation": gen, "rung": doc["rung"]["value"]},
        "without_inft": "This manifest is a THOT already: name = its CID, verifiable offline with `python -m thot verify`.",
        "calls": [
            {"contract": "THOTCommitmentRegistry", "function": "issueTHOT4096",
             "args": {"root": mk["root"], "ternaryHead": _leaf0(doc), "ternaryHeadIndex": mk["ternary_head_index"],
                      "cid": ident["cid"], "metadataURI": token_uri}},
            {"contract": "iNFT_7857", "function": "mintAgent",
             "args": {"owner": owner, "tokenURI": token_uri, "storageURI": storage_uri, "merkleRoot": mk["root"]}},
        ],
        "gates": [
            "the manifest verifies (python -m thot verify --root <bundle dir>)",
            "a genesis attaches forever (THOT §7): bind generation 1 only once per token" if gen == 1 else
            f"generation {gen}: attach the genesis to the token, and point the token's mutable metadata at this generation",
            "the bytes are stored (an Arweave tx for storageURI), so the rung earns `stored` on a re-bind",
            "LICENSE present; ABIs read on chain; soulbound decision made",
            "the operator signs; sAGI does not",
        ],
        "missing": missing,
    }
