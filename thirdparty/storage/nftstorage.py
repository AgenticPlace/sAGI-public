"""NFT.Storage: long-term preservation of NFT data on Filecoin — read-only here.

NFT.Storage Classic stopped accepting uploads on 30 June 2024 (https://nft.storage/nft-storage-classic);
its successor preserves NFT data you send it (CIDs, chain, contract, token ids) through its web
app, and offers a public Preservation Status Checker:

    GET /api/v1/preservation/check?cid=<cid>[&chain_id=&collection_address=&token_id=]
    Authorization: Bearer NFTSTORAGE_API_KEY   (1,000 requests/day)

(https://github.com/nftstorage/NFT.Storage-Flagship-Preservation-Public-Good). The README gives the
path but not the host: set NFTSTORAGE_API_BASE to the host from your NFT.Storage account; the
default below is the app host its docs link to and is unverified. `put` uploads nothing and
says why: pin with Lighthouse or Pinata (NFT.Storage's recommended hot storage), then submit
the CID to NFT.Storage for preservation."""
from __future__ import annotations

import os
import urllib.parse
from typing import Any, Dict, Optional

from thirdparty.storage.base import Source, fail, http

API_BASE = "https://app.nft.storage"


class NFTStorageSource(Source):
    name = "nftstorage"

    def __init__(self, api_key: Optional[str] = None, base: Optional[str] = None):
        self.key = api_key or os.environ.get("NFTSTORAGE_API_KEY")
        self.base = (base or os.environ.get("NFTSTORAGE_API_BASE", API_BASE)).rstrip("/")

    def status(self) -> Dict[str, Any]:
        return {"configured": bool(self.key), "network": "Filecoin preservation (status checks)",
                "needs": "NFTSTORAGE_API_KEY (+ NFTSTORAGE_API_BASE)", "uploads": False}

    async def put(self, data: bytes, label: str) -> Dict[str, Any]:
        return fail(self.name, "uploads not offered: NFT.Storage Classic uploads ended 2024-06-30; "
                               "pin with lighthouse or pinata, then submit the CID for preservation")

    def check(self, cid: str, chain_id: str = "", collection_address: str = "", token_id: str = "") -> Any:
        if not self.key:
            return {"ok": False, "error": "not_configured (set NFTSTORAGE_API_KEY)"}
        q = {k: v for k, v in {"cid": cid, "chain_id": chain_id, "collection_address": collection_address,
                               "token_id": token_id}.items() if v}
        code, res = http("GET", f"{self.base}/api/v1/preservation/check?{urllib.parse.urlencode(q)}",
                         headers={"Authorization": f"Bearer {self.key}"})
        return res if code == 200 else {"ok": False, "error": f"HTTP {code}", "body": res}
