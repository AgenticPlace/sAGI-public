"""Lighthouse (lighthouse.storage): IPFS upload with Filecoin storage deals — sAGI's
Filecoin option.

Upload:      POST https://upload.lighthouse.storage/api/v0/add   (Bearer LIGHTHOUSE_API_KEY)
             → {"Name", "Hash" (the CID), "Size"}
Deal status: GET  https://api.lighthouse.storage/api/lighthouse/deal_status?cid=<cid>
Docs: https://docs.lighthouse.storage/how-to/upload-data/file ,
      https://docs.lighthouse.storage/how-to/check-for-filecoin-deals
Filecoin deals are made in batches after upload, so a fresh CID shows no deal yet."""
from __future__ import annotations

import os
from typing import Any, Dict, Optional

from thirdparty.storage.base import Source, ahttp, fail, http, multipart

UPLOAD = "https://upload.lighthouse.storage/api/v0/add"
DEALS = "https://api.lighthouse.storage/api/lighthouse/deal_status"
GATEWAY = "https://gateway.lighthouse.storage/ipfs/"


class LighthouseSource(Source):
    name = "lighthouse"

    def __init__(self, api_key: Optional[str] = None, upload_url: Optional[str] = None,
                 deals_url: Optional[str] = None):
        self.key = api_key or os.environ.get("LIGHTHOUSE_API_KEY")
        self.upload_url = upload_url or os.environ.get("LIGHTHOUSE_UPLOAD_URL", UPLOAD)
        self.deals_url = deals_url or os.environ.get("LIGHTHOUSE_DEALS_URL", DEALS)

    def status(self) -> Dict[str, Any]:
        return {"configured": bool(self.key), "network": "IPFS + Filecoin", "needs": "LIGHTHOUSE_API_KEY"}

    async def put(self, data: bytes, label: str) -> Dict[str, Any]:
        if not self.key:
            return fail(self.name, "not_configured (set LIGHTHOUSE_API_KEY)")
        body, ctype = multipart({}, label, data)
        try:
            code, res = await ahttp("POST", self.upload_url, body=body,
                                    headers={"Authorization": f"Bearer {self.key}", "Content-Type": ctype})
        except Exception as e:
            return fail(self.name, str(e))
        cid = res.get("Hash") if isinstance(res, dict) else None
        if code != 200 or not cid:
            return fail(self.name, f"HTTP {code}: {res}")
        return {"name": self.name, "ok": True, "ref": cid, "bytes": len(data),
                "gateway": GATEWAY + cid, "filecoin": "deal pending (check deal_status)"}

    def deal_status(self, cid: str) -> Any:
        code, res = http("GET", f"{self.deals_url}?cid={cid}")
        return res if code == 200 else {"error": f"HTTP {code}", "body": res}
