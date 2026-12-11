# sAGI on a local Rust engine

sAGI can run on an inference engine on your own machine instead of a cloud provider or Ollama. Any engine that
serves the OpenAI-compatible `/v1` API works. Two Rust engines are documented here.

| engine | what it is | why choose it |
|---|---|---|
| **bankML** ([cryptoAGI/bankml](https://github.com/cryptoAGI/bankml)) | a zero-dependency Rust runtime for 1-bit (Q1_0) and ternary (Q2_0_g64) GGUF models, bit-exact against llama.cpp b11192 | runs the Bonsai models Savante uses, on an ordinary CPU; verifies the model's sha256 before it serves; **a receipt on every answer**; also serves Ollama's API. The recommended engine, and the base of the [standard delivery](../ROADMAP.md#step-6-the-sagi-standard-delivery) |
| **mistral.rs** (fork [minaiml/mistral.rs](https://github.com/minaiml/mistral.rs)) | a general Rust LLM engine: GGUF, quantisation, OpenAI- and Anthropic-compatible serving | broader model support (Qwen, Gemma, Llama …) and GPUs |

*llama-rs (rustformers, later `llm`) was the first quick Rust rewrite of llama. It is archived upstream and has
no HTTP server, so sAGI can't use it directly; bankML and mistral.rs fill that role.*

## Turn it on

Put the engine's address in `.env` and restart sAGI:

```
SAGI_ENGINE_URL=http://127.0.0.1:18093   # bankml serve; mistral.rs uses :1234
SAGI_ENGINE_MODEL=                       # optional: otherwise the first id from /v1/models
SAGI_ENGINE_KEY=                         # optional bearer token
```

If the engine answers, sAGI uses it, and the header's model picker shows the engine's models. If it doesn't
answer, sAGI falls back to the usual providers (cloud keys, then local Ollama). The token meter, streaming,
stop / regenerate and the self-coding loop all work unchanged. With bankML, the last answer's receipt is
available as `ctx.mind.chatter.last_receipt`.

## bankML

```bash
git clone https://github.com/cryptoAGI/bankml && cd bankml
cargo build --release --bin bankml            # zero crates; Rust pinned in rust-toolchain.toml

# a small 1-bit model (248 MB) and its pin; or Bonsai-8B / Ternary-Bonsai-8B (docs/savante-bonsai.md)
target/release/bankml serve Bonsai-1.7B-Q1_0.gguf --fork Bonsai-1.7B-Q1_0.gguf.FORK.json \
    --native --listen 127.0.0.1:18093 --ctx 2048
```

`serve` hashes the whole model and checks it against the pin before it opens a port. It binds to loopback, and it
requires a loopback `Host` header, which sAGI sends. bankML's own install script (`./install.sh` in its repo)
fetches models and pins for you. See its `docs/usage.md`.

Measured on the development laptop with Bonsai-1.7B Q1_0 through sAGI's `LocalEngine`: an 18-chunk streamed
answer in 3.9 s, with usage counted (35 in / 19 out) and a receipt attached.

## mistral.rs

```bash
cargo install --git https://github.com/minaiml/mistral.rs mistralrs-cli   # build the fork (binary: mistralrs)
# or upstream's prebuilt binary: curl -fsSL https://mistralrs.dev/install.sh | sh
mistralrs serve -f /path/to/model.gguf                                     # → http://localhost:1234/v1
```

Then set `SAGI_ENGINE_URL=http://localhost:1234`.

## How it fits

```
sAGI (body/mind.py) ──► body/local_engine.LocalEngine ──► POST {SAGI_ENGINE_URL}/v1/chat/completions (SSE)
                                                       └─► GET  {SAGI_ENGINE_URL}/v1/models
```

`LocalEngine` subclasses webmind's `BaseChatter` (`body/local_engine.py`), and `tests/test_local_engine.py`
checks it against a fake server. The same bankML engine on :18093 is what a dmind worker serves through
(`dmindrs worker --engine http://127.0.0.1:18093`), so one local engine can both answer sAGI and contribute
compute. That is the shared base of the standard delivery.
