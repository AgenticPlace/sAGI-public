# SPDX-License-Identifier: Apache-2.0
# Adapted from mindX tools/arweave_turbo.py (BANKON, Apache-2.0, mindX commit aea338796):
# the ANS-104 deepHash, Avro tags and RSA-PSS DataItem signing are kept as written there;
# sAGI's changes: no vault lookup, no silent wallet creation, a size cap, a gitmind Source.
# The wallet and signing code moved to arweave_signer.py, which is GPL-3.0-only (see LICENSING.md).
"""Arweave: permanent storage through Turbo (ar.io), signed here as ANS-104 DataItems.

Wallet: an Arweave JWK in ARWEAVE_JWK_PATH (a file, chmod 600) or ARWEAVE_JWK (the JSON).
sAGI never creates or prints a key; make one with `python -m thirdparty.storage.arweave
new-wallet PATH` only if you mean to. Turbo uploads up to ~100 KiB are free; larger items
spend Turbo credits, so sAGI refuses anything over SAGI_ARWEAVE_MAX_BYTES (default 102,400)
unless you raise it. Data is permanent and public: never store secrets or private memory.

Upload: POST https://upload.ardrive.io/v1/tx (application/octet-stream, the signed item)
        → {"id": ...}; read back at https://arweave.net/<id>. Override with TURBO_UPLOAD_URL.
Needs the `cryptography` package (requirements-storage.txt) for signing."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from thirdparty.storage.base import Source, ahttp, fail
# keys and signing live in arweave_signer.py (GPL-3.0-only); this file is the transport
from thirdparty.storage.arweave_signer import (  # noqa: F401  (re-exported)
    ArweaveWallet, _avro_long, _avro_tags, _deep_hash, b64u_dec, b64u_enc, build_and_sign_dataitem,
    new_wallet, resolve_wallet, wallet_from_jwk)

UPLOAD = "https://upload.ardrive.io/v1/tx"
GATEWAY = "https://arweave.net"
FREE_UPLOAD_BYTES = 102_400


class ArweaveSource(Source):
    name = "arweave"

    def __init__(self, wallet: Optional[ArweaveWallet] = None, upload_url: Optional[str] = None,
                 max_bytes: Optional[int] = None):
        self._wallet = wallet
        self.upload_url = upload_url or os.environ.get("TURBO_UPLOAD_URL", UPLOAD)
        self.max_bytes = max_bytes or int(os.environ.get("SAGI_ARWEAVE_MAX_BYTES") or FREE_UPLOAD_BYTES)

    @property
    def wallet(self) -> Optional[ArweaveWallet]:
        if self._wallet is None:
            self._wallet = resolve_wallet()
        return self._wallet

    def status(self) -> Dict[str, Any]:
        return {"configured": self.wallet is not None, "network": "Arweave (permanent, public)",
                "needs": "ARWEAVE_JWK_PATH", "max_bytes": self.max_bytes}

    async def put(self, data: bytes, label: str, content_type: str = "application/octet-stream") -> Dict[str, Any]:
        if self.wallet is None:
            return fail(self.name, "not_configured (set ARWEAVE_JWK_PATH)")
        if len(data) > self.max_bytes:
            return fail(self.name, f"refused: {len(data)} bytes is over SAGI_ARWEAVE_MAX_BYTES={self.max_bytes} "
                                   "(Turbo is free up to ~100 KiB; raise the cap to spend credits)")
        tags = [("Content-Type", content_type), ("App-Name", "sAGI"), ("sAGI-Label", label[:120])]
        try:
            item, item_id, _ = build_and_sign_dataitem(self.wallet, data, tags)
            code, res = await ahttp("POST", self.upload_url, body=item,
                                    headers={"Content-Type": "application/octet-stream"})
        except Exception as e:
            return fail(self.name, str(e))
        if code == 402:
            return fail(self.name, "insufficient Turbo credits")
        if code not in (200, 201, 202):
            return fail(self.name, f"HTTP {code}: {res}")
        tx = (res.get("id") if isinstance(res, dict) else None) or b64u_enc(item_id)
        return {"name": self.name, "ok": True, "ref": tx, "bytes": len(data),
                "gateway": f"{GATEWAY}/{tx}", "owner": self.wallet.address}


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "new-wallet":
        w = new_wallet(Path(sys.argv[2]))
        print(f"wrote {sys.argv[2]} (mode 600). Address: {w.address}. Back it up; it is not recoverable.")
    else:
        print("usage: python -m thirdparty.storage.arweave new-wallet PATH")
