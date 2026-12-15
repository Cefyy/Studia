# Cele pomocnicze do testowania. Nie zmieniaj tego pliku – sprawdzarka
# w classroom50 i tak korzysta z własnej kopii testów.

# Parametry połączenia z maszyną wirtualną (make test-vm VM_PORT=...).
VM_PORT ?= 8022
VM_CEL ?= arch@127.0.0.1
VM_KATALOG ?= so-p1
VM_SSH = ssh -o NoHostAuthenticationForLocalhost=yes -p $(VM_PORT) $(VM_CEL)

# Sterownik ładujemy, gdy nie ma urządzenia albo modułu (np. po restarcie
# maszyny wirtualnej lub po rmmod).
test: so_driv
	@if [ ! -c /dev/smok ] || ! grep -q '^so_smok ' /proc/modules; then bash skrypty/zaladuj-smoka.sh; fi
	@chmod +x bin/so-driv-test-app
	@bash testy/lokalne.sh

smok:
	@bash skrypty/zaladuj-smoka.sh

test-vm:
	tar czf - --exclude=.git --exclude='*.o' --exclude=so_driv . | \
	  $(VM_SSH) 'rm -rf $(VM_KATALOG) && mkdir -p $(VM_KATALOG) && \
	             tar xzf - -C $(VM_KATALOG) && cd $(VM_KATALOG) && make test'

.PHONY: test smok test-vm
