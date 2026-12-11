# gitmind in sAGI — permanence of memory + rollback

sAGI integrates [gitmind](../../gitmind) (a git state monitor + backup/rollback layer for
self-modifying systems) through `kernel/gitmind_bridge.py`. It gives sAGI durable memory
of what it does to itself, and the ability to always return to a known-good state.

## state0 — the point of departure

`state0` is a git tag anchoring the genesis / baseline state. It is created on startup
(`mark_state0`) and re-anchored to the current stable baseline as the system is built.
sAGI can **always return to 0**: `return_to_state0(hard=True)` hard-resets the working
tree back to the state0 commit, undoing every self-edit since genesis. gitmind classifies
this as a self-initiated rollback and records it.

Because the `.gitmind/` ledger is gitignored, **memory survives a return-to-state0**: the
code goes back to genesis while the record of how it got there (and back) persists.


**From v0.0.6, state0 follows the release.** When a `vX.Y.Z` tag reachable from HEAD is newer than state0,
`mark_state0()` moves the anchor up to it, so returning to state0 undoes self-edits but keeps every released
file. Hard resets to anything older than the current release are refused (`guard_target`), and every hard reset
runs on a `sagi/restore-<sha>` branch, so `master` never moves. See TECHNICAL.md, "Recovery safety".

## Permanence of memory

- **Transition ledger** (`.gitmind/ledger.jsonl`) — every state change is snapshotted and
  classified as `advance` / `rollback` / `reset`. `selfcoder` snapshots after each applied
  self-edit (when *remember* is on).
- **git-bundle backups** — `backup_sync()` bundles the whole repo (`git bundle --all`) and
  replicates it to the local source (`.gitmind/backups/`, newest 3 kept). Runs
  automatically after each remembered self-edit (auto-backup), or manually from the admin
  panel.
- **restore from local** — `restore_from_local()` rebuilds repo state from the latest local
  bundle (verify → fetch → hard-reset). Even a state discarded from the working repo can be
  recovered from its bundle.

## The `.history` state switcher

`history(n)` lists recent states (from `git log --all --reflog`, so states left behind
after a rollback stay reachable), each flagged `is_head`, `is_state0`, `forgotten`.
`change_state(sha)` jumps the repo to any listed state. In the UI, the admin panel's
`.history` shows one row per state — **click to change state**.

## Memory toggles

- **remember (master)** — `selfcoder.remember`. ON (default) records self-edits into the
  durable gitmind context (ledger + backup). OFF = *forget*: self-edits still apply and
  commit locally (rollback stays safe) but are **not** recorded into durable context —
  "stop all memory from this moment".
- **per-memory forget** — each `.history` row has an on/off toggle (default on). Toggling
  one off forgets that specific state (`set_forgotten(sha, True)`), persisted in
  `data/forgotten.json` (survives resets) and dimmed in the UI.

## `kernel/gitmind_bridge.py` API

| Function | Purpose |
|---|---|
| `mark_state0(force=False)` | anchor state0 at HEAD (idempotent) |
| `state0_sha()` | the state0 commit sha |
| `return_to_state0(hard=True)` | always-return-to-0 (hard reset to state0) |
| `snapshot()` | record + classify the current transition into the ledger |
| `backup_sync()` | bundle the repo and replicate to local (and any sources) |
| `local_backups()` | newest-first list of local bundle filenames |
| `restore_from_local(label=None)` | rebuild state from a local bundle (latest if none) |
| `history(n=20)` | recent states for the switcher (with head/state0/forgotten flags) |
| `change_state(sha)` | jump the repo to any known state |
| `forgotten()` / `set_forgotten(sha, off)` | read / toggle the per-memory forget set |
| `rollback_to(sha, hard=False)` | generic rollback |
| `report()` | state + recent backups + rollback counts |

Backends: gitmind is model-agnostic and self-contained (stdlib + `git`). sAGI configures a
`LocalSource`; gitmind also supports IPFS/Arweave sources if you wire them in.
