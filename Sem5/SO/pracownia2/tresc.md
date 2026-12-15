# Systemy operacyjne — Projekt programistyczny nr 2: „System plików”

*Termin oddawania: 15 grudnia 2026, godz. 23:59*

> **Wskazówka:** Programowanie na ostatnią chwilę jest bardzo złym pomysłem. Daj sobie trochę czasu na przemyślenie koncepcji!

---

## Wprowadzenie

Twoim zadaniem jest zaimplementowanie zbioru operacji w pliku `ext2fs.c` na dyskowej strukturze danych systemu plików `ext2`. Dzięki temu otrzymasz funkcjonujące narzędzia:

- `ext2test` służące do interaktywnego przeglądania zawartości systemu plików,
- `ext2list` drukujące zawartość wszystkich plików w systemie plików.

…z których będzie korzystać skrypt oceniający poprawność Twojego rozwiązania.

> **Wskazówka:** Przed przystąpieniem do pracy należy zapoznać się z [*The Second Extended File System Internal Layout*](https://www.nongnu.org/ext2-doc/ext2.html).

## Zamieszczanie rozwiązań

Rozwiązania będą zbierane i oceniane za pomocą systemu Classroom 50. Rozwiązania nadsyłane innymi środkami, np. pocztą elektroniczną, nie będą sprawdzane! Prowadzący dostarczy odnośnik do wygenerowania prywatnej wersji repozytorium, w którym należy umieścić rozwiązanie przed upływem terminu oddawania.

Samo wypchnięcie zmian poleceniem `git push` zapisuje pracę w repozytorium, ale nie zgłasza jej do oceny. Rozwiązanie zgłasza się, wypychając do repozytorium nowy znacznik (*ang. tag*) o nazwie zaczynającej się od `submit/`, np.:

```bash
git push
git tag submit/oddanie-1
git push origin submit/oddanie-1
```

Oceniany jest commit, na który wskazuje znacznik, a każde zgłoszenie wymaga nowej nazwy znacznika. Ocenie podlega ostatnie zgłoszenie wypchnięte przed upływem terminu. Wynik z opisem błędów pojawia się po kilku minutach w wydaniu `Submission submit/...` w zakładce **Releases**. Każde zgłoszenie zużywa minuty GitHub Actions ze wspólnej puli – przed zgłoszeniem należy uruchomić testy lokalne.

Autor zadania zastrzega, że procedura testowania oraz pliki `ext2list.c` i `ext2test.c` mogą ulec zmianie. W związku z tym może zajść potrzeba zsynchronizowania repozytorium rozwiązania studenta z repozytorium głównym zadania. Instrukcje, jak tego dokonać, zostaną przekazane w razie potrzeby.

Prowadzący może przejrzeć kod każdego zgłoszonego rozwiązania. W repozytorium mają się znaleźć wyłącznie zmiany, które są częścią rozwiązania i zostały przygotowane przez studenta. Oznacza to, że należy się wystrzegać modyfikacji kodu, który został dostarczony.

Zadaniem studenta jest uzupełnienie brakujących fragmentów programu zawartych w wierszach począwszy od dyrektywy `#ifdef STUDENT` do najbliższego wystąpienia dyrektywy `#endif /* !STUDENT */`. Blok umieszczony za deklaracjami zmiennych globalnych (przed procedurami bufora bloków) jest przeznaczony na własny kod pomocniczy: funkcje, makra, zmienne i dyrektywy `#include`; tuż przed nim podano prototypy m.in. `blk_get` i `blk_put`. Rozwiązanie, w którym zmodyfikowano fragmenty kodu leżące poza wyznaczonymi miejscami, zostanie automatycznie odrzucone przez sprawdzarkę! Zmiany samych odstępów, komentarzy i kolejności dyrektyw `#include` (np. wynikające z polecenia `make format`) są dozwolone. Sprawdzarka kompiluje rozwiązanie z własnych kopii pozostałych dostarczonych plików, więc ich modyfikacje nie mają wpływu na ocenę.

## Samodzielność rozwiązania

Nie można korzystać z żadnych innych źródeł bez zgody wykładowcy. Haniebne jest skopiowanie lub zmodyfikowanie rozwiązania studentów z naszej lub innych uczelni albo wykorzystanie innych implementacji dostępnych w zasobach sieci Internet i przedstawienie ich jako własnego rozwiązania.

**Użycie sieci neuronowych.** Kod źródłowy rozwiązania musi być napisany samodzielnie przez studenta – nie wolno generować go ani uzupełniać modelami AI (czaty, asystenci programowania itp.). Dodatkowe testy, jako niepodlegające ocenie, można wygenerować z użyciem modeli AI.

> **UWAGA!** Wykrycie niesamodzielnej pracy będzie skutkować natychmiastowym wydaleniem studenta z kursu, zgłoszeniem przypadku do komisji antyplagiatowej i rozmową z dziekanem dotyczącą kodeksu studiowania.

## Specyfikacja

Dostarczony szkielet robi kilka założeń co do konfiguracji systemu plików `ext2`. Twój kod musi obsługiwać wyłącznie dyskowe struktury danych z pierwszej rewizji systemu `ext2`. Bloki systemu plików mają zawsze rozmiar 1024 bajtów.

Poniżej podano zestaw funkcji będących punktami wejścia w kod systemu plików. Są one odpowiednikami podzbioru operacji oferowanych przez `vnodeops(9)` i `vfsops(9)`, które służą do implementacji pewnych usług jądra oraz wywołań systemowych operujących na plikach:

- `ext2_mount` – tworzy reprezentację w pamięci operacyjnej systemu plików przechowywanego w zadanym pliku. Wczytuje i weryfikuje superblok oraz tablicę deskryptorów grup bloków. Po wykonaniu tej procedury system plików jest gotowy do działania. Służy do implementacji wywołania systemowego `mount(2)`.
- `ext2_lookup` – służy do wyszukiwania pliku o podanej nazwie w katalogu zadanym numerem i-węzła. Bazuje na tym algorytm `namei(9)` tłumaczenia ścieżek na i-węzły, który z kolei służy do implementacji wywołania systemowego `open(2)` i wielu innych.
- `ext2_read` – służy do odczytania fragmentu zawartości pliku o zadanym i-węźle. Musi umieć znaleźć bloki o odpowiednich adresach, wczytać je do pamięci, po czym skopiować ich fragmenty do wskazanego bufora. System plików może korzystać z tej procedury do wczytywania zawartości plików specjalnych (katalogi, dowiązania symboliczne). Służy do implementacji wywołania systemowego `read(2)`.
- `ext2_readdir` – wczytuje z katalogu, zadanego numerem i-węzła, wpis spod określonego offsetu. Funkcja jest wykorzystywana przez `ext2_lookup` do przejrzenia katalogu w poszukiwaniu pliku o zadanej nazwie. Służy do implementacji wywołania systemowego `getdirentries(3)`.
- `ext2_readlink` – za pomocą tej funkcji można przeczytać zawartość dowiązania symbolicznego wskazanego przez numer i-węzła. Jądro wykorzystuje je w `namei(9)` do rozwiązywania ścieżek. Służy do implementacji wywołania systemowego `readlink(2)`.
- `ext2_stat` – tłumaczy metadane zawarte we wskazanym i-węźle na uniwersalny format `vattr(9)` zrozumiały dla podsystemu Virtual File System. Służy do implementacji wywołania systemowego `stat(2)`, które wypełnia strukturę `stat`.

Poniżej podano funkcje, które są częścią niskopoziomowego interfejsu dostępu do dyskowych struktur danych systemu plików `ext2`. Powyższe funkcje będą korzystać z tej abstrakcji, żeby ukryć złożoność pewnych akcji:

- `ext2_block_used` – sprawdza, czy blok o podanym adresie jest używany. Musi wyznaczyć grupę bloków, do której należy wskazany blok, a następnie pobrać z bufora blok z bitmapą bloków i sprawdzić odpowiedni bit.
  **Pamiętaj:** Bloki przechowują wszystkie metadane systemu plików oraz dane plików.
- `ext2_inode_used` – jak wyżej, ale dla wskazanego numeru i-węzła.
- `ext2_inode_read` – sprawdza, czy dany i-węzeł jest zajęty, wyznacza odpowiednią grupę bloków, pobiera z bufora blok przechowujący dany i-węzeł, a następnie kopiuje i-węzeł we wskazane miejsce.
  **Pamiętaj:** Nie wolno Ci czytać i-węzłów, które nie są używane!
- `ext2_blkptr_read` – pobiera z bufora blok przechowujący adresy bloków, a następnie wybiera z niego wartość wskaźnika o zadanym indeksie.
  **Pamiętaj:** Nie wolno Ci czytać bloków, które nie są używane!
- `ext2_blkaddr_read` – jest to najbardziej złożona funkcja w tym zbiorze. Tłumaczy adresy bloków pliku (tj. adresy logiczne) na adresy bloków na dysku (tj. adresy fizyczne). W zależności od rozmiaru pliku oraz numeru bloku pliku będzie trzeba odnaleźć odpowiedni wskaźnik na blok dysku. W tym celu będziesz korzystać ze wskaźników przechowywanych w i-węźle i potencjalnie w blokach pośrednich.

System plików komunikuje się z dyskiem, wczytując i zapisując całe bloki. Tj. żeby zmodyfikować jeden bajt w bloku, należy: wczytać blok do bufora w pamięci operacyjnej, zmodyfikować pożądany bajt w buforze, a następnie zapisać bufor na dysk. Żeby symulować dostęp do dysku, dostarczono interfejs bufora bloków dyskowych, który jest najbardziej niskopoziomowym interfejsem dostępu do danych systemu plików. Każdy bufor przechowuje 1024 bajty. Liczba buforów jest z góry zadana za pomocą stałej `NBLOCKS`:

- `blk_alloc` – przydziela blok z listy pustych bloków. Jeśli nie ma wolnych pustych bloków, to zwraca jakiś wypełniony blok, który będzie musiał być wyczyszczony. Wymagane do działania `blk_get`.
- `blk_get` – pobiera blok z bufora. Może pobrać albo blok z metadanymi systemu plików (wtedy indeks jest adresem fizycznym), albo określony blok pliku (wtedy indeks jest adresem logicznym).
  **Pamiętaj:** Nieużywany blok należy zwrócić do bufora!
- `blk_put` – zwraca blok do bufora. Należy wywołać tę funkcję na bloku, którego nie będziemy już przetwarzać w bieżącej operacji.

## Sprawdzanie poprawności

Programy `ext2list` i `ext2test` przyjmują opcjonalny argument – ścieżkę do obrazu systemu plików (domyślnie `debian9-ext2.img`; obraz pobiera polecenie `make obraz`, nie należy go dodawać do repozytorium).

Program `ext2list` wydrukuje listę wszystkich plików w systemie plików wraz z ich właściwościami, dodatkowo dla plików zwykłych wyliczy sumę kontrolną, a dla dowiązań symbolicznych wypisze ich zawartość. Wydruk zostanie porównany z wydrukiem referencyjnym (przykładowe wiersze poniżej), a różnice zostaną wypisane. Porównana zostanie również liczba zajętych bloków i i-węzłów, którą `ext2list` drukuje na standardowe wyjście błędów.

```text
# plik zwykły
path=./sbin/e2fsck ino=110167 mode=100755 nlink=1 uid=0 gid=0 size=344824
atime=1515801802 mtime=1485910495 ctime=1515801746
md5=f71589ce5a79ca0736f91d0ac54a4a27
# katalog
path=./var/lib ino=40802 mode=40755 nlink=12 uid=0 gid=0 size=1024
atime=1515803007 mtime=1515802979 ctime=1515802979
# dowiązanie symboliczne
path=./usr/bin/vi ino=52304 mode=120777 nlink=1 uid=0 gid=0 size=20
atime=1515802060 mtime=1515801763 ctime=1515801763
target=/etc/alternatives/vi
# plik urządzenia
path=./dev/tty ino=49777 mode=20666 nlink=1 uid=0 gid=0 size=0
atime=1515801737 mtime=1515801737 ctime=1515801737
```

Program `ext2test`, gdy jego standardowe wejście nie jest terminalem, wykonuje kolejno podane polecenia (m.in. `ls`, `stat`, `readlink`, `blocks`, `md5`, `namei`, `testb`, `testi`), a ich wyniki zostaną porównane z oczekiwanymi. Polecenia te sprawdzają także kody błędów opisane w komentarzach w pliku `ext2fs.c` oraz odczyt dowolnych fragmentów plików procedurą `ext2_read`.

Testy lokalne (`make test`) korzystają z obrazu `debian9-ext2.img` i małego obrazu z kilkoma przypadkami brzegowymi. Sprawdzarka w systemie Classroom 50 wykonuje te same rodzaje testów na obrazie `debian9-ext2.img` oraz na dodatkowych obrazach z przypadkami brzegowymi, m.in.: bloki potrójnie pośrednie, dziury w miejscu bloków pośrednich, dowiązania różnej długości, duże i indeksowane katalogi, skasowane wpisy katalogów, wiele małych grup bloków, pliki wszystkich typów.

## Wskazówki od wykładowcy

Zasadniczo dyskowa struktura danych systemu plików `ext2` jest łatwa do zrozumienia. Jest jednak kilka założeń i przypadków brzegowych, które są nieoczywiste dla studentów, więc powtórzmy je poniżej:

- Adresy bloków oraz numery i-węzłów zaczynają się od jedynki. Wartość zerowa ma specjalne znaczenie!
- Jedną z metod kasowania plików w katalogach jest ustawienie we wpisie katalogu (*ang. directory entry*) numeru i-węzła na zero. Taki nieużytek należy zwyczajnie pominąć. Inną metodą jest dołączenie miejsca zajmowanego przez wpis do poprzedzającego go wpisu (przez zwiększenie jego długości `de_reclen`) – dlatego po katalogu należy się poruszać wyłącznie za pomocą `de_reclen`. Tak samo przy odczycie liniowym wyglądają bloki indeksu katalogów z cechą `dir_index`.
- Zawartość krótkich (do 59 bajtów) dowiązań symbolicznych jest przechowywana bezpośrednio w i-węźle w miejscu na wskaźniki na bloki. Dla dłuższych dowiązań zostaje przydzielony blok danych.
- Dziury w plikach wyrażane są poprzez adresy bloków równe zeru. Zerowy adres bloku pośredniego oznacza, że wszystkie bloki pliku osiągalne za jego pośrednictwem są dziurami.
- Tablica `i_blocks` w i-węźle ma `EXT2_NADDR` (15) elementów: `EXT2_NDADDR` (12) adresów bloków bezpośrednich oraz `EXT2_NIADDR` (3) adresy bloków pośrednich – kolejno pojedynczo, podwójnie i potrójnie pośredniego.
- Na wykładzie nie omówiono wszystkich szczegółów – koniecznie przeczytaj dokumentację! Przykładowo: bity bitmap numerowane są od najmłodszego bitu każdego bajtu, tj. stan pierwszego bloku (i-węzła) grupy opisuje bit 0 bajtu 0, ósmego – bit 7 bajtu 0, a dziewiątego – bit 0 bajtu 1. Ostatnia grupa bloków może być niepełna.

## Ocena

W komentarzu w nagłówku pliku `ext2fs.c` należy wpisać swoje imię, nazwisko oraz numer indeksu, oświadczając, że jest się jedynym autorem kodu źródłowego.

Zgłoszone rozwiązanie (znacznik `submit/...`) zostanie automatycznie ocenione w GitHub Actions: sprawdzarka skompiluje je w kontenerze Ubuntu 24.04 (`gcc 13`) z flagami z pliku `Makefile`. Rozwiązania generujące błędy albo ostrzeżenia kompilacji będą odrzucane (0 punktów). Za zadanie można otrzymać 20 punktów; każdy test jest zaliczany w całości albo wcale:

- 2 punkty za kompilację bez błędów i ostrzeżeń;
- 8 punktów za obraz `debian9-ext2.img`: 6 za wydruk `ext2list` i 2 za polecenia `ext2test`;
- 4 punkty (2 + 2 za wydruk i polecenia) za obraz z blokami pośrednimi i dziurami;
- 2 punkty (1 + 1) za obraz z dowiązaniami symbolicznymi;
- 2 punkty (1 + 1) za obraz z katalogami;
- 2 punkty (1 + 1) za obraz z wieloma grupami bloków.
