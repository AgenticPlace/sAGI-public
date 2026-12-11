"""modules/nvidia detection and the default system prompt."""
import os
import stat

from modules.nvidia import detect


def _exe(path, text):
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def test_nvidia_reports_what_is_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))              # nothing on PATH
    monkeypatch.delenv("CUDA_TOOLKIT_PATH", raising=False)
    monkeypatch.delenv("CUDA_HOME", raising=False)
    monkeypatch.setattr(detect, "CUDA_CANDIDATES", [])
    s = detect.status()
    assert s["gpus"] == [] and s["tileiras"] is None and not s["cutile_ready"]
    assert any("tileiras" in m for m in s["missing"])
    assert s["cutile_rs"] and s["cutile_rs"].endswith("cutile-rs")   # vendored source present


def test_nvidia_finds_a_toolkit_and_tileiras(monkeypatch, tmp_path):
    tk = tmp_path / "cuda-13.3"
    (tk / "bin").mkdir(parents=True)
    _exe(tk / "bin" / "nvcc", "#!/bin/sh\necho 'Cuda compilation tools, release 13.3, V13.3.1'\n")
    _exe(tk / "bin" / "tileiras", "#!/bin/sh\n")
    monkeypatch.setenv("CUDA_TOOLKIT_PATH", str(tk))
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + "/usr/bin:/bin")
    s = detect.status()
    assert s["cuda_toolkit"] == str(tk) and s["cuda_version"] == "13.3"
    assert s["tileiras"] == str(tk / "bin" / "tileiras")


def test_default_prompt_is_sagi_prompt_plus_addendum(monkeypatch, tmp_path):
    from body import mind
    monkeypatch.delenv("SAGI_PROMPT", raising=False)
    text = mind._load_system()
    assert text.startswith("You are sAGI") and "Arweave" in text and "Filecoin" in text
    assert "<!--" not in text
    alt = tmp_path / "p.prompt"
    alt.write_text("custom prompt")
    monkeypatch.setenv("SAGI_PROMPT", str(alt))
    assert mind._load_system().startswith("custom prompt")
