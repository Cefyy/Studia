# Systemy operacyjne — Lista zadań nr 8

*Na zajęcia 8–10 grudnia 2026*

Należy przygotować się do zajęć czytając następujące materiały:

- [1, rozdziały 3.13, 4.4–4.5, 4.10, 8.11],
- [2, rozdziały 9, 13, 38, 39].

> **UWAGA!** W trakcie prezentacji należy być gotowym do zdefiniowania pojęć oznaczonych wytłuszczoną czcionką.

---

## Zadanie 1

Jakie zadania pełni procedura `exit(3)` z biblioteki standardowej? Opisz problemy z buforowaniem plików, które mogą wystąpić dla strumieni biblioteki `stdio(3)` w przypadku użycia wywołań `fork(2)`, `execve(2)` i `_exit(2)`. Jak zapobiec tym problemom? Jaka jest domyślna strategia buforowania strumienia związanego z:

- **(a)** plikiem terminala,
- **(b)** plikiem zwykłym,
- **(c)** standardowym wyjściem błędów `stderr`.

Piszesz program, który używa biblioteki `stdio`. Działanie programu da się przerwać sygnałem `SIGINT`. Ma on wtedy opróżnić wszystkie bufory otwartych strumieni i dopiero wtedy wyjść. Zaproponuj rozwiązanie pamiętając, że w procedurach obsługi sygnału nie wolno korzystać z funkcji, które nie są wielobieżne.

## Zadanie 2

W każdym z poniższych przypadków zakładamy, że początkowa tożsamość naszego procesu to: `ruid=1000`, `euid=0`, `suid=0`. Jakie ma znaczenie każdy z tych identyfikatorów? Jak zmieni się tożsamość procesu po wywołaniu następujących funkcji:

- **(a)** `setuid(2000)`,
- **(b)** `setreuid(-1, 2000)`,
- **(c)** `seteuid(2000)`,
- **(d)** `setresuid(-1, 2000, 3000)`.

Odpowiedź uzasadnij posługując się podręcznikami systemowymi `setuid(2)`, `setreuid(2)`, `setresuid(2)`.

Czy proces z tożsamością `ruid=0`, `euid=1000`, `suid=1000` jest uprzywilejowany? Odpowiedź uzasadnij.

## Zadanie 3

Na podstawie §38.2 i §38.3 wyjaśnij czemu programy uprzywilejowane należy projektować w taki sposób, by operowały z najmniejszym możliwym zestawem upoważnień (*ang. the least privilege*). Zreferuj wytyczne dotyczące projektowania takich programów. Zapoznaj się z §39.1 i wytłumacz czemu standardowy zestaw funkcji systemu uniksowego do implementacji programów uprzywilejowanych jest niewystarczający. Jak starają się to naprawić zdolności (*ang. capabilities*)? Dla nieuprzywilejowanego procesu posiadającego zdolności `CAP_DAC_READ_SEARCH` i `CAP_KILL` jądro pomija sprawdzanie upoważnień do wykonywania pewnych akcji – wymień je. Kiedy proces użytkownika może wysłać sygnał do innego procesu?

---

Ściągnij ze strony przedmiotu archiwum `so26_lista_8.tar.gz`, następnie rozpakuj i zapoznaj się z dostarczonymi plikami.

> **UWAGA!** Można modyfikować tylko te fragmenty programów, które zostały oznaczone w komentarzu napisem `TODO`.

## Zadanie 4 (2)

