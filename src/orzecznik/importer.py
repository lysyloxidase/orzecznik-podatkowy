"""Strumieniowy import spraw i orzeczeń z eksportu NSA."""

from datetime import date, datetime
import gzip
import sqlite3
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
from urllib.parse import urlsplit

from .baza import blokada, odczytaj, polacz, zapakuj
from .tekst import SYGNATURA, kategorie, klucz_sygnatury, zakresy, uprosc
from .ustawienia import NSA, teraz

LIMIT_WIERSZA = 32 * 1024**2
LIMIT_ELEMENTU = 512 * 1024**2
POLA = ("sentencja", "tezy", "uzasadnienie", "odrebne")
DODATKOWE = ("sad", "rodzaj_orzeczenia", "tresc_wyniku", "hasla", "przepisy")
ID = re.compile(r"[A-Za-z0-9._:-]{1,150}")


def adres_nsa(adres):
    try:
        czesci = urlsplit(adres)
        return (czesci.scheme == "https" and czesci.netloc == "baza-orzeczenia.nsa.gov.pl"
                and czesci.path.startswith("/") and not czesci.query and not czesci.fragment)
    except ValueError:
        return False


def format_daty(tekst):
    if not isinstance(tekst, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", tekst):
        raise ValueError("Oczekiwano daty w formacie RRRR-MM-DD.")
    return date.fromisoformat(tekst).isoformat()


def suma(pliku):
    with pliku.open("rb") as wejscie:
        return hashlib.file_digest(wejscie, "sha256").hexdigest()


def odpowiednie_pole(obiekt, pole, limit, dopusc_brak=False):
    if pole not in obiekt:
        raise ValueError(f"Brak pola CBOSA „{pole}”.")
    wartosc = obiekt.get(pole)
    if wartosc is None and dopusc_brak:
        return ""
    if not isinstance(wartosc, str) or "\x00" in wartosc or len(wartosc) > limit:
        raise ValueError(f"Niepoprawne pole CBOSA „{pole}”.")
    return wartosc


def waliduj(dane):
    if not isinstance(dane, dict):
        raise ValueError("Rekord CBOSA musi być obiektem JSON.")
    if set(dane) == {"numer"}:
        numer = dane["numer"]
        if not isinstance(numer, str) or not ID.fullmatch(numer):
            raise ValueError("Niepoprawny numer wycofanego orzeczenia.")
        return "d", "orzeczenie:" + numer
    if "id" not in dane:
        sprawa = odpowiednie_pole(dane, "sprawa", 150)
        for pole in ("sygnatura", "sad", "symbole", "przedmioty", "rodzaj_organu", "sygn_powiazane"):
            odpowiednie_pole(dane, pole, LIMIT_WIERSZA, pole == "sad")
        if dane.get("data_wplywu") is not None:
            odpowiednie_pole(dane, "data_wplywu", 40)
        if ID.fullmatch(sprawa) and dane["sygnatura"].strip():
            return "s", sprawa
        raise ValueError("Brak identyfikatora, sądu lub sygnatury sprawy.")
    m, sekcje = dane.get("metadata"), dane.get("sections")
    if not isinstance(m, dict) or not isinstance(sekcje, dict):
        raise ValueError("Brak metadanych lub sekcji orzeczenia.")
    numer = odpowiednie_pole(m, "numer", 150)
    sprawa = odpowiednie_pole(m, "sprawa", 150)
    ident = dane["id"]
    if not ID.fullmatch(numer) or not ID.fullmatch(sprawa) or ident != "orzeczenie:" + numer:
        raise ValueError("Identyfikator orzeczenia jest niezgodny z jego numerem.")
    format_daty(m.get("data_orzeczenia"))
    for pole in (*DODATKOWE, "sedziowie", "paragraph_separator"):
        odpowiednie_pole(m, pole, LIMIT_WIERSZA if pole != "paragraph_separator" else 10, True)
    if m["sad"] is not None and not m["sad"].strip():
        raise ValueError("Brak oznaczenia sądu.")
    for pole in POLA:
        odpowiednie_pole(sekcje, pole, LIMIT_WIERSZA, True)
    return "o", ident


def wiersze(wejscie, element):
    i = 0
    while linia := wejscie.readline(LIMIT_WIERSZA + 1):
        i += 1
        if len(linia) > LIMIT_WIERSZA:
            raise ValueError(f"Rekord {i} przekracza dozwolony rozmiar.")
        if linia.strip():
            yield element, i, linia.rstrip(b"\r\n")


def rekordy(plik):
    nazwa = plik.name.lower()
    if nazwa.endswith((".tgz", ".tar.gz")):
        liczba = 0
        with gzip.open(plik, "rb") as gzip_zew, tarfile.open(fileobj=gzip_zew, mode="r|") as tar:
            for element in tar:
                sciezka = PurePosixPath(element.name)
                if sciezka.is_absolute() or ".." in sciezka.parts or "\\" in element.name:
                    raise ValueError("Niedozwolona ścieżka w archiwum.")
                if element.isdir():
                    continue
                if not element.isfile() or not element.name.endswith(".jsonl.gz") or element.size > LIMIT_ELEMENTU:
                    raise ValueError("Nieobsługiwany element archiwum NSA.")
                with tar.extractfile(element) as zawartosc, gzip.GzipFile(fileobj=zawartosc) as czytnik:
                    yield from wiersze(czytnik, element.name)
                liczba += 1
            while gzip_zew.read(1024 * 1024):
                pass
        if not liczba:
            raise ValueError("Archiwum nie zawiera żadnych części JSONL.GZ.")
    elif nazwa.endswith((".jsonl.gz", ".jsonl")):
        otworz = gzip.open if nazwa.endswith(".gz") else open
        with otworz(plik, "rb") as czytnik:
            yield from wiersze(czytnik, plik.name)
    else:
        raise ValueError("Obsługiwane pliki NSA to TGZ, TAR.GZ, JSONL.GZ i JSONL.")


def _odrzuc_stala(_):
    raise ValueError("Niedozwolona stała JSON.")


def przetworz(pozycja, element, nr, linia):
    try:
        dane = json.loads(linia.decode("utf-8"), parse_constant=_odrzuc_stala)
        typ, ident = waliduj(dane)
        kanoniczny = json.dumps(dane, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        return typ, ident, hashlib.sha256(kanoniczny).hexdigest(), element, nr, zapakuj(linia)
    except (ValueError, RecursionError):
        raise ValueError(f"Nierozpoznany lub uszkodzony rekord CBOSA (rekord {pozycja}, wiersz {nr}).") from None


def zapisz_partie(baza, import_id, partia, pozycja):
    for typ, ident, sha, element, nr, tekst in partia:
        wynik = baza.execute(
            """INSERT INTO kolejka VALUES (?,?,?,?,?,?,?)
               ON CONFLICT(import_id,typ,ident) DO UPDATE SET sha=excluded.sha
               WHERE kolejka.sha=excluded.sha""",
            (import_id, typ, ident, sha, element, nr, tekst),
        )
        if not wynik.rowcount:
            raise ValueError("W jednym pliku występują sprzeczne wersje tego samego identyfikatora.")
    baza.execute("UPDATE importy SET odczytano=? WHERE id=?", (pozycja, import_id))


def dodaj_relacje(baza, wersja, fragment, sprawa, typ, cel, etykieta, cytat):
    baza.execute("INSERT INTO relacje(wersja,fragment,wersja_sprawy,typ,cel,etykieta,cytat) VALUES (?,?,?,?,?,?,?)",
                 (wersja, fragment, sprawa, typ, cel, etykieta, cytat))


def indeksuj(baza, wersja, dane, sprawa):
    m = dane["metadata"]
    pozycje = []
    for pole, wartosc in (*dane["sections"].items(), *((p, m[p]) for p in DODATKOWE)):
        if pole not in (*POLA, *DODATKOWE):
            continue
        if pole in DODATKOWE and wartosc:
            if pole != "przepisy":
                fragmenty = [(0, len(wartosc), wartosc)]
            else:
                fragmenty = zakresy(wartosc, "~", 32768)
        else:
            fragmenty = zakresy(wartosc, m["paragraph_separator"])
        for poczatek, koniec, tekst in fragmenty:
            fid = baza.execute("INSERT INTO fragmenty(wersja,pole,poczatek,koniec,tekst) VALUES (?,?,?,?,?)",
                               (wersja, pole, poczatek, koniec, tekst)).lastrowid
            pozycje.append((fid, pole, tekst))
            if pole in ("sad", "rodzaj_orzeczenia", "tresc_wyniku", "hasla"):
                dodaj_relacje(baza, wersja, fid, None, pole, uprosc(tekst), tekst, tekst)
            if pole == "przepisy":
                skladowe = tekst.split("^")
                if len(skladowe) == 5 and skladowe[0] and skladowe[1]:
                    cel = uprosc(" ".join(skladowe[0].split()) + " | " + " ".join(skladowe[1].split()))
                    dodaj_relacje(baza, wersja, fid, None, "przepis", cel, f"{skladowe[0]} · {skladowe[1]}", tekst)
            if pole in POLA:
                for dop in SYGNATURA.finditer(tekst):
                    prefiks = tekst[max(0, dop.start() - 115):dop.start()]
                    typ = "powolanie" if re.search(r"\b(?:wyrok\w*|postanowieni\w*|uchwał\w*)\b", prefiks, re.I) else "wzmianka"
                    cytat = tekst[max(0, dop.start() - 115):min(len(tekst), dop.end() + 85)]
                    dodaj_relacje(baza, wersja, fid, None, typ, klucz_sygnatury(dop[0]), dop[0], cytat)
    ponow_metadane(baza, wersja, m, sprawa, pozycje, True)


def ponow_metadane(baza, wersja, m, sprawa, fragmenty=None, nowa=False):
    nr, dane = sprawa if sprawa else (None, {})
    if not nowa:
        baza.execute("DELETE FROM kategorie WHERE wersja=?", (wersja,))
        baza.execute("DELETE FROM relacje WHERE wersja=? AND wersja_sprawy IS NOT NULL", (wersja,))
        fragmenty = baza.execute("SELECT id,pole,tekst FROM fragmenty WHERE wersja=?", (wersja,))
    opisy = " ".join((dane.get("sygnatura", ""), dane.get("symbole", ""), dane.get("przedmioty", ""), m["hasla"], m["sad"]))
    for nazwa, pomocnicza in kategorie(m, dane):
        baza.execute("INSERT INTO kategorie VALUES (?,?,?)", (wersja, nazwa, pomocnicza))
    for fid, pole, tekst in fragmenty:
        if pole in POLA or pole == "przepisy":
            if not nowa:
                baza.execute("DELETE FROM pelnotekst WHERE rowid=?", (fid,))
            baza.execute("INSERT INTO pelnotekst(rowid,tekst,metadane) VALUES (?,?,?)", (fid, uprosc(tekst), uprosc(opisy)))
    if nr:
        for dop in SYGNATURA.finditer(dane["sygn_powiazane"]):
            dodaj_relacje(baza, wersja, None, nr, "powiazanie_cbosa", klucz_sygnatury(dop[0]), dop[0], dop[0])


def stan_sprawy(baza, ident):
    rekord = baza.execute("""SELECT v.id,v.tresc FROM sprawy s JOIN wersje_spraw v ON v.id=s.wersja
                            WHERE s.sprawa=?""", (ident,)).fetchone()
    return (rekord["id"], odczytaj(rekord["tresc"])) if rekord else None


def mozna_zastapic(baza, typ, ident, aktualny, sha, wydanie):
    rekord = baza.execute("SELECT sha,wydanie FROM daty_zrodel WHERE typ=? AND ident=?", (typ, ident)).fetchone()
    if not rekord and aktualny:
        tabela = "wersje_spraw" if typ == "s" else "wersje"
        rekord = baza.execute(f"SELECT v.sha,i.wydanie FROM {tabela} v JOIN importy i ON i.id=v.import_id WHERE v.id=?",
                              (aktualny,)).fetchone()
    if rekord and wydanie < rekord["wydanie"]:
        return False
    if rekord and wydanie == rekord["wydanie"] and sha != rekord["sha"]:
        raise ValueError("Konflikt treści dla jednego identyfikatora i tej samej daty wydania.")
    baza.execute("INSERT OR REPLACE INTO daty_zrodel VALUES (?,?,?,?)", (typ, ident, wydanie, sha))
    return not rekord or sha != rekord["sha"]


def zatwierdz(baza, import_id, wydanie, etap=None):
    nowe = korekty = sprawy = 0
    for pozycja, (typ, ident, sha, element, nr, blob) in enumerate(baza.execute(
        "SELECT typ,ident,sha,element,wiersz,tresc FROM kolejka WHERE import_id=? ORDER BY typ DESC,ident", (import_id,),
    ), 1):
        if etap and pozycja % 10000 == 0:
            etap(f"Indeksowanie rekordów NSA: {pozycja}.")
        dane = odczytaj(blob)
        if typ == "d":
            wiersz = baza.execute("SELECT wersja FROM orzeczenia WHERE ident=?", (ident,)).fetchone()
            stara = wiersz[0] if wiersz else None
            if not mozna_zastapic(baza, "o", ident, stara, sha, wydanie):
                continue
            if stara:
                baza.execute("DELETE FROM pelnotekst WHERE rowid IN (SELECT id FROM fragmenty WHERE wersja=?)", (stara,))
                baza.execute("DELETE FROM wektory WHERE fragment IN (SELECT id FROM fragmenty WHERE wersja=?)", (stara,))
                baza.execute("DELETE FROM kolejka_wektorow WHERE fragment IN (SELECT id FROM fragmenty WHERE wersja=?)", (stara,))
                baza.execute("DELETE FROM orzeczenia WHERE ident=?", (ident,))
                korekty += 1
            continue
        if typ == "s":
            wiersz = baza.execute("SELECT wersja FROM sprawy WHERE sprawa=?", (ident,)).fetchone()
            if not mozna_zastapic(baza, typ, ident, wiersz[0] if wiersz else None, sha, wydanie):
                continue
            wersja = baza.execute("INSERT INTO wersje_spraw(sprawa,sygnatura,sad,import_id,element,wiersz,sha,tresc) VALUES (?,?,?,?,?,?,?,?)",
                                  (ident, dane["sygnatura"], dane["sad"] or "", import_id, element, nr, sha, blob)).lastrowid
            baza.execute("INSERT OR REPLACE INTO sprawy VALUES (?,?,?,?,?)",
                         (ident, dane["sygnatura"], klucz_sygnatury(dane["sygnatura"]), dane["sad"] or "", wersja))
            for o in baza.execute("SELECT v.id,v.tresc FROM orzeczenia o JOIN wersje v ON v.id=o.wersja WHERE o.sprawa=?", (ident,)):
                metadane = odczytaj(o[1])["metadata"]
                metadane = {klucz: "" if wartosc is None else wartosc for klucz, wartosc in metadane.items()}
                ponow_metadane(baza, o[0], metadane, (wersja, dane))
            sprawy += 1
            continue
        wiersz = baza.execute("SELECT wersja FROM orzeczenia WHERE ident=?", (ident,)).fetchone()
        stara = wiersz[0] if wiersz else None
        if not mozna_zastapic(baza, typ, ident, stara, sha, wydanie):
            continue
        dane["metadata"] = {klucz: "" if wartosc is None else wartosc
                             for klucz, wartosc in dane["metadata"].items()}
        dane["sections"] = {klucz: "" if wartosc is None else wartosc
                             for klucz, wartosc in dane["sections"].items()}
        m = dane["metadata"]
        pola = (m["sprawa"], m["data_orzeczenia"], m["sad"], m["rodzaj_orzeczenia"], m["tresc_wyniku"])
        wersja = baza.execute(
            """INSERT INTO wersje(ident,sprawa,data,sad,rodzaj,wynik,hasla,sklad,import_id,element,wiersz,sha,tresc)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (ident, *pola, m["hasla"], m["sedziowie"], import_id, element, nr, sha, blob),
        ).lastrowid
        if stara:
            baza.execute("DELETE FROM pelnotekst WHERE rowid IN (SELECT id FROM fragmenty WHERE wersja=?)", (stara,))
            korekty += 1
        else:
            nowe += 1
        baza.execute("INSERT OR REPLACE INTO orzeczenia VALUES (?,?,?,?,?,?,?)", (ident, pola[0], wersja, *pola[1:]))
        indeksuj(baza, wersja, dane, stan_sprawy(baza, pola[0]))
        if stara:
            baza.execute(
                """INSERT OR IGNORE INTO wektory
                   SELECT nowy.id,w.model,w.wektor FROM fragmenty nowy JOIN fragmenty stary
                      ON stary.wersja=? AND stary.tekst=nowy.tekst AND stary.pole=nowy.pole
                   JOIN wektory w ON w.fragment=stary.id WHERE nowy.wersja=?""",
                (stara, wersja),
            )
            baza.execute("DELETE FROM wektory WHERE fragment IN (SELECT id FROM fragmenty WHERE wersja=?)", (stara,))
            baza.execute("DELETE FROM kolejka_wektorow WHERE fragment IN (SELECT id FROM fragmenty WHERE wersja=?)", (stara,))
    baza.execute("DELETE FROM kolejka WHERE import_id=?", (import_id,))
    baza.execute("UPDATE importy SET status='zakończony',zakonczono=?,nowe=?,korekty=?,sprawy=?,blad=NULL WHERE id=?",
                 (teraz(), nowe, korekty, sprawy, import_id))


def importuj(katalog, plik, wydanie, adres=NSA, pobrano=None, etag="", etap=None):
    plik = Path(plik)
    format_daty(wydanie)
    if pobrano is not None:
        pobrano = datetime.fromisoformat(pobrano).isoformat()
    if not adres_nsa(adres):
        raise ValueError("Wymagany jest oficjalny adres źródła NSA.")
    with blokada(katalog, "import"):
        before = plik.stat()
        sha = suma(plik)
        with polacz(katalog) as baza:
            r = baza.execute("SELECT * FROM importy WHERE sha=?", (sha,)).fetchone()
            if r and r["status"] == "zakończony":
                return dict(r)
            if r and r["wydanie"] != wydanie:
                raise ValueError("Data wydania nie odpowiada rozpoczętemu importowi tego pliku.")
            if r:
                iid, wznow = r["id"], r["odczytano"]
                baza.execute("UPDATE importy SET status='w toku',blad=NULL WHERE id=?", (iid,))
            else:
                iid = baza.execute(
                    "INSERT INTO importy(plik,adres,sha,wydanie,pobrano,etag,rozpoczeto) VALUES (?,?,?,?,?,?,?)",
                    (plik.name, adres, sha, wydanie, pobrano or teraz(), etag, teraz()),
                ).lastrowid
                wznow = 0
        try:
            partia, pozycja = [], 0
            for pozycja, (element, nr, linia) in enumerate(rekordy(plik), 1):
                if pozycja <= wznow:
                    continue
                partia.append(przetworz(pozycja, element, nr, linia))
                if etap and pozycja % 10000 == 0:
                    etap(f"Odczytano rekordów NSA: {pozycja}.")
                if len(partia) == 100 or sum(len(rekord[-1]) for rekord in partia) >= 16 * 1024**2:
                    with polacz(katalog) as baza:
                        zapisz_partie(baza, iid, partia, pozycja)
                    partia.clear()
            after = plik.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or not pozycja:
                raise ValueError("Plik jest pusty lub zmienił się podczas importu.")
            with polacz(katalog) as baza:
                if partia:
                    zapisz_partie(baza, iid, partia, pozycja)
                zatwierdz(baza, iid, wydanie, etap)
                return dict(baza.execute("SELECT * FROM importy WHERE id=?", (iid,)).fetchone())
        except (OSError, EOFError, tarfile.TarError, ValueError, UnicodeError, sqlite3.Error) as blad:
            opis = str(blad) if type(blad) is ValueError else "Przerwane odczytywanie danych lub uszkodzone archiwum."
            with polacz(katalog) as baza:
                baza.execute("UPDATE importy SET status='błąd',blad=? WHERE id=?", (opis, iid))
            raise ValueError(opis) from None
