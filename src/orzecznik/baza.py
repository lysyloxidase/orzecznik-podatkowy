"""Połączenia z bazami, krótkie transakcje i blokady procesów."""

import json
import os
import sqlite3
import zlib
from contextlib import contextmanager
from pathlib import Path

SCHEMAT = Path(__file__).with_name("schemat.sql").read_text(encoding="utf-8")

PRYWATNE = """
CREATE TABLE IF NOT EXISTS sprawy (id INTEGER PRIMARY KEY, nazwa TEXT NOT NULL, notatka TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS analizy (
  id INTEGER PRIMARY KEY, sprawa INTEGER NOT NULL REFERENCES sprawy(id) ON DELETE CASCADE,
  pytanie TEXT NOT NULL, wynik TEXT NOT NULL, data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS historia (id INTEGER PRIMARY KEY, pytanie TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS obserwacje (
  id INTEGER PRIMARY KEY, nazwa TEXT NOT NULL, pytanie TEXT NOT NULL, filtry TEXT NOT NULL,
  sprawa INTEGER REFERENCES sprawy(id) ON DELETE CASCADE, od_importu INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS powiadomienia (
  obserwacja INTEGER NOT NULL REFERENCES obserwacje(id) ON DELETE CASCADE,
  import_id INTEGER NOT NULL, ident TEXT NOT NULL, sygnatura TEXT NOT NULL, data TEXT NOT NULL,
  PRIMARY KEY(obserwacja, import_id, ident)
);
"""


@contextmanager
def polacz(katalog, prywatne=False):
    sciezka = katalog / ("sprawy.sqlite3" if prywatne else "cbosa.sqlite3")
    baza = sqlite3.connect(sciezka, timeout=20)
    try:
        baza.row_factory = sqlite3.Row
        baza.execute("PRAGMA foreign_keys=ON")
        if prywatne:
            baza.execute("PRAGMA secure_delete=ON")
        with baza:
            yield baza
    finally:
        baza.close()


def przygotuj(katalog):
    for prywatne, schemat in ((False, SCHEMAT), (True, PRYWATNE)):
        with polacz(katalog, prywatne) as baza:
            baza.execute("PRAGMA journal_mode=WAL")
            baza.executescript(schemat)


def zapakuj(tekst):
    return zlib.compress(tekst, level=3)


def odczytaj(blob):
    return json.loads(zlib.decompress(blob))


class Zajete(RuntimeError):
    """Inny proces wykonuje już tę operację."""


@contextmanager
def blokada(katalog, nazwa):
    with (katalog / (nazwa + ".lock")).open("a+b") as plik:
        plik.seek(0, 2)
        if plik.tell() == 0:
            plik.write(b"0")
            plik.flush()
        plik.seek(0)
        if os.name == "nt":
            import msvcrt
            try:
                msvcrt.locking(plik.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise Zajete("Operacja jest już wykonywana.") from None
        else:
            import fcntl
            try:
                fcntl.flock(plik, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Zajete("Operacja jest już wykonywana.") from None
        yield
