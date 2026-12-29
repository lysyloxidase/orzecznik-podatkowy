"""Regresje krótkich odpowiedzi. Wszystkie rekordy testowe są syntetyczne."""

import json

from fastapi.testclient import TestClient
import pytest

from conftest import SYGN, orzeczenie, plik, sprawa
from orzecznik.importer import importuj
from orzecznik.pytania_proste import odpowiedz_krotko
from orzecznik.web import utworz
from orzecznik.wyszukiwanie import Filtry


@pytest.mark.parametrize("pytanie", [
    "Czy mogę odzyskać nadpłacony wpis sądowy?",
    "Czy sąd może zwrócić za dużo zapłaconą opłatę sądową?",
])
def test_pytanie_bez_sygnatury_wskazuje_rozstrzygniecie_i_przypis(katalog, pytanie):
    tresc = "TEST SYNTETYCZNY. Zarządzono zwrot nadpłaconego wpisu sądowego."
    d = orzeczenie(tresc=tresc)
    d["metadata"]["tresc_wyniku"] = tresc
    importuj(katalog, plik(katalog, [sprawa(), d]), "2099-01-05")

    klient = TestClient(utworz(katalog), base_url="http://127.0.0.1:8765")
    r = klient.post("/api/analizuj", headers={"X-Orzecznik": "lokalnie"}, json={
        "tryb": "krotko", "pytanie": pytanie,
    })
    wynik = next(json.loads(linia)["wynik"] for linia in r.iter_lines() if '"wynik"' in linia)
    zdanie = wynik["sekcje"][0]["zdania"][0]
    assert SYGN in zdanie["zdanie"]
    assert zdanie["referencje"] == [1]
    assert wynik["dowody"][0]["cytat"] == tresc


def test_student_zus_nie_dostaje_cytatu_o_zwolnieniu_z_vat(katalog):
    d = orzeczenie(tresc="TEST SYNTETYCZNY. Wspomniano ZUS oraz zwolnienie domu studenckiego z VAT.")
    importuj(katalog, plik(katalog, [sprawa(), d]), "2099-01-05")

    pytanie = "Czy student jest zwolniony z ZUS?"
    pierwsza = odpowiedz_krotko(katalog, pytanie, Filtry(), None)
    assert not pierwsza["sekcje"] and not pierwsza["dowody"]
    assert "umowę zlecenia" in pierwsza["dopytanie"]

    druga = odpowiedz_krotko(katalog, "Umowa zlecenia", Filtry(), None, pierwsza["kontekst_pytania"])
    assert druga["kontekst_pytania"] == pytanie + " Umowa zlecenia"
    assert not druga["sekcje"] and "dopytanie" not in druga

    nowy_temat = odpowiedz_krotko(katalog, "Czy można odliczyć VAT?", Filtry(), None, druga["kontekst_pytania"])
    assert nowy_temat["kontekst_pytania"] == "Czy można odliczyć VAT?"


def test_doslowny_cytat_gdy_brak_modelu(katalog):
    tresc = "DANE SYNTETYCZNE. W uzasadnieniu omówiono odliczenie VAT z faktury."
    importuj(katalog, plik(katalog, [sprawa(), orzeczenie(tresc=tresc)]), "2099-01-05")

    r = odpowiedz_krotko(katalog, "Czy można odliczyć VAT z faktury?", Filtry(), None)
    zdanie = r["sekcje"][0]["zdania"][0]
    assert zdanie["zdanie"] == tresc and zdanie["cytat_doslowny"]
    assert zdanie["referencje"] == [1]


def test_potoczne_pytanie_o_grzywne_odnajduje_organ_i_wyrok(katalog):
    tresc = "TEST SYNTETYCZNY. Wspomniano grzywnę wymierzoną wojewodzie za niewykonanie wyroku."
    importuj(katalog, plik(katalog, [sprawa(), orzeczenie(tresc=tresc)]), "2099-01-05")

    r = odpowiedz_krotko(katalog, "Czy urząd może dostać grzywnę za niewykonanie wyroku?", Filtry(), None)
    assert r["dowody"][0]["cytat"] == tresc


def test_domyslny_tryb_krotki_cytuje_bez_uruchamiania_syntezy(katalog, monkeypatch):
    tresc = "TEST SYNTETYCZNY. W uzasadnieniu omówiono odliczenie VAT z faktury."
    importuj(katalog, plik(katalog, [sprawa(), orzeczenie(tresc=tresc)]), "2099-01-05")

    def synteza_niedopuszczalna(*_, **__):
        raise AssertionError("Domyślna odpowiedź źródłowa nie powinna wywołać modelu.")

    monkeypatch.setattr("orzecznik.ollama.Ollama.json", synteza_niedopuszczalna)
    klient = TestClient(utworz(katalog), base_url="http://127.0.0.1:8765")
    r = klient.post("/api/analizuj", headers={"X-Orzecznik": "lokalnie"}, json={
        "tryb": "krotko", "pytanie": "Czy można odliczyć VAT z faktury?",
    })
    wynik = next(json.loads(linia)["wynik"] for linia in r.iter_lines() if '"wynik"' in linia)
    zdanie = wynik["sekcje"][0]["zdania"][0]
    assert zdanie["cytat_doslowny"] and not zdanie["synteza_ai"]
    assert zdanie["zdanie"] == wynik["dowody"][0]["cytat"] == tresc
