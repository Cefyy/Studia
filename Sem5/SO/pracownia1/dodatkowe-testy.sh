#!/usr/bin/env bash
# Dodatkowe testy do pracowni nr 1 „Obsługa sterownika”.
#
# Uruchamiaj w maszynie wirtualnej po zbudowaniu programu:
#   make && bash dodatkowe-testy.sh
#
# Opcje (zmienne środowiskowe):
#   POWT=2          – ile razy powtarzać każdy test (domyślnie 1; sprawdzarka używa 2)
#   TYLKO=wzorzec   – uruchom tylko wybrane testy (np. TYLKO='block*' albo TYLKO='*sig*')
#   SZCZEGOLY=1     – wypisz końcówkę stdout/stderr także dla zaliczonych testów
#   ZMIEN_SEED=1    – dodatkowo przetestuj przeładowanie sterownika z losowym seedem
#                     (wymaga sudo / skrypty/zaladuj-smoka.sh; przywraca poprzedni seed)
#
# Skrypt korzysta z frameworka z testy/wspolne.sh i NIE modyfikuje chronionych
# katalogów (bin/, include/, sterownik/, testy/, .github/).

cd "$(dirname "$0")" || exit 1
source testy/wspolne.sh

: "${POWT:=1}"
: "${ZMIEN_SEED:=0}"

ORG_APLIKACJA=$APLIKACJA
MOCK_BIN=$KAT/mock-app

# ---------------------------------------------------------------------------
# Pomocnicza aplikacja testowa (kompilowana w /tmp) do przypadków brzegowych,
# których nie wywołuje bezpośrednio bin/so-driv-test-app.
# ---------------------------------------------------------------------------

