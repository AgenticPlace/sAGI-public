# sAGI — a self-modifying AGI

![version](https://img.shields.io/badge/version-1.0.2-informational) ![license](https://img.shields.io/badge/license-BANKON%20(Modified%20MIT)-green) ![python](https://img.shields.io/badge/python-%E2%89%A53.10-blue) [![PYTHAI on Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97-PYTHAI-yellow)](https://huggingface.co/PYTHAI)

**sAGI** is the agent you interact with. It takes an input and shows a response, and it can **rewrite its own
source code**. Every self-edit has to keep those two invariants: it can still take an input and still show a
response. **easyAGI** is sAGI's frontend module (`body/ui.py`), a swappable interface in front of the agent.

**Public repository:** [AgenticPlace/sAGI-public](https://github.com/AgenticPlace/sAGI-public), exported from
this development repository at each release (`tools/public_export.sh`).

**sAGI is the engine; a `.persona` is who it speaks as.** Savante is one persona among seventeen in
[`personas/`](personas/README.md): savante, drAIML, jaimla, luvai, bankml, mindx, browseml, SunTsu and the DAIO boardroom.
With no persona chosen, responses are attributed to sAGI. Pick one with `SAGI_PERSONA=<name>` or the persona menu.
Every persona is THOT-compatible, with or without an iNFT ([docs/personas.md](docs/personas.md)).

```
kernel/   PROTECTED core: the auto self-coding loop may NOT edit it
   runtime · invariant · selfcoder · sandbox · rollback · governor · gitmind · journal
body/     MUTABLE: sAGI rewrites these
   ui.py (easyAGI frontend) · mind.py (reasoning + routing) · theme.py (look) ·
   aisdk.py (chat toolkit) · local_engine.py (bankML / mistral.rs) · prompts/ · sandbox_target.py (safe scratch)
sAGI.prompt  the default system prompt: architecture, engines, storage (Arweave + Filecoin)
modules/  nvidia: GPU / CUDA 13 / tileiras detection + cuTile Rust source (vendored, Apache-2.0)
thirdparty/  storage: Arweave (Turbo) · Filecoin via Lighthouse · Pinata · NFT.Storage — all opt-in
skills/   (operator skill snapshots: kept in the private development repository, not published)
thot/     sagi.thot_manifest/1: verify · identify · bind · store · inft-plan (offline, zero-dependency keccak)
personas/ the .persona set sAGI can carry (registry.json); each with a THOT manifest
sagiml/   sAGIML: verified local models from Hugging Face (browseML + bankML pins), served by bankML
rage/     RAGE: pinned corpora by topic, ragesearch/1 BM25 on disk, knowledge records (python -m rage)
tools/    repo_map.py · repos.txt (the repository list, estate core first)
tests/    recovery · local engine · storage · nvidia · prompt · rollover · sandbox · invariant · governor
savante/  Savante on Bonsai: the local 1-bit / ternary oversight runtime + its page mirror
.claude/  skills/sagi (Savante review + .memory/.history) · skills/sagi-agent · agents/savante.md + sAGI.agent
```

## Quick start

```bash
git clone https://github.com/AgenticPlace/sAGI-public.git && cd sAGI-public
./install.sh                    # .venv + requirements + .env; ends by naming the local model for this machine
.venv/bin/python run.py         # → http://localhost:8081
```

Then choose what sAGI answers from ([docs/install.md](docs/install.md) has the three paths step by step):

| path | how |
|---|---|
| **A. your own machine** | `python -m sagiml fetch bonsai-8b && python -m sagiml serve bonsai-8b`, then set `SAGI_ENGINE_URL` in `.env`: verified Hugging Face models on [bankML](https://github.com/cryptoAGI/bankml), with a receipt on every answer ([docs/sagiml.md](docs/sagiml.md)) |
| **B. local Ollama** | install [Ollama](https://ollama.com) and `ollama pull llama3.2`; nothing to configure |
| **C. a cloud key** | put `OLLAMA_API_KEY` (e.g. `gpt-oss:120b-cloud`), `OPENAI_API_KEY`, `GROQ_API_KEY`, `TOGETHER_API_KEY` or `ANTHROPIC_API_KEY` in `.env` |

New here? Follow [docs/start.md](docs/start.md): the first fifteen minutes, step by step, with screenshots.
Day-to-day use (personas, self-edits, recovery, storage, THOT) is in [USAGE.md](USAGE.md). For AI agents:
[llms.txt](llms.txt).

![sAGI answering from a 1-bit model on a laptop CPU](docs/img/sagi-answer-local.png)

## What it does

- **Self-modification loop.** Ask sAGI to change itself. The selfcoder generates a new body file and validates
  it: syntax, an isolated import, the input/output invariant, and an LLM critique. It then git-commits the file
  and hot-reloads it, and **auto-reverts on any failure**. Appearance changes go to `theme.py`,
  interface/features to `ui.py`, reasoning to `mind.py`.
- **gitmind: permanence of memory and rollback.** A **state0** genesis anchor you can always return to, a
  permanent transition ledger, git-bundle backups, a `.history` state switcher, per-memory forget, and
  restore-from-local. See [docs/gitmind.md](docs/gitmind.md).
- **easyAGI frontend.** A dark "console" UI with a live **token counter**, a **model picker**, a dark-mode
  toggle, and an **admin** drawer (memory/rollback/history/approvals). Chat streams, with stop and regenerate.
- **sAGI system prompt.** Gives every model context about sAGI's architecture and about the NiceGUI + aisdk
  tooling it can use when self-editing.
- **Savante on Bonsai.** The read-only office's page and runtime, on a sha256-verified 1-bit
  (Bonsai-8B Q1_0) or ternary (Ternary-Bonsai-8B Q2_0_g64) model under llama.cpp, entirely on CPU. See
  [docs/savante-bonsai.md](docs/savante-bonsai.md). Note: the sAGI engine's carrier test (2026-09-26) graded Bonsai-8B **REJECT for review duty**, and Ternary-Bonsai-8B the same on 2026-11-25: the 1-bit model kept the verdict format but never used DEFER and approved a false claim. Use it to run the page and to try the office; gate releases on a carrier that passed ([carrier test](https://github.com/cryptoAGI/sagi/blob/main/engine/CARRIER_TEST.md)).
- **The sAGI skill.** `.claude/skills/sagi/SKILL.md` lets Claude Code in this checkout render a Savante
  verdict (APPROVE · APPROVE_WITH_CONDITIONS · REJECT · DEFER) from evidence. It's the canon copy from
  [cryptoAGI/savante](https://github.com/cryptoAGI/savante).

## Versions

The repo release is in [`VERSION`](VERSION) (currently **1.0.0**, the milestone the operator called; see [docs/versioning.md](docs/versioning.md)) and each release is an annotated tag `vX.Y.Z` (from v0.0.3 on). Each release adds 0.0.1,
and each digit rolls over at 10: 0.0.9 → 0.1.0, 0.9.9 → 1.0.0. Use `python scripts/bump_version.py`.
The Savante office's own version (v0.0.5 in the skill) and improve.skill's interaction count are separate
numbers; see [docs/versioning.md](docs/versioning.md).

## Docs

- [USAGE.md](USAGE.md): using sAGI day to day: chat, self-edits, admin drawer, recovery.
- [EXPLANATION.md](EXPLANATION.md): the ideas behind sAGI, in plain language.
- [TECHNICAL.md](TECHNICAL.md): modules, contracts, the Context API, request and self-edit flow, configuration.
- [ROADMAP.md](ROADMAP.md): what comes next, in ordered steps with no time estimates.
- [DEPLOYMENT.md](DEPLOYMENT.md): the when-ready deployment standard, the gates every release passes.
- [docs/index.md](docs/index.md): the internal docs map: every file, every flow, and the code-review findings.
- [docs/local-engine.md](docs/local-engine.md): sAGI on bankML or mistral.rs, local Rust engines.
- [docs/reviews/cryptoAGI-sagi.md](docs/reviews/cryptoAGI-sagi.md): a read-only review of the cryptoAGI/sagi engine.
- [docs/thot.md](docs/thot.md): THOT manifests, verified offline against cryptoAGI/sagi's spec; no token needed.
- [docs/storage.md](docs/storage.md): information storage: Arweave and Filecoin by default, Pinata, NFT.Storage.
- [docs/nvidia.md](docs/nvidia.md): the NVIDIA cuTile path (CUDA 13.x, `tileiras`, cuTile Rust).
- [.claude/agents/sAGI.agent.skills.md](.claude/agents/sAGI.agent.skills.md): the skills sAGI's agents use.
- [tools/README.md](tools/README.md): the repository list and its generator.
- [docs/REPOS.md](docs/REPOS.md): the map of every repository, estate core first (`docs/repos.json` for sAGI).
- [docs/install.md](docs/install.md): prerequisites, install, providers and keys, troubleshooting.
- [docs/architecture.md](docs/architecture.md): kernel/body, the self-modification loop, the invariant, every module, safety.
- [docs/gitmind.md](docs/gitmind.md): permanence of memory, state0, rollback, history, forget, backups.
- [docs/sagiml.md](docs/sagiml.md): sAGIML, the verified local models (Hugging Face → browseML/bankML pins → bankML serve).
- [docs/personas.md](docs/personas.md): sAGI as the engine, personas as identities, THOT with or without an iNFT.
- [docs/rage.md](docs/rage.md): RAGE: pinned, openly licensed corpora by topic, ingested into knowledge drAIML cites.
- [docs/savante-bonsai.md](docs/savante-bonsai.md): the local Savante runtime on 1-bit / ternary Bonsai.
- [docs/versioning.md](docs/versioning.md): the rollover rule, how to release, and the three version numbers.
- [CHANGELOG.md](CHANGELOG.md)

## Links

**PYTHAI on Hugging Face**: [huggingface.co/PYTHAI](https://huggingface.co/PYTHAI)

| kind | repo | what it is to sAGI |
|---|---|---|
| Space | [PYTHAI/savante](https://huggingface.co/spaces/PYTHAI/savante) | Savante, the read-only office of sAGI (public edition; `savante/page/` is an older local-first build of it) |
| Space | [PYTHAI/mindX](https://huggingface.co/spaces/PYTHAI/mindX) | mindX, the orchestration system sAGI's self-modification safety pattern comes from |
| Space | [PYTHAI/bankml](https://huggingface.co/spaces/PYTHAI/bankml) | bankML, the 1-bit / ternary GGUF runtime; [its thesis](https://rage.pythai.net/bankml-thesis/): exact first, fast second |
| Space | [PYTHAI/browseML](https://huggingface.co/spaces/PYTHAI/browseML) | in-browser ML |
| Model | [PYTHAI/SAVANTE](https://huggingface.co/PYTHAI/SAVANTE) | the Savante model card |
| Model | [PYTHAI/Bonsai-8B-gguf-fork](https://huggingface.co/PYTHAI/Bonsai-8B-gguf-fork) | `Bonsai-8B-Q1_0.gguf`, the 1-bit model Savante runs on |
| Model | [PYTHAI/Ternary-Bonsai-8B-gguf-fork](https://huggingface.co/PYTHAI/Ternary-Bonsai-8B-gguf-fork) | `Ternary-Bonsai-8B-Q2_0_g64.gguf`, the ternary model |
| Model | [PYTHAI/voaice](https://huggingface.co/PYTHAI/voaice) | text-to-speech (the `sAGI.voaice` facet) |
| Dataset | [PYTHAI/savante-loop](https://huggingface.co/datasets/PYTHAI/savante-loop) | Savante's lineage loop |
| Dataset | [PYTHAI/mindXascension](https://huggingface.co/datasets/PYTHAI/mindXascension) | the mindX lineage dataset |

**GitHub**

- [cryptoAGI/sagi](https://github.com/cryptoAGI/sagi): the sAGI engine
- [cryptoAGI/savante](https://github.com/cryptoAGI/savante): the Savante canon (charter, persona, the sAGI skill)
- [easyGLM/ezAGI](https://github.com/easyGLM/ezAGI): ezAGI, which provides `webmind` (the LLM provider layer)
- [Professor-Codephreak/gitmind](https://github.com/Professor-Codephreak/gitmind): gitmind (memory permanence + rollback)

## License

sAGI is released under the **BANKON License (Modified MIT)**, (c) Professor Codephreak. See [LICENSE](LICENSE).
It is MIT with three plain additions: self-modification is at your own risk, keep credit to Professor
Codephreak, PYTHAI and BANKON when you redistribute, and bundled components keep their own licences. sAGI is a
PYTHAI project, built alongside [RAGE](https://rage.pythai.net) (Retrieval Augmented Generative Engine;
public repo [GATERAGE/RAGE](https://github.com/GATERAGE/RAGE), which is GPL-3.0).

**Licensing policy** ([LICENSING.md](LICENSING.md)): BANKON on the server side, including blockchain and Solidity;
**GPL-3.0-only** for public-facing encryption and key handling, in its own module the core never imports (today
`thirdparty/storage/arweave_signer.py`; text in [LICENSE-GPL-3.0](LICENSE-GPL-3.0)).

Bundled canon keeps its own licence. `savante/page/` (with its `canon/LICENSE`) and the Savante files in
`.claude/` come from [cryptoAGI/savante](https://github.com/cryptoAGI/savante) under MIT, (c) 2026 cryptoAGI — Professor Codephreak.
The Bonsai models are not bundled; they carry their own licences on Hugging Face.
`modules/nvidia/cutile-rs/` is cuTile Rust (NVIDIA, Apache-2.0, its own `LICENSE`), vendored unmodified from
[minaiml/cutile-rs](https://github.com/minaiml/cutile-rs), with NVIDIA/cuda-tile inlined (Apache-2.0 with LLVM Exceptions);
see `modules/nvidia/VENDORED.md`. `thirdparty/storage/arweave.py` is Apache-2.0, adapted
from mindX.
