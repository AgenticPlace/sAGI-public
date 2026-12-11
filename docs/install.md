# Installing sAGI

sAGI runs from its git checkout. It commits its own self-edits, so it needs a git repository. Install once, then
choose what it answers from: your own machine (path A), a local Ollama (path B), or a cloud key (path C). You can
switch later by editing `.env`.

## 1. Prerequisites

| need | check |
|---|---|
| Python ≥ 3.10 | `python3 --version` |
| git | `git --version` |
| access to the repository | AgenticPlace/sAGI-public is public |
| about 200 MB for the venv | more for local models: 0.25 GB (Bonsai-1.7B) to 1.16 GB (Bonsai-8B) |

## 2. Install

```bash
git clone https://github.com/AgenticPlace/sAGI-public.git && cd sAGI-public
./install.sh                    # core: .venv, requirements, .env
./install.sh --dev --storage    # optional extras: tests (pytest), the Arweave signer (cryptography)
```

`install.sh` does the following:
1. checks Python and git;
2. creates `.venv/` and installs `requirements.txt`, plus each extra you name;
3. copies `.env.example` to `.env` if there is none (it never overwrites yours);
4. reports whether Ollama is installed;
5. runs an import smoke test;
6. tells you which **local model** sAGIML would use on this machine and whether **bankml** is built.

To use another interpreter: `PYTHON=python3.12 ./install.sh`.

The last lines look like this:

```
sAGI 1.0.1 installed
local model for this machine: bonsai-8b (1.16 GB) — fetch with: .venv/bin/python -m sagiml fetch bonsai-8b
bankml: not built — see docs/install.md (path A) to answer from local models
run:  .venv/bin/python run.py   →  http://localhost:8081   (guide: docs/install.md, USAGE.md)
```

## 3. Choose what sAGI answers from

### Path A: entirely on your machine (sAGIML + bankML)

Nothing leaves the machine, and every answer carries a receipt naming the exact model bytes.

```bash
# once: build bankML (Rust; github.com/cryptoAGI/bankml)
git clone https://github.com/cryptoAGI/bankml ~/cryptoAGI/bankml
(cd ~/cryptoAGI/bankml && cargo build --release --bin bankml)

# a model, verified against its Hugging Face pin (or found already on the machine)
.venv/bin/python -m sagiml choose                 # which model fits this machine
.venv/bin/python -m sagiml fetch bonsai-8b        # or bonsai-1.7b on a small machine
.venv/bin/python -m sagiml serve bonsai-8b        # prints SAGI_ENGINE_URL=http://127.0.0.1:18093
```

Put the printed line in `.env` (`SAGI_ENGINE_URL=http://127.0.0.1:18093`), then run sAGI. [sagiml.md](sagiml.md)
covers:
- the catalogue;
- the optional mindx-gen39;
- the selfcoder's own coder model;
- everything sAGIML refuses.

Other OpenAI-compatible engines (mistral.rs) are in [local-engine.md](local-engine.md).

### Path B: a local Ollama

```bash
# install from https://ollama.com, then:
ollama pull llama3.2
```

Leave `SAGI_ENGINE_URL` empty. sAGI finds the daemon at `http://localhost:11434` and lists its models.

### Path C: a cloud provider

Put one key in `.env` and restart:

```
OLLAMA_API_KEY=      # Ollama Cloud, e.g. gpt-oss:120b-cloud in the model menu
OPENAI_API_KEY=
GROQ_API_KEY=
TOGETHER_API_KEY=
ANTHROPIC_API_KEY=   # also: .venv/bin/pip install "ezagi[anthropic] @ git+https://github.com/easyGLM/ezAGI.git"
```

**The order sAGI tries:** the local engine (`SAGI_ENGINE_URL`) if it answers, then the cloud providers, then local
Ollama.

## 4. Run and check

```bash
.venv/bin/python run.py         # → http://localhost:8081  (run it from the repo root)
```

| check | expect |
|---|---|
| the log | `gitmind active; state0 = <sha>` (the newest release tag) |
| the page | the sAGI console, a model in the model menu, and a persona menu (`sAGI` = the engine itself) |
| ask "what are you?" | an answer from the provider you chose; on path A, a bankML receipt is kept for each answer |
| tests (with `--dev`) | `.venv/bin/python -m pytest -q tests` passes (the Arweave tests skip without `--storage`) |

