import { adresNSA, api, dataPl, el, lista, odsylacz, przycisk, rozwijane } from "./elementy.js";

export const etykieta = (r) => r.sygnatura || r.ident;
const metadane = (r) => [r.sad, r.siedziba && "siedziba " + r.siedziba, r.data && dataPl(r.data), r.rodzaj].filter(Boolean).join(" · ");

function pochodzenie(p) {
  const dl = el("dl");
  const pola = [
    ["Plik NSA", p.plik], ["Pobrano", dataPl(p.pobrano)], ["Wydanie", dataPl(p.wydanie)],
    ["Element", p.element], ["Wiersz", p.wiersz],
  ];
  if (adresNSA(p.adres)) {
    const link = odsylacz("Otwórz źródło NSA", p.adres);
    link.target = "_blank";
    link.rel = "noreferrer";
    pola.push(["Adres", link]);
  }
  for (const [nazwa, wartosc] of pola) {
    const dd = el("dd");
    dd.append(wartosc ?? "Brak danych");
    dl.append(el("dt", nazwa), dd);
  }
  return rozwijane("Pochodzenie danych", dl);
}

function zaznacz(tekst, cytat) {
  const blok = el("blockquote", "", "cytat bez-lamania");
  const i = tekst.indexOf(cytat);
  if (i < 0) blok.textContent = tekst;
  else blok.append(tekst.slice(0, i), el("mark", cytat), tekst.slice(i + cytat.length));
  return blok;
}

async function dokument(wersja) {
  const d = await api("/api/orzeczenie/" + wersja);
  const box = el("article");
  box.append(el("h3", etykieta(d)), el("p", metadane(d), "metadane"));
  if (d.wynik) box.append(el("p", d.wynik));
  if (d.sklad) box.append(el("p", "Skład orzekający · " + d.sklad.replaceAll("~", " · "), "metadane"));
  if (d.hasla) box.append(el("p", "Hasła CBOSA · " + d.hasla.replaceAll("~", " · "), "metadane"));
  if (d.kategorie.length) {
    box.append(el("p", d.kategorie.map((k) => k.nazwa + (k.pomocnicza ? " (pomocnicza)" : "")).join(" · "), "metadane"));
  }
  box.append(pochodzenie(d.pochodzenie));
  if (d.graf.length) box.append(powiazania(d.id, d.graf));
  const nazwy = { sentencja: "Sentencja", tezy: "Tezy", uzasadnienie: "Uzasadnienie", odrebne: "Zdanie odrębne" };
  for (const [klucz, nazwa] of Object.entries(nazwy)) {
    if (!d.sekcje[klucz]) continue;
    const sekcja = el("section", "", "pozycja");
    sekcja.append(el("h3", nazwa));
    for (const p of d.sekcje[klucz].split(d.separator || "\n")) sekcja.append(el("p", p, "bez-lamania"));
    box.append(sekcja);
  }
  if (d.przepisy) {
    box.append(rozwijane("Przepisy w metadanych CBOSA", el("p", d.przepisy.replaceAll("~", "\n").replaceAll("^", " · "), "bez-lamania")));
  }
  return box;
}

export function pelneOrzeczenie(wersja, podpis = "Pełne orzeczenie") {
  return rozwijane(podpis, () => dokument(wersja));
}

