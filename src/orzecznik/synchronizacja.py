"""Odkrywanie oficjalnych plików, wznowienie pobrania i przyrostowy import."""

from html.parser import HTMLParser
import os
import json
import re
import shutil
import ssl
from urllib.parse import unquote, urljoin, urlsplit

import httpx
import truststore

from .baza import blokada, polacz
from .importer import adres_nsa, format_daty, importuj
from .ustawienia import NSA, teraz

GIB = 1024**3


class KatalogNSA(HTMLParser):
    def __init__(self):
        super().__init__()
        self.adresy = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href")
        if not href:
            return
        adres = urljoin(NSA, href)
        nazwa = unquote(urlsplit(adres).path.rsplit("/", 1)[-1])
        trafienie = re.search(r"\d{4}-\d{2}-\d{2}", nazwa)
        if not (adres_nsa(adres) and trafienie and nazwa.lower().endswith((".tgz", ".tar.gz", ".jsonl.gz"))):
            return
        try:
            wydanie = format_daty(trafienie[0])
        except ValueError:
            return
        if not re.fullmatch(r"[\w. -]+", nazwa) or nazwa in (".", ".."):
            return
        self.adresy.append((wydanie, adres, nazwa))


def katalog_nsa(klient):
    with klient.stream("GET", NSA) as odpowiedz:
        odpowiedz.raise_for_status()
        bufor = bytearray()
        for czesc in odpowiedz.iter_bytes():
            bufor.extend(czesc)
            if len(bufor) > 1024**2:
                raise ValueError("Katalog NSA przekracza limit rozmiaru.")
    parser = KatalogNSA()
    parser.feed(bufor.decode("utf-8"))
    return sorted(set(parser.adresy))


def pobierz(klient, katalog, adres, nazwa, rozmiar, etag, etap=None):
    docelowy = katalog / nazwa
    czesciowy = katalog / (nazwa + ".czesc")
    znacznik = katalog / (nazwa + ".etag")
    if znacznik.exists() and znacznik.read_text(encoding="utf-8") == etag and etag:
        if docelowy.exists() and docelowy.stat().st_size == rozmiar:
            return docelowy
    else:
        czesciowy.unlink(missing_ok=True)
        docelowy.unlink(missing_ok=True)
        znacznik.write_text(etag, encoding="utf-8")
    start = czesciowy.stat().st_size if czesciowy.exists() and etag else 0
    if start == rozmiar:
        os.replace(czesciowy, docelowy)
        return docelowy
    if start > rozmiar:
        start = 0
    naglowki = {"Accept-Encoding": "identity"}
    if start:
        naglowki.update(Range=f"bytes={start}-", **{"If-Range": etag})
    with klient.stream("GET", adres, headers=naglowki) as odp:
        odp.raise_for_status()
        if odp.headers.get("content-encoding", "identity") != "identity":
            raise ValueError("Nieobsługiwane kodowanie transferu archiwum NSA.")
        if etag and odp.headers.get("etag") != etag:
            raise ValueError("Plik NSA zmienił się podczas pobierania.")
        if odp.status_code == 206:
            if odp.headers.get("content-range") != f"bytes {start}-{rozmiar-1}/{rozmiar}":
                raise ValueError("Serwer NSA zwrócił niezgodny zakres danych.")
        elif odp.status_code == 200:
            start = 0
        else:
            raise ValueError("Nieoczekiwana odpowiedź serwera NSA.")
        zebrano = start
        nastepny_komunikat = start
        with czesciowy.open("ab" if start else "wb") as plik:
            for fragment in odp.iter_raw(256 * 1024):
                zebrano += len(fragment)
                if zebrano > rozmiar:
                    raise ValueError("Plik NSA przekracza opublikowany rozmiar.")
                plik.write(fragment)
                if etap and zebrano >= nastepny_komunikat:
                    etap(f"Pobieranie {nazwa}: {100 * zebrano / rozmiar:.1f}%")
                    nastepny_komunikat = zebrano + 64 * 1024**2
        if zebrano != rozmiar:
            raise ValueError("Pobieranie pliku NSA zostało przerwane.")
    os.replace(czesciowy, docelowy)
    return docelowy


