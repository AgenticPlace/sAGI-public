---
name: sagi-agent
description: sAGI — the self-modifying AGI (github.com/AgenticPlace/sAGI, local clone ~/easyAGI). sAGI is the engine and a .persona is who it speaks as (personas/: Savante is one of 17, SAGI_PERSONA). A protected kernel (runtime, invariant, selfcoder, sandbox, governor, rollback, journal, gitmind) and a mutable body (ui, mind, theme, aisdk, prompts) that sAGI rewrites itself; easyAGI NiceGUI frontend on :8081; gitmind memory + state0; Savante-gated releases with +0.0.1 versions rolling over at 10; BANKON License · PYTHAI · RAGE. Use when working on the sAGI repo, its self-edit loop, invariant, governor, gitmind/state0, install, docs, versioning or releases, or when the user says "sAGI", "easyAGI", "self-modifying", "selfcoder", "invariant", "state0", "push sAGI", "release sAGI", "persona", "SunTsu", "SAGI_PERSONA". For a Savante verdict, load the separate `sagi` review skill.
---

# sAGI — the self-modifying AGI

**Where:** `github.com/AgenticPlace/sAGI` (private, branch `master`). The local clone is **`~/easyAGI`**.
`~/sAGI` is *not* the repo: it's the non-git Savante-on-Bonsai workspace (models, llama.cpp, page).

**The promise (invariant):** sAGI must always be able to take an input and show a response. Every self-edit is
checked against it.

## Map: read these first

| need | file |
|---|---|
| every file, every flow, and the code findings F1–F14 | `docs/index.md` (the internal docs map) |
| how it works | `TECHNICAL.md` |
| why | `EXPLANATION.md` |
| how to use it | `USAGE.md` |
| what's next (ordered steps, no dates) | `ROADMAP.md` |
| release gates | `DEPLOYMENT.md` (the when-ready deployment standard) |
| the local Rust engine (bankML / mistral.rs) | `docs/local-engine.md`, `body/local_engine.py` |
| the default system prompt (protected) / the operator's addendum | `sAGI.prompt` / `body/prompts/system.md` |
| information storage (Arweave, Filecoin via Lighthouse, Pinata, NFT.Storage) | `docs/storage.md`, `thirdparty/storage/` |
| NVIDIA: GPU / CUDA 13 / tileiras detection, cuTile Rust source | `docs/nvidia.md`, `modules/nvidia/` (`python -m modules.nvidia`) |
| domain skills (solana, arweave, ario, bankml, rust, huggingface, rage, x402) | `skills/`, map in `.claude/agents/sAGI.agent.skills.md` |
| the repository list | `tools/repos.txt` (`tools/repo_map.py`) |
| THOT manifests (verify offline, bind, store, inft-plan) | `docs/thot.md`, `thot/` (`python -m thot verify FILE`) |
| personas (engine vs persona, registry, SunTsu, THOT with or without an iNFT) | `docs/personas.md`, `personas/README.md`, `personas/registry.json`, `tools/bind_personas.py` |
| sAGIML (verified local models: Hugging Face → browseML/bankML pins → bankml serve; mindx-gen39 optional) | `docs/sagiml.md`, `sagiml/catalog.json`, `python -m sagiml list|status|choose|fetch|serve|stop` |
| the road to v1.0.0 | `ROADMAP.md` (seven criteria, milestones by minor digit) |
| review of cryptoAGI/sagi (read-only; never change that repo from here) | `docs/reviews/cryptoAGI-sagi.md` |
| every repo (4,929 / 100 owners), estate core first | `docs/REPOS.md`, `docs/repos.json` (regenerate: `tools/repo_map.py`) |
| versions, release steps, skill provenance | `docs/versioning.md` |

## Layout

```
kernel/  PROTECTED  runtime · invariant · selfcoder · sandbox · governor · rollback · journal · gitmind_bridge · paths
body/    MUTABLE    ui.py render(ctx) · mind.py Mind.answer/classify · theme.py apply() · aisdk.py · local_engine.py · prompts/ · sandbox_target.py
sAGI.prompt         the default system prompt (protected; body/prompts/system.md is the operator addendum; self-edits are .py-only)
modules/nvidia/     detect.py (GPU · CUDA 13.x · tileiras · Rust) · cutile-rs/ (vendored, Apache-2.0)
thirdparty/storage/ arweave (Turbo, ANS-104) · lighthouse (IPFS + Filecoin) · pinata · nftstorage (status only)
skills/             solana · arweave · ario · bankml · rust · huggingface · rage · x402 (snapshots + MANIFEST.sha256)
thot/               sagi.thot_manifest/1 · keccak · verify/identify/bind/store/inft-plan (fixtures: tests/fixtures/thot)
sagiml/             catalog.json (7 pinned HF models) · fetch/verify/convert/pin/serve via bankml
personas/           registry.json + loader; savante jaimla luvai (published bundles) draiml (engine hooks) bankml mindx mindx-web browseml suntsu boardroom/×8
tools/              repo_map.py · repos.txt
tests/              pytest: recovery (on a throwaway clone) · local engine · storage · nvidia · prompt · rollover · sandbox · invariant · governor
savante/            Savante-on-Bonsai: page (local-first build, do not hand-edit), canon, bench, tests
.claude/            skills/sagi (Savante canon + .memory/.history, byte-identical, do not edit) · skills/sagi-agent (this) · agents/savante.md + sAGI.agent (canon)
```

## Run and install

