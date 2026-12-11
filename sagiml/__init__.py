"""sAGIML: the models sAGI runs on its own machine, from Hugging Face, verified the way browseML and bankML do it.

    from sagiml import catalog, choose, status, fetch, serve
    choose("chat")          # the catalogue entry sAGI would use for answers on this machine
    status()                # every model: present, verified, fits
    fetch("bonsai-1.7b")    # download, verify against the pin, write the bankML FORK.json
    serve("bonsai-8b")      # start `bankml serve` behind the pin; set SAGI_ENGINE_URL to its address

What comes from where:
- **Hugging Face** is the source. Every entry is pinned to a revision with Hugging Face's own LFS sha256 and size,
  and both are re-read before a download. All three must still agree, or the download is refused (bankML's rule).
- **browseML** adds a second source: browseML/models carries the same bytes (Git LFS), and the same pin decides.
  A file that does not match is refused, wherever it came from.
- **bankML** serves it: `bankml serve FILE --fork FORK.json` refuses an unpinned file, and every answer carries
  a receipt that `body/local_engine.py` keeps. sAGIML writes FORK.json in bankML's format, into bankML's own
  forks directory, so the pins are shared.

The optional mindx-gen39 is converted locally from its pinned safetensors by `bankml convert`. The result is used
only if it hashes to the pin. Licences are OSI only. Nothing here touches a key.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

HERE = Path(__file__).resolve().parent
HOME = Path.home()
UA = {"User-Agent": "sagiml (+https://github.com/AgenticPlace/sAGI-public)"}
DISK_MARGIN = 1_500_000_000            # never fill the disk (bankML's margin)
CHUNK = 1 << 20
OPEN = {"apache-2.0", "mit", "bsd-2-clause", "bsd-3-clause", "isc", "mpl-2.0", "gpl-2.0", "gpl-3.0", "lgpl-2.1",
        "lgpl-3.0", "agpl-3.0", "unlicense", "cc0-1.0", "zlib", "artistic-2.0", "epl-2.0", "upl-1.0", "0bsd"}


# ── where things live ─────────────────────────────────────────────────────────────────────────────────────
def models_dir() -> Path:
    return Path(os.environ.get("SAGIML_MODELS") or HOME / ".local" / "share" / "sagiml" / "models").expanduser()


def forks_dir() -> Path:
    """bankML's forks directory, so `bankml serve` and the bankML importer see the same pins."""
    return Path(os.environ.get("SAGIML_FORKS") or HOME / ".local" / "share" / "bankml" / "forks").expanduser()


def search_dirs() -> List[Path]:
    """Where a model may already be: sAGIML's own folder, then the estate's (bankML, browseML, Savante on Bonsai)."""
    extra = [Path(p).expanduser() for p in (os.environ.get("SAGIML_SEARCH") or "").split(os.pathsep) if p]
    known = [HOME / "mindX" / "bankml" / ".models", HOME / "cryptoAGI" / "bankml" / ".models",
             HOME / "sAGI" / "bonsai" / "models", HOME / "cryptoAGI" / "browseML-models" / "bonsai-1.7b-q1_0"]
    return [models_dir(), *extra, *known]


def bankml_bin() -> Optional[Path]:
    for c in (os.environ.get("BANKML_BIN"), HOME / "cryptoAGI" / "bankml" / "target" / "release" / "bankml",
              shutil.which("bankml")):
        if c and Path(c).is_file() and os.access(c, os.X_OK):
            return Path(c)
    return None


def llama_server() -> Optional[Path]:
    for c in (os.environ.get("BANKML_LLAMA_SERVER"), HOME / "sAGI" / "bonsai" / "llama-b11192" / "llama-server",
              HOME / ".local" / "share" / "bankml" / "llama-b11192" / "llama-server", shutil.which("llama-server")):
        if c and Path(c).is_file() and os.access(c, os.X_OK):
            return Path(c)
    return None


# ── the catalogue ─────────────────────────────────────────────────────────────────────────────────────────
def catalog() -> Dict[str, Any]:
    return json.loads((HERE / "catalog.json").read_text(encoding="utf-8"))


def models() -> List[Dict[str, Any]]:
    return catalog()["models"]


def get(model_id: str) -> Dict[str, Any]:
    for m in models():
        if m["id"] == model_id:
            return m
    raise KeyError(f"no sAGIML model {model_id!r}; known: {', '.join(m['id'] for m in models())}")


