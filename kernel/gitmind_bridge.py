"""kernel.gitmind_bridge — permanence of memory + rollback via gitmind (PROTECTED).

Wraps the gitmind library to give sAGI:
  * a permanent, append-only ledger of every state transition (advance / rollback
    / reset) — the durable memory of what the system did to itself;
  * git-bundle backups of the whole repo, replicated to a local source;
  * a genesis anchor `state0` (the point of departure) and the ability to ALWAYS
    return to it — a hard reset to state0 that undoes every self-edit since genesis.

The .gitmind/ ledger is gitignored, so it SURVIVES a return-to-state0 reset: the
code goes back to genesis while the memory of how it got there (and back) persists.

Recovery safety (v0.0.6, ROADMAP step 1):
  * state0 follows the release: when a vX.Y.Z tag reachable from HEAD is newer than
    state0, state0 is re-anchored to it, so "return to state0" never removes the
    released files (LICENSE, VERSION, install, docs).
  * hard resets refuse targets older than the current release unless the caller passes
    allow_pre_release=True.
  * a hard reset never moves master: it first switches to a sagi/restore-<sha> branch
    at HEAD, and the reset moves that branch.
  * GITMIND_ALLOW_HARD is set only for the duration of one call, then restored.
"""
from __future__ import annotations

import asyncio
import logging
import os
import subprocess
from contextlib import contextmanager
from typing import Any, Dict, Iterator, Optional, Tuple

import json

from gitmind import GitMind, LocalSource

from kernel.paths import DATA_DIR, ROOT

STATE0 = "state0"
log = logging.getLogger("sAGI.gitmind")


def _bundle_sources() -> list:
    """Local bundles always. Third-party storage receives bundles only when
    SAGI_STORAGE_BUNDLES=1 as well as SAGI_STORAGE: a bundle is the whole repository,
    and Arweave or public IPFS would publish it permanently."""
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except Exception:
        pass
    extra = []
    if os.environ.get("SAGI_STORAGE_BUNDLES") == "1":
        try:
            from thirdparty.storage import enabled_sources
            extra = enabled_sources()
        except Exception as e:  # storage is optional; never block start-up
            log.warning("storage sources unavailable: %s", e)
    return [LocalSource(ROOT), *extra]


_gm = GitMind(repo_root=ROOT, sources=_bundle_sources())

# per-memory forget list (state shas toggled off). Persisted in gitignored data/
# so it is runtime state and survives a return-to-state0 reset.
_FORGOTTEN_FILE = DATA_DIR / "forgotten.json"


def forgotten() -> set:
    try:
        return set(json.loads(_FORGOTTEN_FILE.read_text()))
    except Exception:
        return set()


def set_forgotten(sha: str, off: bool) -> None:
    """Toggle a single memory: off=True forgets it, off=False remembers it."""
    s = forgotten()
    s.discard(sha)
    if off:
        s.add(sha)
    try:
        _FORGOTTEN_FILE.write_text(json.dumps(sorted(s)))
    except Exception:
        pass


def _git(*args: str) -> Optional[str]:
    r = subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def _is_ancestor(older: str, newer: str) -> bool:
    return subprocess.run(["git", "merge-base", "--is-ancestor", older, newer],
                          cwd=str(ROOT), capture_output=True).returncode == 0


@contextmanager
def _hard_reset_allowed() -> Iterator[None]:
    """Allow gitmind a hard reset for one call only, then restore the previous value
    (F2: the flag used to stay set for the rest of the process)."""
    prev = os.environ.get("GITMIND_ALLOW_HARD")
    os.environ["GITMIND_ALLOW_HARD"] = "1"
    try:
        yield
    finally:
        if prev is None:
            os.environ.pop("GITMIND_ALLOW_HARD", None)
        else:
            os.environ["GITMIND_ALLOW_HARD"] = prev


# ── releases: the floor recovery may not go below ───────────────────────────
def release_tag() -> Optional[str]:
    """The newest vX.Y.Z tag reachable from HEAD, or None."""
    return _git("describe", "--tags", "--abbrev=0", "--match", "v[0-9]*.[0-9]*.[0-9]*")


def release_sha() -> Optional[str]:
    tag = release_tag()
    return _git("rev-list", "-n", "1", tag) if tag else None


