# Systemy operacyjne — Lista zadań nr 4

*Na zajęcia 3–5 listopada 2026*

Należy przygotować się do zajęć czytając następujące materiały:

- [*Linux Device Drivers*](https://lwn.net/Kernel/LDD3/) (w skrócie: LDD), Jonathan Corbet, Alessandro Rubini, Greg Kroah-Hartman, wydanie trzecie, przedziały stron: [5, 8], [43, 49], [397, 407]
- *Essential Linux Device Drivers*, Sreekrishnan Venkateswaran, 2008: rozdział 4, podsekcje „Udev” i „Hotplug and Coldplug”
- [1, rozdziały 3, 4 i 5],
- [2, rozdziały 4, 5, 18 i 44],
- [3, rozdziały 4.1, 4.2, 10.6],
- [4, rozdział 39].

> **UWAGA!** W trakcie prezentacji należy być gotowym do zdefiniowania pojęć oznaczonych wytłuszczoną czcionką.

---

## Zadanie 1

Na podstawie rozdziału 1. LDD, wymień 3 główne rodzaje sterowników w Linuksie i wyjaśnij, czym się one charakteryzują. Dla każdego rodzaju podaj 3 przykłady urządzeń obsługiwanych przez takie sterowniki. Zademonstruj, jak przy pomocy polecenia `ls` ustalić, czy dany plik reprezentuje urządzenie, a jak tak, to jakiego typu.

Wyjaśnij powody, dla których we FreeBSD zrezygnowano z posiadania urządzeń blokowych i czemu zastąpiono je urządzeniami znakowymi.

## Zadanie 2

Wyjaśnij, czym jest `major` i `minor`. Jakie jest ich znaczenie? W jaki sposób są one przydzielane do urządzeń? Dlaczego alokacja statyczna była postrzegana w przeszłości jako wygodniejsza?

## Zadanie 3

Do czego służy `mknod`? Wyjaśnij, dlaczego tworzenie urządzeń z pomocą tego polecenia było problematyczne. Następnie, na podstawie dokumentacji ([`makedev(8)`](https://man.netbsd.org/makedev.8), [`mknod(8)`](https://man.netbsd.org/NetBSD-11.x-BRANCH/mknod.8)) i [źródeł NetBSD](https://github.com/IIJ-NetBSD/netbsd-src/blob/2c652fd2374f98a6d98182465dcf2350c0a8569f/etc/MAKEDEV.tmpl#L803) krótko opisz, w jaki sposób pliki urządzeń są tworzone w tym systemie.

W wybranym przez ciebie katalogu stwórz plik o nazwie `losowe_dane` z użyciem `mknod`, tak by działał on analogicznie jak `/dev/random`.

> **Wskazówka:** Upewnij się, że tworzysz plik w poddrzewie katalogów zamontowanym bez opcji `nodev`.

## Zadanie 4

Opisz, w jaki sposób `udev` automatyzuje proces tworzenia urządzeń na Linuksie. Przy pomocy `udevadm info` wyświetl informacje o Twoim dysku. Następnie wybierz kilka – twoim zdaniem – najważniejszych informacji i pokrótce je omów. Napisz regułę, która doda symlink `moj-dysk` do tego dysku.

Jaki jest odpowiednik `udev`-a na FreeBSD?

> **Wskazówka:** Możesz zademonstrować, że twoja reguła działa przy pomocy `udevadm test`, nie musisz restartować `udev`-a.

## Zadanie 5

Do czego służy wywołanie systemowe `ioctl(2)`? Zauważ, że stosowane jest głównie do plików urządzeń znakowych lub blokowych. Na podstawie [*ioctl based interfaces*](https://www.kernel.org/doc/html/v6.1/driver-api/ioctl.html) wyjaśnij znaczenie drugiego i trzeciego parametru wywołania `ioctl`.

Na podstawie [kodu jądra NetBSD](https://github.com/NetBSD/src)\* znajdź definicje operacji `DIOCEJECT`, `KIOCTYPE` i `SIOCGIFCONF`, a następnie wytłumacz co one robią.

Zapoznaj się i zreferuj krytykę interfejsu plików oraz interfejsu `ioctl` przedstawioną w:

- [„ioctl and fcntl Are an Embarrassment”](http://www.catb.org/~esr/writings/taoup/html/ch20s03.html)
- [Kernel Summit 2006: The `ioctl()` interface](https://lwn.net/Articles/191653/)
- [`ioctl()` forever?](https://lwn.net/Articles/897202/)

> \* Możesz wykorzystać w tym celu internetową przeglądarkę <https://nxr.netbsd.org/> (jeśli akurat będzie działała, czasami bowiem zwraca błędy HTTP 504).

## Zadanie 6

Na podstawie dokumentacji `ioctl_xfs_exchange_range(2)` oraz `ioctl_xfs_fscounts(2)`, zademonstruj użycie polecenia `ioctl(2)` do komunikacji z modułami jądra (w tym przypadku odpowiadającym za obsługę systemu pliku XFS). W tym celu stwórz testowy system plików XFS:

```bash
truncate -s 320M plik_fs
sudo losetup -f --show plik_fs
mkdir /tmp/punkt_m
sudo mkfs -t xfs /dev/loop0 # zamień loop0 na urządzenie zwrócone przez losetup
sudo mount /dev/loop0 /tmp/punkt_m
```

Następnie napisz program, który z użyciem `ioctl`:

1. wyświetli liczbę wolnych bloków w tym systemie plików,
2. zamieni zawartość dwóch plików.

> **Wskazówka:** Należy użyć `#include <xfs/xfs.h>`, nagłówek `#include <xfs/xfs_fs.h>` z dokumentacji może nie działać.

> **Wskazówka 2:** `ioctl_xfs_fscounts` oczekuje deskryptora plików wskazującego na punkt montażu systemu plików XFS (czyli w przykładzie na `/tmp/punkt_m`).

---

## Literatura

- **[1]** „Advanced Programming in the UNIX Environment”, W. Richard Stevens, Stephen A. Rago, Addison-Wesley Professional, 3rd edition, 2013
- **[2]** „The Linux Programming Interface: A Linux and UNIX System Programming Handbook”, Michael Kerrisk, No Starch Press, 1st edition, 2010
- **[3]** „Systemy operacyjne”, Andrew S. Tanenbaum, Herbert Bos, Helion, wydanie czwarte, 2015
- **[4]** „Operating Systems: Three Easy Pieces”, Remzi H. Arpaci-Dusseau, Andrea C. Arpaci-Dusseau — <https://pages.cs.wisc.edu/~remzi/OSTEP/>
