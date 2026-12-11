"""sAGI body — the mutable layer the system may rewrite.

Everything here (the easyAGI UI, the reasoning/routing, the prompts) is fair
game for the self-coding loop, provided a candidate edit still passes the
kernel's invariant smoke test (can take input, can show a response).
"""