zbuduj_mock_app() {
  local src=$KAT/mock-app.c
  cat >"$src" <<'EOF'
#define _GNU_SOURCE
#include <errno.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

extern char **environ;

static int ka_total = 0;

static void blad(const char *msg) {
  fprintf(stderr, "so-driv-test-app: [ERR] %s\n", msg);
  fflush(stderr);
  _exit(1);
}

static void wypisz_zmienne_so_test(void) {
  fprintf(stderr, "so-driv-test-app: [INF] Zmienne testów:");
  int ile = 0;
  for (char **e = environ; e && *e; e++) {
    if (strncmp(*e, "SO_TEST_", 8) == 0) {
      const char *eq = strchr(*e, '=');
      size_t len = eq ? (size_t)(eq - *e) : strlen(*e);
      fprintf(stderr, " %.*s", (int)len, *e);
      ile++;
    }
  }
  if (ile == 0)
    fprintf(stderr, " (brak)");
  fprintf(stderr, "\n");
  fflush(stderr);
}

static void zakoncz_ok(void) {
  fprintf(stderr, "so-driv-test-app: [INF] Wysłano łącznie %d wiadomości keep alive\n", ka_total);
  fprintf(stderr, "so-driv-test-app: [OK] wszystkie testy zaliczone\n");
  fflush(stderr);
}

static void zapisz_calosc(int fd, const void *buf, size_t len) {
  const uint8_t *p = buf;
  size_t off = 0;
  while (off < len) {
    ssize_t w = write(fd, p + off, len - off);
    if (w < 0) {
      if (errno == EINTR)
        continue;
      blad("błąd zapisu do potoku (so_driv zamknął potok lub zakończył działanie?)");
    }
    off += (size_t)w;
  }
}

static void wyslij_cmd(const char *cmd) {
  zapisz_calosc(STDOUT_FILENO, cmd, strlen(cmd));
}

static void wyslij_ka(int n) {
  uint8_t buf[128];
  while (n > 0) {
    int k = n > (int)sizeof(buf) ? (int)sizeof(buf) : n;
    memset(buf, '1', (size_t)k);
    zapisz_calosc(3, buf, (size_t)k);
    ka_total += k;
    n -= k;
  }
}

static void czytaj_dokladnie(int fd, uint8_t *buf, size_t len, int timeout_ms, const char *kontekst) {
  size_t off = 0;
  struct pollfd pfd = { .fd = fd, .events = POLLIN };
  while (off < len) {
    int r = poll(&pfd, 1, timeout_ms);
    if (r < 0) {
      if (errno == EINTR)
        continue;
      blad("poll() nie powiódł się w mock-app");
    }
    if (r == 0) {
      char msg[256];
      snprintf(msg, sizeof(msg), "%s: przekroczono czas oczekiwania (otrzymano %zu z %zu bajtów)",
               kontekst, off, len);
      blad(msg);
    }
    ssize_t n = read(fd, buf + off, len - off);
    if (n < 0) {
      if (errno == EINTR)
        continue;
      blad("read() nie powiódł się w mock-app");
    }
    if (n == 0) {
      char msg[256];
      snprintf(msg, sizeof(msg), "%s: niespodziewany EOF (otrzymano %zu z %zu bajtów)",
               kontekst, off, len);
      blad(msg);
    }
    off += (size_t)n;
  }
}

static size_t czytaj_do_ciszy(int fd, uint8_t *buf, size_t cap, int first_ms, int idle_ms,
                              const char *kontekst) {
  size_t off = 0;
  struct pollfd pfd = { .fd = fd, .events = POLLIN };
  while (off < cap) {
    int wait_ms = (off == 0) ? first_ms : idle_ms;
    int r = poll(&pfd, 1, wait_ms);
    if (r < 0) {
      if (errno == EINTR)
        continue;
      blad("poll() nie powiódł się w mock-app");
    }
    if (r == 0) {
      if (off == 0) {
        char msg[256];
        snprintf(msg, sizeof(msg), "%s: brak odpowiedzi ze sterownika w limicie czasu", kontekst);
        blad(msg);
      }
      break;
    }
    ssize_t n = read(fd, buf + off, cap - off);
    if (n < 0) {
      if (errno == EINTR)
        continue;
      blad("read() nie powiódł się w mock-app");
    }
    if (n == 0)
      break;
    off += (size_t)n;
  }
  return off;
}

static void sprawdz_cisze(int fd, int ms, const char *kontekst) {
  struct pollfd pfd = { .fd = fd, .events = POLLIN };
  int r;
  do {
    r = poll(&pfd, 1, ms);
  } while (r < 0 && errno == EINTR);
  if (r > 0 && (pfd.revents & POLLIN)) {
    uint8_t extra[64];
    ssize_t n = read(fd, extra, sizeof(extra));
    if (n > 0) {
      char msg[256];
      snprintf(msg, sizeof(msg), "%s: otrzymano %zd nadmiarowych bajtów na stdin", kontekst, n);
      blad(msg);
    }
  }
}

static void sprawdz_nukleotydy(const uint8_t *buf, size_t len, const char *kontekst) {
  for (size_t i = 0; i < len; i++) {
    uint8_t c = buf[i];
    if (c != 'A' && c != 'T' && c != 'G' && c != 'C') {
      char msg[256];
      snprintf(msg, sizeof(msg), "%s: niepoprawny bajt 0x%02x na pozycji %zu (oczekiwano A/T/G/C)",
               kontekst, c, i);
      blad(msg);
    }
  }
}

static size_t policz_kodony(const uint8_t *raw, size_t n, const char *kodon) {
  size_t ile = 0;
  for (size_t i = 0; i + 2 < n; i += 3) {
    if (raw[i] == (uint8_t)kodon[0] &&
        raw[i + 1] == (uint8_t)kodon[1] &&
        raw[i + 2] == (uint8_t)kodon[2]) {
      ile++;
    }
  }
  return ile;
}

static void sprawdz_block(const uint8_t *raw, size_t n, const char *kodon,
                          const uint8_t *out, size_t out_len, const char *kontekst) {
  char msg[256];
  if (out_len < 1) {
    snprintf(msg, sizeof(msg), "%s: pusta odpowiedź w trybie BLOCK", kontekst);
    blad(msg);
  }
  if (out_len % 2 != 1) {
    snprintf(msg, sizeof(msg),
             "%s: parzysta długość odpowiedzi BLOCK (%zu B; oczekiwano 2*k+1 – czy nie ucięto przy '\\0' przez strlen?)",
             kontekst, out_len);
    blad(msg);
  }
  if (out[out_len - 1] != 0) {
    snprintf(msg, sizeof(msg), "%s: odpowiedź BLOCK nie kończy się bajtem '\\0' (ostatni bajt: 0x%02x)",
             kontekst, out[out_len - 1]);
    blad(msg);
  }
  if (n < 3) {
    if (out_len != 1) {
      snprintf(msg, sizeof(msg), "%s: dla N=%zu oczekiwano dokładnie 1 bajtu ('\\0'), otrzymano %zu",
               kontekst, n, out_len);
      blad(msg);
    }
    return;
  }
  size_t maks = 2 * (n / 3) + 1;
  if (out_len > maks) {
    snprintf(msg, sizeof(msg), "%s: odpowiedź BLOCK za długa (%zu > %zu)", kontekst, out_len, maks);
    blad(msg);
  }
  size_t suma = 0;
  size_t bloki = (out_len - 1) / 2;
  for (size_t i = 0; i < bloki; i++) {
    uint16_t v = (uint16_t)out[2 * i] | ((uint16_t)out[2 * i + 1] << 8);
    suma += v;
  }
  size_t sep = policz_kodony(raw, n, kodon);
  size_t ocz_suma = (n / 3) - sep;
  if (suma != ocz_suma) {
    snprintf(msg, sizeof(msg),
             "%s: suma kodonów w blokach=%zu, oczekiwano %zu (nukleotydy=%zu, kodon=%s, wystąpienia=%zu, bajty=%zu)",
             kontekst, suma, ocz_suma, n, kodon, sep, out_len);
    blad(msg);
  }
  if (sep == 0 && bloki != 1) {
    snprintf(msg, sizeof(msg), "%s: brak kodonu %s w ciągu, oczekiwano 1 bloku, otrzymano %zu",
             kontekst, kodon, bloki);
    blad(msg);
  }
}

static void tryb_raw_granice(void) {
  uint8_t ref[2048], buf[2048], skladany[2048];

  wyslij_cmd("restart\nread 2048\n");
  czytaj_dokladnie(STDIN_FILENO, ref, 2048, 3000, "read 2048 #1");
  sprawdz_nukleotydy(ref, 2048, "read 2048 #1");
  sprawdz_cisze(STDIN_FILENO, 100, "po read 2048 #1");

  wyslij_cmd("restart\nread 2048\n");
  czytaj_dokladnie(STDIN_FILENO, buf, 2048, 3000, "read 2048 #2");
  if (memcmp(ref, buf, 2048) != 0)
    blad("restart + read 2048 nie zwróciło powtarzalnej sekwencji");

  wyslij_cmd("restart\nread 1\n");
  czytaj_dokladnie(STDIN_FILENO, skladany, 1, 3000, "read 1");
  wyslij_cmd("read 1024\n");
  czytaj_dokladnie(STDIN_FILENO, skladany + 1, 1024, 3000, "read 1024");
  wyslij_cmd("read 1023\n");
  czytaj_dokladnie(STDIN_FILENO, skladany + 1025, 1023, 3000, "read 1023");
  if (memcmp(ref, skladany, 2048) != 0)
    blad("read 1 + read 1024 + read 1023 różni się od read 2048");

  wyslij_cmd("restart\nread 1025\n");
  czytaj_dokladnie(STDIN_FILENO, skladany, 1025, 3000, "read 1025");
  wyslij_cmd("read 1023\n");
  czytaj_dokladnie(STDIN_FILENO, skladany + 1025, 1023, 3000, "read 1023 po 1025");
  if (memcmp(ref, skladany, 2048) != 0)
    blad("read 1025 + read 1023 różni się od read 2048 (problem z pętlą > SMOK_MAKS_ODCZYT)");

  sprawdz_cisze(STDIN_FILENO, 100, "koniec raw_granice");
}

static void tryb_block_granice(void) {
  uint8_t ref[1040], out[1024], tail[16];

  wyslij_cmd("restart\nread 1040\n");
  czytaj_dokladnie(STDIN_FILENO, ref, 1040, 3000, "read 1040 ref");
  sprawdz_nukleotydy(ref, 1040, "read 1040 ref");

  /* N = 1: sam bajt '\0', ale zużywa 1 nukleotyd */
  wyslij_cmd("restart\nblock CCC 1\n");
  size_t len = czytaj_do_ciszy(STDIN_FILENO, out, sizeof(out), 3000, 150, "block CCC 1");
  sprawdz_block(ref, 1, "CCC", out, len, "block CCC 1");
  wyslij_cmd("read 16\n");
  czytaj_dokladnie(STDIN_FILENO, tail, 16, 3000, "read 16 po block 1");
  if (memcmp(tail, ref + 1, 16) != 0)
    blad("po block CCC 1 kolejne read 16 nie zaczyna się od offsetu 1");

  /* N = 2: sam bajt '\0', ale zużywa 2 nukleotydy */
  wyslij_cmd("restart\nblock CCC 2\n");
  len = czytaj_do_ciszy(STDIN_FILENO, out, sizeof(out), 3000, 150, "block CCC 2");
  sprawdz_block(ref, 2, "CCC", out, len, "block CCC 2");
  wyslij_cmd("read 16\n");
  czytaj_dokladnie(STDIN_FILENO, tail, 16, 3000, "read 16 po block 2");
  if (memcmp(tail, ref + 2, 16) != 0)
    blad("po block CCC 2 kolejne read 16 nie zaczyna się od offsetu 2");

  /* N = 3 z kodonem różnym od pierwszego kodonu -> dokładnie [0x01, 0x00, 0x00] */
  const char *k3 = (ref[0] == 'A') ? "TTT" : "AAA";
  char cmd[64];
  snprintf(cmd, sizeof(cmd), "restart\nblock %s 3\n", k3);
  wyslij_cmd(cmd);
  len = czytaj_do_ciszy(STDIN_FILENO, out, sizeof(out), 3000, 150, "block k3 3");
  if (len != 3 || out[0] != 1 || out[1] != 0 || out[2] != 0)
    blad("block <inny_kodon> 3 nie zwrócił dokładnie [0x01, 0x00, 0x00]");
  wyslij_cmd("read 16\n");
  czytaj_dokladnie(STDIN_FILENO, tail, 16, 3000, "read 16 po block 3");
  if (memcmp(tail, ref + 3, 16) != 0)
    blad("po block <kodon> 3 kolejne read 16 nie zaczyna się od offsetu 3");

  /* N = 1024 (maksymalny) + powrót do RAW */
  wyslij_cmd("restart\nblock CCC 1024\n");
  len = czytaj_do_ciszy(STDIN_FILENO, out, sizeof(out), 3000, 150, "block CCC 1024");
  sprawdz_block(ref, 1024, "CCC", out, len, "block CCC 1024");
  wyslij_cmd("read 16\n");
  czytaj_dokladnie(STDIN_FILENO, tail, 16, 3000, "read 16 po block 1024");
  if (memcmp(tail, ref + 1024, 16) != 0)
    blad("po block CCC 1024 kolejne read 16 nie zaczyna się od offsetu 1024 (czy nie doczytywano w pętli?)");

  /* Zmiana kodonu dzielącego między kolejnymi block */
  wyslij_cmd("restart\nblock ATG 300\n");
  len = czytaj_do_ciszy(STDIN_FILENO, out, sizeof(out), 3000, 150, "block ATG 300");
  sprawdz_block(ref, 300, "ATG", out, len, "block ATG 300");
  wyslij_cmd("read 16\n");
  czytaj_dokladnie(STDIN_FILENO, tail, 16, 3000, "read 16 po block ATG 300");
  if (memcmp(tail, ref + 300, 16) != 0)
    blad("po block ATG 300 kolejne read 16 nie zaczyna się od offsetu 300");

  wyslij_cmd("restart\nblock GTT 300\n");
  len = czytaj_do_ciszy(STDIN_FILENO, out, sizeof(out), 3000, 150, "block GTT 300");
  sprawdz_block(ref, 300, "GTT", out, len, "block GTT 300");
  wyslij_cmd("read 16\n");
  czytaj_dokladnie(STDIN_FILENO, tail, 16, 3000, "read 16 po block GTT 300");
  if (memcmp(tail, ref + 300, 16) != 0)
    blad("po block GTT 300 kolejne read 16 nie zaczyna się od offsetu 300");
}

static void tryb_bledne_polecenia(void) {
  static const char *const zle[] = {
    "\n",
    "nieznane\n",
    "read\n",
    "read 0\n",
    "read -5\n",
    "read 2049\n",
    "read abc\n",
    "read 10 extra\n",
    "read 10abc\n",
    "block\n",
    "block CC 10\n",
    "block CCCC 10\n",
    "block XYZ 10\n",
    "block ccc 10\n",
    "block CCC 0\n",
    "block CCC -1\n",
    "block CCC 1025\n",
    "block CCC abc\n",
    "block CCC 10 extra\n",
    "restart 1\n",
  };
  for (size_t i = 0; i < sizeof(zle) / sizeof(zle[0]); i++) {
    wyslij_cmd(zle[i]);
    char opis[128];
    snprintf(opis, sizeof(opis), "błędne polecenie #%zu (%.40s)", i + 1, zle[i]);
    for (char *p = opis; *p; p++)
      if (*p == '\n') *p = ' ';
    sprawdz_cisze(STDIN_FILENO, 25, opis);
  }

  /* Po serii błędów program nadal musi obsługiwać poprawne polecenia */
  uint8_t buf[32];
  wyslij_cmd("restart\nread 32\n");
  czytaj_dokladnie(STDIN_FILENO, buf, 32, 3000, "read 32 po błędnych poleceniach");
  sprawdz_nukleotydy(buf, 32, "read 32 po błędnych poleceniach");
}

static void tryb_ramkowanie_ipc(void) {
  uint8_t ref[16], buf[32];

  wyslij_cmd("restart\nread 16\n");
  czytaj_dokladnie(STDIN_FILENO, ref, 16, 3000, "ref 16");
  sprawdz_nukleotydy(ref, 16, "ref 16");

  /* Polecenia rozbite na małe kawałki z opóźnieniami */
  static const char *const kawalki[] = { "re", "st", "art\nre", "ad ", "16\n" };
  for (size_t i = 0; i < sizeof(kawalki) / sizeof(kawalki[0]); i++) {
    wyslij_cmd(kawalki[i]);
    if (i == 1)
      wyslij_ka(2);
    usleep(60000);
  }
  czytaj_dokladnie(STDIN_FILENO, buf, 16, 3000, "pofragmentowane restart+read 16");
  if (memcmp(buf, ref, 16) != 0)
    blad("pofragmentowane polecenie zwróciło inne dane niż ref");

  /* Wiele poleceń sklejonych w jednym write() */
  wyslij_ka(3);
  wyslij_cmd("restart\nread 8\nread 8\nrestart\nread 16\n");
  czytaj_dokladnie(STDIN_FILENO, buf, 32, 3000, "sklejone 5 poleceń w jednym write");
  if (memcmp(buf, ref, 16) != 0 || memcmp(buf + 16, ref, 16) != 0)
    blad("sklejone polecenia w jednym write() dały błędną odpowiedź");
  sprawdz_cisze(STDIN_FILENO, 100, "koniec ramkowanie_ipc");
}

static void tryb_wyscig_koniec_ka(void) {
  /* Wypisz logi przed wysłaniem keep alive i natychmiast zakończ proces. */
  fprintf(stderr, "so-driv-test-app: [INF] Wysłano łącznie 10 wiadomości keep alive\n");
  fprintf(stderr, "so-driv-test-app: [OK] wszystkie testy zaliczone\n");
  fflush(stderr);
  wyslij_ka(10);
  _exit(0);
}

static void tryb_srodowisko_i_sigusr2(void) {
  const char *v = getenv("MOJA_ZMIENNA_TESTOWA");
  if (!v || strcmp(v, "wartosc_abc_123") != 0)
    blad("nie przekazano własnej zmiennej środowiskowej MOJA_ZMIENNA_TESTOWA");

  struct sigaction sa;
  if (sigaction(SIGUSR2, NULL, &sa) != 0)
    blad("sigaction(SIGUSR2) nie powiódł się");
  if (sa.sa_handler != SIG_IGN)
    blad("aplikacja testowa nie ma ustawionego ignorowania SIGUSR2 (SIG_IGN)");

  /* Wywołaj sterownik i zaczekaj, aby test mógł obejrzeć /proc */
  uint8_t buf[16];
  wyslij_cmd("restart\nread 16\n");
  czytaj_dokladnie(STDIN_FILENO, buf, 16, 3000, "read 16 przed inspekcją /proc");
  sprawdz_nukleotydy(buf, 16, "read 16 przed inspekcją /proc");
  wyslij_ka(1);
  usleep(1800000);
}

static void tryb_eintr_obciazenie(void) {
  uint8_t ref_raw[2048], cur_raw[2048];
  uint8_t ref_blk[1024], cur_blk[1024];

  wyslij_cmd("restart\nread 2048\n");
  czytaj_dokladnie(STDIN_FILENO, ref_raw, 2048, 3000, "eintr ref_raw");
  sprawdz_nukleotydy(ref_raw, 2048, "eintr ref_raw");

  wyslij_cmd("restart\nblock CCC 1024\n");
  size_t blk_len = czytaj_do_ciszy(STDIN_FILENO, ref_blk, sizeof(ref_blk), 3000, 150, "eintr ref_blk");
  sprawdz_block(ref_raw, 1024, "CCC", ref_blk, blk_len, "eintr ref_blk");

  for (int i = 0; i < 36; i++) {
    wyslij_ka(1);
    wyslij_cmd("restart\nread 2048\n");
    czytaj_dokladnie(STDIN_FILENO, cur_raw, 2048, 3000, "eintr pętla read 2048");
    if (memcmp(cur_raw, ref_raw, 2048) != 0)
      blad("uszkodzone dane read 2048 podczas wysyłania SIGUSR2 (EINTR?)");

    wyslij_cmd("restart\nblock CCC 1024\n");
    czytaj_dokladnie(STDIN_FILENO, cur_blk, blk_len, 3000, "eintr pętla block 1024");
    if (memcmp(cur_blk, ref_blk, blk_len) != 0)
      blad("uszkodzone dane block 1024 podczas wysyłania SIGUSR2 (EINTR?)");

    usleep(50000);
  }
}

static void tryb_seria_ka_sigusr2(void) {
  wyslij_ka(64);
  usleep(2600000);
}

int main(void) {
  /* SIGUSR1 i SIGPIPE muszą być nieszkodliwe podczas testów mock-app */
  struct sigaction sa = { 0 };
  sa.sa_handler = SIG_IGN;
  sigaction(SIGUSR1, &sa, NULL);
  sigaction(SIGPIPE, &sa, NULL);

  wypisz_zmienne_so_test();

  const char *tryb = getenv("MOCK_TRYB");
  if (!tryb)
    blad("brak zmiennej MOCK_TRYB");

  if (strcmp(tryb, "raw_granice") == 0) {
    tryb_raw_granice();
  } else if (strcmp(tryb, "block_granice") == 0) {
    tryb_block_granice();
  } else if (strcmp(tryb, "bledne_polecenia") == 0) {
    tryb_bledne_polecenia();
  } else if (strcmp(tryb, "ramkowanie_ipc") == 0) {
    tryb_ramkowanie_ipc();
  } else if (strcmp(tryb, "wyscig_koniec_ka") == 0) {
    tryb_wyscig_koniec_ka();
  } else if (strcmp(tryb, "srodowisko_i_sigusr2") == 0) {
    tryb_srodowisko_i_sigusr2();
  } else if (strcmp(tryb, "eintr_obciazenie") == 0) {
    tryb_eintr_obciazenie();
  } else if (strcmp(tryb, "seria_ka_sigusr2") == 0) {
    tryb_seria_ka_sigusr2();
  } else {
    blad("nieznany MOCK_TRYB");
  }

  zakoncz_ok();
  return 0;
}
EOF
  if ! gcc -O2 -Wall -Wextra "$src" -o "$MOCK_BIN"; then
    echo "${K_BLAD}Nie udało się skompilować pomocniczej aplikacji testowej ($src).${K_RESET}"
    exit 1
  fi
}

