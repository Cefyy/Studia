"""Wspólny moduł testów pracowni „System plików” (ext2).

Używają go testy lokalne (testy/testy.py, uruchamiane przez „make test”)
oraz sprawdzarka w classroom50, która ma własną kopię tego pliku – zmiany
wprowadzone w nim przez studenta nie wpływają na ocenę.

Test składa się z uruchomienia programu (ext2list albo ext2test w trybie
wsadowym) na obrazie systemu plików i porównania wyniku z danymi
oczekiwanymi zapisanymi w plikach JSON w katalogu z danymi testów.
"""
from __future__ import annotations

import dataclasses
import difflib
import hashlib
import json
import lzma
import os
import pathlib
import re
import selectors
import signal
import subprocess
import threading
import time
from typing import Callable, Optional

# Limity czasu (w sekundach) i rozmiaru przechwytywanego wyjścia.
LIMIT_CZASU_LISTY = 120
LIMIT_CZASU_SOND = 120
LIMIT_STDOUT = 64 << 20
LIMIT_STDERR = 1 << 20

# Ile różnic pokazywać w raporcie z jednego testu.
MAKS_KOMUNIKATOW = 15

# Środowisko programów studenta: stała strefa czasowa (ext2test drukuje daty)
# i lokalizacja (komunikaty strerror).
SRODOWISKO = {
    "TZ": "UTC",
    "LC_ALL": "C",
    "ASAN_OPTIONS": "detect_leaks=1",
}

WIERSZ_LISTY = re.compile(
    r"^path=(?P<path>.*?) ino=(?P<ino>\d+) mode=(?P<mode>[0-7]+) "
    r"nlink=(?P<nlink>\d+) uid=(?P<uid>\d+) gid=(?P<gid>\d+) "
    r"size=(?P<size>-?\d+) atime=(?P<atime>-?\d+) mtime=(?P<mtime>-?\d+) "
    r"ctime=(?P<ctime>-?\d+)(?: md5=(?P<md5>[0-9a-f?]+))?"
    r"(?: target=(?P<target>.*))?$")

WLASCIWOSCI = ("ino", "mode", "nlink", "uid", "gid", "size", "atime", "mtime",
               "ctime", "md5", "target")


@dataclasses.dataclass
class Uruchomienie:
    """Wynik uruchomienia programu."""
    kod: int | None          # kod wyjścia, -N dla sygnału N, None przy timeoucie
    stdout: str
    stderr: str
    czas: float
    przekroczony_czas: bool = False
    obciete: bool = False    # wyjście przekroczyło limit i zostało ucięte


# Funkcja uruchamiająca program: (argv, stdin, limit_czasu) -> Uruchomienie.
# Testy lokalne uruchamiają programy bezpośrednio, sprawdzarka – w kontenerze.
# (Optional zamiast „bytes | None”: alias jest zwykłym wyrażeniem, a składnia
# „X | None” działa w nim dopiero od Pythona 3.10, np. na Debianie 11 jest 3.9.)
Uruchamiacz = Callable[[list[str], Optional[bytes], float], Uruchomienie]


@dataclasses.dataclass
class Wynik:
    """Wynik pojedynczego testu."""
    nazwa: str
    ok: bool
    komunikaty: list[str]
    czas: float = 0.0


def dekoduj(dane: bytes) -> str:
    return dane.decode("utf-8", errors="surrogateescape")


