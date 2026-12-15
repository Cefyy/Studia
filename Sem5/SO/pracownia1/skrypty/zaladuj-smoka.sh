#!/usr/bin/env bash
# Ładuje sterownik „smok” i tworzy plik urządzenia /dev/smok.
# Uruchamiaj w dostarczonej maszynie wirtualnej (jądro 6.18.57-2-lts).
#
#   skrypty/zaladuj-smoka.sh [ścieżka/do/so-smok.ko] [seed=N]
set -euo pipefail

SKRYPT=$(readlink -f "$0")
KO=$(dirname "$SKRYPT")/../sterownik/so-smok.ko
if [[ $# -gt 0 && $1 == *.ko ]]; then
  KO=$1
  shift
fi
KO=$(readlink -f "$KO")
if [[ ! -f $KO ]]; then
  echo "Brak pliku sterownika $KO." >&2
  exit 1
fi

# Jądro sprawdzamy przed sudo (sudo nie przekazuje SMOK_DOWOLNE_JADRO).
if [[ $EUID -ne 0 ]]; then
  JADRO_VM=6.18.57-2-lts
  if [[ $(uname -r) != "$JADRO_VM" && -z ${SMOK_DOWOLNE_JADRO:-} ]]; then
    echo "To nie jest maszyna wirtualna pracowni (jądro $(uname -r), oczekiwano $JADRO_VM)." >&2
    echo "Sterownik ładuj i testy uruchamiaj wyłącznie w dostarczonej maszynie wirtualnej" >&2
    echo "(z komputera-gospodarza możesz użyć „make test-vm”)." >&2
    exit 1
  fi
  exec sudo bash "$SKRYPT" "$KO" "$@"
fi

if grep -q '^so_smok ' /proc/modules; then
  echo "Wyładowuję poprzednią wersję sterownika..."
  rmmod so_smok
fi

if ! insmod "$KO" "$@"; then
  echo "Nie udało się załadować $KO." >&2
  echo "Plik jest zbudowany dla jądra 6.18.57-2-lts – czy pracujesz w dostarczonej maszynie wirtualnej (uname -r: $(uname -r))?" >&2
  exit 1
fi

major=$(awk '$2 == "smok" { print $1 }' /proc/devices)
rm -f /dev/smok
mknod -m 666 /dev/smok c "$major" 0
echo "Załadowano sterownik smok (major $major, seed $(cat /sys/module/so_smok/parameters/seed)) i utworzono /dev/smok."
