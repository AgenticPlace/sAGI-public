"""drAIML persona: engine requirements live in engine.py."""
import re as _re

_STOP = frozenset("the and for are was were this that with from what which who whom how why when where does did doing "
                  "done can could would should will shall may might must have has had having been being into onto over "
                  "under about your yours you its they them their there here then than also just only very more most "
                  "some any all not but yes our ours ask tell me my mine please".split())


def ragesearch_terms(q: str) -> list:
    """ragesearch/1's query_terms and STOP list, from GATERAGE/ragebar python/ragesearch.py 1.0.0 (Apache-2.0):
    [a-z0-9]+ words over three letters, stop words dropped."""
    seen, out = set(), []
    for w in _re.findall(r"[a-z0-9]+", (q or "").lower()):
        if len(w) > 2 and w not in _STOP and w not in seen:
            seen.add(w)
            out.append(w)
    return out