def uruchom_lokalnie(argv: list[str], stdin: bytes | None, limit: float,
                     cwd: str | None = None,
                     env: dict[str, str] | None = None) -> Uruchomienie:
    """Uruchamia program w osobnej grupie procesów, z limitem czasu
    i rozmiaru wyjścia. Po przekroczeniu limitów zabija całą grupę."""
    srodowisko = dict(os.environ if env is None else env, **SRODOWISKO)
    start = time.monotonic()
    proc = subprocess.Popen(argv, cwd=cwd, env=srodowisko,
                            stdin=subprocess.PIPE if stdin is not None
                            else subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            start_new_session=True)
    if stdin is not None:
        def pisz() -> None:
            try:
                proc.stdin.write(stdin)
                proc.stdin.close()
            except OSError:
                pass
        threading.Thread(target=pisz, daemon=True).start()

    bufory = {proc.stdout: bytearray(), proc.stderr: bytearray()}
    limity = {proc.stdout: LIMIT_STDOUT, proc.stderr: LIMIT_STDERR}
    sel = selectors.DefaultSelector()
    for strumien in bufory:
        sel.register(strumien, selectors.EVENT_READ)
    przekroczony_czas = obciete = False

    while sel.get_map():
        pozostalo = limit - (time.monotonic() - start)
        if pozostalo <= 0:
            przekroczony_czas = True
            break
        for klucz, _ in sel.select(timeout=min(pozostalo, 1.0)):
            dane = os.read(klucz.fd, 1 << 16)
            if not dane:
                sel.unregister(klucz.fileobj)
                continue
            bufor = bufory[klucz.fileobj]
            bufor += dane
            if len(bufor) > limity[klucz.fileobj]:
                obciete = True
        if obciete:
            break

    def zabij() -> None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    if przekroczony_czas or obciete:
        zabij()
    try:
        proc.wait(timeout=max(1.0, limit - (time.monotonic() - start)))
    except subprocess.TimeoutExpired:
        przekroczony_czas = True
        zabij()
        proc.wait()
    sel.close()
    for strumien in bufory:
        strumien.close()
    kod = None if przekroczony_czas else proc.returncode
    return Uruchomienie(kod=kod,
                        stdout=dekoduj(bytes(bufory[proc.stdout][:LIMIT_STDOUT])),
                        stderr=dekoduj(bytes(bufory[proc.stderr][:LIMIT_STDERR])),
                        czas=time.monotonic() - start,
                        przekroczony_czas=przekroczony_czas, obciete=obciete)


def nazwa_sygnalu(numer: int) -> str:
    try:
        return signal.Signals(numer).name
    except ValueError:
        return f"sygnał {numer}"


def skrot(tekst: str, maks_linii: int = 25, maks_znakow: int = 200) -> list[str]:
    """Pierwsze linie tekstu (przycięte) do pokazania w raporcie."""
    linie = tekst.splitlines()
    wynik = [l if len(l) <= maks_znakow else l[:maks_znakow] + " […]"
             for l in linie[:maks_linii]]
    if len(linie) > maks_linii:
        wynik.append(f"[… pominięto {len(linie) - maks_linii} linii]")
    return wynik


def raport_sanitizera(stderr: str) -> list[str]:
    """Najważniejsza część raportu AddressSanitizera (jeśli jest)."""
    linie = stderr.splitlines()
    for i, linia in enumerate(linie):
        if "ERROR: AddressSanitizer" in linia or "ERROR: LeakSanitizer" in linia:
            return skrot("\n".join(linie[i:]), maks_linii=30)
    return []


def opisz_awarie(ur: Uruchomienie, program: str) -> list[str]:
    """Komunikaty o nieprawidłowym zakończeniu programu (pusta lista, gdy
    program zakończył się poprawnie kodem 0)."""
    if ur.przekroczony_czas:
        return [f"{program}: przekroczono limit czasu – program został przerwany "
                "(nieskończona pętla? bardzo wolne rozwiązanie?)."]
    if ur.obciete:
        return [f"{program}: program wypisał zbyt dużo danych – został przerwany."]
    if ur.kod == 0:
        return []
    if ur.kod is not None and ur.kod < 0:
        kom = [f"{program}: program zakończony sygnałem {nazwa_sygnalu(-ur.kod)}."]
    else:
        kom = [f"{program}: program zakończył się kodem {ur.kod}."]
    asan = raport_sanitizera(ur.stderr)
    if asan:
        kom.append("Raport AddressSanitizera:")
        kom += ["  " + l for l in asan]
    elif ur.stderr.strip():
        kom.append("Standardowe wyjście błędów (stderr):")
        kom += ["  " + l for l in skrot(ur.stderr, maks_linii=15)]
    return kom


# ---------------------------------------------------------------------------
# Wydruk ext2list
# ---------------------------------------------------------------------------

def wczytaj_liste(linie: list[str]) -> tuple[dict[str, dict[str, str]], list[str]]:
    """Indeks plików {ścieżka: {właściwość: wartość}} i lista błędów formatu."""
    indeks: dict[str, dict[str, str]] = {}
    bledy: list[str] = []
    for nr, linia in enumerate(linie, 1):
        if not linia:
            continue
        m = WIERSZ_LISTY.match(linia)
        if not m:
            bledy.append(f"Wiersz {nr} ma niepoprawny format: {linia[:200]!r}")
            continue
        sciezka = m.group("path")
        if sciezka in indeks:
            bledy.append(f"Plik {sciezka!r} został wypisany więcej niż raz.")
            continue
        indeks[sciezka] = {k: m.group(k) for k in WLASCIWOSCI
                           if m.group(k) is not None}
    return indeks, bledy


