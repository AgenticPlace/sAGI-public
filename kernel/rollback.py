"""kernel.rollback — git-backed versioning of the whole repo (PROTECTED).

Every applied self-edit is a commit, so any change is one `git revert` from
undone. Also keeps timestamped file backups as a belt-and-suspenders fallback
independent of git state.
"""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path
from typing import Optional

from kernel.paths import BACKUPS_DIR, ROOT


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True)


def current_sha() -> Optional[str]:
    r = _git("rev-parse", "HEAD")
    return r.stdout.strip() if r.returncode == 0 else None


def backup_file(path: Path) -> Path:
    """Snapshot a file before editing it. Returns the backup path."""
    path = Path(path)
    stamp = int(time.time() * 1000)
    dest = BACKUPS_DIR / f"{path.name}.{stamp}.bak"
    if path.exists():
        shutil.copy2(path, dest)
    else:
        dest.write_text("", encoding="utf-8")
    return dest


def commit(message: str, paths: Optional[list] = None) -> Optional[str]:
    """Commit a self-edit. Stages ONLY the given paths (the edited file) so a
    self-edit never sweeps unrelated dirty files into its commit; falls back to
    staging everything if no paths are given. Returns the new sha, or None."""
    if paths:
        _git("add", "--", *[str(p) for p in paths])
    else:
        _git("add", "-A")
    staged = _git("diff", "--cached", "--quiet")
    if staged.returncode == 0:
        return None  # nothing staged
    r = _git("commit", "-m", message)
    if r.returncode != 0:
        return None
    return current_sha()


def restore_file(path: Path, content: str) -> None:
    """Direct file restore — the fastest rollback for a single-file edit,
    independent of git."""
    Path(path).write_text(content, encoding="utf-8")
