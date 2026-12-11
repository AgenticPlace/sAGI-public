# sAGI — technical reference

How sAGI works, module by module. For the ideas behind it, read [EXPLANATION.md](EXPLANATION.md). For day-to-day
use, read [USAGE.md](USAGE.md). The full file map and code findings are in [docs/index.md](docs/index.md).

## Stack

| layer | what |
|---|---|
| language | Python ≥ 3.10 (tested on 3.12) |
| UI | NiceGUI 1.4.x (FastAPI + Vue/Quasar), served on `:8081` |
| LLM providers | a local Rust engine via `body/local_engine.py` (bankML or mistral.rs, any OpenAI-compatible `/v1`), or `webmind` from [easyGLM/ezAGI](https://github.com/easyGLM/ezAGI): Ollama (local or cloud), OpenAI, Groq, Together, Anthropic |
| memory / rollback | [gitmind](https://github.com/Professor-Codephreak/gitmind) on top of git |
| personas | `personas/` (registry + loader): the identities the engine can carry; `SAGI_PERSONA` |
| oversight | Savante (`.claude/` skill + charter) and the Savante-on-Bonsai local runtime (`savante/`) |

## The two layers

```
kernel/  PROTECTED   runtime · invariant · selfcoder · sandbox · governor · rollback · journal · gitmind_bridge · paths
body/    MUTABLE     ui · mind · theme · aisdk · local_engine · prompts/ · sandbox_target
```

The self-coding loop can write only inside `body/`. `kernel.sandbox.resolve_body_target` resolves the real path
of any target and raises `SandboxViolation` unless it is a `.py` file inside `body/`. That blocks `../`, absolute
paths and symlink escapes. The kernel is changed only by people, through ordinary commits.

## The invariant

sAGI must always be able to **take an input and show a response**. `kernel/invariant.py` turns that into a
contract per file, checked by importing the candidate in isolation:

| file | must expose |
|---|---|
| `body/ui.py` | `render(ctx)`: a function taking at least one positional argument |
| `body/mind.py` | class `Mind` with callable `answer` and `classify` |
| `body/theme.py` | `apply()` |
| any other body file | must import cleanly |

`ui.py` also guards itself at runtime. It wraps `theme.apply()` in `try`, and if `aisdk.ChatKit` fails to mount it
falls back to `_fallback_chat`, a minimal input → answer surface.

## The Context API (`kernel.runtime.Context`)

`render(ctx)` receives a context object whose attribute names are part of the protected API:

| attribute | type | use |
|---|---|---|
| `ctx.mind` | `body.mind.Mind` | `answer(prompt, on_token)`, `classify(prompt)`, `models()`, `set_model(name)`, `coder()` |
| `ctx.selfcoder` | `SelfCoder` or `None` | `run(prompt)` → outcome dict; `remember`, `auto_backup`, `threshold` |
| `ctx.governor` | `Governor` or `None` | `enabled` (kill switch), `pending`, `render_approvals()` |
| `ctx.journal` | module or `None` | `recent(n)` |
| `ctx.gitmind` | `gitmind_bridge` module or `None` | `report()`, `history()`, `backup_sync()`, `restore_from_local()`, `return_to_state0()`, `change_state(sha)`, `set_forgotten()` |
| `ctx.request_reload` | callable | hot-reload `body.mind` + `body.ui`, then reload the page |

The subsystems load in a tolerant way. If gitmind or the selfcoder fails to import, the attribute stays `None` and
chat still works.

## Request flow

1. `kernel.runtime.index()` serves `/` and calls `body.ui.render(ctx)`. The lookup goes through the module
   attribute, so hot-reloads take effect.
2. `aisdk.ChatKit.send()` takes the text and calls `Mind.classify(q)`.
3. **normal**: `Mind.answer(q, on_token)` runs in an executor thread. Tokens cross to the event loop through an
   `asyncio.Queue`, and `_render` redraws the markdown, splitting out any `<think>` reasoning. **stop** halts
   rendering; **regenerate** reruns the last prompt.
4. **self_modify**: `SelfCoder.run(q)` runs the pipeline in an executor thread (next section). The result shows
   as *applied* (with the diff), *needs approval*, or *rejected & rolled back*. When an edit is applied,
   `ctx.request_reload()` runs.

`Mind.answer` prepends the system prompt as `"{system}\n\nUser: {q}\n{speaker}:"`, where the speaker is the
active persona's name or `sAGI`. The engine prompt (`Mind.engine_system`) is `sAGI.prompt` (protected, outside
`body/`; `SAGI_PROMPT` names another file) followed by the operator's addendum `body/prompts/system.md` (the sandbox
limits self-edits to `.py`) (HTML comments stripped). `Mind.system` is the engine prompt plus, when a persona is
active, its section from `personas.prompt_for(name)`: the persona's own `system_prompt`, or one built from its
boardroom fields. The selfcoder gives the coder model the engine prompt only: self-edits are the engine's work,
never a persona's.

