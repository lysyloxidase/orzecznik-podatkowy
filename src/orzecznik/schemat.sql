CREATE TABLE IF NOT EXISTS importy (
  id INTEGER PRIMARY KEY,
  plik TEXT NOT NULL, adres TEXT NOT NULL, sha TEXT UNIQUE NOT NULL, wydanie TEXT NOT NULL,
  pobrano TEXT NOT NULL, etag TEXT NOT NULL DEFAULT '',
  rozpoczeto TEXT NOT NULL, zakonczono TEXT, status TEXT NOT NULL DEFAULT 'w toku',
  odczytano INTEGER NOT NULL DEFAULT 0, nowe INTEGER NOT NULL DEFAULT 0,
  korekty INTEGER NOT NULL DEFAULT 0, sprawy INTEGER NOT NULL DEFAULT 0, blad TEXT
);
CREATE INDEX IF NOT EXISTS importy_adres ON importy(adres, etag, status);
CREATE TABLE IF NOT EXISTS kolejka (
  import_id INTEGER NOT NULL REFERENCES importy(id),
  typ TEXT NOT NULL, ident TEXT NOT NULL, sha TEXT NOT NULL,
  element TEXT NOT NULL, wiersz INTEGER NOT NULL, tresc BLOB NOT NULL,
  PRIMARY KEY(import_id, typ, ident)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS sprawy (
  sprawa TEXT PRIMARY KEY, sygnatura TEXT NOT NULL, klucz TEXT NOT NULL, sad TEXT NOT NULL,
  wersja INTEGER NOT NULL REFERENCES wersje_spraw(id)
);
CREATE INDEX IF NOT EXISTS sprawy_klucz ON sprawy(klucz);
CREATE TABLE IF NOT EXISTS wersje_spraw (
  id INTEGER PRIMARY KEY, sprawa TEXT NOT NULL, sygnatura TEXT NOT NULL, sad TEXT NOT NULL,
  import_id INTEGER NOT NULL REFERENCES importy(id), element TEXT NOT NULL, wiersz INTEGER NOT NULL,
  sha TEXT NOT NULL, tresc BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS wersje_spraw_id ON wersje_spraw(sprawa, id);
CREATE TABLE IF NOT EXISTS wersje (
  id INTEGER PRIMARY KEY, ident TEXT NOT NULL, sprawa TEXT NOT NULL,
  data TEXT NOT NULL, sad TEXT NOT NULL, rodzaj TEXT NOT NULL, wynik TEXT NOT NULL,
  hasla TEXT NOT NULL, sklad TEXT NOT NULL, import_id INTEGER NOT NULL REFERENCES importy(id),
  element TEXT NOT NULL, wiersz INTEGER NOT NULL, sha TEXT NOT NULL, tresc BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS wersje_ident ON wersje(ident, id);
CREATE TABLE IF NOT EXISTS orzeczenia (
  ident TEXT PRIMARY KEY, sprawa TEXT NOT NULL, wersja INTEGER NOT NULL UNIQUE REFERENCES wersje(id),
  data TEXT NOT NULL, sad TEXT NOT NULL, rodzaj TEXT NOT NULL, wynik TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS orzeczenia_sprawa ON orzeczenia(sprawa);
CREATE INDEX IF NOT EXISTS orzeczenia_data ON orzeczenia(data);
CREATE INDEX IF NOT EXISTS orzeczenia_sad ON orzeczenia(sad, data);
CREATE TABLE IF NOT EXISTS kategorie (
  wersja INTEGER NOT NULL REFERENCES wersje(id), nazwa TEXT NOT NULL, pomocnicza INTEGER NOT NULL,
  PRIMARY KEY(wersja, nazwa)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS kategorie_nazwa ON kategorie(nazwa, wersja);
CREATE TABLE IF NOT EXISTS fragmenty (
  id INTEGER PRIMARY KEY, wersja INTEGER NOT NULL REFERENCES wersje(id),
  pole TEXT NOT NULL, poczatek INTEGER NOT NULL, koniec INTEGER NOT NULL, tekst TEXT NOT NULL,
  UNIQUE(wersja, pole, poczatek)
);
CREATE VIRTUAL TABLE IF NOT EXISTS pelnotekst USING fts5(
  tekst, metadane, tokenize = 'unicode61 remove_diacritics 2'
);
CREATE TABLE IF NOT EXISTS relacje (
  id INTEGER PRIMARY KEY, wersja INTEGER NOT NULL REFERENCES wersje(id),
  fragment INTEGER REFERENCES fragmenty(id), wersja_sprawy INTEGER REFERENCES wersje_spraw(id),
  typ TEXT NOT NULL, cel TEXT NOT NULL, etykieta TEXT NOT NULL, cytat TEXT NOT NULL,
  CHECK ((fragment IS NULL) != (wersja_sprawy IS NULL))
);
CREATE INDEX IF NOT EXISTS relacje_zrodlo ON relacje(wersja, typ);
CREATE INDEX IF NOT EXISTS relacje_cel ON relacje(typ, cel, wersja);
CREATE TABLE IF NOT EXISTS wektory (
  fragment INTEGER NOT NULL REFERENCES fragmenty(id), model TEXT NOT NULL, wektor BLOB NOT NULL,
  PRIMARY KEY(model, fragment)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS kolejka_wektorow (
  model TEXT NOT NULL, fragment INTEGER NOT NULL REFERENCES fragmenty(id),
  PRIMARY KEY(model, fragment)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS postep_wektorow (
  model TEXT PRIMARY KEY, ostatni INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS daty_zrodel (
  typ TEXT NOT NULL, ident TEXT NOT NULL, wydanie TEXT NOT NULL, sha TEXT NOT NULL,
  PRIMARY KEY(typ, ident)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS synchronizacje (
  id INTEGER PRIMARY KEY, rozpoczeto TEXT NOT NULL, zakonczono TEXT,
  status TEXT NOT NULL, wynik TEXT
);
