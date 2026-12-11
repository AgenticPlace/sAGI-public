# RAGE in sAGI: corpora by topic, from information into knowledge

RAGE (Retrieval Augmented Generative Engine) gives a persona evidence from openly licensed corpora. sAGI's
package is `rage/`.

```bash
python -m rage topics                    # topics, pinned sources, licences, refused sources
python -m rage ingest health             # fetch (pinned + verified), index, knowledge record
python -m rage search health "burn on the hand"
python -m rage status
```

**Information** is the published files, pinned in [`rage/sources.json`](../rage/sources.json): a Hugging Face
revision (40 hex), path, size and sha256 for each. A file that does not match its pin is refused.

| topic | sources | licence | passages |
|---|---|---|---|
| `health` (drAIML) | PYTHAI/drAIML-evidence, i-am-mushfiq/FirstAidQA | per source: MIT, Apache-2.0, CC-BY, CC0; CC-BY-4.0 | 48,630 |
| `lineage` (Savante, Jaimla) | PYTHAI/savante-loop, PYTHAI/jaimla-loop | MIT | 46 |

Refused, with the reason kept in the catalogue: datasets with no licence (MedQuAD copies, medalpaca
health_advice, FirstAidInstructionsDataset), a licence given only as "cc", and PYTHAI/mindX-docs ("other",
the operator's call).

**Knowledge** is the verified, indexed corpus and its record, `rage/knowledge/<topic>.json`
(`sagi.rage_knowledge/1`): the sources with sha256 and CID, licences, passage counts, a sha256 over every
passage, and the search standard. Two ingests of the same pins write the same record byte for byte. drAIML
binds `rage/knowledge/health.json` as its THOT facet `x-sagi.knowledge`, so its manifest says what it knows.

**Search** is ragesearch/1's BM25 leg (`rage/ragesearch.py`, vendored unchanged from GATERAGE/ragebar,
Apache-2.0). `rage/index.py` keeps the index in SQLite (69 MiB for `health`), not in memory, and computes the
same scores: `tests/test_rage.py` checks them equal to `ragesearch.BM25` bit for bit, and they were equal
over all 48,630 health passages. A query takes 7–60 ms. There is no stemming: "burned" does not find "burn".

**Where things go:** corpora and indexes in `~/.local/share/sagi/rage/<topic>/` (`SAGI_RAGE_DIR`), never in
the repository. An ingest checks the free disk first (sources × 9 + 400 MiB). Downloads are public files at a
fixed revision; nothing is uploaded. `RAGE_SOURCE_DIR=<dir>` reads already verified files from a folder.

**When necessary:** a persona asks `rage.evidence(topic, query)`. When the topic is not ingested, the answer
says so once and names the command. With `SAGI_RAGE_AUTO=1` the first such question starts the ingest in the
background, and evidence comes from a later answer.

**drAIML** searches the question, the previous statement and the mode's focus words, through every leg that
runs (below), with the words widened as agent mode does. A full model gets drAIML 2.0's EVIDENCE block (6
passages, up to 900 characters each); a small model gets its background notes (2 of 300). The answer ends with
the passages searched and which legs found each one ("words+meaning"). `DRAIML_EVIDENCE=0` turns this off.

## The legs, joined by rank

`rage/fuse.py` runs the legs asked for and joins them with reciprocal rank fusion (k = 60), the ragesearch/1
envelope: every leg reports `ok`, `ms`, `n`, or why it did not run; a leg that fails drops out and the others
answer.

| leg | what | needs |
|---|---|---|
| `bm25` | words: the disk index above | nothing |
| `dense` | meaning: nearest neighbours by cosine over the topic's vectors (`rage/dense.py`) | numpy (`requirements-rage.txt`) and a local Ollama with the embedding model |
| `es` | Elasticsearch's own BM25 (k1 1.2, b 0.75) over a copy of the topic (`rage/es.py`) | `SAGI_ES_URL` (and `SAGI_ES_KEY`, sent as `ApiKey`) |

