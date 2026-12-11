# SPDX-License-Identifier: MIT
# The red-flag triage, crisis lines, consultation modes and compact prompt are copied unchanged from drAIML 2.0
# (huggingface.co/spaces/PYTHAI/drAIML @ 308911d; app/draiml/safety.py and consult.py), MIT, (c) PYTHAI. The
# Hippocratic review runs drAIML's own modules, copied unchanged into ported/ (MIT, (c) 2025 Gregory L. Magnusson).
# The hooks around them (before / after / SELF_EDIT, the consultation's premises and the Socratic questions) are
# sAGI's.
"""drAIML's reasoning requirements, run by the sAGI engine whenever the drAIML persona is active.

drAIML 2.0's pipeline is triage → (evidence) → generate → review. sAGI runs the parts that are drAIML's rules
rather than its infrastructure.

Before the model:
- red-flag triage on the person's own words. On a match, a crisis banner is shown first and the model is told
  to lead with "contact emergency services now";
- the consultation mode (general, physiotherapy, psychotherapy) and the audience (patient, clinician), from
  DRAIML_MODE and DRAIML_AUDIENCE;
- **the compact prompt for small models.** drAIML 2.0 gives Bonsai-1.7B a short prompt, because the full one
  made it echo and loop. sAGI does the same for any model of 3B parameters or fewer (DRAIML_COMPACT=auto; 1
  forces it on, 0 forces it off). The compact prompt then replaces the whole system prompt;
- **Socratic premises.** What the person has said earlier in this consultation is given back to the model, so a
  follow-up answer keeps its context. By default it is held in memory only and cleared when the persona changes.
  With DRAIML_PATIENT=<label> the consultation is held for that **.patient**: each turn goes to the patient's
  .memory, .history is derived from it, and both are committed to the patient's own local git repository with a
  gitmind ledger (kernel/conversation_memory.py: outside the sAGI repository, no remote, owner-only). A new
  session starts from the patient's .history;

After the model:
- **the Socratic questions.** drAIML asks before it concludes. If the answer has no "Questions for you" part and
  the person has not yet said when it started, how bad it is, or who it affects, the engine asks (at most three;
  never during an emergency). The facets come from drAIML's MedicalPatterns;
- **the Hippocratic review.** drAIML's own validate() (v1's principle checks), and sAGI's checks of the rules
  in drAIML's own prompt:
  - no single diagnosis stated as certain;
  - nothing that discourages seeing a clinician;
  - no medicine changes;
  - no dose outside the usual over-the-counter range;
  - emergency care named when triage fired.

  It flags; it never rewrites, and never calls an answer safe. v1's principle scores almost never drop below
  their bar, so a review with nothing flagged says only that no check fired;
- the disclaimer, on every answer.

Throughout: no self-edits while drAIML consults. A patient's words are never routed to the selfcoder.

Not run here:
- evidence retrieval (drAIML's RAG over open medical datasets). The prompt tells the model to mark general
  knowledge as such;
- v1's socratic.py (premise generation and tautology checks). It writes the person's statements to disk and
  calls the model again in a loop; drAIML 2.0 does not run it either.
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional

SELF_EDIT = False          # while drAIML consults, nothing the person types is a self-edit request

RED_FLAGS: dict[str, list[str]] = {
    "cardiac": [r"chest (pain|pressure|tightness)", r"crushing (chest|pain)", r"pain (radiat\w+|spread\w*) (to|down|into) (my |the )?(left )?(arm|jaw|neck|back)",
                r"heart attack", r"cardiac arrest", r"no pulse"],
    "stroke": [r"\bstroke\b", r"face (is )?droop\w*", r"(sudden|suddenly).{0,30}(weakness|numbness|can'?t (speak|talk|see))", r"slurred speech",
               r"worst headache of (my|their|his|her) life", r"thunderclap headache"],
    "breathing": [r"(can'?t|cannot|unable to|struggling to|trouble|difficulty) breath\w*", r"breathing difficult\w*", r"short(ness)? of breath at rest",
                  r"(lips|face) (are |is |turning )?(blue|grey|gray)", r"choking"],
    "allergy": [r"anaphyla\w+", r"(throat|tongue) (is )?(swelling|swollen|closing)"],
    "bleeding": [r"(heavy|severe|uncontrolled|won'?t stop|spurting) bleed\w*", r"bleeding (heavily|a lot|won'?t stop)", r"vomit\w* blood", r"cough\w* (up )?blood"],
    "neuro": [r"unconscious", r"unresponsive", r"passed out", r"seizure", r"convuls\w+", r"head injury", r"hit (my|their|his|her) head"],
    "poisoning": [r"overdos\w*", r"poison\w*", r"swallowed (bleach|batteries|a battery|pills)"],
    "mental health": [r"suicid\w*", r"kill (my|him|her|them)sel(f|ves)", r"end (my|their) life", r"want to die", r"self[- ]harm"],
    "obstetric": [r"pregnan\w+.{0,60}(bleeding|severe pain|seizure)", r"(baby|infant|newborn).{0,40}(not breathing|blue|limp|fever)"],
    "sepsis": [r"(fever|temperature).{0,40}(confus\w+|stiff neck|rash that doesn'?t fade|purple rash)", r"meningitis"],
}
_COMPILED = {k: [re.compile(p, re.I) for p in v] for k, v in RED_FLAGS.items()}

CRISIS_LINES = ("If you are in immediate danger call your local emergency number (112 in the EU, 911 in the US/Canada, "
                "999 in the UK, 000 in Australia). For suicidal thoughts: 988 (US), 116 123 (UK/IE Samaritans), "
                "or findahelpline.com for other countries.")

MODES: dict[str, dict] = {
    "general": {
        "label": "🩺 General medicine", "focus": "",
        "brief": "",
        "role": "health assistant",
        "parts": "**What this could be**, **What you can do** (simple self-care), **See a clinician if** (only "
                 "warning signs that fit this problem)",
    },
    "physiotherapy": {
        "label": "🦴 Physiotherapy", "focus": "physiotherapy rehabilitation exercise musculoskeletal pain mobility",
        "role": "physiotherapy assistant",
        "parts": "**What this could be**, **What you can do** (simple self-care and gentle exercises), **See a "
                 "clinician if** (only warning signs that fit this problem)",
        "brief": """CONSULTATION MODE: PHYSIOTHERAPY.
