from __future__ import annotations

import asyncio

from nicegui import ui


def render(ctx) -> None:
    # apply the current visual theme first (guarded: a broken theme must never
    # break input/output). Reloaded each render so theme self-edits show at once.
    try:
        import importlib
        from body import theme as _theme
        importlib.reload(_theme)
        _theme.apply()
    except Exception:
        pass

    # Ensure the response bubble style is applied to all chat messages
    try:
        ui.add_css('''
        .q-chat-message .q-msg-text {
            background: #282c34 !important;
            color: #c9d1d9 !important;
            border-radius: 12px !important;
            padding: 6px 12px !important;
            box-shadow: 0 1px 3px rgba(0,0,0,.3) !important;
        }
        ''')
    except Exception:
        pass

    dark = ui.dark_mode(value=True)   # console defaults to dark; toggle in the header
    provider = getattr(ctx.mind, 'provider', None) or 'no provider'

    # admin drawer (built first so the header button can open it)
    admin = None
    if ctx.gitmind is not None or ctx.governor is not None or ctx.journal is not None:
        admin = _admin_panel(ctx)

    # ── app-bar: identity + live instrumentation + controls ───────────────
    with ui.header(elevated=True).classes('items-center q-px-md') \
            .style('background: rgba(14,17,22,0.72); backdrop-filter: blur(8px)'):
        ui.icon('smart_toy').classes('text-2xl text-primary')
        ui.label('sAGI').classes('text-h6 text-weight-bold')
        # tagline sits to the right of sAGI, on the same horizontal line
        ui.label('self-modifying AGI').classes('text-caption text-grey-5 q-ml-sm self-center')
        ui.space()
        try:
            from body import aisdk as _aisdk
            _aisdk.TokenMeter(ctx.mind)          # live token instrumentation
        except Exception:
            pass
        if getattr(ctx.mind, 'chatter', None) is not None:
            def _pick_model(e):
                ctx.mind.set_model(e.value)
                ui.notify(f'model → {ctx.mind.model}')
            ui.select(ctx.mind.models(), value=ctx.mind.model,
                      on_change=_pick_model).props('dense options-dense borderless') \
                .classes('text-caption').style('min-width: 190px').tooltip('model')
        if hasattr(ctx.mind, 'personas') and ctx.mind.personas():
            def _pick_persona(e):
                ctx.mind.set_persona(None if e.value == 'sAGI' else e.value)
                ui.notify(f'persona → {ctx.mind.persona or "sAGI (engine)"}')
            ui.select(['sAGI'] + ctx.mind.personas(), value=ctx.mind.persona or 'sAGI',
                      on_change=_pick_persona).props('dense options-dense borderless') \
                .classes('text-caption').style('min-width: 110px').tooltip('persona: who the sAGI engine speaks as')
        try:                                     # the RAGEbar, wired to sAGI's own RAGE search
            from body import rage_bar
            rage_bar.mount(ctx)
        except Exception:
            pass
        ui.button(icon='dark_mode', on_click=dark.toggle).props('flat round dense') \
            .tooltip('toggle dark / light')
        if admin is not None:
            ui.button(icon='tune', on_click=admin.toggle).props('flat round dense') \
                .tooltip('admin — controls, .history, memory & rollback')

    # the chat surface (in-house aisdk toolkit: streaming, stop, regenerate,
    # reasoning view). Guarded with a minimal fallback so a broken aisdk self-edit
    # can never remove the input/output invariant.
    try:
        from body import aisdk
        aisdk.ChatKit(ctx).mount()
    except Exception:
        _fallback_chat(ctx)


def _fallback_chat(ctx) -> None:
    """Minimal input→output surface used if the aisdk toolkit fails to load —
    guarantees the invariant survives any body self-edit."""
    messages = ui.column().classes('w-full').style('min-height: 40vh; gap: 8px;')

    async def send():
        q = (text.value or '').strip()
        if not q:
            return
        text.value = ''
        with messages:
            ui.chat_message(q, name='you', sent=True)
            # Apply bubble styling by adding the relevant CSS class
            bot = ui.chat_message(name=getattr(ctx.mind, 'persona', None) or 'sAGI', sent=False).classes('q-chat-message')
        answer = await asyncio.get_running_loop().run_in_executor(None, ctx.mind.answer, q)
        bot.clear()
        with bot:
            ui.markdown(answer or '(no response)')

    with ui.row().classes('w-full no-wrap items-center'):
        text = ui.input(placeholder='ask…').classes('flex-grow').on('keydown.enter', send)
        ui.button('send', on_click=send)


