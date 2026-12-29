# Instrukcja Orzecznika Podatkowego

Lokalny warsztat doradcy podatkowego do przeszukiwania CBOSA, porównywania orzeczeń i przygotowywania materiałów roboczych. Raport prowadzi od każdego twierdzenia do konkretnego fragmentu, sygnatury, sądu, daty i pochodzenia. Jedynym źródłem materiału prawnego są rekordy z oficjalnego eksportu NSA. Baza ma charakter informacyjny. [Katalog plików NSA](https://baza-orzeczenia.nsa.gov.pl/) · [Informacja NSA o CBOSA](https://www.nsa.gov.pl/dostep-elektroniczny/baza-orzeczen/)

## Pobranie i pierwsze uruchomienie na Windows

1. [Pobierz kod](https://github.com/lysyloxidase/orzecznik-podatkowy/releases/latest) w formacie ZIP i rozpakuj pliki. Do późniejszych aktualizacji przez Git wybierz klonowanie opisane poniżej.
2. Zainstaluj [Pythona 3.12–3.14](https://www.python.org/downloads/windows/). Otwórz PowerShell w rozpakowanym katalogu i uruchom:

   ```powershell
   .\skrypty\instalacja.ps1
   .\skrypty\uruchom.ps1 -Otworz
   ```

3. Kliknij **Pobierz próbkę z NSA** albo wpisz `/probka` w [lokalnym czacie](http://127.0.0.1:8765/). Aplikacja pobiera do 86 MiB z oficjalnego archiwum, sprawdza jego odcisk i importuje osiem oryginalnych segmentów. Próbka zawiera 400 orzeczeń, z czego 66 ma dołączony rekord z sygnaturą.
4. Spróbuj pytania „Czy mogę odzyskać nadpłacony wpis sądowy?”. Przypis otworzy cytat, sygnaturę i pochodzenie. Do tej ścieżki wystarczą Python i próbka.

Opcjonalny skrót utworzy `.\skrypty\skrot_windows.ps1`. Przy zasadach wykonywania skryptów zarządzanych przez organizację skorzystaj z zaakceptowanego przez nią sposobu uruchomienia. Zatrzymaj aplikację przez Ctrl+C w terminalu.

### Klonowanie na Windows

```powershell
git clone https://github.com/lysyloxidase/orzecznik-podatkowy.git
cd orzecznik-podatkowy
.\skrypty\instalacja.ps1
.\skrypty\uruchom.ps1 -Otworz
```

## Instalacja na macOS

Wymagany Git i Python 3.12–3.14 lub `uv`.

```bash
git clone https://github.com/lysyloxidase/orzecznik-podatkowy.git
cd orzecznik-podatkowy
./skrypty/instalacja.sh
./skrypty/uruchom.sh --otworz
```

W [lokalnym czacie](http://127.0.0.1:8765/) kliknij **Pobierz próbkę z NSA** albo wpisz `/probka`. Skrypt instalacji tworzy środowisko `.venv` i sprawdza FTS5, integralność baz oraz podstawowe zasoby.

## Lokalna AI i tryb źródłowy

Domyślnie czat podaje zweryfikowane dosłowne przytoczenia albo rozstrzygnięcie zapisane w CBOSA. Przy braku podstaw w lokalnej kopii informuje o tym. Synteza AI jest opcjonalna i oznaczona osobno w rozmowie oraz eksporcie. Zainstaluj Ollama, jeżeli potrzebujesz syntezy i embeddingów. Uruchom osobny serwer nasłuchujący tylko na `127.0.0.1:11435`, przez `./skrypty/ollama.sh` albo `.\skrypty\ollama.ps1`. Skrypty ustawiają `OLLAMA_NO_CLOUD=1`. [Instalacja Ollama](https://ollama.com/download) · [Konfiguracja trybu lokalnego](https://docs.ollama.com/faq)

W drugim terminalu pobierz wybrane lokalne modele. Na macOS:

```bash
OLLAMA_HOST=127.0.0.1:11435 ollama pull qwen3:1.7b
OLLAMA_HOST=127.0.0.1:11435 ollama pull bge-m3
.venv/bin/orzecznik embeddingi
```

Na Windows:

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11435'
ollama pull qwen3:1.7b
ollama pull bge-m3
.\.venv\Scripts\orzecznik.exe embeddingi
```

Polecenie `/ustawienia` otwiera w czacie wybór modeli, parametrów i przełącznik **Włącz syntezę AI wymagającą weryfikacji**. Konfiguracja na słabszych komputerach proponuje lżejszy model `qwen3:0.6b`. Jeśli brakuje modelu embeddingowego lub indeksu, wyszukiwanie pełnotekstowe i graf są dostępne. Obliczanie embeddingów można wznawiać i ograniczyć komendą `embeddingi --limit 500`. [Model Qwen3](https://ollama.com/library/qwen3) · [Model BGE-M3](https://ollama.com/library/bge-m3)

## Import i synchronizacja danych

Próbkę można też pobrać w terminalu poleceniem `orzecznik probka` ze środowiska `.venv`. Wznawianie zachowuje odebrany zakres. Zmiana wydania lub odcisku zatrzymuje import próbki. Pliki źródłowe, lokalne bazy i modele są poza repozytorium.

W czacie wpisz `/aktualizuj` lub „Sprawdź aktualizacje NSA”. Stan lokalnej kopii sprawdzisz przez `/baza`. Polecenia terminalowe to `./skrypty/synchronizacja_nsa.sh` na macOS oraz `.\skrypty\synchronizacja_nsa.ps1` na Windows. Automatyczna synchronizacja sprawdza oficjalny katalog. Domyślny limit automatycznej synchronizacji to 1 GiB na plik. W obecnym wydaniu pełne archiwum przekracza ten limit. Zmień go dopiero po zaplanowaniu miejsca na archiwum, dane robocze, oba indeksy i dziennik transakcji.

Skonsolidowany plik obserwowany w pilotażu ma ponad 8,5 GiB. Alternatywnie pobierz plik ręcznie z NSA i zaimportuj go lokalnie. Podaj datę wydania z katalogu, a jeśli masz dokładną datę pobrania, przekaż ją przez `--pobrano`. Data pobrania przy imporcie ręcznym bez tego parametru oznacza moment zarejestrowania pliku lokalnie.

```bash
.venv/bin/orzecznik importuj "/ścieżka/do/pliku.tgz" --wydanie 2026-12-23
```

```powershell
.\.venv\Scripts\orzecznik.exe importuj "C:\dane\plik-nsa.tgz" --wydanie 2026-12-23
```

Obsługiwany jest TGZ z częściami JSONL.GZ oraz oryginalne wydzielone części JSONL.GZ i JSONL. Argument `--adres` zapisuje bezpośredni adres pliku NSA. Przy imporcie ręcznym pochodzenie zależy od tego, skąd użytkownik pobrał plik. Aplikacja sprawdza jego format i integralność zapisu. Przed wykorzystaniem wyników sprawdź warunki BIP NSA. Przytoczenia zachowują datę, sąd z jego siedzibą i sygnaturę. Synteza jest oznaczona jako opracowanie. [Katalog NSA](https://baza-orzeczenia.nsa.gov.pl/) · [Warunki ponownego wykorzystania](https://www.nsa.gov.pl/bip/informacje-ogolne/2-informacje-ogolne/ponowne-wykorzystanie-informacji/)

Opcjonalne skrypty harmonogramu to `./skrypty/harmonogram_macos.sh` i `.\skrypty\harmonogram_windows.ps1`. Ustawiają sprawdzanie w czwartki o 09:00 według czasu lokalnego. Do importu i wyszukiwania po tekście Ollama może pozostać wyłączona. Do przyrostowego obliczenia embeddingów w tym samym przebiegu musi działać.

## Aktualizacja kodu

Zatrzymaj lokalny warsztat, pobierz aktualizację kodu, a następnie uruchom skrypt platformy. Import CBOSA jest osobną operacją.

```bash
git pull --ff-only
./skrypty/aktualizacja.sh
./skrypty/uruchom.sh
```

```powershell
git pull --ff-only
.\skrypty\aktualizacja.ps1
.\skrypty\uruchom.ps1
```

## Praca w jednym czacie

Zadaj pytanie własnymi słowami, na przykład „Czy mogę odzyskać nadpłacony wpis sądowy?”. Do krótkiej odpowiedzi wystarczy temat. Czat szuka trafnych fragmentów w lokalnej kopii oficjalnej bazy NSA. Jeśli materiał jest niewystarczający, czat zgłasza brak podstaw i w razie potrzeby prosi o doprecyzowanie.

Kliknij numer przypisu, aby rozwinąć źródło bezpośrednio pod zdaniem. Stamtąd możesz przeczytać kontekst, otworzyć całe orzeczenie lub sprawdzić powiązania i ich dowody.

Przycisk **Polecenia** oraz `/pomoc` pokazują skróty w rozmowie.

- `/szukaj` wyszukuje sygnaturę, przepis lub frazę w cudzysłowie. `/filtry` ustawia sąd, daty, kategorię, metodę i sortowanie następnych wyników.
- `/analiza` przygotowuje pełniejszy raport z orzeczeniami, argumentacją i przypisami.
- `/cytaty` pokazuje dosłowne przytoczenia. `/graf` z sygnaturą rozwija powiązania. `/porownaj` przyjmuje sygnatury w pytaniu lub orzeczenia dodane z wyników wyszukiwania.
- `/opinia`, `/odwolanie` i `/skarga` przygotowują materiał roboczy. Pod raportem można zapisać go w sprawie lub pobrać w Markdown.
- `/sprawy` otwiera zapisane analizy i prywatne notatki. `/historia` pokazuje zapisane wyszukiwania, jeśli włączysz tę opcję w ustawieniach.
- `/monitoring` pokazuje obserwacje i powiadomienia z nowych importów. `/baza`, `/aktualizuj` i `/embeddingi` obsługują lokalną kopię CBOSA.

**Nowa rozmowa** czyści bieżący kontekst, filtry i wybór orzeczeń. Zapisane sprawy są dostępne przez `/sprawy`.

Dane domyślnie znajdują się w `~/Library/Application Support/OrzecznikPodatkowy` na macOS i w `%LOCALAPPDATA%\OrzecznikPodatkowy\OrzecznikPodatkowy` na Windows. Zmienna `ORZECZNIK_DANE` pozwala wskazać inny katalog poza repozytorium. Do kopii spraw użyj `orzecznik kopia /nowy/katalog`, a do kopii razem z CBOSA dodaj `--z-cbosa`. Zatrzymaj aplikację przed przywróceniem plików.

## Testy i dokumentacja

```bash
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/python -m pytest -q
```

Na Windows użyj `.\.venv\Scripts\python.exe`. Narzędzie `orzecznik ewaluacja lokalne-oceny.json --k 5` porównuje rankingi. [Format ocen i wynik pilotażu](PILOTAZ.md) · [Architektura](../ARCHITEKTURA.md) · [Bezpieczeństwo](../BEZPIECZENSTWO.md) · [Dalszy rozwój](../PLAN_ROZWOJU.md)

Raport jest materiałem do profesjonalnej weryfikacji. Zakres wniosków zależy od pokrycia danych, historycznego kontekstu orzeczeń i jakości modeli lokalnych.
