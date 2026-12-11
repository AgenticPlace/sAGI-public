# Savante on Bonsai — the local oversight runtime

> **Carrier grade.** The sAGI engine's carrier test (2026-09-26) graded Bonsai-8B **REJECT for review duty**, and Ternary-Bonsai-8B the same on 2026-11-25 (§3): the 1-bit model kept the verdict format but never used DEFER and approved a false claim. Use it to run the page and to try the office; gate releases on a carrier that passed. The grading and transcripts are in
> [cryptoAGI/sagi engine/CARRIER_TEST.md](https://github.com/cryptoAGI/sagi/blob/main/engine/CARRIER_TEST.md).

Savante (`savante_sagi`) is the prototype sAGI office: **read-only by charter**, rendering verdicts only from
evidence. This document covers running her locally on a 1-bit or ternary 8B model, on CPU, with nothing
leaving the machine.

## What's in `savante/`

| path | what |
|---|---|
| `page/` | the **local-first build** of the Savante page: byte-identical to mindX `mindx/savante/space_static` at `29f91d92d` (2026-09-29). Its canon files are as of cryptoAGI/savante `5544fa7` (what `page/MIRROR.json` records), and `app.js`/`index.html` are the variant that makes "this machine" the default. That variant is **not** what the public [PYTHAI/savante](https://huggingface.co/spaces/PYTHAI/savante) Space serves, and the Space has since moved to canon `b64f314`. Do not hand-edit it: the integrity room checks sha256s against `canon/savante.commitments.json` |
| `page/canon/` | the facet bundle: `sAGI.agent`, `sAGI.model`, `sAGI.prompt`, `sAGI.faice`, `sAGI.voaice`, `sAGI.tool`, `savante.persona`, the agent card, commitments, THOT |
| `bench/` | the reference benchmark run (sagi.py 0.1.0 on Bonsai-8B-Q1_0) |
| `menu_test.py` | compares 1-bit vs ternary through the Gradio Space `Gregory-L/mindXhfgradio` (`pip install -r requirements-savante.txt`; **needs Python ≥ 3.12**) |
| `ternary_local_test.py` | cold/warm timing against a local llama-server on `:18092` |
| `BUILD.json`, `run.json` | the record of the reference local build (2026-09-26) |
| `bonsai/` | **gitignored**: where you put llama.cpp and the models (below) |

## Fetch and verify (Linux x86-64)

```bash
mkdir -p savante/bonsai/models && cd savante/bonsai

# llama.cpp b11192
curl -LO https://github.com/ggml-org/llama.cpp/releases/download/b11192/llama-b11192-bin-ubuntu-x64.tar.gz
echo "34cf6fa5de9da0db3932c78fe15fed2fbca17451e665dac0a4f6a3c8fc881ec7  llama-b11192-bin-ubuntu-x64.tar.gz" | sha256sum -c
tar xzf llama-b11192-bin-ubuntu-x64.tar.gz

# Bonsai-8B, 1-bit (1.16 GB)
curl -L -o models/Bonsai-8B-Q1_0.gguf \
  https://huggingface.co/PYTHAI/Bonsai-8B-gguf-fork/resolve/main/Bonsai-8B-Q1_0.gguf
echo "284a335aa3fb2ced3b1b01fcb40b08aa783e3b70832767f0dd2e3fdfa134bd54  models/Bonsai-8B-Q1_0.gguf" | sha256sum -c

# Ternary-Bonsai-8B, Q2_0_g64 (2.31 GB), optional
curl -L -o models/Ternary-Bonsai-8B-Q2_0_g64.gguf \
  https://huggingface.co/PYTHAI/Ternary-Bonsai-8B-gguf-fork/resolve/main/Ternary-Bonsai-8B-Q2_0_g64.gguf
echo "e17b298d84ee78797916ae5c2ecc8211469cc65cccfe3080cd9a9bb503fbc55e  models/Ternary-Bonsai-8B-Q2_0_g64.gguf" | sha256sum -c
```

On macOS or Windows, use llama.cpp `b11192` or newer for your platform and skip its checksum line.

## Serve

```bash
cd savante/bonsai/llama-b11192
LD_LIBRARY_PATH=. ./llama-server -m ../models/Bonsai-8B-Q1_0.gguf \
  --host 127.0.0.1 --port 18092 -c 2048 --jinja --reasoning off
```

This needs about 2 GB of free RAM. It listens on loopback only.

## Talk to Savante

- **Through her page**: `cd savante/page && python3 -m http.server 7872`, open http://127.0.0.1:7872, press
  **connect**, and pick "Bonsai-8B 1-bit · this machine".
- **From a script**: `python savante/ternary_local_test.py` (point it at whichever model you served).

## From Claude Code

This repo ships the **sAGI skill** (`.claude/skills/sagi/SKILL.md`) and the **savante agent charter**
(`.claude/agents/savante.md`), both taken from [cryptoAGI/savante](https://github.com/cryptoAGI/savante).
In a Claude Code session in this checkout, ask for "a savante review" or "render a verdict". The review
returns FINDINGS, a VERDICT (APPROVE · APPROVE_WITH_CONDITIONS · REJECT · DEFER), RATIONALE, CONDITIONS and
RISKS WATCHED.

## Related

- Engine: [cryptoAGI/sagi](https://github.com/cryptoAGI/sagi) · Canon: [cryptoAGI/savante](https://github.com/cryptoAGI/savante)
- Model card: [PYTHAI/SAVANTE](https://huggingface.co/PYTHAI/SAVANTE) · Lineage: [PYTHAI/savante-loop](https://huggingface.co/datasets/PYTHAI/savante-loop)
- Runtime: [PYTHAI/bankml](https://huggingface.co/spaces/PYTHAI/bankml) (zero-dependency Rust runtime for the same Q1_0 / Q2_0_g64 GGUFs)
