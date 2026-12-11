# sAGIML: verified local models for sAGI

sAGIML is sAGI's model layer. It takes models from **Hugging Face**, verifies them the way **browseML** and
**bankML** do, and serves them through **bankML**, so sAGI's engine answers from a model on your own machine.
Every answer carries a receipt that names the exact bytes.

```bash
python -m sagiml list                       # the catalogue
python -m sagiml status --hash              # what is here, verified against the pins
python -m sagiml choose                     # the chat model for this machine (coder: `choose coder`)
python -m sagiml fetch bonsai-1.7b          # download (or find), verify, pin
python -m sagiml serve bonsai-1.7b          # bankml serve behind the pin → prints SAGI_ENGINE_URL=...
SAGI_ENGINE_URL=http://127.0.0.1:18093 .venv/bin/python run.py
python -m sagiml running                    # the servers sAGIML started
python -m sagiml stop                       # stops them (or one: --listen HOST:PORT); never another process
```

## What each project contributes

| from | what sAGIML takes |
|---|---|
| **Hugging Face** | the source. Each entry is pinned to a revision with Hugging Face's own LFS sha256 and size, and both are re-read before every download. If the source no longer publishes exactly those bytes under an OSI licence, the download is refused. |
| **browseML** | the verified set and the second source. Bonsai-1.7B is the model browseML runs in the browser; `browseML/models` carries the same bytes, and the same pin decides between the two sources. |
| **bankML** | the catalogue (pins checked live on 2026-12-11), the OSI licence rule, the disk margin and memory rule, the `FORK.json` pin format (written into bankML's own forks directory, so the pins are shared), and the server: `bankml serve --fork` refuses an unpinned file and receipts every answer. Q1_0, Q2_0_g64 and F16 are served by bankML's own forward pass (`--native`); the Q4_K_M coders by llama-server b11192 behind the same gateway. |

## The catalogue (`sagiml/catalog.json`)

| id | role | size | engine | sources |
|---|---|---|---|---|
| bonsai-8b | chat (default) | 1.16 GB | native | PYTHAI/Bonsai-8B-gguf-fork |
| ternary-bonsai-8b | chat | 2.31 GB | native | PYTHAI/Ternary-Bonsai-8B-gguf-fork |
| bonsai-4b | chat | 0.57 GB | native | prism-ml/Bonsai-4B-gguf |
| bonsai-1.7b | chat (small machines) | 0.25 GB | native | prism-ml/Bonsai-1.7B-gguf, browseML/models |
| qwen2.5-coder-1.5b | coder (default) | 1.12 GB | llama-server | Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF |
| qwen2.5-coder-7b | coder | 4.68 GB | llama-server | Qwen/Qwen2.5-Coder-7B-Instruct-GGUF |
| **mindx-gen39** (optional) | chat | 0.27 GB | native | converted from PYTHAI/mindXascension by `bankml convert` |

All are Apache-2.0. **Choice:**
- `chat` is bonsai-8b when its weights fit in 70 % of memory, and bonsai-1.7b otherwise.
- `coder` is qwen2.5-coder-1.5b.
- `SAGIML_CHAT` / `SAGIML_CODER` name another model.
- **mindx-gen39 is optional:** it is chosen only by name.

**mindx-gen39** is mindX's own generation 39: SmolLM2-135M plus its LoRA, merged by mindXtrain. sAGIML downloads
its pinned safetensors into a folder named `mindx-gen39` (the GGUF's `general.name`, and so its pin, depends on
that name) and runs `bankml convert`. The result is kept only if it hashes to the pin, `6b64c748…`, and the
downloaded sources are deleted afterwards. The conversion needs about twice the model's size free, plus the
1.5 GB margin. It is a tiny
lineage model, not a general assistant: on 2026-12-11 it served behind its pin, with its sha in the receipt, and
answered "Who are you?" with an empty reply.

## The selfcoder's own model

Serve a coder on a second port and name it. Each gateway gets its own engine address: 18093 uses bankML's
default 18092, and any other port P uses P + 100, so a coder on 18094 runs its engine on 18194. Set `--upstream`
to choose another.

```bash
python -m sagiml fetch qwen2.5-coder-1.5b
python -m sagiml serve qwen2.5-coder-1.5b --listen 127.0.0.1:18094
SAGI_CODER_URL=http://127.0.0.1:18094    # in .env: Mind.coder() uses it before any provider model
```

## What sAGIML refuses

- a file whose size or sha256 differs from the pin, from any source (deleted, never served);
- a source that no longer lists the pinned bytes at the pinned revision, or is not under an OSI licence. This
  is checked for every source:
  - Hugging Face models and the mindXascension dataset by their licence tag at the revision;
  - browseML/models by the model's own licence file at the pinned commit;
- a download that would leave less than 1.5 GB of disk, or weights over 70 % of memory;
- overwriting an existing pin for different bytes;
- signalling a pid that is no longer a `bankml serve` process (a stale pid file is only removed);
- the `review` role. No catalogue model passed cryptoAGI/sagi's carrier test: Bonsai-8B (2026-09-26) and
  Ternary-Bonsai-8B (2026-11-25) were graded REJECT for review duty.

## Where things live

| what | default | override |
|---|---|---|
| downloads | `~/.local/share/sagiml/models` | `SAGIML_MODELS` |
| pins (shared with bankML) | `~/.local/share/bankml/forks` | `SAGIML_FORKS` |
| copies already on the machine | bankML's `.models`, Savante on Bonsai, browseML/models | `SAGIML_SEARCH` (path list) |
| bankml / llama-server | `~/cryptoAGI/bankml/target/release/bankml`; llama.cpp b11192 | `BANKML_BIN`, `BANKML_LLAMA_SERVER` |

## Checked on this machine (2026-12-11)

- Four models found locally and hashed to their pins: bonsai-8b, ternary-bonsai-8b, bonsai-1.7b, mindx-gen39.
- `serve bonsai-1.7b` came up behind its pin. sAGI's `LocalEngine` answered "2 + 3 = 5.", and the receipt's
  `model_sha256` was the pin (`3d7c6c90…`).
- The models are never committed to the repository (they carry their own licences on Hugging Face).