def porownaj_liste(otrzymane: list[str], oczekiwane: list[str]) -> list[str]:
    """Różnice między wydrukiem ext2list a wydrukiem wzorcowym."""
    got, bledy = wczytaj_liste(otrzymane)
    exp, bledy_wzorca = wczytaj_liste(oczekiwane)
    assert not bledy_wzorca, bledy_wzorca

    for sciezka in sorted(got.keys() - exp.keys()):
        bledy.append(f"Plik {sciezka!r} został wypisany, ale nie istnieje "
                     "w systemie plików.")
    for sciezka in sorted(exp.keys() - got.keys()):
        bledy.append(f"Nie wypisano pliku {sciezka!r}.")
    for sciezka in sorted(exp.keys() & got.keys()):
        g, e = got[sciezka], exp[sciezka]
        for k in WLASCIWOSCI:
            if k not in e and k not in g:
                continue
            if k not in g:
                bledy.append(f"Plik {sciezka!r}: brak właściwości {k} "
                             f"(oczekiwano {k}={e[k]}).")
            elif k not in e:
                bledy.append(f"Plik {sciezka!r}: nieoczekiwana właściwość "
                             f"{k}={g[k][:100]}.")
            elif g[k] != e[k]:
                bledy.append(f"Plik {sciezka!r}: {k}={g[k][:100]} "
                             f"(oczekiwano {k}={e[k]}).")
    return bledy


def sprawdz_liczniki(stderr: str, bloki: int, wezly: int) -> list[str]:
    """Sprawdza wiersze „used blocks” i „used inodes” wypisane przez ext2list."""
    bledy = []
    for nazwa, opis, oczekiwane in (("blocks", "bloków", bloki),
                                    ("inodes", "i-węzłów", wezly)):
        m = re.findall(rf"^used {nazwa}: (\d+)$", stderr, re.M)
        if not m:
            bledy.append(f"Brak wiersza „used {nazwa}: …” (liczba zajętych "
                         f"{opis}) na standardowym wyjściu błędów.")
        elif int(m[-1]) != oczekiwane:
            bledy.append(f"Liczba zajętych {opis}: {m[-1]} (oczekiwano "
                         f"{oczekiwane}).")
    return bledy


def ogranicz(komunikaty: list[str], maks: int | None = None) -> list[str]:
    if maks is None:
        maks = MAKS_KOMUNIKATOW
    if len(komunikaty) <= maks:
        return komunikaty
    return komunikaty[:maks] + [f"[… oraz {len(komunikaty) - maks} innych różnic]"]


def test_listy(nazwa: str, uruchom: Uruchamiacz, ext2list: str, obraz: str,
               oczekiwane: list[str], bloki: int, wezly: int) -> Wynik:
    ur = uruchom([ext2list, obraz], None, LIMIT_CZASU_LISTY)
    komunikaty = opisz_awarie(ur, "ext2list")
    roznice = []
    if not komunikaty or ur.stdout.strip():
        roznice = porownaj_liste(ur.stdout.splitlines(), oczekiwane)
    if not komunikaty:
        roznice += sprawdz_liczniki(ur.stderr, bloki, wezly)
    if roznice:
        if komunikaty:
            komunikaty.append("Różnice w wydruku do chwili przerwania programu:")
        komunikaty += ogranicz(roznice)
    return Wynik(nazwa, not komunikaty, komunikaty, ur.czas)


# ---------------------------------------------------------------------------
# Polecenia ext2test („sondy”)
# ---------------------------------------------------------------------------

def podziel_transkrypt(tekst: str) -> list[tuple[str, str]]:
    """Dzieli wyjście ext2test w trybie wsadowym na pary (polecenie, wynik).
    Tekst przed pierwszym poleceniem dostaje polecenie None."""
    sekcje: list[tuple[str | None, list[str]]] = [(None, [])]
    for linia in tekst.splitlines(keepends=True):
        if linia.startswith("# "):
            sekcje.append((linia[2:].rstrip("\n"), []))
        else:
            sekcje[-1][1].append(linia)
    wynik = [(p, "".join(l)) for p, l in sekcje]
    if wynik[0] == (None, ""):
        wynik.pop(0)
    return wynik


