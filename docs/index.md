# sAGI internal docs map

The internal map of the sAGI repository: every document, every source file, how they connect, and the
findings from a complete read of the code. The README is for newcomers; this map is for whoever maintains sAGI.

*Updated for release 1.0.0. Findings F1, F2 and F9 are fixed in 0.0.6; line numbers in the other findings refer to the 0.0.5 tree.*

## Documents

| document | audience | what it answers |
|---|---|---|
| [README.md](../README.md) | everyone | what sAGI is, quick start, links |
| [EXPLANATION.md](../EXPLANATION.md) | anyone curious | *why* sAGI is built this way: the ideas, in plain language |
| [USAGE.md](../USAGE.md) | operators | how to use it day to day: chat, self-edits, admin, recovery |
| [TECHNICAL.md](../TECHNICAL.md) | developers | how it works: modules, contracts, data flow, files on disk |
| [ROADMAP.md](../ROADMAP.md) | maintainers | what comes next, in ordered steps (no dates) |
| [DEPLOYMENT.md](../DEPLOYMENT.md) | maintainers | the when-ready deployment standard: the gates a release must pass |
| [docs/install.md](install.md) | operators | prerequisites, install, providers, troubleshooting |
| [docs/start.md](start.md) | new arrivals | the first fifteen minutes, step by step, with screenshots |
| [llms.txt](../llms.txt) | AI agents | the repository map in llmstxt.org format |
| [docs/reviews/drAIML-ui.md](reviews/drAIML-ui.md) | maintainers | drAIML's interface reviewed; what sAGI takes from it |
| [docs/architecture.md](architecture.md) | developers | the original kernel/body architecture note |
| [docs/gitmind.md](gitmind.md) | developers | memory permanence, state0, rollback, backups |
| [docs/savante-bonsai.md](savante-bonsai.md) | operators | the local Savante runtime on 1-bit / ternary Bonsai |
| [docs/local-engine.md](local-engine.md) | operators | running sAGI on bankML or mistral.rs (local Rust engines) |
| [docs/reviews/cryptoAGI-sagi.md](reviews/cryptoAGI-sagi.md) | maintainers | read-only review of the sAGI engine specs: 4 defects, 13 inconsistencies, THOT vectors reproduced |
| [docs/thot.md](thot.md) | operators, agents | THOT manifests: verify, identify, bind, store, inft-plan; checked against the spec vectors |
| [docs/sagiml.md](sagiml.md) | operators | sAGIML: verified local models from Hugging Face, browseML and bankML pins, bankML serve, mindx-gen39 optional |
| [docs/personas.md](personas.md) | operators, agents | sAGI is the engine; personas, `SAGI_PERSONA`, THOT with or without an iNFT |
| [docs/storage.md](storage.md) | operators | information storage: Arweave + Filecoin defaults, Pinata, NFT.Storage, safety |
| [docs/nvidia.md](nvidia.md) | operators | the NVIDIA cuTile path: CUDA 13.x, `tileiras`, cuTile Rust |
| [docs/REPOS.md](REPOS.md) | everyone | the map of every repository (4,929 across 100 owners), estate core first; `docs/repos.json` for sAGI |
| [docs/versioning.md](versioning.md) | maintainers | the rollover rule, the release steps, the three version numbers, skill provenance |
| [CHANGELOG.md](../CHANGELOG.md) | everyone | what changed in each release |
| [LICENSE](../LICENSE) | everyone | BANKON License (Modified MIT) · PYTHAI · RAGE |

## Source map (complete)

At 0.0.5, sAGI's own Python was 1,436 lines across 18 files (one the empty `kernel/util/__init__.py`), plus 3 prompt templates. 0.0.6 adds `body/local_engine.py`, the recovery rules in `kernel/gitmind_bridge.py`, and `tests/`.

### kernel/ (PROTECTED: the self-coding loop cannot reach it)

