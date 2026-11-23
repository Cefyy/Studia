# Systemy operacyjne – pracownia nr 1 „Obsługa sterownika”

Treść zadania jest na SKOS-ie. To repozytorium zawiera wszystko, czego
potrzebujesz do jego rozwiązania i przetestowania.

| Ścieżka | Zawartość |
|---|---|
| `so_driv.c` | szkielet rozwiązania – tu (i w kolejnych plikach `*.c`) piszesz swój kod |
| `Makefile` | `make` buduje `so_driv` ze wszystkich plików `*.c`; możesz go zmieniać |
| `include/so-driv-smok.h` | interfejs sterownika (tryby, `ioctl`, format danych) |
| `bin/so-driv-test-app` | aplikacja testowa |
| `sterownik/so-smok.ko` | sterownik dla jądra maszyny wirtualnej (6.18.57-2-lts) |
| `skrypty/zaladuj-smoka.sh` | ładuje sterownik i tworzy `/dev/smok` |
| `testy/` | testy lokalne |

Nie zmieniaj plików w `bin/`, `include/`, `sterownik/`, `testy/` i `.github/`.
Sprawdzarka ma własne kopie aplikacji testowej, sterownika i testów, a przed
kompilacją nadpisuje `include/so-driv-smok.h` swoją wersją.

## Testowanie

Sterownik ładuj **wyłącznie w dostarczonej maszynie wirtualnej** (login
`arch`, hasło `arch`), nigdy na własnym systemie.

W maszynie wirtualnej (po skopiowaniu repozytorium, np. przez `scp`):

```bash
make          # buduje so_driv
make test     # ładuje sterownik (jeśli trzeba) i uruchamia testy lokalne
```

Z komputera-gospodarza, przy działającej maszynie wirtualnej z przekierowanym
portem 8022:

```bash
make test-vm
```

To polecenie kopiuje katalog do `~/so-p1` w maszynie wirtualnej i uruchamia
tam `make test` (zapyta o hasło `arch`; możesz też skonfigurować klucz:
`ssh-copy-id -p 8022 arch@127.0.0.1`).

Przydatne opcje testów: `SZCZEGOLY=1 make test` pokazuje pełne wyjście także
dla zaliczonych testów, `TYLKO=sigusr2 make test` uruchamia wybrany test.
Aplikację testową możesz też uruchamiać ręcznie, włączając testy zmiennymi
środowiskowymi opisanymi w treści zadania. Zmienne `SO_TEST_*` docierają do
aplikacji testowej tylko wtedy, gdy Twój program przekaże jej swoje
środowisko (np. `execv`, `execl` albo `execve` z `environ`):

```bash
SO_TEST_READ=1 SO_TEST_DEBUG=1 ./so_driv bin/so-driv-test-app
```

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

Sprawdzarka buduje program poleceniem `make` w kontenerze z Arch Linuksem
i uruchamia więcej testów niż lokalnie (m.in. z losowym seedem sterownika).
Ocena trwa kilka minut; jej przebieg widać w zakładce **Actions**, a wynik
z punktami i opisem błędów – w wydaniu **Submission submit/…** w zakładce
**Releases**. Każda ocena zużywa minuty GitHub Actions ze wspólnej puli,
więc przed zgłoszeniem uruchom testy lokalne. Ocenie podlega ostatnie
zgłoszenie wypchnięte przed terminem. Szczegóły: treść zadania, sekcja
„Zgłaszanie rozwiązań”.

Kod rozwiązania musisz napisać samodzielnie (zob. treść zadania).
