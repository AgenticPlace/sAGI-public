"""body.local_engine against a fake OpenAI-compatible server (no engine needed)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

pytest.importorskip("webmind")
from body import local_engine  # noqa: E402


class _Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        body = json.dumps({"object": "list", "data": [{"id": "Bonsai-1.7B-Q1_0.gguf"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert req["stream"] is True and req["messages"][0]["role"] == "user"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for piece in ("take an input", " and show", " a response"):
            self.wfile.write(f"data: {json.dumps({'choices': [{'delta': {'content': piece}}]})}\n\n".encode())
        tail = {"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 3},
                "receipt": {"sha256": "abc"}}
        self.wfile.write(f"data: {json.dumps(tail)}\n\ndata: [DONE]\n\n".encode())


@pytest.fixture()
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_streams_counts_usage_and_keeps_receipt(server):
    eng = local_engine.LocalEngine(server)
    assert eng.current_model == "Bonsai-1.7B-Q1_0.gguf"
    chunks = []
    out = eng.generate_response_with_tokens("promise?", chunks.append)
    assert out == "take an input and show a response"
    assert chunks == ["take an input", " and show", " a response"]
    assert eng.cumulative_usage == {"input_tokens": 7, "output_tokens": 3}
    assert eng.last_receipt == {"sha256": "abc"}


def test_from_env(server, monkeypatch):
    monkeypatch.delenv("SAGI_ENGINE_URL", raising=False)
    assert local_engine.from_env() is None
    monkeypatch.setenv("SAGI_ENGINE_URL", server + "/")
    assert local_engine.from_env().url == server
    monkeypatch.setenv("SAGI_ENGINE_URL", "http://127.0.0.1:9")      # nothing listening
    assert local_engine.from_env() is None
