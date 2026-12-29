import { api, dataPl, el, formularz, lista, odsylacz, pole, przycisk, rozwijane } from "./elementy.js";
import { pelneOrzeczenie, raport } from "./orzeczenia.js";

const wyborSprawy = (sprawy, etykieta) => lista("sprawa", etykieta, [
  ["", "Wybierz sprawę"], ...sprawy.map((s) => [s.id, s.nazwa]),
]);

function usuwanie(tekst, opis, akcja, poUsunieciu) {
  const box = el("div", "", "akcje");
  const button = przycisk(tekst, () => {
    box.replaceChildren(el("p", opis), przycisk("Usuń", async (b) => {
      b.disabled = true;
      try {
        await akcja();
        await poUsunieciu();
      } finally { b.disabled = false; }
    }, "usun"), przycisk("Anuluj", () => box.replaceChildren(button)));
  }, "tekstowy usun");
  box.append(button);
  return box;
}

export async function formularzZapisu(token) {
  const sprawy = await api("/api/sprawy");
  const pola = [wyborSprawy(sprawy, "Istniejąca sprawa"), pole("nazwa", "Lub utwórz nową sprawę")];
  return formularz("Zapisz analizę", pola, async (d) => {
    const nazwa = d.nazwa.trim();
    const sprawa = nazwa ? (await api("/api/sprawy", { nazwa }, "POST")).id : Number(d.sprawa);
    if (!sprawa) throw new Error("Wybierz sprawę lub wpisz nazwę nowej.");
    await api("/api/analizy", { sprawa, token }, "POST");
    return "Analiza zapisana.";
  });
}

export async function zapisaneSprawy(kontynuuj) {
  const box = el("div");
  const wyniki = el("div");
  const wyswietl = (sprawy) => {
    wyniki.replaceChildren();
    if (!sprawy.length) wyniki.append(el("p", "Brak zapisanych spraw.", "metadane"));
    for (const s of sprawy) {
      const szczegoly = rozwijane(s.nazwa, async () => {
        const d = el("div");
        const nazwa = pole("nazwa", "Nazwa", "text", s.nazwa);
        const notatka = pole("notatka", "Notatka", "textarea", s.notatka);
        d.append(formularz("Zapisz sprawę", [nazwa, notatka], async (wartosci) => {
          await api("/api/sprawy/" + s.id, wartosci, "PUT");
          szczegoly.firstChild.textContent = wartosci.nazwa;
          return "Zmiany zapisane.";
        }));
        const analizy = await api("/api/sprawy/" + s.id + "/analizy");
        for (const a of analizy) {
          const w = rozwijane(a.pytanie, async () => {
            const r = await api("/api/analizy/" + a.id);
            return raport({ ...r, iid: a.id }, formularzZapisu, kontynuuj);
          });
          const usun = usuwanie("Usuń analizę", "Usunąć tę zapisaną analizę?",
            () => api("/api/analizy/" + a.id, null, "DELETE"), () => { w.remove(); usun.remove(); });
          d.append(w, usun);
        }
        d.append(usuwanie("Usuń sprawę", "Usunąć sprawę wraz z analizami, notatką i obserwacjami?",
          () => api("/api/sprawy/" + s.id, null, "DELETE"), () => szczegoly.remove()));
        return d;
      });
      wyniki.append(szczegoly);
    }
  };
  wyswietl(await api("/api/sprawy"));
  const dodaj = formularz("Utwórz sprawę", [pole("nazwa", "Nazwa sprawy"), pole("notatka", "Notatka", "textarea")], async (d) => {
    await api("/api/sprawy", d, "POST");
    wyswietl(await api("/api/sprawy"));
    dodaj.reset();
    return "Sprawa zapisana.";
  });
  box.append(el("h2", "Zapisane sprawy"), wyniki, rozwijane("Nowa sprawa", dodaj));
  return box;
}

