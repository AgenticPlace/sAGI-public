# Changelog

Versions add 0.0.1 per release; each digit rolls over at 10 (see [docs/versioning.md](docs/versioning.md)).

## v1.0.2 — 2026-12-11

**RAGE: corpora by topic, from information into knowledge** ([docs/rage.md](docs/rage.md))
- `rage/`: a pinned catalogue (`rage/sources.json`, `sagi.rage_sources/1`) of four openly licensed Hugging
  Face sources in two topics, `health` and `lineage`, with the refused sources and why.
- `python -m rage ingest TOPIC`: fetch at a fixed revision, refuse any file that differs from its pin (size
  and sha256), check the disk first, index, and write the knowledge record (`sagi.rage_knowledge/1`). The record
  is reproducible byte for byte.
- `rage/index.py`: ragesearch/1's BM25 in SQLite, equal to `ragesearch.BM25` bit for bit (tested, and checked
  over all 48,630 health passages); `rage/ragesearch.py` vendored unchanged (Apache-2.0).
- drAIML cites evidence: drAIML 2.0's EVIDENCE block, or its compact notes for small models, and a list of the
  passages searched. A corpus not ingested is said once; `SAGI_RAGE_AUTO=1` ingests it in the background.
- drAIML THOT generation 4 binds `rage/knowledge/health.json` as `x-sagi.knowledge` (parent: generation 3,
  as published in v1.0.1). `bind_personas.py` describes each custom facet.
- Tests isolate themselves from the corpora ingested on the machine.

**RAGE: meaning, Elasticsearch, agent mode, and the RAGEbar wired**
- The dense leg (`rage/dense.py`): all-minilm through the local Ollama (384 dimensions), int8 vectors keyed by
  sha256(model‖dims‖text) in a store that refuses another model, dimension count or build; `python -m rage
  embed TOPIC [--first SOURCE]` fills it resumably. Measured: the burn question's top 4 went from gas fumes,
  OCD, indoor air and electrical burns to four burn first-aid answers.
- The Elasticsearch leg (`rage/es.py`, stdlib HTTP): `python -m rage es-push TOPIC`, then `es` among the legs
  when `SAGI_ES_URL` is set.
- `rage/fuse.py`: every leg joined by RRF in the ragesearch/1 envelope; a failing leg says why and drops out.
  Agent mode: route, widen the words from the index's own vocabulary, retrieve, answer with [n] citations.
- `rage/service.py`: ragesearch/1 over HTTP (`/health`, `/search`, `mode=agent`); `python -m rage serve` on
  loopback, and `/ragesearch` in sAGI's page, where agent mode answers with sAGI's model.
- The RAGEbar (GATERAGE/ragesAGIbar immersive field 1.4.1, Apache-2.0, licence text in `rage/LICENSE`) behind
  the page's **RAGE** button and "/": corpora, legs and modes from the service; a search · agent switch. It runs
  **sealed**: the browser asks nothing of any host but sAGI's page (no remote scripts, DeltaVerse, LUVping, GitHub
  personas, atlas, WordPress or browser dictation); only http(s) result links are kept.
- drAIML's evidence comes through every leg with the words widened; the list of passages names the legs that
  found each. **Where it goes:** to `SAGI_EMBED_URL` and `SAGI_ES_URL` when either names another machine (the
  defaults keep it here). An emergency turn is searched by words alone, so the crisis banner never waits and
  nothing of an emergency leaves for retrieval; other turns fall back to words after `DRAIML_EVIDENCE_BUDGET`
  seconds (8). Each patient-memory record now also lists the evidence references used (public corpus
  references only, no patient data). drAIML.persona says all of this; THOT generation 4 binds it.
- Guards (from the release review): `/ragesearch` in sAGI's page refuses a foreign Host (DNS rebinding) and any
  request a browser marks as coming from another site (foreign `Origin`, or `Sec-Fetch-Site` not same-origin), and answers one agent question at a time; the Elasticsearch leg refuses a URL with userinfo,
  the key over plain http to another machine, and redirects while a key is set, and never echoes the URL; the
  meaning leg refuses to compare a store with another build of its model, and a fill that cannot name the build
  stores nothing; sAGI never takes a cloud model by itself.
