#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if command -v uv >/dev/null 2>&1; then
  uv venv --allow-existing --python 3.12 .venv
  uv pip install --python .venv/bin/python -c zaleznosci.txt -e .
else
  PYTHON=""
  for kandydat in python3.12 python3.13 python3.14 python3; do
    if command -v "$kandydat" >/dev/null 2>&1 && "$kandydat" -c 'import sys; sys.exit(not (3,12) <= sys.version_info[:2] < (3,15))'; then
      PYTHON="$kandydat"
      break
    fi
  done
  if [[ -z "$PYTHON" ]]; then
    printf '%s\n' 'Zainstaluj Python 3.12–3.14 lub uv i ponów instalację.' >&2
    exit 1
  fi
  "$PYTHON" -m venv .venv
  .venv/bin/python -m pip install -c zaleznosci.txt -e .
fi
.venv/bin/orzecznik sprawdz
if ! command -v ollama >/dev/null 2>&1; then
  printf '%s\n' 'Ollama jest opcjonalna. Pobierz ją z https://ollama.com/download, aby włączyć AI.'
fi
