"""Lokalny interfejs HTTP oraz zapis warsztatu doradcy."""

from collections import OrderedDict
from dataclasses import asdict
import json
from pathlib import Path
from queue import Empty, Queue
import secrets
from threading import Lock, Thread

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.exceptions import HTTPException as BladHTTP

from . import graf
from .analiza import TRYBY, analizuj
from .baza import Zajete, polacz, przygotuj
from .ollama import BrakModelu, Ollama
from .probka import importuj_probke
from .pytania_proste import odpowiedz_krotko
from .sprawy import eksport, monitoring, raport_monitoringu
from .synchronizacja import synchronizuj
from .tekst import KATEGORIE
from .ustawienia import Ustawienia, katalog_danych, teraz, wczytaj, zasoby
from .wektory import uzupelnij
from .wyszukiwanie import Filtry, szukaj
from .zrodla import szczegoly, zrodlo

STATYCZNE = Path(__file__).with_name("statyczne")
TRYBY_SZUKANIA = ("pelnotekstowe", "semantyczne", "hybrydowe", "graf")
SORTOWANIE = ("trafnosc", "najnowsze", "najstarsze")
MAX_CIALO = 160 * 1024


class Wejscie(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Pytanie(Wejscie):
    pytanie: str = Field("", max_length=6500)
    filtry: Filtry = Field(default_factory=Filtry)
    tryb: str = "graf"
    sort: str = "trafnosc"
    limit: int = Field(18, ge=1, le=60)
    poprzednie: str = Field("", max_length=1500)
    wersje: list[int] = Field(default_factory=list, max_length=8)
    cytaty: bool = False


class Sprawa(Wejscie):
    nazwa: str = Field(min_length=1, max_length=160)
    notatka: str = Field("", max_length=22000)


class Zapis(Wejscie):
    sprawa: int
    token: str = Field(min_length=20, max_length=80)


class Obserwacja(Wejscie):
    nazwa: str = Field(min_length=1, max_length=160)
    pytanie: str = Field(min_length=2, max_length=1200)
    filtry: Filtry = Field(default_factory=Filtry)
    sprawa: int | None = None


class Konfiguracja(Wejscie):
    model: str
    embeddingi: str
    weryfikator: str = ""
    reranker: str = ""
    kontekst: int
    port_ollama: int
    temperatura: float
    limit_pobrania_gib: float
    historia: bool
    synteza_ai: bool = False


def utworz(katalog=None):
    katalog = katalog or katalog_danych()
    przygotuj(katalog)
    app = FastAPI(title="Orzecznik Podatkowy", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    raporty = OrderedDict()
    zamek = Lock()
    robocze = {"stan": "gotowe", "komunikaty": []}
    analiza_zamek = Lock()

    @app.middleware("http")
    async def lokalnie(req, call_next):
        if req.method in {"POST", "PUT", "DELETE"}:
            origin = req.headers.get("origin")
            host = req.headers.get("host")
            if origin and origin != f"http://{host}":
                return JSONResponse({"detail": "Żądanie spoza lokalnego warsztatu."}, 403)
            if req.headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
                return JSONResponse({"detail": "Żądanie spoza lokalnego warsztatu."}, 403)
            if req.headers.get("x-orzecznik") != "lokalnie":
                return JSONResponse({"detail": "Brak nagłówka lokalnego warsztatu."}, 403)
            if req.method != "DELETE":
                ctype = req.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                dlugosc = req.headers.get("content-length", "")
                if ctype != "application/json" or not dlugosc.isdecimal() or int(dlugosc) > MAX_CIALO:
                    return JSONResponse({"detail": "Wymagana jest treść JSON o dozwolonym rozmiarze."}, 415)
        odp = await call_next(req)
        odp.headers["Cache-Control"] = "no-store"
        odp.headers["Content-Security-Policy"] = ("default-src 'none'; script-src 'self'; style-src 'self'; "
                                                  "img-src 'self' data:; connect-src 'self'; base-uri 'none'; "
                                                  "form-action 'self'; frame-ancestors 'none'")
        odp.headers["X-Content-Type-Options"] = "nosniff"
        odp.headers["Referrer-Policy"] = "no-referrer"
        return odp

    @app.exception_handler(BladHTTP)
    def blad_http(_req, blad):
        opisy = {"Not Found": "Nie odnaleziono zasobu.", "Method Not Allowed": "Ta metoda jest niedostępna."}
        opis = opisy.get(blad.detail, blad.detail) if isinstance(blad.detail, str) else "Błąd lokalnego interfejsu."
        return JSONResponse({"detail": opis}, blad.status_code, headers=blad.headers)

    @app.exception_handler(RequestValidationError)
    def zle_dane(_req, _blad):
        return JSONResponse({"detail": "Sprawdź wymagane pola, zakres dat i format danych."}, 422)

    @app.exception_handler(ValueError)
    def nieprawidlowe(_req, _blad):
        return JSONResponse({"detail": "Nie udało się przetworzyć danych. Sprawdź ustawienia i wprowadzone wartości."}, 400)

    @app.get("/")
    def strona():
        return FileResponse(STATYCZNE / "index.html")

    app.mount("/zasoby", StaticFiles(directory=STATYCZNE), name="zasoby")

    @app.get("/api/status")
    def status():
        with polacz(katalog) as baza:
            info = dict(baza.execute(
                """SELECT count(*) orzeczenia,max(data) najnowsze,
                   (SELECT count(*) FROM orzeczenia x JOIN sprawy s ON x.sprawa=s.sprawa) z_sygnatura,
                   (SELECT count(*) FROM relacje r JOIN orzeczenia o ON o.wersja=r.wersja) relacje,
                   (SELECT count(*) FROM fragmenty f JOIN orzeczenia o ON o.wersja=f.wersja
                    WHERE f.pole IN ('tezy','sentencja','uzasadnienie','odrebne')) indeksowalne
                   FROM orzeczenia""",
            ).fetchone())
            info["importy"] = [dict(r) for r in baza.execute(
                """SELECT id,plik,adres,wydanie,pobrano,status,zakonczono,nowe,korekty,sprawy,blad
                   FROM importy ORDER BY id DESC LIMIT 10""",
            )]
            info["ostatni"] = next((r["zakonczono"] for r in info["importy"] if r["zakonczono"]), None)
            info["synchronizacje"] = [dict(r) for r in baza.execute(
                "SELECT rozpoczeto,zakonczono,status,wynik FROM synchronizacje ORDER BY id DESC LIMIT 5",
            )]
            info["sady"] = [r[0] for r in baza.execute("SELECT DISTINCT sad FROM orzeczenia ORDER BY sad")]
            info["rodzaje"] = [r[0] for r in baza.execute("SELECT DISTINCT rodzaj FROM orzeczenia ORDER BY rodzaj")]
            info["kategorie"] = list(KATEGORIE)
        model = Ollama(wczytaj(katalog))
        try:
            embeddingi = model.odcisk(model.ustawienia.embeddingi)
        except BrakModelu:
            embeddingi = ""
        with polacz(katalog) as baza:
            info["embeddingi"] = baza.execute("SELECT count(*) FROM wektory WHERE model=?", (embeddingi,)).fetchone()[0]
        with zamek:
            info["operacja"] = dict(robocze)
        return info

    @app.post("/api/szukaj")
    def wyszukaj(dane: Pytanie):
        if dane.tryb not in TRYBY_SZUKANIA or dane.sort not in SORTOWANIE:
            raise HTTPException(422, "Wybierz obsługiwany tryb wyszukiwania.")
        ustawienia = wczytaj(katalog)
        with polacz(katalog) as baza:
            baza.execute("BEGIN")
            lista, komunikaty = szukaj(baza, dane.pytanie, dane.filtry, Ollama(ustawienia),
                                       dane.tryb, dane.limit, dane.sort)
        if ustawienia.historia and dane.pytanie:
            with polacz(katalog, True) as baza:
                baza.execute("INSERT INTO historia(pytanie,data) VALUES (?,?)", (dane.pytanie, teraz()))
                baza.execute("DELETE FROM historia WHERE id NOT IN (SELECT id FROM historia ORDER BY id DESC LIMIT 250)")
        return {"wyniki": lista, "komunikaty": komunikaty}

    @app.post("/api/analizuj")
    def przygotuj_analize(dane: Pytanie):
        if dane.tryb not in (*TRYBY, "krotko") or len(dane.pytanie) < 3:
            raise HTTPException(422, "Wpisz pytanie i wybierz tryb analizy.")
        if not analiza_zamek.acquire(blocking=False):
            raise HTTPException(409, "Inna analiza jest w toku.")
        kolejka = Queue()

        def proces():
            try:
                u = wczytaj(katalog)
                ollama = Ollama(u)

                def etap(tekst):
                    kolejka.put({"etap": tekst})

                if dane.tryb == "krotko":
                    model = ollama if u.synteza_ai and not dane.cytaty else None
                    wynik = odpowiedz_krotko(katalog, dane.pytanie, dane.filtry, model, dane.poprzednie, etap)
                else:
                    wynik = analizuj(katalog, dane.pytanie, dane.filtry, ollama, dane.wersje,
                                     dane.tryb, dane.poprzednie, etap, dane.cytaty, synteza_ai=u.synteza_ai)
                token = secrets.token_urlsafe(27)
                with zamek:
                    raporty[token] = (dane.pytanie, wynik)
                    while len(raporty) > 24:
                        raporty.popitem(last=False)
                kolejka.put({"wynik": wynik, "token": token})
            except Exception:
                kolejka.put({"blad": "Nie udało się ukończyć analizy."})
            finally:
                analiza_zamek.release()
                kolejka.put(None)

        def strumien():
            while True:
                try:
                    element = kolejka.get(timeout=12)
                except Empty:
                    yield "{}\n"
                    continue
                if element is None:
                    return
                yield json.dumps(element, ensure_ascii=False) + "\n"

        Thread(target=proces, daemon=True).start()
        return StreamingResponse(strumien(), media_type="application/x-ndjson")

    @app.get("/api/zrodlo/{fragment}")
    def czytaj_zrodlo(fragment: int, wersja_sprawy: int | None = None):
        with polacz(katalog) as baza:
            odp = zrodlo(baza, fragment, wersja_sprawy)
            if not odp:
                raise HTTPException(404, "Nie odnaleziono fragmentu orzeczenia.")
            odp["graf"] = graf.widok(baza, odp["id"])
        return odp

    @app.get("/api/orzeczenie/{wersja}")
    def czytaj_orzeczenie(wersja: int):
        with polacz(katalog) as baza:
            odp = szczegoly(baza, wersja)
            if not odp:
                raise HTTPException(404, "Nie odnaleziono orzeczenia.")
            odp["graf"] = graf.widok(baza, wersja)
        return odp

    @app.get("/api/graf/{wersja}")
    def czytaj_graf(wersja: int):
        with polacz(katalog) as baza:
            return graf.widok(baza, wersja)

    @app.get("/api/graf/{wersja}/powolania")
    def powolania(wersja: int):
        with polacz(katalog) as baza:
            return graf.powolania_w_okolicy(baza, wersja)

    @app.get("/api/sprawy")
    def lista_spraw():
        with polacz(katalog, True) as baza:
            return [dict(r) for r in baza.execute("SELECT * FROM sprawy ORDER BY data DESC")]

    @app.post("/api/sprawy")
    def utworz_sprawe(dane: Sprawa):
        with polacz(katalog, True) as baza:
            return {"id": baza.execute("INSERT INTO sprawy(nazwa,notatka,data) VALUES (?,?,?)",
                                      (dane.nazwa, dane.notatka, teraz())).lastrowid}

    @app.put("/api/sprawy/{iid}")
    def zmien_sprawe(iid: int, dane: Sprawa):
        with polacz(katalog, True) as baza:
            baza.execute("UPDATE sprawy SET nazwa=?,notatka=?,data=? WHERE id=?", (dane.nazwa, dane.notatka, teraz(), iid))
        return {"zapisano": True}

    @app.delete("/api/sprawy/{iid}")
    def usun_sprawe(iid: int):
        with polacz(katalog, True) as baza:
            baza.execute("DELETE FROM sprawy WHERE id=?", (iid,))
        return {"usunieto": True}

    @app.get("/api/sprawy/{iid}/analizy")
    def lista_analiz(iid: int):
        with polacz(katalog, True) as baza:
            return [dict(r) for r in baza.execute(
                "SELECT id,pytanie,data FROM analizy WHERE sprawa=? ORDER BY id DESC", (iid,),
            )]

    @app.post("/api/analizy")
    def zapisz_analize(dane: Zapis):
        with zamek:
            rekord = raporty.get(dane.token)
        if not rekord:
            raise HTTPException(404, "Raport wygasł. Wykonaj analizę ponownie.")
        with polacz(katalog, True) as baza:
            if not baza.execute("SELECT 1 FROM sprawy WHERE id=?", (dane.sprawa,)).fetchone():
                raise HTTPException(404, "Nie odnaleziono zapisanej sprawy.")
            iid = baza.execute("INSERT INTO analizy(sprawa,pytanie,wynik,data) VALUES (?,?,?,?)",
                               (dane.sprawa, rekord[0], json.dumps(rekord[1], ensure_ascii=False), teraz())).lastrowid
        return {"id": iid}

    @app.get("/api/analizy/{iid}")
    def czytaj_analize(iid: int):
        with polacz(katalog, True) as baza:
            r = baza.execute("SELECT pytanie,wynik FROM analizy WHERE id=?", (iid,)).fetchone()
            if not r:
                raise HTTPException(404, "Nie odnaleziono analizy.")
        return {"pytanie": r["pytanie"], "wynik": json.loads(r["wynik"])}

    @app.delete("/api/analizy/{iid}")
    def usun_analize(iid: int):
        with polacz(katalog, True) as baza:
            baza.execute("DELETE FROM analizy WHERE id=?", (iid,))
        return {"usunieto": True}

    def plik(tekst, nazwa):
        return PlainTextResponse(tekst, headers={"Content-Disposition": f'attachment; filename="{nazwa}"'})

    @app.get("/api/eksport/{token}")
    def eksportuj(token: str):
        with zamek:
            r = raporty.get(token)
        if not r:
            raise HTTPException(404, "Raport jest już niedostępny w pamięci.")
        return plik(eksport(*r), "analiza-podatkowa.md")

    @app.get("/api/analizy/{iid}/eksport")
    def eksport_zapisany(iid: int):
        r = czytaj_analize(iid)
        return plik(eksport(r["pytanie"], r["wynik"]), "analiza-podatkowa.md")

    @app.get("/api/historia")
    def historia():
        with polacz(katalog, True) as baza:
            return [dict(r) for r in baza.execute("SELECT * FROM historia ORDER BY id DESC LIMIT 100")]

    @app.delete("/api/historia")
    def wyczysc_historie():
        with polacz(katalog, True) as baza:
            baza.execute("DELETE FROM historia")
        return {"usunieto": True}

    @app.get("/api/obserwacje")
    def obserwacje():
        with polacz(katalog, True) as baza:
            lista = [dict(r) for r in baza.execute("SELECT id,nazwa,pytanie,sprawa FROM obserwacje ORDER BY id DESC")]
            alerty = [dict(r) for r in baza.execute(
                """SELECT p.*,o.nazwa FROM powiadomienia p JOIN obserwacje o ON o.id=p.obserwacja
                   ORDER BY p.data DESC LIMIT 300""",
            )]
        with polacz(katalog) as baza:
            for a in alerty:
                r = baza.execute("SELECT wersja FROM orzeczenia WHERE ident=?", (a["ident"],)).fetchone()
                a["wersja"] = r[0] if r else None
        return {"obserwacje": lista, "powiadomienia": alerty}

    @app.post("/api/obserwacje")
    def nowa_obserwacja(dane: Obserwacja):
        with polacz(katalog) as baza:
            maks = baza.execute("SELECT COALESCE(MAX(id),0) FROM importy WHERE status='zakończony'").fetchone()[0]
        with polacz(katalog, True) as baza:
            if dane.sprawa is not None and not baza.execute("SELECT 1 FROM sprawy WHERE id=?", (dane.sprawa,)).fetchone():
                raise HTTPException(404, "Nie odnaleziono sprawy dla obserwacji.")
            iid = baza.execute("INSERT INTO obserwacje(nazwa,pytanie,filtry,sprawa,od_importu) VALUES (?,?,?,?,?)",
                               (dane.nazwa, dane.pytanie, dane.filtry.model_dump_json(), dane.sprawa, maks)).lastrowid
        return {"id": iid}

    @app.delete("/api/obserwacje/{iid}")
    def usun_obserwacje(iid: int):
        with polacz(katalog, True) as baza:
            baza.execute("DELETE FROM obserwacje WHERE id=?", (iid,))
        return {"usunieto": True}

    @app.get("/api/monitoring/raport")
    def raport():
        with polacz(katalog, True) as baza:
            return plik(raport_monitoringu(baza), "monitoring-cbosa.md")

    @app.get("/api/operacje")
    def stan_zadania():
        with zamek:
            return dict(robocze)

    @app.post("/api/operacje/{operacja}")
    def uruchom_zadanie(operacja: str):
        if operacja not in ("probka", "synchronizacja", "embeddingi", "monitoring"):
            raise HTTPException(404, "Nieznana operacja.")
        with zamek:
            if robocze["stan"] == "w toku":
                raise HTTPException(409, "Operacja jest już wykonywana.")
            identyfikator = secrets.token_urlsafe(12)
            robocze.update(stan="w toku", nazwa=operacja, komunikaty=[], id=identyfikator)

        def etap(tekst):
            with zamek:
                robocze["komunikaty"] = [tekst]

        def dzialaj():
            try:
                u = wczytaj(katalog)
                opisy = []
                if operacja == "probka":
                    wynik = importuj_probke(katalog, etap)
                    monitoring(katalog)
                    with polacz(katalog) as baza:
                        z_sygnatura = baza.execute(
                            "SELECT count(*) FROM orzeczenia o JOIN sprawy s ON s.sprawa=o.sprawa"
                        ).fetchone()[0]
                    opisy.append(f"Zweryfikowana próbka NSA jest gotowa. Orzeczenia z sygnaturą w lokalnej kopii: {z_sygnatura}.")
                elif operacja == "synchronizacja":
                    wynik = synchronizuj(katalog, u.limit_pobrania_gib)
                    opisy.extend(wynik["komunikaty"])
                    opisy.append(f"Zaimportowane pliki: {len(wynik['pliki'])}.")
                    if wynik["pliki"]:
                        monitoring(katalog)
                        try:
                            opisy.append(f"Nowe embeddingi: {uzupelnij(katalog, Ollama(u))}.")
                        except BrakModelu as e:
                            opisy.append(str(e))
                elif operacja == "embeddingi":
                    opisy.append(f"Nowe embeddingi: {uzupelnij(katalog, Ollama(u))}.")
                else:
                    opisy.append(f"Powiadomienia w bazie: {monitoring(katalog)}.")
                stan = "zakończono"
            except (ValueError, Zajete, BrakModelu) as e:
                stan, opisy = "błąd", [str(e)]
            except Exception:
                stan, opisy = "błąd", ["Operacja nie powiodła się."]
            with zamek:
                robocze.update(stan=stan, komunikaty=opisy)

        Thread(target=dzialaj, daemon=True).start()
        return {"stan": "w toku", "id": identyfikator}

    @app.get("/api/ustawienia")
    def czytaj_ustawienia():
        u = wczytaj(katalog)
        return {"konfiguracja": asdict(u), "sprzet": zasoby(katalog),
                "modele": [r["name"] for r in Ollama(u).modele() if r.get("name") and r.get("size", 0) > 1024**2]}

    @app.put("/api/ustawienia")
    def zapisz_ustawienia(dane: Konfiguracja):
        u = Ustawienia(**dane.model_dump())
        with zamek:
            plik = katalog / "konfiguracja.toml.tmp"
            plik.write_text("".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in asdict(u).items()),
                            encoding="utf-8")
            plik.replace(katalog / "konfiguracja.toml")
        return {"zapisano": True}

    return app
