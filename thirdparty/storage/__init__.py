"""Information storage options for sAGI: Arweave (permanent) and Filecoin (via Lighthouse),
plus IPFS pinning (Pinata) and NFT.Storage preservation checks.

Every adapter is a gitmind `Source` (`async put(data, label) -> dict`), so it can receive
sAGI's state bundles, and each can also store any bytes (memory, THOT manifests) with
`store_sync(name, data, label)`. Nothing runs unless it is named in SAGI_STORAGE:

    SAGI_STORAGE=lighthouse,arweave        # in .env; order is replication order

| name        | network                      | needs                                   | module          |
|-------------|------------------------------|-----------------------------------------|-----------------|
| arweave     | Arweave via Turbo (permanent)| ARWEAVE_JWK_PATH or ARWEAVE_JWK         | arweave.py      |
| lighthouse  | IPFS + Filecoin deals        | LIGHTHOUSE_API_KEY                      | lighthouse.py   |
| pinata      | IPFS pinning                 | PINATA_JWT                              | pinata.py       |
| nftstorage  | preservation status (read)   | NFTSTORAGE_API_KEY                      | nftstorage.py   |

Default when SAGI_STORAGE is unset: none (local bundles only). See docs/storage.md.
"""
from __future__ import annotations

import asyncio
import os
from typing import Any, Dict, List

from thirdparty.storage.base import Source  # noqa: F401

REGISTRY = {
    "arweave": ("thirdparty.storage.arweave", "ArweaveSource"),
    "lighthouse": ("thirdparty.storage.lighthouse", "LighthouseSource"),
    "pinata": ("thirdparty.storage.pinata", "PinataSource"),
    "nftstorage": ("thirdparty.storage.nftstorage", "NFTStorageSource"),
}
DEFAULT_ORDER = ["arweave", "lighthouse"]   # the recommended pair: permanent + Filecoin


def make(name: str) -> Source:
    import importlib
    mod, cls = REGISTRY[name]
    return getattr(importlib.import_module(mod), cls)()


def configured() -> List[str]:
    raw = os.environ.get("SAGI_STORAGE", "")
    return [n.strip().lower() for n in raw.split(",") if n.strip().lower() in REGISTRY]


def enabled_sources() -> List[Source]:
    """The sources named in SAGI_STORAGE, in order. Unknown names are ignored."""
    return [make(n) for n in configured()]


def store_sync(name: str, data: bytes, label: str) -> Dict[str, Any]:
    """Store bytes with one adapter, blocking. Returns the adapter's result dict."""
    return asyncio.run(make(name).put(data, label))


def status() -> Dict[str, Any]:
    return {n: make(n).status() for n in REGISTRY} | {"enabled": configured()}
