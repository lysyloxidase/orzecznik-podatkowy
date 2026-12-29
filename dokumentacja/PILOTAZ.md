# Pilotaż i ewaluacja

## Źródło i format

27 grudnia 2026 r. oficjalny katalog udostępniał jeden plik, `2026-12-23_pełna_baza.tgz`, o rozmiarze 9 139 929 521 bajtów. Katalog był indeksem HTTP, a archiwum odpowiadało na udokumentowane standardem HTTP żądanie zakresu. Pobrano ograniczony początek archiwum i sprawdzono rekordy bez pobierania pełnej bazy. NSA opisuje cotygodniowe przyrosty i miesięczne wydania skonsolidowane. Nie stwierdzono publikacji rzeczywistego pliku przyrostowego podczas weryfikacji. [Ogłoszenie NSA](https://www.nsa.gov.pl/aktualnosci/ogloszenia/komunikat-w-sprawie-udostepnienia-centralnej-bazy-orzeczen-sadow-administracyjnych-w-formie-pliku-do-pobrania/) · [Zweryfikowany plik](https://baza-orzeczenia.nsa.gov.pl/2026-12-23_pe%C5%82na_baza.tgz)

Zewnętrzny TGZ zawiera podkatalogi z plikami `data-*.jsonl.gz`. Rekord sprawy zawiera `sprawa`, `sygnatura`, `sad`, `data_wplywu` (możliwy `null`), `symbole`, `przedmioty`, `rodzaj_organu`, `sygn_powiazane`. Rekord orzeczenia zawiera `id`, `metadata` i `sections`. Sekcje to `sentencja`, `tezy`, `uzasadnienie` oraz `odrebne`. W metadanych są numer, identyfikator sprawy, data orzeczenia, rodzaj i sąd, skład, wynik, hasła, przepisy, publikacje oraz separator akapitów. Dla próby separator to `~`, wpisy przepisów zawierają pola oddzielone znakiem `^`. Identyfikator `orzeczenie:<numer>` pochodzi z danych. Nie jest adresem CBOSA. Adresów konkretnych orzeczeń nie było w sprawdzonej strukturze.

Warunki NSA przewidują bezpłatne ponowne wykorzystanie wskazanych informacji oraz podanie daty, siedziby sądu i sygnatury orzeczenia. Przetworzenie materiału wymaga oznaczenia. Lokalny raport i eksport udostępniają te dane i odróżniają przetworzenie od przytoczenia. [Warunki BIP NSA](https://www.nsa.gov.pl/bip/informacje-ogolne/2-informacje-ogolne/ponowne-wykorzystanie-informacji/)

## Próba i środowisko

Pilotaż pozostaje na MacBooku Air z Apple M4, 10 rdzeniami CPU i 16 GiB RAM. Python 3.12.13, SQLite z FTS5. W momencie instalacji było około 34 GiB wolnego miejsca. Cztery oryginalne segmenty gzip przepakowano w małe TGZ, zachowując ścieżki segmentów i pozycje wierszy. Plik i baza są poza repozytorium.

Pierwszy import zachował 200 spraw i 200 orzeczeń. Do analizy kwalifikuje się 37 orzeczeń mających w tej próbce wpis sprawy z sygnaturą. Indeks ma 8041 fragmentów, w tym 7251 fragmentów tekstowych kwalifikujących się do embeddingów. Graf ma 1405 relacji. Obie bazy przeszły `PRAGMA quick_check` i kontrolę kluczy obcych.

## Testy

32 testy automatyczne na macOS ARM64. Obejmują strumieniowy import, deduplikację, wznowienie, aktualizacje, FTS5, kolejkę wektorową i kontrolowany model testowy, GraphRAG, cytowanie, odrzucanie twierdzeń, zapis, eksport, usuwanie, blokady HTTP, wznowienie pobrania i kopię zapasową. Zależność testowa Starlette zgłasza ostrzeżenie o przyszłej migracji klienta testowego. Testy zakończyły się poprawnie.

Chrome sprawdził na rzeczywistych danych wyszukanie sygnatury, analizę przytoczeń, kliknięcie cytowania, panel źródeł i interaktywny graf. Sprawdzono szerokości 1400 px i 414 px. Workflow GitHub Actions dla macOS i Windows jest gotowy do uruchomienia po publikacji repozytorium. Windows i macOS Intel nie były uruchamiane w tej sesji. Dla obu platform x64 rozwiązano zależności z użyciem kół binarnych. Zbudowany pakiet zawiera schemat SQLite i wszystkie lokalne zasoby interfejsu.

## Jak odtworzyć ewaluację

Polecenie `orzecznik ewaluacja /ścieżka/do/ocen.json --k 5` przyjmuje listę obiektów z polami `pytanie`, opcjonalnym `filtry` i mapą `oceny`. Kluczem oceny jest rzeczywisty identyfikator orzeczenia z CBOSA, a wartość 0–2 oznacza brak, umiarkowaną lub dużą adekwatność w danym zadaniu. Dane oceny trzymaj poza repozytorium. Raport odróżnia uruchomienia, w których wśród wyników były embeddingi i trafienia grafowe. Czasy są czasami wyszukiwarki z podłączaniem lokalnej usługi, a RSS jest stanem procesu Python między zapytaniami, bez procesu modelu i bez pomiaru chwilowego maksimum.

Pilotażowe oceny obejmują pięć jawnych zadań wśród 37 orzeczeń z sygnaturą, w tym odszukanie orzeczenia po sygnaturze, jawne odwołania i zagadnienia proceduralne. To próbka celowa, bez niezależnej oceny prawnika. Dokładność cytatu jest odrębnym pomiarem od adekwatności do wniosków prawnych.

## Wyniki wyszukiwania

Próba korzysta z 1334 rzeczywistych embeddingów BGE-M3. Obejmują wszystkie tekstowe fragmenty 37 orzeczeń, których sygnatury można potwierdzić w próbce. Przebieg indeksowania zajął 162,3 s na użytym Macu.

| Tryb | Recall@5 | Precision@5 | MRR@5 | nDCG@5 | Średni czas | RSS procesu Python |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Pełnotekstowy | 1,00 | 0,28 | 1,00 | 1,00 | 141 ms | 64,3 MiB |
| Hybrydowy | 1,00 | 0,28 | 1,00 | 1,00 | 1828 ms | 70,1 MiB |
| Hybrydowy z grafem | 1,00 | 0,28 | 1,00 | 1,00 | 882 ms | 48,7 MiB |

Tabela pokazuje pojedynczy przebieg bez rozgrzewania między trybami. Na czasy Ollama wpływa stan załadowania modelu. Różnice czasu nie pozwalają ocenić względnej wydajności na większej bazie.

Każdy tryb zwrócił siedem oznaczonych trafień w 25 pozycjach rankingu. Tryb z grafem użył rzeczywistych połączeń w pierwszej piątce i wskazał fragmenty stanowiące dowód powiązania. W tej próbie graf nie poprawił wartości metryk wyszukiwania. Wyklucza to wniosek o przewadze GraphRAG na podstawie tych pięciu zadań.

## Weryfikacja cytowań

Po skróceniu przytoczeń i zawężeniu odpowiedzi na pytania o wskazane sygnatury pięć raportów źródłowych zawierało 21 przytoczeń. Wszystkie 21 miało przypis, zgodną sygnaturę i cytat występujący dokładnie w zakresie zachowanego pola JSON. Przebieg tej kontroli i przygotowania raportów trwał 0,205 s. Wszystkie 1405 relacji miało wskazany cytat obecny w źródle. Sprawdzenie tekstowe nie klasyfikuje prawnego charakteru powołania i nie ocenia adekwatności do wniosków prawnych.

## Synchronizacja

Po użyciu systemowego magazynu certyfikatów synchronizacja rzeczywiście odczytała katalog NSA i metadane archiwum. Aplikacja pominęła pobranie pełnego pliku zgodnie z domyślnym limitem 1 GiB. Pobieranie pełnej bazy i działanie na rzeczywistym przyroście nie zostały przetestowane.

## Synteza lokalna

Próby uruchomiono w Ollama z Qwen3 1.7B. W teście pełnej ścieżki modelowej pytanie o sentencję doprowadziło do dwóch zaakceptowanych zdań ze wspólnym przypisem. Ręczne odczytanie sentencji potwierdziło obie kwoty i wskazane rozstrzygnięcia. Wywołanie z ponownym wyszukiwaniem i drugą weryfikacją trwało 176,7 s przy współdzielonej instancji Ollama. Przy innych pytaniach model odrzucał syntezę i aplikacja pokazywała cytaty. Na tej próbie nie wyznaczono miary jakości prawnej dla otwartych pytań podatkowych.

Dla prostego pytania o rozstrzygnięcie wskazanego orzeczenia aplikacja potrafi opracować krótką odpowiedź bezpośrednio z pola wyniku CBOSA. To osobna ścieżka uwzględniająca dokładny cytat i sygnaturę. Pytania o argumentację, rozbieżności lub znaczenie rozstrzygnięcia przechodzą przez wyszukiwanie i walidację pełnego materiału.

## Rozszerzenie próbki i pytania potoczne

28 grudnia 2026 r. rozszerzono lokalną kopię o cztery kompletne segmenty z tego samego wydania archiwum NSA. Sprawdzono zgodność bajtową segmentów oraz wszystkich 400 nowych rekordów z pobranym materiałem. Łącznie kopia obejmuje 400 orzeczeń i 400 rekordów spraw. 66 orzeczeń ma potwierdzoną sygnaturę, w tym 10 orzeczeń Naczelnego Sądu Administracyjnego. Dodano 876 embeddingów BGE-M3. Indeks ma teraz 2210 embeddingów, a obie bazy ponownie przeszły kontrolę integralności. Po zmianach interfejsu i wyszukiwania 37 testów automatycznych zakończyło się poprawnie.

Na zestawie ośmiu krótkich pytań na pierwotnej próbce dopracowanie nazw pojęć zwiększyło liczbę pytań z powiązanym cytatem z 2 do 6. Sprawdzenie obejmowało między innymi potoczne sformułowania o nadpłaconej opłacie sądowej, fakturze za paliwo i grzywnie dla urzędu. Przy pytaniu o składki ZUS studenta oraz pytaniu o otwarte sklepy aplikacja zgłosiła brak podstaw. Na rozszerzonej próbce te dwa pytania nadal kończyły się brakiem podstaw. Sprawdzenie dotyczyło doboru źródeł i odmowy bez źródła, bez pomiaru poprawności porad prawnych.

## Odtwarzanie próbki z nowej instalacji

Sprawdzono pobranie z oficjalnego archiwum NSA do pustej lokalnej bazy. Po weryfikacji odcisku zakresu i ośmiu oryginalnych segmentów zaimportowano 400 orzeczeń i 400 rekordów spraw. 66 orzeczeń miało potwierdzoną sygnaturę. Ponowne wywołanie rozpoznało już zaimportowany pakiet.