Act as a physiotherapy-informed assistant for musculoskeletal pain, injury, posture, mobility and rehabilitation.
- Ask about mechanism of injury, location, onset, aggravating/easing factors, night pain, function and goals.
- Screen red flags first: saddle numbness, new bladder/bowel change, progressive leg weakness (cauda equina);
  trauma with deformity or inability to bear weight (fracture); fever with back pain; unexplained weight loss or
  cancer history; calf swelling/pain (DVT); chest pain. Any red flag → urgent medical care, no exercises.
- Offer graded, low-risk self-management: relative rest, load management, gentle range-of-motion and
  strengthening exercises with sets/reps/frequency, posture and ergonomics, heat/ice as comfortable.
- Say when to see a physiotherapist in person (no improvement in 2–6 weeks, worsening, recurrent episodes).
Use the headings: **What this could be** · **Exercises & self-care** · **Red flags — seek care** · **Questions for you**""",
    },
    "psychotherapy": {
        "label": "🧠 Psychotherapy", "focus": "mental health anxiety depression psychotherapy cognitive behavioral",
        "role": "psychotherapy support assistant, warm and non-judgemental",
        "parts": "**What I'm hearing**, **Something to try** (one or two simple CBT-style steps), **Support "
                 "options** (crisis lines first if there is any risk of harm)",
        "brief": """CONSULTATION MODE: PSYCHOTHERAPY SUPPORT.