def _admin_panel(ctx) -> None:
    """All operator controls behind a single top-right admin toggle:
    remember/forget, memory & rollback (backup / restore-local / return-to-state0),
    the .history state switcher, and self-modification approvals + journal."""
    gm = ctx.gitmind

    with ui.right_drawer(value=False).props('bordered').classes('admin-drawer') as admin:
        ui.label('admin').classes('text-h6')

        if ctx.selfcoder is not None:
            with ui.row().classes('items-center gap-2'):
                _status = ui.badge('', color='green').props('rounded')

                def _refresh_remember():
                    on = ctx.selfcoder.remember
                    _status.set_text('remembering' if on else 'forgetting')
                    _status._props['color'] = 'green' if on else 'orange'
                    _status.update()

                def _toggle_remember(e):
                    ctx.selfcoder.remember = bool(e.value)
                    _refresh_remember()

                ui.switch('remember', value=ctx.selfcoder.remember, on_change=_toggle_remember)
                _refresh_remember()
            ui.label('memory master — ON by default. Turn OFF to stop all memory '
                     'from this moment (forget).').classes('text-caption text-grey')

        # self-coding kill switch — directly under the memory toggle
        if ctx.governor is not None:
            with ui.row().classes('items-center gap-2'):
                _sc = ui.badge('', color='green').props('rounded')

                def _refresh_sc():
                    on = ctx.governor.enabled
                    _sc.set_text('self-coding on' if on else 'self-coding off')
                    _sc._props['color'] = 'green' if on else 'red'
                    _sc.update()

                def _toggle_sc(e):
                    ctx.governor.enabled = bool(e.value)
                    _refresh_sc()

                ui.switch('self-coding', value=ctx.governor.enabled, on_change=_toggle_sc)
                _refresh_sc()
            ui.label('ON by default. OFF disables all self-editing.').classes('text-caption text-grey')

        if gm is not None:
            rep = gm.report()
            st = rep.get('state', {})
            _rel = gm.release_tag() if hasattr(gm, 'release_tag') else None
            ui.label(f"head {st.get('short','?')} · state0 {(gm.state0_sha() or '?')[:8]} · "
                     f"release {_rel or 'none'} · "
                     f"self-rollbacks {rep.get('self_rollback_count', 0)}").classes('text-caption')
            lb = rep.get('last_backup')
            ui.label(f"last backup: {lb.get('label') if lb else 'none'} · "
                     f"{len(gm.local_backups())} local bundle(s)").classes('text-caption text-grey')

            async def _backup():
                await asyncio.get_running_loop().run_in_executor(None, gm.backup_sync)
                ui.notify('repo bundled & replicated (gitmind backup)')

            def _restore_local():
                res = gm.restore_from_local()
                ui.notify(f"restored: {res.get('from_bundle','?')} (ok={res.get('ok')})"
                          + (f" · {res['error']}" if res.get('error') else ''))
                if ctx.request_reload:
                    ctx.request_reload()

            def _confirm_reset():
                with ui.dialog() as d, ui.card():
                    ui.label('Return to state0 (the current release)? Undoes every self-edit since it, '
                             'on a sagi/restore-* branch; master stays where it is. The gitmind '
                             'memory ledger survives.')
                    with ui.row():
                        def _do():
                            d.close()
                            res = gm.return_to_state0(hard=True)
                            ui.notify(f"returned to state0 (ok={res.get('ok')})"
                                      + (f" · {res['error']}" if res.get('error') else ''))
                            if ctx.request_reload:
                                ctx.request_reload()
                        ui.button('return to 0', on_click=_do, color='negative')
                        ui.button('cancel', on_click=d.close)
                d.open()

            with ui.row():
                ui.button('backup', on_click=_backup)
                ui.button('restore local', on_click=_restore_local).props('outline')
                ui.button('⤺ state0', on_click=_confirm_reset, color='warning')

            ui.label('.history — toggle a memory off to forget it · click to change state') \
                .classes('text-bold q-mt-md')
            with ui.column().classes('w-full').style('gap:2px'):
                for h in gm.history(20):
                    with ui.row().classes('items-center no-wrap w-full gap-1'):
                        def _toggle_mem(e, sha=h['sha']):
                            gm.set_forgotten(sha, not bool(e.value))   # switch on = remembered
                            ui.notify(('remembering ' if e.value else 'forgot ') + sha[:8])
                        ui.switch(value=not h['forgotten'], on_change=_toggle_mem).props('dense') \
                            .tooltip('on = remembered · off = forgotten')

                        def _go(sha=h['sha']):
                            res = gm.change_state(sha)
                            ui.notify(f"state → {(res.get('to') or '?')[:8]} (ok={res.get('ok')})"
                                      + (f" · {res['error']}" if res.get('error') else ''),
                                      type='positive' if res.get('ok') else 'warning')
                            if ctx.request_reload:
                                ctx.request_reload()
                        mark = '● ' if h['is_head'] else '　'
                        tag = ' ⟵ state0' if h['is_state0'] else ''
                        btn = ui.button(f"{mark}{h['short']} · {h['subject'][:24]}{tag}", on_click=_go) \
                            .props('flat dense no-caps align=left').classes('flex-grow')
                        if h['forgotten']:
                            btn.style('opacity:0.4; text-decoration:line-through')

        if ctx.governor is not None:
            ui.label('self-modification').classes('text-bold q-mt-md')
            ctx.governor.render_approvals(on_change=ctx.request_reload)
        if ctx.journal is not None:
            ui.label('journal').classes('text-bold q-mt-md')
            for entry in ctx.journal.recent(10):
                ui.label(f"{entry.get('time','')} · {entry.get('status','')} · "
                         f"{entry.get('target','')}").classes('text-caption')

    return admin   # the header opens it