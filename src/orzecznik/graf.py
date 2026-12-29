"""Relacje CBOSA oraz ograniczona ekspansja z dokumentów startowych."""

from .tekst import SYGNATURA, slowa
from .zrodla import pochodzenie

CYTOWANIA = ("powolanie", "wzmianka", "powiazanie_cbosa")
RODZAJE = {
    "powolanie": "Powołanie według tekstu", "wzmianka": "Wzmianka o sygnaturze",
    "powiazanie_cbosa": "Powiązanie w CBOSA", "przepis": "Przepis",
    "hasla": "Hasła CBOSA", "sad": "Sąd", "rodzaj_orzeczenia": "Rodzaj orzeczenia", "tresc_wyniku": "Rozstrzygnięcie",
}


def wychodzace(baza, wersja, limit=80):
    return baza.execute(
        """SELECT r.*,o.wersja cel_wersja,o.data cel_data,o.sad cel_sad,s.sygnatura cel_sygnatura
           FROM relacje r LEFT JOIN sprawy s ON s.klucz=r.cel AND r.typ IN ('powolanie','wzmianka','powiazanie_cbosa')
           LEFT JOIN orzeczenia o ON o.sprawa=s.sprawa AND o.wersja != r.wersja
           WHERE r.wersja=? ORDER BY CASE r.typ WHEN 'powolanie' THEN 0 WHEN 'powiazanie_cbosa' THEN 1
                              WHEN 'przepis' THEN 2 WHEN 'wzmianka' THEN 3 ELSE 4 END,r.id,o.data DESC LIMIT ?""",
        (wersja, limit),
    ).fetchall()


def przychodzace(baza, wersja, limit=30):
    return baza.execute(
        """SELECT r.*,o.wersja cel_wersja,o.data cel_data,o.sad cel_sad,s.sygnatura cel_sygnatura
           FROM orzeczenia punkt JOIN sprawy p ON p.sprawa=punkt.sprawa
           JOIN relacje r ON r.cel=p.klucz AND r.typ IN ('powolanie','wzmianka','powiazanie_cbosa')
           JOIN orzeczenia o ON o.wersja=r.wersja AND o.wersja != punkt.wersja
           LEFT JOIN sprawy s ON s.sprawa=o.sprawa
           WHERE punkt.wersja=? ORDER BY o.data DESC LIMIT ?""", (wersja, limit),
    ).fetchall()


def widok(baza, wersja):
    wynik = []
    for kierunek, relacje in (("do", wychodzace(baza, wersja)), ("z", przychodzace(baza, wersja))):
        for r in relacje:
            wpis = dict(r, kierunek=kierunek, nazwa=RODZAJE[r["typ"]])
            if r["wersja_sprawy"]:
                z = baza.execute(
                    """SELECT v.element,v.wiersz,v.sha,i.plik,i.adres,i.pobrano,i.wydanie,v.sygnatura,v.sad
                       FROM wersje_spraw v JOIN importy i ON i.id=v.import_id WHERE v.id=?""",
                    (r["wersja_sprawy"],),
                ).fetchone()
                wpis["pochodzenie"] = pochodzenie(z)
                wpis["sygnatura_zrodla"] = z["sygnatura"]
            wynik.append(wpis)
    return wynik


def rozszerz(baza, ziarna, pytanie, warunki, parametry):
    kandydaci = {}
    uzyte = {r["wersja"] for r in ziarna}
    terminy = set(slowa(SYGNATURA.sub(" ", pytanie)))
    for ziarno in ziarna[:6]:
        wersja = ziarno["wersja"]
        relacje = [*wychodzace(baza, wersja, 45), *przychodzace(baza, wersja, 15)]
        sasiedzi = {}
        for r in relacje:
            if r["cel_wersja"]:
                sasiedzi.setdefault(r["cel_wersja"], (r["id"], r["typ"]))
            if r["typ"] == "przepis" and terminy:
                for sas in baza.execute(
                    """SELECT DISTINCT r.wersja FROM relacje r JOIN orzeczenia o ON o.wersja=r.wersja
                       WHERE r.typ='przepis' AND r.cel=? AND r.wersja!=? ORDER BY r.wersja DESC LIMIT 5""",
                    (r["cel"], wersja),
                ):
                    sasiedzi.setdefault(sas[0], (r["id"], "wspolny_przepis"))
        for sas, slad in list(sasiedzi.items())[:24]:
            if sas in kandydaci or (sas in uzyte and slad[1] == "wspolny_przepis"):
                continue
            wiersze = baza.execute(
                f"""SELECT f.id,f.tekst,f.pole FROM fragmenty f JOIN orzeczenia o ON f.wersja=o.wersja
                    LEFT JOIN sprawy s ON s.sprawa=o.sprawa
                    WHERE o.wersja=? AND f.pole IN ('tezy','uzasadnienie','sentencja') {warunki}
                    ORDER BY CASE f.pole WHEN 'tezy' THEN 0 WHEN 'uzasadnienie' THEN 1 ELSE 2 END,f.id LIMIT 120""",
                (sas, *parametry),
            )
            trafienia = [(len(terminy.intersection(slowa(r["tekst"]))), r["id"]) for r in wiersze]
            if trafienia:
                slow, fid = max(trafienia)
                potrzebne = 2 if slad[1] == "wspolny_przepis" else 1
                if slow >= potrzebne or slad[1] in ("powolanie", "powiazanie_cbosa"):
                    kandydaci[sas] = (fid, slow, slad)
    return sorted(kandydaci.values(), key=lambda k: (-k[1], k[2][1] == "wspolny_przepis", k[0]))

def powolania_w_okolicy(baza, wersja):
    """Liczby dokumentów powołujących sygnatury w bieżącym otoczeniu."""
    relacje = [*wychodzace(baza, wersja, 45), *przychodzace(baza, wersja, 25)]
    cele = {wersja, *(r["cel_wersja"] for r in relacje if r["cel_wersja"])}
    podsumowanie = []
    for cel in sorted(cele):
        r = baza.execute(
            """SELECT s.sygnatura,COUNT(DISTINCT r.wersja) powolania FROM orzeczenia o
               JOIN sprawy s ON o.sprawa=s.sprawa
               JOIN relacje r ON r.cel=s.klucz AND r.typ='powolanie'
               JOIN orzeczenia cytujace ON cytujace.wersja=r.wersja AND cytujace.sprawa != s.sprawa
               WHERE o.wersja=? GROUP BY s.sygnatura""", (cel,),
        ).fetchone()
        if r:
            podsumowanie.append(dict(r, wersja=cel))
    return sorted(podsumowanie, key=lambda r: (-r["powolania"], r["sygnatura"]))[:10]
