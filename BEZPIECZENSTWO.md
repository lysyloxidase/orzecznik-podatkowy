# Bezpieczeństwo i prywatność

- Warsztat domyślnie uruchamia się wyłącznie na `127.0.0.1`. Interfejs ogranicza nagłówek Host, wymaga lokalnych nagłówków modyfikacji i stosuje CSP bez skryptów w treści. Nie używa mechanizmów CORS do udostępniania interfejsu innym domenom.
- Inference korzysta wyłącznie z portu pętli zwrotnej, bez proxy z konfiguracji środowiska. Skrypty Ollama wyłączają funkcje chmurowe i logowanie treści żądań. Aplikacja sprawdza dostępność lokalnego modelu w rejestrze instancji, odrzuca zdalne oznaczenia i oczekuje metadanych lokalnego modelu.
- Aplikacja wysyła zapytania do Internetu w celu odczytu katalogu i plików NSA. Ścieżki są sprawdzane, a przekierowania pozostają wyłączone. Modele i aplikację pobiera się niezależnie. Notatki i sprawy pozostają w oddzielnej lokalnej bazie.
- Importer nie rozpakowuje archiwów na dysk według ich ścieżek. Weryfikuje typ członu, ścieżkę, rozmiar wiersza, poprawność JSON i zgodność identyfikatorów. Uszkodzony plik nie staje się aktywnym wydaniem.
- Treść źródeł i pytań trafia do modelu jako dane. Silnik nie dostaje narzędzi wykonawczych, a odpowiedzi przechodzą kontrolę przed renderowaniem. Warstwa prezentacji używa węzłów tekstowych. Złośliwa treść nadal może mieć wpływ na ocenę modelu, dlatego twarde sprawdzanie cytatów i ręczna weryfikacja pozostają częścią pracy.
- Logi dostępu są wyłączone. Błędy wejścia nie zawierają treści pola, pytania ani zapisu testowego. Operatorzy systemu i inne procesy uruchomione jako ten sam użytkownik mogą odczytać lokalne pliki i korzystać z serwerów na loopback.
- Dane na dysku dziedziczą ochronę systemu operacyjnego, a aplikacja nie szyfruje baz. Usunięcie rekordu jest usunięciem z aktywnej bazy i obowiązuje także dane zależne od usuwanej sprawy. Kopie, pliki WAL, obrazy dysku i eksporty podlegają własnej retencji. Szczególnej uwagi wymagają korekty anonimizacji NSA, ponieważ projekt zachowuje wersje i snapshoty jako materiał dowodowy.
- Kopie powstają z użyciem SQLite Backup API poza repozytorium. Zatrzymaj aplikację przed przywróceniem i zachowaj dodatkową kopię aktualnych baz. Politykę ochrony dysku i retencji dostosuj do wymagań kancelarii.

Weryfikacja obejmuje testy zachowania aplikacji i test przeglądarkowy. Projekt nie ma audytu zewnętrznego ani potwierdzenia zgodności regulacyjnej.
