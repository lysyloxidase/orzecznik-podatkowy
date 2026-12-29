# Orzecznik Podatkowy

Lokalny czat do pracy z [oficjalną bazą orzeczeń NSA](https://baza-orzeczenia.nsa.gov.pl/). Zadaj pytanie własnymi słowami. Odpowiedź prowadzi do cytatu lub rozstrzygnięcia w CBOSA.

## Uruchomienie

Zainstaluj [Pythona 3.12–3.14](https://www.python.org/downloads/), pobierz [ZIP z GitHuba](https://github.com/lysyloxidase/orzecznik-podatkowy/archive/refs/tags/v0.1.0.zip) i rozpakuj go.

**Windows** — otwórz PowerShell w rozpakowanym katalogu.

```powershell
.\skrypty\instalacja.ps1
.\skrypty\uruchom.ps1 -Otworz
```

**macOS** — otwórz Terminal w rozpakowanym katalogu.

```bash
bash skrypty/instalacja.sh
bash skrypty/uruchom.sh --otworz
```

W [czacie](http://127.0.0.1:8765/) kliknij **Pobierz próbkę z NSA**. Pobieranie obejmuje do 86 MiB. Na start otrzymasz 400 orzeczeń, w tym 66 z potwierdzoną sygnaturą.

Spróbuj: **Czy mogę odzyskać nadpłacony wpis sądowy?**

[Instalacja i aktualizacje](dokumentacja/INSTALACJA.md) · [Wyniki pilotażu i ograniczenia](dokumentacja/PILOTAZ.md)