async function kartaGrafu(wersja, gotowe) {
  const graf = gotowe ?? await api("/api/graf/" + wersja);
  if (!graf.length) return el("p", "Brak powiązań w lokalnej kopii CBOSA.", "metadane");
  const box = el("div");
  const typy = [...new Map(graf.map((r) => [r.typ, r.nazwa]))];
  const filtr = lista("typ", "Rodzaj powiązania", [["", "Wszystkie"], ...typy]);
  const formularz = el("div", "", "formularz");
  formularz.append(filtr);
  const wyniki = el("div");
  const renderuj = () => {
    wyniki.replaceChildren();
    for (const r of graf.filter((r) => !filtr.lastChild.value || filtr.lastChild.value === r.typ)) {
      const w = el("div", "", "pozycja");
      const cel = r.cel_sygnatura || r.etykieta;
      w.append(el("h3", cel), el("p", r.nazwa + (r.kierunek === "z" ? " · przychodzące" : " · wychodzące"), "metadane"));
      const dowod = el("div");
      dowod.append(el("blockquote", r.cytat, "cytat bez-lamania"));
      if (r.fragment) dowod.append(rozwijane("Fragment źródłowy", async () => kartaZrodla(await api("/api/zrodlo/" + r.fragment), false)));
      if (r.pochodzenie) dowod.append(el("p", r.sygnatura_zrodla, "metadane"), pochodzenie(r.pochodzenie));
      w.append(rozwijane("Dowód powiązania", dowod));
      if (r.cel_wersja) w.append(pelneOrzeczenie(r.cel_wersja, "Otwórz " + cel));
      wyniki.append(w);
    }
  };
  filtr.lastChild.addEventListener("change", renderuj);
  renderuj();
  box.append(formularz, wyniki, rozwijane("Liczba powołujących orzeczeń", async () => {
    const dane = await api("/api/graf/" + wersja + "/powolania");
    if (!dane.length) return el("p", "Brak zliczonych powołań w lokalnej kopii.", "metadane");
    const ul = el("ul");
    for (const r of dane) ul.append(el("li", r.sygnatura + " · " + r.powolania));
    return ul;
  }));
  return box;
}

export function powiazania(wersja, gotowe) {
  return rozwijane("Powiązane orzeczenia i przepisy", () => kartaGrafu(wersja, gotowe));
}

function kartaZrodla(d, dolaczGraf = true) {
  const box = el("div");
  box.append(el("h3", etykieta(d)), el("p", metadane(d), "metadane"));
  const cytat = d.cytat || d.tekst;
  box.append(el("p", d.sekcja, "metadane"), zaznacz(d.tekst, cytat));
  if (d.przed || d.po) box.append(rozwijane("Szerszy kontekst", zaznacz(d.przed + d.tekst + d.po, cytat)));
  if (!d.aktualna) box.append(el("p", "Cytat pochodzi z wcześniejszej wersji orzeczenia.", "metadane"));
  box.append(pelneOrzeczenie(d.id), pochodzenie(d.pochodzenie));
  if (dolaczGraf) box.append(powiazania(d.id, d.graf));
  return box;
}

export function wynikiWyszukiwania(dane, wybor) {
  const box = el("div");
  if (!dane.wyniki.length) box.append(el("p", "Brak wyników w lokalnej kopii CBOSA."));
  const reszta = el("div");
  dane.wyniki.forEach((r, i) => {
    const w = el("article", "", "pozycja");
    w.append(el("h3", etykieta(r)), el("p", metadane(r), "metadane"));
    if (!r.sygnatura) w.append(el("p", "Brak rekordu sygnatury w lokalnej kopii.", "metadane"));
    const podglad = r.tekst.length > 260 ? r.tekst.slice(0, 260) + "…" : r.tekst;
    w.append(el("p", podglad), rozwijane("Zobacz fragment", async () => kartaZrodla(await api("/api/zrodlo/" + r.id))));
    if (r.sygnatura) {
      const wybierz = przycisk("Dodaj do porównania", (b) => {
        wybor.zmien(r.wersja, etykieta(r));
        b.textContent = wybor.ma(r.wersja) ? "Usuń z porównania" : "Dodaj do porównania";
        b.setAttribute("aria-pressed", String(wybor.ma(r.wersja)));
      }, "tekstowy");
      if (wybor.ma(r.wersja)) wybierz.textContent = "Usuń z porównania";
      wybierz.setAttribute("aria-pressed", String(wybor.ma(r.wersja)));
      w.append(wybierz);
    }
    (i < 5 ? box : reszta).append(w);
  });
  if (reszta.children.length) box.append(rozwijane("Pokaż więcej wyników", reszta));
  for (const m of dane.komunikaty) box.append(el("p", m, "metadane"));
  return box;
}

