import { adresNSA, api, blad, el, przycisk } from "./elementy.js";
import { analiza, etykieta, powiazania, raport, wynikiWyszukiwania } from "./orzeczenia.js";
import {
  baza, filtrySzukania, formularzZapisu, historia, monitoring, operacja, ustawienia, zapisaneSprawy,
} from "./narzedzia.js";

const rozmowa = document.querySelector("#rozmowa");
const przewijanie = document.querySelector("#przewijanie");
const powitanie = document.querySelector("#powitanie");
const formularz = document.querySelector("#wiadomosc");
const pole = document.querySelector("#pytanie");
const wyslij = document.querySelector("#wyslij");
const nowa = document.querySelector("#od-nowa");
const pobierzProbke = document.querySelector("#pobierz-probke");

const SYGNATURA = /\b(?:[IVXLCDM]+\s+)?[A-Z]{2,7}(?:\/[A-Z]{1,6})?\s+\d{1,7}\/\d{2,4}\b/i;
const POLECENIA = [
  ["analiza", "Przygotuj szerszą analizę z orzeczeniami i przypisami.", true],
  ["szukaj", "Wyszukaj orzeczenia po sygnaturze, frazie lub przepisie.", true],
  ["cytaty", "Pokaż dosłowne przytoczenia z orzeczeń.", true],
  ["porownaj", "Porównaj podane sygnatury lub wyniki dodane do porównania.", true],
  ["graf", "Pokaż powiązania wskazanego orzeczenia.", true],
  ["opinia", "Przygotuj materiał do opinii na podstawie orzeczeń.", true],
  ["odwolanie", "Przygotuj materiał do odwołania.", true],
  ["skarga", "Przygotuj materiał do skargi.", true],
  ["filtry", "Ustaw daty, sąd, kategorię i sposób wyszukiwania."],
  ["sprawy", "Otwórz zapisane sprawy, analizy i notatki."],
  ["monitoring", "Sprawdź powiadomienia i dodaj obserwację."],
  ["historia", "Otwórz historię wyszukiwania."],
  ["baza", "Sprawdź stan lokalnej kopii CBOSA."],
  ["probka", "Pobierz zweryfikowaną próbkę z NSA. Do 86 MiB."],
  ["aktualizuj", "Sprawdź aktualizacje w oficjalnym katalogu NSA."],
  ["embeddingi", "Uzupełnij lokalny indeks semantyczny."],
  ["ustawienia", "Zmień lokalne modele i ustawienia aplikacji."],
];
const KOMENDY = new Set(POLECENIA.map(([nazwa]) => nazwa));
const MODELE = new Map([
  ["cytaty", "analiza"], ["porownaj", "porownanie"], ["opinia", "opinia"],
  ["odwolanie", "odwolanie"], ["skarga", "skarga"],
]);
const ZADANIA = new Map([["probka", "probka"], ["aktualizuj", "synchronizacja"], ["embeddingi", "embeddingi"]]);
const wybrane = new Map();
let poprzednie = "";
let filtry = {};
let trybSzukania = "graf";
let sort = "trafnosc";

function koniec() {
  przewijanie.scrollTop = przewijanie.scrollHeight;
}

function bliskoKonca() {
  return przewijanie.scrollHeight - przewijanie.scrollTop - przewijanie.clientHeight < 120;
}

function podstaw(tekst) {
  pole.value = tekst.slice(0, pole.maxLength);
  pole.focus();
  pole.setSelectionRange(pole.value.length, pole.value.length);
}

function nowaWypowiedz(typ) {
  const box = el("article", "", "wypowiedz " + typ);
  box.append(el("span", typ === "uzytkownik" ? "Ty" : "Orzecznik", "sr"));
  const tresc = el("div");
  box.append(tresc);
  rozmowa.append(box);
  return tresc;
}

function pomoc() {
  const box = el("div");
  const lista = el("dl", "", "polecenia");
  box.append(el("h2", "Polecenia czatu"),
    el("p", "Możesz wpisać pytanie własnymi słowami. Polecenia pozwalają wybrać konkretną czynność.", "metadane"));
  for (const [komenda, opis, zArgumentem] of POLECENIA) {
    const dt = el("dt");
    dt.append(przycisk("/" + komenda, () => {
      if (zArgumentem) podstaw("/" + komenda + " ");
      else return wyslijWiadomosc("/" + komenda);
    }, "tekstowy"));
    lista.append(dt, el("dd", opis));
  }
  box.append(lista);
  return box;
}