```bash
cd ~/easyAGI && ./install.sh && .venv/bin/python run.py     # :8081; run from the repo root (.env is CWD-relative)
.venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m pytest -q tests
```

The dependencies are pinned: ezAGI (`webmind`) @2293c0b and gitmind @c4b379c. Move a pin deliberately and
retest.

## Releasing: follow DEPLOYMENT.md, every time

1. `python scripts/bump_version.py` (+0.0.1, each digit rolls over at 10: 0.0.9→0.1.0). Update `CHANGELOG.md`,
   the README badge and "currently", and the release line in `docs/architecture.md`.
2. Commit. The message ends with `Professor Codephreak · https://github.com/Professor-Codephreak`.
3. **Savante gate:** a read-only review agent that first reads `.claude/agents/savante.md`. Tag only on
   APPROVE, or APPROVE_WITH_CONDITIONS with every condition met. Read the `VERDICT:` line.
4. `python scripts/bump_version.py --tag` (it refuses unless VERSION is committed), then
   `git push origin master vX.Y.Z`.
5. `gh release create vX.Y.Z`, with the CHANGELOG section and the verdict, ending
   `made with luv.pythai.net`.

Docs-only commits may go to `master` without a tag.

## Rules that matter

- **Never edit** `.claude/skills/sagi/` (SKILL.md, .memory, .history), `.claude/agents/` or `savante/page/`. They are
  sha-pinned copies. To update the skill, re-copy it from `~/cryptoAGI/savante` HEAD and record the sha256 in
  `docs/versioning.md`.
- **Four version numbers, never conflated:** the repo `VERSION`; the Savante office's "sAGI v0.0.5" in the
  `sagi` skill; improve.skill's interaction count; `sAGI.agent`'s 0.1.0 renderer default.
- **Storage:** off unless named in `SAGI_STORAGE` (defaults to recommend: `arweave,lighthouse`). Bundles go to
  third parties only with `SAGI_STORAGE_BUNDLES=1`: a bundle is the whole private repo, and Arweave / public IPFS
  publish permanently. Arweave refuses items over `SAGI_ARWEAVE_MAX_BYTES` (102,400, Turbo's free tier). Never
  create or print a JWK unasked. NFT.Storage takes no uploads (Classic ended 2024-06-30).
- **NVIDIA:** `tileiras` is NVIDIA's closed compiler from CUDA Toolkit 13.x; it can't be vendored. Only cuTile
  Rust is (`modules/nvidia/cutile-rs`, pinned by its FORK.json). Don't edit the vendored tree; refresh it.
- **Recovery (fixed in v0.0.6):** state0 follows the newest release tag; resets older than the release are
  refused; hard resets run on `sagi/restore-*` branches (master never moves). Keep `tests/test_recovery.py` green.
- **Local engine:** `SAGI_ENGINE_URL` (e.g. bankml serve on 127.0.0.1:18093, mistral.rs on :1234). bankML is
  built from `~/cryptoAGI/bankml` (`cargo build --release --bin bankml`); pins live in
  `~/.local/share/bankml/forks/`, models in `~/mindX/bankml/.models/`. llama-rs is archived and has no server.
- **Standard delivery (ROADMAP step 6):** bankML engine → dmind (private cryptoAGI/dmind; dmindrs is local
  `~/dmindrs`) → browseML/bankML ternary models (also brobot) → Savante → THOT `sagi.thot_manifest/1`
  (spec: cryptoAGI/sagi `engine/THOT_MANIFEST.md`), iNFT optional, minting a DEFER.
- **Engine and personas (v0.0.9):** sAGI is the engine; never give it a persona of its own. Personas live in
  `personas/` and are byte-for-byte copies from the commit in `registry.json`, except `suntsu/SunTsu.persona`
  (authored here; the daio file is empty). Never edit a copied persona. A new or changed persona is committed
  first; then run `python tools/bind_personas.py` (it binds against HEAD) and commit the manifests; `--check`
  verifies them. A changed persona is a new generation, and the binder refuses to overwrite generation 1.
  `thot inft-plan` is unsigned; minting is the operator's DEFER. The Bonsai carrier was graded REJECT for review
  duty, so a local Bonsai verdict only advises.
- **sAGIML (v0.1.0):** never commit model files. A catalogue pin changes only after re-reading Hugging Face's LFS
  sha256 and size at the new revision. The disk is nearly full on the dev laptop: prefer local copies (bankML
  `.models`, Savante on Bonsai, browseML/models) to downloads, and keep the 1.5 GB margin. Stop only the server
  sAGIML started (`python -m sagiml stop`, its pid file). No catalogue model is for review duty.
- **F3, open:** `Mind.classify` sends "write the text of…" or "show me the code…" to the self-edit loop.
- Kernel changes are human, reviewed commits. The self-coding loop can only reach `body/*.py`.
- Licence: BANKON License (Modified MIT), (c) Professor Codephreak, `LicenseRef-BANKON`. The Savante canon stays
  MIT (cryptoAGI). Public GATERAGE/RAGE is GPL-3.0, so don't call it BANKON-licensed.

## Links

PYTHAI on Hugging Face: huggingface.co/PYTHAI · Spaces PYTHAI/savante, mindX, bankml, browseML · models
PYTHAI/SAVANTE, Bonsai-8B-gguf-fork, Ternary-Bonsai-8B-gguf-fork · datasets PYTHAI/savante-loop, mindXascension.
GitHub: cryptoAGI/sagi (engine) · cryptoAGI/savante (canon) · easyGLM/ezAGI · Professor-Codephreak/gitmind ·
GATERAGE/RAGE.
