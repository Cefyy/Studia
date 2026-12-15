# Systemy operacyjne — Projekt programistyczny nr 1: „Obsługa sterownika”

*Termin oddawania: 23 listopada 2026*

---

## Wprowadzenie

Twoim zadaniem jest zaimplementowanie aplikacji w przestrzeni użytkownika, która będzie się komunikowała z mało przydatnym sterownikiem znakowym, udającym akcelerator przetwarzający kod genetyczny. Operacje do wykonania będziesz otrzymywać od `so-driv-test-app`, która to aplikacja powinna zostać uruchomiona jako podproces Twojego programu.¹ ²

Wysokopoziomowo, Twoja aplikacja powinna zapewniać następujące funkcjonalności:

1. Uruchomienie aplikacji testowej jako podprocesu.
2. Odbieranie poleceń do wykonania od aplikacji testowej.
3. Konfigurowanie sterownika w jądrze.
4. Odczyt sekwencji genetycznych ze sterownika i przekazanie ich do aplikacji testowej.
5. Sprawdzanie żywotności (*ang. keep alive*) aplikacji testowej.

> ¹ Za zgłoszenie błędów w zadaniu, dostarczonych plikach źródłowych lub plikach binarnych, można dostać punkty bonusowe.
>
> ² Testy będą częściowo automatyczne. Ze względu na to, że zadanie to jest na pracowni po raz pierwszy, mogą się pojawić problemy/niestabilności, których nie przewidzieliśmy. Proszę zgłaszać takie przypadki.

## Specyfikacja

Twój program `so_driv` jest uruchamiany poleceniem `./so_driv <ścieżka>`, gdzie `<ścieżka>` to ścieżka do aplikacji testowej. Program powinien:

1. Uruchomić w osobnym procesie aplikację testową i:
   - **(a)** skonfigurować przekierowania `stdin` oraz `stdout` z aplikacji testowej do twojego programu – Twój program zapisuje do jej `stdin` i czyta z jej `stdout`;
   - **(b)** przekazać potok do zapisu na deskryptorze `3`;
   - **(c)** skonfigurować ignorowanie sygnału `SIGUSR2` przez aplikację testową;
   - **(d)** przekazać jej środowisko (zmienne środowiskowe) otrzymane przez Twój program – zmienne `SO_TEST_*` włączają testy aplikacji testowej;
2. Utworzyć czasomierz notyfikujący z użyciem systemu plików³ co 1 s zdarzenie, w wyniku którego zostanie wysłany sygnał `SIGUSR1` do aplikacji testowej.
3. Odczytywać na bieżąco wiadomości wysłane poprzez deskryptor `3` aplikacji testowej i po odebraniu każdego bajtu `'1'` wypisywać na `stdout` `Otrzymano Keep alive`. Jednym odczytem możesz potencjalnie otrzymać kilka takich wiadomości.
4. Po otrzymaniu `SIGUSR2`, wypisać na standardowe wyjście jedną linię z następującymi informacjami diagnostycznymi:
   - liczbę pełnych sekund, które upłynęły od startu programu (`S`);
   - liczbę otrzymanych wiadomości `Keep alive` (`K`).

   w formacie: `|S|K|`, np. `|14|3|`. Jeśli Twój program tworzy dodatkowe procesy (inne niż aplikacja testowa), linię `|S|K|` ma wypisać dokładnie jeden z nich.
5. Odczytywać na bieżąco dane, które aplikacja testowa zapisuje na swoje standardowe wyjście. Są to polecenia, każde w osobnej linii zakończonej znakiem `\n`. Polecenia należy obsługiwać zgodnie z następującą semantyką:
   - **(a)** `read N` – odczyt `1 ≤ N ≤ 2048` nukleotydów ze sterownika (tryb `RAW`) i przekazanie aplikacji testowej dokładnie `N` odczytanych bajtów;
   - **(b)** `block CCC N` – zlecenie sterownikowi policzenia liczby kodonów w kolejnych blokach oddzielonych kodonem `CCC` dla następnych `1 ≤ N ≤ 1024` nukleotydów (tryb `BLOCK`) i przekazanie aplikacji testowej dokładnie tych bajtów, które zwróciło wywołanie `read` na sterowniku (wraz z kończącym bajtem `\0`);
   - **(c)** `restart` – zrestartowanie sterownika.

   Odpowiedzi to surowe bajty ze sterownika – bez żadnych dodatkowych znaków. Polecenie nieznane lub z niepoprawnymi argumentami należy zgłosić na `stderr` i kontynuować działanie.
