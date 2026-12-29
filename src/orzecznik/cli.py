"""Uruchamianie, import, konserwacja i diagnostyka z terminala."""

import argparse
import json
from pathlib import Path
import sys
from threading import Thread
import time
from urllib.request import build_opener, ProxyHandler
import webbrowser

import uvicorn

from .baza import Zajete, polacz, przygotuj
from .ewaluacja import ocen
from .importer import importuj
from .ollama import BrakModelu, Ollama
from .probka import importuj_probke
from .sprawy import kopia, monitoring, raport_monitoringu
from .synchronizacja import synchronizuj
from .ustawienia import NSA, katalog_danych, wczytaj, zasoby
from .wektory import uzupelnij
from .web import utworz


class Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, add_help=False, **kwargs)
        self.add_argument("-h", "--help", action="help", help="pokaż pomoc polecenia")

    def format_help(self):
        return (super().format_help().replace("usage:", "użycie:", 1)
                .replace("\noptions:", "\nopcje:").replace("\npositional arguments:", "\nargumenty pozycyjne:"))

    def format_usage(self):
        return super().format_usage().replace("usage:", "użycie:", 1)

    def error(self, _):
        self.print_usage(sys.stderr)
        self.exit(2, "Niepoprawne lub niepełne argumenty. Szczegóły: --help.\n")


def otworz_gdy_gotowe(adres):
    lokalny = build_opener(ProxyHandler({}))
    for _ in range(40):
        try:
            with lokalny.open(adres, timeout=1) as strona:
                if strona.status == 200:
                    webbrowser.open(adres)
                    return
        except OSError:
            time.sleep(0.25)


def main():
    for strumien in (sys.stdout, sys.stderr):
        if hasattr(strumien, "reconfigure"):
            strumien.reconfigure(encoding="utf-8")
    parser = Parser(description="Orzecznik Podatkowy · warsztat CBOSA")
    polecenia = parser.add_subparsers(dest="polecenie", required=True, title="polecenia", metavar="POLECENIE")
    web = polecenia.add_parser("uruchom", help="uruchom lokalny warsztat")
    web.add_argument("--port", type=int, default=8765)
    web.add_argument("--otworz", action="store_true", help="otwórz warsztat w przeglądarce po uruchomieniu")
    imp = polecenia.add_parser("importuj", help="zaimportuj oryginalny plik CBOSA")
    imp.add_argument("plik", type=Path)
    imp.add_argument("--wydanie", required=True, help="data wydania pliku w formacie RRRR-MM-DD")
    imp.add_argument("--adres", default=NSA, help="oficjalny adres źródła")
    imp.add_argument("--pobrano", help="data lub znacznik czasu pobrania oryginału")
    polecenia.add_parser("probka", help="pobierz i sprawdź próbkę bezpośrednio z NSA")
    syn = polecenia.add_parser("synchronizuj", help="sprawdź oficjalny katalog i zaimportuj nowe pliki")
    syn.add_argument("--limit-gib", type=float)
    emb = polecenia.add_parser("embeddingi", help="uzupełnij brakujące embeddingi")
    emb.add_argument("--limit", type=int)
    emb.add_argument("--z-sygnatura", action="store_true", help="przetwarzaj orzeczenia z potwierdzoną sygnaturą")
    kop = polecenia.add_parser("kopia", help="zrób spójną kopię danych w nowym katalogu")
    kop.add_argument("katalog", type=Path)
    kop.add_argument("--z-cbosa", action="store_true")
    polecenia.add_parser("sprawdz", help="sprawdź sprzęt oraz integralność obu baz")
    polecenia.add_parser("ustawienia", help="pokaż efektywne ustawienia lokalne")
    polecenia.add_parser("monitoring", help="uzupełnij powiadomienia i wypisz raport")
    ew = polecenia.add_parser("ewaluacja", help="porównaj rankingi na podstawie lokalnych ocen")
    ew.add_argument("oceny", type=Path)
    ew.add_argument("--k", type=int, default=5)
    args = parser.parse_args()
    poczatek = time.perf_counter()
    try:
        dane = katalog_danych()
        przygotuj(dane)
        u = wczytaj(dane)
        if args.polecenie == "uruchom":
            if not 1024 <= args.port <= 65535:
                raise ValueError("Port musi być w zakresie 1024–65535.")
            adres = f"http://127.0.0.1:{args.port}"
            print(f"Orzecznik Podatkowy działa pod adresem {adres}", flush=True)
            if args.otworz:
                Thread(target=otworz_gdy_gotowe, args=(adres,), daemon=True).start()
            uvicorn.run(utworz(dane), host="127.0.0.1", port=args.port, access_log=False, log_level="warning")
            return
        if args.polecenie == "importuj":
            wynik = importuj(dane, args.plik, args.wydanie, args.adres, args.pobrano)
            monitoring(dane)
        elif args.polecenie == "probka":
            wynik = importuj_probke(dane, lambda tekst: print(tekst, file=sys.stderr, flush=True))
            monitoring(dane)
        elif args.polecenie == "synchronizuj":
            limit = args.limit_gib if args.limit_gib is not None else u.limit_pobrania_gib
            if not 0.01 <= limit <= 100:
                raise ValueError("Limit pobierania musi wynosić od 0,01 do 100 GiB.")
            wynik = synchronizuj(dane, limit)
            if wynik["pliki"]:
                monitoring(dane)
                try:
                    wynik["embeddingi"] = uzupelnij(dane, Ollama(u))
                except BrakModelu as e:
                    wynik["komunikaty"].append(str(e))
        elif args.polecenie == "embeddingi":
            wynik = {"uzupelniono": uzupelnij(dane, Ollama(u), args.limit, args.z_sygnatura)}
        elif args.polecenie == "kopia":
            wynik = {"kopia": str(kopia(dane, args.katalog, args.z_cbosa))}
        elif args.polecenie == "ewaluacja":
            with args.oceny.open(encoding="utf-8") as wejscie:
                wynik = ocen(dane, json.load(wejscie), args.k, Ollama(u))
        elif args.polecenie == "monitoring":
            monitoring(dane)
            with polacz(dane, True) as baza:
                print(raport_monitoringu(baza))
            return
        elif args.polecenie == "ustawienia":
            from dataclasses import asdict
            wynik = asdict(u)
        else:
            wynik = zasoby(dane)
            for prywatne in (False, True):
                with polacz(dane, prywatne) as baza:
                    baza.execute("SELECT rowid FROM " + ("sprawy" if prywatne else "pelnotekst") + " LIMIT 1")
                    integralnosc = baza.execute("PRAGMA quick_check").fetchone()[0]
                    naruszenia = baza.execute("PRAGMA foreign_key_check").fetchmany(10)
                    wynik["sprawy" if prywatne else "cbosa"] = (
                        "prawidłowa" if integralnosc == "ok" and not naruszenia else "wykryto niespójność"
                    )
                    if integralnosc != "ok" or naruszenia:
                        raise ValueError("Baza wymaga sprawdzenia integralności.")
        wynik["czas_s"] = round(time.perf_counter() - poczatek, 3)
        print(json.dumps(wynik, ensure_ascii=False, indent=2))
    except (ValueError, OSError, Zajete, BrakModelu) as e:
        print(f"Błąd operacji: {e}", file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
