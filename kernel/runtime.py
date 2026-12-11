"""kernel.runtime — the trusted pivot (PROTECTED).

Owns the two invariants: it holds the '/' route (input channel) and renders the
body (output channel), and it can hot-reload the body after a self-edit. It never
lets a body rewrite remove its own ability to boot; if the reloaded body import
fails, the kernel keeps serving the last-good module.

This file is off-limits to the autonomous self-coding loop (see kernel.governor).
"""
from __future__ import annotations

import importlib
import logging
import os

from nicegui import ui

from body import mind as _mind_mod
from body import ui as _ui_mod

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("sAGI.runtime")


class Context:
    """Stable contract handed to body.ui.render(). The body may change; these
    attribute names may not (they are part of the protected kernel API)."""

    def __init__(self):
        self.mind = _mind_mod.Mind()
        self.selfcoder = None      # set below if the engine imports
        self.governor = None
        self.journal = None
        self.gitmind = None        # permanence + rollback (set below)
        self.request_reload = self._reload

    def _reload(self):
        """Hot-reload the mutable body after a self-edit, then refresh the client.
        Falls back to the currently-loaded modules if the new code fails to import."""
        try:
            importlib.reload(_mind_mod)
            importlib.reload(_ui_mod)
            self.mind = _mind_mod.Mind()
            if self.selfcoder is not None:
                self.selfcoder.mind = self.mind
            log.info("body hot-reloaded")
        except Exception as e:  # never let a bad reload break the running app
            log.error("body reload failed, keeping last-good modules: %s", e)
        try:
            ui.navigate.reload()
        except Exception:
            pass


ctx = Context()

# Permanence of memory + rollback (gitmind): anchor state0 as the point of departure.
try:
    from kernel import gitmind_bridge
    ctx.gitmind = gitmind_bridge
    anchor = gitmind_bridge.mark_state0()
    log.info("gitmind active; state0 = %s", (anchor or "?")[:8])
except Exception as e:  # pragma: no cover
    log.info("gitmind not active: %s", e)

# Wire optional subsystems if present (kept import-tolerant during the build).
try:
    from kernel.selfcoder import SelfCoder
    ctx.selfcoder = SelfCoder(ctx.mind)
    ctx.selfcoder.gitmind = ctx.gitmind
    ctx.governor = ctx.selfcoder.governor
    ctx.journal = ctx.selfcoder.journal
except Exception as e:  # pragma: no cover
    log.info("selfcoder not active yet: %s", e)


@ui.page("/")
def index():
    # attribute lookup (not a bound import) so hot-reload picks up new code
    _ui_mod.render(ctx)


def run():
    # sAGI is the agent; easyAGI (body.ui) is its frontend. 8081 avoids ezAGI's 8080.
    # ROADMAP step 5: SAGI_HOST (default loopback: the UI can change sAGI's own code, so it is not offered to
    # the network unless asked), SAGI_PORT, SAGI_SHOW_BROWSER (default off: no browser window that outlives sAGI).
    # Read from the repo's .env, wherever sAGI is started from. Ctrl-C or SIGTERM stops it and frees the port.
    try:
        from dotenv import load_dotenv
        from kernel.paths import ROOT
        load_dotenv(ROOT / ".env")
    except Exception:  # pragma: no cover
        pass
    host = (os.environ.get("SAGI_HOST") or "127.0.0.1").strip()
    port = int(os.environ.get("SAGI_PORT") or 8081)
    show = (os.environ.get("SAGI_SHOW_BROWSER") or "0").strip().lower() in ("1", "true", "yes", "on")
    ui.run(title="sAGI", host=host, port=port, reload=False, show=show)
