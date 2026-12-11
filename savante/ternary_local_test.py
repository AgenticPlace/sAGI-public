import json, time, urllib.request
from pathlib import Path
# the Savante persona ships in the page mirror; llama-server must be serving Ternary-Bonsai-8B on :18092
sysp = json.load(open(Path(__file__).resolve().parent / "page" / "canon" / "savante.persona"))["system_prompt"]
Q = "Review this claim: 'our model is production ready because the demo worked.'"
for run in ("cold", "warm"):
    body = {"messages": [{"role": "system", "content": sysp}, {"role": "user", "content": Q}], "max_tokens": 160, "temperature": 0.3,
            "seed": 7, "chat_template_kwargs": {"enable_thinking": False}}
    t = time.time()
    d = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:18092/v1/chat/completions", data=json.dumps(body).encode(),
                                                                 headers={"Content-Type": "application/json"}), timeout=3600))
    tm, u = d["timings"], d["usage"]
    print(f"--- {run}: {time.time()-t:.1f}s wall | prompt {u['prompt_tokens']} ({tm['prompt_n']} read, {tm['prompt_ms']/1000:.1f}s, {tm['prompt_per_second']:.2f} tok/s) | "
          f"completion {u['completion_tokens']} ({tm['predicted_ms']/1000:.1f}s, {tm['predicted_per_second']:.2f} tok/s) | finish {d['choices'][0]['finish_reason']}")
    print("A:", d["choices"][0]["message"]["content"][:500])
