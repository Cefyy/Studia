#!/usr/bin/env python3
"""Dodatkowy zestaw testów brzegowych dla pracowni „System plików” (ext2).

Zgodnie z regulaminem są to wyłącznie dodatkowe testy lokalne (niepodlegające
ocenie). Nie modyfikuj plików repozytorium poza ext2fs.c i nie dodawaj katalogu
moje_testy/ do gita przed oddaniem.

Uruchomienie w WSL (z głównego katalogu repozytorium, po `make`):
    python3 moje_testy/run_extra_tests.py
    python3 moje_testy/run_extra_tests.py -v
    python3 moje_testy/run_extra_tests.py --tylko posrednie
    python3 moje_testy/run_extra_tests.py --keep-images /tmp/ext2-imgs

Testowane kategorie (odpowiadają ukrytym testom sprawdzarki + testom API w C):
  1. posrednie    – bloki 1x/2x/3x pośrednie, asymetryczne indeksy (i1,i2,i3),
                    dziury na każdym poziomie pośredniości, granice bloków,
                    stress test cache/LRU (>64 unikalnych bloków).
  2. dowiazania   – symlinki długości 0, 1, 13, 58, 59 (fast), 60, 61, 255,
                    1024, 1500 (slow 2-blokowy), test ASan z buforem o dokładnym
                    rozmiarze len (bez +1 na '\\0'), błędy na nie-symlinkach.
  3. katalogi     – pusty katalog, skasowane wpisy (początek/środek/koniec),
                    katalog >12 bloków (1x pośredni), katalog w stylu HTree
                    (dir_index: blok z de_ino=0, reclen=1024), nazwa 255 B,
                    kolizje prefiksów, wskaźniki NULL w ext2_lookup.
  4. wiele_grup   – 40 grup bloków (GDT > 1 blok!), niepełna ostatnia grupa,
                    pliki i i-węzły w grupie 33 i 39 (ostatni blok i i-węzeł),
                    uid_high/gid_high > 65535, wszystkie 7 typów plików,
                    twarde dowiązania, granice testb/testi i zatruty struct stat.
  5. duzy_64bit   – plik zwykły > 4 GiB (i_size_high = 1) z danymi powyżej 4 GiB
                    oraz katalog z niezerowym i_size_high (i_dir_acl ignorowane).
  6. reclen_zero  – katalog z uszkodzonym wpisem de_reclen == 0 (brak pętli).
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import os
import pathlib
import re
import struct
import subprocess
import sys
import tempfile

KATALOG = pathlib.Path(__file__).resolve().parent
REPO = KATALOG.parent
sys.path.insert(0, str(REPO / "testy"))
import ext2testy as et  # noqa: E402

BLKSIZE = 1024
INODE_SIZE = 128
BLK_INODES = BLKSIZE // INODE_SIZE
BLK_POINTERS = BLKSIZE // 4
EXT2_NDADDR = 12
EXT2_MAXSYMLINKLEN = 60
EXT2_ROOTINO = 2
EXT2_MAGIC = 0xEF53
EXT2_REV1 = 1

EXT2_IFIFO = 0o010000
EXT2_IFCHR = 0o020000
EXT2_IFDIR = 0o040000
EXT2_IFBLK = 0o060000
EXT2_IFREG = 0o100000
EXT2_IFLNK = 0o120000
EXT2_IFSOCK = 0o140000

EXT2_FT_UNKNOWN = 0
EXT2_FT_REG = 1
EXT2_FT_DIR = 2
EXT2_FT_CHRDEV = 3
EXT2_FT_BLKDEV = 4
EXT2_FT_FIFO = 5
EXT2_FT_SOCK = 6
EXT2_FT_SYMLINK = 7

FT_NAME = {
    EXT2_FT_UNKNOWN: "???",
    EXT2_FT_REG: "reg",
    EXT2_FT_DIR: "dir",
    EXT2_FT_CHRDEV: "cdev",
    EXT2_FT_BLKDEV: "bdev",
    EXT2_FT_FIFO: "fifo",
    EXT2_FT_SOCK: "sock",
    EXT2_FT_SYMLINK: "slnk",
}

STAT_TYPE_NAME = {
    EXT2_IFDIR: "directory",
    EXT2_IFCHR: "character device",
    EXT2_IFBLK: "block device",
    EXT2_IFREG: "regular file",
    EXT2_IFLNK: "symbolic link",
    EXT2_IFIFO: "named pipe",
    EXT2_IFSOCK: "socket",
}

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
ZERO_1MB = b"\x00" * (1024 * 1024)


def kolor(kod: str) -> str:
    return f"\033[{kod}m" if sys.stdout.isatty() else ""


ZIELONY, CZERWONY, ZOLTY, POGRUB, RESET = (
    kolor("32"), kolor("31"), kolor("33"), kolor("1"), kolor("0")
)


def ext2_gd_has_backup(i: int) -> bool:
    if i in (0, 1):
        return True
    for base in (3, 5, 7):
        v = base
        while v < i:
            v *= base
        if v == i:
            return True
    return False


def format_ctime_utc(ts: int) -> str:
    dt = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc)
    return (f"{DAYS[dt.weekday()]} {MONTHS[dt.month]} {dt.day:2d} "
            f"{dt.hour:02d}:{dt.minute:02d}:{dt.second:02d} {dt.year}")


def format_mode9(mode: int) -> str:
    chars = "rwxrwxrwx"
    return "".join(chars[i] if (mode & (1 << (8 - i))) else "-" for i in range(9))


def make_pattern_block(tag: int, blkidx: int) -> bytes:
    return bytes(((tag * 73 + blkidx * 37 + i * 13 + 7) & 0xFF)
                 for i in range(BLKSIZE))


def feed_zeros(h: "hashlib._Hash", n: int) -> None:
    while n >= len(ZERO_1MB):
        h.update(ZERO_1MB)
        n -= len(ZERO_1MB)
    if n > 0:
        h.update(ZERO_1MB[:n])


def sparse_md5(size: int, block_map: dict[int, bytes]) -> str:
    h = hashlib.md5()
    pos = 0
    for idx in sorted(block_map):
        bstart = idx * BLKSIZE
        if bstart >= size:
            break
        if bstart > pos:
            feed_zeros(h, bstart - pos)
            pos = bstart
        take = min(BLKSIZE, size - bstart)
        h.update(block_map[idx][:take])
        pos = bstart + take
    if pos < size:
        feed_zeros(h, size - pos)
    return h.hexdigest()


def sparse_slice_md5(block_map: dict[int, bytes], pos: int, length: int) -> str:
    h = hashlib.md5()
    cur = pos
    end = pos + length
    while cur < end:
        blkidx = cur // BLKSIZE
        off = cur % BLKSIZE
        take = min(BLKSIZE - off, end - cur)
        if blkidx in block_map:
            h.update(block_map[blkidx][off:off + take])
            cur += take
        else:
            # Przeskocz cały ciąg dziur aż do kolejnego zaalokowanego bloku lub end
            next_alloc = None
            for k in sorted(block_map):
                if k > blkidx:
                    next_alloc = k * BLKSIZE
                    break
            stop = min(end, next_alloc) if next_alloc is not None else end
            feed_zeros(h, stop - cur)
            cur = stop
    return h.hexdigest()


class Ext2ImageBuilder:
    """Generator w pełni poprawnych obrazów ext2 rev 1 (bloki 1024 B)."""

    def __init__(self, blocks_per_group: int, inodes_per_group: int,
                 block_count: int):
        assert blocks_per_group <= BLKSIZE * 8
        assert inodes_per_group <= BLKSIZE * 8
        assert inodes_per_group % BLK_INODES == 0
        self.bpg = blocks_per_group
        self.ipg = inodes_per_group
        self.first_data_block = 1
        self.block_count = block_count
        self.num_groups = ((block_count - self.first_data_block + blocks_per_group - 1)
                           // blocks_per_group)
        self.inode_count = self.num_groups * inodes_per_group
        self.gdt_blocks = (self.num_groups * 32 + BLKSIZE - 1) // BLKSIZE
        self.itable_blocks = inodes_per_group // BLK_INODES

        self.buf = bytearray(block_count * BLKSIZE)
        self.used_blocks: set[int] = set()
        self.used_inodes: set[int] = set()
        self.free_blocks: list[list[int]] = []
        self.free_inodes: list[list[int]] = []
        self.groups: list[dict[str, int]] = []
        self.inode_meta: dict[int, dict] = {}
        self.dir_entries: dict[int, list[tuple[int, str, int]]] = {}

        for g in range(self.num_groups):
            g_start = self.first_data_block + g * self.bpg
            g_end = min(self.block_count, g_start + self.bpg)
            g_len = g_end - g_start
            has_sb = (g == 0) or ext2_gd_has_backup(g)
            cur = g_start
            if has_sb:
                cur += 1 + self.gdt_blocks
            b_bitmap = cur
            cur += 1
            i_bitmap = cur
            cur += 1
            i_tables = cur
            cur += self.itable_blocks
            assert cur <= g_end, (
                f"Grupa {g} za mała ({g_len} bloków) na metadane ({cur - g_start})"
            )
            self.groups.append({
                "start": g_start,
                "end": g_end,
                "len": g_len,
                "has_sb": int(has_sb),
                "b_bitmap": b_bitmap,
                "i_bitmap": i_bitmap,
                "i_tables": i_tables,
                "ndirs": 0,
            })
            for b in range(g_start, cur):
                self._mark_block_bit(g, b - g_start)
                self.used_blocks.add(b)
            # W niepełnej ostatniej grupie ustaw bity uzupełniające w bitmapie
            if g_len < self.bpg:
                for idx in range(g_len, self.bpg):
                    self._mark_block_bit(g, idx)
            self.free_blocks.append(list(range(cur, g_end)))
            ino_start = g * self.ipg + 1
            ino_end = (g + 1) * self.ipg + 1
            self.free_inodes.append(list(range(ino_start, ino_end)))

        # Zarezerwowane i-węzły 1..10 (i-węzeł 2 to katalog główny /)
        for reserved_ino in range(1, 11):
            self.alloc_inode(specific=reserved_ino)

    def _mark_block_bit(self, g: int, idx: int) -> None:
        bmap_off = self.groups[g]["b_bitmap"] * BLKSIZE + (idx // 8)
        self.buf[bmap_off] |= (1 << (idx % 8))

    def _mark_inode_bit(self, g: int, idx: int) -> None:
        imap_off = self.groups[g]["i_bitmap"] * BLKSIZE + (idx // 8)
        self.buf[imap_off] |= (1 << (idx % 8))

    def alloc_block(self, group: int | None = None,
                    specific: int | None = None) -> int:
        if specific is not None:
            rel = specific - self.first_data_block
            g = rel // self.bpg
            assert specific in self.free_blocks[g], f"Blok {specific} niedostępny"
            self.free_blocks[g].remove(specific)
            self._mark_block_bit(g, rel % self.bpg)
            self.used_blocks.add(specific)
            return specific
        if group is not None:
            assert self.free_blocks[group], f"Brak wolnych bloków w grupie {group}"
            blk = self.free_blocks[group].pop(0)
            rel = blk - self.first_data_block
            self._mark_block_bit(group, rel % self.bpg)
            self.used_blocks.add(blk)
            return blk
        for g in range(self.num_groups):
            if self.free_blocks[g]:
                return self.alloc_block(group=g)
        raise RuntimeError("Brak wolnych bloków w całym obrazie")

    def alloc_inode(self, group: int | None = None,
                    specific: int | None = None) -> int:
        if specific is not None:
            rel = specific - 1
            g = rel // self.ipg
            assert specific in self.free_inodes[g], f"I-węzeł {specific} niedostępny"
            self.free_inodes[g].remove(specific)
            self._mark_inode_bit(g, rel % self.ipg)
            self.used_inodes.add(specific)
            return specific
        if group is not None:
            assert self.free_inodes[group], f"Brak wolnych i-węzłów w grupie {group}"
            ino = self.free_inodes[group].pop(0)
            rel = ino - 1
            self._mark_inode_bit(group, rel % self.ipg)
            self.used_inodes.add(ino)
            return ino
        for g in range(self.num_groups):
            if self.free_inodes[g]:
                return self.alloc_inode(group=g)
        raise RuntimeError("Brak wolnych i-węzłów w całym obrazie")

    def write_block(self, blkaddr: int, data: bytes) -> None:
        assert len(data) <= BLKSIZE
        off = blkaddr * BLKSIZE
        self.buf[off:off + len(data)] = data
        if len(data) < BLKSIZE:
            self.buf[off + len(data):off + BLKSIZE] = b"\x00" * (BLKSIZE - len(data))

    def _set_u32_in_block(self, blkaddr: int, idx: int, val: int) -> None:
        off = blkaddr * BLKSIZE + idx * 4
        struct.pack_into("<I", self.buf, off, val)

    def _allocate_data_tree(
        self,
        block_map: dict[int, bytes],
        preferred_group: int | None = None,
        specific_phys: dict[int, int] | None = None,
    ) -> tuple[list[int], dict[int, int], int]:
        """Tworzy drzewo bloków bezpośrednich i 1x/2x/3x pośrednich."""
        i_blocks = [0] * 15
        phys_map: dict[int, int] = {}
        alloc_cnt = 0
        specific_phys = specific_phys or {}

        l2_children: dict[int, int] = {}
        l3_l2: dict[int, int] = {}
        l3_l1: dict[tuple[int, int], int] = {}

        for blkidx in sorted(block_map):
            spec = specific_phys.get(blkidx)
            pblk = self.alloc_block(group=preferred_group if spec is None else None,
                                    specific=spec)
            self.write_block(pblk, block_map[blkidx])
            phys_map[blkidx] = pblk
            alloc_cnt += 1

            if blkidx < EXT2_NDADDR:
                i_blocks[blkidx] = pblk
                continue
            rem = blkidx - EXT2_NDADDR
            if rem < BLK_POINTERS:
                if i_blocks[12] == 0:
                    i_blocks[12] = self.alloc_block(group=preferred_group)
                    alloc_cnt += 1
                self._set_u32_in_block(i_blocks[12], rem, pblk)
                continue
            rem -= BLK_POINTERS
            if rem < BLK_POINTERS * BLK_POINTERS:
                if i_blocks[13] == 0:
                    i_blocks[13] = self.alloc_block(group=preferred_group)
                    alloc_cnt += 1
                i1 = rem // BLK_POINTERS
                i2 = rem % BLK_POINTERS
                if i1 not in l2_children:
                    b1 = self.alloc_block(group=preferred_group)
                    alloc_cnt += 1
                    l2_children[i1] = b1
                    self._set_u32_in_block(i_blocks[13], i1, b1)
                self._set_u32_in_block(l2_children[i1], i2, pblk)
                continue
            rem -= BLK_POINTERS * BLK_POINTERS
            assert rem < BLK_POINTERS ** 3
            if i_blocks[14] == 0:
                i_blocks[14] = self.alloc_block(group=preferred_group)
                alloc_cnt += 1
            i1 = rem // (BLK_POINTERS * BLK_POINTERS)
            i2 = (rem // BLK_POINTERS) % BLK_POINTERS
            i3 = rem % BLK_POINTERS
            if i1 not in l3_l2:
                b2 = self.alloc_block(group=preferred_group)
                alloc_cnt += 1
                l3_l2[i1] = b2
                self._set_u32_in_block(i_blocks[14], i1, b2)
            if (i1, i2) not in l3_l1:
                b1 = self.alloc_block(group=preferred_group)
                alloc_cnt += 1
                l3_l1[(i1, i2)] = b1
                self._set_u32_in_block(l3_l2[i1], i2, b1)
            self._set_u32_in_block(l3_l1[(i1, i2)], i3, pblk)

        return i_blocks, phys_map, alloc_cnt

    def write_inode(
        self,
        ino: int,
        mode: int,
        size: int,
        nlink: int,
        nblock: int,
        blocks_raw: bytes,
        uid: int = 0,
        gid: int = 0,
        atime: int = 1700000100,
        ctime: int = 1700000200,
        mtime: int = 1700000300,
        i_size_high_override: int | None = None,
    ) -> None:
        assert len(blocks_raw) == 60
        i_size = size & 0xFFFFFFFF
        i_size_high = ((size >> 32) & 0xFFFFFFFF
                       if i_size_high_override is None
                       else i_size_high_override)
        packed = struct.pack(
            "<HHIIIIIHHIII60sIIIIHHHHHH",
            mode & 0xFFFF,
            uid & 0xFFFF,
            i_size,
            atime,
            ctime,
            mtime,
            0,                   # i_dtime
            gid & 0xFFFF,
            nlink & 0xFFFF,
            nblock,
            0,                   # i_flags
            0,                   # i_version
            blocks_raw,
            0,                   # i_gen
            0,                   # i_facl
            i_size_high,
            0,                   # i_faddr
            0,                   # i_nblock_high
            0,                   # i_facl_high
            (uid >> 16) & 0xFFFF,
            (gid >> 16) & 0xFFFF,
            0,                   # i_chksum_lo
            0,                   # i_lx_reserved
        )
        assert len(packed) == INODE_SIZE
        rel = ino - 1
        g = rel // self.ipg
        idx = rel % self.ipg
        phys_blk = self.groups[g]["i_tables"] + (idx // BLK_INODES)
        phys_ino = idx % BLK_INODES
        off = phys_blk * BLKSIZE + phys_ino * INODE_SIZE
        self.buf[off:off + INODE_SIZE] = packed

        if (mode & 0o170000) == EXT2_IFDIR:
            self.groups[g]["ndirs"] += 1

    def create_regular_file(
        self,
        size: int,
        block_map: dict[int, bytes],
        mode: int = EXT2_IFREG | 0o644,
        uid: int = 0,
        gid: int = 0,
        nlink: int = 1,
        atime: int = 1700001000,
        ctime: int = 1700002000,
        mtime: int = 1700003000,
        group: int | None = None,
        specific_ino: int | None = None,
        specific_phys: dict[int, int] | None = None,
        compute_md5: bool = True,
    ) -> tuple[int, dict[int, int]]:
        ino = self.alloc_inode(group=group, specific=specific_ino)
        i_blocks, phys_map, alloc_cnt = self._allocate_data_tree(
            block_map, preferred_group=group, specific_phys=specific_phys
        )
        blocks_raw = struct.pack("<15I", *i_blocks)
        nblock = alloc_cnt * 2
        self.write_inode(ino, mode, size, nlink, nblock, blocks_raw,
                         uid=uid, gid=gid, atime=atime, ctime=ctime, mtime=mtime)
        self.inode_meta[ino] = {
            "ino": ino, "mode": mode, "nlink": nlink, "uid": uid, "gid": gid,
            "size": size, "nblock": nblock, "atime": atime, "ctime": ctime,
            "mtime": mtime, "phys_map": phys_map,
            "md5": sparse_md5(size, block_map) if compute_md5 else None,
        }
        return ino, phys_map

    def create_symlink(
        self,
        target: str,
        mode: int = EXT2_IFLNK | 0o777,
        uid: int = 0,
        gid: int = 0,
        atime: int = 1700004000,
        ctime: int = 1700005000,
        mtime: int = 1700006000,
        group: int | None = None,
    ) -> int:
        ino = self.alloc_inode(group=group)
        raw = target.encode("ascii")
        size = len(raw)
        if size < EXT2_MAXSYMLINKLEN:
            blocks_raw = raw + b"\x00" * (60 - size)
            nblock = 0
            phys_map = {}
        else:
            bmap: dict[int, bytes] = {}
            for off in range(0, size, BLKSIZE):
                chunk = raw[off:off + BLKSIZE]
                bmap[off // BLKSIZE] = chunk + b"\x00" * (BLKSIZE - len(chunk))
            i_blocks, phys_map, alloc_cnt = self._allocate_data_tree(
                bmap, preferred_group=group
            )
            blocks_raw = struct.pack("<15I", *i_blocks)
            nblock = alloc_cnt * 2
        self.write_inode(ino, mode, size, 1, nblock, blocks_raw,
                         uid=uid, gid=gid, atime=atime, ctime=ctime, mtime=mtime)
        self.inode_meta[ino] = {
            "ino": ino, "mode": mode, "nlink": 1, "uid": uid, "gid": gid,
            "size": size, "nblock": nblock, "atime": atime, "ctime": ctime,
            "mtime": mtime, "target": target, "phys_map": phys_map,
        }
        return ino

    def create_special(
        self,
        mode: int,
        uid: int = 0,
        gid: int = 0,
        atime: int = 1700007000,
        ctime: int = 1700008000,
        mtime: int = 1700009000,
        group: int | None = None,
    ) -> int:
        ino = self.alloc_inode(group=group)
        self.write_inode(ino, mode, 0, 1, 0, b"\x00" * 60,
                         uid=uid, gid=gid, atime=atime, ctime=ctime, mtime=mtime)
        self.inode_meta[ino] = {
            "ino": ino, "mode": mode, "nlink": 1, "uid": uid, "gid": gid,
            "size": 0, "nblock": 0, "atime": atime, "ctime": ctime,
            "mtime": mtime, "phys_map": {},
        }
        return ino

    def write_directory(
        self,
        ino: int,
        parent_ino: int,
        entries: list[tuple[int, str, int]],
        raw_blocks: list[bytes] | None = None,
        mode: int = EXT2_IFDIR | 0o755,
        uid: int = 0,
        gid: int = 0,
        nlink: int = 2,
        atime: int = 1700010000,
        ctime: int = 1700011000,
        mtime: int = 1700012000,
        group: int | None = None,
        i_size_high_override: int | None = None,
    ) -> dict[int, int]:
        """Zapisuje katalog (albo z listy wpisów, albo z gotowych bloków raw_blocks)."""
        if raw_blocks is None:
            full_entries = [(ino, ".", EXT2_FT_DIR), (parent_ino, "..", EXT2_FT_DIR)] + entries
            raw_blocks = pack_dir_entries(full_entries)
            visible = [(e_ino, name, ftype) for (e_ino, name, ftype) in full_entries
                       if e_ino != 0]
        else:
            visible = [(ino, ".", EXT2_FT_DIR), (parent_ino, "..", EXT2_FT_DIR)] + [
                (e_ino, name, ftype) for (e_ino, name, ftype) in entries if e_ino != 0
            ]

        bmap = {i: blk for i, blk in enumerate(raw_blocks)}
        size = len(raw_blocks) * BLKSIZE
        i_blocks, phys_map, alloc_cnt = self._allocate_data_tree(
            bmap, preferred_group=group
        )
        blocks_raw = struct.pack("<15I", *i_blocks)
        nblock = alloc_cnt * 2
        self.write_inode(ino, mode, size, nlink, nblock, blocks_raw,
                         uid=uid, gid=gid, atime=atime, ctime=ctime, mtime=mtime,
                         i_size_high_override=i_size_high_override)
        self.inode_meta[ino] = {
            "ino": ino, "mode": mode, "nlink": nlink, "uid": uid, "gid": gid,
            "size": size, "nblock": nblock, "atime": atime, "ctime": ctime,
            "mtime": mtime, "phys_map": phys_map,
        }
        self.dir_entries[ino] = visible
        return phys_map

    def expected_ext2list(self) -> list[str]:
        lines: list[str] = []

        def fmt_file(path: str, ino: int) -> str:
            m = self.inode_meta[ino]
            base = (f"path={path} ino={m['ino']} mode={m['mode']:o} "
                    f"nlink={m['nlink']} uid={m['uid']} gid={m['gid']} "
                    f"size={m['size']} atime={m['atime']} mtime={m['mtime']} "
                    f"ctime={m['ctime']}")
            ftype = m["mode"] & 0o170000
            if ftype == EXT2_IFREG:
                base += f" md5={m['md5']}"
            elif ftype == EXT2_IFLNK:
                base += f" target={m['target']}"
            return base

        def walk(path: str, dir_ino: int) -> None:
            for e_ino, name, ftype in self.dir_entries[dir_ino]:
                if name in (".", ".."):
                    continue
                child = f"{path}/{name}"
                lines.append(fmt_file(child, e_ino))
                if ftype == EXT2_FT_DIR:
                    walk(child, e_ino)

        lines.append(fmt_file(".", EXT2_ROOTINO))
        walk(".", EXT2_ROOTINO)
        return lines

    def expected_ls(self, dir_ino: int) -> str:
        return "".join(
            f"{e_ino:8d}  {FT_NAME[ftype]:>4s}  '{name}'\n"
            for e_ino, name, ftype in self.dir_entries[dir_ino]
        )

    def expected_stat(self, ino: int) -> str:
        m = self.inode_meta[ino]
        tname = STAT_TYPE_NAME[m["mode"] & 0o170000]
        return (
            f"i-node : {m['ino']}\n"
            f"type   : {tname}\n"
            f"mode   : {format_mode9(m['mode'])}\n"
            f"user   : {m['uid']}\n"
            f"group  : {m['gid']}\n"
            f"size   : {m['size']}\n"
            f"blocks : {m['nblock']}\n"
            f"links  : {m['nlink']}\n"
            f"ctime  : {format_ctime_utc(m['ctime'])}\n"
            f"atime  : {format_ctime_utc(m['atime'])}\n"
            f"mtime  : {format_ctime_utc(m['mtime'])}\n"
        )

    def expected_blocks(self, ino: int) -> str:
        m = self.inode_meta[ino]
        nblks = (m["size"] + BLKSIZE - 1) // BLKSIZE
        pmap = m["phys_map"]
        return "".join(f"{pmap.get(i, 0)} " for i in range(nblks)) + "\n"

    def finalize(self, out_path: pathlib.Path) -> None:
        gdt_bytes = bytearray()
        total_bfree = 0
        total_ifree = 0
        for g, gd in enumerate(self.groups):
            nbfree = len(self.free_blocks[g])
            nifree = len(self.free_inodes[g])
            total_bfree += nbfree
            total_ifree += nifree
            gdt_bytes += struct.pack(
                "<IIIHHHH I HHHH".replace(" ", ""),
                gd["b_bitmap"],
                gd["i_bitmap"],
                gd["i_tables"],
                nbfree,
                nifree,
                gd["ndirs"],
                0, 0, 0, 0, 0, 0,
            )
        assert len(gdt_bytes) == self.num_groups * 32

        for g, gd in enumerate(self.groups):
            if not gd["has_sb"]:
                continue
            sb = struct.pack(
                "<IIIIIIIIIIIIIHHHHHHIIIIHHIHHIII16s16s64sIBBH",
                self.inode_count,
                self.block_count,
                0,                      # sb_rbcount
                total_bfree,
                total_ifree,
                self.first_data_block,
                0,                      # sb_log_bsize (1024)
                0,                      # sb_fsize
                self.bpg,
                self.bpg,               # sb_fpg
                self.ipg,
                1700000000,             # sb_mtime
                1700000000,             # sb_wtime
                1,                      # sb_mnt_count
                20,                     # sb_max_mnt_count
                EXT2_MAGIC,
                1,                      # sb_state
                1,                      # sb_beh
                0,                      # sb_minrev
                1700000000,             # sb_lastfsck
                0,                      # sb_fsckintv
                0,                      # sb_creator (Linux)
                EXT2_REV1,
                0,                      # sb_ruid
                0,                      # sb_rgid
                11,                     # sb_first_ino
                INODE_SIZE,
                g,                      # sb_block_group_nr
                0,                      # sb_features_compat
                2,                      # INCOMPAT_FILETYPE
                3,                      # ROCOMPAT_SPARSE_SUPER | LARGE_FILE
                b"\x11" * 16,
                b"ext2-test".ljust(16, b"\x00"),
                b"/".ljust(64, b"\x00"),
                0, 0, 0, 0,
            )
            sb_blk = gd["start"]
            self.write_block(sb_blk, sb)
            gdt_off = (sb_blk + 1) * BLKSIZE
            self.buf[gdt_off:gdt_off + len(gdt_bytes)] = gdt_bytes

        out_path.write_bytes(self.buf)


def _dir_rec_min_len(namelen: int) -> int:
    return (8 + namelen + 3) & ~3


def pack_dir_entries(entries: list[tuple[int, str, int]]) -> list[bytes]:
    """Pakuje listę wpisów (ino, name, ftype) – także z ino==0 – do bloków 1024 B."""
    blocks: list[bytes] = []
    cur: list[tuple[int, bytes, int, int]] = []
    used = 0

    def flush() -> None:
        nonlocal cur, used
        blk = bytearray(BLKSIZE)
        pos = 0
        for i, (e_ino, name_b, ftype, minlen) in enumerate(cur):
            reclen = (BLKSIZE - pos) if i == len(cur) - 1 else minlen
            struct.pack_into("<IHBB", blk, pos, e_ino, reclen, len(name_b), ftype)
            blk[pos + 8:pos + 8 + len(name_b)] = name_b
            pos += reclen
        blocks.append(bytes(blk))
        cur = []
        used = 0

    for e_ino, name, ftype in entries:
        name_b = name.encode("ascii")
        mlen = _dir_rec_min_len(len(name_b))
        if cur and used + mlen > BLKSIZE:
            flush()
        cur.append((e_ino, name_b, ftype, mlen))
        used += mlen
    if cur or not blocks:
        flush()
    return blocks


# ---------------------------------------------------------------------------
# Budowanie poszczególnych obrazów testowych
# ---------------------------------------------------------------------------

def build_suite_posrednie(tmp: pathlib.Path) -> dict:
    img = tmp / "posrednie.img"
    b = Ext2ImageBuilder(blocks_per_group=2048, inodes_per_group=64, block_count=2049)

    ino_empty, _ = b.create_regular_file(0, {})
    exact_bmap = {0: make_pattern_block(9, 0)}
    ino_exact1k, pmap_exact = b.create_regular_file(BLKSIZE, exact_bmap)

    # Plik z blokami bezpośrednimi, 1x, 2x, 3x pośrednimi i dziurami na każdym poziomie
    idx_i3_deep = 65804 + 2 * 65536 + 3 * 256 + 5  # i1=2, i2=3, i3=5
    triple_indices = [0, 11, 12, 267, 268, 65803, 65804, idx_i3_deep]
    triple_bmap = {idx: make_pattern_block(1, idx) for idx in triple_indices}
    triple_size = idx_i3_deep * BLKSIZE + 777
    ino_triple, pmap_triple = b.create_regular_file(triple_size, triple_bmap)

    # Plik złożony z samych dziur (i_blocks[0..14] == 0) obejmujący zakres 3x pośredni
    ino_allholes, _ = b.create_regular_file(70000 * BLKSIZE, {})

    # Plik ze średnią liczbą bloków (1x + 2x + dziury) do polecenia `blocks`
    mid_bmap = {0: make_pattern_block(3, 0), 12: make_pattern_block(3, 12),
                268: make_pattern_block(3, 268), 300: make_pattern_block(3, 300)}
    ino_mid, _ = b.create_regular_file(301 * BLKSIZE, mid_bmap)

    # Plik z 100 ciągłymi blokami (stress test cache/LRU: NBLOCKS == 64)
    lru_nblks = 100
    lru_bmap = {i: make_pattern_block(2, i) for i in range(lru_nblks)}
    ino_lru, _ = b.create_regular_file(lru_nblks * BLKSIZE, lru_bmap)

    root_entries = [
        (ino_empty, "pusty.bin", EXT2_FT_REG),
        (ino_exact1k, "rowno1k.bin", EXT2_FT_REG),
        (ino_triple, "potrojne_dziury.bin", EXT2_FT_REG),
        (ino_allholes, "same_dziury.bin", EXT2_FT_REG),
        (ino_mid, "sredni_dziury.bin", EXT2_FT_REG),
        (ino_lru, "lru100.bin", EXT2_FT_REG),
    ]
    b.write_directory(EXT2_ROOTINO, EXT2_ROOTINO, root_entries, nlink=2)
    b.finalize(img)

    free_ino = b.free_inodes[0][0]
    sondy = [
        {"polecenie": "stat /potrojne_dziury.bin",
         "wynik": b.expected_stat(ino_triple)},
        {"polecenie": "blocks /sredni_dziury.bin",
         "wynik": b.expected_blocks(ino_mid)},
        {"polecenie": f"md5 /potrojne_dziury.bin {12 * BLKSIZE - 17} 64",
         "wynik": sparse_slice_md5(triple_bmap, 12 * BLKSIZE - 17, 64) + "\n"},
        {"polecenie": f"md5 /potrojne_dziury.bin {268 * BLKSIZE - 19} 64",
         "wynik": sparse_slice_md5(triple_bmap, 268 * BLKSIZE - 19, 64) + "\n"},
        {"polecenie": f"md5 /potrojne_dziury.bin {65804 * BLKSIZE - 23} 64",
         "wynik": sparse_slice_md5(triple_bmap, 65804 * BLKSIZE - 23, 64) + "\n"},
        {"polecenie": f"md5 /potrojne_dziury.bin {idx_i3_deep * BLKSIZE - 50} 500",
         "wynik": sparse_slice_md5(triple_bmap, idx_i3_deep * BLKSIZE - 50, 500) + "\n"},
        {"polecenie": f"md5 /same_dziury.bin {65804 * BLKSIZE - 100} 4000",
         "wynik": hashlib.md5(b"\x00" * 4000).hexdigest() + "\n"},
        {"polecenie": "md5 /rowno1k.bin 0 1024",
         "wynik": sparse_slice_md5(exact_bmap, 0, 1024) + "\n"},
        {"polecenie": "md5 /rowno1k.bin 1024 1",
         "wynik": "ERROR: Invalid argument!\n"},
        {"polecenie": "md5 /lru100.bin",
         "wynik": b.inode_meta[ino_lru]["md5"] + "\n"},
        {"polecenie": "md5 /lru100.bin 17741 33333",
         "wynik": sparse_slice_md5(lru_bmap, 17741, 33333) + "\n"},
    ]
    unit_args = {
        "free_ino": free_ino,
        "ino_empty": ino_empty,
        "ino_exact1k": ino_exact1k,
        "blk_exact1k": pmap_exact[0],
        "ino_triple": ino_triple,
        "blk_d0": pmap_triple[0],
        "blk_d11": pmap_triple[11],
        "blk_i1_first": pmap_triple[12],
        "blk_i1_last": pmap_triple[267],
        "blk_i2_first": pmap_triple[268],
        "blk_i2_last": pmap_triple[65803],
        "blk_i3_first": pmap_triple[65804],
        "blk_i3_deep": pmap_triple[idx_i3_deep],
        "idx_i3_deep": idx_i3_deep,
        "ino_allholes": ino_allholes,
        "ino_lru": ino_lru,
        "lru_nblks": lru_nblks,
    }
    return {
        "nazwa": "posrednie",
        "opis": "Bloki 1x/2x/3x pośrednie, dziury na wszystkich poziomach, stress test LRU",
        "obraz": img,
        "lista": b.expected_ext2list(),
        "uzyte_bloki": len(b.used_blocks),
        "uzyte_wezly": len(b.used_inodes),
        "sondy": sondy,
        "unit_args": unit_args,
    }


def build_suite_dowiazania(tmp: pathlib.Path) -> dict:
    img = tmp / "dowiazania.img"
    b = Ext2ImageBuilder(blocks_per_group=512, inodes_per_group=64, block_count=513)

    lens = [0, 1, 13, 58, 59, 60, 61, 255, 1024, 1500]
    root_entries: list[tuple[int, str, int]] = []
    unit_args: dict[str, int] = {}
    sondy: list[dict[str, str]] = []

    for ln in lens:
        target = "".join(chr(ord("a") + (i % 26)) for i in range(ln))
        ino = b.create_symlink(target)
        name = f"sym_{ln}"
        root_entries.append((ino, name, EXT2_FT_SYMLINK))
        unit_args[f"ino_l{ln}"] = ino
        sondy.append({
            "polecenie": f"readlink /{name}",
            "wynik": f"/{name} -> {target}\n",
        })

    ino_reg, _ = b.create_regular_file(5, {0: b"hello" + b"\x00" * (BLKSIZE - 5)})
    ino_fifo = b.create_special(EXT2_IFIFO | 0o644)
    root_entries.append((ino_reg, "zwykly.txt", EXT2_FT_REG))
    root_entries.append((ino_fifo, "kolejka", EXT2_FT_FIFO))

    b.write_directory(EXT2_ROOTINO, EXT2_ROOTINO, root_entries, nlink=2)
    b.finalize(img)

    sondy.extend([
        {"polecenie": "readlink /zwykly.txt", "wynik": "ERROR: Invalid argument!\n"},
        {"polecenie": "readlink /", "wynik": "ERROR: Invalid argument!\n"},
        {"polecenie": "readlink /kolejka", "wynik": "ERROR: Invalid argument!\n"},
        {"polecenie": "readlink /nie_istnieje",
         "wynik": "ERROR: No such file or directory!\n"},
        {"polecenie": "stat /sym_59", "wynik": b.expected_stat(unit_args["ino_l59"])},
        {"polecenie": "stat /sym_60", "wynik": b.expected_stat(unit_args["ino_l60"])},
        {"polecenie": "stat /sym_1500", "wynik": b.expected_stat(unit_args["ino_l1500"])},
    ])
    unit_args.update({
        "ino_reg": ino_reg,
        "ino_fifo": ino_fifo,
        "free_ino": b.free_inodes[0][0],
        "inode_count": b.inode_count,
    })
    return {
        "nazwa": "dowiazania",
        "opis": "Dowiązania symboliczne długości 0..1500 (granica 59/60 B, 2-blokowe, ASan)",
        "obraz": img,
        "lista": b.expected_ext2list(),
        "uzyte_bloki": len(b.used_blocks),
        "uzyte_wezly": len(b.used_inodes),
        "sondy": sondy,
        "unit_args": unit_args,
    }


def build_suite_katalogi(tmp: pathlib.Path) -> dict:
    img = tmp / "katalogi.img"
    b = Ext2ImageBuilder(blocks_per_group=2048, inodes_per_group=512, block_count=2049)

    # 1. Pusty katalog
    ino_empty_dir = b.alloc_inode()
    b.write_directory(ino_empty_dir, EXT2_ROOTINO, [], nlink=2)

    # 2. Katalog ze skasowanymi wpisami (początek, środek, koniec) + kolizje prefiksów
    ino_prefix_dir = b.alloc_inode()
    ino_a, _ = b.create_regular_file(1, {0: b"a" + b"\x00" * (BLKSIZE - 1)})
    ino_aa, _ = b.create_regular_file(2, {0: b"aa" + b"\x00" * (BLKSIZE - 2)})
    ino_aaa, _ = b.create_regular_file(3, {0: b"aaa" + b"\x00" * (BLKSIZE - 3)})
    ino_plik, _ = b.create_regular_file(4, {0: b"plik" + b"\x00" * (BLKSIZE - 4)})
    ino_plik20, _ = b.create_regular_file(6, {0: b"plik20" + b"\x00" * (BLKSIZE - 6)})
    prefix_entries = [
        (0, "skasowany_poczatek", EXT2_FT_REG),
        (ino_a, "a", EXT2_FT_REG),
        (0, "skasowany_srodek_1", EXT2_FT_REG),
        (0, "skasowany_srodek_2", EXT2_FT_REG),
        (ino_aa, "aa", EXT2_FT_REG),
        (ino_aaa, "aaa", EXT2_FT_REG),
        (ino_plik, "plik", EXT2_FT_REG),
        (ino_plik20, "plik20", EXT2_FT_REG),
        (0, "skasowany_koniec", EXT2_FT_REG),
    ]
    b.write_directory(ino_prefix_dir, EXT2_ROOTINO, prefix_entries, nlink=2)

    # 3. Katalog z nazwą 255-bajtową (EXT2_MAXNAMLEN)
    ino_longname_dir = b.alloc_inode()
    longname = "L" + ("z" * 253) + "E"
    assert len(longname) == 255
    ino_longname, _ = b.create_regular_file(7, {0: b"maxname" + b"\x00" * (BLKSIZE - 7)})
    b.write_directory(ino_longname_dir, EXT2_ROOTINO,
                      [(ino_longname, longname, EXT2_FT_REG)], nlink=2)

    # 4. Katalog w stylu HTree / dir_index:
    #    blok 0: "." (reclen=12) + ".." (reclen=1012 z niezerowym paddingiem dx_root)
    #    blok 1: blok węzła indeksu (de_ino=0, de_reclen=1024, niezerowe bajty dx_node)
    #    blok 2: wpisy liści
    ino_htree_dir = b.alloc_inode()
    ino_htree_leaf, _ = b.create_regular_file(
        11, {0: b"htree-leaf!" + b"\x00" * (BLKSIZE - 11)}
    )
    ino_htree_leaf2, _ = b.create_regular_file(
        12, {0: b"htree-leaf2!" + b"\x00" * (BLKSIZE - 12)}
    )
    blk0 = bytearray(BLKSIZE)
    struct.pack_into("<IHBB", blk0, 0, ino_htree_dir, 12, 1, EXT2_FT_DIR)
    blk0[8:9] = b"."
    struct.pack_into("<IHBB", blk0, 12, EXT2_ROOTINO, BLKSIZE - 12, 2, EXT2_FT_DIR)
    blk0[20:22] = b".."
    blk0[24:64] = b"\xAB" * 40  # symulacja dx_root_info w paddingu ".."

    blk1 = bytearray(BLKSIZE)
    struct.pack_into("<IHBB", blk1, 0, 0, BLKSIZE, 0, 0)
    blk1[8:64] = b"\xCD" * 56  # symulacja dx_node

    htree_leaf_entries = [
        (0, "usuniety_w_lisciu", EXT2_FT_REG),
        (ino_htree_leaf, "po_indeksie.txt", EXT2_FT_REG),
        (ino_htree_leaf2, "drugi_lisc.txt", EXT2_FT_REG),
    ]
    leaf_blocks = pack_dir_entries(htree_leaf_entries)
    b.write_directory(
        ino_htree_dir, EXT2_ROOTINO, htree_leaf_entries,
        raw_blocks=[bytes(blk0), bytes(blk1)] + leaf_blocks, nlink=2,
    )

    # 5. Duży katalog (>12 bloków -> korzysta z bloku 1x pośredniego katalogu!)
    ino_big_dir = b.alloc_inode()
    big_entries: list[tuple[int, str, int]] = []
    # ~215 długich nazw (~64 B każda -> 16 wpisów na blok -> ~14-15 bloków > 12!)
    for i in range(215):
        if i in (0, 50, 100, 150, 210):
            big_entries.append((0, f"usuniety_{i:03d}_bardzo_dluga_nazwa_w_katalogu.txt",
                                EXT2_FT_REG))
            if i == 100:
                big_entries.append((0, "usuniety_srodek.txt", EXT2_FT_REG))
            continue
        f_ino, _ = b.create_regular_file(
            4, {0: struct.pack("<I", i) + b"\x00" * (BLKSIZE - 4)}
        )
        big_entries.append((
            f_ino, f"wpis_{i:03d}_dluga_nazwa_wypelniajaca_wiele_blokow.txt",
            EXT2_FT_REG
        ))
    ino_big_last, _ = b.create_regular_file(
        8, {0: b"indirect" + b"\x00" * (BLKSIZE - 8)}
    )
    big_entries.append((ino_big_last, "ostatni_w_posrednim.txt", EXT2_FT_REG))
    b.write_directory(ino_big_dir, EXT2_ROOTINO, big_entries, nlink=2)
    assert b.inode_meta[ino_big_dir]["size"] > EXT2_NDADDR * BLKSIZE, (
        "duzy_katalog musi przekroczyć 12 bloków bezpośrednich!"
    )

    ino_lnk = b.create_symlink("prefiksy/plik")
    root_entries = [
        (ino_empty_dir, "pusty_katalog", EXT2_FT_DIR),
        (ino_prefix_dir, "prefiksy", EXT2_FT_DIR),
        (ino_longname_dir, "dluga_nazwa", EXT2_FT_DIR),
        (ino_htree_dir, "htree", EXT2_FT_DIR),
        (ino_big_dir, "duzy_katalog", EXT2_FT_DIR),
        (ino_lnk, "link_do_pliku", EXT2_FT_SYMLINK),
    ]
    b.write_directory(EXT2_ROOTINO, EXT2_ROOTINO, root_entries, nlink=7)
    b.finalize(img)

    sondy = [
        {"polecenie": "ls /pusty_katalog", "wynik": b.expected_ls(ino_empty_dir)},
        {"polecenie": "ls /prefiksy", "wynik": b.expected_ls(ino_prefix_dir)},
        {"polecenie": "ls /htree", "wynik": b.expected_ls(ino_htree_dir)},
        {"polecenie": f"namei /dluga_nazwa/{longname}",
         "wynik": f"{ino_longname}\n"},
        {"polecenie": "namei /duzy_katalog/ostatni_w_posrednim.txt",
         "wynik": f"{ino_big_last}\n"},
        {"polecenie": "namei /duzy_katalog/usuniety_srodek.txt",
         "wynik": "ERROR: No such file or directory!\n"},
        {"polecenie": "namei /prefiksy/plik2",
         "wynik": "ERROR: No such file or directory!\n"},
        {"polecenie": "namei /prefiksy/a/podplik",
         "wynik": "ERROR: Not a directory!\n"},
        {"polecenie": "ls /prefiksy/a",
         "wynik": "ERROR: Not a directory!\n"},
        {"polecenie": "cd /htree", "wynik": ""},
        {"polecenie": "namei po_indeksie.txt", "wynik": f"{ino_htree_leaf}\n"},
        {"polecenie": "cd /", "wynik": ""},
    ]
    unit_args = {
        "ino_empty_dir": ino_empty_dir,
        "ino_prefix_dir": ino_prefix_dir,
        "ino_a": ino_a,
        "ino_aa": ino_aa,
        "ino_aaa": ino_aaa,
        "ino_plik": ino_plik,
        "ino_plik20": ino_plik20,
        "ino_longname_dir": ino_longname_dir,
        "ino_longname": ino_longname,
        "ino_htree_dir": ino_htree_dir,
        "ino_htree_leaf": ino_htree_leaf,
        "ino_big_dir": ino_big_dir,
        "ino_big_last": ino_big_last,
        "big_dir_count": len(b.dir_entries[ino_big_dir]),
        "ino_lnk": ino_lnk,
        "free_ino": b.free_inodes[0][0],
    }
    return {
        "nazwa": "katalogi",
        "opis": "Duży katalog (>12 bloków), HTree/dir_index, skasowane wpisy, nazwa 255 B",
        "obraz": img,
        "lista": b.expected_ext2list(),
        "uzyte_bloki": len(b.used_blocks),
        "uzyte_wezly": len(b.used_inodes),
        "sondy": sondy,
        "unit_args": unit_args,
    }


def build_suite_wiele_grup(tmp: pathlib.Path) -> dict:
    img = tmp / "wiele_grup.img"
    # 40 grup: 39 pełnych po 512 bloków + 1 niepełna (217 bloków)
    # GDT ma 40 * 32 = 1280 B -> rozciąga się na 2 bloki (blok 2 i blok 3)!
    bpg = 512
    ipg = 64
    block_count = 1 + 39 * bpg + 217  # 20186
    b = Ext2ImageBuilder(blocks_per_group=bpg, inodes_per_group=ipg,
                         block_count=block_count)
    assert b.num_groups == 40
    assert b.gdt_blocks == 2

    # Plik w grupie 0 + twarde dowiązanie w grupie 33
    ino_hard, _ = b.create_regular_file(
        300, {0: make_pattern_block(4, 0)}, nlink=2, group=0
    )

    # Plik w grupie 17
    ino_g17, _ = b.create_regular_file(
        1500, {0: make_pattern_block(4, 17), 1: make_pattern_block(4, 18)},
        group=17, uid=1000, gid=2000
    )

    # Katalog i plik w grupie 33 (wymaga poprawnego wczytania 2. bloku GDT!)
    ino_dir_g33 = b.alloc_inode(group=33)
    ino_g33, pmap_g33 = b.create_regular_file(
        2048, {0: make_pattern_block(4, 33), 1: make_pattern_block(4, 34)},
        group=33
    )
    b.write_directory(ino_dir_g33, EXT2_ROOTINO, [
        (ino_g33, "plik_grupa_33.bin", EXT2_FT_REG),
        (ino_hard, "twardy_w_g33.bin", EXT2_FT_REG),
    ], nlink=2, group=33)

    # Plik w niepełnej ostatniej grupie 39 z:
    # - OSTATNIM możliwym numerem i-węzła (ino == inode_count == 2560),
    # - OSTATNIM możliwym blokiem danych (blk == block_count - 1 == 20185),
    # - UID/GID > 65535 (testuje i_uid_high / i_gid_high!).
    exp_uid = (2 << 16) | 1000   # 132072
    exp_gid = (3 << 16) | 2000   # 198608
    last_ino = b.inode_count
    last_blk = b.block_count - 1
    ino_last, pmap_last = b.create_regular_file(
        777, {0: make_pattern_block(4, 39)},
        uid=exp_uid, gid=exp_gid,
        specific_ino=last_ino, specific_phys={0: last_blk},
    )

    # Wszystkie pozostałe typy plików (FIFO, CHR, BLK, SOCK, SYMLINK) w różnych grupach
    ino_spec_dir = b.alloc_inode(group=35)
    ino_fifo = b.create_special(EXT2_IFIFO | 0o664, group=35)
    ino_chr = b.create_special(EXT2_IFCHR | 0o600, group=36)
    ino_blk = b.create_special(EXT2_IFBLK | 0o660, group=37)
    ino_sock = b.create_special(EXT2_IFSOCK | 0o775, group=38)
    ino_sym = b.create_symlink("../grupa33/plik_grupa_33.bin", group=39)
    b.write_directory(ino_spec_dir, EXT2_ROOTINO, [
        (ino_fifo, "kolejka", EXT2_FT_FIFO),
        (ino_chr, "znakowe", EXT2_FT_CHRDEV),
        (ino_blk, "blokowe", EXT2_FT_BLKDEV),
        (ino_sock, "gniazdo", EXT2_FT_SOCK),
        (ino_sym, "link", EXT2_FT_SYMLINK),
    ], nlink=2, group=35)

    root_entries = [
        (ino_hard, "twardy_w_g0.bin", EXT2_FT_REG),
        (ino_g17, "plik_g17.bin", EXT2_FT_REG),
        (ino_dir_g33, "grupa33", EXT2_FT_DIR),
        (ino_last, "ostatnia_grupa39.bin", EXT2_FT_REG),
        (ino_spec_dir, "specjalne", EXT2_FT_DIR),
    ]
    b.write_directory(EXT2_ROOTINO, EXT2_ROOTINO, root_entries, nlink=4)
    b.finalize(img)

    blk_g33_used = pmap_g33[0]
    blk_g33_free = b.free_blocks[33][0]
    blk_last_free = b.free_blocks[39][0]
    ino_g33_free = b.free_inodes[33][0]
    ino_last_free = b.free_inodes[39][0]

    sondy = [
        {"polecenie": "stat /ostatnia_grupa39.bin",
         "wynik": b.expected_stat(ino_last)},
        {"polecenie": "ls /specjalne",
         "wynik": b.expected_ls(ino_spec_dir)},
        {"polecenie": "readlink /specjalne/link",
         "wynik": "/specjalne/link -> ../grupa33/plik_grupa_33.bin\n"},
        {"polecenie": "md5 /grupa33/plik_grupa_33.bin",
         "wynik": b.inode_meta[ino_g33]["md5"] + "\n"},
        {"polecenie": "md5 /ostatnia_grupa39.bin",
         "wynik": b.inode_meta[ino_last]["md5"] + "\n"},
        {"polecenie": "testb 0", "wynik": "ERROR: Invalid argument!\n"},
        {"polecenie": "testb 1", "wynik": "block 1 is used\n"},
        {"polecenie": f"testb {blk_g33_used}",
         "wynik": f"block {blk_g33_used} is used\n"},
        {"polecenie": f"testb {blk_g33_free}",
         "wynik": f"block {blk_g33_free} is free\n"},
        {"polecenie": f"testb {last_blk}",
         "wynik": f"block {last_blk} is used\n"},
        {"polecenie": f"testb {blk_last_free}",
         "wynik": f"block {blk_last_free} is free\n"},
        {"polecenie": f"testb {block_count}",
         "wynik": "ERROR: Invalid argument!\n"},
        {"polecenie": "testi 0", "wynik": "ERROR: Invalid argument!\n"},
        {"polecenie": f"testi {ino_g33}",
         "wynik": f"i-node {ino_g33} is used\n"},
        {"polecenie": f"testi {ino_g33_free}",
         "wynik": f"i-node {ino_g33_free} is free\n"},
        {"polecenie": f"testi {last_ino}",
         "wynik": f"i-node {last_ino} is used\n"},
        {"polecenie": f"testi {b.inode_count + 1}",
         "wynik": "ERROR: Invalid argument!\n"},
    ]
    unit_args = {
        "block_count": block_count,
        "inode_count": b.inode_count,
        "bpg": bpg,
        "ipg": ipg,
        "blk_g33_used": blk_g33_used,
        "blk_g33_free": blk_g33_free,
        "blk_last_used": last_blk,
        "blk_last_free": blk_last_free,
        "ino_g33_used": ino_g33,
        "ino_g33_free": ino_g33_free,
        "ino_last_used": last_ino,
        "ino_last_free": ino_last_free,
        "ino_high_ids": ino_last,
        "exp_uid": exp_uid,
        "exp_gid": exp_gid,
    }
    return {
        "nazwa": "wiele_grup",
        "opis": "40 grup bloków (GDT w 2 blokach), niepełna ostatnia grupa, uid/gid > 65535",
        "obraz": img,
        "lista": b.expected_ext2list(),
        "uzyte_bloki": len(b.used_blocks),
        "uzyte_wezly": len(b.used_inodes),
        "sondy": sondy,
        "unit_args": unit_args,
    }


def build_suite_duzy_64bit(tmp: pathlib.Path) -> dict:
    """Obraz z plikiem rzadkim > 4 GiB (bez ext2list, bo MD5 z 4 GiB trwałoby długo)."""
    img = tmp / "duzy_64bit.img"
    b = Ext2ImageBuilder(blocks_per_group=512, inodes_per_group=64, block_count=513)

    idx_over4g = 4194304  # 4 GiB / 1024 B (w 3x pośrednich!)
    size64 = (1 << 32) + 500  # 4294967796 B
    bmap64 = {0: make_pattern_block(5, 0), idx_over4g: make_pattern_block(5, idx_over4g)}
    ino_big64, pmap64 = b.create_regular_file(size64, bmap64, compute_md5=False)

    # Katalog z niezerowym i_size_high (w ext2 rev 1 to pole i_dir_acl, NIE rozmiar!)
    ino_dir_acl = b.alloc_inode()
    b.write_directory(ino_dir_acl, EXT2_ROOTINO, [], nlink=2,
                      i_size_high_override=0x1234)

    b.write_directory(EXT2_ROOTINO, EXT2_ROOTINO, [
        (ino_big64, "ponad_4gb.bin", EXT2_FT_REG),
        (ino_dir_acl, "kat_z_acl", EXT2_FT_DIR),
    ], nlink=3)
    b.finalize(img)

    slice_pos = idx_over4g * BLKSIZE - 16
    sondy = [
        {"polecenie": "stat /ponad_4gb.bin", "wynik": b.expected_stat(ino_big64)},
        {"polecenie": "stat /kat_z_acl", "wynik": b.expected_stat(ino_dir_acl)},
        {"polecenie": f"md5 /ponad_4gb.bin {slice_pos} 64",
         "wynik": sparse_slice_md5(bmap64, slice_pos, 64) + "\n"},
    ]
    unit_args = {
        "ino_big64": ino_big64,
        "exp_size64": size64,
        "idx_over4g": idx_over4g,
        "blk_over4g": pmap64[idx_over4g],
        "ino_dir_acl": ino_dir_acl,
    }
    return {
        "nazwa": "duzy_64bit",
        "opis": "64-bitowy rozmiar pliku (>4 GiB, i_size_high) oraz i_dir_acl w katalogu",
        "obraz": img,
        "lista": None,  # pomijamy ext2list (hashowanie 4 GiB)
        "sondy": sondy,
        "unit_args": unit_args,
    }


def build_suite_reclen_zero(tmp: pathlib.Path) -> dict:
    """Obraz z uszkodzonym wpisem katalogu (de_reclen == 0) – test na brak pętli."""
    img = tmp / "reclen_zero.img"
    b = Ext2ImageBuilder(blocks_per_group=256, inodes_per_group=32, block_count=257)
    ino_broken = b.alloc_inode()
    ino_ok, _ = b.create_regular_file(2, {0: b"ok" + b"\x00" * (BLKSIZE - 2)})

    blk = bytearray(BLKSIZE)
    pos = 0
    struct.pack_into("<IHBB", blk, pos, ino_broken, 12, 1, EXT2_FT_DIR)
    blk[pos + 8:pos + 9] = b"."
    pos += 12
    struct.pack_into("<IHBB", blk, pos, EXT2_ROOTINO, 12, 2, EXT2_FT_DIR)
    blk[pos + 8:pos + 10] = b".."
    pos += 12
    struct.pack_into("<IHBB", blk, pos, ino_ok, 16, 6, EXT2_FT_REG)
    blk[pos + 8:pos + 14] = b"ok.txt"
    pos += 16
    # Kolejny wpis ma de_reclen == 0 -> readdir musi przerwać i zwrócić 0!
    struct.pack_into("<IHBB", blk, pos, 0, 0, 0, 0)

    b.write_directory(ino_broken, EXT2_ROOTINO, [(ino_ok, "ok.txt", EXT2_FT_REG)],
                      raw_blocks=[bytes(blk)], nlink=2)
    b.write_directory(EXT2_ROOTINO, EXT2_ROOTINO,
                      [(ino_broken, "uszkodzony", EXT2_FT_DIR)], nlink=3)
    b.finalize(img)

    return {
        "nazwa": "reclen_zero",
        "opis": "Ochrona przed nieskończoną pętlą przy de_reclen == 0 w ext2_readdir",
        "obraz": img,
        "lista": None,
        "sondy": None,
        "unit_args": {"ino_broken": ino_broken},
    }


# ---------------------------------------------------------------------------
# Uruchamianie testów
# ---------------------------------------------------------------------------

def uruchom(argv: list[str], stdin: bytes | None, limit: float) -> et.Uruchomienie:
    return et.uruchom_lokalnie(argv, stdin, limit, cwd=str(REPO))


def pokaz(wynik: et.Wynik) -> None:
    znak = f"{ZIELONY}OK{RESET}" if wynik.ok else f"{CZERWONY}BŁĄD{RESET}"
    print(f"  [{znak}] {wynik.nazwa} ({wynik.czas:.2f} s)")
    for k in wynik.komunikaty:
        print(f"         {k}")


def compile_unit_tests(out_bin: pathlib.Path) -> et.Wynik:
    cmd = [
        "gcc", "-std=gnu11", "-fsanitize=address", "-g", "-Og",
        "-Wall", "-Wextra", "-Werror", "-DSTUDENT",
        "-I.", str(KATALOG / "unit_tests.c"), "ext2fs.o",
        "-o", str(out_bin),
    ]
    ur = uruchom(cmd, None, 30.0)
    if ur.kod == 0:
        return et.Wynik("kompilacja unit_tests.c (z ext2fs.o)", True, [], ur.czas)
    return et.Wynik(
        "kompilacja unit_tests.c (z ext2fs.o)",
        False,
        et.opisz_awarie(ur, "gcc"),
        ur.czas,
    )


def run_unit_suite(unit_bin: pathlib.Path, suite: dict) -> et.Wynik:
    argv = [str(unit_bin), suite["nazwa"], str(suite["obraz"])]
    for k, v in suite["unit_args"].items():
        argv.append(f"{k}={v}")
    ur = uruchom(argv, None, 30.0)
    kom = et.opisz_awarie(ur, "unit_tests")
    if ur.kod == 0 and ur.stdout.strip():
        pass
    elif ur.stderr.strip() and not kom:
        kom = et.skrot(ur.stderr, maks_linii=25)
    nazwa = f"{suite['nazwa']}: testy jednostkowe C (API + ASan)"
    if not kom and ur.stdout.strip():
        nazwa += f" [{ur.stdout.strip()}]"
    return et.Wynik(nazwa, not kom, kom, ur.czas)


def check_debug_macro() -> et.Wynik:
    src = (REPO / "ext2fs.c").read_text(encoding="utf-8", errors="replace")
    has_debug = bool(re.search(r"^\s*#\s*define\s+DEBUG\b", src, re.M))
    if has_debug:
        return et.Wynik(
            "ext2fs.c: brak aktywnego #define DEBUG",
            False,
            ["Znaleziono #define DEBUG w ext2fs.c – usuń je przed oddaniem!"],
        )
    return et.Wynik("ext2fs.c: brak aktywnego #define DEBUG", True, [])


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Dodatkowe testy brzegowe dla pracowni ext2."
    )
    ap.add_argument("-v", "--szczegoly", action="store_true",
                    help="pokaż wszystkie komunikaty o błędach")
    ap.add_argument("--tylko", metavar="NAZWA", action="append",
                    help="uruchom tylko wybrane zestawy (posrednie, dowiazania, "
                         "katalogi, wiele_grup, duzy_64bit, reclen_zero)")
    ap.add_argument("--keep-images", metavar="DIR",
                    help="zapisz wygenerowane obrazy .img w katalogu DIR")
    args = ap.parse_args()

    if args.szczegoly:
        et.MAKS_KOMUNIKATOW = 10 ** 9

    for prog in ("ext2list", "ext2test", "ext2fs.o"):
        if not (REPO / prog).is_file():
            print(f"{CZERWONY}Brak pliku {prog} – najpierw uruchom `make`.{RESET}")
            return 1

    print(f"{POGRUB}Dodatkowe testy brzegowe pracowni „System plików”{RESET}\n")
    wyniki: list[et.Wynik] = []

    w_dbg = check_debug_macro()
    pokaz(w_dbg)
    wyniki.append(w_dbg)

    builders = [
        ("posrednie", build_suite_posrednie),
        ("dowiazania", build_suite_dowiazania),
        ("katalogi", build_suite_katalogi),
        ("wiele_grup", build_suite_wiele_grup),
        ("duzy_64bit", build_suite_duzy_64bit),
        ("reclen_zero", build_suite_reclen_zero),
    ]

    with tempfile.TemporaryDirectory(prefix="ext2-extra-tests-") as t:
        tmp = pathlib.Path(t)
        img_dir = pathlib.Path(args.keep_images) if args.keep_images else tmp
        img_dir.mkdir(parents=True, exist_ok=True)

        unit_bin = tmp / "unit_tests"
        w_comp = compile_unit_tests(unit_bin)
        pokaz(w_comp)
        wyniki.append(w_comp)
        if not w_comp.ok:
            return 1

        for name, builder in builders:
            if args.tylko and name not in args.tylko:
                continue
            suite = builder(img_dir)
            print(f"\n{POGRUB}Zestaw „{suite['nazwa']}”{RESET}: {suite['opis']}")

            if suite["lista"] is not None:
                w_list = et.test_listy(
                    f"{name}: wydruk ext2list",
                    uruchom, "./ext2list", str(suite["obraz"]),
                    suite["lista"], suite["uzyte_bloki"], suite["uzyte_wezly"],
                )
                pokaz(w_list)
                wyniki.append(w_list)

            if suite["sondy"] is not None:
                w_sondy = et.test_sond(
                    f"{name}: polecenia ext2test",
                    uruchom, "./ext2test", str(suite["obraz"]),
                    suite["sondy"],
                )
                pokaz(w_sondy)
                wyniki.append(w_sondy)

            w_unit = run_unit_suite(unit_bin, suite)
            pokaz(w_unit)
            wyniki.append(w_unit)

            if not args.keep_images and suite["obraz"].exists():
                suite["obraz"].unlink()

    zaliczone = sum(w.ok for w in wyniki)
    print()
    if wyniki and zaliczone == len(wyniki):
        print(f"{ZIELONY}{POGRUB}Zaliczono wszystkie dodatkowe testy "
              f"({zaliczone}/{len(wyniki)})!{RESET}")
        return 0
    print(f"{CZERWONY}{POGRUB}Zaliczono {zaliczone}/{len(wyniki)} dodatkowych "
          f"testów.{RESET}")
    if not args.szczegoly:
        print("Pełne komunikaty: python3 moje_testy/run_extra_tests.py -v")
    return 1


if __name__ == "__main__":
    sys.exit(main())
