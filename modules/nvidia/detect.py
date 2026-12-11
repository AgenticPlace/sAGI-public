"""Find what the NVIDIA path needs, without importing any CUDA library.

Every check is a file lookup or a subprocess with a timeout, so this runs safely on a
machine with no GPU (it reports what is missing and how to get it)."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

HERE = Path(__file__).resolve().parent
CUTILE_DIR = HERE / "cutile-rs"
CUTILE_MIN_RUST = "1.89"
CUDA_RECOMMENDED = "13.3"
# cuTile Rust's own search order (cutile-rs README, "CUDA"): env first, then these.
CUDA_CANDIDATES = ["/usr/local/cuda-13.3", "/usr/local/cuda-13.2", "/usr/local/cuda-13",
                   "/usr/local/cuda", "/opt/cuda"]


def _run(*cmd: str, timeout: float = 10.0) -> Optional[str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def gpus() -> List[Dict[str, str]]:
    """GPUs from nvidia-smi: name, compute capability, driver, memory. [] if none."""
    if not shutil.which("nvidia-smi"):
        return []
    out = _run("nvidia-smi", "--query-gpu=name,compute_cap,driver_version,memory.total",
               "--format=csv,noheader")
    rows = []
    for line in (out or "").splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 4:
            rows.append(dict(zip(("name", "compute_cap", "driver", "memory"), parts)))
    return rows


def cuda_toolkit() -> Optional[Path]:
    """The CUDA Toolkit directory cuTile Rust would use: CUDA_TOOLKIT_PATH, then CUDA_HOME,
    then the standard install locations."""
    for var in ("CUDA_TOOLKIT_PATH", "CUDA_HOME"):
        v = os.environ.get(var)
        if v and Path(v).is_dir():
            return Path(v)
    for c in CUDA_CANDIDATES:
        if Path(c).is_dir():
            return Path(c)
    return None


def cuda_version(toolkit: Optional[Path]) -> Optional[str]:
    nvcc = (toolkit / "bin" / "nvcc") if toolkit else None
    exe = str(nvcc) if nvcc and nvcc.exists() else shutil.which("nvcc")
    out = _run(exe, "--version") if exe else None
    m = re.search(r"release (\d+\.\d+)", out or "")
    return m.group(1) if m else None


def tileiras(toolkit: Optional[Path]) -> Optional[str]:
    """Path to NVIDIA's tileiras compiler, on PATH or in the toolkit's bin/."""
    found = shutil.which("tileiras")
    if found:
        return found
    if toolkit and (toolkit / "bin" / "tileiras").exists():
        return str(toolkit / "bin" / "tileiras")
    return None


def rust_version() -> Optional[str]:
    m = re.search(r"rustc (\d+\.\d+)", _run("rustc", "--version") or "")
    return m.group(1) if m else None


def _ge(a: Optional[str], b: str) -> bool:
    if not a:
        return False
    return tuple(int(x) for x in a.split(".")[:2]) >= tuple(int(x) for x in b.split(".")[:2])


def status() -> Dict[str, Any]:
    tk = cuda_toolkit()
    cuda = cuda_version(tk)
    rows = gpus()
    tile = tileiras(tk)
    rust = rust_version()
    missing = []
    if not rows:
        missing.append("an NVIDIA GPU with a driver (nvidia-smi)")
    if not _ge(cuda, "13.0"):
        missing.append(f"CUDA Toolkit 13.x ({CUDA_RECOMMENDED} recommended): https://developer.nvidia.com/cuda-downloads")
    if not tile:
        missing.append("tileiras (ships with CUDA Toolkit 13.x; NVIDIA, closed source)")
    if not _ge(rust, CUTILE_MIN_RUST):
        missing.append(f"Rust stable {CUTILE_MIN_RUST}+ for cuTile Rust: https://rustup.rs")
    return {
        "gpus": rows,
        "cuda_toolkit": str(tk) if tk else None,
        "cuda_version": cuda,
        "tileiras": tile,
        "rust": rust,
        "cutile_rs": str(CUTILE_DIR) if (CUTILE_DIR / "Cargo.toml").exists() else None,
        "cutile_ready": not missing,
        "missing": missing,
    }
