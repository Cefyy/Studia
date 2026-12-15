#include <ctype.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include <readline/readline.h>
#include <readline/history.h>

#include "md5.h"
#include "ext2fs.h"

/* clang-format off */
static const char *ext2_ft_name[] = {
  [EXT2_FT_UNKNOWN] = "???",
  [EXT2_FT_REG] = "reg",
  [EXT2_FT_DIR] = "dir",
  [EXT2_FT_CHRDEV] = "cdev",
  [EXT2_FT_BLKDEV] = "bdev",
  [EXT2_FT_FIFO] = "fifo",
  [EXT2_FT_SOCK] = "sock",
  [EXT2_FT_SYMLINK] = "slnk",
};
/* clang-format on */

#define NFTNAMES (sizeof(ext2_ft_name) / sizeof(ext2_ft_name[0]))

typedef int (*func_t)(char *arg);

typedef struct {
  const char *name;
  func_t func;
} command_t;

static uint32_t curdir = EXT2_ROOTINO;

/* Translates `path` into i-node number and file type. The path can be
 * absolute (starting with '/') or relative to the current directory and
 * consist of many components separated by '/'. Every component is looked up
 * with `ext2_lookup`, so looking up a name in a file that is not a directory
 * reports error returned by `ext2_lookup` (ENOTDIR). */
static int namei(const char *path, uint32_t *ino_p, uint8_t *type_p) {
  if (path == NULL || !strlen(path))
    return EINVAL;

  uint32_t ino = curdir;
  uint8_t type = EXT2_FT_DIR;

  if (*path == '/') {
    ino = EXT2_ROOTINO;
    path++;
  }

  char name[EXT2_MAXNAMLEN + 1];

  while (*path) {
    const char *next = strchr(path, '/');
    size_t len = next ? (size_t)(next - path) : strlen(path);

    /* Take care of multiple slashes in the path. */
    if (len == 0) {
      path++;
      continue;
    }

    if (len > EXT2_MAXNAMLEN)
      return ENAMETOOLONG;

    memcpy(name, path, len);
    name[len] = '\0';

    int error;
    if ((error = ext2_lookup(ino, name, &ino, &type)))
      return error;

    path += len;
  }

  if (ino_p)
    *ino_p = ino;
  if (type_p)
    *type_p = type;
  return 0;
}

/* Like `namei`, but also reads file metadata. */
static int namei_stat(const char *path, uint32_t *ino_p, struct stat *st) {
  int error;

  if ((error = namei(path, ino_p, NULL)))
    return error;

  memset(st, 0, sizeof(struct stat));
  return ext2_stat(*ino_p, st);
}

static int do_chdir(char *arg) {
  uint32_t ino;
  uint8_t type;
  int error;

  if ((error = namei(arg, &ino, &type)))
    return error;

  if (type != EXT2_FT_DIR)
    return ENOTDIR;

  curdir = ino;
  return 0;
}

static int do_list(char *arg) {
  uint32_t ino = curdir;
  int error;

  if (arg != NULL) {
    uint8_t type;

    if ((error = namei(arg, &ino, &type)))
      return error;

    if (type != EXT2_FT_DIR)
      return ENOTDIR;
  }

  ext2_dirent_t de;
  uint32_t off = 0;
  while (ext2_readdir(ino, &off, &de)) {
    const char *type = de.de_type < NFTNAMES ? ext2_ft_name[de.de_type] : "???";
    printf("%8d  %4s  '%.*s'\n", de.de_ino, type, de.de_namelen, de.de_name);
  }

  return 0;
}

static void hexdump(uint8_t *data, size_t offset, size_t size) {
  bool was_empty = false;
  bool is_empty;

  size = min(size, BLKSIZE);

  for (unsigned i = 0; i < size; i += 16, was_empty = is_empty) {
    is_empty = true;

    for (unsigned j = i; j < min(size, i + 16); j++) {
      if (data[j]) {
        is_empty = false;
        break;
      }
    }

    if (is_empty) {
      if (!was_empty)
        puts("*");
      continue;
    }

    printf("%08lx:", i + offset);
    for (unsigned j = i; j < i + 16; j++) {
      if (j % 8 == 0)
        putchar(' ');
      if (j < size)
        printf(" %02x", data[j]);
      else
        printf("   ");
    }
    printf(" |");
    for (unsigned j = i; j < min(size, i + 16); j++) {
      uint8_t c = data[j];
      putchar(isprint(c) ? c : '.');
    }
    printf("|\n");
  }
}

