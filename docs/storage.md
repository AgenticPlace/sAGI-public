# Information storage

sAGI keeps its memory on the machine: `data/` (journal, memory) and `.gitmind/` (the ledger and local bundles).
`thirdparty/storage/` adds storage beyond the machine. **Arweave** and **Filecoin** are the defaults that
`sAGI.prompt` tells sAGI about. Every adapter is off until you name it.

| option | what it gives | key in `.env` | adapter |
|---|---|---|---|
| **Arweave** (default: permanent) | pay once, stored for good, public and undeletable. Uploaded through Turbo (ar.io): free up to 107,520 bytes per item, within a 10 MiB lifetime and 10 MiB per-IP allowance (live `upload.ardrive.io/v1/info`, 2026-12-11); sAGI caps at 102,400 by default | `ARWEAVE_JWK_PATH` | `arweave.py` |
| **Filecoin** via Lighthouse (default: long-term) | IPFS upload plus Filecoin storage deals, with deal status | `LIGHTHOUSE_API_KEY` | `lighthouse.py` |
| Pinata | IPFS pinning, `private` by default | `PINATA_JWT` | `pinata.py` |
| NFT.Storage | preservation status of NFT data on Filecoin (read-only: Classic uploads ended 30 June 2024) | `NFTSTORAGE_API_KEY`, `NFTSTORAGE_API_BASE` | `nftstorage.py` |

## Turn it on

```bash
# .env
SAGI_STORAGE=arweave,lighthouse
ARWEAVE_JWK_PATH=/path/to/arweave-wallet.json     # chmod 600
LIGHTHOUSE_API_KEY=...
pip install -r requirements-storage.txt           # cryptography, for Arweave signing
```

Store bytes from Python (memory, a THOT manifest):

```python
from thirdparty.storage import store_sync, status
status()                                          # what's configured, per adapter
store_sync("lighthouse", data, "thot.json")       # → {"ok": True, "ref": "<cid>", "gateway": ...}
store_sync("arweave", data, "thot.json")          # → {"ok": True, "ref": "<tx id>", "gateway": "https://arweave.net/<id>"}
```

Every adapter is also a gitmind `Source`, so it can receive sAGI's state bundles. That needs a second switch,
`SAGI_STORAGE_BUNDLES=1`, because **a bundle is the whole repository**: on Arweave or public IPFS it would be
published permanently. Arweave refuses anything over `SAGI_ARWEAVE_MAX_BYTES` (default 102,400), so a full
bundle won't go there unless you raise the cap and pay for it.

## Safety

- Arweave data can never be deleted, and public IPFS content is readable by anyone who has the CID. Never store
  keys, `.env`, or private memory there.
- sAGI never creates an Arweave wallet on its own. Make one deliberately:
  `python -m thirdparty.storage.arweave new-wallet ~/.config/sagi/arweave.json` (refuses to overwrite; back it up).
- Pinata uploads are `private` unless `PINATA_NETWORK=public`.

## Endpoints (from each provider's documentation)

| provider | call |
|---|---|
| Turbo | `POST https://upload.ardrive.io/v1/tx` with a signed ANS-104 data item (`TURBO_UPLOAD_URL` overrides). The signer comes from mindX `tools/arweave_turbo.py` (Apache-2.0), which posts to `/tx`. The service answers both `/info` and `/v1/info` (checked 2026-12-11), so `/v1` is an alias; the `/tx` paths take POST only |
| Lighthouse | `POST https://upload.lighthouse.storage/api/v0/add` · `GET https://api.lighthouse.storage/api/lighthouse/deal_status?cid=` |
| Pinata | `POST https://uploads.pinata.cloud/v3/files` (fields `file`, `network`, `name`) |
| NFT.Storage | `GET <host>/api/v1/preservation/check?cid=` (Bearer key; 1,000 requests/day) |

The tests run every adapter against a local fake server; no live upload was made for this release. Before you rely
on an adapter, run one small upload of your own and read it back from its gateway.

## Related

THOT manifests (`sagi.thot_manifest/1`, ROADMAP step 6) are the first thing worth putting on Arweave: they are
small, carry only digests, and are meant to be permanent. Binding one to an iNFT stays optional and a DEFER.
