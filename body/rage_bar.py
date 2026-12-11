"""The RAGEbar in sAGI's page, wired to sAGI's own RAGE search (rage/service.py).

    /ragesearch/health, /ragesearch/search    ragesearch/1, same origin (agent mode answers with sAGI's model)
    /rage-ui/                                 the field (ragebar immersive 1.4.0, Apache-2.0) and sagi-rage.js

`mount(ctx)` registers the routes once per process and puts a RAGE button in the page. body/ui.py calls it
inside a guard, so a failure here can never take the chat away (the input/output invariant)."""

import os
import threading
from pathlib import Path
from urllib.parse import urlsplit

WEB = Path(__file__).resolve().parents[1] / "rage" / "web"
_mounted = False
_agent_busy = threading.BoundedSemaphore(1)     # one agent answer at a time: it runs the chat model
LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def allowed_hosts() -> set:
    """The names sAGI's page may be reached by: loopback, SAGI_HOST when it names one host, and the names in
    SAGI_RAGE_HOSTS (comma separated, for a LAN address the operator opened sAGI on)."""
    names = set(LOOPBACK)
    h = (os.environ.get("SAGI_HOST") or "").strip().strip("[]")
    if h and h not in ("0.0.0.0", "::"):
        names.add(h.lower())
    names |= {x.strip().strip("[]").lower() for x in (os.environ.get("SAGI_RAGE_HOSTS") or "").split(",") if x.strip()}
    return names


def refuse(host_header: str, origin: str, fetch_site: str = "") -> str:
    """Why a request to /ragesearch is refused, or "" when it is not. The Host must be one of allowed_hosts()
    (so a page on another site that rebinds its name to 127.0.0.1 is refused); an Origin, when sent, must be this
    same page; and Sec-Fetch-Site, which browsers send on every request (an <img> or a no-cors fetch included,
    where no Origin is sent), must say same-origin or none (typed in the address bar). A client that sends
    neither header (curl, a script on this machine) is not a browser led by another site."""
    host = (urlsplit("//" + (host_header or "")).hostname or "").lower()
    if host not in allowed_hosts():
        return f"Host {host or '(none)'} is not this sAGI"
    if origin and origin != "null":
        o = urlsplit(origin)
        if (o.hostname or "").lower() != host or o.netloc.lower() != (host_header or "").lower():
            return "another site may not ask this sAGI"
    elif origin == "null":
        return "another site may not ask this sAGI"
    if fetch_site and fetch_site.lower() not in ("same-origin", "none"):
        return "another site may not ask this sAGI"
    return ""


def _generate(ctx):
    """Agent mode's answer step: sAGI's current model, given the passages as the system text."""
    chatter = getattr(ctx.mind, "chatter", None)
    if chatter is None:
        return None

    def gen(system: str, user: str) -> str:
        out = chatter.generate_response(f"{system}\n\nUser: {user}\nAnswer:") or ""
        if out.lower().startswith("error:"):     # the chatters report a failed call as text: an answer it is not
            raise RuntimeError(out[6:].strip()[:200])
        return out
    return gen


def routes(ctx) -> None:
    global _mounted
    if _mounted:
        return
    from fastapi import Request
    from fastapi.responses import JSONResponse
    from nicegui import app
    from rage import service

    def _answer(path: str, request: Request):
        why = refuse(request.headers.get("host", ""), request.headers.get("origin", ""),
                     request.headers.get("sec-fetch-site", ""))
        if why:
            return JSONResponse({"error": why}, status_code=403, headers={"Cache-Control": "no-store"})
        params = dict(request.query_params)
        if params.get("mode") == "agent":
            if not _agent_busy.acquire(blocking=False):
                return JSONResponse({"error": "the agent is answering another question: ask again in a moment"},
                                    status_code=429, headers={"Cache-Control": "no-store", "Retry-After": "5"})
            try:
                code, body = service.handle(path, params, _generate(ctx))
            finally:
                _agent_busy.release()
        else:
            code, body = service.handle(path, params, None)
        return JSONResponse(body, status_code=code, headers={"Cache-Control": "no-store"})

    @app.get("/ragesearch/health")
    def _health(request: Request):          # sync: FastAPI runs it in a worker thread
        return _answer("/health", request)

    @app.get("/ragesearch/search")
    def _search(request: Request):
        return _answer("/search", request)

    app.add_static_files("/rage-ui", str(WEB))
    _mounted = True


def mount(ctx) -> None:
    from nicegui import ui
    routes(ctx)
    ui.add_body_html('<script src="/rage-ui/sagi-rage.js" defer></script>')
    ui.button("RAGE", on_click=lambda: ui.run_javascript("window.SAGIRage && SAGIRage.open('')")) \
        .props("flat dense no-caps").classes("text-weight-bold") \
        .tooltip('RAGE search: the corpora sAGI has ingested, words and meaning joined by rank ("/" opens it)')
