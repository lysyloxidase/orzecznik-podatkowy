"""Środowisko lokalne i ustawienia zapisywane poza repozytorium."""

import os
import platform
import re
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import tomllib

import psutil
from platformdirs import user_data_path

NSA = "https://baza-orzeczenia.nsa.gov.pl/"
MODEL = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*(?:/[a-zA-Z0-9][a-zA-Z0-9_.-]*)?(?::[a-zA-Z0-9][a-zA-Z0-9_.-]*)?")


def teraz():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def katalog_danych():
    sciezka = Path(os.environ.get("ORZECZNIK_DANE") or user_data_path("OrzecznikPodatkowy")).expanduser().resolve()
    for katalog in (sciezka, *sciezka.parents):
        if (katalog / ".git").exists():
            raise ValueError("Katalog danych musi znajdować się poza repozytorium Git.")
    sciezka.mkdir(parents=True, exist_ok=True, mode=0o700)
    return sciezka


def zasoby(katalog=None):
    pamiec = round(psutil.virtual_memory().total / 1024**3, 1)
    system = platform.system()
    arch = platform.machine()
    gpu = "Nie wykryto dedykowanego GPU"
    if system == "Darwin" and arch == "arm64":
        gpu = "Apple Silicon (Metal, pamięć współdzielona)"
    elif program := shutil.which("nvidia-smi"):
        try:
            dane = subprocess.check_output(
                [program, "--query-gpu=name,memory.total", "--format=csv,noheader"],
                text=True, timeout=3, encoding="utf-8", errors="replace",
            ).strip()
            gpu = dane or gpu
        except (OSError, subprocess.SubprocessError):
            pass
    return {"system": system, "architektura": arch, "ram_gib": pamiec, "gpu": gpu,
            "watki": os.cpu_count(), "wolne_gib": round(shutil.disk_usage(katalog or katalog_danych()).free / 1024**3, 1),
            "zalecany_model": "qwen3:1.7b" if pamiec >= 8 else "qwen3:0.6b",
            "zalecany_kontekst": 8192 if pamiec >= 12 else 4096}


@dataclass(frozen=True)
class Ustawienia:
    model: str
    embeddingi: str = "bge-m3"
    weryfikator: str = ""
    reranker: str = ""
    kontekst: int = 8192
    port_ollama: int = 11435
    temperatura: float = 0.1
    limit_pobrania_gib: float = 100.0
    historia: bool = False
    synteza_ai: bool = False

    def __post_init__(self):
        for nazwa in (self.model, self.embeddingi, self.weryfikator, self.reranker):
            if nazwa and (not isinstance(nazwa, str) or not MODEL.fullmatch(nazwa) or "cloud" in nazwa.lower()):
                raise ValueError("Wpisz nazwę zainstalowanego modelu lokalnego Ollama.")
        if not (4096 <= self.kontekst <= 32768 and 1024 <= self.port_ollama <= 65535
                and 0 <= self.temperatura <= 1 and 0.01 <= self.limit_pobrania_gib <= 100):
            raise ValueError("Parametry konfiguracji poza obsługiwanym zakresem.")


def wczytaj(katalog):
    pamiec = psutil.virtual_memory().total / 1024**3
    domyslne = {"model": "qwen3:1.7b" if pamiec >= 8 else "qwen3:0.6b",
                "kontekst": 8192 if pamiec >= 12 else 4096}
    plik = katalog / "konfiguracja.toml"
    if plik.exists():
        with plik.open("rb") as strumien:
            domyslne.update(tomllib.load(strumien))
    return Ustawienia(**domyslne)
