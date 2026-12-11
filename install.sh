#!/usr/bin/env bash
# sAGI installer — creates .venv, installs requirements, seeds .env, reports what sAGI can run on.
#   ./install.sh                      core runtime
#   ./install.sh --dev                also the test tools (pytest)
#   ./install.sh --storage            also the Arweave signer's dependency (cryptography)
#   ./install.sh --savante            also the Savante/Bonsai test-script extras
# Flags combine: ./install.sh --dev --storage
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' \
  || { echo "sAGI needs Python >= 3.10 (found $("$PY" --version 2>&1))"; exit 1; }
command -v git >/dev/null || { echo "git is required (gitmind and the self-edit loop use it)"; exit 1; }

[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/python -m pip install --upgrade pip -q
.venv/bin/python -m pip install -r requirements.txt
for flag in "$@"; do
  case "$flag" in
    --dev)     .venv/bin/python -m pip install -r requirements-dev.txt ;;
    --storage) .venv/bin/python -m pip install -r requirements-storage.txt ;;
    --savante) .venv/bin/python -m pip install -r requirements-savante.txt ;;
    *) echo "unknown option: $flag (use --dev, --storage, --savante)"; exit 2 ;;
  esac
done

[ -f .env ] || { cp .env.example .env; echo "created .env from .env.example — add keys if you use cloud providers"; }

if command -v ollama >/dev/null; then
  echo "ollama found: $(ollama --version 2>/dev/null | head -1)"
else
  echo "note: ollama not found — install it from https://ollama.com for local models, or set a cloud key in .env"
fi

.venv/bin/python -c "import nicegui, webmind, gitmind, kernel; print('sAGI', kernel.__version__, 'installed')"

# what sAGI can answer from on this machine (sAGIML: verified local models, served by bankML)
.venv/bin/python - <<'EOF'
import sagiml
try:
    m = sagiml.choose("chat")
    here = sagiml.find(m)
    print(f"local model for this machine: {m['id']} ({m['bytes'] / 1e9:.2f} GB) — "
          + ("already here" if here else f"fetch with: .venv/bin/python -m sagiml fetch {m['id']}"))
    print("bankml: " + (str(sagiml.bankml_bin()) if sagiml.bankml_bin() else
          "not built — see docs/install.md (path A) to answer from local models"))
except Exception as e:
    print(f"sAGIML: {e}")
EOF
echo "run:  .venv/bin/python run.py   →  http://localhost:8081   (guide: docs/install.md, USAGE.md)"
