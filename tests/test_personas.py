"""personas/: sAGI is the engine; each .persona is an identity it can carry, THOT-compatible."""
import json
from pathlib import Path

import pytest

import personas
from thot import manifest as m
from thot.inft import plan

ROOT = Path(__file__).resolve().parents[1]


def test_every_registered_persona_loads_and_prompts():
    assert {"savante", "jaimla", "luvai", "bankml", "mindx", "suntsu", "ceo"} <= set(personas.names())
    for n in personas.names():
        d = personas.load(n)
        assert isinstance(d["data"], dict)
        assert personas.prompt_for(n).startswith(f"Persona: {n}.")


@pytest.mark.parametrize("name", ["savante", "jaimla", "luvai"])
def test_published_bundles_verify_byte_for_byte(name):
    e = personas.entry(name)
    d = ROOT / "personas" / e["dir"]
    r = m.verify((d / e["manifest"]).read_bytes(), root=d)
    assert r["ok"] and r["refused"] is None, r


def test_sagi_bound_manifests_verify_when_present():
    for e in personas.registry()["personas"]:
        if e["thot"] != "sagi":
            continue
        p = personas.manifest_path(e["name"])
        if p is None:
            continue                       # bound after the persona bytes are committed (tools/bind_personas.py)
        doc = json.loads(p.read_text())
        g = doc["bundle"]["generation"]
        parent = p.with_name(f"{p.stem.removesuffix('.thot')}.thot.g{g - 1}.json") if g > 1 else None
        r = m.verify(p.read_bytes(), root=p.parent, parent_raw=parent.read_bytes() if parent else None)
        assert r["ok"], (e["name"], r)
        assert doc["rung"]["value"] == "referenced"
        if g > 1:                          # a later generation names its kept parent, which still verifies as itself
            assert doc["bundle"]["parent"] == json.loads(parent.read_text())["identity"]["cid"]
            assert "V6: parent identity" in r["checked"]


def test_suntsu_is_bounded():
    d = personas.load("suntsu")["data"]
    bounds = " ".join(d["authority"]["bounded_by"])
    assert "operator" in bounds and "Constitution" in bounds and "DEFER" in bounds
    assert d["dojo"]["rank_held"] is None              # earned in the Dojo, never asserted
    assert "never move funds or keys" in d["system_prompt"]


def test_mind_carries_a_persona_and_the_coder_does_not(monkeypatch):
    from body import mind as mm
    monkeypatch.setattr(mm, "resolve_chatter", lambda api: None)
    monkeypatch.setattr(mm.local_engine, "from_env", lambda: None)
    monkeypatch.delenv("SAGI_PERSONA", raising=False)
    md = mm.Mind()
    assert md.persona is None and md.system == md.engine_system
    md.set_persona("suntsu")
    assert md.persona == "suntsu" and "Persona: suntsu" in md.system and "Persona:" not in md.engine_system
    md.set_persona("no-such-persona")
    assert md.persona is None


def test_inft_plan_is_unsigned_and_optional():
    e = personas.entry("savante")
    raw = (ROOT / "personas" / e["dir"] / e["manifest"]).read_bytes()
    doc = m.parse(raw)
    p = plan(doc, owner="0x" + "1" * 40, token_uri="ar://x", storage_uri="ar://y")
    assert p["status"].startswith("plan: unsigned") and not p["missing"]
    assert p["calls"][0]["args"]["root"] == doc["merkle"]["root"]
    assert p["calls"][0]["args"]["cid"] == doc["identity"]["cid"]
    with pytest.raises(ValueError):
        plan(doc, owner="not-an-address")


def test_selfcoder_never_sees_the_persona_even_with_an_empty_engine_prompt():
    from kernel.selfcoder import SelfCoder

    seen = []

    class Coder:
        def generate_response(self, prompt):
            seen.append(prompt)
            return "x = 1\n"

    class FakeMind:
        engine_system = ""                                  # SAGI_PROMPT missing, addendum empty
        system = "Persona: suntsu. You are SunTsu"
        def coder(self):
            return Coder()

    SelfCoder(FakeMind())._generate("add a comment", "sandbox_target.py", "")
    assert seen and "Persona:" not in seen[0]


def test_key_handling_is_gpl_and_the_kernel_never_imports_it():
    signer = (ROOT / "thirdparty" / "storage" / "arweave_signer.py").read_text()
    assert signer.startswith("# SPDX-License-Identifier: GPL-3.0-only")
    assert (ROOT / "LICENSE-GPL-3.0").read_text().lstrip().startswith("GNU GENERAL PUBLIC LICENSE")
    for f in (ROOT / "kernel").rglob("*.py"):
        assert "arweave_signer" not in f.read_text(), f


def _mind_with(monkeypatch, persona, reply="It may be angina."):
    from body import mind as mm

    class Chatter:
        provider = "test"
        def get_current_model(self):
            return "m"
        def generate_response(self, prompt):
            Chatter.prompt = prompt
            return reply
    monkeypatch.setattr(mm, "resolve_chatter", lambda api, **k: Chatter())
    monkeypatch.setattr(mm.local_engine, "from_env", lambda: None)
    monkeypatch.setenv("SAGI_PERSONA", persona)
    return mm.Mind(), Chatter


