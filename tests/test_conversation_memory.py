"""A conversation held as context through gitmind, .memory and .history: drAIML's .patient."""
import json
import os
import stat
import subprocess

import pytest

from kernel.conversation_memory import ConversationMemory, MemoryRefused


def test_memory_history_git_and_permissions(tmp_path):
    m = ConversationMemory("patient", "p-001", root=tmp_path)
    m.record({"said": "my knee hurts after running", "asked": ["onset"]})
    m.record({"said": "it started 3 days ago", "asked": []})
    assert m.said() == ["my knee hurts after running", "it started 3 days ago"] and m.asked() == ["onset"]
    assert m.history.read_text() == ConversationMemory.derive_history(m.lines(), "patient", "p-001")
    assert m.verify()["ok"] and m.verify()["turns"] == 2
    log = subprocess.run(["git", "-C", str(m.dir), "log", "--oneline"], capture_output=True, text=True).stdout
    assert len(log.splitlines()) == 2                                      # each turn is a commit
    assert stat.S_IMODE(os.stat(m.dir).st_mode) == 0o700
    assert stat.S_IMODE(os.stat(m.memory).st_mode) == 0o600
    assert (m.dir / ".gitmind" / "ledger.jsonl").exists()                   # gitmind's ledger of the record


def test_refuses_a_remote_a_bad_label_and_the_repo(tmp_path, monkeypatch):
    m = ConversationMemory("patient", "p-002", root=tmp_path)
    m.record({"said": "hello there friend"})
    subprocess.run(["git", "-C", str(m.dir), "remote", "add", "origin", "https://example.org/x.git"], check=True)
    with pytest.raises(MemoryRefused):
        m.record({"said": "second"})
    assert not m.verify()["ok"]
    for bad in ("", "../x", "John Smith", "a/b", "abc\n"):
        with pytest.raises(MemoryRefused):
            ConversationMemory("patient", bad, root=tmp_path)
    from kernel.paths import ROOT
    with pytest.raises(MemoryRefused):
        ConversationMemory("patient", "p-003", root=ROOT / "data")


def test_draiml_holds_a_patient_across_sessions(tmp_path, monkeypatch):
    from tests.test_personas import _mind_with
    monkeypatch.setenv("SAGI_MEMORY_DIR", str(tmp_path))
    monkeypatch.setenv("DRAIML_PATIENT", "p-010")
    md, ch = _mind_with(monkeypatch, "draiml")
    md.answer("my knee hurts after running")
    md2, ch2 = _mind_with(monkeypatch, "draiml")                            # a new session, a new Mind
    out = md2.answer("it is about 6/10 now")
    assert "- my knee hurts after running" in ch2.prompt                    # started from the patient's .history
    assert "When did this start" not in out                                 # asked last session: not again
    mem = ConversationMemory("patient", "p-010")
    assert mem.verify()["ok"] and [e["said"] for e in mem.lines()] == ["my knee hurts after running",
                                                                        "it is about 6/10 now"]
    line = mem.lines()[0]
    assert line["persona"] == "draiml" and "Hippocratic" not in json.dumps(line["flags"])


def test_without_a_patient_nothing_is_written(tmp_path, monkeypatch):
    from tests.test_personas import _mind_with
    monkeypatch.setenv("SAGI_MEMORY_DIR", str(tmp_path))
    monkeypatch.delenv("DRAIML_PATIENT", raising=False)
    md, _ = _mind_with(monkeypatch, "draiml")
    md.answer("my knee hurts after running")
    assert not any(tmp_path.iterdir())


def test_an_inherited_git_dir_cannot_take_the_turn(tmp_path, monkeypatch):
    other = tmp_path / "other"
    subprocess.run(["git", "init", "-q", str(other)], check=True)
    before = subprocess.run(["git", "-C", str(other), "count-objects"], capture_output=True, text=True).stdout
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(other))
    m = ConversationMemory("patient", "p-020", root=tmp_path / "mem")
    m.record({"said": "chest pain secret"})
    monkeypatch.delenv("GIT_DIR")
    monkeypatch.delenv("GIT_WORK_TREE")
    assert (m.dir / ".git").is_dir() and m.verify()["ok"]
    assert subprocess.run(["git", "-C", str(other), "count-objects"], capture_output=True,
                          text=True).stdout == before                      # nothing written into the other repo
    assert subprocess.run(["git", "-C", str(other), "rev-parse", "HEAD"], capture_output=True).returncode != 0


def test_a_failing_git_step_refuses(tmp_path):
    m = ConversationMemory("patient", "p-021", root=tmp_path)
    m.record({"said": "first turn here"})
    (m.dir / ".git" / "config").write_text("[core\nbroken")
    with pytest.raises(MemoryRefused):
        m.record({"said": "second turn here"})


def test_a_symlinked_memory_file_is_not_followed(tmp_path):
    m = ConversationMemory("patient", "p-022", root=tmp_path)
    m.record({"said": "first turn here"})
    target = tmp_path / "elsewhere"
    target.write_text("")
    m.memory.unlink()
    m.memory.symlink_to(target)
    with pytest.raises(OSError):
        m.record({"said": "second turn here"})
    assert target.read_text() == ""


def test_an_emergency_is_not_carried_into_the_next_session(tmp_path):
    m = ConversationMemory("patient", "p-023", root=tmp_path)
    m.record({"said": "crushing chest pain right now", "emergency": True})
    m.record({"said": "my knee hurts on the stairs"})
    assert ConversationMemory("patient", "p-023", root=tmp_path).said() == ["my knee hurts on the stairs"]


def test_draiml_keeps_no_patient_off_loopback_and_says_so(tmp_path, monkeypatch):
    from tests.test_personas import _mind_with
    monkeypatch.setenv("SAGI_MEMORY_DIR", str(tmp_path))
    monkeypatch.setenv("DRAIML_PATIENT", "p-030")
    monkeypatch.setenv("SAGI_HOST", "0.0.0.0")
    md, _ = _mind_with(monkeypatch, "draiml")
    out = md.answer("my knee hurts after running")
    assert "Not kept" in out and "0.0.0.0" in out
    assert not any(tmp_path.iterdir())
    monkeypatch.setenv("SAGI_HOST", "127.0.0.1")
    monkeypatch.setenv("DRAIML_PATIENT", "bad label")
    md, _ = _mind_with(monkeypatch, "draiml")
    assert "Not kept" in md.answer("my knee hurts after running")          # a refused label: said, not raised
