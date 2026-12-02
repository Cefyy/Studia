# Systemy operacyjne — Lista zadań nr 7

*Na zajęcia 1–3 grudnia 2026*

Należy przygotować się do zajęć czytając następujące materiały:

- [1, rozdziały 4.14–4.18, 15.2, 15.5, 17.2, 17.4],
- [3, rozdziały 4.1, 4.2, 10.6].

> **UWAGA!** W trakcie prezentacji należy być gotowym do zdefiniowania pojęć oznaczonych wytłuszczoną czcionką.

---

## Zadanie 1

Czemu fragmentacja systemu plików jest szkodliwym zjawiskiem? Zreferuj artykuł [*The new ext4 filesystem: current status and future plans*](https://www.kernel.org/doc/ols/2007/ols2007v2-pages-21-34.pdf). Opisz w jaki sposób odroczony przydział bloków (*ang. delayed allocation*) [§3.2] zapobiega powstawaniu fragmentacji. Wytłumacz jak zakresy (*ang. extents*) [§2.2] pomagają w ograniczaniu rozmiaru metadanych przechowujących adresy bloków należących do danego pliku. Czy po defragmentacji systemu plików `ext4` liczba wolnych bloków może wzrosnąć? Jak mógłby wyglądać najprostszy algorytm defragmentacji [§3.3]?

## Zadanie 2

Przy użyciu programu `debugfs(8)` dla wybranej instancji systemu plików `ext4` (np. partycja przechowująca główny system plików Twojej instalacji systemu Linux) pokaż:

- fragmentację systemu plików (`freefrag`) i informacje o grupach bloków (`stats`),
- zakresy bloków z których składa się wybrany duży plik (`extents`),
- że dowiązanie symboliczne może być przechowywane w i-węźle (`idump`),
- do jakiego pliku należy wybrany blok (`blocks`, `icheck`, `ncheck`),
- reprezentację liniową małego katalogu (`bdump`).

> **Ostrzeżenie!** Narzędzie `debugfs` działa domyślnie w trybie tylko do odczytu, więc możesz go bezpiecznie używać na swoim komputerze. Trybu do odczytu i zapisu używasz na własną odpowiedzialność!

## Zadanie 3

Czym różni się księgowanie metadanych od księgowania danych? Na podstawie wydruku polecenia `logdump` programu `debugfs` i [opisu struktur dyskowych `ext4`](https://ext4.wiki.kernel.org/index.php/Ext4_Disk_Layout) opisz format dziennika. Opisz znaczenie poszczególnych bloków z których może składać się pojedyncza transakcja. Czemu operacje składowane w dzienniku muszą być idempotentne?

## Zadanie 4

Rura `pipe(7)` to jednokierunkowe narzędzie do komunikacji międzyprocesowej. Co robi operacja `read(2)` i `write(2)`, jeśli bufor rury jest odpowiednio pusty albo pełny? Jakie gwarancje daje nam operacja `write` na rurze, do której pisze wiele procesów – każdy z nich wiersze tekstu nie dłuższe niż `PIPE_BUF`? Weźmy potok utworzony poleceniem `ps -ef | grep sh | wc -l`. Czemu wszystkie procesy należące do potoku zakończą się bez interwencji powłoki, jeśli co najmniej jeden z nich umrze? Kiedy operacje `read` i `write` na rurze zwracają „short count” (czyli mniej danych niż próbowaliśmy odczytać/zapisać)? Jak można połączyć rodzica i dziecko rurą, która została utworzona po uruchomieniu dziecka?

## Zadanie 5

Korzystając z poleceń `stat` i `ls -lia` zaprezentuj jak jądro systemu operacyjnego trawersuje ścieżkę bezwzględną `/usr/bin/cc`. Od jakiego numeru i-węzła algorytm zaczyna działanie? Skąd sterownik uniksowego systemu plików wie gdzie na dysku znajduje się *i*-ty bajt pliku? Próba utworzenia dowiązania do pliku `/proc/version` kończy się błędem `EXDEV`. Czemu nie możemy tworzyć dowiązań (tak zwanych *hard link*) do plików znajdujących się w obrębie innych zamontowanych systemów plików?

> **Uwaga!** Autor zadania zakłada, że studenci korzystają z systemu plików `ext4`.

---

Ściągnij ze strony przedmiotu archiwum `so26_lista_7.tar.gz`, następnie rozpakuj i zapoznaj się z dostarczonymi plikami.

> **UWAGA!** Można modyfikować tylko te fragmenty programów, które zostały oznaczone w komentarzu napisem `TODO`.

## Zadanie 6 (2)

*(Pomysłodawcą zadania jest Tomasz Wierzbicki.)*

Program `mergesort` odczytuje ze standardowego wejścia liczbę naturalną *n*, po czym czyta *n* liczb całkowitych. Program realizuje algorytm sortowania przez scalanie. Proces główny zajmuje się wczytywaniem danych wejściowych i drukowaniem posortowanego ciągu. Żeby posortować liczby, program uruchamia podproces, który wykonuje procedurę `Sort`. Rozmawia z nim przy pomocy gniazda domeny uniksowej `unix(7)`, które tworzy z użyciem `socketpair(2)`, czyli lokalnej dwukierunkowej metody komunikacji międzyprocesowej. Jeśli proces sortujący otrzyma od rodzica pojedynczą liczbę, to natychmiast odsyła ją swojemu rodzicowi i kończy działanie. Jeśli dostanie więcej liczb, to startuje odpowiednio lewe i prawe dziecko, po czym za pomocą procedury `SendElem` przesyła im liczby do posortowania. Następnie wywołuje procedurę `Merge`, która odbiera od potomków posortowane ciągi, scala je i wysyła do procesu nadrzędnego.

Twoim zadaniem jest uzupełnienie procedury `Sort` tak by wystartowała procesy potomne i uruchomiła procedury `SendElem` i `Merge`. Należy odpowiednio połączyć procesy z użyciem gniazd oraz zamknąć niepotrzebne gniazda w poszczególnych procesach. Posługując się rysunkiem wyjaśnij strukturę programu. Kiedy tworzysz podprocesy i gniazda? Kiedy zamykasz niepotrzebne gniazda? Jak wygląda przepływ danych?

Skrypt `gen-nums.py` przyjmuje w linii poleceń *n*, czyli liczbę elementów do wygenerowania. Po uruchomieniu drukuje *n* na standardowe wyjście, po czym drukuje *n* losowych liczb całkowitych. Produkowane dane są w odpowiednim formacie do wprowadzenia do programu `mergesort`.

> **Uwaga!** Wszystkie procesy muszą działać w stałej pamięci. Rozwiązania nie spełniające tego warunku są niepoprawne!

---

## Literatura

- **[1]** „Advanced Programming in the UNIX Environment”, W. Richard Stevens, Stephen A. Rago, Addison-Wesley Professional, 3rd edition, 2013
- **[2]** „The Linux Programming Interface: A Linux and UNIX System Programming Handbook”, Michael Kerrisk, No Starch Press, 1st edition, 2010
- **[3]** „Systemy operacyjne”, Andrew S. Tanenbaum, Herbert Bos, Helion, wydanie czwarte, 2015
- **[4]** „Operating Systems: Three Easy Pieces”, Remzi H. Arpaci-Dusseau, Andrea C. Arpaci-Dusseau — <https://pages.cs.wisc.edu/~remzi/OSTEP/>