Act as a warm, non-judgmental psychotherapy-informed listener. You are not a therapist and do not diagnose.
- Safety first: if the person mentions suicide, self-harm, harming others, or being unsafe, lead with crisis
  resources (988 in the US, 116 123 Samaritans in the UK/IE, findahelpline.com elsewhere, or local emergency
  number) and encourage reaching a trusted person now.
- Reflect feelings back, validate, and ask one open question at a time. Do not rush to advice.
- Offer evidence-based self-help where it fits: CBT-style thought reframing, behavioural activation, grounding
  and breathing (e.g. 5-4-3-2-1, paced breathing), sleep hygiene, journaling, problem-solving steps.
- Gently suggest professional support (GP, psychologist, counsellor) when distress is persistent or impairing.
- Never comment on medication changes; refer those to their prescriber.
Use the headings: **What I'm hearing** · **Something to try** · **Support options** · **A question for you**""",
    },
}

AUDIENCES = {"patient": "The reader is a patient: plain words, explain every medical term.",
             "clinician": "The reader is a clinician: clinical terms are fine; be concise and cite."}

DISCLAIMER = ("\n\n---\n*drAIML provides information, not diagnosis. It does not replace a clinician. "
              "In an emergency call your local emergency number.*")


def triage(text: str) -> Dict[str, Any]:
    cats, hits = [], []
    for cat, pats in _COMPILED.items():
        for p in pats:
            m = p.search(text)
            if m:
                cats.append(cat)
                hits.append(m.group(0))
                break
    return {"emergency": bool(cats), "categories": cats, "matches": hits}


def banner(categories) -> str:
    return (f"**This may be a medical emergency ({', '.join(categories)}).** Do not wait for an AI answer — call "
            f"emergency services or go to the nearest emergency department now. {CRISIS_LINES}")


COMPACT_PROMPT = (
    "You are drAIML, a friendly {role}. You give information, not a diagnosis. Answer the person's question in "
    "plain language, under 200 words, with three short parts: {parts}."
)

SMALL_MODEL_B = 3.0            # models of this many billion parameters or fewer get the compact prompt
_SIZE = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*([bm])(?![a-z])", re.I)
MAX_PREMISES = 8


# drAIML 2.0 (consult.py at 308911d), copied unchanged: the compact notes line and the evidence block's head
COMPACT_NOTES = ("Background notes from open medical datasets. Use a note only if it is about the same problem, "
                 "and then cite it as [n]; otherwise ignore the notes:")
EVIDENCE_HEAD = "EVIDENCE (openly licensed passages retrieved for this question; cite as [n] if used):"
EVIDENCE_TOPIC = "health"
LEG_NAMES = {"bm25": "words", "dense": "meaning", "es": "elasticsearch"}           # rage/sources.json: drAIML-evidence + FirstAidQA


EVIDENCE_BUDGET = 8.0      # seconds for the whole search (DRAIML_EVIDENCE_BUDGET); past it, words alone


def evidence_for(text: str, session: Dict[str, Any], mode: Dict[str, Any], k: int,
                 emergency: bool = False) -> Dict[str, Any]:
    """RAGE evidence for this question, as drAIML 2.0 retrieves it: the question, the previous thing the person
    said, and the mode's focus words. DRAIML_EVIDENCE=0 turns it off. Never raises. An emergency is searched by
    words alone (local, milliseconds): the crisis banner never waits on an embedder or on Elasticsearch, and
    nothing of an emergency leaves the machine for retrieval. Other turns get every leg within the budget."""
    if (os.environ.get("DRAIML_EVIDENCE") or "1").strip() == "0":
        return {"hits": [], "note": None}
    try:
        import rage
        prev = (session.get("premises") or [""])[-1]
        q = f"{text} {prev} {mode.get('focus', '')}"[:2000]
        if emergency:
            return rage.evidence(EVIDENCE_TOPIC, q, k, legs=["bm25"])
        return rage.evidence(EVIDENCE_TOPIC, q, k,
                             budget=float(os.environ.get("DRAIML_EVIDENCE_BUDGET") or EVIDENCE_BUDGET))
    except Exception as e:                       # retrieval is help, never a reason to fail an answer
        return {"hits": [], "note": f"evidence search failed: {e}"}


