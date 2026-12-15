/*
 * Dodatkowe testy jednostkowe API biblioteki ext2fs.h (niepodlegające ocenie).
 * Kompilowane i uruchamiane automatycznie przez moje_testy/run_extra_tests.py
 * z tymi samymi flagami co Makefile (-Wall -Wextra -Werror -fsanitize=address).
 */

#include <errno.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "ext2fs.h"

static int tests_run = 0;
static int tests_failed = 0;

#define CHECK(cond, fmt, ...)                                                  \
  do {                                                                         \
    tests_run++;                                                               \
    if (!(cond)) {                                                             \
      tests_failed++;                                                          \
      fprintf(stderr, "  [FAIL] %s:%d: " fmt "\n", __FILE__, __LINE__,         \
              ##__VA_ARGS__);                                                  \
    }                                                                          \
  } while (0)

static const char *get_arg(int argc, char **argv, const char *key) {
  size_t klen = strlen(key);
  for (int i = 3; i < argc; i++) {
    if (strncmp(argv[i], key, klen) == 0 && argv[i][klen] == '=')
      return argv[i] + klen + 1;
  }
  fprintf(stderr, "Brak argumentu '%s=' dla unit_tests\n", key);
  exit(2);
}

static uint32_t get_u32(int argc, char **argv, const char *key) {
  return (uint32_t)strtoul(get_arg(argc, argv, key), NULL, 10);
}

static uint64_t get_u64(int argc, char **argv, const char *key) {
  return (uint64_t)strtoull(get_arg(argc, argv, key), NULL, 10);
}

static uint8_t block_pattern_byte(uint32_t tag, uint32_t blkidx, size_t off) {
  return (uint8_t)((tag * 73u + blkidx * 37u + (uint32_t)off * 13u + 7u) &
                   0xFFu);
}

static void fill_pattern(uint8_t *buf, uint32_t tag, uint32_t blkidx) {
  for (size_t i = 0; i < BLKSIZE; i++)
    buf[i] = block_pattern_byte(tag, blkidx, i);
}

/* ------------------------------------------------------------------------- */
/* Suite 1: posrednie (bloki 1x/2x/3x pośrednie, dziury, granice, LRU)       */
/* ------------------------------------------------------------------------- */
static void test_posrednie(int argc, char **argv) {
  uint32_t free_ino = get_u32(argc, argv, "free_ino");
  uint32_t ino_empty = get_u32(argc, argv, "ino_empty");
  uint32_t ino_exact1k = get_u32(argc, argv, "ino_exact1k");
  uint32_t blk_exact1k = get_u32(argc, argv, "blk_exact1k");
  uint32_t ino_triple = get_u32(argc, argv, "ino_triple");
  uint32_t blk_d0 = get_u32(argc, argv, "blk_d0");
  uint32_t blk_d11 = get_u32(argc, argv, "blk_d11");
  uint32_t blk_i1_first = get_u32(argc, argv, "blk_i1_first");
  uint32_t blk_i1_last = get_u32(argc, argv, "blk_i1_last");
  uint32_t blk_i2_first = get_u32(argc, argv, "blk_i2_first");
  uint32_t blk_i2_last = get_u32(argc, argv, "blk_i2_last");
  uint32_t blk_i3_first = get_u32(argc, argv, "blk_i3_first");
  uint32_t blk_i3_deep = get_u32(argc, argv, "blk_i3_deep");
  uint32_t idx_i3_deep = get_u32(argc, argv, "idx_i3_deep");
  uint32_t ino_allholes = get_u32(argc, argv, "ino_allholes");
  uint32_t ino_lru = get_u32(argc, argv, "ino_lru");
  uint32_t lru_nblks = get_u32(argc, argv, "lru_nblks");

  /* ino == 0 -> brak translacji */
  CHECK(ext2_blkaddr_read(0, 0) == 0, "ino=0 idx=0");
  CHECK(ext2_blkaddr_read(0, 1) == 1, "ino=0 idx=1");
  CHECK(ext2_blkaddr_read(0, 42) == 42, "ino=0 idx=42");

  /* Nieistniejące / wolne i-węzły */
  CHECK(ext2_blkaddr_read(free_ino, 0) == -1, "wolny ino=%u powinien dac -1",
        free_ino);
  CHECK(ext2_blkaddr_read(999999, 0) == -1, "ino poza zakresem powinno dac -1");

  /* Pusty plik (size == 0) */
  uint8_t buf[4096];
  CHECK(ext2_blkaddr_read(ino_empty, 0) == -1, "pusty plik blkidx=0 -> -1");
  CHECK(ext2_read(ino_empty, buf, 0, 0) == 0, "pusty plik len=0 -> 0");
  CHECK(ext2_read(ino_empty, buf, 0, 1) == EINVAL,
        "pusty plik len=1 -> EINVAL");

  /* Plik równo 1024 B (granica bloku) */
  CHECK(ext2_blkaddr_read(ino_exact1k, 0) == (long)blk_exact1k,
        "exact1k blk 0");
  CHECK(ext2_blkaddr_read(ino_exact1k, 1) == -1,
        "exact1k blk 1 za koncem -> -1");
  CHECK(ext2_read(ino_exact1k, buf, 0, 1024) == 0, "exact1k read 1024");
  CHECK(ext2_read(ino_exact1k, buf, 1024, 1) == EINVAL,
        "exact1k read za koncem -> EINVAL");
  CHECK(ext2_read(ino_exact1k, buf, 500, 525) == EINVAL,
        "exact1k read przechodzacy na blok 1 -> EINVAL");

  /* Plik z blokami bezpośrednimi, 1x, 2x, 3x pośrednimi i dziurami */
  CHECK(ext2_blkaddr_read(ino_triple, 0) == (long)blk_d0, "triple d[0]");
  CHECK(ext2_blkaddr_read(ino_triple, 1) == 0, "triple dziura d[1]");
  CHECK(ext2_blkaddr_read(ino_triple, 11) == (long)blk_d11, "triple d[11]");

  CHECK(ext2_blkaddr_read(ino_triple, 12) == (long)blk_i1_first,
        "triple 1x pierwszy (12)");
  CHECK(ext2_blkaddr_read(ino_triple, 13) == 0, "triple 1x dziura liscia (13)");
  CHECK(ext2_blkaddr_read(ino_triple, 267) == (long)blk_i1_last,
        "triple 1x ostatni (267)");

  CHECK(ext2_blkaddr_read(ino_triple, 268) == (long)blk_i2_first,
        "triple 2x pierwszy (268)");
  CHECK(ext2_blkaddr_read(ino_triple, 269) == 0,
        "triple 2x dziura liscia (269)");
  CHECK(ext2_blkaddr_read(ino_triple, 268 + 256) == 0,
        "triple 2x dziura galezi L1 (524)");
  CHECK(ext2_blkaddr_read(ino_triple, 65803) == (long)blk_i2_last,
        "triple 2x ostatni (65803)");

  CHECK(ext2_blkaddr_read(ino_triple, 65804) == (long)blk_i3_first,
        "triple 3x pierwszy (65804)");
  CHECK(ext2_blkaddr_read(ino_triple, 65805) == 0,
        "triple 3x dziura liscia (65805)");
  CHECK(ext2_blkaddr_read(ino_triple, 65804 + 256) == 0,
        "triple 3x dziura galezi L2 (66060)");
  CHECK(ext2_blkaddr_read(ino_triple, 65804 + 1 * 65536) == 0,
        "triple 3x dziura galezi L3 (i1=1)");
  CHECK(ext2_blkaddr_read(ino_triple, idx_i3_deep) == (long)blk_i3_deep,
        "triple 3x asymetryczny (i1=2, i2=3, i3=5) idx=%u: got %ld exp %u",
        idx_i3_deep, ext2_blkaddr_read(ino_triple, idx_i3_deep), blk_i3_deep);
  CHECK(ext2_blkaddr_read(ino_triple, idx_i3_deep + 1) == -1,
        "triple za EOF -> -1");

  /* Niewyrównane odczyty przez granice poziomów pośredniości */
  struct {
    const char *label;
    uint32_t left_idx;
    uint32_t right_idx;
    size_t pre;
    size_t post;
  } crosses[] = {
      {"direct -> 1x", 11, 12, 17, 47},
      {"1x -> 2x", 267, 268, 19, 45},
      {"2x -> 3x", 65803, 65804, 23, 41},
  };
  for (size_t c = 0; c < sizeof(crosses) / sizeof(crosses[0]); c++) {
    uint8_t exp_left[BLKSIZE], exp_right[BLKSIZE];
    fill_pattern(exp_left, 1, crosses[c].left_idx);
    fill_pattern(exp_right, 1, crosses[c].right_idx);
    size_t total = crosses[c].pre + crosses[c].post;
    size_t pos = (size_t)(crosses[c].left_idx + 1) * BLKSIZE - crosses[c].pre;
    memset(buf, 0xAA, total);
    int err = ext2_read(ino_triple, buf, pos, total);
    CHECK(err == 0, "cross %s err=%d", crosses[c].label, err);
    CHECK(memcmp(buf, exp_left + BLKSIZE - crosses[c].pre, crosses[c].pre) == 0,
          "cross %s lewa polowa", crosses[c].label);
    CHECK(memcmp(buf + crosses[c].pre, exp_right, crosses[c].post) == 0,
          "cross %s prawa polowa", crosses[c].label);
  }

  /* Odczyt z dziury przed idx_i3_deep w głąb bloku idx_i3_deep */
  {
    uint8_t exp_deep[BLKSIZE];
    fill_pattern(exp_deep, 1, idx_i3_deep);
    uint8_t zeros[32];
    memset(zeros, 0, sizeof(zeros));
    memset(buf, 0xEE, 96);
    size_t pos = (size_t)idx_i3_deep * BLKSIZE - 32;
    int err = ext2_read(ino_triple, buf, pos, 96);
    CHECK(err == 0, "odczyt dziura -> 3x deep err=%d", err);
    CHECK(memcmp(buf, zeros, 32) == 0, "dziura przed 3x deep ma byc zerami");
    CHECK(memcmp(buf + 32, exp_deep, 64) == 0,
          "dane 3x deep (i1=2, i2=3, i3=5) niezgodne");
  }

  /* Plik złożony wyłącznie z dziur (i_blocks[0..14] == 0, w tym 1x/2x/3x == 0) */
  CHECK(ext2_blkaddr_read(ino_allholes, 0) == 0, "allholes d[0] == 0");
  CHECK(ext2_blkaddr_read(ino_allholes, 12) == 0, "allholes 1x == 0");
  CHECK(ext2_blkaddr_read(ino_allholes, 268) == 0, "allholes 2x == 0");
  CHECK(ext2_blkaddr_read(ino_allholes, 65804) == 0, "allholes 3x == 0");
  CHECK(ext2_blkaddr_read(ino_allholes, 69999) == 0, "allholes ostatni == 0");
  CHECK(ext2_blkaddr_read(ino_allholes, 70000) == -1, "allholes za EOF == -1");
  {
    uint8_t expected_zeros[500];
    memset(expected_zeros, 0, sizeof(expected_zeros));
    memset(buf, 0xFF, 500);
    int err = ext2_read(ino_allholes, buf, (size_t)65804 * BLKSIZE - 100, 500);
    CHECK(err == 0, "allholes read przez granice 2x/3x err=%d", err);
    CHECK(memcmp(buf, expected_zeros, 500) == 0,
          "allholes musi wyzerowac bufor");
  }

  /* Stress test cache bloków i LRU (> NBLOCKS=64 unikalnych bloków) */
  uint8_t exp_blk[BLKSIZE];
  for (uint32_t b = 0; b < lru_nblks; b++) {
    fill_pattern(exp_blk, 2, b);
    memset(buf, 0xCC, BLKSIZE);
    int err = ext2_read(ino_lru, buf, (size_t)b * BLKSIZE, BLKSIZE);
    CHECK(err == 0 && memcmp(buf, exp_blk, BLKSIZE) == 0,
          "LRU w przod blok %u", b);
  }
  for (uint32_t b = lru_nblks; b > 0; b--) {
    uint32_t idx = b - 1;
    fill_pattern(exp_blk, 2, idx);
    memset(buf, 0xCC, BLKSIZE);
    int err = ext2_read(ino_lru, buf, (size_t)idx * BLKSIZE, BLKSIZE);
    CHECK(err == 0 && memcmp(buf, exp_blk, BLKSIZE) == 0,
          "LRU wstecz blok %u", idx);
  }
  /* Losowa kolejność + powtórne trafienia w cache (b_refcnt == 0 -> LRU hit) */
  for (uint32_t step = 0; step < lru_nblks * 2; step++) {
    uint32_t idx = (step * 29u) % lru_nblks;
    fill_pattern(exp_blk, 2, idx);
    memset(buf, 0xCC, BLKSIZE);
    int err = ext2_read(ino_lru, buf, (size_t)idx * BLKSIZE, BLKSIZE);
    CHECK(err == 0 && memcmp(buf, exp_blk, BLKSIZE) == 0,
          "LRU pseudolosowo step=%u idx=%u", step, idx);
  }
  /* Wieloblokowy niewyrównany odczyt w pliku LRU */
  {
    size_t pos = 17 * BLKSIZE + 333;
    size_t len = 3333;
    uint8_t *got = malloc(len);
    CHECK(got != NULL, "malloc");
    int err = ext2_read(ino_lru, got, pos, len);
    CHECK(err == 0, "LRU wieloblokowy read err=%d", err);
    bool match = true;
    for (size_t i = 0; i < len; i++) {
      uint32_t bi = (uint32_t)((pos + i) / BLKSIZE);
      size_t bo = (pos + i) % BLKSIZE;
      if (got[i] != block_pattern_byte(2, bi, bo)) {
        match = false;
        break;
      }
    }
    CHECK(match, "LRU wieloblokowy read dane niezgodne");
    free(got);
  }
}

/* ------------------------------------------------------------------------- */
/* Suite 2: dowiazania (ASan exact-size bufor bez +1, długości 0..1500)      */
/* ------------------------------------------------------------------------- */
static void check_symlink_exact(uint32_t ino, size_t len) {
  char *expected = malloc(len ? len : 1);
  for (size_t i = 0; i < len; i++)
    expected[i] = (char)('a' + (i % 26));

  /* 1. Bufor DOKŁADNEGO rozmiaru len (bez +1!) – ASan wykryje zapis buf[len] */
  char *exact = malloc(len ? len : 1);
  if (len > 0)
    memset(exact, 0x5A, len);
  int err = ext2_readlink(ino, exact, len);
  CHECK(err == 0, "readlink ino=%u len=%zu exact buflen -> err=%d", ino, len,
        err);
  if (len > 0)
    CHECK(memcmp(exact, expected, len) == 0,
          "readlink ino=%u len=%zu tresc niezgodna", ino, len);
  free(exact);

  /* 2. Bufor za mały (len - 1) musi dać EINVAL */
  if (len > 0) {
    char *small = malloc(len - 1 ? len - 1 : 1);
    err = ext2_readlink(ino, small, len - 1);
    CHECK(err == EINVAL,
          "readlink ino=%u len=%zu buflen=%zu -> oczekiwano EINVAL, got %d",
          ino, len, len - 1, err);
    free(small);
  }

  /* 3. Bufor z zapasem: bajty od indeksu len nie powinny zostać nadpisane */
  size_t big_sz = len + 16;
  char *big = malloc(big_sz);
  memset(big, 0x5A, big_sz);
  err = ext2_readlink(ino, big, big_sz);
  CHECK(err == 0, "readlink ino=%u len=%zu big buflen -> err=%d", ino, len,
        err);
  if (len > 0)
    CHECK(memcmp(big, expected, len) == 0,
          "readlink ino=%u len=%zu big tresc niezgodna", ino, len);
  bool untouched = true;
  for (size_t i = len; i < big_sz; i++) {
    if (big[i] != 0x5A) {
      untouched = false;
      break;
    }
  }
  CHECK(untouched,
        "readlink ino=%u len=%zu nadpisal bajt za dlugoscia (np. dopisal '\\0'!)",
        ino, len);
  free(big);
  free(expected);
}

static void test_dowiazania(int argc, char **argv) {
  static const size_t lens[] = {0, 1, 13, 58, 59, 60, 61, 255, 1024, 1500};
  for (size_t i = 0; i < sizeof(lens) / sizeof(lens[0]); i++) {
    char key[32];
    snprintf(key, sizeof(key), "ino_l%zu", lens[i]);
    uint32_t ino = get_u32(argc, argv, key);
    check_symlink_exact(ino, lens[i]);
  }

  uint32_t ino_reg = get_u32(argc, argv, "ino_reg");
  uint32_t ino_fifo = get_u32(argc, argv, "ino_fifo");
  uint32_t free_ino = get_u32(argc, argv, "free_ino");
  uint32_t inode_count = get_u32(argc, argv, "inode_count");

  char buf[64];
  CHECK(ext2_readlink(ino_reg, buf, sizeof(buf)) == EINVAL,
        "readlink na pliku zwyklym -> EINVAL");
  CHECK(ext2_readlink(EXT2_ROOTINO, buf, sizeof(buf)) == EINVAL,
        "readlink na katalogu -> EINVAL");
  CHECK(ext2_readlink(ino_fifo, buf, sizeof(buf)) == EINVAL,
        "readlink na FIFO -> EINVAL");
  CHECK(ext2_readlink(0, buf, sizeof(buf)) == ENOENT,
        "readlink ino=0 -> ENOENT");
  CHECK(ext2_readlink(free_ino, buf, sizeof(buf)) == ENOENT,
        "readlink wolny ino -> ENOENT");
  CHECK(ext2_readlink(inode_count + 1, buf, sizeof(buf)) == ENOENT,
        "readlink ino>inode_count -> ENOENT");
}

/* ------------------------------------------------------------------------- */
/* Suite 3: katalogi (lookup NULL, prefiksy, 255B, HTree, indirect dir)      */
/* ------------------------------------------------------------------------- */
static void test_katalogi(int argc, char **argv) {
  uint32_t ino_empty_dir = get_u32(argc, argv, "ino_empty_dir");
  uint32_t ino_prefix_dir = get_u32(argc, argv, "ino_prefix_dir");
  uint32_t ino_a = get_u32(argc, argv, "ino_a");
  uint32_t ino_aa = get_u32(argc, argv, "ino_aa");
  uint32_t ino_aaa = get_u32(argc, argv, "ino_aaa");
  uint32_t ino_plik = get_u32(argc, argv, "ino_plik");
  uint32_t ino_plik20 = get_u32(argc, argv, "ino_plik20");
  uint32_t ino_longname_dir = get_u32(argc, argv, "ino_longname_dir");
  uint32_t ino_longname = get_u32(argc, argv, "ino_longname");
  uint32_t ino_htree_dir = get_u32(argc, argv, "ino_htree_dir");
  uint32_t ino_htree_leaf = get_u32(argc, argv, "ino_htree_leaf");
  uint32_t ino_big_dir = get_u32(argc, argv, "ino_big_dir");
  uint32_t ino_big_last = get_u32(argc, argv, "ino_big_last");
  uint32_t big_dir_count = get_u32(argc, argv, "big_dir_count");
  uint32_t ino_lnk = get_u32(argc, argv, "ino_lnk");
  uint32_t free_ino = get_u32(argc, argv, "free_ino");

  uint32_t out_ino = 0;
  uint8_t out_type = 0;

  /* Błędne argumenty lookup */
  CHECK(ext2_lookup(EXT2_ROOTINO, NULL, &out_ino, &out_type) == EINVAL,
        "lookup name=NULL -> EINVAL");
  CHECK(ext2_lookup(EXT2_ROOTINO, "", &out_ino, &out_type) == EINVAL,
        "lookup name=\"\" -> EINVAL");
  CHECK(ext2_lookup(ino_a, "x", &out_ino, &out_type) == ENOTDIR,
        "lookup w pliku zwyklym -> ENOTDIR");
  CHECK(ext2_lookup(ino_lnk, "x", &out_ino, &out_type) == ENOTDIR,
        "lookup w symlinku -> ENOTDIR");
  CHECK(ext2_lookup(free_ino, "x", &out_ino, &out_type) == ENOENT,
        "lookup w wolnym ino -> ENOENT");
  CHECK(ext2_lookup(0, "x", &out_ino, &out_type) == ENOENT,
        "lookup w ino=0 -> ENOENT");

  /* Opcjonalne wskaźniki NULL w ext2_lookup */
  CHECK(ext2_lookup(ino_prefix_dir, "plik", NULL, NULL) == 0,
        "lookup ino_p=NULL, type_p=NULL");
  out_ino = 0;
  CHECK(ext2_lookup(ino_prefix_dir, "plik", &out_ino, NULL) == 0 &&
            out_ino == ino_plik,
        "lookup type_p=NULL");
  out_type = 0;
  CHECK(ext2_lookup(ino_prefix_dir, "plik", NULL, &out_type) == 0 &&
            out_type == EXT2_FT_REG,
        "lookup ino_p=NULL");

  /* Kolizje prefiksów (wykrywa błędne użycie strncmp zamiast strcmp) */
  CHECK(ext2_lookup(ino_prefix_dir, "a", &out_ino, &out_type) == 0 &&
            out_ino == ino_a,
        "lookup 'a'");
  CHECK(ext2_lookup(ino_prefix_dir, "aa", &out_ino, &out_type) == 0 &&
            out_ino == ino_aa,
        "lookup 'aa'");
  CHECK(ext2_lookup(ino_prefix_dir, "aaa", &out_ino, &out_type) == 0 &&
            out_ino == ino_aaa,
        "lookup 'aaa'");
  CHECK(ext2_lookup(ino_prefix_dir, "plik20", &out_ino, &out_type) == 0 &&
            out_ino == ino_plik20,
        "lookup 'plik20'");
  CHECK(ext2_lookup(ino_prefix_dir, "plik2", &out_ino, &out_type) == ENOENT,
        "lookup prefiksu 'plik2' -> ENOENT");
  CHECK(ext2_lookup(ino_prefix_dir, "aaaa", &out_ino, &out_type) == ENOENT,
        "lookup 'aaaa' -> ENOENT");

  /* Pusty katalog (tylko . i ..) */
  {
    ext2_dirent_t de;
    uint32_t off = 0;
    int cnt = 0;
    while (ext2_readdir(ino_empty_dir, &off, &de))
      cnt++;
    CHECK(cnt == 2, "pusty katalog powinien miec 2 wpisy (. i ..), ma %d", cnt);
  }

  /* Nazwa 255-znakowa (EXT2_MAXNAMLEN) */
  {
    char longname[EXT2_MAXNAMLEN + 1];
    memset(longname, 'z', EXT2_MAXNAMLEN);
    longname[0] = 'L';
    longname[EXT2_MAXNAMLEN - 1] = 'E';
    longname[EXT2_MAXNAMLEN] = '\0';

    out_ino = 0;
    out_type = 0;
    CHECK(ext2_lookup(ino_longname_dir, longname, &out_ino, &out_type) == 0 &&
              out_ino == ino_longname && out_type == EXT2_FT_REG,
          "lookup nazwy 255 B");

    ext2_dirent_t de;
    uint32_t off = 0;
    bool found = false;
    while (ext2_readdir(ino_longname_dir, &off, &de)) {
      if (de.de_ino == ino_longname) {
        found = true;
        CHECK(de.de_namelen == 255, "255B namelen=%u", de.de_namelen);
        CHECK(de.de_name[255] == '\0', "255B brak NUL na koncu");
        CHECK(strcmp(de.de_name, longname) == 0, "255B tresc nazwy");
      }
    }
    CHECK(found, "readdir nie zwrocil wpisu 255 B");
  }

  /* Katalog w stylu HTree / dir_index (pominięcie bloku de_ino=0, reclen=1024) */
  out_ino = 0;
  CHECK(ext2_lookup(ino_htree_dir, "po_indeksie.txt", &out_ino, &out_type) ==
                0 &&
            out_ino == ino_htree_leaf,
        "lookup w katalogu HTree po bloku indeksu");

  /* Duży katalog (>12 bloków -> 1x pośredni) + usunięte wpisy */
  {
    ext2_dirent_t de;
    uint32_t off = 0;
    uint32_t cnt = 0;
    while (ext2_readdir(ino_big_dir, &off, &de))
      cnt++;
    CHECK(cnt == big_dir_count,
          "duzy katalog indirect: oczekiwano %u wpisow, got %u", big_dir_count,
          cnt);
    out_ino = 0;
    CHECK(ext2_lookup(ino_big_dir, "ostatni_w_posrednim.txt", &out_ino,
                      &out_type) == 0 &&
              out_ino == ino_big_last,
          "lookup ostatniego pliku w posrednim bloku katalogu");
    CHECK(ext2_lookup(ino_big_dir, "usuniety_srodek.txt", &out_ino,
                      &out_type) == ENOENT,
          "lookup skasowanego wpisu -> ENOENT");
  }

  /* readdir na wolnym i-węźle -> 0 */
  {
    ext2_dirent_t de;
    uint32_t off = 0;
    CHECK(ext2_readdir(free_ino, &off, &de) == 0,
          "readdir na wolnym ino -> 0");
  }
}

/* ------------------------------------------------------------------------- */
/* Suite 4: wiele_grup (40 grup, GDT > 1 blok, niepełna ostatnia grupa)      */
/* ------------------------------------------------------------------------- */
static void test_wiele_grup(int argc, char **argv) {
  uint32_t block_count = get_u32(argc, argv, "block_count");
  uint32_t inode_count = get_u32(argc, argv, "inode_count");
  uint32_t bpg = get_u32(argc, argv, "bpg");
  uint32_t ipg = get_u32(argc, argv, "ipg");
  uint32_t blk_g33_used = get_u32(argc, argv, "blk_g33_used");
  uint32_t blk_g33_free = get_u32(argc, argv, "blk_g33_free");
  uint32_t blk_last_used = get_u32(argc, argv, "blk_last_used");
  uint32_t blk_last_free = get_u32(argc, argv, "blk_last_free");
  uint32_t ino_g33_used = get_u32(argc, argv, "ino_g33_used");
  uint32_t ino_g33_free = get_u32(argc, argv, "ino_g33_free");
  uint32_t ino_last_used = get_u32(argc, argv, "ino_last_used");
  uint32_t ino_last_free = get_u32(argc, argv, "ino_last_free");
  uint32_t ino_high_ids = get_u32(argc, argv, "ino_high_ids");
  uint32_t exp_uid = get_u32(argc, argv, "exp_uid");
  uint32_t exp_gid = get_u32(argc, argv, "exp_gid");

  /* Granice ext2_block_used */
  CHECK(ext2_block_used(0) == EINVAL, "blk 0 -> EINVAL");
  CHECK(ext2_block_used(1) == 1, "blk 1 (superblok) -> 1");
  CHECK(ext2_block_used(bpg) == 0 || ext2_block_used(bpg) == 1,
        "granica grupy 0/1 (bpg)");
  CHECK(ext2_block_used(bpg + 1) == 1,
        "pierwszy blok grupy 1 (metadane) -> 1");
  CHECK(ext2_block_used(blk_g33_used) == 1, "grupa 33 (2. blok GDT) used");
  CHECK(ext2_block_used(blk_g33_free) == 0, "grupa 33 (2. blok GDT) free");
  CHECK(ext2_block_used(blk_last_used) == 1,
        "ostatni blok niepelnej grupy (%u) used", blk_last_used);
  CHECK(ext2_block_used(blk_last_free) == 0,
        "wolny blok w niepelnej ostatniej grupie (%u) free", blk_last_free);
  CHECK(ext2_block_used(block_count) == EINVAL,
        "blk == block_count (%u) -> EINVAL", block_count);
  CHECK(ext2_block_used(block_count + 500) == EINVAL,
        "blk > block_count -> EINVAL");
  CHECK(ext2_block_used(UINT32_MAX) == EINVAL, "blk == UINT32_MAX -> EINVAL");

  /* Granice ext2_inode_used */
  CHECK(ext2_inode_used(0) == EINVAL, "ino 0 -> EINVAL");
  CHECK(ext2_inode_used(1) == 1, "ino 1 -> 1");
  CHECK(ext2_inode_used(EXT2_ROOTINO) == 1, "ino 2 (root) -> 1");
  CHECK(ext2_inode_used(ipg) == 0 || ext2_inode_used(ipg) == 1,
        "granica ipg (%u)", ipg);
  CHECK(ext2_inode_used(ipg + 1) == 0 || ext2_inode_used(ipg + 1) == 1,
        "granica ipg+1 (%u)", ipg + 1);
  CHECK(ext2_inode_used(ino_g33_used) == 1, "ino w grupie 33 used");
  CHECK(ext2_inode_used(ino_g33_free) == 0, "ino w grupie 33 free");
  CHECK(ext2_inode_used(ino_last_used) == 1,
        "ostatni mozliwy ino (%u == inode_count) used", ino_last_used);
  CHECK(ext2_inode_used(ino_last_free) == 0, "wolny ino w ostatniej grupie");
  CHECK(ext2_inode_used(inode_count + 1) == EINVAL,
        "ino == inode_count+1 -> EINVAL");
  CHECK(ext2_inode_used(UINT32_MAX) == EINVAL, "ino == UINT32_MAX -> EINVAL");

  /* ext2_stat z zatrutym struct stat (0xAA) + uid_high/gid_high > 65535 */
  struct stat st;
  memset(&st, 0xAA, sizeof(st));
  int err = ext2_stat(ino_high_ids, &st);
  CHECK(err == 0, "stat ino_high_ids err=%d", err);
  CHECK(st.st_ino == ino_high_ids, "st_ino");
  CHECK(st.st_uid == exp_uid, "st_uid got %u exp %u (uid_high!)",
        (unsigned)st.st_uid, exp_uid);
  CHECK(st.st_gid == exp_gid, "st_gid got %u exp %u (gid_high!)",
        (unsigned)st.st_gid, exp_gid);
  CHECK(st.st_blksize == (blksize_t)BLKSIZE, "st_blksize=%ld",
        (long)st.st_blksize);
  CHECK(S_ISREG(st.st_mode), "st_mode S_ISREG");

  CHECK(ext2_stat(ino_last_free, &st) == ENOENT, "stat wolny ino -> ENOENT");
  CHECK(ext2_stat(0, &st) == ENOENT, "stat ino=0 -> ENOENT");
}

/* ------------------------------------------------------------------------- */
/* Suite 5: duzy_64bit (i_size_high > 4 GB w pliku, ignorowane w katalogu)   */
/* ------------------------------------------------------------------------- */
static void test_duzy_64bit(int argc, char **argv) {
  uint32_t ino_big64 = get_u32(argc, argv, "ino_big64");
  uint64_t exp_size64 = get_u64(argc, argv, "exp_size64");
  uint32_t idx_over4g = get_u32(argc, argv, "idx_over4g");
  uint32_t blk_over4g = get_u32(argc, argv, "blk_over4g");
  uint32_t ino_dir_acl = get_u32(argc, argv, "ino_dir_acl");

  struct stat st;
  memset(&st, 0, sizeof(st));
  CHECK(ext2_stat(ino_big64, &st) == 0, "stat 64-bit pliku");
  CHECK((uint64_t)st.st_size == exp_size64,
        "st_size 64-bit: got %" PRIu64 ", exp %" PRIu64, (uint64_t)st.st_size,
        exp_size64);

  CHECK(ext2_blkaddr_read(ino_big64, idx_over4g - 1) == 0,
        "dziura tuz przed 4 GB -> 0");
  CHECK(ext2_blkaddr_read(ino_big64, idx_over4g) == (long)blk_over4g,
        "blok powyzej 4 GB (idx=%u): got %ld exp %u", idx_over4g,
        ext2_blkaddr_read(ino_big64, idx_over4g), blk_over4g);
  CHECK(ext2_blkaddr_read(ino_big64, idx_over4g + 1) == -1,
        "blok za koncem 64-bit pliku -> -1");

  /* Odczyt z 64-bitowego offsetu przekraczającego 4 GiB */
  uint8_t buf[64];
  uint8_t exp_blk[BLKSIZE];
  uint8_t zeros[16];
  memset(zeros, 0, sizeof(zeros));
  fill_pattern(exp_blk, 5, idx_over4g);
  memset(buf, 0xCC, sizeof(buf));
  size_t pos = (size_t)idx_over4g * BLKSIZE - 16;
  int err = ext2_read(ino_big64, buf, pos, sizeof(buf));
  CHECK(err == 0, "64-bit ext2_read powyzej 4 GiB err=%d", err);
  CHECK(memcmp(buf, zeros, 16) == 0, "64-bit read: 16 bajtow z dziury");
  CHECK(memcmp(buf + 16, exp_blk, 48) == 0,
        "64-bit read: 48 bajtow z bloku > 4 GiB");

  /* Katalog z niezerowym i_size_high (i_dir_acl) – musi ignorować high 32 bity */
  memset(&st, 0, sizeof(st));
  CHECK(ext2_stat(ino_dir_acl, &st) == 0, "stat katalogu z i_dir_acl");
  CHECK(st.st_size == (off_t)BLKSIZE,
        "katalog z niezerowym i_size_high powinien miec st_size=1024, got %ld",
        (long)st.st_size);
  CHECK(ext2_blkaddr_read(ino_dir_acl, 1) == -1,
        "katalog z niezerowym i_size_high: blkidx=1 musi byc -1");
}

/* ------------------------------------------------------------------------- */
/* Suite 6: reclen_zero (ochrona przed nieskończoną pętlą w ext2_readdir)    */
/* ------------------------------------------------------------------------- */
static void test_reclen_zero(int argc, char **argv) {
  uint32_t ino_broken = get_u32(argc, argv, "ino_broken");
  ext2_dirent_t de;
  uint32_t off = 0;
  int seen = 0;
  bool saw_ok = false;
  while (ext2_readdir(ino_broken, &off, &de)) {
    seen++;
    if (strcmp(de.de_name, "ok.txt") == 0)
      saw_ok = true;
    if (seen > 20)
      break;
  }
  CHECK(seen == 3 && saw_ok,
        "reclen=0 powinno zakonczyc readdir po 3 wpisach (., .., ok.txt), seen=%d",
        seen);
}

int main(int argc, char **argv) {
  if (argc < 3) {
    fprintf(stderr, "Uzycie: %s <suite> <obraz.img> [key=val ...]\n", argv[0]);
    return 2;
  }
  const char *suite = argv[1];
  const char *image = argv[2];

  int err = ext2_mount(image);
  if (err != 0) {
    fprintf(stderr, "ext2_mount('%s') nie powiodlo sie: %s\n", image,
            strerror(err));
    return 1;
  }

  if (strcmp(suite, "posrednie") == 0) {
    test_posrednie(argc, argv);
  } else if (strcmp(suite, "dowiazania") == 0) {
    test_dowiazania(argc, argv);
  } else if (strcmp(suite, "katalogi") == 0) {
    test_katalogi(argc, argv);
  } else if (strcmp(suite, "wiele_grup") == 0) {
    test_wiele_grup(argc, argv);
  } else if (strcmp(suite, "duzy_64bit") == 0) {
    test_duzy_64bit(argc, argv);
  } else if (strcmp(suite, "reclen_zero") == 0) {
    test_reclen_zero(argc, argv);
  } else {
    fprintf(stderr, "Nieznany zestaw testow: %s\n", suite);
    return 2;
  }

  printf("unit_tests[%s]: %d/%d zaliczonych\n", suite,
         tests_run - tests_failed, tests_run);
  return tests_failed == 0 ? 0 : 1;
}