def mem_total() -> int:
    try:
        return int(re.search(r"MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text()).group(1)) * 1024
    except (OSError, AttributeError):
        return 0


def fits_memory(nbytes: int) -> bool:
    mt = mem_total()
    return not mt or nbytes <= 0.7 * mt                 # weights ≲ 70 % of RAM (bankML's rule)


def choose(role: str = "chat") -> Dict[str, Any]:
    """The entry sAGI uses for `role` on this machine. Chat: the 8B default if it fits memory, else the small one.
    Optional models (mindx-gen39) are never chosen automatically; name them. No model is offered for `review`:
    none passed cryptoAGI/sagi's carrier test."""
    if role == "review":
        raise LookupError("no sAGIML model passed the carrier test for review duty (Bonsai-8B and Ternary-Bonsai-8B "
                          "were graded REJECT); review with a carrier that passed")
    pick = os.environ.get(f"SAGIML_{role.upper()}")
    if pick:
        m = get(pick)
        if role not in m["roles"]:
            raise LookupError(f"SAGIML_{role.upper()}={pick} is a {'/'.join(m['roles'])} model, not {role}")
        return m
    ms = [m for m in models() if role in m["roles"] and not m.get("optional")]
    if not ms:
        raise LookupError(f"no sAGIML model for role {role!r}")
    default = next((m for m in ms if m.get("default_for") == role), ms[0])
    if fits_memory(default["bytes"]):
        return default
    small = next((m for m in ms if m.get("default_for") == "small"), None)
    return small or min(ms, key=lambda m: m["bytes"])


# ── verification ──────────────────────────────────────────────────────────────────────────────────────────
def sha256_file(path: Path, progress: Optional[Callable[[int], None]] = None) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
            if progress:
                progress(len(b))
    return h.hexdigest()


def _cache_path() -> Path:
    return models_dir().parent / "verified.json"


def _cache() -> Dict[str, Any]:
    try:
        return json.loads(_cache_path().read_text())
    except (OSError, ValueError):
        return {}


def verify(entry: Dict[str, Any], path: Path, *, force: bool = False) -> bool:
    """True only when the file's size and sha256 equal the pin. Remembered by (path, inode, size, mtime, ctime)."""
    st = path.stat()
    if st.st_size != entry["bytes"]:
        return False
    key = f"{path.resolve()}|{st.st_ino}|{st.st_size}|{st.st_mtime_ns}|{st.st_ctime_ns}"   # ctime: cp -p cannot keep it
    cache = _cache()
    if not force and cache.get(key) == entry["sha256"]:
        return True
    ok = sha256_file(path) == entry["sha256"]
    if ok:
        cache[key] = entry["sha256"]
        _cache_path().parent.mkdir(parents=True, exist_ok=True)
        _cache_path().write_text(json.dumps(cache, indent=1))
    return ok


def find(entry: Dict[str, Any]) -> Optional[Path]:
    """The first file of the right name and size in the search directories (not yet hashed)."""
    for d in search_dirs():
        p = d / entry["file"]
        if p.is_file() and p.stat().st_size == entry["bytes"]:
            return p
    return None


def fork_path(entry: Dict[str, Any]) -> Path:
    return forks_dir() / f"{entry['file']}.FORK.json"


def fork_ok(entry: Dict[str, Any]) -> bool:
    try:
        f = json.loads(fork_path(entry).read_text())
    except (OSError, ValueError):
        return False
    return any(x.get("sha256") == entry["sha256"] and x.get("bytes") == entry["bytes"] for x in f.get("files", []))


def write_fork(entry: Dict[str, Any], source: Dict[str, Any]) -> Path:
    """A FORK.json in bankML's format. An existing pin for the same bytes is kept as it is (bankML may own it)."""
    out = fork_path(entry)
    if fork_ok(entry):
        return out
    if out.exists():
        raise FileExistsError(f"{out} pins different bytes; refusing to overwrite it")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc = {"kind": "sagiml import (weights downloaded, verified against the published sha256)",
           "source_repo": source.get("repo"), "source_url": source.get("url"),
           "source_revision": source.get("revision"), "licence_tag": entry["licence"], "imported_at_utc": now,
           "pinned_from": f"Hugging Face LFS sha256 of {entry['file']} at {entry['sources'][0].get('revision')} "
                          f"(sAGIML catalogue, checked {catalog().get('checked')})",
           "files": [{"path": entry["file"], "bytes": entry["bytes"], "sha256": entry["sha256"]}]}
    if source.get("kind") == "convert":
        doc["kind"] = "sagiml conversion (safetensors pinned by LFS sha256, converted by bankml convert)"
        doc["converted_from"] = {k: source[k] for k in ("repo", "revision", "dir")}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1) + "\n")
    return out


