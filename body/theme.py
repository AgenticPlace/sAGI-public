"""body.theme — the frontend's visual expression (MUTABLE, small on purpose).

sAGI rewrites THIS file for appearance changes — background, colors, fonts,
dark/light. Kept tiny so the coder can regenerate the whole file quickly and
reliably. render(ctx) calls apply() first, guarded, so a broken theme can never
remove the ability to take input and show a response.

Direction: a dark "living-system console" — deep slate base, one electric-indigo
accent (the self-modifying mind), amber/green for forget/remember state.
"""
from nicegui import ui


def apply() -> None:
    """Apply the current look. Edit this to restyle sAGI's frontend."""
    ui.colors(
        primary="#7c5cff",     # electric indigo — the accent
        secondary="#22d3ee",   # cyan — data / instrumentation
        accent="#f59e0b",      # amber
        positive="#34d399",    # remembering
        negative="#f87171",    # off / forget
        warning="#f59e0b",
        dark="#0e1116",
        dark_page="#0b0d12",
    )
    # atmospheric background — a soft indigo glow over near-black
    ui.query("body").style(
        "background: radial-gradient(1100px 560px at 72% -12%, "
        "#1a1e2e 0%, #0e1116 58%) fixed;"
    )