def pierwsza_roznica(otrzymane: str, oczekiwane: str) -> list[str]:
    """Opis pierwszej różnicy między dwoma wynikami polecenia."""
    lo, le = otrzymane.splitlines(), oczekiwane.splitlines()
    for i in range(max(len(lo), len(le))):
        a = lo[i] if i < len(lo) else None
        b = le[i] if i < len(le) else None
        if a == b:
            continue
        if a is not None and b is not None and len(b) > 200:
            # Długi wiersz (np. wynik „blocks”) – pokaż różniące się słowo.
            sa, sb = a.split(), b.split()
            for j in range(max(len(sa), len(sb))):
                x = sa[j] if j < len(sa) else "(brak)"
                y = sb[j] if j < len(sb) else "(brak)"
                if x != y:
                    return [f"wiersz {i + 1}, słowo {j + 1}: otrzymano {x[:80]!r}, "
                            f"oczekiwano {y[:80]!r}"]
        return [f"wiersz {i + 1}:",
                f"  otrzymano:  {'(brak)' if a is None else repr(a[:200])}",
                f"  oczekiwano: {'(brak)' if b is None else repr(b[:200])}"]
    return ["różnica w znakach końca wiersza."]


def test_sond(nazwa: str, uruchom: Uruchamiacz, ext2test: str, obraz: str,
              sondy: list[dict[str, str]]) -> Wynik:
    wejscie = "".join(s["polecenie"] + "\n" for s in sondy).encode()
    ur = uruchom([ext2test, obraz], wejscie, LIMIT_CZASU_SOND)
    komunikaty: list[str] = []
    otrzymane = podziel_transkrypt(ur.stdout)
    if otrzymane and otrzymane[0][0] is None:
        komunikaty.append("ext2test wypisał coś przed wykonaniem pierwszego "
                          "polecenia:")
        komunikaty += ["  " + l for l in skrot(otrzymane[0][1], 5)]
        otrzymane.pop(0)
    roznice = 0
    for i, sonda in enumerate(sondy):
        if i >= len(otrzymane):
            komunikaty.append(f"Nie wykonano polecenia „{sonda['polecenie']}” "
                              "(program zakończył działanie wcześniej).")
            break
        polecenie, wynik = otrzymane[i]
        if polecenie != sonda["polecenie"]:
            komunikaty.append(f"Nieoczekiwane wyjście programu przed poleceniem "
                              f"„{sonda['polecenie']}”.")
            break
        if wynik != sonda["wynik"]:
            roznice += 1
            if roznice <= 5:
                opis = pierwsza_roznica(wynik, sonda["wynik"])
                komunikaty.append(f"Polecenie „{polecenie}” dało inny wynik – "
                                  + opis[0])
                komunikaty += ["  " + l for l in opis[1:]]
    if roznice > 5:
        komunikaty.append(f"[… oraz {roznice - 5} innych poleceń z błędnym wynikiem]")
    komunikaty = opisz_awarie(ur, "ext2test") + komunikaty
    return Wynik(nazwa, not komunikaty, komunikaty, ur.czas)


# ---------------------------------------------------------------------------
# Zmiany poza blokami #ifdef STUDENT (sprawdzarka odrzuca takie rozwiązania)
# ---------------------------------------------------------------------------

DYREKTYWA = re.compile(r"^\s*#\s*(\w+)")
POCZATEK_BLOKU = re.compile(r"^\s*#\s*ifdef\s+STUDENT\b")
ZNACZNIK = "@BLOK_STUDENTA@"


def usun_komentarze(tekst: str) -> str:
    """Usuwa komentarze C (/* */ i //) z pominięciem literałów."""
    wynik, i, n = [], 0, len(tekst)
    while i < n:
        c = tekst[i]
        if c in "\"'":
            j = i + 1
            while j < n and tekst[j] != c and tekst[j] != "\n":
                j += 2 if tekst[j] == "\\" else 1
            wynik.append(tekst[i:j + 1])
            i = j + 1
        elif tekst.startswith("/*", i):
            j = tekst.find("*/", i + 2)
            j = n if j < 0 else j + 2
            wynik.append(" " + "\n" * tekst.count("\n", i, j))
            i = j
        elif tekst.startswith("//", i):
            j = tekst.find("\n", i)
            i = n if j < 0 else j
        else:
            wynik.append(c)
            i += 1
    return "".join(wynik)


