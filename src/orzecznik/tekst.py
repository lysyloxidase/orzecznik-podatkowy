"""Normalizacja wyszukiwawcza i fragmenty wskazujące pozycje w oryginale."""

import re
import unicodedata

SYGNATURA = re.compile(r"\b[IVXLCDM]{1,6}\s+[A-Z]{2,6}(?:/[A-Z][a-zA-Z]{0,4})?\s+\d{1,7}/\d{2,4}\b", re.I)
SLOWO = re.compile(r"[^\W_]+", re.UNICODE)
POMIJANE = set("a ale aby albo bez byl byla byly być by co czy dla do i ich jak jaka jakie jaki jako jest jeżeli które który lub ma na nad nie o od oraz po pod przez przy są się to u w we z za ze że".split())
KATEGORIE = {
    "VAT": r"\bvat\b|podatek od towarów i usług",
    "PIT": r"\bpit\b|podatek dochodowy od osób fizycznych",
    "CIT": r"\bcit\b|podatek dochodowy od osób prawnych",
    "PCC": r"\bpcc\b|podat\w+ od czynności cywilnoprawnych",
    "Akcyza": r"akcyz",
    "Podatki lokalne": r"podatk\w+ (?:i opłatach )?lokaln",
    "Podatek od nieruchomości": r"podat\w+ od nieruchomości",
    "Podatek od spadków i darowizn": r"podat\w+ od spadków i darowizn",
    "Ordynacja podatkowa": r"ordynacj\w+ podatkow",
    "Postępowanie podatkowe": r"postępowani\w+ podatkow",
    "Postępowanie sądowoadministracyjne": r"postępowani\w+ (?:sądowoadministracyj|przed sądami administracyj)",
    "Kontrola podatkowa": r"kontrol\w* (?:podatkow|celno-skarbow)",
    "Interpretacje podatkowe": r"interpretacj\w+ (?:indywidualn|podatkow)",
    "Odpowiedzialność podatkowa": r"odpowiedzialnoś\w+ podatkow|odpowiedzialnoś\w+ osób trzecich",
    "Przedawnienie zobowiązań": r"przedawnieni\w+(?: się)? zobowiąz",
    "Ceny transferowe": r"cen\w* transferow",
    "Opodatkowanie międzynarodowe": r"podwójn\w+ opodatkowan|opodatkowani\w+ międzynarodow",
    "Unikanie opodatkowania": r"unikani\w+ opodatkowania",
    "Ulgi i zwolnienia podatkowe": r"(?:ulg\w*|zwolnieni\w*) podatkow",
}


def uprosc(tekst):
    rozlozony = unicodedata.normalize("NFKD", tekst.casefold().replace("ł", "l"))
    return "".join(znak for znak in rozlozony if not unicodedata.combining(znak))


def slowa(tekst):
    return [s for s in SLOWO.findall(uprosc(tekst)) if s not in POMIJANE and len(s) > 1]


def klucz_sygnatury(tekst):
    return re.sub(r"\s*/\s*", "/", " ".join(tekst.upper().split()))


def zakresy(tekst, separator, maksimum=1050):
    """Przytnij do granicy zdania lub wyrazu, zachowując pozycję."""
    wzor = re.escape(separator) if separator else r"\n+"
    start = 0
    granice = (m.start() for m in re.finditer(wzor, tekst))
    for koniec in _granice(granice, len(tekst)):
        while start < koniec:
            stop = min(koniec, start + maksimum)
            if stop < koniec:
                punkt = max(tekst.rfind(". ", start + maksimum // 2, stop),
                            tekst.rfind(" ", start + maksimum // 2, stop))
                if punkt > start:
                    stop = punkt + 1
            fragment = tekst[start:stop]
            lewy = len(fragment) - len(fragment.lstrip())
            prawy = len(fragment.rstrip())
            if lewy < prawy:
                yield start + lewy, start + prawy, fragment[lewy:prawy]
            start = stop
        start = koniec + (len(separator) if separator else 1)


def _granice(granice, dlugosc):
    yield from granice
    yield dlugosc


def kategorie(metadane, sprawa):
    oficjalne = "~".join((metadane.get("hasla", ""), sprawa.get("symbole", ""), sprawa.get("przedmioty", "")))
    pomocnicze = "~".join((metadane.get("przepisy", ""), metadane.get("tresc_wyniku", "")))
    for nazwa, wzor in KATEGORIE.items():
        if re.search(wzor, oficjalne, re.I):
            yield nazwa, 0
        elif re.search(wzor, pomocnicze, re.I):
            yield nazwa, 1
