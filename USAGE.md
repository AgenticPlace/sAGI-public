# Using sAGI

Install first: `./install.sh` (see [docs/install.md](docs/install.md), which explains how to choose between local
models, Ollama and a cloud key). Then start it from the repo root:

```bash
.venv/bin/python run.py      # → http://localhost:8081
```

## Quick reference

| to | do |
|---|---|
| start | `.venv/bin/python run.py`, then open http://localhost:8081 |
| ask | type and press Enter |
| change sAGI | "change the background to deep blue", "add a clock to the header" |
| speak as a persona | the persona menu, or `SAGI_PERSONA=suntsu` in `.env` |
| switch model | the model menu |
| answer from your own machine | `python -m sagiml fetch bonsai-8b && python -m sagiml serve bonsai-8b`, then set `SAGI_ENGINE_URL` |
| undo self-edits | ⚙ → **⤺ state0** |
| check a THOT manifest | `python -m thot verify personas/savante/savante.thot.json --root personas/savante` |
| a Savante review | in Claude Code: "a savante review of <change>" |

## The screen

```
┌ sAGI  self-modifying AGI ─────────── tokens · in · out · total   [model ▾]  ◐  ⚙ ┐
│                                                                                 │
│   conversation (streamed, with a collapsible "reasoning" section)               │
│                                                                                 │
└ ⋯  [ ask, or tell sAGI to change itself… ]                      ➤   ⟳   ■ ───────┘
```

| control | does |
|---|---|
| **tokens** | live token usage, read from the provider |
| **model ▾** | switch model. For Ollama this is the live list from the daemon (including `gpt-oss:120b-cloud` with a cloud key); on a local engine it is the served model |
| **persona ▾** | who the engine speaks as: `sAGI` (the engine itself), `savante`, `suntsu`, `jaimla`, `luvai`, the boardroom… |
| **◐** | dark / light |
| **⚙** | open the admin drawer |
| **➤ ⟳ ■** | send · regenerate the last prompt · stop rendering |

## Asking questions

Type and press Enter. Answers stream in. If the model reasons in `<think>` tags, the reasoning collapses into a
**reasoning** section above the answer.

## Asking sAGI to change itself

Use a change verb plus a part of the app:

```
change the background to a deep blue gradient
make the font larger
add a clock to the header
rewrite body/aisdk.py to show message timestamps in seconds
```

sAGI chooses a file:
- **appearance** words (background, colour, theme, font, palette, css) → `body/theme.py`;
- **reasoning** words (mind, reason, classify, answer, route) → `body/mind.py`;
- anything else → `body/ui.py`;
- or the exact file, if you name it as `body/<file>.py`.

There are three outcomes:
- ✅ **applied**: you see the diff and the commit, and the page reloads with the change;
- ⏸️ **needs approval**: the edit reaches for a new capability, so open ⚙ → self-modification to approve or
  reject it;
- ↩️ **rejected & rolled back**: the reason is shown and nothing changed.

> **Known quirk** (finding F3 in [docs/index.md](docs/index.md)): some ordinary requests, such as "write the
> text of a poem" or "show me the code for X", are mistaken for self-edit requests. Until that's fixed, rephrase
> them ("could you write a poem…", "what does quicksort look like in Python?") or turn self-coding off while
> chatting.

## Speaking as a persona

sAGI is the engine, and a persona is who it speaks as. Choose one in the persona menu, or set `SAGI_PERSONA` in
`.env` to choose it at start. There are 17:

| persona | for |
|---|---|
| savante | evidence-first review: verdicts APPROVE / APPROVE_WITH_CONDITIONS / REJECT / DEFER |
| draiml | open healthcare consultation (information, not diagnosis). The engine runs drAIML's triage first, its modes (`DRAIML_MODE`: general, physiotherapy, psychotherapy) and audience (`DRAIML_AUDIENCE`), and its disclaimer; self-edits are off while it consults |
| suntsu | the DAIO's strategist: terrain, position, cost and retreat for every directive; warlord in dictator mode, Doctrine Gate in council |
| ceo, cfo, ciso, clo, coo, cpo, cro, cto | the DAIO boardroom, one seat each |
| jaimla, luvai | the machine-learning agent; the LUV translator |
| bankml, browseml, mindx, mindx-web | the engines and mindX speaking as themselves |

The persona changes the voice and the focus, never the rules. Self-edits always run as the engine, and recovery,
storage and honesty apply to every persona. Choose `sAGI` to go back. See [docs/personas.md](docs/personas.md).

## The admin drawer (⚙)

