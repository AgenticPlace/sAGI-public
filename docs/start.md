# Your first fifteen minutes with sAGI

A path for a newcomer, from a clean machine to a working sAGI that answers from your own computer. Each step
says what you should see. The screenshots were taken on 2026-12-11 on a 6 GB laptop with no GPU in use.

## 1. Get the code

```bash
git clone https://github.com/AgenticPlace/sAGI-public.git && cd sAGI-public
```

You need Python ≥ 3.10 and git.

## 2. Install

```bash
./install.sh --dev
```

You should see `sAGI 1.0.1 installed`, followed by the local model chosen for your machine and whether bankML is
built. Full details are in [install.md](install.md).

## 3. Give sAGI a model on your own machine

```bash
# once: bankML, the engine that serves verified models (Rust)
git clone https://github.com/cryptoAGI/bankml ~/cryptoAGI/bankml
(cd ~/cryptoAGI/bankml && cargo build --release --bin bankml)

.venv/bin/python -m sagiml choose                  # e.g. bonsai-8b (or bonsai-1.7b on a small machine)
.venv/bin/python -m sagiml fetch bonsai-1.7b       # 248 MB, checked against its Hugging Face pin
.venv/bin/python -m sagiml serve bonsai-1.7b       # → "env": "SAGI_ENGINE_URL=http://127.0.0.1:18093"
```

Put `SAGI_ENGINE_URL=http://127.0.0.1:18093` in `.env`. If you prefer not to run models locally, use Ollama or a
cloud key instead ([install.md](install.md), paths B and C).

## 4. Start sAGI

```bash
.venv/bin/python run.py          # → http://localhost:8081
```

![sAGI on first start](img/sagi-start.png)

From left to right, the header shows:
- the token meter;
- the **model** in use (here `Bonsai-1.7B-Q1_0.gguf`, served by bankML);
- the **persona** menu (`sAGI` means the engine itself);
- dark mode;
- the admin drawer (⚙).

## 5. Ask something

Type a question and press Enter:

![sAGI answering from a local model](img/sagi-answer-local.png)

That answer came from a 1-bit model on the laptop's CPU. bankML kept a receipt naming the exact model bytes. The
token meter shows what the answer cost.

## 6. Speak as a persona

Open the persona menu and pick one, or start with `SAGI_PERSONA=<name>` in `.env`. For example:

- **savante**: review against evidence, with verdicts;
- **suntsu**: strategy for the DAIO boardroom;
- **draiml**: health information. The engine runs drAIML's own safety rules: triage first, then the
  disclaimer, and no self-edits during a consultation.

![drAIML in sAGI: the triage banner comes first](img/sagi-draiml-triage.png)

Read the answer above critically. The banner and the disclaimer come from the engine. The advice came from a
1.7B model and was poor, so use a capable model for anything that matters. See
[reviews/drAIML-ui.md](reviews/drAIML-ui.md).

## 7. Ask sAGI to change itself

Choose `sAGI` in the persona menu, then type, for example, `make the font larger`. sAGI writes the edit,
validates it, checks that it can still take an input and show a response, critiques it, and only then commits
it. You see one of three outcomes:
- **applied**, with the diff;
- **needs approval**, in ⚙;
- **rejected & rolled back**, with the reason.

On a small local model, rejections are common: that is the safety net working. To undo every self-edit, open
⚙ and choose **⤺ state0**.

## 8. Check something for yourself

```bash
.venv/bin/python -m thot verify personas/savante/savante.thot.json --root personas/savante   # VERIFIED bafkrei…
.venv/bin/python -m sagiml status --hash                                                     # models vs their pins
.venv/bin/python -m pytest -q tests                                                          # the test suite
```

## 9. Stop

Press Ctrl-C in the terminal running `run.py`; `kill <pid>` (SIGTERM) works too. sAGI stops within a second
and frees its port. Then stop the model server with `.venv/bin/python -m sagiml stop`. sAGI listens on this
machine only (`127.0.0.1`) and opens no browser window. Set `SAGI_SHOW_BROWSER=1` to have it open one, and
`SAGI_PORT` to change the port.

## Where next

| to | read |
|---|---|
| use sAGI day to day | [USAGE.md](../USAGE.md) |
| choose and serve models | [sagiml.md](sagiml.md) |
| personas, THOT, iNFT (optional) | [personas.md](personas.md), [thot.md](thot.md) |
| how it works | [TECHNICAL.md](../TECHNICAL.md), [architecture.md](architecture.md) |
| what comes next | [ROADMAP.md](../ROADMAP.md) |
| for AI agents | [llms.txt](../llms.txt) |