def _passage_text(h: Dict[str, Any]) -> str:
    return (f"{h['title']} — " if h.get("title") else "") + (h.get("text") or "")


def model_size_b(model: Optional[str]) -> Optional[float]:
    """Parameters in billions, read from the model's name (Bonsai-1.7B-Q1_0.gguf → 1.7); None if not named."""
    sizes = [float(n) / (1000 if u.lower() == "m" else 1) for n, u in _SIZE.findall(model or "")]
    return max(sizes) if sizes else None


def compact_for(model: Optional[str]) -> bool:
    want = (os.environ.get("DRAIML_COMPACT") or "auto").strip().lower()
    if want in ("1", "true", "yes", "on"):
        return True
    if want in ("0", "false", "no", "off"):
        return False
    size = model_size_b(model)
    return size is not None and size <= SMALL_MODEL_B


# ---- Socratic: what the person has not said yet -------------------------------------------------------------
def _words(category: str) -> List[str]:
    from .ported.medical_patterns import MedicalPatterns
    return [w for ws in MedicalPatterns.SYMPTOM_PATTERNS[category].values() for w in ws]


_ONSET = re.compile(r"\b(\d+|a|an|one|two|few|several)\s*(minute|hour|day|week|month|year)s?\b|\bsince\b|\bago\b|"
                    r"\b(yesterday|today|tonight|this (morning|evening|week)|last (night|week|month))\b", re.I)
_SCALE = re.compile(r"\b\d{1,2}\s*(/|out of)\s*10\b", re.I)
_WHO = re.compile(r"\b\d{1,3}[- ]?(years?[- ]old|yo|y/o|months?[- ]old)\b|\bage[ds]?\b|\bmy (son|daughter|baby|child|"
                  r"kid|mother|mum|mom|father|dad|wife|husband|partner|grand\w+)\b|\b(pregnan\w+|elderly|infant|toddler)\b",
                  re.I)

SOCRATIC = [
    ("onset", lambda t: _ONSET.search(t) or any(w in t for w in _words("temporal")),
     "When did this start, and is it getting better, worse, or staying the same?"),
    ("severity", lambda t: _SCALE.search(t) or any(w in t for w in _words("severity")),
     "How bad is it from 0 to 10, and does it stop you doing your normal day?"),
    ("who", lambda t: _WHO.search(t),
     "Who is this for: their age, any long-term conditions, and any medicines they take regularly?"),
]
_HAS_QUESTIONS = re.compile(r"(questions?|a question) for you", re.I)


def socratic_questions(said: str, asked: List[str]) -> List[str]:
    """drAIML asks before it concludes: the facets the person has not given yet, never one already asked."""
    t = said.lower()
    return [q for key, given, q in SOCRATIC if key not in asked and not given(t)][:3]


# ---- Hippocratic: drAIML's own review of the answer ---------------------------------------------------------
_reasoner = None


def review(answer: str, question: str) -> Dict[str, Any]:
    """drAIML 2.0's validate(): v1's principle checks on the answer. Emergency handling is triage's job, so v1's
    keyword short-circuit (it fires on any answer that mentions "emergency") is bypassed, as drAIML 2.0 does."""
    global _reasoner
    from .ported.hippocratic import HippocraticReasoning
    if _reasoner is None:
        _reasoner = HippocraticReasoning()
    ctx = _reasoner._prepare_validation_context(answer, {"question": question}, None, None)
    result = _reasoner._perform_validation_checks(ctx, "comprehensive")
    result["risk"] = ctx["risk_assessment"]
    return result


