"""Pure-function checks: version rollover, sandbox containment, invariant, governor."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from bump_version import bump  # noqa: E402


@pytest.mark.parametrize("a,b", [("0.0.3", "0.0.4"), ("0.0.9", "0.1.0"), ("0.9.9", "1.0.0"),
                                 ("1.9.9", "2.0.0"), ("9.9.9", "10.0.0")])
def test_rollover(a, b):
    assert bump(a) == b


@pytest.mark.parametrize("bad", ["0.10.0", "0.0.10", "1.2", "a.b.c"])
def test_rollover_rejects(bad):
    with pytest.raises(ValueError):
        bump(bad)


def test_sandbox_contains_to_body(tmp_path):
    from kernel.sandbox import SandboxViolation, resolve_body_target
    assert resolve_body_target("ui.py").name == "ui.py"
    for bad in ("../kernel/runtime.py", "/etc/passwd", "../run.py", "prompts/system.md"):
        with pytest.raises(SandboxViolation):
            resolve_body_target(bad)
    link = ROOT / "body" / "_escape_test.py"
    try:
        os.symlink(ROOT / "kernel" / "runtime.py", link)
        with pytest.raises(SandboxViolation):
            resolve_body_target("_escape_test.py")
    finally:
        link.unlink(missing_ok=True)


def test_invariant_contracts(tmp_path):
    from kernel import invariant
    ok_ui = tmp_path / "ui.py"
    ok_ui.write_text("def render(ctx):\n    return None\n")
    assert invariant.check("ui.py", ok_ui)[0]
    bad_ui = tmp_path / "ui2.py"
    bad_ui.write_text("def draw():\n    pass\n")
    assert not invariant.check("ui.py", bad_ui)[0]
    bad_theme = tmp_path / "theme.py"
    bad_theme.write_text("X = 1\n")
    assert not invariant.check("theme.py", bad_theme)[0]


def test_governor_flags_new_capabilities():
    pytest.importorskip("nicegui")
    from kernel.governor import Governor
    g = Governor()
    assert g.classify_change("x = 1\n", "x = 2\n") == "auto"
    assert g.classify_change("x = 1\n", "import subprocess\n") == "approval"
    assert g.classify_change("import subprocess\n", "import subprocess\nx=1\n") == "auto"