def guard_target(sha: str, allow_pre_release: bool = False) -> Optional[str]:
    """None if a hard reset to `sha` is allowed, else the reason it is refused.
    A target must be the current release or a descendant of it: anything older
    would delete released files from the checkout (F1)."""
    full = _git("rev-parse", "--verify", "-q", f"{sha}^{{commit}}")
    if not full:
        return f"unknown commit {sha}"
    rel = release_sha()
    if rel is None or allow_pre_release or _is_ancestor(rel, full):
        return None
    return (f"refused: {full[:8]} is older than release {release_tag()}; resetting there would "
            f"remove released files. Use git by hand, or pass allow_pre_release=True.")


RESTORE_PREFIX = "sagi/restore-"


def _leave_protected_branch(target: str) -> Tuple[Optional[str], Optional[str]]:
    """Before a hard reset, switch to a new sagi/restore-<target> branch at the current
    HEAD (the working tree is untouched), so the reset moves that branch and never
    master. Returns (branch, None), or (None, reason) when the switch did not happen,
    in which case the caller must not reset. A restore branch is never reused, so
    commits made on an earlier one are never orphaned."""
    branch = _git("rev-parse", "--abbrev-ref", "HEAD")
    if not branch:
        return None, "cannot read the current branch"
    if branch == "HEAD" or branch.startswith(RESTORE_PREFIX):
        return branch, None                    # detached, or already on a restore branch
    base = f"{RESTORE_PREFIX}{_git('rev-parse', '--short', target) or 'x'}"
    name, n = base, 1
    while _git("rev-parse", "--verify", "-q", f"refs/heads/{name}"):
        n += 1
        name = f"{base}-{n}"
    _git("checkout", "-q", "-b", name)
    if _git("rev-parse", "--abbrev-ref", "HEAD") != name:
        return None, f"refused: could not switch to {name}, so {branch} would move; nothing was reset"
    return name, None


def _hard_reset(sha: str, allow_pre_release: bool = False) -> Dict[str, Any]:
    reason = guard_target(sha, allow_pre_release)
    if reason:
        return {"ok": False, "error": reason}
    branch, why = _leave_protected_branch(sha)
    if why:
        return {"ok": False, "error": why}
    with _hard_reset_allowed():
        res = _gm.rollback_to(sha, hard=True)
    return {**res, "branch": branch}


# ── state0: the point of departure ──────────────────────────────────────────
def state0_sha() -> Optional[str]:
    return _git("rev-list", "-n", "1", STATE0)


def mark_state0(force: bool = False) -> Optional[str]:
    """Anchor state0, the point of departure sAGI can always return to.

    With no anchor, state0 is the current release (or HEAD if there is no release).
    When a release reachable from HEAD is newer than state0, state0 moves up to it,
    so returning to state0 keeps every released file. force=True re-anchors at HEAD."""
    if force:
        _git("tag", "-f", STATE0)
        return state0_sha()
    s0, rel = state0_sha(), release_sha()
    if rel and (not s0 or (s0 != rel and _is_ancestor(s0, rel))):
        _git("tag", "-f", STATE0, rel)
    elif not s0:
        _git("tag", "-f", STATE0)
    return state0_sha()


def return_to_state0(hard: bool = True) -> Dict[str, Any]:
    """Return the code to state0. hard=True resets to it on a sagi/restore-* branch
    (master stays where it is); gitmind records a self-initiated rollback and the
    .gitmind memory ledger survives."""
    sha = mark_state0()
    if not sha:
        return {"ok": False, "error": "no state0 anchor"}
    if not hard:
        return _soft_rollback(sha)
    return _hard_reset(sha)


# ── permanence + monitoring ─────────────────────────────────────────────────
def snapshot() -> Dict[str, Any]:
    """Record the current state and classify the transition into the ledger."""
    return _gm.snapshot()


def _soft_rollback(sha: str, allow_pre_release: bool = False) -> Dict[str, Any]:
    """gitmind's soft rollback reverts sha..HEAD as new commits on the current branch,
    so it gets the same floor as a hard reset: never back past the release."""
    reason = guard_target(sha, allow_pre_release)
    if reason:
        return {"ok": False, "error": reason}
    return _gm.rollback_to(sha, hard=False)


