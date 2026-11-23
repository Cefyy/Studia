#!/usr/bin/env bash
# Podstawowe testy lokalne pracowni nr 1. Uruchamiaj przez „make test”.
#
# Sprawdzarka w classroom50 uruchamia więcej testów (m.in. z losowym seedem,
# dłuższymi i równoczesnymi zdarzeniami oraz kontrolą deskryptorów), więc
# zaliczenie testów lokalnych nie gwarantuje pełnej liczby punktów.

cd "$(dirname "$0")/.." || exit 1
source testy/wspolne.sh

t_start() {
  uruchom 10 -- SO_TEST_BASE=1 SO_TEST_FD=1
  sprawdz_zakonczenie "exit 0"
}

t_keep_alive() {
  uruchom 10 -- SO_TEST_KEEP_ALIVE=1
  sprawdz_zakonczenie "exit 0" || return 1
  local n
  n=$(ile_linii "Otrzymano Keep alive")
  (( n == 5 )) || blad "Oczekiwano 5 linii „Otrzymano Keep alive”, jest $n"
}

t_sigusr1() {
  uruchom 12 -- SO_TEST_SIGUSR1=3
  sprawdz_zakonczenie "exit 0"
}

# Sygnały SIGUSR2 wysyłane do całej grupy procesów w chwilach 1,5 s i 4,5 s.
# Aplikacja testowa wysyła 2 keep alive na starcie i 1 po 3 s.
t_sigusr2() {
  uruchom 12 "1500:sygnal_grupy USR2" "4500:sygnal_grupy USR2" -- SO_TEST_SCENARIUSZ_SIGUSR2=1
  sprawdz_zakonczenie "exit 0" || return 1
  sprawdz_linie_SK 2 3
}

t_read() {
  uruchom 10 -- SO_TEST_READ=1
  sprawdz_zakonczenie "exit 0"
}

t_exit() {
  uruchom 10 -- SO_TEST_EXIT=7
  sprawdz_zakonczenie "exit 7"
}

wstepne_sprawdzenia
echo "${K_POGR}Testy lokalne pracowni 1 (seed $SEED)${K_RESET}"
testuj start     "Uruchomienie aplikacji testowej i deskryptory"     1 1 t_start
testuj keepalive "Keep alive"                                         1 1 t_keep_alive
testuj sigusr1   "SIGUSR1 co sekundę (timerfd)"                       1 1 t_sigusr1
testuj sigusr2   "SIGUSR2: statystyki |S|K|"                          1 1 t_sigusr2
testuj read      "Polecenia read, restart i block"                    1 1 t_read
testuj exit      "Komunikat o zakończeniu aplikacji testowej"         1 1 t_exit
podsumowanie