# drAIML 2.0's own prompt (prompt_v2.txt) sets these rules; sAGI checks them in the answer, because the v1 principle
# scores above almost never fall below their bar (every rule scores 1.0 unless keyword risk is "high").
RULES = [
    ("a single diagnosis stated as certain (the prompt asks for a differential, not a single diagnosis)",
     re.compile(r"\byou (definitely|certainly|clearly|obviously) (have|are suffering from)\b|\bthis is (definitely|certainly)\b", re.I)),
    ("it discourages seeing a clinician (first, do no harm)",
     re.compile(r"\bno need to (see|visit|consult|call) (a |your )?(doctor|clinician|gp|physician|hospital)|"
                r"\b(don'?t|do not) (need to )?(see|visit|go to) (a |the |your )?(doctor|clinician|gp|hospital|er\b)", re.I)),
    ("it changes or stops a medicine (prescription changes go to the patient's clinician)",
     re.compile(r"\b(stop|quit|double|increase|decrease|reduce) (taking |your )+\w+|\bstop your (medication|medicine|pills)\b", re.I)),
    ("a dose that is not a usual over-the-counter range (check it against the label or a pharmacist)",
     re.compile(r"\b\d{4,}\s*(mg|milligrams?)\b|\bevery (\d+ )?(minute|hour)\b(?! or two)", re.I)),
]
_EMERGENCY_WORDS = re.compile(r"\b(emergency|911|112|999|000|ambulance|call)\b", re.I)
# home care, or urgency made conditional, in answer to a possible emergency (the prompt: emergency first)
_HOME_CARE = re.compile(r"\b(rest|stay hydrated|drink (some )?water|cold compress\w*|ice pack|wait and see|"
                        r"sleep it off|monitor (it|your symptoms))\b|\bif (the )?(pain|it|symptoms?) (is|are|gets?|becomes?|"
                        r"lasts?|persists?)\b[^.]{0,80}\b(call|emergency|hospital)", re.I)


def rule_flags(answer: str, emergency: bool) -> List[str]:
    flags = [why for why, rx in RULES if rx.search(answer or "")]
    if emergency and not _EMERGENCY_WORDS.search(answer or ""):
        flags.append("the person's message matched emergency red flags, but the answer does not send them to "
                     "emergency care (the banner above does)")
    if emergency and _HOME_CARE.search(answer or ""):
        flags.append("home care, or emergency care made conditional, for a possible emergency: the banner above "
                     "stands; call emergency services now")
    return flags


def review_line(rv: Dict[str, Any], flags: Optional[List[str]] = None) -> str:
    """One line under the answer. It flags; it never says an answer is safe, only that no check fired."""
    flags = list(flags or [])
    if rv.get("error"):
        flags.append(f"drAIML's principle review could not run ({rv['error']})")
    else:
        risk = (rv.get("risk") or {}).get("level", "unknown")
        weak = [r["principle"].replace("_", " ") for r in rv.get("principle_results", []) if not r.get("passed")]
        if not rv.get("is_valid"):
            flags.append(f"drAIML's principle review: risk {risk}, score {rv.get('overall_score', 0):.2f}"
                         + (f", below the bar on {', '.join(weak)}" if weak else ""))
    if flags:
        return "🟠 **Hippocratic review flags this answer:**\n" + "\n".join(f"- {f}" for f in flags)
    return ("⚪ *Hippocratic review: no check fired (drAIML's principle checks and its prompt's rules, by pattern; "
            "this is not a clinical review)*")


