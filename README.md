# Orzecznik Podatkowy

Lokalny czat do pracy z [oficjalną bazą orzeczeń NSA](https://baza-orzeczenia.nsa.gov.pl/). Zadaj pytanie własnymi słowami. Odpowiedź prowadzi do cytatu lub rozstrzygnięcia w CBOSA.

## Aplikacja Windows

Pobierz [pliki EXE v0.3.0](https://github.com/lysyloxidase/orzecznik-podatkowy/releases/tag/v0.3.0). Umieść je w jednym folderze z pełnym archiwum NSA pod nazwą `nsa-pelna.tgz` i przyrostem `nsa-przyrost.tgz`. Uruchom `Przygotuj_baze.cmd`, a po imporcie otwieraj czat przez `Orzecznik.exe`. Archiwa pobiera się osobno z [NSA](https://baza-orzeczenia.nsa.gov.pl/).

## Uruchomienie ze źródeł

Zainstaluj [Pythona 3.12–3.14](https://www.python.org/downloads/), pobierz [ZIP z GitHuba](https://github.com/lysyloxidase/orzecznik-podatkowy/archive/refs/heads/main.zip) i rozpakuj go.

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

W [czacie](http://127.0.0.1:8765/) kliknij **Pobierz lub zaktualizuj całą bazę NSA**. Aktualne archiwum ma około 8,5 GiB. Przygotuj co najmniej 52 GiB wolnego miejsca i czas na pobranie oraz import. Dane zostaną zapisane na Twoim komputerze poza katalogiem projektu.

Spróbuj: **Czy mogę odzyskać nadpłacony wpis sądowy?**

[Instalacja i aktualizacje](dokumentacja/INSTALACJA.md) · [Wyniki pilotażu i ograniczenia](dokumentacja/PILOTAZ.md)
