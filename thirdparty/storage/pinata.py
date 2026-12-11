"""Pinata (pinata.cloud): IPFS pinning.

Upload: POST https://uploads.pinata.cloud/v3/files  (Bearer PINATA_JWT; multipart field
"file", plus "network"=public|private and "name") → {"data": {"id", "cid", ...}}
Docs: https://docs.pinata.cloud/api-reference/endpoint/upload-a-file
Reads: the public IPFS gateway, or your own Pinata gateway (PINATA_GATEWAY)."""
from __future__ import annotations

import os
from typing import Any, Dict, Optional

from thirdparty.storage.base import Source, ahttp, fail, multipart

UPLOAD = "https://uploads.pinata.cloud/v3/files"


class PinataSource(Source):
    name = "pinata"

    def __init__(self, jwt: Optional[str] = None, upload_url: Optional[str] = None):
        self.jwt = jwt or os.environ.get("PINATA_JWT")
        self.upload_url = upload_url or os.environ.get("PINATA_UPLOAD_URL", UPLOAD)
        net = (os.environ.get("PINATA_NETWORK") or "private").strip().lower()   # private unless asked
        self.network = net if net in ("private", "public") else None
        self.gateway = os.environ.get("PINATA_GATEWAY", "https://ipfs.io")

    def status(self) -> Dict[str, Any]:
        return {"configured": bool(self.jwt), "network": f"IPFS ({self.network})", "needs": "PINATA_JWT"}

    async def put(self, data: bytes, label: str) -> Dict[str, Any]:
        if not self.jwt:
            return fail(self.name, "not_configured (set PINATA_JWT)")
        if self.network is None:
            return fail(self.name, "refused: PINATA_NETWORK must be private or public")
        body, ctype = multipart({"network": self.network, "name": label}, label, data)
        try:
            code, res = await ahttp("POST", self.upload_url, body=body,
                                    headers={"Authorization": f"Bearer {self.jwt}", "Content-Type": ctype})
        except Exception as e:
            return fail(self.name, str(e))
        d = res.get("data") if isinstance(res, dict) else None
        cid = d.get("cid") if isinstance(d, dict) else None
        if code != 200 or not cid:
            return fail(self.name, f"HTTP {code}: {res}")
        return {"name": self.name, "ok": True, "ref": cid, "id": d.get("id"), "bytes": len(data),
                "network": self.network, "gateway": f"{self.gateway.rstrip('/')}/ipfs/{cid}"}
