"""kernel.conversation_memory — a conversation held as context through gitmind, .memory and .history (PROTECTED).

A persona may keep a conversation across sessions for one subject. drAIML keeps one per **.patient**. Each subject
has its own folder:

    <SAGI_MEMORY_DIR or ~/.local/share/sagi>/<kind>s/<label>/
        .memory     append-only JSONL: one line per turn, exactly as it happened. Never edited or reordered; a
                    wrong line is corrected by a later line (the savante-loop / jaimla-loop shape)
        .history    DERIVED from .memory, byte for byte reproducibly: what the subject has said, in order, and
                    what was asked of them. It is the context a new session starts from
        .git/       a git repository of its own: each turn is a commit, so the record is tamper-evident
        .gitmind/   gitmind's ledger of that repository's state (a ledger only: no bundle, no remote)

What this module refuses, because a conversation about a person's health is theirs:
- the folder is never inside the sAGI repository (sAGI's own git history is pushed to GitHub);
- the repository must have **no remote**: a remote is refused at every write, and nothing here pushes;
- no third-party storage (Arweave, IPFS, Filecoin): gitmind gets a LocalSource only;
- folders are created owner-only (0700) and files 0600, written without following symlinks;
- git runs with a cleaned environment (no inherited GIT_* variables, no global or system config, no hooks)
  and cannot discover a repository above the subject's folder, so a turn is never committed anywhere else;
- every git step is checked: a failure refuses the turn instead of passing silently;
- a label is a local name chosen by the operator (letters, digits, - _ .). It must not be a real name or an
  identifier; the persona never asks for one.

This lives in kernel/ so that sAGI's self-edits cannot change where conversations are written or who may read
them.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from kernel.paths import ROOT

SCHEMA = "sagi.conversation_memory/1"
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


# environment variables that make git act on another repository, index or object store
REDIRECTS = {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
             "GIT_COMMON_DIR", "GIT_NAMESPACE", "GIT_CEILING_DIRECTORIES", "GIT_DISCOVERY_ACROSS_FILESYSTEM"}


class MemoryRefused(RuntimeError):
    pass


def base_dir() -> Path:
    return Path(os.environ.get("SAGI_MEMORY_DIR") or Path.home() / ".local" / "share" / "sagi").expanduser()


class ConversationMemory:
    def __init__(self, kind: str, label: str, root: Optional[Path] = None):
        if not LABEL.fullmatch(label or "") or not re.fullmatch(r"[a-z]+", kind or ""):
            raise MemoryRefused("a label is letters, digits, '-', '_' or '.', up to 64 characters (a local name, "
                                "never a real name or an identifier)")
        self.kind, self.label = kind, label
        self.dir = (Path(root) if root else base_dir()) / f"{kind}s" / label
        self._outside_repo()
        self.memory = self.dir / ".memory"
        self.history = self.dir / ".history"

    def _outside_repo(self) -> None:
        """Checked when opened and again at every write (a folder swapped for a symlink later is caught)."""
        try:
            self.dir.resolve().relative_to(ROOT.resolve())
        except ValueError:
            return
        raise MemoryRefused(f"{self.dir} is inside the sAGI repository, whose history is pushed; choose "
                            "SAGI_MEMORY_DIR outside it")

    # ---- git, local only ----------------------------------------------------------------------------------------
    def _git(self, *args: str) -> subprocess.CompletedProcess:
        """git in this subject's folder only: no inherited GIT_* variables (GIT_DIR, GIT_WORK_TREE, GIT_INDEX_FILE
        ... would point the commit at another repository), no global or system config, no hooks, and no
        discovery of a repository above the folder."""
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update({"GIT_AUTHOR_NAME": "sAGI", "GIT_AUTHOR_EMAIL": "sagi@localhost",
                    "GIT_COMMITTER_NAME": "sAGI", "GIT_COMMITTER_EMAIL": "sagi@localhost",
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                    "GIT_CEILING_DIRECTORIES": str(self.dir.parent)})
        return subprocess.run(["git", "-c", f"core.hooksPath={os.devnull}", "-C", str(self.dir), *args],
                              capture_output=True, text=True, timeout=20, env=env)

    def _ok(self, *args: str) -> subprocess.CompletedProcess:
        r = self._git(*args)
        if r.returncode:
            raise MemoryRefused(f"git {args[0]} failed in {self.dir}: {(r.stderr or r.stdout).strip()[:200]}")
        return r

    def _ensure(self) -> None:
        self._outside_repo()
        for d in (self.dir.parent.parent, self.dir.parent, self.dir):
            if not d.exists():                   # an existing folder (e.g. one the operator chose) keeps its mode
                d.mkdir(mode=0o700)
        os.chmod(self.dir.parent, 0o700)
        os.chmod(self.dir, 0o700)
        if not (self.dir / ".git").exists():
            self._ok("init", "-q", "-b", "main")
            self._write(self.dir / ".gitignore", ".gitmind/\n")
        if self._ok("rev-parse", "--show-toplevel").stdout.strip() != str(self.dir.resolve()):
            raise MemoryRefused(f"{self.dir} is not the top of its own git repository")
        remotes = self._ok("remote").stdout.split()
        if remotes:
            raise MemoryRefused(f"{self.dir} has a git remote ({', '.join(remotes)}); a {self.kind}'s memory "
                                "stays on this machine. Remove the remote to continue.")

    def _write(self, path: Path, text: str, append: bool = False) -> None:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | (os.O_APPEND if append else os.O_TRUNC),
                     0o600)
        with os.fdopen(fd, "a" if append else "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(path, 0o600)

    # ---- .memory and .history -----------------------------------------------------------------------------------
    def lines(self) -> List[Dict[str, Any]]:
        if not self.memory.exists():
            return []
        out = []
        for ln in self.memory.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(ln))
            except ValueError:
                continue
        return out

    @staticmethod
    def derive_history(lines: List[Dict[str, Any]], kind: str, label: str) -> str:
        """.history from .memory, deterministic: the subject's own words and what was asked, in order."""
        head = {"kind": "sagi.conversation_history/1", "derived_from": ".memory", "subject": f"{kind}:{label}",
                "turns": len(lines)}
        rows = [json.dumps(head, sort_keys=True, ensure_ascii=False)]
        for i, e in enumerate(lines, 1):
            rows.append(json.dumps({"n": i, "ts": e.get("ts"), "said": e.get("said", ""),
                                    "asked": e.get("asked", []), "emergency": e.get("emergency", False),
                                    "flags": e.get("flags", [])}, sort_keys=True, ensure_ascii=False))
        return "\n".join(rows) + "\n"

    def said(self, last: int = 8) -> List[str]:
        """What the subject has said, oldest first: the context a new session starts from. An emergency turn is
        left out: it was answered then, and is not carried into later questions (as within a session)."""
        return [e.get("said", "") for e in self.lines() if e.get("said") and not e.get("emergency")][-last:]

    def asked(self) -> List[str]:
        return [k for e in self.lines() for k in e.get("asked", [])]

    def record(self, entry: Dict[str, Any]) -> str:
        """Append one turn to .memory, re-derive .history, commit both, and note it in gitmind's ledger. Returns
        the commit."""
        self._ensure()
        line = {"schema": SCHEMA, "ts": round(time.time(), 3), **entry}
        self._write(self.memory, json.dumps(line, sort_keys=True, ensure_ascii=False) + "\n", append=True)
        self._write(self.history, self.derive_history(self.lines(), self.kind, self.label))
        self._ok("add", ".memory", ".history", ".gitignore")
        self._ok("commit", "-q", "-m", f"turn {len(self.lines())}")
        head = self._ok("rev-parse", "HEAD").stdout.strip()
        # gitmind runs git with the process environment: with a variable that points git elsewhere it could act
        # on another repository, so the ledger is skipped then (the turn is already committed in the subject's own repo)
        if not any(k in REDIRECTS or k.startswith("GIT_CONFIG") for k in os.environ):
            try:
                from gitmind import GitMind, LocalSource
                GitMind(repo_root=self.dir, sources=[LocalSource(self.dir)]).snapshot()   # ledger; no remote
            except Exception:
                pass
        return head

    def verify(self) -> Dict[str, Any]:
        """.history matches .memory, the work tree is committed, and there is no remote."""
        problems = []
        if self.history.exists() and self.history.read_text(encoding="utf-8") != \
                self.derive_history(self.lines(), self.kind, self.label):
            problems.append(".history is not derived from .memory")
        if (self.dir / ".git").exists():
            if self._git("remote").stdout.split():
                problems.append("a git remote is set")
            if self._git("status", "--porcelain", ".memory", ".history").stdout.strip():
                problems.append("uncommitted changes to .memory or .history")
        return {"ok": not problems, "problems": problems, "turns": len(self.lines()), "dir": str(self.dir)}
