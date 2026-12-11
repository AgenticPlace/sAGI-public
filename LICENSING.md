# Licensing in sAGI

Which licence applies where. The owner set this policy on 2026-12-11.

| what | licence | where |
|---|---|---|
| **The server side**: the engine (kernel, body, runtime, UI server), THOT, storage transport, tools, docs | **BANKON License (Modified MIT)**, (c) Professor Codephreak, All Rights Preserved | [LICENSE](LICENSE) |
| **Blockchain and Solidity**: chain plans (`thot/inft.py`), and any contract, deploy script or on-chain code added later | **BANKON**, All Rights Preserved | [LICENSE](LICENSE) |
| **Public-facing encryption and key handling**: code that makes, holds or uses a private key, or encrypts | **GPL-3.0-only**, in its own module the core never imports | [LICENSE-GPL-3.0](LICENSE-GPL-3.0) |
| Personas authored here, or copied from sources with no declared licence (SunTsu, the daio boardroom) | **BANKON**, All Rights Preserved | `personas/registry.json` |
| Third-party MIT persona material: drAIML's prompt, red flags, crisis lines, modes, compact prompt and v1 Hippocratic modules (`personas/draiml/`, `ported/` (c) 2025 Gregory L. Magnusson), from the PYTHAI/drAIML Space, which declares MIT in its README; the Space ships no LICENSE file, so the notice is added here | **MIT**, (c) PYTHAI | [personas/draiml/LICENSE](personas/draiml/LICENSE) |
| `ragesearch_terms` in `personas/draiml/__init__.py`: ragesearch/1's `query_terms` and STOP list, copied from GATERAGE/ragebar `python/ragesearch.py` 1.0.0 (ragebar 514d15f) | **Apache-2.0**, GATERAGE | github.com/GATERAGE/ragebar `LICENSE` |
| `rage/ragesearch.py`: ragesearch/1 1.0.0, vendored unchanged from GATERAGE/ragebar `python/ragesearch.py` (ragebar 514d15f, sha256 de4f95f7…) | **Apache-2.0**, GATERAGE; licence text in `rage/LICENSE` | github.com/GATERAGE/ragebar `LICENSE` |
| `rage/web/ragebar-immersive.js` (sha256 19b06be3…f2304fc) and `.css` (sha256 f852163e…bb256e70): the RAGEbar, immersive field 1.4.1, the `<script>` and `<style>` elements of `wordpress/ragebar-immersive.html` (sha256 a77bcfb3…a4dc407c) at GATERAGE/ragesAGIbar 05f7b36 (from GATERAGE/ragebar), unchanged but for a header naming that source. `rage/web/sagi-rage.js`, sAGI's settings for it, is sAGI's own | **Apache-2.0**, GATERAGE; licence text in `rage/LICENSE` (upstream ships no NOTICE) | github.com/GATERAGE/ragesAGIbar `LICENSE` |
| embedding model for the dense leg (not in the repository; pulled into the operator's Ollama): all-minilm, i.e. sentence-transformers/all-MiniLM-L6-v2 | **Apache-2.0** | the model card |
| corpora ingested by `rage/` (not in the repository): drAIML-evidence passages keep their source licences (MIT, Apache-2.0, CC-BY, CC0); FirstAidQA CC-BY-4.0 (attribution in `rage/sources.json`); savante-loop and jaimla-loop MIT | as listed | each dataset card |
| Bundled third-party and canon code | its own licence, unchanged | the bundled `LICENSE` files |

## Why GPL for keys

Code that guards a key should never ship as a closed modification: anyone who receives it can read exactly what
it does with their key. This matches the cryptoAGI principle "the code guarding your keys stays auditable",
and the same split bankml uses (key handling `GPL-3.0-only`, opt-in, never imported by the core).

## The GPL files today

| file | what it does |
|---|---|
| `thirdparty/storage/arweave_signer.py` | the Arweave JWK (load, or create on request) and ANS-104 RSA-PSS DataItem signing. Adapted from mindX `tools/arweave_turbo.py` (Apache-2.0, which may be included in GPLv3 work) |

It is loaded only by `thirdparty/storage/arweave.py`, and that only when `SAGI_STORAGE` names arweave. The kernel
never imports it (tested in `tests/test_personas.py`). A file under the GPL starts with
`# SPDX-License-Identifier: GPL-3.0-only`.

## Not key handling

Hashing is not encryption and holds no key: keccak256 in `thot/keccak.py`, sha256 and CIDs. These stay BANKON.
`thot inft-plan` signs nothing; it writes an unsigned plan. If sAGI ever signs a transaction or encrypts data,
that code goes in its own GPL-3.0-only module, with the same rule.
