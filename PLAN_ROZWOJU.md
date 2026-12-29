# Plan rozwoju

1. Zweryfikować katalog, warunki ponownego użycia i rzeczywisty schemat CBOSA. Uruchomić import próbki z ograniczonego żądania HTTP.
2. Zachować rekordy źródłowe i ich wersje. Połączyć sprawy z orzeczeniami, zbudować FTS5, klasyfikację i graf ze śladami źródłowymi.
3. Połączyć FTS5, embeddingi i graf. Weryfikować cytowania przed wysłaniem jakiegokolwiek twierdzenia do przeglądarki.
4. Uruchomić warsztat z panelem źródeł, porównywaniem dokumentów, sprawami, eksportem, monitoringiem i lokalnymi ustawieniami.
5. Sprawdzić ścieżki instalacji, odtwarzanie po błędzie, wyszukiwanie i jakość cytowań. Zwiększać skalę dopiero po pomiarach małej próbki.

## Kolejne prace po pilotażu

1. Po publikacji pierwszych rzeczywistych przyrostów sprawdzić format, kolejność wydań, korekty anonimizacji i techniczny sposób wycofania zbiorów. Dodać testy zgodności z potwierdzonym formatem.
2. Zbudować oceniony przez doradcę zbiór pytań z różnych podatków, okresów i sądów. Osobno ocenić adekwatność cytowania, atrybucję argumentu, rozbieżności i trafność doboru analogii.
3. Zmierzyć przepustowość importu, miejsce, zużycie pamięci i wyniki rankingu po włączeniu modeli na większej próbie. Na tej podstawie wybrać rozwiązanie do dużego indeksu wektorowego i retencji wersji.
4. Uruchomić CI w prywatnym repozytorium i sprawdzić instalację na rzeczywistych komputerach Windows oraz macOS Intel. Przetestować instalację, harmonogram, kopię i przywracanie z kopii.