6. Należy zapewnić odpowiednią obsługę zdarzeń asynchronicznych z użyciem funkcji `poll` lub innej podobnej. Program nie może aktywnie czekać (*ang. busy waiting*) ani kończyć się z powodu przerwania wywołania systemowego przez sygnał (`EINTR`).
7. Jeśli aplikacja testowa zakończy swoje działanie, Twój program powinien wypisać na standardowe wyjście kod wyjścia (`W`) aplikacji lub numer sygnału (`S`), który zakończył działanie aplikacji w postaci: `Aplikacja testowa zakończyła działanie: (exit W|signal S)` i wyjść z kodem `2`. Po jego zakończeniu żaden z utworzonych przez niego procesów nie może dalej trzymać otwartego urządzenia `/dev/smok`. Przykłady:
   - **(a)** Jeśli aplikacja testowa wywołała `exit(1)`: `Aplikacja testowa zakończyła działanie: exit 1`
   - **(b)** Jeśli aplikacja testowa została zabita sygnałem o numerze 9: `Aplikacja testowa zakończyła działanie: signal 9`
8. Na standardowe wyjście wypisywać wyłącznie linie opisane w punktach 3, 4 i 7, każdą natychmiast po wystąpieniu zdarzenia (`stdout` prowadzi do pliku albo potoku, więc domyślnie jest buforowany). Komunikaty diagnostyczne należy wypisywać na `stderr`.

> ³ W tym celu przydadzą się funkcje z rodziny `timerfd_*`.

> **WAŻNE:** W swoim rozwiązaniu obowiązkowo użyj zmiennej o nazwie `x_ziovb`!

## Sterownik

Sterownik udostępnia urządzenie `/dev/smok`, które może być otwarte jednocześnie tylko raz. Interfejs (tryby, polecenia `ioctl`, format danych w trybie `BLOCK`) jest opisany w pliku nagłówkowym `include/so-driv-smok.h` w repozytorium zadania.

## Testowanie rozwiązań

Testowanie będzie się odbywało na maszynie wirtualnej⁴ zawierającej dystrybucję Arch Linux⁵ z jądrem LTS w wersji `6.18.57-2`. Obraz maszyny wirtualnej (plik `Arch-so-prac-1.qcow2`) jest dostępny na SKOS-ie. Login: `arch`, hasło: `arch`. Natomiast kompilacja będzie odbywała się z użyciem `gcc`.

> ⁴ Testowanie na własnym systemie operacyjnym, choć możliwe przy użyciu odpowiedniej wersji jądra, jest stanowczo odradzane. Nie należy uruchamiać niezaufanych plików binarnych, a tym bardziej nie należy ładować niezaufanych sterowników.
>
> ⁵ To znaczy, że jeśli ktoś dla celów lokalnych testów chce doinstalować jakieś pakiety, to powinien użyć `pacman` zamiast `apt`.

Maszynę wirtualną można uruchomić z użyciem QEMU przy pomocy polecenia:⁶

```bash
qemu-system-x86_64 -m 4G -smp 4 -cpu host -enable-kvm -drive format=qcow2,file=./Arch-so-prac-1.qcow2 -nic user,hostfwd=tcp::8022-:22
```

Pliki na maszynę wirtualną można skopiować z użyciem polecenia `scp`:⁷

```bash
scp -r -o NoHostAuthenticationForLocalhost=yes -P 8022 plik arch@127.0.0.1:
```