## 5. Options in `.env`

| setting | what |
|---|---|
| `SAGI_ENGINE_URL`, `SAGI_ENGINE_MODEL`, `SAGI_ENGINE_KEY` | a local OpenAI-compatible engine (path A) |
| `SAGIML_CHAT`, `SAGIML_CODER` | pick a catalogue model instead of the default (`mindx-gen39` only when named) |
| `SAGI_CODER_URL` | a second local engine for the selfcoder, e.g. `python -m sagiml serve qwen2.5-coder-1.5b --listen 127.0.0.1:18094` |
| `SAGI_PERSONA` | who the engine speaks as: `savante`, `suntsu`, `jaimla`, … (see [personas.md](personas.md)); empty = sAGI |
| `SAGI_PORT` | the port to serve on (default 8081) |
| `SAGI_HOST` | the address to listen on (default `127.0.0.1`, this machine only). `0.0.0.0` offers the UI to your network: anyone who reaches it can ask sAGI to change its own code |
| `SAGI_SHOW_BROWSER` | `1` opens a browser window at start; default off |
| `SAGI_PROMPT` | another default system prompt file instead of `sAGI.prompt` |
| `SAGI_STORAGE`, plus a key per service | storage beyond the machine, off by default (see [storage.md](storage.md)) |

`.env` is gitignored. Never commit it, and never put a key in a persona, a prompt, or anything stored on Arweave.

## 6. Install by hand (without the script)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt          # + requirements-dev.txt / requirements-storage.txt
cp .env.example .env
```

| requirement | why |
|---|---|
| `nicegui>=1.4.29,<2` | the easyAGI frontend (1.4.x API; 2.x is a separate migration) |
| `python-dotenv` | `.env` |
| `httpx`, `aiohttp` | provider HTTP, Ollama streaming, the local engine |
| `ezagi` (git, pinned) | `webmind`: providers and the model menu |
| `gitmind` (git, pinned) | state0, the transition ledger, bundles, rollback |

ezAGI and gitmind are pinned to commits. Move a pin deliberately and retest. To develop against sibling
checkouts, use `.venv/bin/pip install -e ../ezAGI -e ../gitmind`. sAGI runs from its checkout, not from an
installed wheel; the wheel exists for packaging checks only.

## 7. Upgrade

```bash
git fetch --tags && git checkout master && git pull
./install.sh                     # picks up new requirements; your .env is kept
```

Releases are tags (`git tag -l 'v*'`). gitmind's state0 follows the newest one, and sAGI refuses to roll back to
anything older. Recovery runs on `sagi/restore-*` branches and never moves `master`.

## 8. Uninstall

1. Stop `run.py` (Ctrl-C), and any server sAGIML started (`.venv/bin/python -m sagiml stop`).
2. Delete the checkout.
3. Downloaded models are in `~/.local/share/sagiml/models`. Pins are in `~/.local/share/bankml/forks`, which
   bankML shares, so keep that folder if you use bankML.

## 9. Troubleshooting

| symptom | fix |
|---|---|
| `ModuleNotFoundError: webmind` | the ezAGI install failed: rerun `.venv/bin/pip install -r requirements.txt` and read the error |
| `gitmind not active` in the log | sAGI runs without state0/rollback: install gitmind and run from a git checkout |
| empty model menu | no provider answered: on path A run `python -m sagiml serve …` and check `SAGI_ENGINE_URL`; on path B run `ollama serve`; on path C check the key |
| `sagiml fetch` refuses | it says why: the disk margin (1.5 GB kept free), memory (weights over 70 % of RAM), or the source no longer publishes the pinned bytes. Choose a smaller model (`bonsai-1.7b`) or free some space |
| `sagiml serve` waits a long time | bankml hashes the whole model before it opens the port, and the 8B takes longer. See `~/.local/share/sagiml/serve-<id>.log` |
| `bankml is not built` | build it (path A), or set `BANKML_BIN` to the binary |
| port 8081 in use | stop the other process; the port is set in `kernel/runtime.py` |
| a self-edit broke the UI | it auto-reverts; if not, use admin → **return to state0**, or `git checkout -- body/` |
| Arweave tests skipped | install the extra: `./install.sh --storage` |
