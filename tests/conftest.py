import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest


@pytest.fixture(autouse=True)
def _no_machine_corpora(tmp_path, monkeypatch):
    """Tests never read the corpora ingested on this machine (~/.local/share/sagi/rage) or start an ingest."""
    monkeypatch.setenv("SAGI_RAGE_DIR", str(tmp_path / "rage-corpora"))
    monkeypatch.delenv("SAGI_RAGE_AUTO", raising=False)
    monkeypatch.delenv("RAGE_SOURCE_DIR", raising=False)
    try:
        import rage
        rage._open.clear()
        rage._auto.clear()
    except ImportError:
        pass
