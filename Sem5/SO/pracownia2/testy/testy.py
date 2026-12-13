#!/usr/bin/env python3
"""Testy lokalne pracowni „System plików”. Uruchamiaj przez „make test”.

Najpierw program sprawdza, czy w ext2fs.c nie zmieniono kodu poza blokami
„#ifdef STUDENT” (sprawdzarka odrzuca takie rozwiązania – 0 pkt). Następnie
dla każdego obrazu systemu plików z katalogu testy/dane:
  - uruchamia ./ext2list i porównuje wydruk z wydrukiem wzorcowym (tak jak
    dawne „make grade”), sprawdzając też liczbę zajętych bloków i i-węzłów;
  - wykonuje zestaw poleceń ./ext2test (ls, stat, readlink, blocks, md5,
    namei, testb, testi…) i porównuje ich wyniki z oczekiwanymi.

Sprawdzarka w classroom50 uruchamia te same testy oraz testy na dodatkowych
obrazach (przypadki brzegowe opisane w treści zadania), więc zaliczenie
testów lokalnych nie gwarantuje zaliczenia wszystkich testów sprawdzarki.

Opcje: -v (pełne komunikaty), --tylko NAZWA (np. --tylko lokalny).
"""
from __future__ import annotations

import argparse
import os
import pathlib
import sys
import tempfile

KATALOG = pathlib.Path(__file__).resolve().parent
REPO = KATALOG.parent
DANE = KATALOG / "dane"
SZABLON_EXT2FS = DANE / "ext2fs.c.szablon"

sys.path.insert(0, str(KATALOG))
import ext2testy as et  # noqa: E402


def kolor(kod: str) -> str:
    return f"\033[{kod}m" if sys.stdout.isatty() else ""


ZIELONY, CZERWONY, ZOLTY, POGRUB, RESET = (kolor("32"), kolor("31"), kolor("33"),
                                           kolor("1"), kolor("0"))


def uruchom(argv: list[str], stdin: bytes | None, limit: float) -> et.Uruchomienie:
    return et.uruchom_lokalnie(argv, stdin, limit, cwd=str(REPO))


def przygotuj_obraz(przypadek: dict, tmp: pathlib.Path) -> pathlib.Path | None:
    if "obraz" in przypadek:
        obraz = REPO / przypadek["obraz"]
        if not obraz.is_file():
            print(f"{CZERWONY}Brak pliku {przypadek['obraz']} – pobierz go poleceniem "
                  f"„make obraz” (robi to też „make test”).{RESET}")
            return None
        if et.sha256_pliku(obraz) != przypadek["sha256"]:
            print(f"{CZERWONY}Plik {przypadek['obraz']} jest uszkodzony albo "
                  f"zmieniony – usuń go i pobierz ponownie („make obraz”).{RESET}")
            return None
        return obraz
    obraz = tmp / przypadek["obraz_xz"].removesuffix(".xz")
    et.rozpakuj_obraz(DANE / przypadek["obraz_xz"], obraz)
    return obraz


def test_blokow() -> tuple[et.Wynik, bool]:
    """Kod ext2fs.c poza blokami #ifdef STUDENT ma być taki jak w szablonie
    (z dokładnością do komentarzy i odstępów). Drugi element wyniku mówi, czy
    w nagłówku zostało imię i nazwisko z szablonu."""
    nazwa = "ext2fs.c: kod poza blokami #ifdef STUDENT bez zmian"
    try:
        student = (REPO / "ext2fs.c").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return et.Wynik(nazwa, False, ["Brak pliku ext2fs.c."]), False
    zmiany = et.zmiany_poza_blokami(student,
                                    SZABLON_EXT2FS.read_text(encoding="utf-8"))
    domyslne = et.DOMYSLNE_IMIE in student
    if not zmiany:
        return et.Wynik(nazwa, True, []), domyslne
    return et.Wynik(nazwa, False, [
        "Zmieniono kod poza blokami #ifdef STUDENT – sprawdzarka odrzuci takie "
        "rozwiązanie (0 pkt). Własne funkcje pomocnicze umieszczaj w bloku na kod "
        "pomocniczy na początku pliku. Różnice (z pominięciem komentarzy, "
        "odstępów i kolejności #include):"] +
        ["  " + l for l in et.ogranicz(zmiany, 40)]), domyslne