## The self-modification pipeline (`kernel/selfcoder.py`)

```
kill switch on?            no  → refuse
pick target                body/<path>.py named in the prompt
                           | appearance words → theme.py | mind/reason/classify/answer/route → mind.py | else ui.py
generate                   coder model + system.md + prompts/codegen.md → strip ``` fences
static gates               non-empty, changed, ≤ 256 KiB, compiles
isolated validation        write data/iterations/<stem>_<ms>.py → import in a throwaway module → invariant.check
critique                   prompts/critique.md → FINAL_SCORE ≥ 0.6 (if unparseable: pass)
governor                   new capability pattern (os/subprocess/socket/eval/exec/http/file-write)?
                           yes → approval queue (admin drawer) · no → apply
apply                      backup data/backups/<file>.<ms>.bak → write live → re-import the live file
                           fail → restore original · ok → git commit (only that path) → journal
                           remember on → gitmind snapshot (+ bundle backup if auto_backup)
```

`Mind.coder()` prefers a coding-capable model on the active provider (names containing `coder`, `code`,
`gpt-oss`, `deepseek` or `qwen`). Otherwise it uses the chat model.

The outcome dict holds `applied`, `target`, `commit` and `diff`, or `pending_approval`, or `applied: False`
with a `reason`.

## Governor (`kernel/governor.py`)

- `enabled`: the kill switch. When off, the pipeline returns immediately.
- `classify_change(original, candidate)` returns `"approval"` if the candidate matches a risk pattern the
  original didn't: `import os|subprocess|socket|shutil`, `subprocess.`, `os.system`, `os.popen`, `eval(`,
  `exec(`, `__import__(`, `shutil.rmtree`, `socket.`, `requests.`, `httpx.`, `urllib`, or `open(..., 'w'|'a')`.
- Pending edits are held in memory. **approve** runs `_apply`; **reject** journals `rejected_by_human`.

## Memory and rollback

| mechanism | where | scope |
|---|---|---|
| file backup | `data/backups/*.bak` | the edited file, before each write |
| path-scoped commit | git | one commit per applied self-edit (`sAGI self-edit: <file>`) |
| journal | `data/journal.jsonl` | every applied / rejected / pending / human-rejected edit |
| transition ledger | `.gitmind/ledger.jsonl` | every state change: advance / rollback / reset |
| bundles | `.gitmind/backups/*.bundle` | the whole repo (`git bundle --all`), newest 3 kept |
| forget list | `data/forgotten.json` | commits switched off in `.history` |
| state0 | git tag `state0` | the genesis anchor; **⤺ state0** hard-resets to it |

Everything in `data/` and `.gitmind/` is gitignored, so it survives resets: the code moves and the memory stays.
See [docs/gitmind.md](docs/gitmind.md).

### Recovery safety (v0.0.6)

`kernel/gitmind_bridge.py` puts a floor under every hard reset:

| function | rule |
|---|---|
| `release_tag()` / `release_sha()` | the newest `v[0-9]*` tag reachable from HEAD |
| `mark_state0()` | with no anchor, anchor at the release (or HEAD). When the release is newer than state0, move state0 up to it. `force=True` anchors at HEAD |
| `guard_target(sha, allow_pre_release=False)` | refuses a target that isn't the release or a descendant of it, and returns the reason |
| `_leave_protected_branch(sha)` | before a hard reset, create a **new** `sagi/restore-<sha>[-n]` branch at HEAD (never reused, so commits on an earlier one survive) and check that HEAD is on it. If the switch fails, nothing is reset |
| `_hard_reset_allowed()` | sets `GITMIND_ALLOW_HARD=1` for one call, then restores the previous value |

`return_to_state0`, `rollback_to`, `change_state` and `restore_from_local` all go through these. The soft path
(`hard=False`, gitmind's `git revert sha..HEAD`) is guarded by the same floor. The old unguarded
`rollback.revert_to` was removed.
`tests/test_recovery.py` checks the rules end to end on a throwaway clone. They fail on v0.0.5 and pass now.

## Hot reload

`Context._reload()` runs `importlib.reload` on `body.mind` and `body.ui`, builds a new `Mind`, re-points the
selfcoder at it, and calls `ui.navigate.reload()`. If the reload raises, the last-good modules keep serving.
`render()` reloads `body.theme` on every page render, so a theme edit shows at once.

## Configuration

| setting | where | default |
|---|---|---|
| local engine | `.env`: `SAGI_ENGINE_URL`, `SAGI_ENGINE_MODEL`, `SAGI_ENGINE_KEY` | unset (used first when set and answering) |
| sAGIML | `SAGIML_CHAT`, `SAGIML_CODER`, `SAGIML_MODELS`, `SAGIML_FORKS`, `SAGIML_SEARCH`; `SAGI_CODER_URL` for the selfcoder | `python -m sagiml choose`; see [docs/sagiml.md](docs/sagiml.md) |
| system prompt | `sAGI.prompt`, or `SAGI_PROMPT` | `sAGI.prompt` + `body/prompts/system.md` |
| persona | `SAGI_PERSONA=<name>` (see `personas/registry.json`), or the persona menu | none: the engine speaks as sAGI |
| storage | `SAGI_STORAGE` (e.g. `arweave,lighthouse`), keys per adapter; `SAGI_STORAGE_BUNDLES=1` to replicate bundles | off; local bundles only. See [docs/storage.md](docs/storage.md) |
| provider keys | `.env` in the repo root (`*_API_KEY`) | none: local Ollama at `http://localhost:11434` |
| port | `kernel/runtime.py` `ui.run(port=8081)` | 8081 |
| critique threshold | `SelfCoder.threshold` | 0.6 |
| max body file | `kernel/sandbox.py` `MAX_FILE_BYTES` | 256 KiB |
| remember / auto-backup / self-coding | admin drawer switches | on / on / on |

## Files on disk

```
VERSION                   release number (kernel.__version__)
data/journal.jsonl        audit log            data/iterations/   candidate files
data/backups/             pre-edit backups     data/forgotten.json  forget list
.gitmind/                 ledger + bundles     .env               provider keys
```

## sAGIML (`sagiml/`)

`sagiml/catalog.json` (`sagiml.catalog/1`) pins seven models to a Hugging Face revision with Hugging Face's LFS
sha256 and size. Six are checked live; mindx-gen39 is optional and converted by `bankml convert`. `fetch`
works as follows:
- it uses a verified local copy if one exists;
- otherwise it re-reads the pin at the source (and the OSI licence), checks disk and memory, downloads with
  resume, and hashes the result;
- it falls back to the next source (browseML/models for Bonsai-1.7B) on any refusal;
- it writes a bankML `FORK.json`.

`serve` starts `bankml serve FILE --fork FORK` (`--native` for Q1_0/Q2_0_g64/F16, `--spawn llama-server` for
Q4_K_M) and waits for `/health`. `Mind.coder()` uses `SAGI_CODER_URL` (`local_engine.coder_from_env`) before any
provider model.

## Personas (`personas/`)

sAGI is the engine; a persona is an identity it carries. `personas/registry.json` (`sagi.persona_registry/1`) lists
each persona: folder, file, kind, source repo@commit, licence, visibility, and where its THOT manifest comes from
(`published` or `sagi`). `personas.names()`, `load(name)` and `prompt_for(name)` read it. `Mind.set_persona(name)`
rebuilds `Mind.system`; `Mind.engine_system` never changes. `tools/bind_personas.py` binds a generation-1
manifest for every `sagi` persona against the commit that holds its bytes, and `--check` verifies them all.
`python -m thot inft-plan` prints an unsigned `issueTHOT4096` / `mintAgent` plan, and nothing is signed or sent.
See [docs/personas.md](docs/personas.md).

## Savante on Bonsai

The same Bonsai models can serve sAGI itself through bankML (see [docs/local-engine.md](docs/local-engine.md)).
`savante/` holds the local oversight runtime: llama.cpp `b11192` serving `Bonsai-8B-Q1_0.gguf` (1-bit) or
`Ternary-Bonsai-8B-Q2_0_g64.gguf` on `127.0.0.1:18092`, plus the Savante page and facet canon. It runs
alongside sAGI and is not wired into the selfcoder. The sAGI engine's carrier test graded Bonsai-8B REJECT for
review duty (2026-09-26), and Ternary-Bonsai-8B too (2026-11-25), so releases are gated on a carrier that passed, not on this runtime. See [docs/savante-bonsai.md](docs/savante-bonsai.md).

## Tests

```bash
pip install -r requirements-dev.txt && python -m pytest -q tests
```

| file | checks |
|---|---|
| `tests/test_recovery.py` | state0 follows the release; ⤺ state0 keeps LICENSE/VERSION/install and leaves master; older jumps refused; the hard-reset flag is scoped |
| `tests/test_local_engine.py` | `LocalEngine` streaming, usage and receipt against a fake `/v1` server; `from_env` |
| `tests/test_core.py` | version rollover, sandbox containment (including a symlink escape), invariant contracts, the governor |
| `tests/test_storage.py` | every storage adapter against a fake server; Arweave ANS-104 items re-verified (RSA-PSS over the deep hash); the size cap; nothing on by default |
| `tests/test_thot.py` | the spec's §5/§7 vectors, refusals before any digest, condition G, the mirrored canon byte for byte with its parent, tampering, bind round trip, rung |
| `tests/test_modules.py` | the NVIDIA detector with and without a (fake) CUDA 13.3 toolkit; the default prompt and `SAGI_PROMPT` |

## Optional modules and services

| path | what | on when |
|---|---|---|
| `modules/nvidia/` | `detect.py` (GPU, CUDA 13.x, `tileiras`, Rust) and `cutile-rs/` (cuTile Rust source). See [docs/nvidia.md](docs/nvidia.md) | run `python -m modules.nvidia` |
| `thot/` | `sagi.thot_manifest/1` (cryptoAGI/sagi spec): `keccak.py`, `manifest.py` (identities, roots, §3a refusals, §8 verify, bind), `python -m thot`. See [docs/thot.md](docs/thot.md) | run `python -m thot verify …` |
| `thirdparty/storage/` | gitmind `Source` adapters: `arweave` (Turbo, ANS-104 signed here), `lighthouse` (IPFS + Filecoin), `pinata`, `nftstorage` (status only) | named in `SAGI_STORAGE` |

`kernel/gitmind_bridge.py` replicates bundles to the storage adapters only when `SAGI_STORAGE_BUNDLES=1`.

## Extending sAGI safely

- **A UI feature:** extend `body/aisdk.py`, or call it from `render(ctx)`. Keep `render(ctx)` and the fallback
  chat.
- **A look:** edit `body/theme.py` and keep `apply()`.
- **Reasoning or routing:** edit `body/mind.py` and keep `Mind.answer` and `Mind.classify`.
- **A new contract:** add it to `kernel/invariant.py` (`_CONTRACTS`), as a human, in a reviewed commit.
- **Blocking work:** run it in an executor and stream through a queue, as `aisdk.ChatKit._stream` does. Never
  block the event loop.
