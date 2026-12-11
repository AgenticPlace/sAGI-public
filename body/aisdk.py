"""body.aisdk — in-house chat UI toolkit for sAGI (MUTABLE, owned in-repo).

A clean-room, NiceGUI-native reimplementation of the useful patterns from
AI-SDK-style chat UIs — owned entirely here, no external SDK dependency. Bells
and whistles:
  * live TOKEN COUNTER (real usage from the chatter's cumulative_usage)
  * streamed markdown responses with a typing indicator
  * STOP (halt rendering a response) and REGENERATE (re-run last prompt)
  * collapsible reasoning/<think> section for reasoning models
  * timestamped user / assistant bubbles
  * self-modification routing with a diff view

ui.py drives this via ChatKit(ctx).mount(); everything visual lives here so it
can be restyled/extended by self-edits without touching the kernel.
"""
from __future__ import annotations

import asyncio
import re
import time

from nicegui import ui

_THINK_RE = re.compile(r"<think>(.*?)</think>", re.DOTALL | re.IGNORECASE)


def _split_reasoning(text: str):
    """Return (reasoning, answer) — pulls out <think>…</think> if present."""
    m = _THINK_RE.search(text or "")
    if not m:
        return "", text or ""
    return m.group(1).strip(), _THINK_RE.sub("", text).strip()


class TokenMeter:
    """Live token counter reading the chatter's real cumulative usage."""

    def __init__(self, mind):
        self.mind = mind
        self.label = ui.label('').classes('text-caption text-grey')
        self._refresh()
        ui.timer(1.0, self._refresh)

    def _refresh(self):
        cu = getattr(getattr(self.mind, 'chatter', None), 'cumulative_usage', None) or {}
        i, o = cu.get('input_tokens', 0), cu.get('output_tokens', 0)
        self.label.set_text(f'tokens · in {i:,} · out {o:,} · total {i + o:,}')


class ChatKit:
    """The full sAGI chat surface: token meter, streamed messages, stop,
    regenerate, and self-modification routing."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.mind = ctx.mind
        self._stop = False
        self._busy = False
        self._last_user = None

    def mount(self) -> None:
        # scrollable conversation, centered column for readability
        self.scroll = ui.scroll_area().classes('w-full').style('height: 66vh;')
        with self.scroll:
            self.messages = ui.column().classes('w-full mx-auto') \
                .style('max-width: 820px; gap: 12px; padding: 8px 4px;')
        # composer pinned to the footer
        with ui.footer().classes('bg-transparent'):
            with ui.row().classes('w-full no-wrap items-center mx-auto q-pa-sm') \
                    .style('max-width: 820px'):
                self.spinner = ui.spinner('dots', size='1.4rem').classes('text-primary')
                self.spinner.set_visibility(False)
                self.text = ui.input(placeholder='ask, or tell sAGI to change itself…') \
                    .props('rounded outlined dense').classes('flex-grow') \
                    .on('keydown.enter', self.send)
                ui.button(icon='send', on_click=self.send).props('round unelevated').tooltip('send')
                ui.button(icon='refresh', on_click=self.regenerate).props('flat round') \
                    .tooltip('regenerate last')
                ui.button(icon='stop_circle', on_click=self._do_stop).props('flat round').tooltip('stop')

    def _scroll_end(self):
        try:
            self.scroll.scroll_to(percent=1.0, duration=0.2)
        except Exception:
            pass

    # ── controls ──────────────────────────────────────────────────────────
    def _do_stop(self):
        self._stop = True

    async def regenerate(self):
        if self._last_user and not self._busy:
            await self._run(self._last_user)

    async def send(self):
        q = (self.text.value or '').strip()
        if not q or self._busy:
            return
        self.text.value = ''
        await self._run(q)

    # ── the interaction ────────────────────────────────────────────────────
    async def _run(self, q: str):
        self._busy = True
        self._stop = False
        self._last_user = q
        self.spinner.set_visibility(True)
        stamp = time.strftime('%H:%M')
        with self.messages:
            ui.chat_message(q, name='you', stamp=stamp, sent=True).props('bg-color=primary text-color=white')
            speaker = getattr(self.mind, 'persona', None) or 'sAGI'     # who is speaking: the persona, or the engine
            bot = ui.chat_message(name=speaker, stamp=stamp, sent=False).props('bg-color=dark text-color=white')
        self._scroll_end()
        try:
            if self.mind.classify(q) == 'self_modify' and self.ctx.selfcoder is not None:
                await self._self_modify(q, bot)
            else:
                await self._stream(lambda ot: self.mind.answer(q, ot), bot)
        finally:
            self.spinner.set_visibility(False)
            self._busy = False
            self._scroll_end()

    async def _stream(self, work, bot):
        loop = asyncio.get_running_loop()
        tq: asyncio.Queue = asyncio.Queue()

        def on_token(chunk):
            loop.call_soon_threadsafe(tq.put_nowait, chunk)

        fut = loop.run_in_executor(None, work, on_token)
        streamed = ''
        while True:
            if self._stop:
                break
            if fut.done() and tq.empty():
                break
            try:
                streamed += await asyncio.wait_for(tq.get(), timeout=0.2)
            except asyncio.TimeoutError:
                continue
            self._render(bot, streamed, streaming=True)
            self._scroll_end()
        result = streamed if self._stop else (await fut or streamed)
        self._render(bot, result + (' _(stopped)_' if self._stop else ''), streaming=False)
        self._scroll_end()
        return result

    def _render(self, bot, text, streaming):
        reasoning, answer = _split_reasoning(text)
        bot.clear()
        with bot:
            if reasoning:
                with ui.expansion('reasoning', icon='psychology').classes('w-full text-caption'):
                    ui.markdown(reasoning)
            ui.markdown(answer or ('▍' if streaming else '(no response)'))

    async def _self_modify(self, q, bot):
        self._render(bot, '🔧 _reasoning about a self-edit…_', streaming=True)
        outcome = await self.ctx.selfcoder.run(q)
        bot.clear()
        with bot:
            if outcome.get('applied'):
                ui.markdown(f"✅ **self-edit applied** to `{outcome.get('target')}` "
                            f"(commit `{(outcome.get('commit') or '?')[:8]}`)")
                if outcome.get('diff'):
                    ui.code(outcome['diff']).classes('w-full').style('max-height:38vh;overflow:auto')
            elif outcome.get('pending_approval'):
                ui.markdown(f"⏸️ **edit needs approval** (touches `{outcome.get('target')}`). "
                            "Open admin → self-modification.")
            else:
                ui.markdown(f"↩️ **rejected & rolled back** — {outcome.get('reason', 'unknown')}")
        if outcome.get('applied') and self.ctx.request_reload:
            self.ctx.request_reload()