# ── Hugging Face, re-read at the revision ─────────────────────────────────────────────────────────────────
def _get_json(url: str, timeout: int = 30):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.loads(r.read())


def recheck(entry: Dict[str, Any], source: Dict[str, Any]) -> Optional[str]:
    """None when the source still publishes exactly the pinned bytes under an open licence; else the reason."""
    try:
        if source["kind"] == "hf":
            tree = _get_json(f"https://huggingface.co/api/models/{source['repo']}/tree/{source['revision']}")
            e = next((x for x in tree if x.get("path") == source["file"]), None)
            if not e or (e.get("lfs") or {}).get("oid") != entry["sha256"] or (e.get("lfs") or {}).get("size") != entry["bytes"]:
                return f"{source['repo']}@{source['revision'][:8]} no longer lists {source['file']} with the pinned sha256 and size"
            tags = _get_json(f"https://huggingface.co/api/models/{source['repo']}/revision/{source['revision']}").get("tags", [])
            if not any(t.removeprefix("license:") in OPEN for t in tags if t.startswith("license:")):
                return f"{source['repo']} is not under an OSI licence"
        elif source["kind"] == "browseml":
            req = urllib.request.Request(source["url"], headers=UA, method="HEAD")
            with urllib.request.urlopen(req, timeout=30) as r:
                if int(r.headers.get("Content-Length") or -1) != entry["bytes"]:
                    return "browseML/models serves a different size"
            lic = f"https://raw.githubusercontent.com/{source['repo']}/{source['revision']}/{source['licence_file']}"
            with urllib.request.urlopen(urllib.request.Request(lic, headers=UA), timeout=30) as r:
                if hashlib.sha256(r.read()).hexdigest() != source["licence_sha256"]:
                    return "browseML/models no longer carries the model's pinned licence file"
        elif source["kind"] == "convert":
            tags = _get_json(f"https://huggingface.co/api/datasets/{source['repo']}/revision/{source['revision']}").get("tags", [])
            if not any(t.removeprefix("license:") in OPEN for t in tags if t.startswith("license:")):
                return f"{source['repo']} is not under an OSI licence"
            tree = _get_json(f"https://huggingface.co/api/datasets/{source['repo']}/tree/{source['revision']}/{source['dir']}")
            have = {x["path"].rsplit("/", 1)[-1]: x for x in tree}
            for name, pin in source["files"].items():
                if name not in have:
                    return f"{source['repo']} no longer has {source['dir']}/{name}"
                if pin.get("sha256") and (have[name].get("lfs") or {}).get("oid") != pin["sha256"]:
                    return f"{source['repo']}: {name} is no longer the pinned bytes"
    except Exception as e:                                       # offline, rate-limited, moved
        return f"could not re-read {source.get('repo')}: {e}"
    return None


def _download(url: str, dest: Path, size: Optional[int], progress: Optional[Callable[[int, int], None]] = None) -> None:
    """Stream to dest.part, resuming a partial file; rename only when complete."""
    part = dest.with_name(dest.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    if have and size is not None and have >= size:        # a complete or overlong leftover: start again
        part.unlink()
        have = 0
    headers = dict(UA)
    if have:
        headers["Range"] = f"bytes={have}-"
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60)
    except urllib.error.HTTPError as e:
        if e.code != 416 or not have:
            raise
        part.unlink()                                      # the server cannot resume from here: start again
        have = 0
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60)
    with r:
        mode = "ab" if have and r.status == 206 else "wb"
        done = have if mode == "ab" else 0
        with open(part, mode) as f:
            while True:
                b = r.read(CHUNK)
                if not b:
                    break
                f.write(b)
                done += len(b)
                if progress:
                    progress(done, size or 0)
    if size is not None and part.stat().st_size != size:
        got = part.stat().st_size
        if got > size:
            part.unlink()
        raise IOError(f"incomplete download: {got} of {size} bytes")
    part.replace(dest)