- docs/rage.md: a table of what each action sends where.

## v1.0.1 — 2026-12-11

**sAGI goes public, as AgenticPlace/sAGI-public**
- The operator asked for sAGI to be public. This repository's history names private repositories and holds
  operator notes (DEPLOYMENT.md, Gate 2), so it stays private as the development repository. The public
  repository gets a scrubbed tree, exported by the new `tools/public_export.sh REF OUTDIR`:
  - `skills/` is left out: these are snapshots of the operator's own skills;
  - `docs/REPOS.md`, `docs/repos.json` and `tools/repos.txt` are regenerated with `repo_map.py --public-only`;
  - the clone URLs, `pyproject.toml`, `llms.txt` and sAGIML's User-Agent point at the public repository.
- Left unchanged: the Savante canon (`.claude/`, `savante/page/`), the copied personas and the THOT manifests.
  Their locators name the commit in AgenticPlace/sAGI where each was bound, and some provenance fields name
  private source repositories (`cryptoAGI/daio`, `cryptoAGI/bankonOSML`, `AgenticPlace/DeltaVerse`).
- **Fixed:** `repo_map.py --public-only` kept the private repositories of the estate core. Private repositories
  are dropped before the lookup, so they showed up as "not found" and stayed in the list. Now only core
  repositories seen as public are kept.
- **Fixed:** three recovery tests needed the tag `v0.0.3`, so they failed in a clone without the old
  history. They now use the root commit, which is older than the test's own release in every clone. (In the
  public repository the recovery tests also need its `state0` tag, which is set at each release.)
