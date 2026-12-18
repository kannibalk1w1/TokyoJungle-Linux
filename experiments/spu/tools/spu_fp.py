#!/usr/bin/env python3
"""Runtime-equivalent SPU image sizing + FNV-1a-64 fingerprint.

Mirrors runtime/spu/spu_workload.c: spu_workload_fingerprint() and
spu_elf_image_size() (max of shoff+shnum*shentsize, PT end, non-NOBITS section end).
usage: spu_fp.py <file> [offset] [--elf | --size N]
"""
import struct, sys

def fnv1a64(b):
    h = 1469598103934665603
    for x in b:
        h ^= x
        h = (h * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h

def spu_elf_image_size(b, off=0, max_avail=2 * 1024 * 1024):
    img = b[off:off + max_avail]
    if img[:4] != b"\x7fELF" or img[4] != 1 or img[5] != 2:
        return 0
    phoff, shoff = struct.unpack_from(">II", img, 0x1C)
    phentsize, phnum, shentsize, shnum = struct.unpack_from(">HHHH", img, 0x2A)
    end = shoff + shnum * shentsize
    for k in range(phnum):
        po = phoff + k * phentsize
        if po + 0x14 > len(img): break
        p_offset, = struct.unpack_from(">I", img, po + 4)
        p_filesz, = struct.unpack_from(">I", img, po + 0x10)
        end = max(end, p_offset + p_filesz)
    for k in range(shnum):
        so = shoff + k * shentsize
        if so + 0x18 > len(img): break
        sh_type, = struct.unpack_from(">I", img, so + 4)
        sh_offset, sh_size = struct.unpack_from(">II", img, so + 0x10)
        if sh_type != 8:
            end = max(end, sh_offset + sh_size)
    return min(end, len(img))

if __name__ == "__main__":
    data = open(sys.argv[1], "rb").read()
    off = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0
    if "--size" in sys.argv:
        n = int(sys.argv[sys.argv.index("--size") + 1], 0)
    else:
        n = spu_elf_image_size(data, off)
    print(f"offset=0x{off:08X} size={n} fp=0x{fnv1a64(data[off:off+n]):016X}")
