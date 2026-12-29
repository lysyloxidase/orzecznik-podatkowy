export const NSA = "https://baza-orzeczenia.nsa.gov.pl/";

export function el(tag, tekst = "", klasa = "") {
  const wezel = document.createElement(tag);
  wezel.textContent = tekst;
  if (klasa) wezel.className = klasa;
  return wezel;
}

export function blad(kontener, e) {
  kontener.querySelector(":scope > .blad[role=status]")?.remove();
  const opis = el("p", e.message || "Operacja nie powiodła się.", "blad");
  opis.setAttribute("role", "status");
  kontener.append(opis);
}

export function przycisk(tekst, klik, klasa = "") {
  const b = el("button", tekst, klasa);
  b.type = "button";
  b.addEventListener("click", async () => {
    try { await klik(b); } catch (e) { blad(b.closest(".odpowiedz") || b.parentElement, e); }
  });
  return b;
}

export function odsylacz(tekst, adres, klasa = "") {
  const a = el("a", tekst, klasa);
  a.href = adres;
  return a;
}

export function adresNSA(adres) {
  try {
    const url = new URL(adres);
    return url.origin === new URL(NSA).origin && !url.username && !url.password;
  } catch {
    return false;
  }
}

export function dataPl(data) {
  return data ? new Intl.DateTimeFormat("pl-PL", { dateStyle: "long", timeZone: "UTC" }).format(new Date(data)) : "Brak danych";
}

export async function api(sciezka, dane, metoda = "GET") {
  const opcje = { method: metoda, headers: {} };
  if (metoda !== "GET") {
    opcje.headers["X-Orzecznik"] = "lokalnie";
    if (metoda !== "DELETE") {
      opcje.headers["Content-Type"] = "application/json";
      opcje.body = JSON.stringify(dane ?? {});
    }
  }
  const odp = await fetch(sciezka, opcje);
  if (!odp.ok) {
    const komunikat = await odp.json().catch(() => ({}));
    throw new Error(komunikat.detail || "Serwer lokalny nie ukończył operacji.");
  }
  return sciezka === "/api/analizuj" ? odp : odp.json();
}

export function rozwijane(etykieta, wczytaj) {
  const box = el("details");
  const tresc = el("div");
  box.append(el("summary", etykieta), tresc);
  if (typeof wczytaj !== "function") {
    tresc.append(wczytaj);
    return box;
  }
  let wczytano = false;
  let trwa = false;
  box.addEventListener("toggle", async () => {
    if (!box.open || wczytano || trwa) return;
    trwa = true;
    tresc.replaceChildren(el("p", "Wczytywanie…", "status"));
    try {
      tresc.replaceChildren(await wczytaj());
      wczytano = true;
    } catch (e) {
      tresc.replaceChildren();
      blad(tresc, e);
    } finally { trwa = false; }
  });
  return box;
}

export function pole(nazwa, etykieta, typ = "text", wartosc = "") {
  const label = el("label", etykieta);
  const input = el(typ === "textarea" ? "textarea" : "input");
  if (typ !== "textarea") input.type = typ;
  input.name = nazwa;
  if (typ === "checkbox") {
    label.className = "wybor";
    input.checked = Boolean(wartosc);
    label.prepend(input);
  } else {
    input.value = wartosc ?? "";
    label.append(input);
  }
  return label;
}

export function lista(nazwa, etykieta, opcje, wybrana = "") {
  const label = el("label", etykieta);
  const input = el("select");
  input.name = nazwa;
  for (const [wartosc, opis] of opcje) {
    const option = el("option", opis);
    option.value = wartosc;
    input.append(option);
  }
  input.value = wybrana;
  label.append(input);
  return label;
}

export function formularz(tekst, pola, akcja) {
  const f = el("form", "", "formularz");
  const b = el("button", tekst, "glowny");
  b.type = "submit";
  const stan = el("p", "", "status");
  stan.setAttribute("role", "status");
  stan.hidden = true;
  f.append(...pola, b, stan);
  f.addEventListener("submit", async (e) => {
    e.preventDefault();
    b.disabled = true;
    stan.hidden = true;
    stan.classList.remove("blad");
    try {
      stan.textContent = await akcja(Object.fromEntries(new FormData(f))) || "";
      stan.hidden = !stan.textContent;
    } catch (error) {
      stan.textContent = error.message || "Operacja nie powiodła się.";
      stan.classList.add("blad");
      stan.hidden = false;
    } finally { b.disabled = false; }
  });
  return f;
}