export async function historia(podstaw) {
  const dane = await api("/api/historia");
  const box = el("div");
  box.append(el("h2", "Historia wyszukiwania"));
  if (!dane.length) box.append(el("p", "Brak zapisanych wyszukiwań. Rejestrowanie można włączyć w ustawieniach.", "metadane"));
  else {
    const wyniki = el("ul");
    for (const r of dane) {
      const li = el("li");
      li.append(przycisk(r.pytanie, () => podstaw("/szukaj " + r.pytanie), "tekstowy"));
      wyniki.append(li);
    }
    const usun = usuwanie("Usuń historię", "Usunąć wszystkie zapisane wyszukiwania?",
      () => api("/api/historia", null, "DELETE"), () => {
        wyniki.replaceChildren(el("p", "Historia została usunięta.", "metadane"));
        usun.remove();
      });
    box.append(wyniki, usun);
  }
  return box;
}

export async function monitoring(pytanie, filtry) {
  const box = el("div");
  const wyniki = el("div");
  const wyswietl = (dane) => {
    wyniki.replaceChildren();
    for (const o of dane.obserwacje) {
      const w = el("div", "", "pozycja");
      w.append(el("h3", o.nazwa), el("p", o.pytanie), usuwanie("Usuń obserwację", "Usunąć obserwację i jej powiadomienia?",
        () => api("/api/obserwacje/" + o.id, null, "DELETE"), async () => wyswietl(await api("/api/obserwacje"))));
      wyniki.append(w);
    }
    const alerty = el("div");
    for (const p of dane.powiadomienia) {
      const podpis = p.sygnatura + " · " + p.nazwa + " · " + dataPl(p.data);
      alerty.append(p.wersja ? pelneOrzeczenie(p.wersja, podpis) : el("p", podpis));
    }
    if (alerty.children.length) wyniki.append(rozwijane("Powiadomienia", alerty));
    else wyniki.append(el("p", "Brak nowych powiadomień.", "metadane"));
  };
  const [sprawy, dane] = await Promise.all([api("/api/sprawy"), api("/api/obserwacje")]);
  wyswietl(dane);
  const obserwuj = formularz("Dodaj obserwację", [
    pole("nazwa", "Nazwa obserwacji"), pole("pytanie", "Zagadnienie lub sygnatura", "text", pytanie),
    wyborSprawy(sprawy, "Powiązana sprawa (opcjonalnie)"),
  ], async (d) => {
    await api("/api/obserwacje", { ...d, sprawa: d.sprawa ? Number(d.sprawa) : null, filtry }, "POST");
    wyswietl(await api("/api/obserwacje"));
    obserwuj.reset();
    return "Obserwacja zapisana.";
  });
  const dodaj = rozwijane("Nowa obserwacja", obserwuj);
  dodaj.open = Boolean(pytanie);
  box.append(el("h2", "Monitoring CBOSA"), wyniki, dodaj,
    odsylacz("Pobierz raport monitoringu", "/api/monitoring/raport", "przycisk"));
  return box;
}

export async function ustawienia() {
  const { konfiguracja: k, sprzet: s, modele } = await api("/api/ustawienia");
  const box = el("div");
  const siatka = el("div", "", "siatka-pol");
  for (const [n, opis] of [["model", "Model językowy"], ["embeddingi", "Model embeddingowy"],
    ["weryfikator", "Opcjonalny model weryfikacji"], ["reranker", "Opcjonalny model porządkowania"]]) {
    siatka.append(pole(n, opis, "text", k[n]));
  }
  const liczby = [
    ["kontekst", "Długość kontekstu", 1], ["port_ollama", "Port lokalnej Ollama", 1],
    ["temperatura", "Temperatura", 0.01], ["limit_pobrania_gib", "Limit pobrania (GiB)", 0.01],
  ];
  for (const [n, opis, krok] of liczby) {
    const p = pole(n, opis, "number", k[n]);
    p.lastChild.step = krok;
    siatka.append(p);
  }
  box.append(el("h2", "Ustawienia lokalne"), el("p", [s.system, s.architektura, s.ram_gib + " GiB RAM", s.gpu].join(" · "), "metadane"));
  if (modele.length) box.append(el("p", "Modele lokalne · " + modele.join(", "), "metadane"));
  const pola = [siatka, pole("historia", "Zapisuj historię wyszukiwania", "checkbox", k.historia),
    pole("synteza_ai", "Włącz syntezę AI wymagającą weryfikacji", "checkbox", k.synteza_ai)];
  box.append(formularz("Zapisz ustawienia", pola, async (d) => {
    for (const [n] of liczby) d[n] = Number(d[n]);
    d.historia = d.historia === "on";
    d.synteza_ai = d.synteza_ai === "on";
    await api("/api/ustawienia", d, "PUT");
    return "Ustawienia zapisane.";
  }));
  return box;
}