Program `writeperf` służy do testowania wydajności operacji zapisu do pliku. Nasz [microbenchmark](https://en.wikipedia.org/wiki/Microbenchmark) wczytuje z linii poleceń opcje i argumenty opisane dalej. Na standardowe wyjście drukuje *t* trójkątów (opcja `-t`) prostokątnych o boku złożonym z *l* znaków gwiazdki `*` (opcja `-l`). Jeśli standardowe wyjście zostało przekierowane do pliku oraz została podana opcja `-s`, to przed zakończeniem programu bufory pliku zostaną zsynchronizowane z dyskiem wywołaniem `fsync(2)`.

Program realizuje pięć wariantów zapisu do pliku:

- Każdą linię trójkąta zapisuje osobno wywołaniem `write(2)` (argument `write`).
- Używa strumienia biblioteki `stdio` bez buforowania (argument `fwrite`), z buforowaniem liniami (argument `fwrite-line`) i buforowaniem pełnym (argument `fwrite-full`).
- Wykorzystuje wywołanie systemowe `writev(2)` do zapisania do `IOV_MAX` linii na raz.

Twoim zadaniem jest odpowiednie skonfigurowanie bufora strumienia `stdout` z użyciem procedury `setvbuf(3)` oraz zaimplementowanie metody zapisu z użyciem `writev`.

Przy pomocy skryptu powłoki `writeperf.sh` porównaj wydajność wymienionych wcześniej metod zapisu. Uzasadnij przedstawione wyniki. Miej na uwadze liczbę wywołań systemowych (należy to zbadać posługując się narzędziem `strace(1)` z opcją `-c`) oraz liczbę kopii danych wykonanych celem przesłania zawartości linii do buforów dysku.

## Zadanie 5

Program `listdir` wypisuje zawartość katalogu w formacie przypominającym wyjście polecenia `ls -l`. Poniżej można znaleźć przykładowy wydruk, na którym widnieją odpowiednio: plik zwykły, dowiązanie symboliczne, urządzenie znakowe, plik wykonywalny z bitem `set-uid`, jeden katalog z ustawionym bitem `set-gid` i drugi z bitem `sticky`.

```text
-rw-r--r--  1 cahir cahir   2964 Fri Nov 15 14:36:59 2019 listdir.c
lrwxrwxrwx  1 cahir cahir     17 Mon Nov  4 11:14:49 2019 libcsapp -> ../csapp/libcsapp
crw--w----  1 cahir tty     4, 2 Tue Nov 12 08:42:33 2019 tty2
-rwsr-xr-x  1 root  root   63736 Fri Jul 27 10:07:37 2018 passwd
drwxrwsr-x 10 root  staff   4096 Mon Jan  9 13:49:40 2017 local
drwxrwxrwt 23 root  root   12288 Fri Nov 15 16:01:16 2019 tmp
```

Uzupełnij kod programu według wskazówek zawartych w komentarzach w kodzie źródłowym. Należy użyć:

- `fstatat(2)` do przeczytania metadanych pliku,
- `major(3)` i `minor(3)` do zdekodowania numeru urządzenia,
- `readlinkat(2)` do przeczytania ścieżki zawartej w dowiązaniu symbolicznym.

Implementacja iterowania zawartości katalogu będzie wymagała zapoznania się ze strukturą `linux_dirent` opisaną w podręczniku `getdents(2)`. Wywołanie systemowe `getdents` nie jest eksportowane przez bibliotekę standardową, zatem należało je wywołać pośrednio – zobacz plik `libcsapp/Getdents.c`.

## Zadanie 6

*(Pomysłodawcą zadania jest Tomasz Wierzbicki.)*

Program `primes` używa [Sita Eratostenesa](https://en.wikipedia.org/wiki/Sieve_of_Eratosthenes) do obliczania liczb pierwszych z przedziału od 2 do 10000. Proces główny tworzy dwóch potomków wykonujących procedurę `generator` i `filter_chain`, spiętych rurą `gen_pipe`. Pierwszy podproces wpisuje do rury kolejne liczby z zadanego przedziału. Drugi podproces tworzy łańcuch procesów filtrów, z których każdy jest spięty rurą ze swoim poprzednikiem. Procesy w łańcuchu powstają w wyniku obliczania kolejnych liczb pierwszych. Każdy nowy filtr najpierw wczytuje liczbę pierwszą *p* od poprzednika, po czym drukuje ją, a następnie kopiuje kolejne liczby z poprzednika do następnika za wyjątkiem liczb podzielnych przez *p*. Program musi poprawnie działać dla argumentu 10000 – w tym przypadku powinno zostać utworzonych 1229 + 2 podprocesów.

> **Uwaga!** Rozwiązania, które nie zapewniają pochówku umarłym dzieciom lub nie dbają o zamykanie nieużywanych końców rur, są uważane za błędne. Będziemy to sprawdzać poleceniem `ps` i `lsof`.

---

## Literatura

- **[1]** „Advanced Programming in the UNIX Environment”, W. Richard Stevens, Stephen A. Rago, Addison-Wesley Professional, 3rd edition, 2013
- **[2]** „The Linux Programming Interface: A Linux and UNIX System Programming Handbook”, Michael Kerrisk, No Starch Press, 1st edition, 2010
- **[3]** „Systemy operacyjne”, Andrew S. Tanenbaum, Herbert Bos, Helion, wydanie czwarte, 2015
- **[4]** „Operating Systems: Three Easy Pieces”, Remzi H. Arpaci-Dusseau, Andrea C. Arpaci-Dusseau — <https://pages.cs.wisc.edu/~remzi/OSTEP/>