| file | lines | role | key symbols |
|---|---|---|---|
| `kernel/__init__.py` | 14 | package doc; reads `VERSION` | `__version__` |
| `kernel/paths.py` | 20 | canonical paths from the repo root; creates `data/` dirs at import | `ROOT`, `BODY_DIR`, `PROMPTS_DIR`, `DATA_DIR`, `ITERATIONS_DIR`, `BACKUPS_DIR`, `JOURNAL_FILE` |
| `kernel/runtime.py` | 84 | the trusted pivot: builds `Context`, wires gitmind + selfcoder, owns the `/` route, hot-reloads the body | `Context`, `ctx`, `index()`, `run()` |
| `kernel/invariant.py` | 68 | the contract each body file must keep, checked on an isolated import | `check(basename, path)`, `_CONTRACTS` |
| `kernel/selfcoder.py` | 193 | the self-modification pipeline | `SelfCoder.run`, `_pipeline`, `_apply`, `_pick_target`, `_generate`, `_critique` |
| `kernel/sandbox.py` | 64 | path containment to `body/*.py`, 256 KiB cap, syntax check, isolated import | `resolve_body_target`, `check_size`, `syntax_ok`, `isolated_import`, `SandboxViolation` |
| `kernel/governor.py` | 86 | kill switch, capability-change classifier, approval queue + its UI | `Governor.classify_change`, `enqueue`, `render_approvals` |
| `kernel/rollback.py` | 65 | per-file backups and path-scoped git commits | `backup_file`, `commit`, `restore_file`, `current_sha` (`revert_to` removed in 0.0.6: an unguarded hard reset) |
| `kernel/journal.py` | 29 | append-only JSONL audit log | `write`, `recent` |
| `kernel/gitmind_bridge.py` | 264 | state0 anchor (follows the release), recovery floor + restore branches, transition ledger, bundles, restore, history, forget list | `mark_state0`, `return_to_state0`, `snapshot`, `backup_sync`, `restore_from_local`, `history`, `change_state`, `set_forgotten` |
| `kernel/util/json_extract.py` | 79 | tolerant JSON-from-LLM parser (from mindX) | `extract_json` |

### body/ (MUTABLE: sAGI rewrites these)

| file | lines | contract (enforced by `invariant.py`) | role |
|---|---|---|---|
| `body/ui.py` | 218 | `render(ctx)` | the easyAGI page: theme, header (token meter, model picker, dark toggle, admin), chat, admin drawer, fallback chat |
| `body/mind.py` | 120 | class `Mind` with `answer`, `classify` | provider via `webmind`, the system prompt, intent routing, model list, coder choice |
| `body/theme.py` | 30 | `apply()` | colours and background: the target for appearance edits |
| `body/aisdk.py` | 173 | none | `TokenMeter`, `ChatKit` (streaming, stop, regenerate, `<think>` view, self-edit result view) |
| `body/local_engine.py` | 105 | none | `LocalEngine`: a webmind chatter for any OpenAI-compatible local engine (bankML, mistral.rs); `from_env()` reads `SAGI_ENGINE_URL` |
| `body/sandbox_target.py` | 16 | none | zero-blast-radius practice target |
| `body/prompts/system.md` | 2 | — | the operator's addendum to `sAGI.prompt` (0.0.7; the self-description moved to `sAGI.prompt`) |
| `body/prompts/codegen.md` | 27 | — | the code-generation template (`{directive}`, `{target}`, `{original}`) |
| `body/prompts/critique.md` | 13 | — | the critique template, which ends with `FINAL_SCORE:` |

### Everything else

