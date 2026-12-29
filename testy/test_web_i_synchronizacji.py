from fastapi.testclient import TestClient
import httpx
import json
import pytest

from conftest import orzeczenie, plik, sprawa
from orzecznik.baza import polacz
from orzecznik.importer import importuj
from orzecznik.sprawy import kopia
from orzecznik.synchronizacja import katalog_nsa, pobierz, synchronizuj
from orzecznik.web import utworz

NAG = {"X-Orzecznik": "lokalnie"}


def test_blokada_zdalnego_hosta_origin_i_modyfikacji_bez_naglowka(katalog):
    klient = TestClient(utworz(katalog), base_url="http://127.0.0.1:8765")
    assert klient.get("/api/status", headers={"Host": "obcy.test"}).status_code == 400
    assert klient.post("/api/sprawy", json={"nazwa": "Test"}).status_code == 403
    assert klient.post("/api/sprawy", json={"nazwa": "Test"},
                       headers=NAG | {"origin": "http://obcy.test"}).status_code == 403
    assert klient.get("/").headers["content-security-policy"].startswith("default-src 'none'")
    assert klient.post("/api/sprawy", json={"nazwa": "Test"}, headers=NAG).status_code == 200


def test_zapis_eksport_i_usuwanie_danych_z_interfejsu(katalog):
    importuj(katalog, plik(katalog, [sprawa(), orzeczenie()]), "2099-01-05")
    klient = TestClient(utworz(katalog), base_url="http://127.0.0.1:8765")
    s = klient.post("/api/sprawy", json={"nazwa": "sprawa", "notatka": "DANE-PRYWATNE-123"}, headers=NAG).json()["id"]
    with klient.stream("POST", "/api/analizuj", headers=NAG,
                       json={"pytanie": "faktury", "tryb": "analiza", "cytaty": True}) as odp:
        linie = [json.loads(k) for k in odp.iter_lines()]
    r = next(r for r in linie if "wynik" in r)
    a = klient.post("/api/analizy", json={"token": r["token"], "sprawa": s}, headers=NAG).json()["id"]
    assert klient.get(f"/api/analizy/{a}/eksport").status_code == 200
    assert not klient.post("/api/szukaj", json={"pytanie": '"PRYWATNE-123"', "tryb": "pelnotekstowe"},
                           headers=NAG).json()["wyniki"]
    assert klient.delete(f"/api/sprawy/{s}", headers=NAG).status_code == 200
    assert klient.get(f"/api/analizy/{a}").status_code == 404


def test_pobranie_pomija_obce_adresy_i_przyjmuje_oryginalna_nazwe():
    def odpowiedz(_):
        return httpx.Response(200, text='<a href="2026-12-23_pe%C5%82na_baza.tgz">pełna</a>'
                                        '<a href="https://niewlasciwy.test/2026-12-23.tgz">obca</a>')
    with httpx.Client(transport=httpx.MockTransport(odpowiedz)) as klient:
        pliki = katalog_nsa(klient)
    assert len(pliki) == 1
    assert pliki[0][2] == "2026-12-23_pełna_baza.tgz"


def test_wznowienie_pobrania_z_etag(katalog):
    (katalog / "dane.tgz.czesc").write_bytes(b"abc")
    (katalog / "dane.tgz.etag").write_text('"wersja1"')

    def odpowiedz(req):
        assert req.headers["range"] == "bytes=3-"
        assert req.headers["if-range"] == '"wersja1"'
        return httpx.Response(206, stream=httpx.ByteStream(b"def"), headers={"content-range": "bytes 3-5/6", "etag": '"wersja1"'})

    with httpx.Client(transport=httpx.MockTransport(odpowiedz)) as klient:
        zapis = pobierz(klient, katalog, "https://baza-orzeczenia.nsa.gov.pl/dane.tgz", "dane.tgz", 6, '"wersja1"')
    assert zapis.read_bytes() == b"abcdef"


def test_synchronizacja_pokazuje_kod_bledu_serwera(katalog, monkeypatch):
    def klient():
        return httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(403)))

    monkeypatch.setattr("orzecznik.synchronizacja.klient_nsa", klient)
    with pytest.raises(ValueError, match="HTTP 403 podczas odczytu katalogu"):
        synchronizuj(katalog, 100)


def test_kopia_prywatnej_bazy(katalog):
    with polacz(katalog, True) as baza:
        baza.execute("INSERT INTO sprawy(nazwa,notatka,data) VALUES ('Test','Notatka syntetyczna','2099-01-01')")
    cel = kopia(katalog, katalog / "kopia")
    with polacz(cel, True) as baza:
        assert baza.execute("SELECT notatka FROM sprawy").fetchone()[0] == "Notatka syntetyczna"


def test_monitoring_rozpoznaje_pozniejsze_dolaczenie_sygnatury(katalog):
    from orzecznik.sprawy import monitoring
    importuj(katalog, plik(katalog, [orzeczenie()]), "2099-01-05")
    klient = TestClient(utworz(katalog), base_url="http://127.0.0.1:8765")
    assert klient.post("/api/obserwacje", json={"nazwa": "Test", "pytanie": "faktury"}, headers=NAG).status_code == 200
    assert monitoring(katalog) == 0
    importuj(katalog, plik(katalog, [sprawa()]), "2099-01-06")
    assert monitoring(katalog) == 1
    assert monitoring(katalog) == 1
