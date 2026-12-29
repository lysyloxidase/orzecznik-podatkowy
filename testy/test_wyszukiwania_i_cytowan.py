from dataclasses import replace

import numpy as np
import pytest

from conftest import SYGN, SYGN_2, orzeczenie, plik, sprawa
from orzecznik.analiza import analizuj, waliduj_model, wiarygodne_cytaty
from orzecznik.baza import polacz
from orzecznik.graf import widok
from orzecznik.importer import importuj
from orzecznik.ustawienia import Ustawienia
from orzecznik.wektory import uzupelnij
from orzecznik.wyszukiwanie import Filtry, szukaj
from orzecznik.zrodla import zrodlo


class ModelTestowy:
    """Kontrolowany substytut Ollama do testowania przepływu danych."""

    ustawienia = Ustawienia("test-gen")

    def odcisk(self, _):
        return "syntetyczny-model"

    def wektory(self, teksty, zapytanie=False):
        return np.array([[1.0, 0.0] if "faktur" in s else [0.0, 1.0] for s in teksty], dtype="<f4")

    def json(self, system, dane, schemat, model=None):
        if "oparcie" in schemat["properties"]:
            return dict(oparcie=True, rola=True, sprzecznosc=False)
        z = next(f for f in dane["fragmenty"] if "faktury" in f["tekst"])
        return {"twierdzenia": [dict(zdanie="Materiał syntetyczny opisuje faktury.", sekcja="Podsumowanie",
                                     rola="Analiza AI", zrodla=[dict(id=z["fragment"], cytat=z["tekst"])])]}


@pytest.fixture
def indeks(katalog):
    dane = [orzeczenie(), sprawa(powiazana=SYGN_2),
            orzeczenie("test002", tresc="DANE SYNTETYCZNE. Gliwice, dowód powiązania.", data="2099-03-10"),
            sprawa("test002", SYGN_2)]
    importuj(katalog, plik(katalog, dane), "2099-01-05")
    return katalog


def test_pelnotekstowa_sygnatura_przepis_i_filtry(indeks):
    with polacz(indeks) as b:
        for pytanie in (SYGN, '"podatku naliczonego"', '"art. 910 ust. 2"'):
            wyniki, _ = szukaj(b, pytanie, Filtry(kategoria="VAT"), tryb="pelnotekstowe")
            assert any(r["sygnatura"] == SYGN for r in wyniki)
        assert not szukaj(b, SYGN, Filtry.model_validate({"od": "2100-01-01"}), tryb="pelnotekstowe")[0]


def test_embeddingi_przyrostowe_i_hybrydowe(indeks):
    model = ModelTestowy()
    assert uzupelnij(indeks, model) > 0
    assert uzupelnij(indeks, model) == 0
    with polacz(indeks) as b:
        for tryb in ("semantyczne", "hybrydowe"):
            wyniki, stan = szukaj(b, "faktury", ollama=model, tryb=tryb)
            assert not stan
            assert wyniki[0]["sygnatura"] == SYGN
            assert "semantyczne" in wyniki[0]["drogi"]
    importuj(indeks, plik(indeks, [orzeczenie(tresc="DANE SYNTETYCZNE. Faktura zastępcza.")]), "2099-01-06")
    assert uzupelnij(indeks, model) > 0
    with polacz(indeks) as b:
        assert not b.execute("""SELECT 1 FROM wektory w JOIN fragmenty f ON f.id=w.fragment
                               LEFT JOIN orzeczenia o ON o.wersja=f.wersja WHERE o.ident IS NULL""").fetchone()


def test_graf_znajduje_potwierdzone_powiazanie(indeks):
    with polacz(indeks) as b:
        wyniki, _ = szukaj(b, SYGN, tryb="graf")
        assert any(r["sygnatura"] == SYGN_2 and "graf" in r["drogi"] for r in wyniki)
        relacje = widok(b, wyniki[0]["wersja"])
        r = next(r for r in relacje if r["typ"] == "powolanie")
        assert SYGN_2 in r["cytat"]
        assert r["cytat"] in zrodlo(b, r["fragment"])["tekst"]
        r = next(r for r in relacje if r["typ"] == "powiazanie_cbosa")
        assert r["pochodzenie"]["wiersz"] > 0


def test_raport_ma_referencje_do_kazdego_twierdzenia(indeks):
    wynik = analizuj(indeks, "Czy materiał testowy opisuje faktury?", Filtry(), ModelTestowy())
    assert len(wynik["dowody"]) == 1
    assert wynik["sekcje"][0]["zdania"][0]["referencje"] == [1]
    d = wynik["dowody"][0]
    with polacz(indeks) as b:
        s = zrodlo(b, d["fragment"])
        assert s["sygnatura"] == SYGN and d["cytat"] in s["tekst"]


@pytest.mark.parametrize("zmiana", ["brak", "sygnatura", "mylacy_cytat", "rola", "wielozdaniowe", "aktualnosc"])
def test_weryfikacja_odrzuca_niezgodnosci(indeks, zmiana):
    with polacz(indeks) as b:
        r = szukaj(b, "faktury", tryb="pelnotekstowe")[0][0]
        dowod = zrodlo(b, r["id"])
    z = dict(id=r["id"], cytat=dowod["tekst"])
    t = dict(zdanie="Materiał syntetyczny opisuje faktury.", sekcja="Podsumowanie", rola="Analiza AI", zrodla=[z])
    if zmiana == "brak":
        t["zrodla"] = []
    elif zmiana == "sygnatura":
        t["zdanie"] += " " + SYGN_2
    elif zmiana == "mylacy_cytat":
        z["cytat"] = "Przepis fikcyjny wykracza poza treść dokumentu."
    elif zmiana == "rola":
        t["rola"] = "NSA"
    elif zmiana == "wielozdaniowe":
        t["zdanie"] += " Drugie zdanie nie posiada oparcia."
    else:
        t["zdanie"] += " To aktualne brzmienie."
    assert wiarygodne_cytaty(t, {r["id"]: dowod}) is None


def test_sprzecznosc_modelu_skutkuje_odrzuceniem(indeks):
    class SlabyModel(ModelTestowy):
        def json(self, system, dane, schemat, model=None):
            if "oparcie" in schemat["properties"]:
                return dict(oparcie=True, rola=True, sprzecznosc=True)
            return super().json(system, dane, schemat, model)

    wynik = analizuj(indeks, "faktury", Filtry(), SlabyModel())
    assert all(z["cytat_doslowny"] for s in wynik["sekcje"] for z in s["zdania"])
    assert any("dosłowne" in m for m in wynik["komunikaty"])


def test_zliczanie_powolan_po_aktywnej_wersji(indeks):
    from orzecznik.graf import powolania_w_okolicy
    with polacz(indeks) as b:
        trafienie = szukaj(b, SYGN_2, tryb="graf")[0][0]
        liczby = powolania_w_okolicy(b, trafienie["wersja"])
    assert liczby[0]["sygnatura"] == SYGN_2
    assert liczby[0]["powolania"] == 1


def test_proste_pytanie_o_rozstrzygniecie_cytuje_metadane_cbosa(indeks):
    wynik = analizuj(indeks, "Jakie rozstrzygnięcie wydał sąd w sprawie " + SYGN + "?", Filtry(), None)
    zdanie = wynik["sekcje"][0]["zdania"][0]
    assert SYGN in zdanie["zdanie"]
    assert zdanie["referencje"] == [1]
    assert wynik["dowody"][0]["cytat"] == "Rozstrzygnięcie syntetyczne"
    assert wynik["dowody"][0]["pole"] == "tresc_wyniku"
