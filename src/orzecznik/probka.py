"""Odtwarzalna próbka CBOSA pobierana zakresami z oficjalnego archiwum."""

import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import shutil
import tarfile

import httpx

from .baza import blokada
from .importer import adres_nsa, importuj, suma
from .synchronizacja import klient_nsa
from .ustawienia import teraz

MIB = 1024**2
BLOK_HTTP = 8 * MIB
MAKS_SEGMENT = 8 * MIB
MANIFEST = Path(__file__).with_name("probka_nsa.json")


def pobierz_prefiks(klient, plik, dane, etap):
    adres, etag = dane["adres"], dane["etag"]
    rozmiar, calosc = dane["rozmiar_prefiksu"], dane["rozmiar_archiwum"]
    if not adres_nsa(adres) or not 0 < rozmiar <= 128 * MIB or rozmiar >= calosc or not etag:
        raise ValueError("Metadane próbki NSA są nieprawidłowe.")
    przerwy = 0
    start = plik.stat().st_size if plik.exists() else 0
    while start < rozmiar:
        koniec = min(start + BLOK_HTTP, rozmiar) - 1
        etap(f"Pobieranie próbki z NSA · {int(100 * start / rozmiar)}%")
        try:
            pobierz_zakres(klient, plik, adres, etag, start, koniec, calosc)
        except httpx.TransportError:
            przerwy += 1
            if przerwy >= 4:
                raise ValueError("Pobieranie próbki przerwano. Uruchom je ponownie, aby wznowić.") from None
        start = plik.stat().st_size if plik.exists() else 0
    if start != rozmiar or suma(plik) != dane["sha_prefiksu"]:
        plik.unlink()
        raise ValueError("Odcisk pobranej próbki NSA się różni. Ponów pobranie.")


def pobierz_zakres(klient, plik, adres, etag, start, koniec, calosc):
    naglowki = {"Accept-Encoding": "identity", "Range": f"bytes={start}-{koniec}", "If-Range": etag}
    with klient.stream("GET", adres, headers=naglowki) as odp:
        zakres = f"bytes {start}-{koniec}/{calosc}"
        if (odp.status_code != 206 or odp.headers.get("etag") != etag
                or odp.headers.get("content-range") != zakres
                or odp.headers.get("content-encoding", "identity") != "identity"):
            raise ValueError("NSA nie udostępnia oczekiwanego zakresu tego wydania próbki.")
        zebrano = start
        with plik.open("ab") as cel:
            for bajty in odp.iter_raw(64 * 1024):
                zebrano += len(bajty)
                if zebrano > koniec + 1:
                    raise ValueError("Serwer NSA zwrócił więcej bajtów niż zadany zakres.")
                cel.write(bajty)
        if zebrano != koniec + 1:
            raise httpx.ReadError("Niepełny zakres archiwum.")


def segment(tar, m, odcisk):
    if not m.isfile() or not 0 < m.size <= MAKS_SEGMENT:
        raise ValueError("Nieprawidłowy segment próbki CBOSA.")
    with tar.extractfile(m) as zrodlo:
        bajty = zrodlo.read()
    if len(bajty) != m.size or hashlib.sha256(bajty).hexdigest() != odcisk:
        raise ValueError("Niepoprawny odcisk segmentu próbki CBOSA.")
    return bajty


def utworz_pakiet(prefiks, pakiet, segmenty):
    brakujace = set(segmenty)
    with (
        gzip.open(prefiks, "rb") as wejscie,
        tarfile.open(fileobj=wejscie, mode="r|") as zrodlo,
        pakiet.open("wb") as wyjscie,
        gzip.GzipFile(filename="", fileobj=wyjscie, mode="wb", mtime=0) as skompresowany,
        tarfile.open(fileobj=skompresowany, mode="w|") as cel,
    ):
        for m in zrodlo:
            if m.name in brakujace:
                bajty = segment(zrodlo, m, segmenty[m.name])
                opis = tarfile.TarInfo(m.name)
                opis.size = len(bajty)
                cel.addfile(opis, BytesIO(bajty))
                brakujace.remove(m.name)
                if not brakujace:
                    return
    raise ValueError("W pobranym zakresie brakuje zweryfikowanych segmentów próbki.")


def poprawny_pakiet(pakiet, segmenty):
    if not pakiet.is_file():
        return False
    brakujace = set(segmenty)
    try:
        with gzip.open(pakiet, "rb") as wejscie, tarfile.open(fileobj=wejscie, mode="r|") as tar:
            for m in tar:
                if m.name not in brakujace:
                    return False
                segment(tar, m, segmenty[m.name])
                brakujace.remove(m.name)
            while wejscie.read(MIB):
                pass
    except (OSError, EOFError, ValueError, tarfile.TarError):
        return False
    return not brakujace


def importuj_probke(katalog, etap=None):
    """Pobierz i sprawdź osiem oryginalnych segmentów bez pobierania pełnej bazy."""
    etap = etap or (lambda _: None)
    dane = json.loads(MANIFEST.read_text(encoding="utf-8"))
    roboczy = katalog / "pilotaz"
    roboczy.mkdir(exist_ok=True, mode=0o700)
    pakiet = roboczy / f"{dane['wydanie']}-probka-nsa.tgz"
    prefiks = roboczy / f"{dane['wydanie']}-probka.czesc"
    tymczasowy = pakiet.with_suffix(".tmp")
    with blokada(katalog, "probka"):
        if not poprawny_pakiet(pakiet, dane["segmenty"]):
            if shutil.disk_usage(roboczy).free < 256 * MIB:
                raise ValueError("Na pobranie i import próbki potrzeba co najmniej 256 MiB wolnego miejsca.")
            with klient_nsa() as klient:
                pobierz_prefiks(klient, prefiks, dane, etap)
            etap("Sprawdzanie segmentów próbki NSA")
            try:
                utworz_pakiet(prefiks, tymczasowy, dane["segmenty"])
                tymczasowy.replace(pakiet)
            finally:
                tymczasowy.unlink(missing_ok=True)
        etap("Importowanie zweryfikowanej próbki")
        # ETag dotyczy pełnego archiwum, więc próbka go nie zapisuje jako identyfikatora pobranego pliku.
        wynik = importuj(katalog, pakiet, dane["wydanie"], dane["adres"], teraz())
        prefiks.unlink(missing_ok=True)
        return wynik