uruchom_mock() {
  APLIKACJA=$MOCK_BIN
  uruchom "$@"
  APLIKACJA=$ORG_APLIKACJA
}

# ---------------------------------------------------------------------------
# 1. Testy wbudowane w bin/so-driv-test-app nieobjęte przez testy/lokalne.sh
# ---------------------------------------------------------------------------

t_block_app() {
  uruchom 12 -- SO_TEST_BLOCK=1
  sprawdz_zakonczenie "exit 0"
}

t_seria_ka() {
  uruchom 10 -- SO_TEST_SERIA_KA=64
  sprawdz_zakonczenie "exit 0" || return 1
  local n
  n=$(ile_linii "Otrzymano Keep alive")
  (( n == 64 )) || blad "Oczekiwano 64 linii „Otrzymano Keep alive”, jest $n (czy obsługujesz wiele bajtów '1' w jednym read?)"
}

t_sygnal_kill() {
  uruchom 10 -- SO_TEST_SYGNAL=9
  sprawdz_zakonczenie "signal 9"
}

t_sygnal_term() {
  uruchom 10 -- SO_TEST_SYGNAL=15
  sprawdz_zakonczenie "signal 15"
}

t_exit_kody() {
  local kod
  for kod in 0 1 42 255; do
    uruchom 10 -- SO_TEST_EXIT="$kod"
    sprawdz_zakonczenie "exit $kod" || return 1
  done
}

