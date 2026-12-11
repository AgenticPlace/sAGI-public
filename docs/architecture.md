# sAGI architecture

*Release 1.0.0 (see [versioning.md](versioning.md)). Install: [install.md](install.md). Local Savante runtime: [savante-bonsai.md](savante-bonsai.md).*

sAGI is a self-modifying agent with a **protected kernel** and a **mutable body**. The
kernel guarantees the invariants the system must never lose; the body is everything sAGI
is free to rewrite.

```
run.py → kernel.runtime.run()
   │
kernel/ (PROTECTED — the auto self-coding loop may not edit these)
   runtime.py    trusted pivot: owns the '/' route (input) + render (output), hot-reloads body
   invariant.py  the contract every self-edit must preserve (input + output)
   selfcoder.py  the self-modification loop
   sandbox.py    safety boundary: path containment to body/, size cap, syntax + isolated import
   rollback.py   git-backed versioning (commit scoped to the edited file; revert; backups)
   governor.py   kill switch + capability-change classification + approval queue
   gitmind_bridge.py  permanence of memory + state0 rollback (see gitmind.md)
   journal.py    append-only audit log of self-edits (data/journal.jsonl)
   util/json_extract.py  tolerant LLM-JSON parsing
   paths.py      canonical locations (ROOT, BODY_DIR, DATA_DIR, …)
body/ (MUTABLE — sAGI rewrites these)
   ui.py            easyAGI frontend — render(ctx): app-bar + chat surface
   mind.py          Mind: answer / classify / models / set_model / coder
   theme.py         apply(): the visual expression (background, colors, fonts)
   aisdk.py         in-house chat toolkit: TokenMeter, ChatKit (streaming/stop/regenerate)
   prompts/         system.md (operator addendum to ../sAGI.prompt), codegen.md, critique.md
   sandbox_target.py  a designed-safe scratch file for practicing self-edits
```

## The invariant

The system must always be able to **(1) take an input** and **(2) show a response**.
`kernel/invariant.py` encodes this as required symbols per body file:
- `ui.py` → `render(ctx)` (the output channel)
- `mind.py` → `Mind` with `answer` and `classify` (input handling)
- `theme.py` → `apply()` (visual, applied guarded so it can't break input/output)

A candidate self-edit that would break its file's contract fails the invariant check and
is never promoted. `body/ui.py` also wraps the theme and the aisdk chat kit in try/except
with a minimal fallback, so even a broken body edit keeps input→output alive.

## The self-modification loop (`kernel/selfcoder.py`)

```
user input → body/mind.py classify():
  normal query      → mind.answer() via the chatter, streamed
  self-modify intent → selfcoder.run():
    1. pick target in body/ (appearance→theme.py, reasoning→mind.py, else ui.py;
       or an explicit body/<file>.py)
    2. LLM generates the full new file (codegen prompt + sAGI system/tooling context)
    3. static gates: size cap, py_compile
    4. write candidate to data/iterations/ (live file untouched)
    5. isolated import + INVARIANT check + LLM critique (≥ threshold)
    6. governor gate: body edit → auto-apply; capability-expanding → approval queue
    7. backup + write live + re-validate → git commit (scoped to the file) → journal
       → gitmind snapshot (+ backup if remembering)
    8. ANY failure at 3–7 → restore original, journal 'rejected', report
  → always: show a response (success + diff, or failure + reason)
```

Intent classification (`Mind.classify`) routes a change-verb plus an app/appearance term
(create/change/make/add/… + ui/background/color/token/counter/…) to self-modify; plain
questions stay normal.

## Safety

- **Sandbox path containment** — self-edits can only touch `body/*.py` (kernel/ is
  unreachable to the loop); realpath check, no symlink escape, `.py` only, size cap.
- **Validation gates** — syntax, isolated import, invariant, critique; **auto-revert** on
  any failure (git + direct file restore).
- **Governor** — a kill switch disables all self-editing; capability-expanding edits
  (subprocess/eval/sockets/fs-delete/network) go to a human-approval queue.
- **git-backed rollback** — every applied edit is a scoped commit; `return to state0`
  hard-resets to the genesis anchor; gitmind bundles preserve discarded states.
- **Recursion / audit** — self-edits are logged to `journal.py`; gitmind records every
  transition permanently.

## Reuse

- **ezAGI** (installed from [easyGLM/ezAGI](https://github.com/easyGLM/ezAGI), imported): `webmind.chatter` (providers + streaming + usage),
  `webmind.api.APIManager`, memory, reasoning.
- **mindX**: the self-modification safety pattern (backup → validate → commit → reload →
  auto-revert) and `utils.json_extract`.
- **gitmind** ([Professor-Codephreak/gitmind](https://github.com/Professor-Codephreak/gitmind)): state monitoring, bundle backups, and rollback — see [gitmind.md](gitmind.md).
- **Engine and personas**: sAGI is the engine (kernel + body). A `.persona` is an identity it carries in its
  prompt (`personas/`, `SAGI_PERSONA`, the persona menu); the selfcoder always works as the engine, never as a
  persona. Savante is one persona; it is also the release gate.
- **Savante** ([cryptoAGI/savante](https://github.com/cryptoAGI/savante)): the read-only review office, as the bundled sAGI skill + agent charter in `.claude/` and the local Bonsai runtime in `savante/`.