**The dense leg.** Passages are embedded by Ollama `/api/embed` with **all-minilm** (sentence-transformers
all-MiniLM-L6-v2, Apache-2.0, 45 MB, 384 dimensions; `SAGI_EMBED_MODEL`, `SAGI_EMBED_URL`). The vectors are
kept as int8 with a scale per row in `<topic>/dense-<model>-<dims>.sqlite`, each with the key
sha256(model‖dims‖text): the store records the model, its dimensions and Ollama's digest of it, and refuses
another, so two vector spaces are never mixed. `python -m rage embed TOPIC [--first SOURCE]` fills it in
batches of 32 and can be stopped and resumed; a search says how much is covered ("covers 5,088 of 48,630
passages so far"). Embedding refuses to start below 300 MB of free memory. A question waits for its own
vector at most 15 s (`SAGI_EMBED_QUERY_TIMEOUT`).

Measured on the development laptop (2026-12-11): all-minilm embeds about 4.5 passages a second, so the
health corpus takes about 3 hours (FirstAidQA first, about 20 minutes). bge-m3 (mindX's model) managed 0.13
to 0.32 a second, about two days, and took the free memory down to 281 MB, so it is not the default.

**What it changed.** "I have a burn on my hand from the stove":

| | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| words alone | unconscious after gas-stove fumes | OCD symptoms | indoor air pollutants | electrical vs thermal burn |
| words + meaning | an elderly person burns their hand while cooking | when to call for help after a burn | is a burn life-threatening | a minor burn from a kitchen accident |

**Elasticsearch.** `python -m rage es-push TOPIC` (re)creates the index `sagi-rage-<topic>` (`SAGI_ES_PREFIX`)
with the same BM25 parameters and sends the passages in bulk; the leg asks `multi_match` over `title^2` and
`text`. Nothing is sent anywhere unless `SAGI_ES_URL` is set, and the passages sent are the public corpus.

## Agent mode

`fuse.agent(question, corpus)` (`python -m rage search all "…" --agent`, `mode=agent` over HTTP):
**route** (the topics whose words the question uses), **widen** (variants of the question from the index's
own vocabulary: "burned" also asks "burn", "burns"), **retrieve** (every leg for every variant, joined by
rank), **answer** (with a model, an answer that cites the passages as [n]; without one, retrieval only).
Each step is reported.

## The service and the RAGEbar

`rage/service.py` answers ragesearch/1 over HTTP: `GET /health` (topics, passages, vectors, legs, modes) and
`GET /search?q=&k=&corpus=&legs=&mode=agent`. It runs alone with `python -m rage serve [--port 4036]`, on
loopback only (it refuses any other address; CORS only for the origins in `SAGI_RAGE_ORIGINS`), with no model,
so agent mode there retrieves without answering. Inside sAGI's page it is mounted at `/ragesearch`
(`body/rage_bar.py`), where agent mode answers with sAGI's current model. Those routes follow `SAGI_HOST` like
the rest of the page, so they refuse a request whose Host is not this sAGI (loopback, `SAGI_HOST` when it names
one host, or a name in `SAGI_RAGE_HOSTS`) or that a browser marks as coming from another site (a foreign `Origin`, or `Sec-Fetch-Site` other than
`same-origin` or `none`, which covers an `<img>` or a no-cors fetch that sends no Origin). That stops a web page
you visit from making your browser run the model, and stops DNS rebinding. A client that is not a browser
(curl, a script on this machine) sends neither header and is let through, as it could reach loopback anyway. Agent mode answers one question at a time; a
second gets 429.

### Where a question goes

| action | what leaves this machine, and to where |
|---|---|
| words (`bm25`) | nothing |
| meaning (`dense`) | the question, to the embedder at `SAGI_EMBED_URL` (default: the local Ollama, so nothing) |
| Elasticsearch (`es`) | the question, to `SAGI_ES_URL`, only when it is set |
| agent mode's answer | the question and the passages, to sAGI's current chat model (a cloud model if one is chosen) |
| drAIML, every turn | its evidence query (the question, the previous statement, the mode's focus words) through the same legs: so to `SAGI_EMBED_URL` and `SAGI_ES_URL` when they name other machines. An emergency turn is searched by words alone: nothing leaves, and the crisis banner never waits. Other turns stop waiting after `DRAIML_EVIDENCE_BUDGET` seconds (8) and use words alone |
| `python -m rage ingest`, `add` | requests for the pinned public files (Hugging Face); nothing of yours is sent |

The Elasticsearch leg refuses an address with a user name or password in it (the key goes in `SAGI_ES_KEY`), refuses
to send the key over plain http to another machine, does not follow redirects while a key is set, and never
repeats the address in an error. The meaning leg refuses to compare a question's vector with the store when the
embedder's model build differs from the one the store was filled with (a re-pulled model, or another server).

An embedding model is never taken as sAGI's chat model. When the daemon offers one first, sAGI takes the first
local chat model; with none, it takes no cloud model by itself and the operator chooses one.
Measured (2026-12-11, `qwen3:0.6b` on the laptop while the health corpus was embedding): 100 s for an answer
citing [1] and [3], both FirstAidQA burn answers.

### The RAGEbar

The page's **RAGE** button (or "/") opens the RAGEbar, the immersive field 1.4.1 from GATERAGE/ragesAGIbar
(`rage/web/`, Apache-2.0, `rage/LICENSE`; the commit and sha256 of each file are in LICENSING.md). It reads the
service's `/health` and offers what it says: sAGI's corpora (health, lineage), its legs (Elasticsearch when
configured) and a **search · agent** switch. The agent's answer is shown as text above the results, with its
steps. sAGI runs it **sealed** (`rage/web/sagi-rage.js`): the browser asks nothing of any host but this page's
own origin. No remote script is imported (faicey, faice, three.js and voaicey are off), there is no DeltaVerse
count or check, no LUVping, no persona fetched from GitHub, no atlas, no WordPress, and no browser dictation
(Chrome would send the audio to Google). Each of these controls says so when clicked. Result links open other
sites only when you click them, and only http(s) links are kept. Change the field in GATERAGE/ragesAGIbar and
copy it again.