> ⁶ Polecenie to zakłada, że maszyna hosta jest w architekturze x86-64, w przypadku innej, np. AArch64, będzie zapewne potrzebna zmiana parametrów `-cpu` i `-enable-kvm`.
>
> ⁷ Serwer SSH uruchamia się chwilę po tym, jak maszyna wirtualna wyświetli terminal umożliwiający zalogowanie się. Odczekanie dodatkowych 20–30 sekund powinno być wystarczające.

W repozytorium zadania (zob. niżej) znajdziesz:

- `Makefile` – `make` buduje `so_driv` ze wszystkich plików `*.c` (możesz go zmieniać);
- `bin/so-driv-test-app` – aplikację testową;
- `sterownik/so-smok.ko` – sterownik dla jądra maszyny wirtualnej;
- `include/so-driv-smok.h` – opis interfejsu sterownika;
- `testy/` – testy lokalne.

W maszynie wirtualnej polecenie `make smok` ładuje sterownik i tworzy plik urządzenia `/dev/smok`, a `make test` buduje program i uruchamia podstawowe testy lokalne (w razie potrzeby najpierw ładuje sterownik). Na komputerze-gospodarzu polecenie `make test-vm` kopiuje katalog do działającej maszyny wirtualnej i uruchamia tam `make test`. Sterownik można też załadować ręcznie z użyciem `insmod` i wyładować przez `rmmod`; na maszynie nie ma reguł `udev` dla tego sterownika, więc plik urządzenia trzeba utworzyć poleceniem `mknod` (zob. `skrypty/zaladuj-smoka.sh`).

Testy wbudowane w aplikację testową można włączać przy pomocy zmiennych środowiskowych (wynik aplikacja testowa wypisuje na `stderr`: `[OK]` lub `[ERR]`; na początku wypisuje też otrzymane zmienne `SO_TEST_*`):

- `SO_TEST_BASE=1` – podstawowy test wypisujący, że aplikacja się uruchomiła i sprawdzający ignorowanie `SIGUSR2`.
- `SO_TEST_FD=1` – sprawdza, czy deskryptory `0`, `1` i `3` aplikacji testowej działają zgodnie ze specyfikacją.
- `SO_TEST_KEEP_ALIVE=1` – generuje 5 wiadomości keep alive.
- `SO_TEST_SERIA_KA=N` – wysyła `N ≤ 64` wiadomości keep alive jednym zapisem.
- `SO_TEST_SCENARIUSZ_SIGUSR2=1` – wysyła 2 wiadomości keep alive od razu i 1 po 3 s, a kończy się po 5,5 s (do ręcznego sprawdzania `|S|K|`).
- `SO_TEST_SIGUSR1=N` – gdzie `N` to liczba naturalna, sprawdza czy w ciągu `N` sekund aplikacja dostała `N±1` sygnałów `SIGUSR1`.
- `SO_TEST_READ=1` – przeprowadza podstawowe testy odczytu (`read`, `restart`, `block`).
- `SO_TEST_BLOCK=1` – różne kodony i długości w trybie `BLOCK`.
- `SO_TEST_EXIT=N` – po zakończeniu działania aplikacja zwraca kod wyjścia `N`.
- `SO_TEST_SYGNAL=N` – na koniec aplikacja kończy się sygnałem `N`.
- `SO_TEST_SEED=N` – seed generatora; musi być równy parametrowi `seed` sterownika (domyślnie `14`).
- `SO_TEST_DEBUG=1` – wypisuje na `stderr` wysyłane polecenia.

## Ocena

Zgłoszone rozwiązanie (zob. niżej *Zgłaszanie rozwiązań*) jest automatycznie oceniane w `classroom50`. Sprawdzarka buduje program poleceniem `make` w kontenerze z Arch Linuksem i uruchamia testy z własnymi kopiami aplikacji testowej i sterownika, które obejmują między innymi:

- wszystkie testy lokalne;
- sterownik załadowany z losowym parametrem `seed`;
- przeplatanie się zdarzeń i sygnałów (także w trakcie przesyłania danych);
- kontrolę deskryptorów rodzica i dziecka, środowiska przekazanego aplikacji testowej i wypisywania na bieżąco;
- brak aktywnego czekania: zużycie procesora i liczbę wybudzeń programu w czasie bezczynności (także `poll` z krótkim limitem czasu jest aktywnym czekaniem);
- czekanie na zdarzenia w `poll` (lub podobnej funkcji), użycie `timerfd` i otwarte urządzenie `/dev/smok` w trakcie obsługi poleceń;
- zakończenie aplikacji testowej kodem wyjścia i sygnałem oraz zwolnienie `/dev/smok` po zakończeniu programu.

Każdy test jest uruchamiany dwukrotnie i zaliczany tylko wtedy, gdy oba przebiegi są poprawne. Wynik (punkty za poszczególne testy i komunikaty o błędach) jest widoczny w zakładce **Actions** oraz w wydaniu (**Release**) utworzonym dla zgłoszenia. Zaliczenie testów lokalnych nie gwarantuje zaliczenia wszystkich testów sprawdzarki. Prowadzący może dodatkowo ocenić kod ręcznie (m.in. używanie wyłącznie funkcji `async-signal-safe` w procedurach obsługi sygnałów).

## Zgłaszanie rozwiązań

Rozwiązania należy zgłaszać przez repozytorium utworzone w `classroom50` po zaakceptowaniu zadania (link zostanie podany na SKOS-ie). Repozytorium musi zawierać plik `Makefile`, w wyniku działania którego powstaje plik wykonywalny `so_driv`. Nie modyfikuj katalogów `bin/`, `include/`, `sterownik/`, `testy/` ani plików w `.github/` – sprawdzarka korzysta z własnych kopii aplikacji testowej, sterownika i testów, a plik `include/so-driv-smok.h` przed kompilacją zastępuje swoją wersją.

Samo wypchnięcie zmian (`git push`) zapisuje je w repozytorium, ale nie uruchamia oceny. Zgłoszeniem do oceny jest wypchnięcie do repozytorium nowego tagu, którego nazwa zaczyna się od `submit/`, np. `submit/1`, `submit/2` albo `submit/oddanie-1`. Oceniany jest commit, na który wskazuje tag. Każde zgłoszenie wymaga nowej, wcześniej nieużytej nazwy, a po `submit/` nie może już wystąpić znak `/`. Aby zgłosić rozwiązanie, w katalogu repozytorium, po zatwierdzeniu zmian (`git commit`), wykonaj:

```bash
git push
git tag submit/oddanie-1
git push origin submit/oddanie-1
```

Ocena rozpoczyna się kilka sekund po wypchnięciu tagu i trwa kilka minut. Jej przebieg widać w zakładce **Actions** (zadanie `Autograde`), a wynik – w wydaniu `Submission submit/...` w zakładce **Releases**. Liczba zgłoszeń nie jest ograniczona, ale każda ocena zużywa minuty GitHub Actions ze wspólnej puli – przed zgłoszeniem uruchom testy lokalne (`make test`). Ocenie podlega ostatnie zgłoszenie wypchnięte przed terminem; zmiany wypchnięte bez tagu nie są oceniane.

## Wskazówki

Celowo nie wymieniono w treści wszystkich przypadków brzegowych, możesz jednak chcieć zwrócić uwagę na następujące kwestie:

- Poprawne zamykanie otwieranych deskryptorów plików.
- W funkcjach obsługujących sygnały używanie wyłącznie funkcji `async-signal-safe`.
- Pamiętaj, że nie jesteś w stanie określić, w jakiej kolejności po forku zostanie uruchomione dziecko i rodzic, a także jakie będzie opóźnienie między wznowieniem jednego procesu a drugiego.
- W komunikacji międzyprocesorowej nie masz gwarancji, ile wiadomości (zapisów) wykona jeden proces, zanim drugi zacznie odczytywać wiadomości.

## Użycie sieci neuronowych

Kod źródłowy aplikacji musi być napisany samodzielnie przez studenta. Natomiast dodatkowe testy, jako niepodlegające ocenie, można wygenerować z użyciem modeli AI.