def pokaz(wynik: et.Wynik) -> None:
    znak = f"{ZIELONY}OK{RESET}" if wynik.ok else f"{CZERWONY}BŁĄD{RESET}"
    print(f"  [{znak}] {wynik.nazwa} ({wynik.czas:.1f} s)")
    for k in wynik.komunikaty:
        print(f"         {k}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Testy lokalne pracowni ext2.")
    ap.add_argument("-v", "--szczegoly", action="store_true",
                    help="pokaż wszystkie komunikaty o błędach")
    ap.add_argument("--tylko", metavar="NAZWA", action="append",
                    help="uruchom tylko testy na wskazanym obrazie")
    args = ap.parse_args()
    if args.szczegoly:
        et.MAKS_KOMUNIKATOW = 10 ** 9

    for prog in ("ext2list", "ext2test"):
        if not (REPO / prog).is_file():
            print(f"{CZERWONY}Brak programu {prog} – najpierw uruchom „make”.{RESET}")
            return 1

    spis = et.wczytaj_przypadek(DANE / "przypadki.json")["przypadki"]
    wyniki: list[et.Wynik] = []
    print(f"{POGRUB}Testy lokalne pracowni „System plików”{RESET}")
    if not args.tylko:
        print(f"\n{POGRUB}Plik ext2fs.c{RESET}")
        wynik, domyslne = test_blokow()
        pokaz(wynik)
        wyniki.append(wynik)
        if domyslne:
            print(f"  {ZOLTY}Uwaga: wpisz swoje imię, nazwisko i numer indeksu "
                  f"w nagłówku ext2fs.c.{RESET}")
    with tempfile.TemporaryDirectory(prefix="ext2-testy-") as t:
        tmp = pathlib.Path(t)
        for plik in spis:
            przypadek = et.wczytaj_przypadek(DANE / plik)
            if args.tylko and przypadek["nazwa"] not in args.tylko:
                continue
            print(f"\n{POGRUB}Obraz „{przypadek['nazwa']}”{RESET}: {przypadek['opis']}")
            obraz = przygotuj_obraz(przypadek, tmp)
            if obraz is None:
                wyniki.append(et.Wynik(przypadek["nazwa"], False, ["brak obrazu"]))
                continue
            for wynik in (
                    et.test_listy(f"{przypadek['nazwa']}: wydruk ext2list", uruchom,
                                  "./ext2list", str(obraz), przypadek["lista"],
                                  przypadek["uzyte_bloki"], przypadek["uzyte_wezly"]),
                    et.test_sond(f"{przypadek['nazwa']}: polecenia ext2test", uruchom,
                                 "./ext2test", str(obraz), przypadek["sondy"])):
                pokaz(wynik)
                wyniki.append(wynik)
            if obraz.parent == tmp:
                obraz.unlink()

    zaliczone = sum(w.ok for w in wyniki)
    print()
    if wyniki and zaliczone == len(wyniki):
        print(f"{ZIELONY}{POGRUB}Zaliczono wszystkie testy lokalne "
              f"({zaliczone}/{len(wyniki)}).{RESET}")
        print("Zgłoś rozwiązanie do oceny, wypychając tag submit/… "
              "(zob. README.md). Sprawdzarka uruchomi więcej testów.")
        return 0
    print(f"{CZERWONY}{POGRUB}Zaliczono {zaliczone}/{len(wyniki)} testów "
          f"lokalnych.{RESET}")
    if not args.szczegoly:
        print("Pełne komunikaty: python3 testy/testy.py -v")
    return 1


if __name__ == "__main__":
    sys.exit(main())