# ---------------------------------------------------------------------------
# 2. Wypisywanie na bieżąco (brak buforowania stdout) i wielokrotny SIGUSR2
# ---------------------------------------------------------------------------

LIVE_BLAD=''
sprawdz_live_ka() {
  local ocz=$1 etykieta=$2
  local ile
  ile=$(ile_linii "Otrzymano Keep alive")
  if (( ile != ocz )); then
    LIVE_BLAD+="[$etykieta: oczekiwano $ocz linii Keep alive na żywo, jest $ile] "
  fi
}

sprawdz_live_sk() {
  local ocz_n=$1 etykieta=$2
  local ile
  ile=$(linie_SK | wc -l)
  if (( ile != ocz_n )); then
    LIVE_BLAD+="[$etykieta: oczekiwano $ocz_n linii |S|K| na żywo, jest $ile] "
  fi
}

t_stdout_na_biezaco() {
  LIVE_BLAD=''
  uruchom 12 \
    "1100:sprawdz_live_ka 2 po_1.1s" \
    "1500:sygnal_grupy USR2" \
    "2100:sprawdz_live_sk 1 po_2.1s" \
    "3800:sprawdz_live_ka 3 po_3.8s" \
    "4200:sygnal_grupy USR2" \
    "4800:sprawdz_live_sk 2 po_4.8s" \
    -- SO_TEST_SCENARIUSZ_SIGUSR2=1
  sprawdz_zakonczenie "exit 0" || return 1
  sprawdz_linie_SK 2 3 || return 1
  [[ -z $LIVE_BLAD ]] || blad "Wyjście nie pojawiało się na bieżąco (czy opróżniasz stdout po każdej linii?): $LIVE_BLAD"
}

