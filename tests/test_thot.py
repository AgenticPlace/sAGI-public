"""thot/: sagi.thot_manifest/1 against cryptoAGI/sagi THOT_MANIFEST.md and its published vectors."""
import json
from pathlib import Path

import pytest

from thot import manifest as m
from thot.keccak import keccak256

ROOT = Path(__file__).resolve().parents[1]
FX = ROOT / "tests" / "fixtures" / "thot"
CANON = ROOT / "savante" / "page" / "canon"
VECTORS = {   # THOT_MANIFEST.md §5 table and §7 P table
    "savante@1fcca89": ("0x235da8e993dc8af2c077f50d698962446b872b17b1e5b033d5c5d976532b8880",
                        "0xdc1d80957cf831aee6638fd569e22cf0f6e5a1ec99ddde91cfecb5a15408fbe1",
                        "bafkreieerglzkjrkmwrxhmrk53bf3tvhp3aut3qlatwpdtoutmspuxrh4i"),
    "jaimla@8b57ccf": ("0x7f5bcc69dc9d50854189762dba0a97b3a48090ee546a0423aa9722917740e086",
                       "0xd7cb5363324645b4f6d0df19902fe9cd15dcb1c36ae925ee5ff2278315f6a258",
                       "bafkreidczapw72pldcf5pxyoz2hhdleauto7ajvjgun7w2iiq7ccwwhvku"),
    "luvai@0c1eef7": ("0x2feb7ecfcffe91c035951298e5d977d880ec475edb87fff5f3038efc8d44f94c",
                      "0xf594d1b2ab3f98b20ca203227e71a437ac86d82f6c4d4942227ecf8ee018309b",
                      "bafkreiefvcfiw2rkrcjzblcj5ivrux7mtpsha4fqaulgvteycpr4zbwqtq"),
}


def raw(name):
    return (FX / f"{name}.json").read_bytes()


def test_keccak256_is_keccak_not_sha3():
    assert keccak256(b"").hex() == "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470"
    assert keccak256(b"abc").hex() == "4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12d6c45"


@pytest.mark.parametrize("name", list(VECTORS))
def test_spec_vectors(name):
    br, mr, cid = VECTORS[name]
    d = m.parse(raw(name))
    r = m.roots([(x["facet"], x["sha256"]) for x in d["facets"] if x["state"] == "present"])
    assert (r["bundle_root"], r["merkle_root"]) == (br, mr)
    m.check_algorithms(d, scope="identity")
    i = m.identity(d)
    assert i["cid"] == cid and all(i[k] == d["identity"][k] for k in ("thot", "cid", "name", "contentRoot"))


def test_verdicts_match_the_spec():
    assert "doctrine_root" in m.verify(raw("savante@1fcca89"))["refused"]     # §5: refused until re-bind
    for name in ("jaimla@8b57ccf", "luvai@0c1eef7", "savante-gen10@56fa4bd"):
        assert m.verify(raw(name))["ok"], name


def test_mirrored_canon_verifies_byte_for_byte():
    r = m.verify((CANON / "savante.thot.json").read_bytes(), root=CANON,
                 paths={"skill": CANON / "claude" / "skills" / "sagi" / "SKILL.md"},
                 parent_raw=raw("savante-gen7@e95a135"))
    assert r["ok"] and r["refused"] is None, r
    assert "V6: parent identity" in r["checked"]


def test_wrong_parent_is_refused():
    r = m.verify((CANON / "savante.thot.json").read_bytes(), parent_raw=raw("jaimla@8b57ccf"))
    assert r["refused"] and r["refused"].startswith("V6")


def test_tampering_is_found():
    d = json.loads(raw("luvai@0c1eef7"))
    d["license"] = "MIT "                                       # one byte inside the canonical form
    r = m.verify(json.dumps(d).encode())
    assert not r["ok"] and any("identity.cid" in x for x in r["findings"])


@pytest.mark.parametrize("mutate,why", [
    (lambda s: s.replace('"schema": "sagi.thot_manifest/1"', '"schema": "sagi.thot_manifest/2"', 1), "schema"),
    (lambda s: s.replace('"facet_digest": "sha256"', '"facet_digest": "blake3"', 1), "facet_digest"),
    (lambda s: s.replace('"facet_digest": "sha256"', '"facet_digest": "sha256", "x_new": "y"', 1), "unknown"),
    (lambda s: s.replace('"facet_digest": "sha256"', '"facet_digest": "sha256", "facet_digest": "sha256"', 1), "duplicate"),
])
def test_refusals_before_any_digest(mutate, why):
    s = raw("luvai@0c1eef7").decode()
    t = mutate(s)
    assert t != s
    r = m.verify(t.encode())
    assert r["refused"] and why in r["refused"]


