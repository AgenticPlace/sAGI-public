# sAGI.agent — skills

The skills that go with `.claude/agents/sAGI.agent`. That file is Savante's canon facet (byte-identical to
cryptoAGI/savante, never edited here), so its skills are listed in this companion file instead. Load order is
top to bottom: the charter and canon first, then the working guide, then the domain skills a task needs.

## Charter and canon (read-only)

| skill / file | role |
|---|---|
| `.claude/agents/savante.md` | Savante's charter: read-only oversight, verdicts APPROVE · APPROVE_WITH_CONDITIONS · REJECT · DEFER |
| `.claude/skills/sagi/SKILL.md` | the sAGI office skill (canon `f5147a9b…`): the verdict contract, verification-or-unknown |
| `.claude/agents/sAGI.agent` | the blockchain-agent class facet: savante === sAGI.agent; nothing minted |

## Working guide

| skill | role |
|---|---|
| `.claude/skills/sagi-agent/SKILL.md` | how to work on this repo: layout, recovery rules, the engine, storage, releases and the Savante gate |

## Domain skills (`skills/`)

| skill | when the agent loads it |
|---|---|
| `skills/bankml` | serving sAGI or Savante on the local engine (`SAGI_ENGINE_URL`), receipts, model pins |
| `skills/arweave` | permanent storage: ANS-104 items, JWK custody, THOT permanence rungs, the iNFT persona path |
| `skills/ario` | Turbo uploads, gateways, ArNS names, Wayfinder |
| `skills/solana` | wallets and assets on Solana (ArNS ANTs) |
| `skills/x402` | paying for a call (storage, inference) over HTTP 402 |
| `skills/rage` | retrieval over sAGI's memory and the estate's documents |
| `skills/huggingface` | the PYTHAI models, Spaces and datasets |
| `skills/rust` | bankML and cuTile Rust (`modules/nvidia/cutile-rs`) |

## Storage defaults (from `sAGI.prompt`)

- **Arweave** for what must be permanent: THOT manifests, released states, attestations. Public and undeletable.
- **Filecoin** through Lighthouse for verifiable long-term deals on larger archives.
- Pinata (IPFS, private by default) and NFT.Storage (preservation status only) are the other options.
- Nothing leaves the machine unless named in `SAGI_STORAGE`; bundles need `SAGI_STORAGE_BUNDLES=1` as well.
- Minting (an iNFT for a THOT or a persona) stays a DEFER for the operator's signature.
