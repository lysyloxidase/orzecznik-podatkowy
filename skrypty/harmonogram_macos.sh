#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="$(pwd)/.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  printf '%s\n' 'Najpierw uruchom skrypty/instalacja.sh.' >&2
  exit 1
fi
PLIK="$HOME/Library/LaunchAgents/pl.orzecznik.synchronizacja.plist"
mkdir -p "$(dirname "$PLIK")"
"$PYTHON" - "$PLIK" "$(pwd)/skrypty/synchronizacja_nsa.sh" <<'PY'
import os
import plistlib
import sys
from pathlib import Path

from orzecznik.ustawienia import katalog_danych

katalog = str(katalog_danych())
dane = dict(Label="pl.orzecznik.synchronizacja", ProgramArguments=["/bin/bash", sys.argv[2]],
            StartCalendarInterval={"Weekday": 4, "Hour": 9, "Minute": 0},
            EnvironmentVariables={"ORZECZNIK_DANE": katalog},
            StandardOutPath=str(Path(katalog) / "synchronizacja.log"),
            StandardErrorPath=str(Path(katalog) / "synchronizacja-bledy.log"))
with open(sys.argv[1], "wb") as wyjscie:
    plistlib.dump(dane, wyjscie)
PY
launchctl bootout "gui/$(id -u)" "$PLIK" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIK"