function interpretuj(tekst) {
  const jawne = /^\/([\p{L}]+)(?:\s+([\s\S]*))?$/u.exec(tekst);
  if (jawne) {
    const nazwa = jawne[1].toLowerCase().normalize("NFD").replace(/\p{Diacritic}/gu, "").replaceAll("ł", "l");
    return [nazwa, jawne[2]?.trim() || ""];
  }
  if (tekst.startsWith("/")) return ["nieznane", ""];
  if (adresNSA(tekst)) return ["baza", ""];
  if (SYGNATURA.exec(tekst)?.[0] === tekst) return ["szukaj", tekst];
  const szukaj = /^(?:szukaj|wyszukaj|znajdź|poszukaj|pokaż orzeczenia|pokaż wyrok)\s+(.+)/is.exec(tekst);
  if (szukaj) return ["szukaj", szukaj[1]];
  if (/^porównaj\b/i.test(tekst)) return ["porownaj", tekst];
  if (/^(?:zaktualizuj bazę(?: NSA)?|sprawdź aktualizacje(?: NSA)?)\s*[.!?]?$/i.test(tekst)) return ["aktualizuj", ""];
  if (/^(?:stan bazy(?: NSA)?|jak aktualna jest baza\??)\s*[.!?]?$/i.test(tekst)) return ["baza", ""];
  if (/^(?:cześć|dzień dobry|hej|pomoc)[!. ]*$/i.test(tekst)) return ["powitanie", ""];
  return [SYGNATURA.test(tekst) ? "analiza" : "krotko", tekst];
}