export async function filtrySzukania(filtry, zapisz, tryb, sort) {
  const stan = await api("/api/status");
  const opcje = (d) => [["", "Wszystkie"], ...d.map((v) => [v, v])];
  const grid = el("div", "", "siatka-pol");
  grid.append(lista("kategoria", "Podatek lub zagadnienie", opcje(stan.kategorie), filtry.kategoria),
    lista("sad", "Sąd", opcje(stan.sady), filtry.sad), lista("rodzaj", "Rodzaj", opcje(stan.rodzaje), filtry.rodzaj),
    pole("od", "Data od", "date", filtry.od), pole("do", "Data do", "date", filtry.do),
    pole("wynik", "Rozstrzygnięcie", "text", filtry.wynik),
    lista("tryb", "Metoda wyszukiwania", [
      ["graf", "Hybrydowa z grafem"], ["hybrydowe", "Hybrydowa"], ["pelnotekstowe", "Pełnotekstowa"], ["semantyczne", "Semantyczna"],
    ], tryb),
    lista("sort", "Sortowanie wyników", [["trafnosc", "Trafność"], ["najnowsze", "Najnowsze"], ["najstarsze", "Najstarsze"]], sort));
  return formularz("Zastosuj w rozmowie", [grid], (d) => {
    if (d.od && d.do && d.od > d.do) throw new Error("Data początkowa jest późniejsza niż data końcowa.");
    const { tryb, sort, ...wybrane } = d;
    zapisz(Object.fromEntries(Object.entries(wybrane).filter(([, wartosc]) => wartosc)), tryb, sort);
    return "Filtry zastosują się do kolejnych pytań i wyszukiwań.";
  });
}

export async function baza() {
  const s = await api("/api/status");
  const box = el("div");
  box.append(el("h2", "Lokalna kopia CBOSA"));
  const dl = el("dl");
  for (const [n, wartosc] of [
    ["Orzeczenia", s.orzeczenia], ["Potwierdzone sygnatury", s.z_sygnatura], ["Najnowsze orzeczenie", dataPl(s.najnowsze)],
    ["Ostatni import", dataPl(s.ostatni)], ["Relacje w grafie", s.relacje], ["Embeddingi", s.embeddingi + " z " + s.indeksowalne],
  ]) dl.append(el("dt", n), el("dd", String(wartosc)));
  box.append(dl);
  if (s.importy.length) {
    const lista = el("div");
    for (const r of s.importy) lista.append(el("p", [r.plik, r.status, "nowe: " + r.nowe, r.blad].filter(Boolean).join(" · "), "pozycja"));
    box.append(rozwijane("Ostatnie importy", lista));
  }
  if (s.synchronizacje.length) {
    const lista = el("div");
    for (const r of s.synchronizacje) {
      const komunikaty = r.wynik ? JSON.parse(r.wynik).komunikaty : [];
      lista.append(el("p", [dataPl(r.rozpoczeto), r.status, ...komunikaty].join(" · "), "pozycja"));
    }
    box.append(rozwijane("Ostatnie synchronizacje", lista));
  }
  return box;
}

export async function operacja(nazwa, etap) {
  const { id } = await api("/api/operacje/" + nazwa, {}, "POST");
  etap("Operacja w toku. Możesz zadać kolejne pytanie.");
  while (true) {
    await new Promise((ok) => setTimeout(ok, 2500));
    const operacja = await api("/api/operacje");
    if (operacja.id !== id) throw new Error("Komunikat o tej operacji wygasł. Wpisz /baza, aby sprawdzić stan kopii.");
    if (operacja.stan === "w toku") {
      if (operacja.komunikaty.length) etap(operacja.komunikaty.join(" "));
      continue;
    }
    if (operacja.stan === "błąd") throw new Error(operacja.komunikaty.join(" "));
    const box = el("div");
    for (const tekst of operacja.komunikaty) box.append(el("p", tekst));
    return box;
  }
}
