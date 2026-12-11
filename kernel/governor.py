"""kernel.governor — the gate (PROTECTED): kill switch + risk classification + approvals.

Policy (per the chosen safety posture):
  * The sandbox already confines edits to body/ — kernel/ is simply not reachable
    by the loop.
  * Body edits that introduce *capability-expanding* code (subprocess, eval/exec,
    sockets, filesystem deletion, dynamic import, network) that was not already
    present are routed to a human-approval queue instead of auto-applying.
  * A kill switch disables the whole self-coding loop.
"""
from __future__ import annotations

import asyncio
import itertools
import re
from typing import Callable, Dict, List

from nicegui import ui

# capability markers: if a candidate introduces one the original lacked, require approval
_RISK_PATTERNS = [
    r"\bimport\s+os\b", r"\bimport\s+subprocess\b", r"\bimport\s+socket\b",
    r"\bimport\s+shutil\b", r"\bsubprocess\.", r"\bos\.system\b", r"\bos\.popen\b",
    r"\beval\s*\(", r"\bexec\s*\(", r"\b__import__\s*\(", r"\bshutil\.rmtree\b",
    r"\bsocket\.", r"\brequests\.", r"\bhttpx\.", r"\burllib\b", r"\bopen\s*\([^)]*['\"][wa]",
]
_RISK_RE = [re.compile(p) for p in _RISK_PATTERNS]


class Governor:
    def __init__(self):
        self.enabled = True                       # kill switch (True = loop allowed)
        self.pending: List[Dict] = []             # edits awaiting human approval
        self._ids = itertools.count(1)
        self.on_apply: Callable[[Dict], Dict] | None = None   # set by SelfCoder
        self.on_reject: Callable[[Dict], None] | None = None

    # ---- policy ------------------------------------------------------------
    def classify_change(self, original: str, candidate: str) -> str:
        """'auto' if the edit only changes body logic; 'approval' if it introduces
        capability-expanding constructs the original did not already contain."""
        for rx in _RISK_RE:
            if rx.search(candidate) and not rx.search(original or ""):
                return "approval"
        return "auto"

    def enqueue(self, item: Dict) -> int:
        item = {"id": next(self._ids), **item}
        self.pending.append(item)
        return item["id"]

    # ---- UI ---------------------------------------------------------------
    def render_approvals(self, on_change: Callable | None = None) -> None:
        # (the self-coding kill switch is rendered by the admin panel, grouped
        # directly under the memory toggle; this method renders only approvals)
        if not self.pending:
            ui.label("no edits awaiting approval").classes("text-caption text-grey")
            return

        for item in list(self.pending):
            with ui.card().classes("w-full"):
                ui.label(f"#{item['id']} · {item.get('target','?')} · "
                         f"{item.get('why','capability change')}").classes("text-bold")
                if item.get("diff"):
                    ui.code(item["diff"]).classes("w-full").style("max-height:30vh;overflow:auto")

                async def _approve(it=item):
                    if self.on_apply:
                        await asyncio.get_running_loop().run_in_executor(None, self.on_apply, it)
                    self._remove(it)
                    if on_change:
                        on_change()

                def _reject(it=item):
                    if self.on_reject:
                        self.on_reject(it)
                    self._remove(it)
                    if on_change:
                        on_change()

                with ui.row():
                    ui.button("approve", on_click=_approve, color="positive")
                    ui.button("reject", on_click=_reject, color="negative")

    def _remove(self, item: Dict) -> None:
        self.pending = [p for p in self.pending if p["id"] != item["id"]]
