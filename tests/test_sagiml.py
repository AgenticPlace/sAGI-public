"""sAGIML: the catalogue, the choice, verification, a verified download, pins in bankML's format, serving."""
import hashlib
import http.server
import json
import threading
from pathlib import Path

import pytest

import sagiml


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("SAGIML_MODELS", str(tmp_path / "models"))
    monkeypatch.setenv("SAGIML_FORKS", str(tmp_path / "forks"))
    monkeypatch.setattr(sagiml, "search_dirs", lambda: [tmp_path / "models"])
    for k in ("SAGIML_CHAT", "SAGIML_CODER"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(sagiml, "DISK_MARGIN", 0)     # the test files are tiny; the host's free space must not decide
    return tmp_path


def test_catalogue_is_pinned_open_and_sourced():
    ms = sagiml.models()
    assert {"bonsai-8b", "bonsai-1.7b", "qwen2.5-coder-1.5b", "mindx-gen39"} <= {m["id"] for m in ms}
    for m in ms:
        assert len(m["sha256"]) == 64 and m["bytes"] > 0 and m["licence"] in sagiml.OPEN
        assert m["sources"] and m["engine"] in ("native", "llama-server")
        for s in m["sources"]:
            assert s["kind"] in ("hf", "browseml", "convert") and len(s.get("revision", "")) >= 7
    assert [s["kind"] for s in sagiml.get("bonsai-1.7b")["sources"]] == ["hf", "browseml"]   # browseML's second source
    assert sagiml.get("mindx-gen39")["optional"] is True


def test_choice_by_role_and_memory(home, monkeypatch):
    monkeypatch.setattr(sagiml, "mem_total", lambda: 16 * 10**9)
    assert sagiml.choose("chat")["id"] == "bonsai-8b"
    assert sagiml.choose("coder")["id"] == "qwen2.5-coder-1.5b"
    monkeypatch.setattr(sagiml, "mem_total", lambda: 1 * 10**9)          # the 8B would page to swap
    assert sagiml.choose("chat")["id"] == "bonsai-1.7b"
    monkeypatch.setenv("SAGIML_CHAT", "mindx-gen39")                      # optional: only when named
    assert sagiml.choose("chat")["id"] == "mindx-gen39"
    with pytest.raises(LookupError):
        sagiml.choose("review")                                           # no carrier passed review duty


def _entry(data: bytes, name="m.gguf", url=""):
    return {"id": "t", "file": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "licence": "apache-2.0", "roles": ["chat"], "engine": "native",
            "sources": [{"kind": "hf", "repo": "o/r", "file": name, "revision": "r" * 40, "url": url}]}


class _Files(http.server.BaseHTTPRequestHandler):
    body = b""
    def do_GET(self):
        start = int(self.headers.get("Range", "bytes=0-")[6:].split("-")[0] or 0)
        self.send_response(206 if start else 200)
        self.end_headers()
        self.wfile.write(self.body[start:])
    def log_message(self, *a):
        pass


@pytest.fixture
def server():
    srv = http.server.HTTPServer(("127.0.0.1", 0), _Files)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()


def test_verified_download_resumes_pins_and_refuses_wrong_bytes(home, server, monkeypatch):
    data = b"GGUF" + bytes(range(256)) * 50
    _Files.body = data
    url = f"http://127.0.0.1:{server.server_port}/m.gguf"
    e = _entry(data, url=url)
    monkeypatch.setattr(sagiml, "get", lambda i: e)
    monkeypatch.setattr(sagiml, "recheck", lambda entry, s: None)
    (home / "models").mkdir()
    (home / "models" / "m.gguf.part").write_bytes(data[:1000])             # a partial file is resumed
    r = sagiml.fetch("t")
    assert r["ok"] and r["from"] == "hf" and Path(r["path"]).read_bytes() == data
    fork = json.loads(Path(r["fork"]).read_text())                        # bankML's FORK.json format
    assert fork["files"] == [{"path": "m.gguf", "bytes": len(data), "sha256": e["sha256"]}]
    assert sagiml.fork_ok(e)
    assert sagiml.fetch("t")["from"] == "local copy"
    Path(r["path"]).unlink()
    _Files.body = data[:-1] + b"X"                                        # same size, wrong bytes
    r = sagiml.fetch("t")
    assert not r["ok"] and "do not hash to the pin" in r["why"] and not (home / "models" / "m.gguf").exists()


def test_a_changed_source_is_refused_before_download(home, monkeypatch):
    e = _entry(b"x")
    monkeypatch.setattr(sagiml, "get", lambda i: e)
    monkeypatch.setattr(sagiml, "recheck", lambda entry, s: "o/r no longer lists m.gguf with the pinned sha256")
    r = sagiml.fetch("t")
    assert not r["ok"] and "no longer lists" in r["why"]


def test_an_existing_pin_for_other_bytes_is_never_overwritten(home):
    e = _entry(b"abc")
    p = sagiml.fork_path(e)
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"files": [{"path": "m.gguf", "bytes": 3, "sha256": "0" * 64}]}))
    with pytest.raises(FileExistsError):
        sagiml.write_fork(e, e["sources"][0])