export function raport(dane, zapisz, kontynuuj, doprecyzuj) {
  const box = el("div", "", "raport");
  const krotko = dane.wynik.tryb === "krotko";
  const panel = el("div", "", "dowod");
  panel.hidden = true;
  panel.tabIndex = -1;
  let aktywny;
  const zamknij = () => {
    panel.hidden = true;
    aktywny?.setAttribute("aria-expanded", "false");
    aktywny?.focus({ preventScroll: true });
    aktywny = null;
  };
  for (const s of dane.wynik.sekcje) {
    const sekcja = el("section");
    if (!krotko) sekcja.append(el("h2", s.nazwa));
    for (const z of s.zdania) {
      const p = el("p", "", "zdanie");
      const synteza = z.synteza_ai ?? (!z.cytat_doslowny && z.rola !== "Rozstrzygnięcie z metadanych CBOSA");
      const rola = synteza ? "Synteza AI · " + z.rola : z.rola;
      p.append(el("span", rola, "rola"), z.cytat_doslowny ? "„" + z.zdanie + "”" : z.zdanie);
      for (const numer of z.referencje) {
        const d = dane.wynik.dowody.find((w) => w.numer === numer);
        if (!d) continue;
        const b = przycisk("[" + numer + "]", (b) => {
          if (b === aktywny) return zamknij();
          aktywny?.setAttribute("aria-expanded", "false");
          aktywny = b;
          b.setAttribute("aria-expanded", "true");
          panel.replaceChildren(przycisk("Zamknij źródło", zamknij, "tekstowy"), kartaZrodla(d));
          panel.hidden = false;
          p.after(panel);
          panel.focus({ preventScroll: true });
          panel.scrollIntoView({ block: "nearest" });
        }, "przypis");
        b.setAttribute("aria-expanded", "false");
        b.setAttribute("aria-label", "Źródło " + numer + " · " + etykieta(d));
        p.append(b);
      }
      sekcja.append(p);
    }
    box.append(sekcja);
  }
  for (const m of dane.wynik.komunikaty) box.append(el("p", m, krotko && !dane.wynik.sekcje.length ? "" : "metadane"));
  if (dane.wynik.dopytanie) box.append(el("p", dane.wynik.dopytanie));
  if (doprecyzuj && dane.wynik.sugestie?.length) {
    const akcje = el("div", "", "akcje");
    for (const tekst of dane.wynik.sugestie) akcje.append(przycisk(tekst, () => doprecyzuj(tekst)));
    box.append(akcje);
  }
  if (dane.wynik.sekcje.length) {
    const akcje = el("div", "", "akcje");
    if (dane.token) akcje.append(rozwijane("Zapisz w sprawie", () => zapisz(dane.token)));
    if (dane.token || dane.iid) {
      const sciezka = dane.token ? "/api/eksport/" + dane.token : "/api/analizy/" + dane.iid + "/eksport";
      akcje.append(odsylacz("Pobierz raport", sciezka, "przycisk"));
    }
    if (dane.iid) akcje.append(przycisk("Zadaj pytanie uzupełniające", () => kontynuuj(dane.pytanie)));
    box.append(akcje);
  }
  return box;
}

export async function analiza(dane, etap) {
  const odp = await api("/api/analizuj", dane, "POST");
  let bufor = "";
  for await (const tekst of odp.body.pipeThrough(new TextDecoderStream())) {
    bufor += tekst;
    let poz;
    while ((poz = bufor.indexOf("\n")) >= 0) {
      const linia = JSON.parse(bufor.slice(0, poz));
      bufor = bufor.slice(poz + 1);
      if (linia.etap) etap(linia.etap + "…");
      if (linia.blad) throw new Error(linia.blad);
      if (linia.wynik) return { ...linia, pytanie: dane.pytanie };
    }
  }
  throw new Error("Serwer nie zwrócił raportu. Wyślij pytanie ponownie.");
}