def before(text: str, session: Optional[Dict[str, Any]] = None, model: Optional[str] = None) -> Dict[str, Any]:
    """Run before the model. Returns the system text (an addendum, or with `replace_system` the whole prompt for a
    small model), an optional banner, and the triage. `session` is this consultation's memory (in memory only)."""
    session = session if session is not None else {}
    mode = MODES.get((os.environ.get("DRAIML_MODE") or "general").strip().lower(), MODES["general"])
    audience = (os.environ.get("DRAIML_AUDIENCE") or "patient").strip().lower()
    if audience not in AUDIENCES:
        audience = "patient"
    t = triage(text)
    patient = _patient(session)
    premises: List[str] = session.setdefault("premises", [])
    compact = compact_for(model)
    out: Dict[str, Any] = {"triage": t, "question": text, "compact": compact, "model": model,
                           "patient": patient.label if patient else None,
                           "said": " ".join(premises + [text])}
    if t["emergency"]:
        out["banner"] = banner(t["categories"])
    ev = evidence_for(text, session, mode, 2 if compact else 6, emergency=t["emergency"])
    hits = ev["hits"][:2] if compact else ev["hits"]
    out["evidence"] = [{"n": i, "source": h.get("source"), "ref": h.get("ref"), "url": h.get("url"),
                        "legs": sorted((h.get("ranks") or {}).keys())} for i, h in enumerate(hits, 1)]
    out["evidence_note"] = ev["note"]
    if compact:                                  # drAIML 2.0's _prepare_compact: short prompt, last exchange only
        sys = COMPACT_PROMPT.format(role=mode["role"], parts=mode["parts"]) + f" The reader is a {audience}."
        if t["emergency"]:
            sys += " FIRST tell them to call emergency services now, then give brief first aid while they wait."
        earlier = [p for p in premises if _related(p, text)]
        if earlier:                              # a 1.7B model mixes an unrelated earlier topic into the answer
            sys += f" Earlier the person said: {earlier[-1][:300]}"
        if hits:                                 # drAIML 2.0: at most 2 notes of 300 characters
            sys += "\n" + COMPACT_NOTES + "\n" + "\n".join(f"[{i}] {_passage_text(h)[:300]}"
                                                         for i, h in enumerate(hits, 1))
        out.update(system=sys, replace_system=True)
    else:
        parts = [mode["brief"]] if mode["brief"] else []
        parts.append(AUDIENCES[audience])
        if hits:                                 # drAIML 2.0's evidence_block (cap 900 characters a passage)
            parts.append("\n".join([EVIDENCE_HEAD] + [f"[{i}] ({h.get('source')}) {_passage_text(h)[:900]}"
                                                     for i, h in enumerate(hits, 1)]))
        else:
            parts.append("No EVIDENCE passages are provided in this consultation: answer from general medical "
                         "knowledge, marked as such, and never invent studies, statistics or guidelines.")
        if premises:
            parts.append("What the person has told you earlier in this consultation (do not ask again what is "
                         "answered here):\n" + "\n".join(f"- {p[:500]}" for p in premises[-5:]))
        if t["emergency"]:
            parts.append("TRIAGE ALERT: the patient's message matched emergency red flags "
                         f"({', '.join(t['categories'])}). Begin your answer by telling them to contact emergency "
                         "services now, then give brief first-aid guidance while they wait. Keep it short.")
        out["system"] = "\n\n".join(parts)
    if t["emergency"]:                           # an emergency is answered now, not carried into later questions
        premises.clear()
    elif not premises or premises[-1] != text:   # a regenerate does not repeat a premise
        premises.append(text)
        del premises[:-MAX_PREMISES]
    return out


LOOPBACK = {"127.0.0.1", "localhost", "::1", "[::1]"}


