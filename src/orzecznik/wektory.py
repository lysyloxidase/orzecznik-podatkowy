"""Przyrostowe obliczanie embeddingów i wyszukiwanie na CPU."""

import heapq
import numpy as np

from .baza import blokada, polacz

POLA_WEKTOROWE = "'sentencja','tezy','uzasadnienie','odrebne'"


def uzupelnij(katalog, ollama, limit=None, tylko_z_sygnatura=False):
    model = ollama.odcisk(ollama.ustawienia.embeddingi)
    wykonano = 0
    with blokada(katalog, "embeddingi"):
        with polacz(katalog) as baza:
            stary = baza.execute("SELECT ostatni FROM postep_wektorow WHERE model=?", (model,)).fetchone()
            baza.execute(
                f"""INSERT OR IGNORE INTO kolejka_wektorow
                    SELECT ?,f.id FROM fragmenty f JOIN orzeczenia o ON o.wersja=f.wersja
                    LEFT JOIN wektory w ON w.fragment=f.id AND w.model=?
                    WHERE f.id>? AND f.pole IN ({POLA_WEKTOROWE}) AND w.fragment IS NULL""",
                (model, model, stary[0] if stary else 0),
            )
            baza.execute("INSERT OR REPLACE INTO postep_wektorow SELECT ?,COALESCE(MAX(id),0) FROM fragmenty", (model,))
        while limit is None or wykonano < limit:
            with polacz(katalog) as baza:
                sprawy = "JOIN sprawy s ON s.sprawa=o.sprawa" if tylko_z_sygnatura else ""
                partia = baza.execute(f"""SELECT f.id,f.tekst FROM kolejka_wektorow q JOIN fragmenty f ON q.fragment=f.id
                                          JOIN orzeczenia o ON o.wersja=f.wersja {sprawy}
                                          WHERE q.model=? ORDER BY q.fragment LIMIT ?""",
                                     (model, min(32, limit - wykonano) if limit is not None else 32)).fetchall()
            if not partia:
                break
            wektory = ollama.wektory([r["tekst"] for r in partia])
            with polacz(katalog) as baza:
                for r, wektor in zip(partia, wektory, strict=True):
                    baza.execute("""INSERT OR REPLACE INTO wektory
                                    SELECT f.id,?,? FROM fragmenty f JOIN orzeczenia o ON o.wersja=f.wersja WHERE f.id=?""",
                                 (model, np.asarray(wektor, dtype="<f4").tobytes(), r["id"]))
                    baza.execute("DELETE FROM kolejka_wektorow WHERE model=? AND fragment=?", (model, r["id"]))
            wykonano += len(partia)
    return wykonano


def ranking(baza, model, wektor, warunki, parametry, limit):
    rows = baza.execute(
        f"""SELECT w.fragment,w.wektor FROM wektory w
            JOIN fragmenty f ON f.id=w.fragment JOIN orzeczenia o ON o.wersja=f.wersja
            LEFT JOIN sprawy s ON s.sprawa=o.sprawa WHERE w.model=? {warunki}""", (model, *parametry),
    )
    sterta = []
    while partia := rows.fetchmany(384):
        zgodne = [r for r in partia if len(r[1]) == wektor.size * 4]
        if not zgodne:
            continue
        macierz = np.frombuffer(b"".join(r[1] for r in zgodne), dtype="<f4").reshape(-1, wektor.size)
        for r, ocena in zip(zgodne, macierz @ wektor, strict=True):
            element = (float(ocena), r[0])
            if len(sterta) < limit:
                heapq.heappush(sterta, element)
            elif element > sterta[0]:
                heapq.heapreplace(sterta, element)
    return [(fid, wynik) for wynik, fid in sorted(sterta, reverse=True)]