static int do_read(char *arg) {
  uint32_t ino;
  struct stat st;
  int error;

  if ((error = namei_stat(arg, &ino, &st)))
    return error;

  if (!S_ISREG(st.st_mode))
    return EINVAL;

  uint8_t data[BLKSIZE];
  size_t pos = 0;
  size_t len = st.st_size;
  while (len > 0) {
    size_t cnt = min(len, BLKSIZE);
    if ((error = ext2_read(ino, data, pos, cnt)))
      return error;
    hexdump(data, pos, cnt);
    len -= cnt;
    pos += cnt;
  }

  return 0;
}

/* Calculate MD5 sum of a regular file or a directory. Optional arguments
 * select a fragment of the file: `md5 FILE [POS [LEN]]`. The fragment is read
 * with a single call to `ext2_read`. */
static int do_md5(char *arg) {
  char *path = strsep(&arg, " ");
  uint32_t ino;
  struct stat st;
  int error;

  if ((error = namei_stat(path, &ino, &st)))
    return error;

  if (!S_ISREG(st.st_mode) && !S_ISDIR(st.st_mode))
    return EINVAL;

  size_t size = st.st_size;
  size_t pos = 0, len;
  char *s;

  if ((s = strsep(&arg, " ")) && *s) {
    char *end;
    pos = strtoul(s, &end, 10);
    if (*end)
      return EINVAL;
  }

  len = pos < size ? size - pos : 0;

  if ((s = strsep(&arg, " ")) && *s) {
    char *end;
    len = strtoul(s, &end, 10);
    if (*end)
      return EINVAL;
  }

  uint8_t *data = malloc(len ? len : 1);
  if (data == NULL)
    return ENOMEM;

  if ((error = ext2_read(ino, data, pos, len))) {
    free(data);
    return error;
  }

  MD5_CTX ctx;
  char md5sum[MD5_DIGEST_STRING_LENGTH];
  MD5Init(&ctx);
  MD5Update(&ctx, data, len);
  MD5End(&ctx, md5sum);
  free(data);

  printf("%s\n", md5sum);
  return 0;
}

static int do_namei(char *arg) {
  uint32_t ino;
  int error;

  if ((error = namei(arg, &ino, NULL)))
    return error;

  printf("%d\n", ino);
  return 0;
}

static int do_stat(char *arg) {
  uint32_t ino;
  struct stat st;
  int error;

  if ((error = namei_stat(arg, &ino, &st)))
    return error;

  mode_t mode = st.st_mode;
  const char *type = "???";

  if (S_ISDIR(mode))
    type = "directory";
  else if (S_ISCHR(mode))
    type = "character device";
  else if (S_ISBLK(mode))
    type = "block device";
  else if (S_ISREG(mode))
    type = "regular file";
  else if (S_ISLNK(mode))
    type = "symbolic link";
  else if (S_ISFIFO(mode))
    type = "named pipe";
  else if (S_ISSOCK(mode))
    type = "socket";

  char modestr[10] = "rwxrwxrwx";
  char mtim[26]; /* 26 as in manual page */
  char atim[26];
  char ctim[26];

  for (int i = 0; i < 9; i++)
    if (!(st.st_mode & (1 << (8 - i))))
      modestr[i] = '-';

  ctime_r(&st.st_ctime, (char *)&ctim);
  ctime_r(&st.st_atime, (char *)&atim);
  ctime_r(&st.st_mtime, (char *)&mtim);

  printf("i-node : %ld\n"
         "type   : %s\n"
         "mode   : %s\n"
         "user   : %d\n"
         "group  : %d\n"
         "size   : %ld\n"
         "blocks : %ld\n"
         "links  : %ld\n"
         "ctime  : %s"
         "atime  : %s"
         "mtime  : %s",
         st.st_ino, type, modestr, st.st_uid, st.st_gid, st.st_size,
         st.st_blocks, st.st_nlink, ctim, atim, mtim);
  return 0;
}

