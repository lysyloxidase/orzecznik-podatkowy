"""Metryki wyszukiwania z jawnymi, lokalnymi ocenami adekwatności."""

import math
import time

import psutil

from .baza import polacz
from .wyszukiwanie import Filtry, szukaj


def metryki(ranking, oceny, k):
    stopnie = [oceny.get(ident, 0) for ident in ranking[:k]]
    trafne = sum(s > 0 for s in stopnie)
    liczba_trafnych = sum(s > 0 for s in oceny.values())
    rabat = lambda s, n: (2**s - 1) / math.log2(n + 2)
    dcg = sum(rabat(s, n) for n, s in enumerate(stopnie))
    ideal = sum(rabat(s, n) for n, s in enumerate(sorted(oceny.values(), reverse=True)[:k]))
    return {"recall": trafne / liczba_trafnych if liczba_trafnych else 0,
            "precision": trafne / k,
            "mrr": next((1 / (i + 1) for i, s in enumerate(stopnie) if s > 0), 0),
            "ndcg": dcg / ideal if ideal else 0}


def ocen(katalog, pytania, k=5, ollama=None):
    if not pytania or not 1 <= k <= 60:
        raise ValueError("Ocena wymaga zestawu pytań oraz K od 1 do 60.")
    wyniki = {}
    proces = psutil.Process()
    for tryb in ("pelnotekstowe", "hybrydowe", "graf"):
        pomiary = []
        semantyka = False
        graf = False
        rss = proces.memory_info().rss
        with polacz(katalog) as baza:
            for p in pytania:
                start = time.perf_counter()
                filtry = Filtry.model_validate(p.get("filtry") or {})
                trafienia, komunikaty = szukaj(baza, p["pytanie"], filtry, ollama, tryb, k, tylko_z_sygnatura=True)
                czas = time.perf_counter() - start
                ranking = [r["ident"] for r in trafienia]
                semantyka |= any("semantyczne" in r["drogi"] for r in trafienia)
                graf |= any("graf" in r["drogi"] for r in trafienia)
                oceny = p["oceny"]
                pomiary.append(dict(metryki(ranking, oceny, k), czas_ms=1000 * czas,
                                     ranking=ranking, pytanie=p["pytanie"], komunikaty=komunikaty))
                rss = max(rss, proces.memory_info().rss)
        srednie = {n: round(sum(p[n] for p in pomiary) / len(pomiary), 4)
                   for n in ("recall", "precision", "mrr", "ndcg", "czas_ms")}
        wyniki[tryb] = {"srednie": srednie, "embeddingi_w_top_k": semantyka, "graf_w_top_k": graf,
                        "rss_mib_pomiedzy_zapytaniami": round(rss / 1024**2, 1), "pytania": pomiary}
    return {"k": k, "wyniki": wyniki}
