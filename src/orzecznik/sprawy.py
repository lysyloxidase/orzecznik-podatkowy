"""Zapis analiz, monitoring, eksport i kopie zapasowe danych lokalnych."""

import json
import sqlite3

from .graf import przychodzace, wychodzace

from .baza import polacz
from .ustawienia import teraz
from .wyszukiwanie import Filtry, ZMIANA, szukaj


def zrodla_sprawy(cbosa, prywatna, sprawa):
    if not sprawa:
        return set()
    identyfikatory = set()
    for r in prywatna.execute("SELECT wynik FROM analizy WHERE sprawa=? ORDER BY id DESC LIMIT 20", (sprawa,)):
        identyfikatory.update(d["ident"] for d in json.loads(r[0]).get("dowody", []) if d.get("ident"))
    powiazania = set()
    for ident in sorted(identyfikatory)[:60]:
        r = cbosa.execute("SELECT wersja FROM orzeczenia WHERE ident=?", (ident,)).fetchone()
        if r:
            relacje = [*wychodzace(cbosa, r[0], 24), *przychodzace(cbosa, r[0], 24)]
            powiazania.update(e["cel_wersja"] for e in relacje if e["cel_wersja"])
    return powiazania


def monitoring(katalog):
    with polacz(katalog) as cbosa:
        maks = cbosa.execute("SELECT COALESCE(MAX(id),0) FROM importy WHERE status='zakończony'").fetchone()[0]
        with polacz(katalog, True) as baza:
            baza.execute("BEGIN IMMEDIATE")
            for obs in baza.execute("SELECT * FROM obserwacje WHERE od_importu < ?", (maks,)).fetchall():
                filtry = Filtry.model_validate_json(obs["filtry"])
                # Wyszukiwanie tekstowe przy aktualizacji jest dostępne bez modeli.
                wyniki, _ = szukaj(cbosa, obs["pytanie"], filtry, tryb="pelnotekstowe", limit=60,
                                   tylko_z_sygnatura=True, rozszerzenie=True, po_imporcie=obs["od_importu"])
                wersje = {r["wersja"] for r in wyniki}
                wersje.update(zrodla_sprawy(cbosa, baza, obs["sprawa"]))
                warunki, parametry = filtry.sql(tylko_z_sygnatura=True)
                for wersja in wersje:
                    wynik = cbosa.execute(
                        f"""SELECT {ZMIANA},o.ident,s.sygnatura FROM orzeczenia o JOIN wersje v ON v.id=o.wersja
                            LEFT JOIN sprawy s ON s.sprawa=o.sprawa LEFT JOIN wersje_spraw ws ON ws.id=s.wersja
                            WHERE o.wersja=? AND {ZMIANA}>? {warunki}""",
                        (wersja, obs["od_importu"], *parametry),
                    ).fetchone()
                    if wynik:
                        baza.execute("INSERT OR IGNORE INTO powiadomienia VALUES (?,?,?,?,?)",
                                     (obs["id"], *wynik, teraz()))
                baza.execute("UPDATE obserwacje SET od_importu=? WHERE id=?", (maks, obs["id"]))
            return baza.execute("SELECT COUNT(*) FROM powiadomienia").fetchone()[0]


def eksport(pytanie, wynik):
    linie = ["# Orzecznik Podatkowy", "", pytanie, "", "Źródło danych: CBOSA, Naczelny Sąd Administracyjny.", ""]
    for sekcja in wynik["sekcje"]:
        linie.extend(("## " + sekcja["nazwa"], ""))
        for zd in sekcja["zdania"]:
            cytowania = "".join(f"[{n}]" for n in zd["referencje"])
            cytat = "„" + zd["zdanie"] + "”" if zd["cytat_doslowny"] else zd["zdanie"]
            synteza = zd.get("synteza_ai", not zd["cytat_doslowny"] and zd["rola"] != "Rozstrzygnięcie z metadanych CBOSA")
            rola = f"Synteza AI · {zd['rola']}" if synteza else zd["rola"]
            linie.extend((f"{rola} · {cytat} {cytowania}", ""))
    linie.extend(wynik["komunikaty"])
    linie.extend(("", "## Materiał źródłowy", ""))
    for d in wynik["dowody"]:
        p = d["pochodzenie"]
        linie.append(f"[{d['numer']}] {d['sygnatura']} · {d['sad']} · {d['siedziba']} · {d['data']}")
        linie.append(f"{d['sekcja']} · {d['ident']} · {p['plik']} · {p['element']} / {p['wiersz']}")
        linie.extend((f"Pobrano {p['pobrano']} · {p['adres']}", "", f"„{d['cytat']}”", ""))
    return "\n".join(linie)


def kopia(katalog, cel, wraz_z_cbosa=False):
    cel = cel.expanduser().resolve()
    if any((p / ".git").exists() for p in (cel, *cel.parents)):
        raise ValueError("Kopia bazy musi znajdować się poza repozytorium Git.")
    cel.mkdir(parents=True, exist_ok=False, mode=0o700)
    for prywatne in ([True, False] if wraz_z_cbosa else [True]):
        nazwa = "sprawy.sqlite3" if prywatne else "cbosa.sqlite3"
        with polacz(katalog, prywatne) as baza:
            dst = sqlite3.connect(cel / nazwa)
            try:
                baza.backup(dst)
                if dst.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise RuntimeError("Kontrola integralności kopii nie powiodła się.")
            finally:
                dst.close()
    return cel


def raport_monitoringu(baza):
    linie = ["# Monitoring CBOSA", "", "Raport lokalny · " + teraz(), ""]
    for r in baza.execute(
        """SELECT o.nazwa,p.sygnatura,p.ident,p.data FROM powiadomienia p
           JOIN obserwacje o ON o.id=p.obserwacja ORDER BY p.data DESC""",
    ):
        linie.append(f"- {r['nazwa']} · {r['sygnatura']} · {r['ident']} · {r['data']}")
    return "\n".join(linie) + "\n"
