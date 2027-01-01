"""Punkt wejścia pakietu Windows uruchamianego dwuklikiem."""

import os
from pathlib import Path
import sys

from platformdirs import user_data_path

if getattr(sys, "frozen", False) and sys.stdout is None:
    katalog = Path(user_data_path("OrzecznikPodatkowy"))
    katalog.mkdir(parents=True, exist_ok=True)
    dziennik = (katalog / "uruchomienie.log").open("a", encoding="utf-8")
    sys.stdout = dziennik
    sys.stderr = dziennik

if len(sys.argv) == 1:
    sys.argv.extend(("uruchom", "--otworz"))

from orzecznik.cli import main

main()
