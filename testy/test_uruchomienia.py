"""Próba startu pakietu po zwykłym poleceniu używanym przez oba skrypty."""

import os
import json
import socket
import subprocess
import sys
import time

import httpx


def test_diagnostyka_zachowuje_polskie_znaki_w_ci(tmp_path):
    wynik = subprocess.check_output(
        [sys.executable, "-m", "orzecznik.cli", "sprawdz"],
        env={**os.environ, "ORZECZNIK_DANE": str(tmp_path), "PYTHONIOENCODING": "cp1252:strict"},
        timeout=20,
    )
    assert json.loads(wynik)["cbosa"] == "prawidłowa"


def test_lokalny_czat_startuje_z_pustym_katalogiem(tmp_path):
    with socket.socket() as gniazdo:
        gniazdo.bind(("127.0.0.1", 0))
        port = gniazdo.getsockname()[1]
    proces = subprocess.Popen(
        [sys.executable, "-m", "orzecznik.cli", "uruchom", "--port", str(port)],
        env={**os.environ, "ORZECZNIK_DANE": str(tmp_path)},
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    try:
        adres = f"http://127.0.0.1:{port}"
        with httpx.Client(base_url=adres, timeout=1, trust_env=False) as klient:
            for _ in range(60):
                if proces.poll() is not None:
                    raise AssertionError(proces.stderr.read().decode("utf-8", "replace"))
                try:
                    strona = klient.get("/").raise_for_status()
                    break
                except httpx.ConnectError:
                    time.sleep(0.1)
            else:
                raise AssertionError("Lokalny czat nie uruchomił się w czasie przeznaczonym na test.")
            assert "Pobierz lub zaktualizuj całą bazę NSA" in strona.text
            assert klient.get("/api/status").raise_for_status().json()["orzeczenia"] == 0
            assert klient.get("/api/ustawienia").raise_for_status().json()["konfiguracja"]["synteza_ai"] is False
    finally:
        if proces.poll() is None:
            proces.terminate()
        proces.communicate(timeout=10)
