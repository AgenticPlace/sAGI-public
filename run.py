#!/usr/bin/env python3
"""sAGI entrypoint (easyAGI frontend). From the repo root, after ./install.sh:

    .venv/bin/python run.py        # → http://localhost:8081
"""
from kernel.runtime import run

if __name__ in {"__main__", "__mp_main__"}:
    run()