static int do_readlink(char *arg) {
  uint32_t ino;
  struct stat st;
  int error;

  if ((error = namei_stat(arg, &ino, &st)))
    return error;

  char *symlink = malloc(st.st_size + 1);
  if (symlink == NULL)
    return ENOMEM;

  if ((error = ext2_readlink(ino, symlink, st.st_size))) {
    free(symlink);
    return error;
  }

  symlink[st.st_size] = '\0';
  printf("%s -> %s\n", arg, symlink);
  free(symlink);
  return 0;
}

/* Print all number of data blocks for given i-node. */
static int do_blocks(char *arg) {
  uint32_t ino;
  uint8_t type;
  int error;

  if ((error = namei(arg, &ino, &type)))
    return error;

  if (type != EXT2_FT_DIR && type != EXT2_FT_REG)
    return ENOTSUP;

  struct stat st;
  memset(&st, 0, sizeof(st));
  if ((error = ext2_stat(ino, &st)))
    return error;

  uint32_t blkidx = 0;
  while ((blkidx * BLKSIZE < (uint32_t)st.st_size))
    printf("%ld ", ext2_blkaddr_read(ino, blkidx++));
  puts("");

  return 0;
}

/* Test if i-node is in use. */
static int do_testi(char *arg) {
  if (!arg)
    return EINVAL;
  uint32_t ino = strtol(arg, NULL, 10);
  int res = ext2_inode_used(ino);
  if (res == EINVAL)
    return res;
  printf("i-node %d is %s\n", ino, res ? "used" : "free");
  return 0;
}

/* Test if block is in use. */
static int do_testb(char *arg) {
  if (!arg)
    return EINVAL;
  uint32_t blk = strtol(arg, NULL, 10);
  int res = ext2_block_used(blk);
  if (res == EINVAL)
    return res;
  printf("block %d is %s\n", blk, res ? "used" : "free");
  return 0;
}

/* clang-format off */
static command_t commands[] = {
  {"cd", do_chdir},
  {"ls", do_list},
  {"stat", do_stat},
  {"read", do_read},
  {"md5", do_md5},
  {"namei", do_namei},
  {"readlink", do_readlink},
  {"blocks", do_blocks},
  {"testi", do_testi},
  {"testb", do_testb},
  {NULL, NULL},
};
/* clang-format on */

static int doit(char *line) {
  char *name = strsep(&line, " ");

  if (line && !strlen(line))
    line = NULL;

  for (command_t *cmd = commands; cmd->name; cmd++) {
    if (strcmp(name, cmd->name))
      continue;
    return cmd->func(line);
  }

  return ENOTSUP;
}

/* Usage: ext2test [IMAGE] (by default: debian9-ext2.img)
 *
 * If standard input is not a terminal (e.g. commands are read from a file or
 * a pipe) the program works in batch mode: each command is echoed after "# "
 * prompt and error messages are printed to standard output. */
int main(int argc, char *argv[]) {
  const char *image = argc > 1 ? argv[1] : "debian9-ext2.img";
  bool batch = !isatty(STDIN_FILENO);
  int error;

  if ((error = ext2_mount(image))) {
    fprintf(stderr, "Cannot mount '%s': %s!\n", image, strerror(error));
    return EXIT_FAILURE;
  }

  while (true) {
    char *line = NULL;

    if (batch) {
      size_t size = 0;
      ssize_t len = getline(&line, &size, stdin);
      if (len < 0) {
        free(line);
        break;
      }
      if (len > 0 && line[len - 1] == '\n')
        line[len - 1] = '\0';
    } else {
      line = readline("# ");
      if (line == NULL)
        break;
    }

    if (strlen(line)) {
      FILE *out = stderr;
      if (batch) {
        printf("# %s\n", line);
        out = stdout;
      } else {
        add_history(line);
      }
      if ((error = doit(line)))
        fprintf(out, "ERROR: %s!\n", strerror(error));
      fflush(stdout);
    }
    free(line);
  }

  return 0;
}
