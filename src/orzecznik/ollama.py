"""Komunikacja z Ollama ograniczona do adresu pętli zwrotnej."""

import json
from time import monotonic

import httpx
import numpy as np


class BrakModelu(RuntimeError):
    """Model lokalny jest niedostępny lub zwrócił wadliwe dane."""


class Ollama:
    def __init__(self, ustawienia):
        self.ustawienia = ustawienia
        self.adres = f"http://127.0.0.1:{ustawienia.port_ollama}"
        self.sprawdzone = {}

    def _klient(self, limit=210):
        return httpx.Client(base_url=self.adres, timeout=httpx.Timeout(limit, connect=min(2, limit)), trust_env=False)

    def modele(self, limit=210):
        try:
            with self._klient(limit) as klient:
                return klient.get("/api/tags").raise_for_status().json()["models"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return []

    def odcisk(self, model, limit=210):
        if model in self.sprawdzone:
            return self.sprawdzone[model]
        if not model or "cloud" in model.lower():
            raise BrakModelu("Wymagany jest model lokalny.")
        termin = monotonic() + limit
        etykiety = (model, model + ":latest")
        for r in self.modele(limit):
            if r.get("name") in etykiety and r.get("size", 0) > 1024**2 and r.get("digest") and not r.get("remote_host") and not r.get("remote_model"):
                try:
                    with self._klient(pozostaly_czas(termin)) as klient:
                        opis = klient.post("/api/show", json={"model": model}).raise_for_status().json()
                    if opis.get("remote_host") or opis.get("remote_model") or not opis.get("model_info"):
                        break
                except (httpx.HTTPError, ValueError, TypeError):
                    break
                self.sprawdzone[model] = model + ":" + r["digest"]
                return self.sprawdzone[model]
        raise BrakModelu("Wybrany model lokalny jest niedostępny.")

    def wektory(self, teksty, zapytanie=False):
        model = self.ustawienia.embeddingi
        self.odcisk(model)
        e5 = "multilingual-e5" in model.lower()
        if e5:
            prefiks = "query: " if zapytanie else "passage: "
            teksty = [prefiks + tekst for tekst in teksty]
        try:
            with self._klient() as klient:
                wynik = klient.post("/api/embed", json={"model": model, "input": teksty, "truncate": e5,
                                                        "keep_alive": "10m"}).raise_for_status().json()
            wektory = np.array(wynik["embeddings"], dtype="<f4")
            if wektory.ndim != 2 or len(wektory) != len(teksty) or not 1 <= wektory.shape[1] <= 8192:
                raise ValueError
            normy = np.linalg.norm(wektory, axis=1)
            if not np.isfinite(normy).all() or (normy == 0).any():
                raise ValueError
            return wektory / normy[:, None]
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            raise BrakModelu("Ollama nie zwróciła poprawnych embeddingów.") from None

    def json(self, system, dane, schemat, model=None, *, limit=None, maks_tokenow=1600):
        model = model or self.ustawienia.model
        termin = monotonic() + limit if limit is not None else None
        self.odcisk(model, pozostaly_czas(termin))
        try:
            with self._klient(pozostaly_czas(termin)) as klient, klient.stream(
                "POST", "/api/chat", json={
                    "model": model, "stream": True, "think": False, "format": schemat, "keep_alive": "5m",
                    "options": {"temperature": self.ustawienia.temperatura,
                                "num_ctx": self.ustawienia.kontekst, "num_predict": maks_tokenow},
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": json.dumps(dane, ensure_ascii=False)}],
                },
            ) as odp:
                odp.raise_for_status()
                buf = []
                rozmiar = 0
                for linia in odp.iter_lines():
                    pozostaly_czas(termin)
                    rekord = json.loads(linia)
                    tekst = rekord.get("message", {}).get("content", "")
                    rozmiar += len(tekst)
                    if rozmiar > 100_000 or rekord.get("error"):
                        break
                    buf.append(tekst)
                    if rekord.get("done"):
                        return json.loads("".join(buf))
        except (httpx.HTTPError, ValueError, TypeError, AttributeError):
            pass
        raise BrakModelu("Ollama nie ukończyła odpowiedzi w wymaganym formacie.")


def pozostaly_czas(termin):
    if termin is None:
        return 210
    czas = termin - monotonic()
    if czas <= 0:
        raise BrakModelu("Przekroczono czas krótkiej odpowiedzi.")
    return czas
