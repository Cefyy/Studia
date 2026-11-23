#!/usr/bin/env bash
# Wspólny framework testów pracowni nr 1 „Obsługa sterownika”.
#
# Używany przez testy lokalne (testy/lokalne.sh) i przez sprawdzarkę
# w classroom50. Wymaga tylko basha (≥ 5), coreutils, grepa i /proc.
#
# Zmienne (wszystkie opcjonalne):
#   SO_DRIV       – program studenta (domyślnie ./so_driv)
#   APLIKACJA     – aplikacja testowa (domyślnie bin/so-driv-test-app)
#   SMOK_DEV      – urządzenie sterownika (domyślnie /dev/smok)
#   SEED          – seed sterownika (domyślnie odczytany z /sys/module/so_smok)
#   SZCZEGOLY=1   – pokaż pełne wyjście także dla zaliczonych testów
#   TYLKO=id      – uruchom tylko test o tym identyfikatorze (wzorzec powłoki,
#                   np. TYLKO='sig*')
# Używane przez sprawdzarkę i narzędzia prowadzącego:
#   WYNIKI_TSV, WYNIKI_KAT – plik wyników i katalog z opisami błędów
#   SPRAWDZARKA_ZABIJA=1   – zabij procesy trzymające urządzenie przed testami
#   SMOK_EMU               – emulator /dev/smok (LD_PRELOAD) zamiast sterownika;
#                            SMOK_EMU_PLIK – jego plik (domyślnie tymczasowy)
#   ZADANIA_HOSTA          – liczba wątków tego samego UID niewidocznych
#                            z kontenera (do limitu procesów)

set -u
export LC_ALL=C.UTF-8

: "${SO_DRIV:=./so_driv}"
: "${APLIKACJA:=bin/so-driv-test-app}"
: "${SMOK_DEV:=/dev/smok}"
: "${SMOK_EMU:=}"
: "${SZCZEGOLY:=0}"
: "${TYLKO:=}"
: "${WYNIKI_TSV:=}"
: "${WYNIKI_KAT:=}"

if [[ -t 1 ]]; then
  K_OK=$'\e[32m' K_BLAD=$'\e[31m' K_SZARY=$'\e[90m' K_POGR=$'\e[1m' K_RESET=$'\e[0m'
else
  K_OK='' K_BLAD='' K_SZARY='' K_POGR='' K_RESET=''
fi

KAT=$(mktemp -d "${TMPDIR:-/tmp}/so-p1-testy.XXXXXX")
NR_SCENARIUSZA=0
OUT=$KAT/stdout.0
ERR=$KAT/stderr.0
PID=''
LIMIT_PROCESOW=''
trap 'sprzataj' EXIT
trap 'exit 130' INT TERM
# Sygnał wysłany przez program studenta „do rodzica” (np. kill(getppid(), …)
# zamiast do dziecka) nie może przerwać testów. Obsługa przechwyconych
# sygnałów nie przechodzi przez exec, więc so_driv startuje z domyślną.
trap ':' USR1 USR2 HUP ALRM

sprzataj() {
  if [[ -n $PID ]]; then
    kill -KILL -- -"$PID" 2>/dev/null
  fi
  rm -rf "$KAT"
}

# ---------------------------------------------------------------------------
# Czas i procesy
# ---------------------------------------------------------------------------