| path | role |
|---|---|
| `run.py` | entrypoint: `kernel.runtime.run()` |
| `sAGI.prompt` | the default system prompt (protected): architecture, engines, storage defaults Arweave + Filecoin |
| `modules/nvidia/` | `detect.py` + `__main__.py` (GPU / CUDA 13 / tileiras / Rust status); `cutile-rs/` vendored cuTile Rust (Apache-2.0) |
| `thot/` | `keccak.py` (pure keccak256), `manifest.py` (sagi.thot_manifest/1), `inft.py` (unsigned iNFT plan), `__main__.py` (CLI); fixtures in `tests/fixtures/thot/` |
| `sagiml/` | `catalog.json` (7 pinned models), `__init__.py` (find, verify, fetch, convert, pin, serve, stop), `__main__.py` (CLI) |
| `personas/` | `registry.json` (17 personas, source repo@commit, licence, THOT source), `__init__.py` (loader), one folder per persona; `tools/bind_personas.py` binds the sAGI-side manifests |
| `thirdparty/storage/` | `base.py` (Source, HTTP helper), `arweave.py`, `lighthouse.py`, `pinata.py`, `nftstorage.py`, registry in `__init__.py` |
| `skills/` | operator skill snapshots: kept in the private development repository, not published |
| `tools/repos.txt` | the repository list (tab-separated, estate core first), from `tools/repo_map.py` |
| `tests/` | `test_recovery.py` (F1/F2 end to end on a clone), `test_local_engine.py`, `test_storage.py`, `test_modules.py`, `test_core.py`; run `python -m pytest -q tests` |
| `tools/repo_map.py` | regenerates `docs/REPOS.md` + `docs/repos.json` with `gh` (`--public-only` before going public) |
| `VERSION`, `scripts/bump_version.py` | the release number and its +0.0.1 rollover tool |
| `requirements.txt`, `requirements-savante.txt`, `requirements-storage.txt`, `requirements-dev.txt`, `pyproject.toml`, `install.sh`, `.env.example` | install |
| `savante/` | Savante-on-Bonsai: the local-first page build, the facet canon, the benchmark, test scripts |
| `.claude/skills/sagi/` (SKILL.md, .memory, .history), `.claude/agents/savante.md`, `.claude/agents/sAGI.agent` | the sAGI review skill with its improve.skill loop, the Savante charter, and the agent-class facet (canon from cryptoAGI/savante, byte-identical) |
| `.claude/skills/sagi-agent/SKILL.md` | sAGI as a skill: working on this repo, its loop and its releases |
| `.claude/agents/sAGI.agent.skills.md` | which skills go with the sAGI.agent facet, and the storage defaults |

### Runtime state (gitignored)

| path | written by | survives "return to state0" |
|---|---|---|
| `data/journal.jsonl` | `kernel/journal.py` | yes |
| `data/iterations/*.py` | `selfcoder._pipeline` (candidates) | yes |
| `data/backups/*.bak` | `rollback.backup_file` | yes |
| `data/forgotten.json` | `gitmind_bridge.set_forgotten` | yes |
| `.gitmind/ledger.jsonl`, `.gitmind/backups/*.bundle` | gitmind | yes |
| `.env` | you (from `.env.example`) | yes |

## How a request flows

```
browser → kernel.runtime.index() → body.ui.render(ctx) → aisdk.ChatKit.send()
        → Mind.classify(q)
            ├─ "normal"      → Mind.answer(q, on_token)   (executor thread, streamed through a queue)
            └─ "self_modify" → SelfCoder.run(q) → _pipeline
                   pick target → generate → size/syntax → write candidate to data/iterations/
                   → isolated import → invariant.check → critique ≥ 0.6
                   → governor: capability-expanding?  yes → approval queue (admin drawer)
                                                      no  → _apply: backup → write live → re-import
                                                             → path-scoped git commit → journal
                                                             → gitmind snapshot + bundle (if remembering)
                   → ctx.request_reload() → importlib.reload(mind, ui) → page reload
```

## Findings from the complete read

Each finding is evidence from the code, with a proposed step in [ROADMAP.md](../ROADMAP.md).

### High

- **F1. FIXED in 0.0.6. "Return to state0" would delete the release.** `gitmind_bridge.mark_state0()` (kernel/gitmind_bridge.py:63)
  only creates the tag if none exists, and the pushed `state0` tag is `5a5a8a8`. That commit has none of
  `LICENSE`, `VERSION`, `requirements*.txt`, `install.sh`, `pyproject.toml`, `savante/` or `.claude/`. Admin →
  **⤺ state0** runs `git reset --hard 5a5a8a8` (lines 72-81), which removes them from the checkout and moves
  `master` back. The `.history` switcher (`change_state`, line 167) can hard-reset to any listed commit the
  same way. → ROADMAP step 1.
