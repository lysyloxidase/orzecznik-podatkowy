from math import isclose

from orzecznik.ewaluacja import metryki


def test_metryki_z_ustalonym_rankingiem():
    oceny = {"trafne": 1, "bardzo_trafne": 2}
    wynik = metryki(["nietrafne", "trafne", "bardzo_trafne"], oceny, 2)
    assert wynik["recall"] == wynik["precision"] == wynik["mrr"] == .5
    assert isclose(wynik["ndcg"], .17376534287144)