def test_serve_command_native_and_through_llama_server(home, monkeypatch, tmp_path):
    exe = tmp_path / "bankml"
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)
    monkeypatch.setattr(sagiml, "bankml_bin", lambda: exe)
    monkeypatch.setattr(sagiml, "llama_server", lambda: exe)
    cmd = sagiml.serve_command("bonsai-1.7b", path=tmp_path / "Bonsai-1.7B-Q1_0.gguf")
    assert cmd[1:3] == ["serve", str(tmp_path / "Bonsai-1.7B-Q1_0.gguf")] and "--native" in cmd and "--fork" in cmd
    cmd = sagiml.serve_command("qwen2.5-coder-1.5b", path=tmp_path / "c.gguf")
    assert "--spawn" in cmd and "--native" not in cmd


def test_mind_prefers_the_local_coder_engine(monkeypatch):
    from body import mind as mm
    sentinel = object()
    monkeypatch.setattr(mm.local_engine, "coder_from_env", lambda: sentinel)
    monkeypatch.setattr(mm, "resolve_chatter", lambda api, **k: None)
    monkeypatch.setattr(mm.local_engine, "from_env", lambda: None)
    assert mm.Mind().coder() is sentinel


def test_chat_and_coder_servers_get_distinct_engine_addresses():
    assert sagiml.upstream_for("127.0.0.1:18093") == "127.0.0.1:18092"
    assert sagiml.upstream_for("127.0.0.1:18094") == "127.0.0.1:18194"
    assert len({sagiml.upstream_for(f"127.0.0.1:{p}") for p in (18093, 18094, 18095)}) == 3


def test_two_servers_keep_two_pid_files_and_stop_checks_the_process(home, monkeypatch):
    for listen, model, pid in (("127.0.0.1:18093", "bonsai-8b", 111), ("127.0.0.1:18094", "qwen2.5-coder-1.5b", 222)):
        pf = sagiml._pid_file(listen)
        pf.parent.mkdir(parents=True, exist_ok=True)
        pf.write_text(f"{pid} {model} {listen}\n")
    assert {r["listen"] for r in sagiml.running()} == {"127.0.0.1:18093", "127.0.0.1:18094"}
    killed = []
    monkeypatch.setattr(sagiml.os, "kill", lambda pid, sig: killed.append(pid))
    monkeypatch.setattr(sagiml, "_is_our_bankml", lambda pid: pid == 222)    # 111 was recycled: not bankml
    r = sagiml.stop()
    assert killed == [222] and r["stale_removed"] == [111] and sagiml.running() == []


def test_role_override_must_match_the_role(home, monkeypatch):
    monkeypatch.setenv("SAGIML_CHAT", "qwen2.5-coder-1.5b")
    with pytest.raises(LookupError):
        sagiml.choose("chat")


class _NoResume(_Files):
    def do_GET(self):
        if self.headers.get("Range"):
            self.send_response(416)
            self.end_headers()
            return
        super().do_GET()


def test_a_server_that_refuses_to_resume_restarts_from_zero(home, monkeypatch):
    data = b"GGUF" + bytes(range(256)) * 20
    _Files.body = data
    srv = http.server.HTTPServer(("127.0.0.1", 0), _NoResume)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        dest = home / "models" / "m.gguf"
        dest.parent.mkdir(parents=True)
        dest.with_name("m.gguf.part").write_bytes(b"junk" * 10)          # a partial the server will not resume
        sagiml._download(f"http://127.0.0.1:{srv.server_port}/m.gguf", dest, len(data))
        assert dest.read_bytes() == data
        dest.unlink()
        dest.with_name("m.gguf.part").write_bytes(b"x" * (len(data) + 5))  # an overlong leftover
        sagiml._download(f"http://127.0.0.1:{srv.server_port}/m.gguf", dest, len(data))
        assert dest.read_bytes() == data
    finally:
        srv.shutdown()


def test_the_verify_cache_sees_a_same_size_replacement(home, tmp_path):
    import os
    data = b"pinned bytes"
    p = home / "models" / "m.gguf"
    p.parent.mkdir(parents=True)
    p.write_bytes(data)
    e = _entry(data)
    assert sagiml.verify(e, p)
    st = p.stat()
    new = p.with_name("m.gguf.new")
    new.write_bytes(b"other bytes!")                                     # same size
    os.utime(new, ns=(st.st_atime_ns, st.st_mtime_ns))                    # mtime preserved, as cp -p would
    os.replace(new, p)                                                   # renamed into place: a new inode
    assert p.stat().st_ino != st.st_ino and p.stat().st_mtime_ns == st.st_mtime_ns
    assert not sagiml.verify(e, p)


def test_the_disk_margin_refuses_before_download(home, monkeypatch):
    data = b"GGUF" + b"x" * 64
    e = _entry(data, url="http://127.0.0.1:9/never-contacted")
    monkeypatch.setattr(sagiml, "get", lambda i: e)
    monkeypatch.setattr(sagiml, "recheck", lambda entry, s: None)
    monkeypatch.setattr(sagiml, "DISK_MARGIN", 10 ** 18)                # more than any disk
    r = sagiml.fetch("t")
    assert not r["ok"] and "margin on disk" in r["why"]