def klient_nsa():
    return httpx.Client(
        timeout=httpx.Timeout(45, connect=10), trust_env=True, follow_redirects=False,
        verify=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT),
    )


def _pobierz_nowe(katalog, limit_gib, etap=None):
    pobrane = katalog / "pobrane"
    pobrane.mkdir(exist_ok=True, mode=0o700)
    raport = {"pliki": [], "komunikaty": []}
    czynność = "odczytu katalogu"
    try:
        with blokada(katalog, "synchronizacja"), klient_nsa() as klient:
            pliki = katalog_nsa(klient)
            if not pliki:
                raport["komunikaty"].append("Katalog nie zawiera rozpoznanych plików. Dostępny jest import ręczny.")
            for wydanie, adres, nazwa in pliki:
                czynność = f"sprawdzania pliku {nazwa}"
                opis = klient.head(adres, headers={"Accept-Encoding": "identity"}).raise_for_status()
                licznik = opis.headers.get("content-length", "")
                if not licznik.isdecimal() or int(licznik) <= 0:
                    raport["komunikaty"].append(f"Brak rozmiaru pliku {nazwa}. Dostępny jest import ręczny.")
                    continue
                rozmiar, etag = int(licznik), opis.headers.get("etag", "")
                with polacz(katalog) as baza:
                    juz = etag and baza.execute("""SELECT 1 FROM importy WHERE adres=? AND etag=? AND status='zakończony'""",
                                                (adres, etag)).fetchone()
                if juz:
                    continue
                if rozmiar > limit_gib * GIB:
                    raport["komunikaty"].append(f"{nazwa} ({rozmiar/GIB:.2f} GiB) przekracza ustawiony limit {limit_gib:g} GiB.")
                    continue
                potrzebne = max(512 * 1024**2, 6 * rozmiar)
                if shutil.disk_usage(pobrane).free < potrzebne:
                    raport["komunikaty"].append(
                        f"Za mało wolnego miejsca na import {nazwa}. Potrzeba około {potrzebne/GIB:.0f} GiB wolnego miejsca."
                    )
                    continue
                czynność = f"pobierania pliku {nazwa}"
                for próba in range(3):
                    try:
                        plik = pobierz(klient, pobrane, adres, nazwa, rozmiar, etag, etap)
                        break
                    except httpx.TransportError:
                        if próba == 2:
                            raise
                        if etap:
                            etap(f"Połączenie z NSA zostało przerwane. Wznawiam pobieranie ({próba + 2}/3).")
                if etap:
                    etap(f"Importowanie pełnego archiwum {nazwa}. To może potrwać wiele godzin.")
                raport["pliki"].append(importuj(katalog, plik, wydanie, adres, teraz(), etag))
    except httpx.HTTPStatusError as blad:
        raise ValueError(f"Serwer NSA zwrócił HTTP {blad.response.status_code} podczas {czynność}.") from None
    except httpx.TimeoutException:
        raise ValueError(f"Przekroczono czas oczekiwania podczas {czynność}. Sprawdź połączenie i ponów próbę.") from None
    except httpx.RequestError as blad:
        raise ValueError(
            f"Nie udało się połączyć z NSA podczas {czynność} ({type(blad).__name__}). "
            "Sprawdź, czy baza-orzeczenia.nsa.gov.pl otwiera się w przeglądarce."
        ) from None
    return raport

def synchronizuj(katalog, limit_gib, etap=None):
    with polacz(katalog) as baza:
        iid = baza.execute("INSERT INTO synchronizacje(rozpoczeto,status) VALUES (?,?)", (teraz(), "w toku")).lastrowid
    try:
        raport = _pobierz_nowe(katalog, limit_gib, etap)
    except Exception as blad:
        opis = str(blad) if isinstance(blad, ValueError) else "Synchronizacja została przerwana."
        with polacz(katalog) as baza:
            baza.execute("UPDATE synchronizacje SET zakonczono=?,status='błąd',wynik=? WHERE id=?",
                         (teraz(), json.dumps({"komunikaty": [opis]}, ensure_ascii=False), iid))
        raise
    with polacz(katalog) as baza:
        baza.execute("UPDATE synchronizacje SET zakonczono=?,status='zakończono',wynik=? WHERE id=?",
                     (teraz(), json.dumps(raport, ensure_ascii=False), iid))
    return raport
