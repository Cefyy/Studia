# Systemy operacyjne — Lista zadań nr 6

*Na zajęcia 24–26 listopada 2026*

Przed przystąpieniem do rozwiązywania zadań zapoznaj się z dokumentem: [*The Second Extended File System Internal Layout*](https://www.nongnu.org/ext2-doc/ext2.html)\*. W zadaniach 2–6 rozważamy pierwszą korektę `ext2` (*ang. revision 1*).

> \* Jako że strona działa niestabilnie, kopię w postaci pdf-a można pobrać ze SKOS-a.

> **UWAGA!** W trakcie prezentacji należy być gotowym do zdefiniowania pojęć oznaczonych wytłuszczoną czcionką.

---

## Zadanie 1

Wyjaśnij czym są punkty montażowe, a następnie wyświetl listę zamontowanych systemów plików i wyjaśnij co znajduje się w poszczególnych kolumnach wydruku. Które z punktów montażowych dają dostęp do instancji pseudo systemów plików? Na podstawie `mount(8)` wyjaśnij znaczenie następujących atrybutów punktów montażowych: `relatime`, `noexec` i `nodev`, a następnie podaj scenariusz, w którym ich zastosowanie jest pożądane.

> **Wskazówka:** Rozważ semantykę wymienionych atrybutów w kontekście systemu plików na przenośnym dysku USB.

## Zadanie 2

Korzystając z pól superbloku (*ang. superblock*) podaj wzór na wyliczenie wartości: rozmiaru bloku, liczby i-węzłów i bloków przechowywanych w grupie bloków (*ang. block group*), liczby wpisów tablicy deskryptorów grup bloków (*ang. block group descriptor table*). Wymień składowe należące do grupy bloków oraz podaj ich rozmiar w blokach. Które grupy bloków przechowują kopię zapasową superbloku i tablicy deskryptorów grup bloków?

## Zadanie 3

Podstawowymi operacjami na systemie plików są: wyzeruj lub zapal bit w bitmapie i-węzłów albo bloków, odczytaj blok bitmapy, wczytaj / zapisz i-węzeł albo blok pośredni (*ang. indirect block*) albo blok danych. Podaj listę kroków niezbędnych do realizacji funkcji dopisującej *n* bloków na koniec pliku. Zakładamy, że poszczególne kroki funkcji są zawsze wdrażane synchronicznie, a Twoja funkcja jako argument dostaje numer inoda opisującego modyfikowany plik. Zadbaj o to by funkcje nie naruszyły spójności systemu plików w przypadku awarii zasilania. Dopuszczamy powstawanie wycieków pamięci.

## Zadanie 4

Przy pomocy wywołania systemowego `rename(2)` można przenieść atomowo plik do katalogu znajdującego się w obrębie tego samego systemu plików. Czemu `rename` zakończy się błędem `EXDEV` kiedy próbujemy przenieść plik do innego systemu plików? Powtórz polecenia z zadania 3 dla funkcji przenoszącej plik między dwoma różnymi katalogami w obrębie tego samego systemu plików, poza argumentami `rename` dostajesz także numery i-węzłów katalogu źródłowego i docelowego. Zakładamy, że w katalogu docelowym jest wystarczająco dużo miejsca na dodanie wpisu. Pamiętaj, że wpis katalogu nie może przecinać granicy między blokami!

## Zadanie 5

Przy pomocy wywołania systemowego `unlink(2)` można usunąć plik niebędący katalogiem. Powtórz polecenia z zadania 3 dla funkcji usuwającej plik zwykły z katalogu. Kiedy możliwe jest odwrócenie operacji usunięcia pliku tj. odkasowania (*ang. undelete*)? Zauważ, że usunięcie pliku nie odbiera procesom możliwości czytania jego zawartości, o ile go otworzyły przed wywołaniem `unlink(2)`. Kiedy w takim razie plik zostanie faktycznie usunięty z dysku?

## Zadanie 6

Wyjaśnij co robi system plików `ext2` przy tworzeniu dowiązania twardego (*ang. hard link*) i symbolicznego (*ang. symbolic link*). Gdzie jest przechowywana zawartość dowiązania symbolicznego? Jak za pomocą dowiązania symbolicznego stworzyć w systemie plików pętlę? Kiedy jądro systemu operacyjnego ją wykryje i zwróci błąd `ELOOP`? Czemu pętli nie da się zrobić z użyciem dowiązania twardego?

## Zadanie 7

Na podstawie §3 artykułu [*A Directory Index for Ext2*](https://www.kernel.org/doc/ols/2002/ols2002-pages-425-438.pdf) opisz strukturę danych `HTree` i operację wyszukiwania wpisu katalogu o zadanej nazwie. Następnie wyświetl reprezentację `HTree` dużego katalogu, np. `/var/lib/dpkg/info`, używając polecenia `htree` programu `debugfs(8)`.
