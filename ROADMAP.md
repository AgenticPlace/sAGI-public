# sAGI roadmap

Ordered steps, **with no dates or time estimates**. A step is done when its *done when* check passes, and a
release ships when it meets the [when-ready deployment standard](DEPLOYMENT.md), not on a schedule. Each step
lands as one or more releases (+0.0.1 each; see [docs/versioning.md](docs/versioning.md)). Findings F1–F14 are
in [docs/index.md](docs/index.md#findings-from-the-complete-read).

## Done

- **Kernel/body split with the input/output invariant**, selfcoder, sandbox, governor, rollback, journal (to `state0`).
- **gitmind**: memory permanence, state0, bundles, `.history`, forget (to `state0`).
- **Installable from a fresh checkout**: requirements, `install.sh`, pinned dependencies (v0.0.3).
- **Versioning with rollover**, Savante-gated releases, and the bundled sAGI skill (v0.0.3).
- **The BANKON License**, reworded for sAGI and branded PYTHAI · BANKON · RAGE (v0.0.4 → v0.0.5).
- **The documentation set**: technical, explanation, usage, the internal docs map, this roadmap, the
  deployment standard.
- **Step 1, safe recovery (F1, F2)** (v0.0.6): state0 follows the release; resets older than the release are
  refused; hard resets run on `sagi/restore-*` branches and never move master; the hard-reset flag is scoped to
  one call. Checked by `tests/test_recovery.py`, which fails on v0.0.5 and passes now.
- **A local Rust engine option** (v0.0.6): `body/local_engine.py` serves sAGI from bankML (1-bit / ternary
  Bonsai, receipts) or mistral.rs over `/v1`. See [docs/local-engine.md](docs/local-engine.md).
- **The repository map** (v0.0.6): `tools/repo_map.py` → [docs/REPOS.md](docs/REPOS.md) and `docs/repos.json`.
- **v1.0.0** (milestone, called by the operator):
  - **drAIML's reasoning runs in the engine:** triage first, the compact prompt for small models, Socratic
    premises and questions, and the Hippocratic review (drAIML's own checks plus its prompt's rules), then the
    disclaimer;
  - persona sessions, in memory only;
  - THOT generation 2 with a kept parent, and `engine.py` bound as `x-sagi.engine`.
- **v1.0.1:** the public repository AgenticPlace/sAGI-public (a scrubbed export, scanned for private names);
  a drAIML `.patient` kept across sessions (`kernel/conversation_memory.py`; local, one person, loopback only).
- **v1.0.2:** RAGE: corpora by topic (pinned, verified), words + meaning + Elasticsearch joined by rank, agent
  mode, a ragesearch/1 service, the sealed RAGEbar in sAGI's page; drAIML cites fused evidence.

  Steps 2 to 8 carry over to v2.0.0.
- **v0.1.0**: **sAGIML**, verified local models: Hugging Face pins re-read before download, browseML/models as
  a second source, bankML pins and serving, per-role choice, mindx-gen39 optional, a local coder engine for the
  selfcoder (`SAGI_CODER_URL`); **drAIML** as a persona whose reasoning requirements run in the engine
  (persona engine hooks); docs for new arrivals (`docs/start.md`, screenshots, `llms.txt`). The 0.1.0 milestone
  (step 2) carries over.
- **v0.0.9**: **sAGI is the engine, personas are who it speaks as.** `personas/` holds 16 personas with
  their sources: savante, jaimla, luvai, bankml, mindx, mindx-web, browseml, SunTsu (completed here for the
  dictator-mode DAIO, the Boardroom and the Dojo) and the 8 boardroom personas. It adds `SAGI_PERSONA` and the
  persona menu, and a THOT manifest for every persona (3 published, 13 bound by `tools/bind_personas.py`). The
  iNFT path is an unsigned plan only (`thot inft-plan`). Also the review of the cryptoAGI organisation, the
  label on the Bonsai carrier's REJECT grade, and this road to v1.0.0.
- **v0.0.8**: THOT manifests (`thot/`): offline verify / identify / bind / store against cryptoAGI/sagi's spec, all
  published vectors reproduced; a read-only review of cryptoAGI/sagi (`docs/reviews/`).
- **v0.0.7**: `sAGI.prompt` as the default system prompt (storage defaults Arweave + Filecoin); the storage
  adapters; the NVIDIA module with cuTile Rust source; `skills/` and `sAGI.agent.skills.md`; `tools/repos.txt`.
- **First tests** (v0.0.6): `tests/` covers recovery, the engine, version rollover, sandbox, invariant and governor.

## Step 2: make self-edits trustworthy (F3, F4, F5, F8)

- Replace the regex classifier with explicit intent: a `/edit` prefix or an edit toggle, with the regex kept as a
  hint only.
- Add `theme.py`'s `apply()` contract to `codegen.md` and `critique.md`. Generate the hard-requirements block
  from `invariant._CONTRACTS` so prompt and checker can't drift apart.
- Make the critique fail closed: require `FINAL_SCORE:`, and treat a missing score as a rejection.
- Extend `tests/` (started in v0.0.6) with the classifier cases from F3 and the codegen/critique prompt contracts.
- **Done when:** `pytest` passes in CI and the F3 prompts are answered, not edited.

## Step 3: harden the governor (F6, F7)

- Widen the capability patterns: `pathlib` writes and deletes, `importlib`, `aiohttp`, `ctypes`, `pickle`,
  `from os import …`. Better still, classify from the AST rather than regexes.
- Persist the approval queue in `data/pending.jsonl` so it survives restarts.
- **Done when:** a test suite of capability-expanding candidates all land in the approval queue, and a
  restart keeps them.

## Step 4: isolate self-edits from releases (F14)

- Self-edits commit to a `sagi/live` branch, never to `master` (v0.0.6 already keeps restores off master). Promoting a self-edit to `master` becomes a
  reviewed merge.
- Show the branch in the admin drawer.
- **Done when:** a remembered self-edit on a fresh clone leaves `master` untouched.

## Step 5: run cleanly anywhere (F10, F12, F13)

- Settings from the environment: `SAGI_PORT`, `SAGI_HOST`, `SAGI_SHOW_BROWSER` (default off). **Done in v0.1.0**, with loopback by default and `.env` read from the repo root by `run()`. Still open: webmind's own `.env` lookup.
- Rotate the journal and prune `data/iterations/`.
- Add a container image and a systemd unit, with health at `/` and loopback binding by default.
- **Done when:** sAGI starts headless from any directory with no browser errors, and a 1,000-edit soak keeps
  disk use bounded.

## Step 6: the sAGI standard delivery

The estate's verified parts, delivered as one sAGI standard. Each part is held to its reference bit for bit, and
the [repository map](docs/REPOS.md#the-estate-core) names them.

1. **bankML as sAGI's local engine** (done in v0.0.6): Bonsai 1-bit / ternary on the CPU, with receipts.
2. **dmind access**: sAGI shows dmind status, and can lend its idle bankML engine to a dmind host as a worker
   (`dmindrs worker --engine http://127.0.0.1:18093`) behind an explicit operator switch. Credits are shown,
   never spent by sAGI.
3. **The ternary models from browseML and bankML** (done in v0.1.0 as **sAGIML**, `sagiml/`: seven pinned
   Hugging Face models, browseML/models as a second source, bankML pins and serving, mindx-gen39 optional;
   next: brobot on handhelds): adopt browseML's verified model set (`browseML/models` pins)
   and its ternary extrapolation as sAGI's model catalogue. The same pins serve bankML on the desktop, browseML
   in the browser and **brobot** on handhelds.
4. **Savante for every delivery**: a delivered sAGI ships with Savante's canon and a local Savante (step 7)
   answering on the same engine.
5. **THOT compatibility with mindX and dmind, with an iNFT or without** (the verifier, binder and store path are
   done in v0.0.8, `thot/`; every persona has a manifest in v0.0.9, and the iNFT path is an unsigned plan; sAGI
   itself is the engine and carries personas rather than having one; next: the genesis manifests stored on Arweave
   by the operator, so the rung earns `stored`): sAGI writes its own bundle (persona,
   prompts, agent card, history and memory committed by hash) as a `sagi.thot_manifest/1` manifest, per
   cryptoAGI/sagi `engine/THOT_MANIFEST.md` and checked against that spec's test vectors. A THOT is named by its
   CID and verifiable **without an iNFT**. Binding it to an iNFT (mindX's ERC-7857 / `iNFT.sol`) stays optional,
   and minting stays a DEFER for the operator's signature, as in Savante's charter.

- **Done when:** a fresh machine follows one documented path to a sAGI answering on bankML, a Savante verdict on
  the same engine, an optional dmind worker, and a THOT manifest that verifies against the spec's vectors with no
  token minted.

## Step 7: wire Savante into the loop

- Read Savante's verdict with a strict parser: exactly one line matching
  `^VERDICT: (APPROVE|APPROVE_WITH_CONDITIONS|REJECT|DEFER)$`, never an unanchored grep (cryptoAGI/sagi review,
  finding 2).
- Refresh the Savante page mirror from the canon (generation 8 → current) by copying, then verify it with
  `python -m thot verify`.

- Add an optional Savante gate for self-edits: a local verdict via `savante/` (llama-server on `:18092`) becomes
  one more check after the critique. The default is advisory. Strict mode makes the verdict blocking, and is
  allowed only on a carrier that passed cryptoAGI/sagi's carrier test: Bonsai-8B (2026-09-26) and Ternary-Bonsai-8B
  (2026-11-25) were graded REJECT for review duty, so they can only advise.
- Run Savante headless as a release gate in CI, reading the verdict line rather than grep exit codes.
- **Done when:** a self-edit shows a Savante verdict in its result, and a release runs the gate unattended.

## Step 8: memory beyond the machine

- Storage adapters (done in v0.0.7): Arweave via Turbo, Filecoin via Lighthouse, Pinata, NFT.Storage status, all
  opt-in (`thirdparty/storage/`). Next: a live round trip per adapter (upload, read back from its gateway, hash
  match), THOT manifests to Arweave first, and an encrypted bundle format so bundles can go to public storage.
- Publish the transition ledger to a PYTHAI Hugging Face dataset beside `PYTHAI/savante-loop`.
- Add verifiable restore: rebuild from a published bundle and check it against the ledger.
- **Done when:** a fresh machine restores sAGI from a published bundle, and the ledger hash matches.

## Step 9: the PYTHAI estate

- Provide sAGI as a RAGE-aware agent: retrieval over its own docs, journal and ledger through RAGE.
- Offer a hosted demo Space under PYTHAI, with self-coding off and read-only.
- **Done when:** the Space answers questions about sAGI's own history from the ledger.

## v1.0.0, and the road to v2.0.0

**v1.0.0 is a milestone the operator called on 2026-12-11**, directly after v0.1.0. It marks the following as
working together:
- the engine;
- seventeen personas;
- verified local models (sAGIML);
- THOT generations;
- drAIML's reasoning requirements, run by the engine.

It does not claim the criteria below; they were written for 1.0.0 and now define **2.0.0**. CHANGELOG v1.0.0
lists which were open.

There are no dates. Each release adds 0.0.1 from 1.0.0, and a digit rolls over at 10. The table orders the
milestones and names the digit where each is checked; one that is not met by then carries over.

**What 2.0.0 means** (the former 1.0.0 criteria, plus RAGE, the persona interface and THOT knowledge):

1. **The engine is trustworthy unattended.** Steps 2 to 5 are done: self-edits are tested in CI, the governor
   catches capability growth, self-edits never touch release branches, and a 1,000-edit soak keeps the invariant.
2. **The officer gates without a human relay.** Step 7 is done: the strict verdict parser, Savante in CI, and a
   carrier that passed the carrier test.
3. **Every persona is carried and named.** The persona registry format, `SAGI_PERSONA`, and a THOT manifest per
   persona that verifies with `--root`. The genesis manifests are `stored` (Arweave), and the iNFT stays optional.
4. **Memory survives the machine.** Step 8 is done: a fresh machine restores sAGI from a published bundle, and
   the ledger hash matches.
5. **One documented delivery.** Step 6 is done: bankML, a Savante verdict on the same engine, dmind optional.
6. **Stable interfaces.** The Context API, `Mind`, the persona registry (`sagi.persona_registry/1`), the `thot`
   CLI and the storage `Source` are documented and kept compatible across releases, and a break is a rollover.
7. **Ready to be public.** DEPLOYMENT Gate 2's going-public note is cleared: every bundled persona and module has
   stated terms, or is removed.
8. **RAGE: information becomes knowledge.**
   - sAGI ingests openly licensed datasets by topic: Hugging Face (PYTHAI first) and other sources, each pinned
     by revision and sha256, and licence-gated.
   - It retrieves from them with ragesearch/1 (BM25, rank fusion).
   - It ingests further when an answer needs more.
   - Every ingested corpus is bound as a THOT manifest, so what an answer drew on can be named and verified.
9. **The persona and prompt interface.**
   - The menu and layout for choosing a persona, seeing its prompt, its engine requirements and its THOT
     generations, and its optional iNFT plan.
   - A drAIML consultation view: mode, audience, evidence and review.
   - The emergency line stays visible at every width.

**Milestones** (each needs its *done when* check to pass):

| at | milestone |
|---|---|
| 1.1.0 | RAGE: topic ingestion from pinned sources, ragesearch/1 retrieval, the corpus bound as THOT; drAIML answers with [n] evidence |
| 1.2.0 | the persona and prompt interface: menu, layout, persona card (prompt, engine requirements, THOT generations, iNFT plan), drAIML consultation view |
| 1.3.0 | step 2: CI on every push, the F3 prompts answered rather than edited |
| 1.4.0 | step 3: the governor test suite lands every capability-expanding candidate in the approval queue |
| 1.5.0 | step 4: remembered self-edits never move `master`; step 5: the 1,000-edit soak |
| 1.6.0 | step 7 (first half): strict verdict parser, page mirror refreshed, advisory Savante gate on self-edits |
| 1.7.0 | personas complete: genesis manifests stored, persona switching tested end to end |
| 1.8.0 | step 6: the standard delivery on a fresh machine; step 8: restore from a published bundle |
| 1.9.0 | release candidate: step 7 unattended in CI, interfaces frozen, Gate 2 cleared |
| 2.0.0 | every item in *what 2.0.0 means* holds on a fresh clone, under a Savante verdict |

2.0.0 is not given by the counter alone. The release after 1.9.9 is 2.0.0, and it is cut only when every item in
*what 2.0.0 means* holds; until then work continues on 1.9.9 unreleased.

## Ongoing

- Bump the pinned ezAGI and gitmind commits deliberately, one release at a time, and retest.
- Keep the bundled sAGI skill in step with cryptoAGI/savante canon, recording each sha256 in
  `docs/versioning.md`.
