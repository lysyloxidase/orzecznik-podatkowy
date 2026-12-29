"""Oryginalne sekcje, fragmenty z pozycjami i pochodzenie danych."""

from .baza import odczytaj

POLA_NAZWY = {
    "sentencja": "Sentencja", "tezy": "Tezy", "uzasadnienie": "Uzasadnienie", "odrebne": "Zdanie odrębne",
    "sad": "Sąd", "rodzaj_orzeczenia": "Rodzaj orzeczenia", "tresc_wyniku": "Rozstrzygnięcie",
    "hasla": "Hasła CBOSA", "przepisy": "Przepisy w metadanych CBOSA",
}


def miejsce(sad):
    if sad == "Naczelny Sąd Administracyjny":
        return "Warszawa"
    nazwy = {"Warszawie": "Warszawa", "Lublinie": "Lublin", "Wrocławiu": "Wrocław", "Krakowie": "Kraków",
             "Poznaniu": "Poznań", "Gdańsku": "Gdańsk", "Gliwicach": "Gliwice", "Szczecinie": "Szczecin",
             "Bydgoszczy": "Bydgoszcz", "Białymstoku": "Białystok", "Gorzowie Wielkopolskim": "Gorzów Wielkopolski",
             "Kielcach": "Kielce", "Łodzi": "Łódź", "Olsztynie": "Olsztyn", "Opolu": "Opole", "Rzeszowie": "Rzeszów"}
    siedziba = sad.split(" w ", 1)[-1] if " w " in sad else ""
    return nazwy.get(siedziba, siedziba)


def pochodzenie(rekord):
    return {k: rekord[k] for k in ("plik", "adres", "pobrano", "wydanie", "element", "wiersz", "sha")}


def szczegoly(baza, wersja):
    r = baza.execute(
        """SELECT v.*,i.plik,i.adres,i.pobrano,i.wydanie,s.sygnatura,s.wersja wersja_sprawy,
                  o.wersja=v.id aktualna
           FROM wersje v JOIN importy i ON i.id=v.import_id JOIN orzeczenia o ON o.ident=v.ident
           LEFT JOIN sprawy s ON s.sprawa=v.sprawa WHERE v.id=?""", (wersja,),
    ).fetchone()
    if not r:
        return None
    d = odczytaj(r["tresc"])
    k = baza.execute("SELECT nazwa,pomocnicza FROM kategorie WHERE wersja=? ORDER BY nazwa", (wersja,))
    rekord = {klucz: r[klucz] for klucz in ("id", "ident", "sprawa", "data", "sad", "rodzaj", "wynik", "sygnatura",
                                                     "hasla", "sklad", "aktualna", "wersja_sprawy")}
    rekord.update(siedziba=miejsce(r["sad"]), kategorie=[dict(w) for w in k], pochodzenie=pochodzenie(r),
                  przepisy=d["metadata"]["przepisy"], sekcje=d["sections"], separator=d["metadata"]["paragraph_separator"])
    return rekord


def zrodlo(baza, fragment, wersja_sprawy=None):
    f = baza.execute("SELECT * FROM fragmenty WHERE id=?", (fragment,)).fetchone()
    if not f or not (d := szczegoly(baza, f["wersja"])):
        return None
    if wersja_sprawy is not None:
        w = baza.execute("SELECT sygnatura FROM wersje_spraw WHERE id=? AND sprawa=?",
                         (wersja_sprawy, d["sprawa"])).fetchone()
        if not w:
            return None
        d["sygnatura"], d["wersja_sprawy"] = w[0], wersja_sprawy
    pole = f["pole"]
    tekst = d["sekcje"].get(pole)
    if tekst is None:
        r = baza.execute("SELECT tresc FROM wersje WHERE id=?", (f["wersja"],)).fetchone()
        tekst = odczytaj(r[0])["metadata"].get(pole, "")
    start, stop = f["poczatek"], f["koniec"]
    if tekst[start:stop] != f["tekst"]:
        return None
    d.pop("sekcje")
    return dict(d, fragment=f["id"], pole=pole, sekcja=POLA_NAZWY[pole], tekst=f["tekst"],
                przed=tekst[max(0, start - 650):start], po=tekst[stop:stop + 650], poczatek=start, koniec=stop)