def rollback_to(sha: str, hard: bool = False, allow_pre_release: bool = False) -> Dict[str, Any]:
    if hard:
        return _hard_reset(sha, allow_pre_release)
    return _soft_rollback(sha, allow_pre_release)


def backup_sync() -> Dict[str, Any]:
    """Bundle the whole repo and replicate it (blocking — runs the async backup)."""
    return asyncio.run(_gm.backup())


# ── maintain state from local gitmind bundles ───────────────────────────────
_BACKUP_DIR = ROOT / ".gitmind" / "backups"


def local_backups() -> list:
    """Newest-first list of local bundle filenames (the durable local state store)."""
    if not _BACKUP_DIR.exists():
        return []
    return [p.name for p in sorted(_BACKUP_DIR.glob("*.bundle"),
                                   key=lambda f: f.stat().st_mtime, reverse=True)]


def restore_from_local(label: Optional[str] = None, hard: bool = True) -> Dict[str, Any]:
    """Rebuild repo state from a locally-stored gitmind bundle (latest if label is
    None). This is how sAGI maintains/recovers state offline — even commits lost
    from the working repo can be restored from the local bundle store."""
    bundles = sorted(_BACKUP_DIR.glob("*.bundle"),
                     key=lambda f: f.stat().st_mtime, reverse=True) if _BACKUP_DIR.exists() else []
    if not bundles:
        return {"ok": False, "error": "no local bundles"}
    bundle = (_BACKUP_DIR / label) if label else bundles[0]
    if not bundle.exists():
        return {"ok": False, "error": f"no such bundle: {label}"}
    if subprocess.run(["git", "bundle", "verify", str(bundle)],
                      cwd=str(ROOT), capture_output=True).returncode != 0:
        return {"ok": False, "error": "bundle failed verification"}

    branch = _git("rev-parse", "--abbrev-ref", "HEAD") or "master"
    if branch.startswith(RESTORE_PREFIX):
        branch = "master"                          # bundles carry the real branches
    before = _git("rev-parse", "HEAD")
    if _git("fetch", "-q", str(bundle), branch) is None:
        return {"ok": False, "error": f"bundle has no branch {branch}", "from_bundle": bundle.name}
    target = _git("rev-parse", "FETCH_HEAD")
    if not target:
        return {"ok": False, "error": "could not read bundle head"}
    if hard:
        reason = guard_target(target)
        if reason:
            return {"ok": False, "error": reason, "from_bundle": bundle.name}
        on, why = _leave_protected_branch(target)
        if why:
            return {"ok": False, "error": why, "from_bundle": bundle.name}
        _gm.mark_self_rollback()                   # classify the restore as self-initiated
        _git("reset", "--hard", target)
    else:
        on = branch
    after = _git("rev-parse", "HEAD")
    _gm.snapshot()                                 # record the transition permanently
    return {"ok": after == target, "from_bundle": bundle.name,
            "from": before, "to": after, "branch": on}


def history(n: int = 20) -> list:
    """Recent states for the switcher. Sourced from --all --reflog so states
    visited then left behind (e.g. after a rollback) remain reachable to jump
    back to. Deduped by sha, newest first."""
    raw = _git("log", "--all", "--reflog", "--date-order",
               f"-n{n * 3}", "--pretty=%H\x1f%h\x1f%s\x1f%cs") or ""
    head, s0, forget = _git("rev-parse", "HEAD"), state0_sha(), forgotten()
    seen, out = set(), []
    for line in raw.splitlines():
        parts = line.split("\x1f")
        if len(parts) < 4 or parts[0] in seen:
            continue
        seen.add(parts[0])
        out.append({"sha": parts[0], "short": parts[1], "subject": parts[2], "date": parts[3],
                    "is_head": parts[0] == head, "is_state0": parts[0] == s0,
                    "forgotten": parts[0] in forget})
        if len(out) >= n:
            break
    return out


def change_state(sha: str, hard: bool = True) -> Dict[str, Any]:
    """Jump the repo to a known state (the history switcher). Refuses states older
    than the current release; resets on a sagi/restore-* branch, never on master."""
    return rollback_to(sha, hard=hard)


def report() -> Dict[str, Any]:
    return _gm.report()