DYREKTYWA_INCLUDE = re.compile(r"^#\s*include\b")


def posortuj_include(linie: list[str]) -> list[str]:
    """Sortuje każdy ciąg kolejnych dyrektyw #include – ich kolejność
    zmieniają style formatowania z SortIncludes (np. Google, LLVM)."""
    wynik: list[str] = []
    grupa: list[str] = []
    for linia in linie + [""]:
        if DYREKTYWA_INCLUDE.match(linia):
            grupa.append(linia)
            continue
        wynik += sorted(grupa, key=lambda l: l.replace(" ", ""))
        grupa = []
        wynik.append(linia)
    return wynik[:-1]


def kod_poza_blokami(tekst: str) -> list[str] | None:
    """Wiersze kodu spoza bloków #ifdef STUDENT (każdy blok zastąpiony
    znacznikiem), bez komentarzy, z ujednoliconymi odstępami i posortowanymi
    dyrektywami #include. None, gdy któryś blok nie jest zamknięty."""
    wynik, glebokosc = [], 0
    # Znacznik BOM (dodają go niektóre edytory) – gcc go pomija, my też.
    for linia in tekst.removeprefix("\ufeff").splitlines():
        m = DYREKTYWA.match(linia)
        d = m.group(1) if m else None
        if glebokosc:
            if d in ("if", "ifdef", "ifndef"):
                glebokosc += 1
            elif d == "endif":
                glebokosc -= 1
            continue
        if POCZATEK_BLOKU.match(linia):
            glebokosc = 1
            wynik.append(ZNACZNIK)
            continue
        wynik.append(linia)
    if glebokosc:
        return None
    kod = usun_komentarze("\n".join(wynik))
    linie = [re.sub(r"\s+", " ", l).strip() for l in kod.splitlines()]
    return posortuj_include([l for l in linie if l])


def zmiany_poza_blokami(student: str, szablon: str) -> list[str]:
    """Pusta lista, gdy kod poza blokami jest taki sam jak w szablonie
    (z dokładnością do komentarzy, białych znaków, kolejności dyrektyw
    #include i znacznika BOM); w przeciwnym razie opis różnic w formacie
    diff."""
    s, w = kod_poza_blokami(student), kod_poza_blokami(szablon)
    assert w is not None
    if s is None:
        return ["Blok „#ifdef STUDENT” nie jest zamknięty dyrektywą „#endif”."]
    if "".join(s).replace(" ", "") == "".join(w).replace(" ", ""):
        return []
    roznice = list(difflib.unified_diff(w, s, "szablon ext2fs.c", "Twój ext2fs.c",
                                        n=1, lineterm=""))
    return roznice or ["Kod poza blokami różni się od szablonu podziałem na wiersze."]


# Imię i nazwisko z szablonu – do zastąpienia własnymi danymi.
DOMYSLNE_IMIE = "Maksymilian Debeściak"


# ---------------------------------------------------------------------------
# Dane testów
# ---------------------------------------------------------------------------

def sha256_pliku(sciezka: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(sciezka, "rb") as f:
        while blok := f.read(1 << 20):
            h.update(blok)
    return h.hexdigest()


def rozpakuj_obraz(xz: pathlib.Path, cel: pathlib.Path) -> None:
    with lzma.open(xz) as src, open(cel, "wb") as dst:
        while blok := src.read(1 << 20):
            dst.write(blok)


def wczytaj_linie_xz(sciezka: pathlib.Path) -> list[str]:
    with lzma.open(sciezka) as f:
        return dekoduj(f.read()).splitlines()


def wczytaj_przypadek(sciezka: pathlib.Path) -> dict:
    """Przypadek testowy: obraz, oczekiwany wydruk ext2list, liczby zajętych
    bloków i i-węzłów oraz polecenia ext2test z oczekiwanymi wynikami."""
    with open(sciezka, encoding="utf-8") as f:
        przypadek = json.load(f)
    if "lista_xz" in przypadek:
        przypadek["lista"] = wczytaj_linie_xz(sciezka.parent / przypadek["lista_xz"])
    return przypadek
