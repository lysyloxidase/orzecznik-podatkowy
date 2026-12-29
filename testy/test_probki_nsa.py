"""Odtwarzanie i weryfikacja próbki na syntetycznych bajtach."""

import gzip
import hashlib
from io import BytesIO
import tarfile

import httpx
import pytest

from orzecznik.probka import pobierz_prefiks, poprawny_pakiet, utworz_pakiet

ADRES = "https://baza-orzeczenia.nsa.gov.pl/test.tgz"
ETAG = '"test"'
SYNTH = b"syntetyczna-tresc-testowa"


def manifest(bajty):
    return {"adres": ADRES, "etag": ETAG, "rozmiar_prefiksu": len(bajty), "rozmiar_archiwum": len(bajty) * 2,
            "sha_prefiksu": hashlib.sha256(bajty).hexdigest()}


def test_pobiera_tylko_zadany_zakres_i_wznawia(tmp_path, monkeypatch):
    zrodlo = tmp_path / "prefiks"
    zrodlo.write_bytes(SYNTH[:4])
    dane = manifest(SYNTH)
    monkeypatch.setattr("orzecznik.probka.BLOK_HTTP", 7)
    poczatki = []

    def serwer(req):
        assert str(req.url) == ADRES and req.headers["If-Range"] == ETAG
        lo, hi = map(int, req.headers["Range"].removeprefix("bytes=").split("-"))
        poczatki.append(lo)
        return httpx.Response(206, headers={"Content-Range": f"bytes {lo}-{hi}/{dane['rozmiar_archiwum']}",
                                             "ETag": ETAG}, stream=httpx.ByteStream(SYNTH[lo:hi+1]))

    with httpx.Client(transport=httpx.MockTransport(serwer)) as klient:
        pobierz_prefiks(klient, zrodlo, dane, lambda _: None)
    assert poczatki[0] == 4 and len(poczatki) > 1
    assert zrodlo.read_bytes() == SYNTH


def test_pelna_odpowiedz_serwera_nie_jest_zapisywana(tmp_path):
    zrodlo = tmp_path / "prefiks"
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=SYNTH))) as klient:
        with pytest.raises(ValueError, match="oczekiwanego zakresu"):
            pobierz_prefiks(klient, zrodlo, manifest(SYNTH), lambda _: None)
    assert not zrodlo.exists()


def test_paczka_zachowuje_bajty_segmentow_i_odrzuca_inny_odcisk(tmp_path):
    segment = gzip.compress(b'{"syntetyczny":true}\n')
    nazwa = "./2099-01-01/data-test.jsonl.gz"
    plik, cel = tmp_path / "zrodlo.tgz", tmp_path / "paczka.tgz"
    with tarfile.open(plik, "w:gz") as t:
        m = tarfile.TarInfo(nazwa)
        m.size = len(segment)
        t.addfile(m, BytesIO(segment))
    segmenty = {nazwa: hashlib.sha256(segment).hexdigest()}
    utworz_pakiet(plik, cel, segmenty)
    assert poprawny_pakiet(cel, segmenty)
    with tarfile.open(cel, "r:gz") as t:
        with t.extractfile(nazwa) as dane:
            assert dane.read() == segment
    assert not poprawny_pakiet(cel, {nazwa: "0" * 64})