def fetch(model_id: str, *, source: Optional[str] = None,
          progress: Optional[Callable[[int, int], None]] = None) -> Dict[str, Any]:
    """Make a model present and pinned. Uses a verified local copy when there is one; otherwise re-reads the pin
    at the source, checks disk and memory, downloads, verifies, and writes the FORK.json."""
    entry = get(model_id)
    local = find(entry)
    if local and verify(entry, local):
        src = entry["sources"][0]
        return {"ok": True, "path": str(local), "fork": str(write_fork(entry, src)), "from": "local copy"}
    if not fits_memory(entry["bytes"]):
        return {"ok": False, "why": f"{entry['bytes'] / 1e9:.1f} GB of weights would page to swap on this machine"}
    dest = models_dir() / entry["file"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(dest.parent).free < entry["bytes"] * (2 if entry["sources"][0]["kind"] == "convert" else 1) + DISK_MARGIN:
        return {"ok": False, "why": f"needs {entry['bytes'] / 1e9:.2f} GB + {DISK_MARGIN / 1e9:.1f} GB margin on disk"}
    sources = [s for s in entry["sources"] if source in (None, s["kind"])]
    if not sources:
        return {"ok": False, "why": f"{model_id} has no source {source!r}"}
    why = []
    for s in sources:
        bad = recheck(entry, s)
        if bad:
            why.append(bad)
            continue
        try:
            if s["kind"] == "convert":
                _convert(entry, s, dest, progress)
            else:
                _download(s["url"], dest, entry["bytes"], progress)
        except Exception as e:
            why.append(f"{s['kind']}: {e}")
            continue
        if verify(entry, dest, force=True):
            return {"ok": True, "path": str(dest), "fork": str(write_fork(entry, s)), "from": s["kind"]}
        dest.unlink(missing_ok=True)
        why.append(f"{s['kind']}: the bytes do not hash to the pin; refused and deleted")
    return {"ok": False, "why": "; ".join(why)}


def _convert(entry, s, dest: Path, progress=None) -> None:
    """mindx-gen39: fetch the pinned safetensors into a directory named as the pin requires (the GGUF's
    general.name comes from it), then `bankml convert`."""
    exe = bankml_bin()
    if exe is None:
        raise RuntimeError("bankml is not built (cargo build --release --bin bankml in cryptoAGI/bankml)")
    work = models_dir() / "convert" / s["dir_name"]
    work.mkdir(parents=True, exist_ok=True)
    base = f"https://huggingface.co/datasets/{s['repo']}/resolve/{s['revision']}/{s['dir']}"
    for name, pin in s["files"].items():
        p = work / name
        if p.is_file() and pin.get("sha256") and sha256_file(p) == pin["sha256"]:
            continue                                          # already here and pinned
        p.unlink(missing_ok=True)
        _download(f"{base}/{name}", p, pin.get("bytes"), progress)
        if pin.get("sha256") and sha256_file(p) != pin["sha256"]:
            raise IOError(f"{name} does not hash to its pin")
    try:
        subprocess.run([str(exe), "convert", str(work), "-o", str(dest)], check=True, capture_output=True, timeout=3600)
    finally:
        shutil.rmtree(work, ignore_errors=True)               # never keep the sources: the disk margin matters


# ── status and serving ────────────────────────────────────────────────────────────────────────────────────
def status(hash_files: bool = False) -> List[Dict[str, Any]]:
    out = []
    for m in models():
        p = find(m)
        out.append({"id": m["id"], "roles": m["roles"], "optional": bool(m.get("optional")), "engine": m["engine"],
                    "bytes": m["bytes"], "present": str(p) if p else None,
                    "verified": (verify(m, p) if (p and hash_files) else None), "pinned": fork_ok(m),
                    "fits": fits_memory(m["bytes"])})
    return out


def upstream_for(listen: str) -> str:
    """The engine address behind a gateway. bankML's default pair is 18093 → 18092; any other gateway port P
    gets P + 100, so a chat server and a coder server never share an engine address."""
    host, port = listen.rsplit(":", 1)
    return f"{host}:{18092 if int(port) == 18093 else int(port) + 100}"


def serve_command(model_id: str, listen: str = "127.0.0.1:18093", ctx: int = 4096,
                  path: Optional[Path] = None, upstream: Optional[str] = None) -> List[str]:
    entry = get(model_id)
    exe = bankml_bin()
    if exe is None:
        raise RuntimeError("bankml is not built (cargo build --release --bin bankml in cryptoAGI/bankml)")
    path = path or find(entry)
    if path is None:
        raise FileNotFoundError(f"{model_id} is not present; run: python -m sagiml fetch {model_id}")
    cmd = [str(exe), "serve", str(path), "--fork", str(fork_path(entry)), "--listen", listen,
           "--upstream", upstream or upstream_for(listen), "--ctx", str(ctx)]
    if entry["engine"] == "native":
        cmd.append("--native")
    else:
        ls = llama_server()
        if ls is None:
            raise RuntimeError("this model is served through llama-server b11192 (BANKML_LLAMA_SERVER)")
        cmd += ["--spawn", str(ls)]
    return cmd


def _pid_file(listen: str) -> Path:
    return models_dir().parent / "run" / f"serve-{listen.replace(':', '_')}.pid"


def _is_our_bankml(pid: int) -> bool:
    try:
        argv = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
    except OSError:
        return False
    return bool(argv) and Path(argv[0].decode(errors="replace")).name == "bankml" and b"serve" in argv


def serve(model_id: str, listen: str = "127.0.0.1:18093", ctx: int = 4096, wait: float = 600.0,
          upstream: Optional[str] = None) -> Dict[str, Any]:
    """Start `bankml serve` for a present, verified, pinned model; wait until /health answers."""
    entry = get(model_id)
    p = find(entry)
    if p is None or not verify(entry, p):
        return {"ok": False, "why": f"{model_id} is not present and verified; run: python -m sagiml fetch {model_id}"}
    write_fork(entry, entry["sources"][0])
    pf = _pid_file(listen)
    if pf.exists() and _is_our_bankml(int(pf.read_text().split()[0])):
        return {"ok": False, "why": f"sAGIML already runs a server on {listen}; stop it first"}
    cmd = serve_command(model_id, listen, ctx, p, upstream)
    logf = models_dir().parent / f"serve-{model_id}.log"
    logf.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(cmd, stdout=open(logf, "ab"), stderr=subprocess.STDOUT, start_new_session=True)
    pf.parent.mkdir(parents=True, exist_ok=True)
    pf.write_text(f"{proc.pid} {model_id} {listen}\n")
    url = f"http://{listen}"
    t0 = time.time()
    while time.time() - t0 < wait:                     # bankml hashes the whole model before it binds
        if proc.poll() is not None:
            pf.unlink(missing_ok=True)
            return {"ok": False, "why": f"bankml serve exited ({proc.returncode}); see {logf}"}
        try:
            with urllib.request.urlopen(f"{url}/health", timeout=2) as r:
                if r.status == 200:
                    return {"ok": True, "pid": proc.pid, "url": url, "env": f"SAGI_ENGINE_URL={url}", "log": str(logf)}
        except Exception:
            time.sleep(1)
    return {"ok": False, "pid": proc.pid, "why": f"no /health within {wait:.0f}s; see {logf}"}


def running() -> List[Dict[str, Any]]:
    out = []
    for pf in sorted((models_dir().parent / "run").glob("serve-*.pid")):
        pid, model_id, listen = pf.read_text().split()[:3]
        out.append({"pid": int(pid), "model": model_id, "listen": listen, "alive": _is_our_bankml(int(pid)),
                    "pid_file": str(pf)})
    return out


def stop(listen: Optional[str] = None) -> Dict[str, Any]:
    """Stop the bankml servers sAGIML started (all, or the one on `listen`). A pid is signalled only while it is
    still a `bankml serve` process; a stale pid file is just removed."""
    stopped, stale = [], []
    for r in running():
        if listen and r["listen"] != listen:
            continue
        if r["alive"]:
            os.kill(r["pid"], 15)
            stopped.append(r["pid"])
        else:
            stale.append(r["pid"])
        Path(r["pid_file"]).unlink(missing_ok=True)
    if not stopped and not stale:
        return {"ok": False, "why": "sAGIML has no server" + (f" on {listen}" if listen else "")}
    return {"ok": True, "stopped": stopped, "stale_removed": stale}
