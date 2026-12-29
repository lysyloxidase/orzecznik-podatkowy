# Architektura

FastAPI udostępnia pojedynczy czat HTML/CSS/JavaScript na pętli zwrotnej. Raporty, źródła, wyniki i polecenia obsługi bazy rozwijają się w rozmowie. Zasoby interfejsu są pakowane razem z aplikacją. Kod dzieli się według funkcji na import, synchronizację, przechowywanie, wyszukiwanie, graf, źródła, analizę i prywatny warsztat.

## Import i aktualizacja

Pierwsze uruchomienie oferuje import odtwarzalnej próbki. Manifest podaje rzeczywisty adres pliku NSA, jego ETag, rozmiar zakresu i odciski SHA-256. Pobranie używa ograniczonych zakresów HTTP. Dopiero po sprawdzeniu całego zakresu aplikacja odtwarza z niego komplet ośmiu zweryfikowanych segmentów. Do repozytorium trafia manifest, a segmenty i bazy pozostają na komputerze.

`importer.py` strumieniuje TGZ i wewnętrzny JSONL.GZ. Oryginał wiersza JSON po odczytaniu jest kompresowany i zachowywany. Deduplikację zapewnia SHA-256 kanonicznie zapisanego obiektu, a wznowienie jest powiązane z SHA-256 całego pliku. Zapis partii co najwyżej 100 rekordów utrwala pozycję. Wznowienie przechodzi przez skompresowany strumień do zapamiętanej pozycji. Obsługa sądów i sygnatur wykorzystuje identyfikator `sprawa`, treść orzeczenia wykorzystuje `id`.

Gotowe dane trafiają z kolejki do aktywnej bazy w jednej transakcji na plik. Wersje rekordów są zachowywane, nowsza obserwacja identycznego rekordu przesuwa datę ostatniego wydania. Nieznana operacja źródła lub sprzeczne wersje w tej samej dacie powodują przerwanie importu. Brak rekordu w zbiorze nie powoduje jego wycofania. Przy zmianach spraw wersjonowane są również metadane sygnatur. Daty w lokalnej kopii odnoszą się do opublikowanych orzeczeń. Kompletności i aktualności stanu prawnego nie inferuje się z daty.

`synchronizacja.py` czyta oficjalne linki z katalogu, sprawdza rozmiar i ETag, pobiera z ograniczeniem i może wznowić pobieranie przy zgodnym ETag. Cotygodniowy i skonsolidowany zbiór przechodzą wspólną ścieżkę importu dla rozpoznanego formatu. Nie potwierdzono nazewnictwa przyrostowego, formatu korekt i operacji wycofania dokumentu, ponieważ zaobserwowany katalog zawierał wyłącznie wydanie pełne. Korekty obsługiwane przez program dotyczą obecnych w pliku rekordów o tym samym identyfikatorze i zmienionej treści.

## Wyszukiwanie i graf

1. Sygnatury mają własny indeks. FTS5 łączy BM25 treści i metadanych. Wyszukiwanie używa polskich znaków i wariantu normalizowanego, obsługuje frazy oraz dopasowanie prefiksów. Filtry działają na metadanych, kategoriach i datach.
2. Ollama oblicza embeddingi BGE-M3 lub innego lokalnego modelu. SQLite przechowuje znormalizowane wektory wraz z odciskiem modelu. Ranking cosinusowy wykonuje dokładny skan partii wektorów na CPU. Po korekcie nowe fragmenty trafiają do kolejki bez odtwarzania całego indeksu.
3. Rankingi łączy ważony RRF. System usuwa powtórzenia i bliskie kopie. Opcjonalny model porządkuje pierwsze wyniki w ramach dostarczonych kandydatów.
4. SQLite przechowuje indeksowane relacje skierowane. Ekspansja używa małej grupy orzeczeń startowych, wyszukuje sygnatury w obu kierunkach i sprawdza wspólne jednostki publikacyjne przepisów. Powiązanie oparte na wspólnym przepisie jest ścieżką wyszukiwania, a nie potwierdzeniem podobnego stanu faktycznego czy stanowiska.
5. Każda krawędź ma cytat i identyfikator fragmentu albo pochodzenie wersji sprawy z pola `sygn_powiazane`. Sygnatura może prowadzić do kilku rozstrzygnięć. Wzmianki i powołania według tekstu wykrywa reguła językowa, której wskazanie da się sprawdzić w cytacie.

Wyniki analiz i ich porównywanie nie zależą od liczby cytowań. Wykrywanie aktualności argumentacji, przypisanie stanowiska do podmiotu i wnioski o rozbieżności pozostają zadaniami weryfikacji źródłowej, wspomaganej przez model. Graf modeluje obserwowalne sygnatury, sądy, wyniki, hasła i przepisy. Nie utrwala modelowo domniemanych relacji między stanowiskami.

## Cytowania i walidacja

Domyślna odpowiedź na zwykłe pytanie wyszukuje krótkie fragmenty po grupach pojęć. Dopasowanie wymaga związku z tematem, na przykład współwystąpienia osoby studiującej, składek i zwolnienia. W trybie domyślnym aplikacja podaje dokładną treść rozstrzygnięcia z metadanych lub dosłowny fragment. Brak materiału daje jawną odpowiedź, a pytanie uzupełniające służy wyłącznie określeniu stanu faktycznego. Polecenie `/analiza` uruchamia pełniejszą ścieżkę z ekspansją grafu. Krótką lub rozszerzoną syntezę można włączyć jawnie, a raport i eksport oznaczają zdania modelu.

Każdy fragment ma pozycję znakową w oryginalnym polu. Aplikacja weryfikuje przy odczycie zgodność tego zakresu z zachowanym JSON. Analizy wybierają tylko orzeczenia połączone ze sprawą zawierającą sygnaturę. Model otrzymuje ograniczony kontekst z identyfikatorami, sekcjami i metadanymi. Jego propozycje są odbierane strumieniowo w ustrukturyzowanym JSON. Przeglądarka dostaje statusy, a potem zaakceptowany raport i dowody.

Walidacja sprawdza format pojedynczego zdania, istnienie referencji, dokładny cytat, przypisanie sygnatur, związek słowny i typ sądu. Niezależne wywołanie lokalnego weryfikatora ocenia adekwatność, rolę i sprzeczności. Odebrany weryfikator może korzystać z osobno skonfigurowanego modelu. Jeżeli nie ma wystarczającego oparcia, system ponawia wyszukiwanie i próbuje sformułować raport ponownie. W razie braku zweryfikowanej syntezy pokazuje dosłowne przytoczenia lub informację o braku materiału. Końcowa zgodność cytatu z tekstem nie przesądza poprawności interpretacji prawnej. Proste pytanie o wynik sprawy wskazanej sygnaturą może zostać obsłużone bez modelu przez szablon odczytu metadanych CBOSA z identycznym przypisem do pola wyniku.

## Prywatność i wydajność

Treści spraw, notatki, obserwacje i prywatna historia znajdują się w osobnej bazie SQLite. Zapisana analiza ma snapshot dowodów, dzięki czemu zachowuje wersję używaną w chwili analizy. Indeksy CBOSA nie obejmują prywatnej bazy. Transakcja zatwierdzająca duży plik może potrzebować istotnej ilości dodatkowego miejsca na WAL i dane robocze. Dokładny skan wektorów nadaje się do pilotażu i ograniczonych podzbiorów. Pełny korpus wymaga pilota wydajności i oceny indeksu przybliżonego z filtrami.
