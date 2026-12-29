"""Wyłącznie syntetyczne rekordy techniczne. Nie reprezentują orzeczeń."""

import gzip
import io
import json
import tarfile

import pytest

from orzecznik.baza import przygotuj

SAD = "Sąd syntetyczny do testów"
SYGN = "I TEST/Xx 99998/99"
SYGN_2 = "I TEST/Xx 99999/99"


def sprawa(ident="test001", sygnatura=SYGN, powiazana=""):
    return {"sprawa": ident, "sygnatura": sygnatura, "sad": SAD, "data_wplywu": "2099-01-03",
            "symbole": "6110 Podatek od towarów i usług", "przedmioty": "DANE SYNTETYCZNE",
            "rodzaj_organu": "Organ syntetyczny", "sygn_powiazane": powiazana}


def orzeczenie(sp="test001", tresc=None, data="2099-01-05"):
    numer = sp + "-01"
    uzasadnienie = tresc or ("DANE SYNTETYCZNE: opis testowy faktury oraz odliczenia podatku naliczonego."
                              "~W teście oznaczono wyrok " + SYGN_2 + " jako źródło powiązania.")
    return {"id": "orzeczenie:" + numer,
            "metadata": {
                "numer": numer, "sprawa": sp, "data_orzeczenia": data, "rodzaj_orzeczenia": "Dokument testowy",
                "sad": SAD, "sedziowie": "", "tresc_wyniku": "Rozstrzygnięcie syntetyczne", "hasla": "Test VAT",
                "przepisy": "TEST 2099 poz 987^art. 910 ust. 2^Syntetyczna podstawa prawna^2099-01-01^X",
                "paragraph_separator": "~",
            },
            "sections": {"sentencja": "DANE SYNTETYCZNE, wyłącznie do testów.", "tezy": "", "odrebne": "",
                         "uzasadnienie": uzasadnienie}}


def plik(katalog, dane, nazwa="test.jsonl.gz"):
    sciezka = katalog / nazwa
    zapis = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in dane).encode()
    if nazwa.endswith(".tgz"):
        zasob = gzip.compress(zapis)
        with tarfile.open(sciezka, "w:gz") as archiwum:
            m = tarfile.TarInfo("./2099-01-05/00000000/data-00000001.jsonl.gz")
            m.size = len(zasob)
            archiwum.addfile(m, io.BytesIO(zasob))
    else:
        sciezka.write_bytes(gzip.compress(zapis))
    return sciezka


@pytest.fixture
def katalog(tmp_path):
    przygotuj(tmp_path)
    return tmp_path
