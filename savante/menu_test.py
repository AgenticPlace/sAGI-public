import time, re, json, urllib.request
from gradio_client import Client
c = Client("Gregory-L/mindXhfgradio", verbose=False)
ONE, TER = "bonsai-8b (1-bit, CPU llama.cpp)", "ternary-bonsai-8b (CPU llama.cpp)"
SAV = "sAGI · Savante on Bonsai"
def ask(q, where, persona=SAV, npred=160):
    t = time.time()
    r = c.predict(text=q, where=where, bz_persona=persona, npred=npred, temp=0.3, seed=7, api_name="/mindx")
    st = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", r[1]))
    g = lambda pat: (re.search(pat, st) or [None, None])[1]
    print(f"--- [{where.split(' ')[0]} · {persona.split(' ')[0]}] {time.time()-t:.0f}s wall | Q: {q}", flush=True)
    print("A:", r[0].split("\n\n— ")[0][:600], flush=True)
    print(f"MEASURED: prompt {g(r'prompt (\d+)')} · completion {g(r'completion (\d+)')} · first token {g(r'first token ([\d.]+) s')} s · "
          f"total {g(r'tok/s in ([\d.]+) s')} s · CPU {g(r'CPU ([\d.]+) s')} s · ready after {g(r'ready after ([\d.]+) s')} s · loaded now: {g(r'loaded now: ([^·]+)')}", flush=True)
Q = "Review this claim: 'our model is production ready because the demo worked.'"
ask(Q, ONE)
ask(Q, TER)
ask(Q, ONE)
ask(Q, TER)
