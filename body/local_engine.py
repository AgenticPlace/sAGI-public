"""body.local_engine — sAGI on a local Rust engine (MUTABLE).

A webmind-compatible chatter for any OpenAI-compatible /v1 server running on your
machine. Two Rust engines are documented (docs/local-engine.md):

  * bankML   — `bankml serve MODEL --fork FORK.json --native` on 127.0.0.1:18093.
               Zero-dependency Rust, bit-exact against llama.cpp b11192, runs the
               1-bit Bonsai (Q1_0) and ternary (Q2_0_g64) models; every answer
               carries a receipt. github.com/cryptoAGI/bankml
  * mistral.rs — `mistralrs serve -f MODEL.gguf` on :1234 (fork: minaiml/mistral.rs).

Turn it on with SAGI_ENGINE_URL (e.g. http://127.0.0.1:18093). Optional:
SAGI_ENGINE_MODEL (otherwise the first id from /v1/models), SAGI_ENGINE_KEY.

It subclasses webmind's BaseChatter, so the token meter, streaming, stop,
regenerate, the model picker and the selfcoder all work unchanged.
"""
from __future__ import annotations

import json
import os
from typing import AsyncIterator, List, Optional

import httpx
from webmind.chatter import BaseChatter

ENGINE_ENV = "SAGI_ENGINE_URL"


def configured_url() -> Optional[str]:
    url = (os.environ.get(ENGINE_ENV) or "").strip().rstrip("/")
    return url or None


class LocalEngine(BaseChatter):
    """Chat against an OpenAI-compatible engine at `url` (no /v1 suffix)."""

    provider = "local-engine"

    def __init__(self, url: str, model: Optional[str] = None, api_key: Optional[str] = None,
                 timeout: float = 600.0):
        super().__init__()
        self.url = url.rstrip("/")
        self.headers = {"Content-Type": "application/json"}
        if api_key:
            self.headers["Authorization"] = f"Bearer {api_key}"
        self.timeout = timeout
        self.last_receipt = None          # bankML attaches one to every answer
        self.current_model = model or (self.list_models() or [None])[0]

    # ---- discovery ----------------------------------------------------------
    def list_models(self) -> List[str]:
        try:
            r = httpx.get(f"{self.url}/v1/models", headers=self.headers, timeout=5)
            r.raise_for_status()
            return [m.get("id") for m in r.json().get("data", []) if m.get("id")]
        except Exception:
            return []

    def check(self) -> bool:
        return bool(self.list_models())

    # ---- generation ---------------------------------------------------------
    async def generate_response_stream(self, knowledge: str) -> AsyncIterator[str]:
        body = {"model": self.current_model,
                "messages": [{"role": "user", "content": knowledge}],
                "stream": True, "stream_options": {"include_usage": True},
                **self._sampling_kwargs()}
        self.last_usage = None
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream("POST", f"{self.url}/v1/chat/completions",
                                     headers=self.headers, json=body) as resp:
                if resp.status_code != 200:
                    detail = (await resp.aread()).decode("utf-8", "replace")[:300]
                    raise RuntimeError(f"engine returned {resp.status_code}: {detail}")
                async for line in resp.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if not data or data == "[DONE]":
                        continue
                    try:
                        chunk = json.loads(data)
                    except ValueError:
                        continue
                    usage = chunk.get("usage")
                    if usage:
                        self.last_usage = {"input_tokens": usage.get("prompt_tokens") or 0,
                                           "output_tokens": usage.get("completion_tokens") or 0}
                    if chunk.get("receipt") or chunk.get("bankml_receipt"):
                        self.last_receipt = chunk.get("receipt") or chunk.get("bankml_receipt")
                    for choice in chunk.get("choices") or []:
                        piece = (choice.get("delta") or {}).get("content")
                        if piece:
                            yield piece


def from_env() -> Optional[LocalEngine]:
    """The engine named by SAGI_ENGINE_URL, or None when unset or unreachable."""
    url = configured_url()
    if not url:
        return None
    engine = LocalEngine(url, model=os.environ.get("SAGI_ENGINE_MODEL") or None,
                         api_key=os.environ.get("SAGI_ENGINE_KEY") or None)
    return engine if engine.current_model else None


def coder_from_env() -> Optional[LocalEngine]:
    """A second local engine for the selfcoder, named by SAGI_CODER_URL (e.g. `python -m sagiml serve
    qwen2.5-coder-1.5b --listen 127.0.0.1:18094`); None when unset or unreachable."""
    url = (os.environ.get("SAGI_CODER_URL") or "").strip().rstrip("/")
    if not url:
        return None
    engine = LocalEngine(url, model=os.environ.get("SAGI_CODER_MODEL") or None,
                         api_key=os.environ.get("SAGI_ENGINE_KEY") or None)
    return engine if engine.current_model else None
