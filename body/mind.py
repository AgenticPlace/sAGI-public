"""body.mind — reasoning + input routing (MUTABLE: sAGI may rewrite this).

Reuses ezAGI's LLM provider layer (webmind.chatter). Two responsibilities:
  * answer(...)   — respond to a normal query, streaming tokens.
  * classify(...) — decide whether an input is a normal query or a request for
                    the system to modify its own code (routed to the selfcoder).

Kept deliberately small so the self-coding loop can safely rewrite it.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable, Optional

from webmind.api import APIManager
from webmind.chatter import resolve_chatter, KNOWN_MODELS

from body import local_engine

_DEFAULT_PROMPT = Path(__file__).resolve().parents[1] / "sAGI.prompt"     # protected default
_SYSTEM_FILE = Path(__file__).parent / "prompts" / "system.md"           # editable addendum


def _read(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except Exception:
        return ""
    return re.sub(r"<!--.*?-->", "", text, flags=re.S).strip()


def _load_system() -> str:
    """The sAGI system prompt: sAGI.prompt (or the file SAGI_PROMPT names), then the
    addendum in prompts/system.md."""
    default = Path(os.environ.get("SAGI_PROMPT") or _DEFAULT_PROMPT)
    return "\n\n".join(p for p in (_read(default), _read(_SYSTEM_FILE)) if p)

# inputs that ask sAGI to change itself → routed to the selfcoder, not answered.
# A change-verb plus anything referring to the app / its appearance counts, so
# "change the background color", "make it dark", "move the input up" all route.
_CHANGE_VERB = re.compile(
    r"\b(rewrite|modify|change|edit|update|add|remove|delete|refactor|improve|fix|"
    r"make|set|turn|use|move|rename|restyle|style|swap|replace|show|hide|put|give|"
    r"create|build|implement|design|generate|write|display|include|enable|disable)\b",
    re.IGNORECASE,
)
_UI_TERM = re.compile(
    r"\b(your\s?self|your|the|it|its|a|an)\b.*\b("
    r"ui|interface|frontend|gui|code|codebase|body|background|colou?r|theme|font|"
    r"layout|button|title|header|footer|css|styl(?:e|ing)|dark\s?mode|light\s?mode|"
    r"input|response|message|panel|page|drawer|admin|history|picker|window|screen|"
    r"display|text|label|behaviou?r|prompt|"
    r"counter|token|meter|timer|widget|component|indicator|feature|spinner|badge|chip|clock)\b"
    r"|body/[\w/]+\.py",
    re.IGNORECASE,
)


_CAPS: dict = {}


def _embed_only(name: str) -> bool:
    """True for an Ollama model that embeds but cannot chat (all-minilm, bge-m3, ...): Ollama's own /api/show
    says so in `capabilities`. Asked once per model; an unanswered question counts as chat-capable."""
    if not name:
        return False
    if name not in _CAPS:
        import json
        import urllib.request
        host = (os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434").rstrip("/")
        if "://" not in host:
            host = "http://" + host
        try:
            req = urllib.request.Request(host + "/api/show", data=json.dumps({"model": name}).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as r:
                caps = json.load(r).get("capabilities") or []
            _CAPS[name] = "embedding" in caps and "completion" not in caps
        except Exception:
            _CAPS[name] = False
    return _CAPS[name]


class Mind:
    """Wraps a chatter for normal answers and coder-model selection."""

    def __init__(self):
        self.api = APIManager()                     # loads ./.env first
        # a local Rust engine (bankML, mistral.rs) when SAGI_ENGINE_URL is set and
        # answers; otherwise the usual providers, cloud-first, local Ollama last
        self.chatter = local_engine.from_env() or resolve_chatter(self.api)
        self.provider = getattr(self.chatter, "provider", None)
        self.model = self.chatter.get_current_model() if self.chatter else None
        if self.provider == "ollama" and _embed_only(self.model):
            # the daemon's first model can be an embedding model (RAGE's dense leg pulls one): it cannot chat
            # (a local one only: a choice made here never sends questions off the machine; with none, the
            # operator picks a model in the menu)
            names = [n for n in self.models() if not _embed_only(n)]
            chat = next((n for n in names if not re.search(r"[:-]cloud$", n)), None)   # never a cloud one by itself
            if chat:
                self.set_model(chat)
        self.engine_system = _load_system()   # the sAGI engine's own prompt (the coder gets only this)
        self.persona: Optional[str] = None
        self.set_persona(os.environ.get("SAGI_PERSONA") or None)

    # ---- personas: sAGI is the engine, a .persona is who it speaks as ------
    def personas(self) -> list:
        try:
            import personas
            return personas.names()
        except Exception:
            return []

    def set_persona(self, name: Optional[str]) -> None:
        """Carry a registered persona (None: the engine speaks as sAGI). An unknown name is ignored."""
        section, hooks = "", None
        if name:
            try:
                import personas
                section = personas.prompt_for(name)
                hooks = personas.engine(name)          # the persona's reasoning requirements, run by the engine
            except Exception:
                name, hooks = None, None
        self.persona_engine = hooks
        self.persona_session = {}          # the persona's in-memory consultation state; cleared on every switch
        self.persona = name or None
        self.system = "\n\n".join(p for p in (self.engine_system, section) if p)

    # ---- normal query answering (streamed) --------------------------------
    def answer(self, prompt: str, on_token: Optional[Callable[[str], None]] = None) -> str:
        if self.chatter is None:
            return ("No LLM available. Add an API key to .env in the sAGI folder "
                    "(e.g. OPENAI_API_KEY), start a local Ollama daemon, or point "
                    "SAGI_ENGINE_URL at a local engine such as bankml serve.")
        speaker = self.persona or "sAGI"
        hooks = getattr(self, "persona_engine", None)
        session = getattr(self, "persona_session", None)
        if session is None:
            session = self.persona_session = {}
        pre = hooks.before(prompt, session, self.model) if hooks else {}
        if pre.get("replace_system"):          # e.g. drAIML's compact prompt for a small model
            system = pre.get("system") or ""
        else:
            system = "\n\n".join(p for p in (self.system, pre.get("system")) if p)
        full = f"{system}\n\nUser: {prompt}\n{speaker}:" if system else prompt
        head = (pre["banner"] + "\n\n") if pre.get("banner") else ""
        if head and on_token:
            on_token(head)                                  # the persona's banner comes before any model text
        if on_token and hasattr(self.chatter, "generate_response_with_tokens"):
            out = self.chatter.generate_response_with_tokens(full, on_token)
        else:
            out = self.chatter.generate_response(full)
        tail = hooks.after(out, pre, session) if hooks else ""
        if tail and on_token:
            on_token(tail)
        return head + (out or "") + tail

    # ---- intent classification --------------------------------------------
    def classify(self, prompt: str) -> str:
        """Return 'self_modify' if the input asks sAGI to change its own
        interface/appearance/code/behavior, else 'normal'. A change-verb plus a
        reference to the app or its appearance is enough."""
        p = prompt or ""
        hooks = getattr(self, "persona_engine", None)
        if hooks is not None and getattr(hooks, "SELF_EDIT", True) is False:
            return "normal"                     # e.g. drAIML: a patient's words are never a self-edit request
        return "self_modify" if (_CHANGE_VERB.search(p) and _UI_TERM.search(p)) else "normal"

    # ---- model picker -----------------------------------------------------
    def models(self) -> list:
        """Selectable models for the current provider. For Ollama this is the
        live daemon list (real working ids incl. gpt-oss:120b-cloud); otherwise
        the curated KNOWN_MODELS. Current model is listed first."""
        if self.chatter is None:
            return []
        names = []
        if self.provider in ("ollama", "ollama-cloud", "local-engine") \
                and hasattr(self.chatter, "list_models"):
            try:
                names = list(self.chatter.list_models())
            except Exception:
                names = []
        if not names:
            names = list(KNOWN_MODELS.get(self.provider, []))
        if self.provider == "ollama":
            names = [n for n in names if not _embed_only(n)]
        ordered = ([self.model] if self.model and not (self.provider == "ollama" and _embed_only(self.model))
                   else []) + [n for n in names if n != self.model]
        seen, out = set(), []
        for n in ordered:
            if n and n not in seen:
                seen.add(n)
                out.append(n)
        return out

    def set_model(self, name: str) -> None:
        if self.chatter is None or not name:
            return
        self.chatter.set_model(name)
        self.model = self.chatter.get_current_model()

    # ---- coder model (for the selfcoder) ----------------------------------
    def coder(self):
        """A chatter to use as the code generator. Prefer a coding-capable model
        on the active provider; fall back to the default chatter."""
        local_coder = local_engine.coder_from_env()      # sAGIML: a local coder engine, when named
        if local_coder is not None:
            return local_coder
        if self.chatter is None:
            return None
        prov = self.provider
        for name in KNOWN_MODELS.get(prov, []):
            if any(tag in name.lower() for tag in ("coder", "code", "gpt-oss", "deepseek", "qwen")):
                c = resolve_chatter(self.api, provider=prov, model=name)
                if c is not None:
                    return c
        return self.chatter
