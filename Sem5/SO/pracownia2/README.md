# Systemy operacyjne – pracownia nr 2 „System plików”

Treść zadania jest na SKOS-ie. To repozytorium zawiera szkielet rozwiązania
i testy lokalne.

| Ścieżka | Zawartość |
|---|---|
| `ext2fs.c` | szkielet rozwiązania – piszesz kod **wyłącznie** w blokach `#ifdef STUDENT` … `#endif /* !STUDENT */` (jeden z nich jest na Twój kod pomocniczy) |
| `ext2fs.h`, `ext2fs_defs.h` | interfejs biblioteki i dyskowe struktury danych ext2 |
| `ext2test.c` | interaktywna przeglądarka systemu plików: `./ext2test [obraz]` |
| `ext2list.c` | drukuje wszystkie pliki systemu plików: `./ext2list [obraz]` |
| `listfs.c` | to samo dla zamontowanego katalogu (do porównań) |
| `ext2fuse.c` | (dla chętnych) sterownik FUSE: `make ext2fuse` (wymaga libfuse 2) |
| `md5c.c`, `md5.h` | suma kontrolna MD5 |
| `Makefile` | `make`, `make test`, `make format`, `make clean` |
| `testy/` | testy lokalne i ich dane |

Własne funkcje pomocnicze, makra, zmienne globalne i dodatkowe `#include`
umieszczaj w bloku `#ifdef STUDENT` na początku `ext2fs.c`, za definicjami
typów i zmiennych globalnych – przed nim są prototypy `blk_get`, `blk_put`,
`ext2_inode_read` i `ext2_blkptr_read`, więc możesz z nich korzystać.

Nie zmieniaj plików innych niż `ext2fs.c` (w tym katalogów `testy/`
i `.github/`), a w `ext2fs.c` – kodu poza blokami `#ifdef STUDENT`. Sprawdzarka buduje rozwiązanie z własnych kopii pozostałych
plików, a rozwiązanie, w którym zmieniono kod `ext2fs.c` poza blokami, jest
**odrzucane** (0 pkt). Zmiany odstępów, komentarzy i kolejności dyrektyw
`#include` (np. po `make format` albo formatowaniu w edytorze) są dozwolone. W nagłówku `ext2fs.c` wpisz swoje imię, nazwisko i numer
indeksu.

## Czego potrzebujesz

Linuksa (może być WSL) z kompilatorem gcc, programem make, biblioteką
readline z plikami nagłówkowymi i interpreterem python3 (≥ 3.9) do testów:

```bash
sudo apt install build-essential libreadline-dev python3 curl xz-utils   # Debian, Ubuntu
sudo pacman -S --needed base-devel readline python curl xz              # Arch
```

Testy korzystają z obrazu systemu plików `debian9-ext2.img` (510 MB po
rozpakowaniu). `make test` pobiera go (126 MB) za pierwszym razem; możesz to
też zrobić osobno poleceniem `make obraz`. Obraz jest wpisany do
`.gitignore` – **nie dodawaj go do repozytorium**.

## Testowanie

```bash
make          # buduje ext2test, ext2list i listfs
make test     # testy lokalne
```

`make test` (lub równoważne dawne `make grade`) najpierw sprawdza, czy
w `ext2fs.c` nie zmieniono kodu poza blokami `#ifdef STUDENT` (tak samo jak
sprawdzarka), a potem dla każdego obrazu z katalogu `testy/dane` uruchamia `ext2list` i porównuje wydruk z wydrukiem wzorcowym
(wraz z liczbą zajętych bloków i i-węzłów), a następnie wykonuje zestaw
poleceń `ext2test` i porównuje ich wyniki z oczekiwanymi. Testowane są dwa
obrazy: `debian9-ext2.img` i mały obraz `lokalny` z kilkoma przypadkami
brzegowymi (dziura w pliku, długie dowiązanie symboliczne, skasowane wpisy
katalogu, pliki specjalne). Przydatne opcje:

```bash
python3 testy/testy.py -v              # wszystkie komunikaty o błędach
python3 testy/testy.py --tylko lokalny # tylko testy na wybranym obrazie
```

`ext2test` uruchomiony bez przekierowania wejścia działa interaktywnie.
Polecenia przyjmują ścieżki względne (względem katalogu bieżącego) albo
bezwzględne:

| Polecenie | Działanie |
|---|---|
| `ls [KATALOG]`, `cd KATALOG` | zawartość katalogu, zmiana katalogu |
| `stat PLIK`, `namei ŚCIEŻKA` | metadane pliku, numer i-węzła |
| `readlink DOWIĄZANIE` | cel dowiązania symbolicznego |
| `read PLIK` | zawartość pliku zwykłego (szesnastkowo) |
| `md5 PLIK [POZ [DŁ]]` | suma MD5 pliku albo jego fragmentu (jedno wywołanie `ext2_read`) |
| `blocks PLIK` | adresy fizyczne kolejnych bloków pliku (`ext2_blkaddr_read`) |
| `testb BLOK`, `testi I-WĘZEŁ` | czy blok / i-węzeł jest zajęty |

Polecenia można też podać na standardowym wejściu, np.
`printf 'ls /\nstat /etc/passwd\n' | ./ext2test` – tak robią testy.

Zawartość obrazu (wzorzec dla `ext2list`) znajdziesz w pliku
`testy/dane/debian9-ext2.lista.xz` (`xzcat testy/dane/debian9-ext2.lista.xz`).
Do własnych eksperymentów przydaje się `debugfs` z pakietu e2fsprogs, np.
`debugfs -R 'stat /etc/passwd' debian9-ext2.img`.

## Oddawanie i ocena

Samo `git push` zapisuje pracę w repozytorium, ale **nie uruchamia oceny**.
Do oceny zgłaszasz rozwiązanie, wypychając nowy tag z nazwą zaczynającą się
od `submit/` (np. `submit/1`, `submit/oddanie-1`); oceniany jest commit,
na który wskazuje tag. Każde zgłoszenie wymaga nowej nazwy tagu. Po
`git commit` wykonaj:

```bash
git push
git tag submit/oddanie-1
git push origin submit/oddanie-1
```

Sprawdzarka:

1. sprawdza, czy kod `ext2fs.c` poza blokami `#ifdef STUDENT` nie został
   zmieniony;
2. kompiluje rozwiązanie w kontenerze Ubuntu 24.04 (gcc 13) z flagami
   z `Makefile` (`-Wall -Wextra -Werror`, AddressSanitizer) – każde
   ostrzeżenie kompilatora jest błędem kompilacji;
3. uruchamia te same testy co `make test` (z innym zestawem poleceń
   `ext2test`) oraz testy na **dodatkowych obrazach ext2** z przypadkami
   brzegowymi opisanymi w treści zadania: bloki pośrednie wszystkich
   poziomów (także potrójnie pośrednie), dziury również w miejscu bloków
   pośrednich, dowiązania symboliczne różnej długości, duże i indeksowane
   katalogi, skasowane wpisy katalogów, wiele grup bloków, wszystkie typy
   plików.

Za zadanie można dostać **20 pkt**; każdy test jest zaliczany w całości albo
wcale:

| Test | Punkty |
|---|---|
| kompilacja bez błędów i ostrzeżeń | 2 |
| `debian9-ext2.img`: wydruk `ext2list` (dawne `make grade`) | 6 |
| `debian9-ext2.img`: polecenia `ext2test` | 2 |
| obraz z blokami pośrednimi i dziurami: wydruk `ext2list` + polecenia `ext2test` | 2 + 2 |
| obraz z dowiązaniami symbolicznymi: wydruk + polecenia | 1 + 1 |
| obraz z katalogami: wydruk + polecenia | 1 + 1 |
| obraz z wieloma grupami bloków: wydruk + polecenia | 1 + 1 |

Rozwiązanie, które się nie kompiluje (także z powodu ostrzeżeń) albo
w którym zmieniono kod `ext2fs.c` poza blokami `#ifdef STUDENT`, dostaje
0 pkt. Ocena trwa kilka minut; jej przebieg widać w zakładce **Actions**, a wynik
z punktami i opisem błędów – w wydaniu **Submission submit/…** w zakładce
**Releases**. Każda ocena zużywa minuty GitHub Actions ze wspólnej puli,
więc przed zgłoszeniem uruchom testy lokalne. Ocenie podlega ostatnie
zgłoszenie wypchnięte przed terminem.

Kod rozwiązania musisz napisać samodzielnie, bez użycia modeli AI – wolno nimi
generować jedynie dodatkowe testy, niepodlegające ocenie (zob. treść zadania).
