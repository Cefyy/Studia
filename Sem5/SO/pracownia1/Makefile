# Makefile Twojego rozwiązania.
#
# Możesz go zmieniać (np. dodać pliki źródłowe lub flagi), byle polecenie
# „make” budowało w tym katalogu plik wykonywalny so_driv. Domyślnie
# kompilowane są wszystkie pliki *.c z bieżącego katalogu.
#
#   make           – buduje so_driv
#   make test      – uruchamia testy lokalne (w maszynie wirtualnej)
#   make smok      – ładuje sterownik i tworzy /dev/smok (w maszynie wirtualnej)
#   make test-vm   – (na komputerze-gospodarzu) kopiuje katalog do maszyny
#                    wirtualnej i uruchamia tam „make test”
#   make clean

CC = gcc
CFLAGS = -std=gnu23 -O2 -g -Wall -Wextra -D_GNU_SOURCE -Iinclude
LDFLAGS =
LDLIBS =

SRCS = $(wildcard *.c)
OBJS = $(SRCS:.c=.o)
HDRS = $(wildcard *.h) include/so-driv-smok.h

all: so_driv

so_driv: $(OBJS)
	$(CC) $(LDFLAGS) -o $@ $^ $(LDLIBS)

%.o: %.c $(HDRS)
	$(CC) $(CFLAGS) -c -o $@ $<

clean:
	rm -f so_driv $(OBJS)

.PHONY: all clean

# Cele test, smok i test-vm (brak katalogu testy/ nie psuje kompilacji).
-include testy/testy.mk
