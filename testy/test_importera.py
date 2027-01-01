import gzip
import io
import sqlite3
import tarfile

import pytest

from conftest import SYGN, orzeczenie, plik, sprawa
from orzecznik.baza import odczytaj, polacz
from orzecznik.importer import importuj, rekordy
from orzecznik.wyszukiwanie import szukaj


def test_import_oryginalnego_ukladu_z_dwoma_rodzajami_rekordow(katalog):
    d = orzeczenie()
    sciezka = plik(katalog, [d, sprawa()], "dane-syntetyczne.tgz")
    raport = importuj(katalog, sciezka, "2099-01-05")
    assert raport["nowe"] == raport["sprawy"] == 1
    assert importuj(katalog, sciezka, "2099-01-05")["id"] == raport["id"]
    with polacz(katalog) as baza:
        assert odczytaj(baza.execute("SELECT tresc FROM wersje").fetchone()[0]) == d
        assert baza.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        assert not baza.execute("PRAGMA foreign_key_check").fetchall()
        assert baza.execute("SELECT COUNT(*) FROM kolejka").fetchone()[0] == 0


def test_dolaczenie_sprawy_w_pozniejszym_imporcie(katalog):
    importuj(katalog, plik(katalog, [orzeczenie()]), "2099-01-05")
    with polacz(katalog) as baza:
        assert not szukaj(baza, "faktury", tryb="pelnotekstowe", tylko_z_sygnatura=True)[0]
    importuj(katalog, plik(katalog, [sprawa()]), "2099-01-06")
    with polacz(katalog) as baza:
        assert szukaj(baza, SYGN, tryb="pelnotekstowe", tylko_z_sygnatura=True)[0][0]["sygnatura"] == SYGN


def test_korekta_zachowuje_wersje_i_czysci_indeks(katalog):
    importuj(katalog, plik(katalog, [orzeczenie(), sprawa()]), "2099-01-05")
    raport = importuj(katalog, plik(katalog, [orzeczenie(tresc="DANE SYNTETYCZNE. Właściwa korekta.")]), "2099-01-06")
    assert raport["korekty"] == 1
    with polacz(katalog) as baza:
        assert baza.execute("SELECT count(*) FROM wersje").fetchone()[0] == 2
        assert not szukaj(baza, '"faktury"', tryb="pelnotekstowe")[0]
        assert szukaj(baza, "korekta", tryb="pelnotekstowe")[0]


def test_znacznik_wycofania_usuwa_orzeczenie_z_wyszukiwania(katalog):
    importuj(katalog, plik(katalog, [orzeczenie(), sprawa()]), "2099-01-05")
    wynik = importuj(katalog, plik(katalog, [{"numer": "test001-01"}], "przyrost.tgz"), "2099-01-06")
    assert wynik["korekty"] == 1
    with polacz(katalog) as baza:
        assert baza.execute("SELECT count(*) FROM orzeczenia").fetchone()[0] == 0
        assert not szukaj(baza, "faktury", tryb="pelnotekstowe")[0]
    importuj(katalog, plik(katalog, [orzeczenie()], "starsze.tgz"), "2099-01-04")
    with polacz(katalog) as baza:
        assert baza.execute("SELECT count(*) FROM orzeczenia").fetchone()[0] == 0


def test_nowsze_identyczne_wydanie_blokuje_starsza_korekte(katalog):
    dane = orzeczenie()
    importuj(katalog, plik(katalog, [dane]), "2099-01-05")
    importuj(katalog, plik(katalog, [dane, sprawa()]), "2099-01-09")
    wynik = importuj(katalog, plik(katalog, [orzeczenie(tresc="DANE SYNTETYCZNE, starsza zmiana")]), "2099-01-07")
    assert wynik["korekty"] == 0


@pytest.mark.parametrize("dane", [{"id": "niepoprawny"}, {"sprawa": 0}, ["rekord"], {"operation": "delete"}])
def test_nierozpoznane_rekordy_blokuja_publikacje(katalog, dane):
    p = plik(katalog, [orzeczenie(), dane])
    with pytest.raises(ValueError, match="rekord CBOSA"):
        importuj(katalog, p, "2099-01-05")
    with polacz(katalog) as baza:
        assert baza.execute("SELECT count(*) FROM orzeczenia").fetchone()[0] == 0
        assert baza.execute("SELECT status FROM importy").fetchone()[0] == "błąd"


def test_przerwane_zatwierdzenie_mozna_wznowic(katalog, monkeypatch):
    from orzecznik import importer
    pakiet = [sprawa("test" + str(i)) for i in range(120)] + [orzeczenie(), sprawa()]
    p = plik(katalog, pakiet, "wznowienie.tgz")
    prawdziwe = importer.zatwierdz

    def przerwij(*_):
        raise sqlite3.OperationalError("syntetyczny błąd zapisu")

    with monkeypatch.context() as zmiany:
        zmiany.setattr(importer, "zatwierdz", przerwij)
        with pytest.raises(ValueError):
            importuj(katalog, p, "2099-01-05")
    assert importer.zatwierdz == prawdziwe
    with polacz(katalog) as baza:
        assert baza.execute("SELECT odczytano FROM importy").fetchone()[0] == 100
        assert baza.execute("SELECT count(*) FROM sprawy").fetchone()[0] == 0
    assert importuj(katalog, p, "2099-01-05")["odczytano"] == 122


def test_zakaz_zapisu_sciezek_z_archiwum(katalog):
    p = katalog / "niezaufane.tgz"
    with tarfile.open(p, "w:gz") as tar:
        bajty = gzip.compress(b"{}\n")
        m = tarfile.TarInfo("../plik.jsonl.gz")
        m.size = len(bajty)
        tar.addfile(m, io.BytesIO(bajty))
    with pytest.raises(ValueError, match="ścieżka"):
        list(rekordy(p))


def test_przycieta_stopka_gzip_blokuje_import(katalog):
    p = plik(katalog, [sprawa()], "niepelne.tgz")
    p.write_bytes(p.read_bytes()[:-6])
    with pytest.raises(ValueError):
        importuj(katalog, p, "2099-01-05")


def test_null_w_dacie_wplywu_zgodny_z_eksportem_cbosa(katalog):
    d = dict(sprawa(), data_wplywu=None)
    wynik = importuj(katalog, plik(katalog, [d]), "2099-01-05")
    assert wynik["sprawy"] == 1


def test_null_w_sadzie_starszej_sprawy(katalog):
    d = dict(sprawa(), sad=None)
    wynik = importuj(katalog, plik(katalog, [d]), "2099-01-05")
    assert wynik["sprawy"] == 1
    with polacz(katalog) as baza:
        assert baza.execute("SELECT sad FROM sprawy").fetchone()[0] == ""


def test_puste_sekcje_i_metadane_w_oryginalnym_eksporcie(katalog):
    d = orzeczenie()
    d["metadata"]["hasla"] = None
    d["metadata"]["przepisy"] = None
    d["sections"]["tezy"] = None
    importuj(katalog, plik(katalog, [d]), "2099-01-05")
    with polacz(katalog) as baza:
        zrodlo = odczytaj(baza.execute("SELECT tresc FROM wersje").fetchone()[0])
        assert zrodlo["metadata"]["hasla"] is None
        assert zrodlo["sections"]["tezy"] is None
        assert baza.execute("SELECT count(*) FROM orzeczenia").fetchone()[0] == 1