- `tools/public_scan.py`: the export ends by scanning the built tree for private repository names (from this
  repository's `tools/repos.txt`) and fails on any hit beyond the accepted provenance names.
  `docs/reviews/cryptoAGI-org.md` is left out of the public tree: it names cryptoAGI's private repositories.

**Conversation held as context through gitmind and .history; drAIML's .patient**
- `kernel/conversation_memory.py` (`sagi.conversation_memory/1`) keeps one folder per subject:
  - `.memory`: append-only JSONL, one line per turn;
  - `.history`: derived from `.memory` byte for byte;
  - each turn committed to the subject's own local git repository;
  - gitmind's ledger of that repository (a ledger only: no bundle, no remote).
- It lives in `kernel/`, so self-edits cannot move where conversations are written.
- **Refused:**
  - a folder inside the sAGI repository (its history is pushed);
  - any git remote, checked at every write;
  - third-party storage: gitmind gets a LocalSource only;
  - labels that are not local names.
- Folders are 0700 and files 0600, written without following symlinks.
- **Hardened after the v1.0.1 Savante review:**
  - git runs with a cleaned environment: no inherited `GIT_*` variables (an inherited `GIT_DIR` committed a
    turn into another repository), no global or system config, no hooks, no discovery above the folder;
  - every git step is checked, and a failure refuses the turn;
  - the inside-the-repository check runs at every write, not only when the memory is opened;
  - labels are matched whole (a trailing newline was accepted);
  - an existing folder keeps its permissions; only the folders created here are made 0700;
  - the gitmind ledger is skipped when a variable that points git elsewhere (`GIT_DIR`, `GIT_WORK_TREE`,
    `GIT_INDEX_FILE`, `GIT_CONFIG*` ...) is set, because gitmind runs git with the process environment.
- **drAIML holds a consultation for a .patient** when `DRAIML_PATIENT=<label>` is set:
  - the patient's `.history` becomes the Socratic premises, and the questions already asked are not asked again;
  - each turn is recorded: what was said, the answer, the questions, the triage, the review flags and the model.
  - an emergency turn is recorded, but not carried into later sessions (within a session it never was).
- Without `DRAIML_PATIENT`, nothing is written: as before, a consultation is held in memory only.
- **What leaves the machine:** with `DRAIML_PATIENT`, the patient's earlier statements are part of each
  answer's system prompt, so the configured model provider receives them. A local engine keeps them on the
  machine; a cloud provider does not. It is for one person on a loopback sAGI: when `SAGI_HOST` is not
  loopback, drAIML refuses to keep a patient record and says so in the answer, as it does for a refused label.
- drAIML is at THOT generation 3: the persona text now states this. Generation 2, as published in v1.0.0, is
  kept as `personas/draiml/draiml.thot.g2.json`.
- Tests: 9 more.

## v1.0.0 — 2026-12-11

**A milestone called by the operator.** The +0.0.1 rule would make this 0.1.1. The operator asked for v1.0.0 as
a milestone, so the version jumps, and the rule resumes from here: the next release is 1.0.1. The ROADMAP's
former 1.0.0 criteria **are not all met**. They carry over unchanged as *what 2.0.0 means*, with RAGE and the
persona interface added:
- **open:** steps 2–5 (CI, governor hardening, self-edits off `master`, the soak), step 7 (Savante in CI, a
  carrier that passes), step 8 (restore from a published bundle), the genesis manifests stored on Arweave, frozen
  interfaces, and Gate 2;
- **met:** every persona carried and named (17 personas, `SAGI_PERSONA`, a THOT manifest per sAGI-bound persona
  that verifies with `--root`); the standard local delivery through sAGIML/bankML (v0.1.0).

**The drAIML engine** (`personas/draiml/engine.py`; drAIML's reasoning requirements, run by sAGI)
- **Compact prompt for small models.** drAIML 2.0's `COMPACT_PROMPT`, unchanged, replaces the whole system
  prompt for models of 3B parameters or fewer, read from the model's name. `DRAIML_COMPACT=auto|1|0` controls it.
  Before this, Bonsai-1.7B got about 1,800 prompt tokens and its answer was cut at the context limit.
- **Socratic.**
  - The person's earlier statements in this consultation go back to the model as premises, so a follow-up
    keeps its context. They are held in memory only and cleared on every persona switch.
  - When the answer has no "Questions for you" part, the engine asks about what is still missing: onset,
    severity, and who it affects. It asks at most three questions, never the same one twice, and never during an
    emergency. The facets come from drAIML's `MedicalPatterns`.
- **Hippocratic review.**
  - It runs drAIML's own principle checks: v1's modules in `ported/`, copied unchanged, MIT, (c) 2025 Gregory
    L. Magnusson.
  - **Finding:** those checks score almost any answer 1.00. Every rule scores 1.0 unless keyword risk is "high";
    a 4000 mg hourly dose with "no need to see a doctor" passed.
  - So the engine also checks the rules in drAIML's own prompt: no single diagnosis stated as certain, nothing
    that discourages care, no medicine changes, no dose outside the usual over-the-counter range, and emergency
    care named when triage fired.
  - The review flags. It never rewrites an answer and never calls one safe: with nothing flagged it says "no
    check fired … not a clinical review".
- **Not run:** v1's `socratic.py`. It writes the person's statements to disk (`./memory/logs/premises.json`) and
  calls the model again in a loop that can fail to end. drAIML 2.0 does not run it either.
- **Persona hooks:** `before(text, session, model)` may replace the system prompt; `after(answer, pre, session)`;
  `Mind.persona_session`.

**THOT generations**
- `tools/bind_personas.py --next NAME --reason …` binds generation N+1, with `parent` set to the previous
  manifest's CID. The parent's bytes are kept as `<name>.thot.g<N>.json`, so V6 verifies the lineage.
- drAIML is at **generation 2**. Its generation 1 was published in v0.1.0, so it was not re-bound.
- `engine.py` is bound as the custom facet `x-sagi.engine`, so the safety-bearing code is part of drAIML's
  identity.
- The 13 other bound manifests are unchanged.

**Found live, and fixed before the tag.** drAIML ran on Bonsai-1.7B, served by sAGIML/bankML with the compact
prompt. Both answers came back complete in about 25 s, with the banner first, the questions and the disclaimer.
The run also found two faults:
- The emergency answer offered "Rest, stay hydrated… if the pain is severe… call emergency services", and the
  review passed it. A new `_HOME_CARE` rule now flags home care, or urgency made conditional, when triage fired.
- The knee follow-up borrowed "pain spreading to your left arm" from the earlier emergency message. Two changes
  fix this:
  - an emergency now clears the premises: it is answered now, not carried into later questions;
  - compact mode carries an earlier statement only into a reply to drAIML's questions, or into a message that
    shares a meaningful word with it.
- `ragesearch_terms` (in `personas/draiml/__init__.py`) is ragesearch/1's `query_terms` and STOP list, from
  GATERAGE/ragebar `python/ragesearch.py` 1.0.0 (Apache-2.0). It is recorded in LICENSING.md.

**Known noise in the review.** Its patterns can flag sound advice:
- "increase your fluid intake";
- 1000 mg of paracetamol;
- "rest while you wait";
- and "call your GP" counts as naming care.

The flags only add warnings and never call an answer safe. Tuning them is on the road to 2.0.0.

**Tests**: 88.

## v0.1.0 — 2026-12-11

**sAGIML: verified local models** (`sagiml/`, `python -m sagiml`)
- Models from **Hugging Face**, verified the way **browseML** and **bankML** verify them, served by **bankML**.
- `catalog.json`: seven models pinned to a Hugging Face revision with Hugging Face's own LFS sha256 and size.
  The six downloadable ones were checked live on 2026-12-11.
  - chat: Bonsai-8B (default), Ternary-Bonsai-8B, Bonsai-4B, Bonsai-1.7B;
  - coder: Qwen2.5-Coder 1.5B (default) and 7B;
  - **mindx-gen39 as an optional choice**, converted from its pinned safetensors (PYTHAI/mindXascension) by
    `bankml convert` and kept only if it hashes to the pin.
- `fetch`:
  - finds a verified local copy, or re-reads the pin and the OSI licence at the source;
  - checks the disk margin and memory, downloads with resume, and verifies;
  - falls back to browseML/models, the second source for Bonsai-1.7B, where the same pin decides;
  - writes a bankML `FORK.json` into bankML's forks directory.
- `serve`: `bankml serve --fork` (`--native` for Q1_0/Q2_0_g64/F16, llama-server for Q4_K_M), then waits for
  `/health`. `stop` stops only its own server.
- `choose`: per role and memory. Optional models are chosen only by name, and the `review` role is refused
  because no catalogue model passed the carrier test.
- `SAGI_CODER_URL`: `Mind.coder()` uses a local coder engine first (`local_engine.coder_from_env`).
- Checked on this machine:
  - four local models hashed to their pins;
  - Bonsai-1.7B served behind its pin, and sAGI's engine answered with a receipt naming the pinned sha256;
  - mindx-gen39 served behind its pin (receipt sha matches), but answered "Who are you?" with an empty reply.

**drAIML as a persona, with its reasoning requirements run by the engine** (`personas/draiml/`)
- The persona is drAIML 2.0's consultation prompt, copied unchanged from the PYTHAI/drAIML Space at 308911d (MIT).
- **Persona engine hooks.** A registry entry may name an `engine` module, and `Mind` then runs it:
  - `before(text)` runs before the model: it adds to the prompt and can show a banner first;
  - `after(answer, ctx)` runs after the model: whatever it returns is appended;
  - `SELF_EDIT = False` keeps a person's words out of the selfcoder.
- drAIML's hooks, from the Space's `safety.py`/`consult.py` with the red-flag patterns, crisis lines and modes
  unchanged:
  - triage first, with the crisis banner and a TRIAGE ALERT to the model;
  - modes and audience (`DRAIML_MODE`, `DRAIML_AUDIENCE`);
  - the disclaimer on every answer;
  - no self-edits while it consults.
- Replies are labelled with the persona that spoke.
- THOT generation 1 is bound. `tools/bind_personas.py` now keeps existing manifests unless `--rebind` is given.
- [docs/reviews/drAIML-ui.md](docs/reviews/drAIML-ui.md) reviews the live Space at desktop and phone width.
  - Nine improvements, first among them: the emergency line disappears on a phone.
  - It also includes a captured triage consultation in sAGI. The engine's banner and disclaimer held; the 1.7B
    model's own advice was poor, and the review says so.

**Savante's v0.1.0 conditions, met before the tag**
- D1: a distinct `--upstream` per server (`upstream_for`).
- D2: a pid file per listen address, and `stop` signals only a live `bankml serve` (`running`, `stop --listen`).
- D3: HTTP 416, or a `.part` file at or past its size, restarts the download from zero.
- D4: the convert work directory is always removed.
- D5: the licence is re-checked for every source: Hugging Face, the dataset tags for convert, and browseML's
  licence file at the pinned commit.
- D6: the verify cache key includes the inode and ctime.
- D7:
  - role-checked overrides;
  - browseML's URL pinned to its commit;
  - `SAGI_CODER_MODEL` documented.
- Each of these has a test where one was asked for (13 sAGIML tests).

**Savante's second v0.1.0 review (delta to b1ecf58): APPROVE_WITH_CONDITIONS; conditions met before the tag**
1. The verify-cache test is deterministic: the replacement is renamed into place as a new inode. It used to fail
   7 of 25 runs, because the ctime did not move within one timestamp tick. It now passes 25 of 25.
2. `personas/draiml/LICENSE` holds the MIT notice, (c) PYTHAI, and LICENSING.md has a row for third-party MIT
   persona material.
3. The docs now say that drAIML's post-answer Hippocratic review is **not run** in sAGI. This is stated in
   `engine.py`, `drAIML.persona` and the review's table.
- Because condition 3 changed `drAIML.persona`, drAIML's THOT generation 1 was re-bound at the corrected commit.
  The manifest had never been stored off git.

**Docs for new arrivals**
- [docs/start.md](docs/start.md): the first fifteen minutes, with real screenshots.
- [docs/install.md](docs/install.md), rewritten:
  - three paths: local models, Ollama, cloud;
  - options, upgrading, uninstalling and troubleshooting.
- `install.sh`:
  - `--dev`, `--storage` and `--savante`;
  - it reports the local model chosen for the machine.
- USAGE: a quick reference, plus personas, sAGIML and THOT.
- README: a quick start with the three paths.
- [llms.txt](llms.txt): the repository map for AI agents (llmstxt.org format).

**Clean exit**
- ROADMAP step 5's settings, with its defaults: `SAGI_HOST` (default `127.0.0.1`), `SAGI_PORT` and
  `SAGI_SHOW_BROWSER` (default off), read from the repo's `.env` wherever sAGI is started.
- **Behaviour change:**
  - sAGI used to listen on every interface. Its UI can change its own code, so it now listens on loopback
    unless `SAGI_HOST` says otherwise.
  - It used to open a browser window at every start, which outlived sAGI and logged zygote errors on a
    headless machine. It now opens none unless `SAGI_SHOW_BROWSER=1`.
- Checked on a fresh clone: SIGINT stops sAGI in 0.5 s and SIGTERM in 0.3 s, with no errors and the port freed.

**Version note**: this release is 0.1.0 by the +0.0.1 rule. The ROADMAP's 0.1.0 milestone (step 2: CI on every
push, the F3 prompts answered) is **not met** and carries over to the next releases.

**Tests**: 84 (75 + 6 sAGIML + 3 drAIML engine hooks; 13 sAGIML in all). The intermittent "2 failed" seen on
fresh clones was the host disk sitting near sAGIML's 1.5 GB margin, so `fetch` refused as designed. The tests
now set the margin themselves, and one test checks the refusal.

## v0.0.9 — 2026-12-11

**sAGI is the engine; personas are who it speaks as**
- `personas/`: 16 personas, each recorded in `registry.json` (`sagi.persona_registry/1`) with source repo@commit,
  licence and visibility.
  - savante, jaimla and luvai: whole bundles, byte for byte, each with its own LICENSE and published THOT manifest.
  - bankml and mindx (cryptoAGI/bankml); mindx-web and browseml (bankonOSML); the eight boardroom personas (daio).
- **SunTsu completed** (`personas/suntsu/SunTsu.persona`). The daio file was empty; the persona is written here
  from the daio CEO persona, the warchest's `suntsu.agent`, the Doctrine Gate persona, the agent map
  (`suntsu_dojo` in `core_command`) and `dojo.py`.
  - The warlord executive of the dictator-mode DAIO, and the Doctrine Gate in council mode.
  - Bounded by the operator, the Constitution, Savante's DEFER and the ledger.
  - Ranked by the Dojo, never by assertion (`rank_held: null`).
- Engine: `Mind.set_persona`, `SAGI_PERSONA`, and a persona menu in the header.
  - The persona section follows the engine prompt, and the answer is labelled with the persona's name.
  - The selfcoder keeps the engine prompt only (`Mind.engine_system`).

**THOT with or without an iNFT**
- Every persona has a `sagi.thot_manifest/1`: 3 published, and 13 bound by `tools/bind_personas.py` (generation 1,
  `sagi.<name>`, locator `github.com/AgenticPlace/sAGI@<commit>`, other facets absent with a reason; `--check`
  verifies them all).
- `python -m thot inft-plan`: an **unsigned** `issueTHOT4096` / `mintAgent` plan for a verified manifest. sAGI never
  signs, sends or mints.

**Reviews and labels**
- `docs/reviews/cryptoAGI-org.md`: a review of the cryptoAGI organisation (kept in the development repository: it names private repositories).
- The docs now label the Bonsai carrier's REJECT grade for review duty (sagi carrier test, 2026-09-26). Savante on
  Bonsai is described as the page and runtime, not as a passed reviewer.
- ROADMAP: the road to v1.0.0, with seven criteria and milestones by minor digit and no dates.
- `sAGI.prompt`, README, TECHNICAL and architecture now say that sAGI is the engine and that a persona is carried.

**Licences**: SunTsu and the eight daio boardroom personas are under the BANKON License, All Rights Preserved
(daio declares none; the owner decided). Every persona has stated terms.

**Licensing policy** (`LICENSING.md`): BANKON on the server side, including blockchain and Solidity; GPL-3.0-only for
public-facing encryption and key handling. The Arweave JWK and ANS-104 signer moved to
`thirdparty/storage/arweave_signer.py` (GPL-3.0-only, `LICENSE-GPL-3.0`), which the kernel never imports;
`arweave.py` keeps the transport.

**Savante's conditions** (APPROVE_WITH_CONDITIONS):
- mindx-web and browseml are recorded as MIT OR Apache-2.0, as bankonOSML declares.
- The selfcoder falls back to `Mind.system` only when `engine_system` is absent, never when it is empty (tested).
- SunTsu's authority is conditional (`held_now: advisory`). It cites daio `UniversalDAIO.sol`
  `GovernanceStage.DICTATOR`, and labels the rules authored in sAGI.
- Ternary-Bonsai-8B's REJECT grade (2026-11-25) is labelled next to the 1-bit one.

**Tests**: 68 (+10 personas and licensing).

## v0.0.8 — 2026-12-11

**THOT manifests** (`thot/`, zero dependencies)
- `sagi.thot_manifest/1` per cryptoAGI/sagi `engine/THOT_MANIFEST.md`: canonical form and the four identities,
  the closed algorithm vocabulary with every refusal before any digest (§3a, condition G), `bundle_root` and the
  64-leaf keccak Merkle tree (§5), the rung derived from evidence (§6), lineage V1–V7 (§7), verification steps
  0–4, 6, 7 (§8). Pure-Python keccak256.
- `python -m thot verify | identify | bind | store`. `store` uploads through `thirdparty/storage` and records the
  receipt in `data/thot_ledger.jsonl` without rewriting the manifest. No token is needed; minting stays a DEFER.
- Checked: all §5 root vectors and §7 parent CIDs reproduce; savante @ 1fcca89 refused as the spec says; jaimla
  and luvai verify; the mirrored Savante generation 8 verifies byte for byte, with its parent (generation 7).

**Review of cryptoAGI/sagi** (read-only; nothing changed there): `docs/reviews/cryptoAGI-sagi.md`: 4 defects
(the "ten keys" claim, an unsafe documented CI grep, "read-only by harness" while Bash is allowed, a faice/1
example that breaks its own rule), 13 inconsistencies, 3 nits.

**Found here**: the Savante page mirror (`savante/page/`) is at generation 8 while the canon is at 10 (ROADMAP
step 7). sAGI's own bundle has no persona yet, so `bind` refuses it (an operator decision, ROADMAP step 6).

**Savante's conditions** (APPROVE_WITH_CONDITIONS): `at_locator` checked against `locator_holds`; V6 lists the
parent's unverified algorithm keys (identity-only scope) and compares its generation as an exact integer;
malformed manifests are refused, never crashed on; unexpected `bundle_root`/`merkle` keys are findings; `bind`
declares `git_blob` when condition G holds; the `VERIFIED` line names what was checked.

**Tests**: 58.

## v0.0.7 — 2026-12-11

**The default prompt: `sAGI.prompt`**
- A protected top-level `sAGI.prompt` is sAGI's default system prompt: architecture, recovery, engines, and
  **information storage, with Arweave (permanent) and Filecoin (long-term deals) as the defaults**. `body/prompts/system.md`
  becomes the operator's addendum; `SAGI_PROMPT` can name another file.

**Information storage** (`thirdparty/storage/`, all opt-in through `SAGI_STORAGE`)
- `arweave`: Turbo uploads of ANS-104 items signed in Python (adapted from mindX `tools/arweave_turbo.py`,
  Apache-2.0); never creates a wallet unasked; refuses items over `SAGI_ARWEAVE_MAX_BYTES` (Turbo's free tier).
- `lighthouse`: IPFS plus Filecoin deals, with deal status. `pinata`: IPFS pinning, private by default.
  `nftstorage`: preservation status checks (NFT.Storage Classic uploads ended 30 June 2024, so `put` says so).
- Each is a gitmind `Source`. Bundles (the whole repo) go to them only with `SAGI_STORAGE_BUNDLES=1` as well.

**NVIDIA** (`modules/nvidia/`)
- cuTile Rust vendored in full (minaiml/cutile-rs, Apache-2.0, upstream `e04245bd`), with its CUDA Tile IR
  submodule NVIDIA/cuda-tile inlined (`0859212a`, Apache-2.0 with LLVM Exceptions); `modules/nvidia/VENDORED.md`. `tileiras`, which mistral.rs's
  cuTile acceleration needs, is NVIDIA's closed compiler from CUDA Toolkit 13.x, so it is detected, not shipped.
- `python -m modules.nvidia` reports the GPU, CUDA, `tileiras`, Rust, and what is missing.

**Skills and tools**
- `skills/`: solana, arweave, ario, bankml, rust, huggingface, rage and x402 snapshots, with a sha256 manifest.
- `.claude/agents/sAGI.agent.skills.md`: the skills that go with the sAGI.agent facet (the facet itself is canon).
- `tools/`: `repo_map.py` (moved from `scripts/`) now also writes `tools/repos.txt`, the repository list.
- The sagi-agent skill covers storage, NVIDIA, the prompt, skills and tools.

**Tests**: 34 (storage adapters against a fake server with Arweave signatures re-verified; the NVIDIA detector;
the default prompt).

## v0.0.6 — 2026-12-11

**ROADMAP step 1: safe recovery (F1, F2)**
- `state0` follows the release. `mark_state0()` re-anchors to the newest `vX.Y.Z` tag reachable from HEAD,
  so **⤺ state0** undoes self-edits but keeps LICENSE, VERSION, the install files, docs and `.claude/`.
- A hard reset (state0, a `.history` jump, a restore from a bundle) to a commit older than the release is
  refused, with the reason shown in the admin drawer. `allow_pre_release=True` is the explicit escape hatch.
- Hard resets run on a `sagi/restore-<sha>` branch, so `master` never moves.
- `GITMIND_ALLOW_HARD` is set for one call only, then restored.
- Savante's conditions: a failed switch to the restore branch refuses the reset (master can't move); restore
  branches are never reused, so earlier commits on them survive; the soft (revert) path has the same floor;
  `release_tag` matches only `vX.Y.Z`; a failed bundle fetch is reported; the unguarded `rollback.revert_to`
  is removed. Seven recovery tests (the three new ones fail on the reviewed kernel).
- The admin drawer shows the release floor and refusal reasons.

**A local Rust engine option**
- `body/local_engine.py`: sAGI on any OpenAI-compatible local engine. bankML (cryptoAGI/bankml: 1-bit /
  ternary Bonsai, bit-exact against llama.cpp, a receipt on every answer) or mistral.rs (minaiml/mistral.rs).
  Set `SAGI_ENGINE_URL`. Verified live on bankML 0.4.5 with Bonsai-1.7B Q1_0. See `docs/local-engine.md`.

**The repository map**
- `scripts/repo_map.py` → `docs/REPOS.md` + `docs/repos.json`: 4,929 repositories across 100 owners,
  with the estate core first (sagi, savante, bankml, browseML, dmind, brobot, mistral.rs, THOT, mindX, …).

**Tests**
- `tests/`: recovery end to end on a throwaway clone (fails on v0.0.5, passes on v0.0.6), the local engine
  against a fake server, version rollover, sandbox containment, invariant and governor. `requirements-dev.txt`.

**Docs and roadmap**
- ROADMAP step 6, **the sAGI standard delivery**: bankML engine → dmind access → browseML / bankML ternary
  models (also for brobot) → Savante → THOT compatibility with mindX and dmind, with an iNFT or without.
- Fixed the stale `.env` hint (F9). Updated USAGE, TECHNICAL, install, gitmind, the docs map and DEPLOYMENT.

## Docs on master between v0.0.5 and v0.0.6

- New docs: `TECHNICAL.md`, `EXPLANATION.md`, `USAGE.md`, `ROADMAP.md` (ordered steps, no time
  estimates), `DEPLOYMENT.md` (the when-ready deployment standard).
- `docs/index.md`: the internal docs map, with findings F1–F14 from a complete read of the code.
- `.claude/skills/sagi-agent/SKILL.md`: sAGI as a skill, for working on the repo, its loop and its releases.
- `.claude/skills/sagi/.memory` + `.history` (the improve.skill loop, at 0.0.38) and `.claude/agents/sAGI.agent`, byte-identical
  from cryptoAGI/savante `b64f314`.

## v0.0.5 — 2026-12-11

- `LICENSE` clauses reworded for sAGI, kept basic and branded PYTHAI · BANKON · RAGE:
  (2) self-modification at your own risk, (3) attribution to Professor Codephreak, PYTHAI and BANKON,
  (4) scope: sAGI's own code and docs, bundled components keep their own licences. The RAGE-specific
  platform/profit and on-chain wording is gone.

## v0.0.4 — 2026-12-11

- `LICENSE`: the **BANKON License (Modified MIT)**, (c) Professor Codephreak: MIT plus sovereign-risk,
  DAIO-governance and scope terms. Declared in `pyproject.toml` in PEP 639 form (`LicenseRef-BANKON` + `license-files`, setuptools>=77), with a License section in the README that
  notes the bundled Savante canon stays MIT (cryptoAGI).

## v0.0.3 — 2026-12-11

**Install and requirements**
- `requirements.txt`, `pyproject.toml` (package `sagi`, version read from `VERSION`), `install.sh`, `.env.example`.
- ezAGI (`webmind`) and gitmind now install from their public git repos, so sAGI no longer needs a shared
  venv or hard-coded `/home/hacker` paths. `run.py` and `kernel/paths.py` are path-independent.
- `.venv/`, models, llama.cpp binaries and logs are gitignored.

**Versioning**
- `VERSION`, `kernel.__version__`, and `scripts/bump_version.py` (+0.0.1, each digit rolls over at 10).

**Savante on Bonsai**
- `savante/`: the local-first Savante page (mindX `space_static` at `29f91d92d`; canon files as of `5544fa7`, not
  the current public Space), the facet bundle, the benchmark, and 1-bit / ternary test scripts. `savante/BUILD.json` records the reference build with relative
  paths.

**The sAGI skill**
- `.claude/skills/sagi/SKILL.md`: the updated skill from cryptoAGI/savante (generation 9, which adds
  improve.skill and names both doctrines), plus `.claude/agents/savante.md`, the charter it loads.

**Docs**
- README rewrite with PYTHAI Hugging Face and GitHub links.
- New `docs/install.md`, `docs/savante-bonsai.md` and `docs/versioning.md`.

**UI**
- Header tagline shortened to "self-modifying AGI".

## v0.0.2 and earlier — 2026-07-05 (`state0` and before)

There were no version tags. This history is everything up to `5a5a8a8` (tag `state0`):
- the kernel/body split and the easyAGI chat baseline with the input/output invariant;
- the selfcoder loop with sandbox, rollback, governor and journal;
- gitmind integration: the state0 anchor, auto-backup per self-edit, local-bundle restore, the `.history`
  switcher, remember/forget;
- the admin drawer, the model picker (`gpt-oss:120b-cloud`), `body/theme.py` appearance edits, the sAGI
  system prompt, and the aisdk chat kit (token counter, stop, regenerate);
- the architecture and gitmind docs.