teraz_ms() {
  local t=${EPOCHREALTIME//[.,]/}
  echo $(( t / 1000 ))
}

# Czy proces PID jeszcze działa (zombie traktujemy jak zakończony).
zyje() {
  local s
  { s=$(<"/proc/$PID/stat"); } 2>/dev/null || return 1
  s=${s##*) }
  [[ ${s:0:1} != Z ]]
}

ms_od_startu() {
  echo $(( $(teraz_ms) - T0 ))
}

# Rozwiązanie może składać się z kilku procesów (fork/execve). Wszystkie są
# w sesji założonej przez setsid przy uruchomieniu so_driv (identyfikator
# sesji = PID), chyba że któryś sam ją opuści.

# PID-y działających (nie-zombie) procesów sesji $1, po jednym w linii.
procesy_sesji() {
  local f s pid
  local -a pola
  for f in /proc/[0-9]*/stat; do
    # Cały plik: nazwa procesu (comm) może zawierać znak nowej linii.
    s=''
    { IFS= read -r -d '' s <"$f"; } 2>/dev/null
    [[ -n $s ]] || continue
    pid=${f#/proc/}
    pid=${pid%/stat}
    s=${s##*) }
    read -r -a pola <<<"$s"
    # Po „(comm) ”: stan ma indeks 0, sesja – 3.
    [[ ${pola[3]:-} == "$1" && ${pola[0]:-} != Z ]] && echo "$pid"
  done
}

# Czy proces $1 to aplikacja testowa (porównanie pliku wykonywalnego).
jest_aplikacja() {
  [[ /proc/$1/exe -ef $APLIKACJA_EXE ]]
}

# Procesy rozwiązania: sesja so_driv bez aplikacji testowej.
procesy_rozwiazania() {
  local p
  for p in $(procesy_sesji "$PID"); do
    jest_aplikacja "$p" || echo "$p"
  done
}

# PID aplikacji testowej uruchomionej przez rozwiązanie.
pid_aplikacji() {
  local p
  for p in $(procesy_sesji "$PID"); do
    if jest_aplikacja "$p"; then
      echo "$p"
      return
    fi
  done
  # Dziecko mogło zostać przeniesione do osobnej sesji (setsid przed exec).
  for p in /proc/[0-9]*; do
    p=${p#/proc/}
    if jest_aplikacja "$p"; then
      echo "$p"
      return
    fi
  done
}

# „PID (nazwa)” – do komunikatów.
opis_procesu() {
  local nazwa=''
  { read -r nazwa <"/proc/$1/comm"; } 2>/dev/null
  echo "$1 ($nazwa)"
}

# Procesy trzymające otwarte urządzenie sterownika (albo plik emulatora).
zajmujacy_smoka() {
  local f p
  for f in /proc/[0-9]*/fd/*; do
    [[ $f -ef $SMOK_DEV ]] || continue
    p=${f#/proc/}
    p=${p%%/*}
    [[ $p == "$$" || $p == "$BASHPID" ]] || echo "$p"
  done | sort -u
}

# Po scenariuszu: zabija procesy sesji so_driv i ewentualną aplikację testową
# spoza sesji, a potem procesy spoza sesji, które wciąż trzymają urządzenie
# (dopisuje je do POZOSTAWIONE).
sprzataj_po_scenariuszu() {
  local sesja=$1 p proba
  for p in $(procesy_sesji "$sesja"); do
    kill -KILL "$p" 2>/dev/null
  done
  for p in /proc/[0-9]*; do
    p=${p#/proc/}
    jest_aplikacja "$p" && kill -KILL "$p" 2>/dev/null
  done
  for (( proba = 0; proba < 20; proba++ )); do
    [[ -z $(procesy_sesji "$sesja") ]] && break
    sleep 0.05
  done
  local opis
  for p in $(zajmujacy_smoka); do
    opis=$(opis_procesu "$p")
    [[ $POZOSTAWIONE == *"$opis "* ]] || POZOSTAWIONE+="$opis "
    kill -KILL "$p" 2>/dev/null
  done
  for (( proba = 0; proba < 20; proba++ )); do
    [[ -z $(zajmujacy_smoka) ]] && break
    sleep 0.05
  done
}

# uruchom LIMIT_S [AKCJA...] -- [ZMIENNA=WARTOŚĆ...]
#
# Uruchamia „$SO_DRIV $APLIKACJA” w nowej sesji (grupa procesów = PID),
# ze stdout/stderr w plikach $OUT/$ERR (nowych dla każdego scenariusza).
# AKCJA ma postać „MS:polecenie” i jest wykonywana MS milisekund po starcie
# (akcje muszą być posortowane). Po zakończeniu ustawia: KOD (kod wyjścia),
# PRZEKROCZONO (0/1), CZAS_MS, POZOSTAWIONE (procesy trzymające urządzenie).
uruchom() {
  local limit=$1
  shift
  local -a akcje=()
  while [[ $# -gt 0 && $1 != -- ]]; do
    akcje+=("$1")
    shift
  done
  [[ $# -gt 0 ]] && shift

  local -a srodowisko=(PATH="$PATH" HOME="${HOME:-/tmp}" LC_ALL=C.UTF-8 SO_TEST_SEED="$SEED")
  if [[ -n $SMOK_EMU ]]; then
    srodowisko+=(LD_PRELOAD="$SMOK_EMU" SMOK_EMU_SEED="$SEED" SMOK_EMU_PLIK="$SMOK_EMU_PLIK")
  fi

  # Zmienne SO_TEST_*, które musi otrzymać aplikacja testowa.
  local -a nazwy=()
  local z
  for z in "${srodowisko[@]}" "$@"; do
    [[ $z == SO_TEST_*=* ]] && nazwy+=("${z%%=*}")
  done
  ZMIENNE_OCZEKIWANE=$(printf '%s\n' "${nazwy[@]}" | sort -u | tr '\n' ' ')

  # Nowe pliki: proces, który przeżyłby poprzedni scenariusz, pisze do starych.
  NR_SCENARIUSZA=$(( NR_SCENARIUSZA + 1 ))
  OUT=$KAT/stdout.$NR_SCENARIUSZA
  ERR=$KAT/stderr.$NR_SCENARIUSZA
  SYGNALY_MS=()
  PRZEKROCZONO=0
  POZOSTAWIONE=''
  APLIKACJA_EXE=$(readlink -f "$APLIKACJA")
  T0=$(teraz_ms)
  (
    # Program studenta ma dostać tylko deskryptory 0, 1 i 2.
    for f in /proc/$BASHPID/fd/*; do
      n=${f##*/}
      if [[ $n =~ ^[0-9]+$ ]] && (( n > 2 && n < 255 )); then
        eval "exec $n>&-"
      fi
    done
    # Limity chronią testy przed np. nieskończonym fork() albo wypisywaniem.
    [[ -n $LIMIT_PROCESOW ]] && ulimit -u "$LIMIT_PROCESOW" 2>/dev/null
    ulimit -f 102400 2>/dev/null
    ulimit -c 0 2>/dev/null
    exec env -i "${srodowisko[@]}" "$@" setsid "$SO_DRIV" "$APLIKACJA"
  ) </dev/null >"$OUT" 2>"$ERR" &
  PID=$!

  local i=0 t
  while zyje; do
    t=$(ms_od_startu)
    while (( i < ${#akcje[@]} )) && (( t >= ${akcje[i]%%:*} )); do
      eval "${akcje[i]#*:}"
      i=$(( i + 1 ))
    done
    if (( t > limit * 1000 )); then
      PRZEKROCZONO=1
      break
    fi
    sleep 0.05
  done

  # Po zakończeniu so_driv żaden proces programu (także w tej samej sesji)
  # nie może dalej trzymać urządzenia. Chwila na samodzielne zakończenie.
  local proba p
  if (( ! PRZEKROCZONO )); then
    for (( proba = 0; proba < 10; proba++ )); do
      [[ -z $(zajmujacy_smoka) ]] && break
      sleep 0.05
    done
    for p in $(zajmujacy_smoka); do
      POZOSTAWIONE+="$(opis_procesu "$p") "
    done
  fi

  kill -KILL -- -"$PID" 2>/dev/null
  # wait może zostać przerwany przez sygnał obsługiwany przez trap.
  local w
  while :; do
    { wait "$PID"; } 2>/dev/null
    w=$?
    if (( w > 128 )) && [[ -e /proc/$PID ]]; then
      continue
    fi
    break
  done
  KOD=$w
  CZAS_MS=$(ms_od_startu)
  sprzataj_po_scenariuszu "$PID"
  PID=''
}

# Wysyła sygnał do całej grupy procesów (so_driv i aplikacji testowej).
sygnal_grupy() {
  SYGNALY_MS+=("$(ms_od_startu)")
  kill -s "$1" -- -"$PID" 2>/dev/null
}

# ---------------------------------------------------------------------------
# Sprawdzenia
# ---------------------------------------------------------------------------

BLAD=''

blad() {
  BLAD=$1
  return 1
}

# Liczba linii stdout równych dokładnie $1.
ile_linii() {
  grep -a -cxF -- "$1" "$OUT"
}

# Tekst bezpieczny do wyświetlenia (bez znaków sterujących, przycięty).
czytelny() {
  printf '%s' "$1" | tr -d '\000-\010\013-\037\177' | cut -c1-120
}

# Pierwsza linia błędu zgłoszona przez aplikację testową (z kontynuacją).
blad_aplikacji() {
  awk '/^so-driv-test-app: \[ERR\]/ { b = 1; sub(/^so-driv-test-app: \[ERR\] /, ""); print; next }
       b && /^    / { print; next }
       b { exit }' "$ERR"
}

# Standardowe sprawdzenia po zakończeniu scenariusza:
#   $1 – oczekiwany opis zakończenia aplikacji testowej, np. „exit 0”.
sprawdz_zakonczenie() {
  local oczekiwane=$1
  if (( PRZEKROCZONO )); then
    if [[ -n $(blad_aplikacji) ]]; then
      blad "Aplikacja testowa zgłosiła błąd: $(blad_aplikacji) (a so_driv nie zakończył działania w limicie czasu)"
      return 1
    fi
    blad "Przekroczono limit czasu – so_driv nie zakończył działania (czy wykrywasz zakończenie aplikacji testowej i kończysz program?)"
    return 1
  fi
  local b
  b=$(blad_aplikacji)
  if [[ -n $b ]]; then
    blad "Aplikacja testowa zgłosiła błąd: $b"
    return 1
  fi
  if ! grep -aq "^so-driv-test-app: " "$ERR"; then
    blad "Aplikacja testowa nic nie wypisała – czy została uruchomiona (exec ścieżki z argv[1]) i dziedziczy stderr?"
    return 1
  fi
  local zmienne
  zmienne=$(sed -n 's/^so-driv-test-app: \[INF\] Zmienne testów: //p' "$ERR" | head -n 1 \
            | tr ' ' '\n' | grep -v '^(brak)$' | sort -u | tr '\n' ' ')
  if [[ $zmienne != "$ZMIENNE_OCZEKIWANE" ]]; then
    blad "Aplikacja testowa nie otrzymała środowiska so_driv (zmienne SO_TEST_*: oczekiwano „${ZMIENNE_OCZEKIWANE% }”, otrzymała „${zmienne:-(brak)}”) – dziecko musi dziedziczyć środowisko (np. execv/execl albo execve z environ)"
    return 1
  fi
  if ! grep -aqxF "so-driv-test-app: [OK] wszystkie testy zaliczone" "$ERR"; then
    blad "Aplikacja testowa nie zakończyła testów (brak linii „[OK] wszystkie testy zaliczone” na stderr)"
    return 1
  fi
  if (( KOD != 2 )); then
    if (( KOD > 128 )); then
      blad "so_driv zakończył się kodem $KOD (oczekiwano 2) – prawdopodobnie został zabity sygnałem $(( KOD - 128 ))"
    else
      blad "so_driv zakończył się kodem $KOD (oczekiwano 2)"
    fi
    return 1
  fi
  local ostatnia
  ostatnia=$(tail -n 1 "$OUT")
  if [[ $ostatnia != "Aplikacja testowa zakończyła działanie: $oczekiwane" ]]; then
    if grep -aqxF "Aplikacja testowa zakończyła działanie: $oczekiwane" "$OUT"; then
      blad "Komunikat o zakończeniu aplikacji testowej nie jest ostatnią linią stdout – czy wcześniejsze linie nie czekały w buforze stdio (printf bez fflush) aż do wyjścia z programu?"
    else
      blad "Brak linii „Aplikacja testowa zakończyła działanie: $oczekiwane” na stdout (ostatnia linia: „$(czytelny "$ostatnia")”)"
    fi
    return 1
  fi
  local obce
  obce=$(grep -a -n -m 1 -vxE 'Otrzymano Keep alive|\|[0-9]+\|[0-9]+\||Aplikacja testowa zakończyła działanie: (exit|signal) [0-9]+' "$OUT")
  if [[ -n $obce ]]; then
    local nr=${obce%%:*} tresc=${obce#*:}
    if [[ -z $tresc ]]; then
      blad "Nieoczekiwana pusta linia nr $nr na stdout (na stdout wypisuj tylko linie opisane w treści zadania)"
    else
      blad "Nieoczekiwana linia nr $nr na stdout: „$(czytelny "$tresc")” (komunikaty diagnostyczne wypisuj na stderr)"
    fi
    return 1
  fi
  if (( $(ile_linii "Aplikacja testowa zakończyła działanie: $oczekiwane") != 1 )); then
    blad "Komunikat o zakończeniu aplikacji testowej pojawił się więcej niż raz"
    return 1
  fi
  local wyslane otrzymane
  wyslane=$(sed -n 's/^so-driv-test-app: \[INF\] Wysłano łącznie \([0-9]*\) wiadomości keep alive$/\1/p' "$ERR")
  otrzymane=$(ile_linii "Otrzymano Keep alive")
  if [[ -n $wyslane && $wyslane != "$otrzymane" ]]; then
    blad "Aplikacja testowa wysłała $wyslane wiadomości keep alive, a na stdout jest $otrzymane linii „Otrzymano Keep alive”"
    return 1
  fi
  if [[ -n $POZOSTAWIONE ]]; then
    blad "Po zakończeniu so_driv urządzenie $SMOK_DEV było nadal otwarte przez: ${POZOSTAWIONE% } – wszystkie procesy programu muszą się zakończyć albo zamknąć urządzenie"
    return 1
  fi
  return 0
}

# Linie |S|K| ze stdout jako „S K”.
linie_SK() {
  sed -n 's/^|\([0-9]\+\)|\([0-9]\+\)|$/\1 \2/p' "$OUT"
}

# sprawdz_linie_SK K1 K2 ... – po jednej linii |S|K| na każdy z sygnałów
# SIGUSR2 (wszystkie muszą zostać wysłane, zanim program się zakończy).
sprawdz_linie_SK() {
  local -a oczekiwane_K=("$@") linie
  if (( ${#SYGNALY_MS[@]} != ${#oczekiwane_K[@]} )); then
    blad "Program zakończył działanie, zanim wysłano wszystkie sygnały SIGUSR2 (wysłano ${#SYGNALY_MS[@]} z ${#oczekiwane_K[@]})"
    return 1
  fi
  mapfile -t linie < <(linie_SK)
  if (( ${#linie[@]} != ${#SYGNALY_MS[@]} )); then
    blad "Wysłano ${#SYGNALY_MS[@]} sygnały SIGUSR2, a na stdout jest ${#linie[@]} linii |S|K|"
    return 1
  fi
  local i S K s_ocz
  for i in "${!linie[@]}"; do
    read -r S K <<<"${linie[i]}"
    S=$(( 10#$S ))
    K=$(( 10#$K ))
    s_ocz=$(( SYGNALY_MS[i] / 1000 ))
    if (( S < s_ocz - 1 || S > s_ocz + 1 )); then
      blad "Linia |$S|$K|: S=$S, a sygnał wysłano po $(( SYGNALY_MS[i] / 1000 )),$(( SYGNALY_MS[i] % 1000 / 100 )) s od startu (dopuszczalne $(( s_ocz - 1 ))–$(( s_ocz + 1 )))"
      return 1
    fi
    if (( K != oczekiwane_K[i] )); then
      blad "Linia |$S|$K|: K=$K, a do tej chwili wysłano ${oczekiwane_K[i]} wiadomości keep alive"
      return 1
    fi
  done
}

# ---------------------------------------------------------------------------
# Inspekcja procesu przez /proc (bez strace)
# ---------------------------------------------------------------------------

# Cele dowiązań /proc/PID/fd/* (po jednym w linii: „fd cel”).
deskryptory() {
  local f
  for f in /proc/"$1"/fd/*; do
    [[ -e $f || -L $f ]] || continue
    echo "${f##*/} $(readlink "$f")"
  done
}

# Tryb dostępu deskryptora: 0 – odczyt, 1 – zapis, 2 – odczyt i zapis.
tryb_fd() {
  local flagi
  flagi=$(sed -n 's/^flags:[[:space:]]*//p' /proc/"$1"/fdinfo/"$2" 2>/dev/null)
  [[ -n $flagi ]] && echo $(( 8#$flagi & 3 ))
}

# Funkcja jądra, w której czeka proces $1 (domyślnie so_driv), z
# /proc/PID/wchan („0” – proces działa). Wynik w zmiennej WCHAN.
# /proc/PID/syscall byłby dokładniejszy, ale wymaga uprawnień ptrace,
# których przy kernel.yama.ptrace_scope=1 nie mamy.
czytaj_wchan() {
  WCHAN=''
  { read -r WCHAN <"/proc/${1:-$PID}/wchan"; } 2>/dev/null
  [[ -n $WCHAN ]]
}

# Czas procesora (utime + stime) procesu $1 (domyślnie so_driv) w taktach zegara.
czas_cpu() {
  local s
  { s=$(<"/proc/${1:-$PID}/stat"); } 2>/dev/null || return 1
  s=${s##*) }
  local -a pola
  read -r -a pola <<<"$s"
  # Po „(comm) ” pole stanu ma indeks 0, utime 11, stime 12.
  echo $(( pola[11] + pola[12] ))
}

# Czas życia procesu $1 w milisekundach (starttime z /proc/PID/stat).
czas_zycia_ms() {
  local s u takty
  { s=$(<"/proc/$1/stat"); u=$(</proc/uptime); } 2>/dev/null || return 1
  takty=$(getconf CLK_TCK)
  s=${s##*) }
  local -a pola
  read -r -a pola <<<"$s"
  u=${u%% *}
  # /proc/uptime: „sekundy.setne”; starttime (indeks 19) jest w taktach.
  echo $(( 10#${u%.*}${u#*.}0 - pola[19] * 1000 / takty ))
}

# Liczba przełączeń kontekstu (dobrowolnych i wymuszonych) procesu $1 –
# miara tego, jak często proces się budzi.
przelaczenia() {
  local linia suma=0
  [[ -r /proc/$1/status ]] || return 1
  while IFS= read -r linia; do
    case $linia in
      voluntary_ctxt_switches:*|nonvoluntary_ctxt_switches:*)
        suma=$(( suma + ${linia##*[[:space:]]} )) ;;
    esac
  done <"/proc/$1/status"
  echo "$suma"
}

# ---------------------------------------------------------------------------
# Przebieg testów
# ---------------------------------------------------------------------------

LICZ_TESTY=0
LICZ_OK=0
SUMA_PKT=0
MAKS_PKT=0

# Końcówka pliku z wyjściem programu. Każda linia dostaje prefiks „| ”, więc
# wyjście studenta nie zostanie odczytane jako polecenie GitHub Actions.
wcieta_koncowka() {
  local plik=$1 ile=$2 tytul=$3
  if [[ -s $plik ]]; then
    echo "    ${K_SZARY}--- $tytul (ostatnie $ile linii) ---${K_RESET}"
    tail -n "$ile" "$plik" | cut -c1-200 | tr -d '\000-\010\013-\037\177' | sed 's/^/    | /'
  else
    echo "    ${K_SZARY}--- $tytul: pusto ---${K_RESET}"
  fi
}

# testuj ID "Nazwa" PUNKTY POWTÓRZENIA FUNKCJA
testuj() {
  local id=$1 nazwa=$2 pkt=$3 powt=$4 funkcja=$5
  # TYLKO jest wzorcem powłoki, dlatego bez cudzysłowu.
  if [[ -n $TYLKO && $id != $TYLKO ]]; then
    return 0
  fi
  LICZ_TESTY=$(( LICZ_TESTY + 1 ))
  MAKS_PKT=$(( MAKS_PKT + pkt ))
  local ok=1 r
  for (( r = 1; r <= powt; r++ )); do
    BLAD=''
    if ! "$funkcja"; then
      ok=0
      [[ -z $BLAD ]] && BLAD="test niezaliczony"
      (( powt > 1 )) && BLAD="$BLAD (przebieg $r z $powt)"
      break
    fi
  done

  local szczegoly=''
  if (( ok )); then
    LICZ_OK=$(( LICZ_OK + 1 ))
    SUMA_PKT=$(( SUMA_PKT + pkt ))
    echo "${K_OK}[ OK ]${K_RESET} $nazwa"
    if (( SZCZEGOLY )); then
      wcieta_koncowka "$OUT" 15 stdout
      wcieta_koncowka "$ERR" 15 stderr
    fi
  else
    echo "${K_BLAD}[BŁĄD]${K_RESET} $nazwa"
    echo "    $BLAD"
    szczegoly=$( { wcieta_koncowka "$OUT" 10 stdout; wcieta_koncowka "$ERR" 15 stderr; } )
    echo "$szczegoly"
  fi

  if [[ -n $WYNIKI_TSV ]]; then
    printf '%s\t%s\t%s\t%s\n' "$id" "$nazwa" "$(( ok ? pkt : 0 ))" "$pkt" >>"$WYNIKI_TSV"
    if [[ -n $WYNIKI_KAT ]] && (( ! ok )); then
      { echo "$BLAD"; echo "$szczegoly" | sed 's/\x1b\[[0-9;]*m//g'; } >"$WYNIKI_KAT/$id.txt"
    fi
  fi
  return 0
}

wstepne_sprawdzenia() {
  if [[ ! -x $SO_DRIV ]]; then
    echo "${K_BLAD}Brak programu $SO_DRIV – najpierw uruchom „make”.${K_RESET}"
    exit 1
  fi
  if [[ ! -e $APLIKACJA ]]; then
    echo "${K_BLAD}Brak aplikacji testowej $APLIKACJA.${K_RESET}"
    exit 1
  fi
  if [[ ! -x $APLIKACJA ]]; then
    echo "${K_BLAD}Aplikacja testowa $APLIKACJA nie ma prawa wykonywania – uruchom: chmod +x $APLIKACJA${K_RESET}"
    exit 1
  fi
  if [[ -n $SMOK_EMU ]]; then
    # Emulator udostępnia urządzenie jako zwykły plik (osobny dla każdego
    # przebiegu), dzięki czemu działa też wykrywanie procesów, które go trzymają.
    : "${SMOK_EMU_PLIK:=$KAT/smok-emu}"
    : >"$SMOK_EMU_PLIK"
    SMOK_DEV=$SMOK_EMU_PLIK
  else
    if [[ ! -c $SMOK_DEV ]]; then
      echo "${K_BLAD}Brak urządzenia $SMOK_DEV – załaduj sterownik („make smok”).${K_RESET}"
      exit 1
    fi
    if [[ ! -r $SMOK_DEV || ! -w $SMOK_DEV ]]; then
      echo "${K_BLAD}Brak uprawnień do $SMOK_DEV – uruchom „make smok”.${K_RESET}"
      exit 1
    fi
  fi
  : "${SMOK_LINK:=$SMOK_DEV}"
  # Urządzenie można otworzyć tylko raz – nic innego nie może go trzymać.
  local p
  for p in $(zajmujacy_smoka); do
    if [[ ${SPRAWDZARKA_ZABIJA:-0} == 1 ]]; then
      kill -KILL "$p" 2>/dev/null
    else
      echo "${K_BLAD}Urządzenie $SMOK_DEV jest otwarte przez proces $(opis_procesu "$p") – zakończ go przed testami.${K_RESET}"
      exit 1
    fi
  done
  if [[ -z ${SEED:-} ]]; then
    if [[ -r /sys/module/so_smok/parameters/seed ]]; then
      SEED=$(</sys/module/so_smok/parameters/seed)
    else
      SEED=${SMOK_EMU_SEED:-14}
    fi
  fi
  # Limit procesów (wątków) użytkownika dla programu studenta: obecna liczba
  # plus zapas. RLIMIT_NPROC liczy wszystkie zadania tego użytkownika, także
  # te spoza kontenera (ich liczbę podaje autograder w ZADANIA_HOSTA).
  local zadania
  zadania=$(ps -L -u "$(id -u)" --no-headers 2>/dev/null | wc -l)
  if (( zadania > 0 )); then
    LIMIT_PROCESOW=$(( zadania + ${ZADANIA_HOSTA:-0} + 256 ))
  fi
}

podsumowanie() {
  echo
  if (( LICZ_OK == LICZ_TESTY )); then
    echo "${K_POGR}${K_OK}Zaliczono wszystkie testy ($LICZ_OK/$LICZ_TESTY).${K_RESET}"
  else
    echo "${K_POGR}${K_BLAD}Zaliczono $LICZ_OK/$LICZ_TESTY testów.${K_RESET}"
  fi
  (( LICZ_OK == LICZ_TESTY ))
}
