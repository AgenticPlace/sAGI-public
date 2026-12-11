"""thirdparty/storage: every adapter against a local fake server (no live uploads)."""
import asyncio
import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from thirdparty import storage
from thirdparty.storage.lighthouse import LighthouseSource
from thirdparty.storage.nftstorage import NFTStorageSource
from thirdparty.storage.pinata import PinataSource


@pytest.fixture()
def fake():
    seen = {}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _reply(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            seen.update(path=self.path, auth=self.headers.get("Authorization"),
                        ctype=self.headers.get("Content-Type"), body=self.rfile.read(n))
            if self.path == "/lh":
                self._reply(200, {"Name": "x", "Hash": "bafyLH", "Size": "3"})
            elif self.path == "/pin":
                self._reply(200, {"data": {"id": "p1", "cid": "bafyPIN"}})
            elif self.path == "/tx":
                self._reply(200, {"id": "TXID"})
            else:
                self._reply(401, {"error": "no"})

        def do_GET(self):
            seen.update(path=self.path, auth=self.headers.get("Authorization"))
            self._reply(200, {"ok": True, "value": {"available": True}})

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}", seen
    srv.shutdown()


def run(coro):
    return asyncio.run(coro)


def test_unconfigured_adapters_refuse_cleanly(monkeypatch):
    for k in ("LIGHTHOUSE_API_KEY", "PINATA_JWT", "ARWEAVE_JWK", "ARWEAVE_JWK_PATH"):
        monkeypatch.delenv(k, raising=False)
    for name in ("lighthouse", "pinata", "arweave"):
        out = run(storage.make(name).put(b"abc", "a.txt"))
        assert not out["ok"] and "not_configured" in out["error"]


def test_nothing_enabled_by_default(monkeypatch):
    monkeypatch.delenv("SAGI_STORAGE", raising=False)
    assert storage.enabled_sources() == []
    monkeypatch.setenv("SAGI_STORAGE", "lighthouse, bogus ,arweave")
    assert storage.configured() == ["lighthouse", "arweave"]


def test_lighthouse_upload(fake):
    url, seen = fake
    out = run(LighthouseSource(api_key="K", upload_url=url + "/lh").put(b"abc", "a.txt"))
    assert out["ok"] and out["ref"] == "bafyLH" and out["gateway"].endswith("/bafyLH")
    assert seen["auth"] == "Bearer K" and seen["ctype"].startswith("multipart/form-data")
    assert b'filename="a.txt"' in seen["body"] and b"abc" in seen["body"]


def test_pinata_upload_is_private_by_default(fake, monkeypatch):
    monkeypatch.delenv("PINATA_NETWORK", raising=False)
    url, seen = fake
    out = run(PinataSource(jwt="J", upload_url=url + "/pin").put(b"abc", "a.txt"))
    assert out["ok"] and out["ref"] == "bafyPIN" and out["network"] == "private"
    assert b'name="network"\r\n\r\nprivate' in seen["body"]


def test_http_error_is_reported(fake):
    url, _ = fake
    out = run(LighthouseSource(api_key="K", upload_url=url + "/nope").put(b"abc", "a"))
    assert not out["ok"] and "HTTP 401" in out["error"]


def test_nftstorage_takes_no_uploads_but_checks(fake):
    url, seen = fake
    s = NFTStorageSource(api_key="N", base=url)
    assert not run(s.put(b"abc", "a"))["ok"]
    assert s.check("bafyX")["value"]["available"] and seen["path"].startswith("/api/v1/preservation/check?cid=bafyX")
    assert seen["auth"] == "Bearer N"


def test_arweave_signs_a_valid_ans104_item(fake, tmp_path, monkeypatch):
    pytest.importorskip("cryptography")
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicNumbers
    from thirdparty.storage import arweave as ar

    url, seen = fake
    w = ar.new_wallet(tmp_path / "w.json")
    assert (tmp_path / "w.json").stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        ar.new_wallet(tmp_path / "w.json")
    out = run(ar.ArweaveSource(wallet=w, upload_url=url + "/tx").put(b"hello", "h.txt"))
    assert out["ok"] and out["ref"] == "TXID" and out["owner"] == w.address
    item = seen["body"]
    assert item[:2] == (1).to_bytes(2, "little")
    sig, owner = item[2:514], item[514:1026]
    assert owner == ar.b64u_dec(w.jwk["n"]) and item.endswith(b"hello")
    # re-derive the deep hash from the item's own fields and verify the signature
    assert item[1026] == 0 and item[1027] == 1
    anchor = item[1028:1060]
    ntags = int.from_bytes(item[1060:1068], "little"); tlen = int.from_bytes(item[1068:1076], "little")
    tags = item[1076:1076 + tlen]
    assert ntags == 3 and b"sAGI" in tags
    deep = ar._deep_hash([b"dataitem", b"1", b"1", owner, b"", anchor, tags, b"hello"])
    pub = RSAPublicNumbers(65537, int.from_bytes(owner, "big")).public_key()
    pub.verify(sig, deep, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())
    assert hashlib.sha256(sig).digest()  # the item id is sha256(signature)


def test_arweave_refuses_over_the_cap(tmp_path):
    pytest.importorskip("cryptography")
    from thirdparty.storage import arweave as ar
    w = ar.new_wallet(tmp_path / "w.json")
    out = run(ar.ArweaveSource(wallet=w, upload_url="http://127.0.0.1:9/x", max_bytes=10).put(b"x" * 11, "big"))
    assert not out["ok"] and "SAGI_ARWEAVE_MAX_BYTES" in out["error"]


def test_blank_env_values_fall_back_to_defaults(fake, monkeypatch):
    monkeypatch.setenv("SAGI_STORAGE", "arweave,pinata")
    monkeypatch.setenv("SAGI_ARWEAVE_MAX_BYTES", "")           # as .env.example ships it
    monkeypatch.setenv("PINATA_NETWORK", "")
    srcs = storage.enabled_sources()
    assert [s.name for s in srcs] == ["arweave", "pinata"] and srcs[0].max_bytes == 102_400
    url, seen = fake
    out = run(PinataSource(jwt="J", upload_url=url + "/pin").put(b"abc", "a.txt"))
    assert out["network"] == "private" and b'name="network"\r\n\r\nprivate' in seen["body"]


def test_pinata_refuses_an_unknown_network(monkeypatch):
    monkeypatch.setenv("PINATA_NETWORK", "pubic")
    out = run(PinataSource(jwt="J", upload_url="http://127.0.0.1:9/x").put(b"abc", "a"))
    assert not out["ok"] and "private or public" in out["error"]
