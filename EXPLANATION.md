# sAGI explained

*Plain language: what sAGI is, why it's built this way, and what it isn't.*

## The idea

Most software changes when a person edits it. sAGI can edit itself. Ask it to "make the background darker" or
"add a clock to the header", and it writes a new version of its own source code, checks that version, and
switches to it while it's running.

That is powerful and risky. A program that rewrites itself can just as easily break itself. So the real
subject of sAGI isn't self-modification as such; it's **self-modification that can't destroy the thing doing
the modifying**.

## One promise

sAGI keeps one promise through every change: **it can always take an input and show a response.**

Every self-edit is measured against that promise. If a new version of the interface can't show a chat box, or a
new version of the reasoning can't answer, the edit is refused and the old code stays. That promise is the
*invariant*.

## Two layers: a protected core and a mutable body

sAGI is split in two, like a person with a skeleton and muscles:

- **The kernel** is the skeleton. It holds the promise, runs the self-editing loop, keeps the audit trail and
  knows how to roll back. sAGI **cannot** edit its kernel; only people can.
- **The body** is the muscles: the interface, the reasoning, the look, the prompts. sAGI **can** rewrite these
  freely, as long as the promise holds.

Because the safety machinery lives where the self-editing loop can't reach, no self-edit can switch off the
checks that judge it.

## How a self-edit stays safe

A self-edit passes through gates, and any failure sends it back:

1. **Write it somewhere harmless first.** The new code goes into a scratch area, not over the live file.
2. **Does it even run?** It must be valid Python, and it must load on its own.
3. **Does it keep the promise?** The kernel checks it still offers what the interface or the reasoning needs.
4. **Is it a good change?** A second model pass scores the edit, and low scores are rejected.
5. **Does it reach for new powers?** If the edit starts using things it didn't use before (running programs,
   opening network connections, deleting files), it waits for a human to approve it.
6. **Commit, or undo.** If it passes, the old file is backed up, the new one goes live and is checked once more,
   and the change is committed to git. If anything fails, the original is put back.

Every outcome, accepted or refused, goes into a journal that sAGI itself cannot rewrite.

## Memory that outlives the code

sAGI keeps a durable memory of what it has done to itself, through **gitmind**:

- a **ledger** of every change, every rollback and every reset;
- **bundles**, which are complete backups of the repository after each remembered edit;
- **state0**, a genesis point it can always return to.

The memory is stored apart from the code. When sAGI rolls its code back, it still remembers how it got there and
how it came back. You can also tell it to **forget**: switch memory off, or switch off individual memories in
the history.

## Savante: the one who watches

Savante is sAGI's oversight office. She is read-only by charter: she reviews, she never acts. A claim is
**known** when it survives verification against evidence, and **not yet known** otherwise; there is no third
state. Her verdicts are APPROVE, APPROVE_WITH_CONDITIONS, REJECT or DEFER. She has gated every sAGI release since
v0.0.3. She can run on a 1-bit model on an ordinary CPU, so oversight doesn't depend on a cloud.

## Where sAGI comes from

sAGI is a **PYTHAI** project by Professor Codephreak, released under the **BANKON** License, and built alongside
**RAGE**, the Retrieval Augmented Generative Engine. It reuses ezAGI's provider layer and mindX's
self-modification safety pattern (backup → validate → commit → reload → auto-revert), and adds gitmind for
memory.

## What sAGI is not

- **Not a bigger model.** The intelligence comes from whichever model you plug in. sAGI is the structure around
  it.
- **Not unbounded.** It edits only its body, only in Python files, only within size limits, and only past the
  gates.
- **Not finished.** The [roadmap](ROADMAP.md) lists what comes next, and [docs/index.md](docs/index.md) lists
  the known weaknesses honestly.
