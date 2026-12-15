# Makefile pracowni „System plików”.
#
# Nie zmieniaj tego pliku – sprawdzarka w classroom50 i tak używa własnej
# kopii (z tymi samymi flagami kompilacji).
#
#   make         – buduje ext2test, ext2list i listfs
#   make test    – pobiera obraz debian9-ext2.img (tylko za pierwszym razem)
#                  i uruchamia testy lokalne (wymaga python3)
#   make grade   – to samo co make test
#   make obraz   – tylko pobiera i rozpakowuje obraz debian9-ext2.img
#   make format  – formatuje ext2fs.c (clang-format)
#   make clean   – usuwa pliki wynikowe (obraz zostaje)

CC = gcc
CPPFLAGS += -DSTUDENT
CFLAGS += -std=gnu11 -fsanitize=address -g -Og -Wall -Wextra -Werror
LDFLAGS += -fsanitize=address

PROGS = ext2test ext2list listfs

all: $(PROGS)

ext2fs.o: ext2fs.c ext2fs.h ext2fs_defs.h
md5c.o: md5c.c md5.h

ext2fuse: ext2fuse.o ext2fs.o
ext2fuse: LDLIBS += $(shell pkg-config --libs fuse)
ext2fuse.o: ext2fuse.c ext2fs.h ext2fs_defs.h
ext2fuse.o: CFLAGS += $(shell pkg-config --cflags fuse)

ext2test: ext2test.o ext2fs.o md5c.o
ext2test: LDLIBS += -lreadline
ext2test.o: ext2test.c ext2fs.h ext2fs_defs.h md5.h

ext2list: ext2list.o ext2fs.o md5c.o
ext2list.o: ext2list.c ext2fs.h ext2fs_defs.h md5.h

listfs: listfs.o md5c.o
listfs.o: listfs.c md5.h

# Obraz systemu plików używany przez testy (126 MB do pobrania, 510 MB po
# rozpakowaniu). Adres można nadpisać: make obraz OBRAZ_URL=...
OBRAZ = debian9-ext2.img
OBRAZ_URL = https://github.com/ii-prac/so-ext2-obraz/releases/download/v1/$(OBRAZ).xz
OBRAZ_XZ_SHA256 = 5406fbfacf290bb81b241667a0c0b61d3238e516bdbccf40ddf9047379b4e710

test: $(PROGS) $(OBRAZ)
	python3 -B testy/testy.py

grade: test

obraz: $(OBRAZ)

$(OBRAZ):
	@echo "Pobieranie $(OBRAZ_URL) ..."
	@if command -v curl >/dev/null 2>&1; then \
	  curl -fL --retry 3 -o $@.xz.part '$(OBRAZ_URL)'; \
	else \
	  wget -O $@.xz.part '$(OBRAZ_URL)'; \
	fi
	@echo '$(OBRAZ_XZ_SHA256)  $@.xz.part' | sha256sum -c --quiet - || \
	  { echo "Pobrany plik ma niepoprawną sumę kontrolną – spróbuj ponownie."; \
	    rm -f $@.xz.part; exit 1; }
	@echo "Rozpakowywanie $@ ..."
	@xz -dc $@.xz.part > $@.part
	@mv $@.part $@
	@rm -f $@.xz.part

format:
	clang-format --style=file -i ext2fs.c

clean:
	rm -f *~ *.o ext2fuse $(PROGS)

.PHONY: all test grade obraz format clean

# vim: ts=8 sw=8 noet