function sprawdzAdresy(tekst) {
  for (const adres of tekst.match(/(?:https?:\/\/|www\.)[^\s<>"\]]+/gi) || []) {
    if (!adresNSA(adres.replace(/[.,)!?]+$/, ""))) {
      throw new Error("Ten czat korzysta z bazy pod adresem baza-orzeczenia.nsa.gov.pl. Podaj sygnaturę albo zapytaj o zagadnienie z orzeczeń CBOSA.");
    }
  }
}

const wybor = {
  ma: (wersja) => wybrane.has(wersja),
  zmien(wersja, nazwa) {
    if (wybrane.has(wersja)) wybrane.delete(wersja);
    else if (wybrane.size < 8) wybrane.set(wersja, nazwa);
    else throw new Error("Do porównania można dodać do ośmiu orzeczeń.");
  },
};

function kontynuuj(pytanie) {
  poprzednie = pytanie;
  podstaw("");
}

async function wyszukiwanie(pytanie, tylkoGraf) {
  if (!pytanie && (tylkoGraf || !Object.keys(filtry).length)) {
    return el("p", tylkoGraf ? "Wpisz /graf oraz sygnaturę orzeczenia." : "Wpisz /szukaj oraz sygnaturę, przepis lub frazę.");
  }
  const dane = await api("/api/szukaj", { pytanie, tryb: trybSzukania, sort, filtry }, "POST");
  if (tylkoGraf) {
    const zgodne = dane.wyniki.filter((r) => r.drogi.includes("sygnatura"));
    if (zgodne.length) {
      const box = el("div");
      for (const r of zgodne) {
        const d = powiazania(r.wersja);
        d.open = true;
        box.append(el("h3", etykieta(r)), d);
      }
      return box;
    }
  }
  return wynikiWyszukiwania(dane, wybor);
}

async function odpowiedz(tryb, pytanie, etap) {
  if (tryb === "powitanie") return el("p", "Zapytaj o orzeczenie z CBOSA, podaj sygnaturę lub wpisz /pomoc.");
  if (tryb === "pomoc") return pomoc();
  if (tryb !== "krotko" && !KOMENDY.has(tryb)) return el("p", "Nie rozpoznano polecenia. Wpisz /pomoc.");
  if (tryb === "szukaj" || tryb === "graf") return wyszukiwanie(pytanie, tryb === "graf");
  if (tryb === "filtry") {
    return filtrySzukania(filtry, (f, t, s) => { filtry = f; trybSzukania = t; sort = s; }, trybSzukania, sort);
  }
  if (tryb === "sprawy") return zapisaneSprawy(kontynuuj);
  if (tryb === "historia") return historia(podstaw);
  if (tryb === "monitoring") return monitoring(pytanie, filtry);
  if (tryb === "ustawienia") return ustawienia();
  if (tryb === "baza") return baza();
  if (ZADANIA.has(tryb)) {
    const wynik = await operacja(ZADANIA.get(tryb), etap);
    if (tryb === "probka") pobierzProbke.hidden = true;
    return wynik;
  }

  const czyPorownanie = tryb === "porownaj";
  const sygnaturyWPytaniu = SYGNATURA.test(pytanie);
  const wersje = czyPorownanie && !sygnaturyWPytaniu && wybrane.size > 1 ? [...wybrane.keys()] : [];
  if (!pytanie && wersje.length) pytanie = "Porównaj rozstrzygnięcia i argumentację wybranych orzeczeń.";
  if (!pytanie) return el("p", "Dopisz pytanie do polecenia albo wybierz orzeczenia z wyników wyszukiwania.");
  if (pytanie.length < 3) return el("p", "Wpisz krótkie pytanie, na przykład „Czy mogę odzyskać nadpłacony wpis sądowy?”.");

  const r = await analiza({
    pytanie, filtry, wersje, tryb: MODELE.get(tryb) || tryb, cytaty: tryb === "cytaty",
    poprzednie: sygnaturyWPytaniu || czyPorownanie ? "" : poprzednie.slice(0, 1500),
  }, etap);
  poprzednie = r.wynik.kontekst_pytania || pytanie;
  return raport(r, formularzZapisu, kontynuuj, wyslijWiadomosc);
}

async function wyslijWiadomosc(surowy, zachowajSzkic = false) {
  const tekst = surowy.trim();
  if (!tekst || wyslij.disabled) return;
  const [tryb, pytanie] = interpretuj(tekst);
  const czekaj = !ZADANIA.has(tryb);
  if (czekaj) wyslij.disabled = true;
  powitanie.hidden = true;
  nowa.hidden = false;
  nowa.disabled = czekaj;
  const wiadomosc = nowaWypowiedz("uzytkownik");
  wiadomosc.append(el("p", tekst, "bez-lamania"));
  const wynik = nowaWypowiedz("odpowiedz");
  if (!zachowajSzkic) pole.value = "";
  pole.focus({ preventScroll: true });
  const stan = el("p", "Chwileczkę…", "status");
  stan.setAttribute("role", "status");
  wynik.append(stan);
  koniec();
  try {
    sprawdzAdresy(tekst);
    const tresc = await odpowiedz(tryb, pytanie, (etap) => { stan.textContent = etap; });
    const podazaj = bliskoKonca();
    wynik.replaceChildren(tresc);
    if (podazaj && wynik.isConnected) wynik.scrollIntoView({ block: "nearest" });
  } catch (e) {
    wynik.replaceChildren();
    blad(wynik, e);
  } finally {
    if (czekaj) {
      wyslij.disabled = false;
      nowa.disabled = false;
    }
  }
}

formularz.addEventListener("submit", (e) => {
  e.preventDefault();
  wyslijWiadomosc(pole.value);
});
pole.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    if (!wyslij.disabled) formularz.requestSubmit();
  }
});
document.querySelector("#pomoc").addEventListener("click", () => wyslijWiadomosc("/pomoc", true));
pobierzProbke.addEventListener("click", () => wyslijWiadomosc("/probka", true));
nowa.addEventListener("click", () => {
  poprzednie = "";
  wybrane.clear();
  filtry = {};
  trybSzukania = "graf";
  sort = "trafnosc";
  rozmowa.replaceChildren();
  powitanie.hidden = false;
  nowa.hidden = true;
  podstaw("");
});
pole.disabled = false;
wyslij.disabled = false;
api("/api/status").then((s) => { pobierzProbke.hidden = s.z_sygnatura !== 0; }).catch(() => {});
