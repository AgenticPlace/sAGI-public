import json
import sys

from modules.nvidia.detect import status

s = status()
if "--json" in sys.argv:
    print(json.dumps(s, indent=2))
else:
    print("GPUs:        " + (", ".join(f"{g['name']} (sm {g['compute_cap']})" for g in s["gpus"]) or "none found"))
    print(f"CUDA:        {s['cuda_version'] or 'not found'}  {s['cuda_toolkit'] or ''}")
    print(f"tileiras:    {s['tileiras'] or 'not found'}")
    print(f"Rust:        {s['rust'] or 'not found'}")
    print(f"cutile-rs:   {s['cutile_rs'] or 'missing'}")
    print("cuTile path: " + ("ready" if s["cutile_ready"] else "not ready"))
    for m in s["missing"]:
        print(f"  needs: {m}")