| control | does |
|---|---|
| **remember** | memory master. On: each applied edit is recorded in the gitmind ledger and backed up as a bundle. Off: nothing new is remembered |
| **self-coding** | the kill switch. Off: sAGI won't edit itself at all |
| head · state0 · release · self-rollbacks | where the code is now, the anchor, the release floor, and how often sAGI rolled itself back |
| **backup** | bundle the whole repo now |
| **restore local** | rebuild the repo from the newest local bundle (hard reset) |
| **⤺ state0** | return to the current release, undoing self-edits (on a `sagi/restore-*` branch; asks to confirm) |
| **.history** | recent states. Click one to jump there (refused if it's older than the release). Use the switch to forget or remember it |
| **self-modification** | edits waiting for approval, with their diffs |
| **journal** | the last 10 outcomes |

Recovery is safe from v0.0.6 on (ROADMAP step 1):
- **state0 follows the release.** On start, and before ⤺ state0, the anchor moves up to the newest `vX.Y.Z` tag
  in your history. Returning to state0 undoes your self-edits but keeps every released file.
- **Nothing older than the release.** A `.history` jump or a restore to a commit older than the current release
  is refused, and the reason is shown.
- **master never moves.** Hard resets happen on a `sagi/restore-<sha>` branch; switch back with
  `git checkout master`.

## Recovering by hand

```bash
git log --oneline -10                  # find the last good commit
git checkout <sha> -- body/            # restore only the body
git checkout master                    # leave a sagi/restore-* branch
git reset --hard "$(git describe --tags --abbrev=0)"   # or return to the newest release (discards local self-edits)
```

Every self-edit is its own commit, so `git revert <sha>` undoes exactly one.

## Choosing a provider

- **Your own machine, with sAGIML** (recommended): verified Hugging Face models served by bankML, with a receipt
  on every answer.

  ```bash
  python -m sagiml choose            # the model that fits this machine (bonsai-8b, or bonsai-1.7b on small machines)
  python -m sagiml fetch bonsai-8b   # finds it on the machine or downloads it; either way verified against its pin
  python -m sagiml serve bonsai-8b   # prints SAGI_ENGINE_URL=…; put that in .env and restart sAGI
  python -m sagiml stop              # when you are done
  ```

  Other choices: `ternary-bonsai-8b` (better answers, larger), `bonsai-4b`, and `mindx-gen39` (optional: mindX's
  own tiny lineage model, used only when you name it). The selfcoder can have its own coder model:
  `qwen2.5-coder-1.5b` with `SAGI_CODER_URL`. See [docs/sagiml.md](docs/sagiml.md).
- **Another local engine** (mistral.rs, or bankML started by hand): set `SAGI_ENGINE_URL`. See
  [docs/local-engine.md](docs/local-engine.md).
- **Local Ollama** (no key): `ollama serve`, then `ollama pull <model>`.
- **Cloud**: put a key in `.env` (`OLLAMA_API_KEY`, `OPENAI_API_KEY`, `GROQ_API_KEY`, `TOGETHER_API_KEY`,
  `ANTHROPIC_API_KEY`) and restart.

## Storing information beyond the machine

By default nothing leaves your machine. To give sAGI permanent or long-term storage, name the services in `.env`:
`SAGI_STORAGE=arweave,lighthouse` (Arweave for permanent records, Filecoin through Lighthouse for archives), plus
each service's key. Pinata and NFT.Storage are also available. Arweave is public and permanent, so never store
secrets there. See [docs/storage.md](docs/storage.md).

## Using an NVIDIA GPU

`python -m modules.nvidia` shows whether this machine can use the cuTile path (an NVIDIA GPU, CUDA 13.x and
NVIDIA's `tileiras`). See [docs/nvidia.md](docs/nvidia.md).

## Checking a THOT manifest

Every persona has a THOT manifest: its name is a content address (a CID), and anyone can check it offline.

```bash
python -m thot verify personas/savante/savante.thot.json --root personas/savante    # VERIFIED bafkrei…
python tools/bind_personas.py --check                                               # all sAGI-bound manifests
python -m thot inft-plan personas/suntsu/suntsu.thot.json --root personas/suntsu    # an unsigned iNFT plan only
```

`inft-plan` never signs or sends anything; minting stays the operator's decision. See [docs/thot.md](docs/thot.md).

## Asking Savante for a review

In Claude Code, in this checkout, ask for "a savante review of <change>". The bundled sAGI skill returns
FINDINGS, a VERDICT, CONDITIONS and RISKS WATCHED. Savante as a persona (`SAGI_PERSONA=savante`) speaks in the
same voice, but a release verdict needs a capable carrier. The local Bonsai models were graded REJECT for review
duty, so on them Savante can only advise. See [docs/savante-bonsai.md](docs/savante-bonsai.md).
