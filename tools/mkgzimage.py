#!/usr/bin/env python3
"""Repack a built shim boot.img into the form riva's LK actually accepts.

LK on this board will not take a raw (uncompressed) kernel with an appended
DTB table: QCDT v1/v3 come back as `dtb not found`, v2 and bare FDTs crash the
bootloader into QHSUSB_BULK. What it does take is the shape MIUI ships -- a
gzip'd kernel with Qualcomm's bare reference FDTs behind it, selected by the
kernel's own decompressor:

    [ gzip(kernel field) ][ 85 bare FDTs from the stock boot.img ][ padded ]

Measured on riva: `fastboot boot` answers OKAY and the shim runs, where every
table-based layout was rejected before it started.

  mkgzimage.py BUILT.img STOCK_BOOT.img OUT.img

BUILT.img supplies the shim (its whole kernel field), the ramdisk, the command
line, base and page size; STOCK_BOOT.img only supplies the FDT tail.
"""
import gzip
import struct
import sys
from pathlib import Path

HDR = struct.Struct('<8s10I16s512s32s1024s')


def header(blob):
    f = HDR.unpack_from(blob, 0)
    if f[0] != b'ANDROID!' or f[9] != 0:
        raise SystemExit('need an Android boot.img v0')
    return {'kernel_size': f[1], 'kernel_addr': f[2], 'ramdisk_size': f[3],
            'ramdisk_addr': f[4], 'second_size': f[5], 'second_addr': f[6],
            'tags_addr': f[7], 'page': f[8]}


def field(blob, h, which):
    """Return (bytes, size) of the kernel/ramdisk field, page aligned."""
    page, off = h['page'], h['page']
    ks, rs = h['kernel_size'], h['ramdisk_size']
    kend = off + (ks + page - 1) // page * page
    if which == 'kernel':
        return blob[off:off + ks], ks
    return blob[kend:kend + rs], rs


def fdt_tail(stock):
    """Qualcomm's bare FDT block: every blob tiles exactly to the field end."""
    h = header(stock)
    kernel = field(stock, h, 'kernel')[0]
    magic = b'\xd0\x0d\xfe\xed'
    end, start = len(kernel), None
    while True:
        at = kernel.rfind(magic, 0, end)
        if at < 0:
            break
        if struct.unpack_from('>I', kernel, at + 4)[0] != end - at:
            break
        start, end = at, at
    if start is None:
        raise SystemExit('stock image has no bare FDT block to copy')
    return kernel[start:]


def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__.strip().splitlines()[-1])
    built, stock = (Path(p).read_bytes() for p in sys.argv[1:3])
    h = header(built)
    page = h['page']
    shim = field(built, h, 'kernel')[0]
    ramdisk = field(built, h, 'ramdisk')[0]
    tail = fdt_tail(stock)
    packed = gzip.compress(shim, 9, mtime=0)
    kernel = packed + tail
    print(f'{sys.argv[1]}: shim {len(shim)} B -> gzip {len(packed)} B, '
          f'+ {len(tail)} B of stock FDTs = kernel field {len(kernel)} B')

    image = bytearray(built[:page])
    image += kernel + b'\0' * (-len(kernel) % page)
    struct.pack_into('<I', image, 8, len(kernel))
    image += ramdisk + b'\0' * (-len(ramdisk) % page)
    Path(sys.argv[3]).write_bytes(bytes(image))
    print(f'{sys.argv[3]}: {len(image)} B, ramdisk {len(ramdisk)} B at '
          f'{h["ramdisk_addr"]:#x}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