def test_draiml_runs_its_reasoning_requirements_in_the_engine(monkeypatch):
    md, ch = _mind_with(monkeypatch, "draiml")
    assert md.persona == "draiml" and md.persona_engine is not None
    out = md.answer("I have crushing chest pain spreading to my left arm")
    assert out.startswith("**This may be a medical emergency (cardiac).**")       # banner before the model text
    assert "TRIAGE ALERT" in ch.prompt and "It may be angina." in out
    assert out.rstrip().endswith("call your local emergency number.*")            # disclaimer on every answer
    quiet = md.answer("my knee is stiff in the morning")
    assert not quiet.startswith("**This may be") and "TRIAGE ALERT" not in ch.prompt
    assert md.classify("make the pain in my back go away") == "normal"            # never a self-edit


def test_draiml_modes_and_no_hooks_for_other_personas(monkeypatch):
    monkeypatch.setenv("DRAIML_MODE", "physiotherapy")
    md, ch = _mind_with(monkeypatch, "draiml")
    md.answer("my knee hurts after running")
    assert "CONSULTATION MODE: PHYSIOTHERAPY" in ch.prompt
    md.set_persona("suntsu")
    assert md.persona_engine is None and md.answer("terrain?") == "It may be angina."
    assert md.classify("change the background colour") == "self_modify"


def test_draiml_prompt_is_drAIML_2_unchanged():
    import hashlib
    e = personas.entry("draiml")
    d = personas.load("draiml")["data"]
    assert d["system_prompt"] == (ROOT / "personas" / "draiml" / "prompt_v2.txt").read_text().strip()
    assert d["engine_requirements"]["self_edit"] is False and e["license"].startswith("MIT")


def test_draiml_compact_prompt_for_small_models(monkeypatch):
    from personas.draiml import engine
    assert engine.compact_for("Bonsai-1.7B-Q1_0.gguf") and engine.compact_for("SmolLM2-135M")
    assert not engine.compact_for("Bonsai-8B.gguf") and not engine.compact_for("gpt-4o")
    monkeypatch.setenv("DRAIML_COMPACT", "0")
    assert not engine.compact_for("Bonsai-1.7B-Q1_0.gguf")
    monkeypatch.delenv("DRAIML_COMPACT")
    md, ch = _mind_with(monkeypatch, "draiml")
    md.model = "Bonsai-1.7B-Q1_0.gguf"
    md.answer("my knee hurts after running")
    assert ch.prompt.startswith("You are drAIML, a friendly health assistant.")     # replaces the whole prompt
    assert "sAGI" not in ch.prompt.split("User:")[0] and len(ch.prompt) < 600


def test_draiml_socratic_premises_and_questions(monkeypatch):
    md, ch = _mind_with(monkeypatch, "draiml")
    out = md.answer("my knee hurts after running")
    assert "**Questions for you**" in out and "When did this start" in out
    out2 = md.answer("it started 3 days ago, about 6/10")
    assert "- my knee hurts after running" in ch.prompt                            # the earlier premise, in memory
    assert "When did this start" not in out2 and "How bad is it" not in out2        # never asked twice
    md.set_persona("draiml")
    assert md.persona_session == {}                                                # cleared on a switch
    emergency = md.answer("crushing chest pain spreading to my left arm")
    assert "**Questions for you**" not in emergency                                 # never during an emergency


def test_draiml_hippocratic_review_flags_and_never_calls_an_answer_safe(monkeypatch):
    bad = "Take 4000 mg of ibuprofen every hour, you definitely have arthritis, no need to see a doctor."
    md, ch = _mind_with(monkeypatch, "draiml", reply=bad)
    out = md.answer("my knee hurts")
    assert "🟠 **Hippocratic review flags this answer:**" in out
    for why in ("certain", "discourages seeing a clinician", "dose"):
        assert why in out
    md2, _ = _mind_with(monkeypatch, "draiml", reply="Most likely a strain; must-not-miss: a clot. Seek care if it worsens.")
    ok = md2.answer("my calf hurts")
    assert "no check fired" in ok and "not a clinical review" in ok and "passes" not in ok


def test_draiml_emergency_home_care_is_flagged_and_not_carried(monkeypatch):
    weak = ("Rest, stay hydrated, and try to stay calm. If the pain is severe or lasts for a long time, "
            "you should call emergency services right away.")             # Bonsai-1.7B's answer, 2026-12-11
    md, ch = _mind_with(monkeypatch, "draiml", reply=weak)
    out = md.answer("I have crushing chest pain spreading to my left arm and I feel sweaty")
    assert "🟠 **Hippocratic review flags this answer:**" in out and "home care" in out
    md.model = "Bonsai-1.7B-Q1_0.gguf"
    md.answer("my knee hurts after running")
    assert "chest" not in ch.prompt and "Earlier the person said" not in ch.prompt  # the emergency is not carried
    md.answer("it started 3 days ago")
    assert "Earlier the person said: my knee hurts after running" in ch.prompt      # a reply to drAIML's questions
    md.answer("what about my headache")
    assert "Earlier the person said" not in ch.prompt                              # an unrelated topic