t_sigusr2_seria() {
  uruchom 12 \
    "600:sygnal_grupy USR2" \
    "1600:sygnal_grupy USR2" \
    "3700:sygnal_grupy USR2" \
    "4700:sygnal_grupy USR2" \
    -- SO_TEST_SCENARIUSZ_SIGUSR2=1
  sprawdz_zakonczenie "exit 0" || return 1
  sprawdz_linie_SK 2 2 3 3
}

t_sigusr2_z_seria_ka() {
  uruchom_mock 10 \
    "1000:sygnal_grupy USR2" \
    "2000:sygnal_grupy USR2" \
    -- MOCK_TRYB=seria_ka_sigusr2
  sprawdz_zakonczenie "exit 0" || return 1
  sprawdz_linie_SK 64 64
}

# ---------------------------------------------------------------------------
# 3. Kontrola deskryptorów (/proc), timerfd, /dev/smok i brak busy waiting
# ---------------------------------------------------------------------------

INSPEKCJA_BLAD=''
inspekcja_deskryptorow() {
  local child p linia fd cel tryb
  child=$(pid_aplikacji)
  if [[ -z $child ]]; then
    INSPEKCJA_BLAD+="[nie znaleziono PID aplikacji testowej] "
    return
  fi

  local ma_fd3=0
  while IFS= read -r linia; do
    fd=${linia%% *}
    cel=${linia#* }
    [[ $fd =~ ^[0-9]+$ ]] || continue
    if (( fd > 3 )); then
      INSPEKCJA_BLAD+="[wyciek deskryptora $fd -> $cel w dziecku (brak O_CLOEXEC/close)] "
    fi
    if [[ $cel == *smok* || $cel == *timerfd* ]]; then
      INSPEKCJA_BLAD+="[dziecko odziedziczyło zabroniony zasób fd $fd -> $cel] "
    fi
    if [[ $fd == 3 ]]; then
      ma_fd3=1
      [[ $cel == pipe:* ]] || INSPEKCJA_BLAD+="[fd 3 dziecka nie jest potokiem ($cel)] "
      tryb=$(tryb_fd "$child" 3)
      [[ $tryb == 1 ]] || INSPEKCJA_BLAD+="[fd 3 dziecka ma tryb $tryb zamiast O_WRONLY (1)] "
    fi
  done < <(deskryptory "$child")
  (( ma_fd3 )) || INSPEKCJA_BLAD+="[brak deskryptora 3 w aplikacji testowej] "

  local ma_timerfd=0 ma_smok=0 maks_fd=0 ile_fd
  for p in $(procesy_rozwiazania); do
    ile_fd=0
    while IFS= read -r linia; do
      fd=${linia%% *}
      cel=${linia#* }
      ile_fd=$(( ile_fd + 1 ))
      [[ $cel == *timerfd* ]] && ma_timerfd=1
      [[ /proc/$p/fd/$fd -ef $SMOK_DEV ]] && ma_smok=1
    done < <(deskryptory "$p")
    (( ile_fd > maks_fd )) && maks_fd=$ile_fd
  done
  (( ma_timerfd )) || INSPEKCJA_BLAD+="[brak otwartego timerfd w procesach rozwiązania] "
  (( ma_smok )) || INSPEKCJA_BLAD+="[brak otwartego $SMOK_DEV podczas obsługi poleceń] "
  (( maks_fd <= 20 )) || INSPEKCJA_BLAD+="[zbyt wiele otwartych deskryptorów w rozwiązaniu: $maks_fd] "
}

t_deskryptory() {
  INSPEKCJA_BLAD=''
  uruchom_mock 10 "600:inspekcja_deskryptorow" \
    -- MOCK_TRYB=srodowisko_i_sigusr2 MOJA_ZMIENNA_TESTOWA=wartosc_abc_123
  sprawdz_zakonczenie "exit 0" || return 1
  [[ -z $INSPEKCJA_BLAD ]] || blad "Błędy kontroli deskryptorów/zasobów: $INSPEKCJA_BLAD"
}

CPU_START=0
CPU_KONIEC=0
SW_START=0
SW_KONIEC=0
POLL_PROBKI=0
POLL_TRAFIENIA=0

suma_cpu_rozw() {
  local p c suma=0
  for p in $(procesy_rozwiazania); do
    c=$(czas_cpu "$p") && suma=$(( suma + c ))
  done
  echo "$suma"
}

suma_sw_rozw() {
  local p s suma=0
  for p in $(procesy_rozwiazania); do
    s=$(przelaczenia "$p") && suma=$(( suma + s ))
  done
  echo "$suma"
}

probka_wchan() {
  local p traf=0
  POLL_PROBKI=$(( POLL_PROBKI + 1 ))
  for p in $(procesy_rozwiazania); do
    if czytaj_wchan "$p"; then
      case $WCHAN in
        *poll*|*select*|ep_poll) traf=1 ;;
      esac
    fi
  done
  (( traf )) && POLL_TRAFIENIA=$(( POLL_TRAFIENIA + 1 ))
}

start_pomiaru_idle() {
  CPU_START=$(suma_cpu_rozw)
  SW_START=$(suma_sw_rozw)
  probka_wchan
}

koniec_pomiaru_idle() {
  probka_wchan
  CPU_KONIEC=$(suma_cpu_rozw)
  SW_KONIEC=$(suma_sw_rozw)
}

t_brak_aktywnego_czekania() {
  CPU_START=0 CPU_KONIEC=0 SW_START=0 SW_KONIEC=0 POLL_PROBKI=0 POLL_TRAFIENIA=0
  uruchom 12 \
    "1000:start_pomiaru_idle" \
    "1700:probka_wchan" \
    "2400:probka_wchan" \
    "3400:probka_wchan" \
    "4500:koniec_pomiaru_idle" \
    -- SO_TEST_SCENARIUSZ_SIGUSR2=1
  sprawdz_zakonczenie "exit 0" || return 1

  local d_cpu=$(( CPU_KONIEC - CPU_START ))
  local d_sw=$(( SW_KONIEC - SW_START ))
  if (( POLL_PROBKI < 4 )); then
    blad "Zbyt mało próbek bezczynności ($POLL_PROBKI)"
    return 1
  fi
  if (( d_cpu > 15 )); then
    blad "Zbyt duże zużycie CPU podczas bezczynności: +$d_cpu taktów w 3,5 s (aktywne czekanie?)"
    return 1
  fi
  if (( d_sw > 80 )); then
    blad "Zbyt wiele przełączeń kontekstu podczas bezczynności: +$d_sw w 3,5 s (krótki timeout w poll()?)"
    return 1
  fi
  if (( POLL_TRAFIENIA < 2 )); then
    blad "Rozwiązanie nie czekało w poll/epoll/select podczas bezczynności ($POLL_TRAFIENIA/$POLL_PROBKI próbek)"
    return 1
  fi
}

# ---------------------------------------------------------------------------
# 4. Przeplatanie wszystkich zdarzeń, EINTR i wielokrotne uruchomienia
# ---------------------------------------------------------------------------

t_przeplatanie_app() {
  uruchom 15 \
    "500:sygnal_grupy USR2" \
    "1100:sygnal_grupy USR2" \
    "1700:sygnal_grupy USR2" \
    "2300:sygnal_grupy USR2" \
    "2900:sygnal_grupy USR2" \
    -- SO_TEST_BASE=1 SO_TEST_FD=1 SO_TEST_KEEP_ALIVE=1 SO_TEST_SERIA_KA=32 \
       SO_TEST_SIGUSR1=4 SO_TEST_READ=1 SO_TEST_BLOCK=1
  sprawdz_zakonczenie "exit 0" || return 1
  local ka_n
  ka_n=$(ile_linii "Otrzymano Keep alive")
  if (( ka_n != 37 )); then
    blad "Oczekiwano 37 linii Keep alive (5 + 32), jest $ka_n"
    return 1
  fi
  local sk_n
  sk_n=$(linie_SK | wc -l)
  (( sk_n == ${#SYGNALY_MS[@]} )) || blad "Wysłano ${#SYGNALY_MS[@]} sygnałów SIGUSR2, a wypisano $sk_n linii |S|K|"
}

t_zwolnienie_smoka() {
  uruchom 10 -- SO_TEST_READ=1 SO_TEST_SYGNAL=9
  sprawdz_zakonczenie "signal 9" || return 1
  uruchom 10 -- SO_TEST_READ=1 SO_TEST_BLOCK=1
  sprawdz_zakonczenie "exit 0"
}

# ---------------------------------------------------------------------------
# 5. Testy przypadków brzegowych z własną aplikacją mock-app
# ---------------------------------------------------------------------------

t_raw_granice() {
  uruchom_mock 12 -- MOCK_TRYB=raw_granice
  sprawdz_zakonczenie "exit 0"
}

t_block_granice() {
  uruchom_mock 15 -- MOCK_TRYB=block_granice
  sprawdz_zakonczenie "exit 0"
}

t_bledne_polecenia() {
  uruchom_mock 12 -- MOCK_TRYB=bledne_polecenia
  sprawdz_zakonczenie "exit 0" || return 1
  # Sprawdź, czy so_driv zgłosił błędy na stderr (linie inne niż so-driv-test-app).
  if ! grep -aqv '^so-driv-test-app: ' "$ERR"; then
    blad "so_driv nie zgłosił żadnych komunikatów o błędnych poleceniach na stderr"
    return 1
  fi
}

t_ramkowanie_ipc() {
  uruchom_mock 12 -- MOCK_TRYB=ramkowanie_ipc
  sprawdz_zakonczenie "exit 0"
}

t_wyscig_koniec_ka() {
  uruchom_mock 10 -- MOCK_TRYB=wyscig_koniec_ka
  sprawdz_zakonczenie "exit 0"
}

t_eintr_obciazenie() {
  uruchom_mock 15 \
    "350:sygnal_grupy USR2" \
    "700:sygnal_grupy USR2" \
    "1050:sygnal_grupy USR2" \
    "1400:sygnal_grupy USR2" \
    -- MOCK_TRYB=eintr_obciazenie
  sprawdz_zakonczenie "exit 0" || return 1
  if (( ${#SYGNALY_MS[@]} < 3 )); then
    blad "Zbyt mało wysłanych sygnałów SIGUSR2 (${#SYGNALY_MS[@]}) – aplikacja zakończyła się zbyt wcześnie"
    return 1
  fi
  local sk_n
  sk_n=$(linie_SK | wc -l)
  (( sk_n == ${#SYGNALY_MS[@]} )) || blad "Wysłano ${#SYGNALY_MS[@]} sygnałów SIGUSR2, a jest $sk_n linii |S|K|"
}

# ---------------------------------------------------------------------------
# 6. Sprawdzenie wymogu z treści (zmienna x_ziovb)
# ---------------------------------------------------------------------------

t_zmienna_x_ziovb() {
  if ! grep -Eq '\bx_ziovb\b' *.c *.h 2>/dev/null; then
    blad "W plikach *.c / *.h nie znaleziono wymaganej w treści zadania zmiennej x_ziovb"
    return 1
  fi
}

# ---------------------------------------------------------------------------
# 7. Opcjonalny test z innym (losowym) seedem sterownika (ZMIEN_SEED=1)
# ---------------------------------------------------------------------------

t_losowy_seed() {
  local stary_seed=$SEED
  local nowy_seed=$(( (RANDOM % 9000) + 100 ))
  (( nowy_seed == stary_seed )) && nowy_seed=$(( nowy_seed + 1 ))

  if ! bash skrypty/zaladuj-smoka.sh "seed=$nowy_seed" >/dev/null 2>&1; then
    blad "Nie udało się przeładować sterownika z seed=$nowy_seed"
    return 1
  fi
  SEED=$nowy_seed

  local ok=1
  uruchom 12 -- SO_TEST_READ=1 SO_TEST_BLOCK=1
  sprawdz_zakonczenie "exit 0" || ok=0
  if (( ok )); then
    uruchom_mock 15 -- MOCK_TRYB=block_granice
    sprawdz_zakonczenie "exit 0" || ok=0
  fi

  bash skrypty/zaladuj-smoka.sh "seed=$stary_seed" >/dev/null 2>&1
  SEED=$stary_seed
  (( ok ))
}

# ---------------------------------------------------------------------------
# Uruchomienie
# ---------------------------------------------------------------------------

wstepne_sprawdzenia
zbuduj_mock_app

echo "${K_POGR}Dodatkowe testy pracowni 1 (seed $SEED, powtórzenia: $POWT)${K_RESET}"

testuj block_app      "Tryb BLOCK (SO_TEST_BLOCK=1)"                                1 "$POWT" t_block_app
testuj seria_ka       "Seria 64 wiadomości keep alive w jednym zapisie"             1 "$POWT" t_seria_ka
testuj sygnal_kill    "Zakończenie aplikacji sygnałem SIGKILL (9)"                  1 "$POWT" t_sygnal_kill
testuj sygnal_term    "Zakończenie aplikacji sygnałem SIGTERM (15)"                 1 "$POWT" t_sygnal_term
testuj exit_kody      "Kody wyjścia aplikacji (0, 1, 42, 255)"                      1 "$POWT" t_exit_kody
testuj live_stdout    "Natychmiastowe wypisywanie na stdout (brak buforowania)"     1 "$POWT" t_stdout_na_biezaco
testuj sigusr2_seria  "Wielokrotny SIGUSR2 (4 sygnały w trakcie działania)"         1 "$POWT" t_sigusr2_seria
testuj sigusr2_ka     "SIGUSR2 po serii 64 keep alive (|S|64|)"                     1 "$POWT" t_sigusr2_z_seria_ka
testuj deskryptory    "Kontrola deskryptorów (/proc), środowiska, SIGUSR2 i smoka"  1 "$POWT" t_deskryptory
testuj brak_busy      "Brak aktywnego czekania (wchan, CPU, przełączenia)"          1 "$POWT" t_brak_aktywnego_czekania
testuj przeplatanie   "Przeplatanie wszystkich testów + seria SIGUSR2"              1 "$POWT" t_przeplatanie_app
testuj zwolnienie     "Zwolnienie /dev/smok po SIGKILL i kolejne uruchomienie"      1 "$POWT" t_zwolnienie_smoka
testuj raw_granice    "RAW: granice 1/1024/1025/2048 i powtarzalność restart"       1 "$POWT" t_raw_granice
testuj block_granice  "BLOCK: N=1/2/3/1024, zmiana kodonu i powrót do RAW"          1 "$POWT" t_block_granice
testuj bledne_cmd     "Błędne/niepoprawne polecenia -> stderr i dalsze działanie"   1 "$POWT" t_bledne_polecenia
testuj ramkowanie     "IPC: pofragmentowane i sklejone polecenia + keep alive"      1 "$POWT" t_ramkowanie_ipc
testuj wyscig_ka      "Wyścig przy wyjściu: opróżnienie potoku keep alive"          1 "$POWT" t_wyscig_koniec_ka
testuj eintr_io       "Odporność na EINTR podczas intensywnych read/block"          1 "$POWT" t_eintr_obciazenie
testuj x_ziovb        "Obecność wymaganej zmiennej x_ziovb w kodzie źródłowym"      1 1       t_zmienna_x_ziovb

if (( ZMIEN_SEED )); then
  testuj losowy_seed  "Przeładowanie sterownika z losowym seedem"                   1 1       t_losowy_seed
fi

podsumowanie
