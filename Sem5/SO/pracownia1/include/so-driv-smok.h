#ifndef SMOK_IOCTL_H
#define SMOK_IOCTL_H

#include <linux/ioctl.h>

/*
 * Dokumentacja sterownika „smok”.
 *
 * W celu komunikacji ze sterownikiem należy wykorzystać urządzenie /dev/smok.
 * Urządzenie może być otwarte jednocześnie tylko raz: kolejne open() zwraca
 * EBUSY, dopóki nie zostaną zamknięte wszystkie deskryptory odnoszące się
 * do tego otwarcia – także kopie z dup() i deskryptory odziedziczone przez
 * procesy potomne (fork, exec bez O_CLOEXEC). Wszystkie te deskryptory
 * współdzielą stan sterownika (tryb, kodon dzielący, generator). Po otwarciu
 * sterownik jest w trybie RAW, a generator nukleotydów w stanie początkowym.
 *
 * read(fd, buf, N):
 * - Dla N = 0 zwraca 0 i niczego nie zmienia (w obu trybach).
 * - Jeśli tryb sterownika jest ustawiony na RAW, odczytuje ciąg nukleotydów
 *   używając standardowych oznaczeń 'A', 'T', 'G', 'C'. Jeden nukleotyd
 *   kodowany jest przez jeden znak (char) w jednym bajcie wyjścia. Bez
 *   kończącego '\0'. Jedno wywołanie zwraca co najwyżej SMOK_MAKS_ODCZYT
 *   bajtów, więc dłuższe ciągi trzeba odczytywać w pętli. Kolejne wywołania
 *   zwracają kolejne fragmenty tego samego ciągu.
 * - Jeśli tryb sterownika jest ustawiony na BLOCK, jedno wywołanie read
 *   generuje min(N, SMOK_MAKS_ODCZYT) kolejnych nukleotydów, dzieli je na
 *   kodony (trójki; niepełny kodon na końcu jest pomijany), a następnie dla
 *   każdego bloku wydzielonego przez kodon dzielący (domyślnie CCC) zwraca
 *   16-bitową liczbę (little endian) określającą liczbę kodonów w tym bloku,
 *   bez kodonu dzielącego. Wynik kończy bajt '\0'. Wartością zwracaną jest
 *   liczba bajtów wyniku (2·liczba_bloków + 1), a NIE liczba nukleotydów,
 *   dlatego wyniku trybu BLOCK nie należy „doczytywać” kolejnymi
 *   wywołaniami read — każde wywołanie przetwarza nowe nukleotydy.
 *   Przykładowo dla ciągu: XXXXXXCCCXXXCCCXXX, gdzie X to dowolny nukleotyd,
 *   taki że nie tworzy kodonu CCC, wyjście będzie następujące:
 *   [0x2,0x0,0x1,0x0,0x1,0x0,0x0]. Jeśli ciąg kończy się kodonem dzielącym,
 *   po nim nie ma już pustego bloku: XXXCCC → [0x1,0x0,0x0]. Gdy 1 ≤ N < 3,
 *   wynikiem jest sam bajt '\0' (nukleotydy są mimo to zużywane). Bufor buf
 *   o rozmiarze N ≥ 1 bajtów zawsze wystarcza (wynik ma co najwyżej
 *   2·⌊N/3⌋+1 bajtów).
 *
 * write(fd, buf, N):
 *   Funkcja wspiera wyłącznie zapisy o długości N=4, formatu 'XXX\0',
 *   gdzie X to dowolny nukleotyd ze zbioru 'A', 'T', 'G', 'C'. Na skutek
 *   wykonania takiego zapisu, kodon dzielący bloki (domyślnie CCC) ma
 *   przypisywaną wartość XXX. Inne zapisy kończą się błędem EINVAL.
 */

// Maksymalna liczba nukleotydów przetwarzana przez jedno wywołanie read.
#define SMOK_MAKS_ODCZYT 1024

/*
 * Enum określający w jakich trybach może działać akcelerator kodu
 * genetycznego.
 * - RAW: zwraca nieprzetworzony ciąg nukleotydów
 * - BLOCK: przetwarza ciąg nukleotydów wyliczając rozmiary kolejnych
 *   bloków kodonów. Jeśli CCC jest ustawiony jako kodon dzielący, to
 *   w ciągu nukleotydów, wyszukiwane są wszystkie jego wystąpienia i
 *   dla każdego bloku, oddzielonego z użyciem CCC liczona jest liczba
 *   kodonów w tym bloku, bez uwzględnienia CCC.
 * Enum ten jest argumentem do SMOK_IOCTL_CHANGE_MODE
 */
enum smok_mode {
  RAW = 0,
  BLOCK = 1
};

struct smok_change_mode{
  enum smok_mode new_mode;
};


#define SMOK_IOCTL_MAGIC 0x14
// ioctl nieprzyjmujący żadnego argumentu, przywraca akcelerator do stanu
// początkowego (generator nukleotydów). Nie zmienia trybu ani kodonu dzielącego.
#define SMOK_IOCTL_RESTART _IO(SMOK_IOCTL_MAGIC, 0)
// ioctl pozwalający na zmianę trybu działania akceleratora. Argumentem jest
// wskaźnik na struct smok_change_mode. Nieznany tryb kończy się błędem EINVAL.
#define SMOK_IOCTL_CHANGE_MODE _IOW(SMOK_IOCTL_MAGIC, 1, struct smok_change_mode)

#endif