def test_condition_g_is_a_key_prefix_inside_facets_and_custom_only():
    assert m._g_holds({"facets": [{"reference": {"git_blob_sha1": None}}]})
    assert m._g_holds({"custom": [{"source": {"git_blob_id": "x"}}]})
    assert m._g_holds({"facets": [{"renderings": [{}, {"git_blob_sha1": "x"}]}]})
    assert not m._g_holds({"facets": [{"reference": {"commit": "3f74"}, "note": "git_blob_sha1 x"}]})
    assert not m._g_holds({"absent": [{"git_blob_sha1": "x"}], "algorithms": {"git_blob": "x"}})


def _canon_facets():
    files = {"persona": "savante.persona", "agent": "sAGI.agent", "model": "sAGI.model",
             "prompt": "sAGI.prompt", "tool": "sAGI.tool", "voaice": "sAGI.voaice", "faice": "sAGI.faice"}
    return [m.facet_entry(k, v, (CANON / v).read_bytes()) for k, v in files.items()]


def test_bind_round_trip_is_deterministic_and_verifies(tmp_path):
    kw = dict(bundle={"id": "t", "officer": "T", "generation": 1, "parent": None, "parent_reason": "genesis"},
              facets=_canon_facets(), absent=[{"facet": "skill", "state": "absent", "reason": "test"}],
              locator="github.com/AgenticPlace/sAGI@" + "a" * 40, locator_holds=["persona", "agent"])
    a, b = m.dumps(m.bind(**kw)), m.dumps(m.bind(**kw))
    assert a == b                                               # no clock, no salt
    r = m.verify(a, root=CANON)
    assert r["ok"], r["findings"]
    d = json.loads(a)
    assert d["rung"]["value"] == "referenced" and d["bundle_root"]["order"][0] == "persona"
    assert d["rung"]["evidence"]["locator_holds"] == ["persona", "agent"]


def test_bind_refuses_without_persona():
    with pytest.raises(ValueError, match="persona"):
        m.bind(bundle={"id": "t", "generation": 1, "parent": None, "parent_reason": "g"},
               facets=_canon_facets()[1:], absent=[], locator="h/o/r@" + "b" * 40, locator_holds=[])


def test_rung_is_derived_from_evidence():
    assert m.rung_of({"locator": "x"}) == "referenced"
    assert m.rung_of({"commitTx": "0x1"}) == "committed"
    assert m.rung_of({"commitTx": "0x1", "dataTx": "ar1"}) == "stored"
    assert m.rung_of({"dataTx": "ar1", "attestation": {"by": "x"}}) == "attested"


# ── Savante's v0.0.8 conditions ─────────────────────────────────────────────
def _luvai():
    return json.loads(raw("luvai@0c1eef7"))


def test_at_locator_must_match_locator_holds():
    d = _luvai()
    held = d["rung"]["evidence"]["locator_holds"]
    x = next(f for f in d["facets"] if "at_locator" in f)
    x["at_locator"] = x["facet"] not in held
    r = m.verify(json.dumps(d).encode())
    assert any("at_locator" in f for f in r["findings"])


def test_extra_merkle_key_is_a_finding():
    d = _luvai()
    d["merkle"]["extra"] = 1
    assert any("unexpected keys in merkle" in f for f in m.verify(json.dumps(d).encode())["findings"])


@pytest.mark.parametrize("breakage", [
    lambda d: d.__setitem__("facets", d["facets"] + ["not an object"]),
    lambda d: d["facets"][0].pop("facet"),
    lambda d: d["rung"]["evidence"].__setitem__("locator_holds", [{"x": 1}]),
    lambda d: d.__setitem__("merkle", []),
])
def test_malformed_manifests_are_refused_not_crashed(breakage):
    d = _luvai()
    breakage(d)
    r = m.verify(json.dumps(d).encode())
    assert r["refused"] and r["refused"].startswith("malformed")


def test_v6_reports_unverified_parent_keys_and_types_generation():
    mirror = (CANON / "savante.thot.json").read_bytes()
    r = m.verify(mirror, parent_raw=raw("savante-gen7@e95a135"))
    assert any(n.startswith("V6: parent algorithms.facet_digest") for n in r["not_verified"])
    p = json.loads(raw("savante-gen7@e95a135"))
    p["bundle"]["generation"] = True                        # a boolean is never the integer 7
    assert m.verify(mirror, parent_raw=json.dumps(p).encode())["refused"]


def test_bind_declares_git_blob_when_condition_g_holds():
    fac = _canon_facets()
    fac[-1] = {**fac[-1], "reference": {"git_blob_sha1": "0" * 40}}
    doc = m.bind(bundle={"id": "t", "officer": "T", "generation": 1, "parent": None, "parent_reason": "g"},
                 facets=fac, absent=[], locator="h/o/r@" + "c" * 40, locator_holds=["persona"])
    assert doc["algorithms"]["git_blob"] == m.GIT_BLOB
    assert m.verify(m.dumps(doc))["ok"]