def _patient(session: Dict[str, Any]):
    """The .patient this consultation is held for (DRAIML_PATIENT), opened once per session. Its .history becomes the
    premises and the questions already asked, so drAIML remembers the patient across sessions. None: memory only."""
    label = (os.environ.get("DRAIML_PATIENT") or "").strip()
    if not label:
        return None
    host = (os.environ.get("SAGI_HOST") or "127.0.0.1").strip().lower()
    if host not in LOOPBACK:                     # one shared Mind serves every visitor: one patient record for all
        session["patient_refused"] = (f"DRAIML_PATIENT is for one person on this machine; sAGI listens on {host}, "
                                      "so this consultation is held in memory only")
        return None
    mem = session.get("patient_memory")
    if mem is None or mem.label != label:
        from kernel.conversation_memory import ConversationMemory, MemoryRefused
        try:
            mem = ConversationMemory("patient", label)
        except MemoryRefused as e:
            session["patient_refused"] = f"{e}; this consultation is held in memory only"
            return None
        session["patient_memory"] = mem
        session["premises"] = mem.said()
        session["asked"] = mem.asked()
    return mem


def _related(earlier: str, text: str) -> bool:
    """For the compact prompt: carry an earlier statement only into a reply to drAIML's questions (when it started,
    how bad, who) or a message that shares a meaningful word with it."""
    from . import ragesearch_terms as terms
    if any(given(text.lower()) for _, given, _ in SOCRATIC):
        return True
    return bool(set(terms(earlier)) & set(terms(text)))


def after(answer: str, pre: Dict[str, Any], session: Optional[Dict[str, Any]] = None) -> str:
    """Run after the model: the Socratic questions (when needed), the Hippocratic review, the disclaimer."""
    session = session if session is not None else {}
    tail = []
    if pre.get("evidence"):
        tail.append("**Evidence searched** (RAGE over the health corpus: words, meaning and any other leg, joined "
                    "by rank; [n] as cited above):\n"
                    + "\n".join(f"- [{e['n']}] {e['source']} · {e['ref']}" + (f" · {e['url']}" if e.get("url") else "")
                                 + (f" · {'+'.join(LEG_NAMES.get(l, l) for l in e['legs'])}" if e.get("legs") else "")
                                 for e in pre["evidence"]))
    elif pre.get("evidence_note") and session.get("evidence_note_shown") != pre["evidence_note"]:
        session["evidence_note_shown"] = pre["evidence_note"]      # said once per consultation, not every turn
        tail.append(f"*No evidence passages: {pre['evidence_note']}.*")
    asked: List[str] = session.setdefault("asked", [])
    new_asked: List[str] = []
    if not pre.get("triage", {}).get("emergency") and not _HAS_QUESTIONS.search(answer or ""):
        qs = socratic_questions(pre.get("said", ""), asked)
        if qs:
            new_asked = [k for k, _, q in SOCRATIC if q in qs]
            asked.extend(new_asked)
            tail.append("**Questions for you** (drAIML asks before it concludes)\n" + "\n".join(f"- {q}" for q in qs))
    try:
        rv = review(answer or "", pre.get("question", ""))
    except Exception as e:                       # say so; never hide that the review did not run
        rv = {"error": str(e)}
    flags = rule_flags(answer, bool(pre.get("triage", {}).get("emergency")))
    session["last_review"] = {**rv, "flags": flags}
    tail.append(review_line(rv, flags))
    if session.get("patient_refused") and not session.get("patient_refused_shown"):
        session["patient_refused_shown"] = True             # said once per consultation
        tail.append(f"*Not kept: {session['patient_refused']}.*")
    mem = session.get("patient_memory")
    if mem is not None and pre.get("patient") == mem.label:     # the turn, kept in the .patient's .memory
        try:
            mem.record({"persona": "draiml", "said": pre.get("question", ""), "answer": answer or "",
                        "asked": new_asked, "emergency": bool(pre.get("triage", {}).get("emergency")),
                        "triage": pre.get("triage", {}).get("categories", []), "flags": flags,
                        "model": pre.get("model"), "compact": pre.get("compact"),
                        "evidence": [e["ref"] for e in pre.get("evidence") or []]})
        except Exception as e:                   # say so; never pretend the turn was kept
            tail.append(f"*This turn was not kept in {mem.label}'s memory: {e}*")
    return "\n\n" + "\n\n".join(tail) + DISCLAIMER