- **F2. FIXED in 0.0.6. Hard resets stayed allowed for the rest of the process.** Lines 80, 92 and 136 set
  `GITMIND_ALLOW_HARD=1` in `os.environ` and never clear it, so after the first hard reset, every later gitmind
  rollback in the process may also be hard. → step 1.
- **F3. The intent classifier misroutes ordinary requests.** `Mind.classify` (body/mind.py:72) treats any
  change-verb plus any UI-ish word as a self-edit request. Verified: "write the text of a poem about rain"
  and "show me the code for quicksort" both route to `self_modify`, so the selfcoder tries to rewrite
  `ui.py` instead of answering. → step 2.

### Medium

- **F4. The codegen prompt omits the theme contract.** `invariant.py` requires `apply()` in `theme.py`
  (line 23), and `_pick_target` sends every appearance request there (selfcoder.py:150). But
  `prompts/codegen.md` lists hard requirements only for `ui.py` and `mind.py`, so `theme.py` rewrites succeed
  only when the model happens to keep `apply()`. `critique.md` has the same gap. → step 2.
- **F5. The critique fails open.** When `FINAL_SCORE:` is missing, `_critique` takes the last number between
  0 and 1 anywhere in the reply (selfcoder.py:179-183), which can come from quoted code. If nothing parses, it
  returns `None` and the edit proceeds. → step 2.
- **F6. The governor's capability net has gaps.** `_RISK_PATTERNS` (governor.py:22) catch `os`, `subprocess`,
  `socket`, `eval`, `exec`, `requests`, `httpx`, `urllib` and `open(..., 'w'|'a')`. They do not catch
  `pathlib` writes (`write_text`, `unlink`), `importlib`, `aiohttp`, `ctypes`, `pickle`, or `from os import …`.
  → step 3.
- **F7. The approval queue lives in memory.** `Governor.pending` is lost on restart, and pending edits are
  journalled as `pending_approval` with no way to resume them. → step 3.
- **F8. Partly fixed in 0.0.6. There were no tests.** 0.0.6 adds `tests/` for recovery, the engine, rollover, sandbox, invariant and governor; the classifier and prompt contracts are still untested. The invariant, sandbox containment, governor
  classifier, rollover script and classifier all have pure functions that are easy to test. → step 2.

### Low

- **F9. FIXED in 0.0.6. A stale message named the wrong `.env`.** body/mind.py:63 tells users to add a key to
  `easyAGI/.env`; it should say the repo root `.env`.
- **F10. The app tries to open a browser on startup.** `ui.run(...)` (runtime.py:84) has no `show=False`, so
  headless hosts log Chromium zygote errors. Port 8081 is hard-coded.
- **F11. Two helpers were unused.** `rollback.revert_to` (removed in 0.0.6) and `kernel/util/json_extract.extract_json` have no
  callers.
- **F12. `.env` is read from the working directory.** `webmind.api.APIManager` opens `.env` relative to the
  CWD, so sAGI must be started from the repo root (documented in install.md).
- **F13. The journal grows without bound.** Nothing rotates `data/journal.jsonl` or `data/iterations/`.
- **F14. Self-edits commit onto whatever branch is checked out** (restores already move to `sagi/restore-*` in 0.0.6), including `master` in a clone, so a
  remembered self-edit can land beside release commits. → step 4.

### Strengths worth keeping

- `kernel/` is out of reach by construction: `resolve_body_target` resolves the real path and refuses anything
  outside `body/*.py`, including symlink and `../` escapes.
- Every applied self-edit is validated twice (candidate, then the live file) and restored on failure.
  Commits are path-scoped, so a self-edit never sweeps in unrelated dirty files.
- `ui.py` keeps a fallback chat and wraps the theme in a guard, so a broken `aisdk.py` or `theme.py` cannot
  remove input and output.
- The audit journal and gitmind's ledger live outside `body/`, so the loop cannot rewrite its own history.
