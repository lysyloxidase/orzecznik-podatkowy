#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -x .venv/bin/orzecznik ]]; then
  printf '%s\n' 'Najpierw uruchom skrypty/instalacja.sh.' >&2
  exit 1
fi
exec .venv/bin/orzecznik uruchom "$@"
