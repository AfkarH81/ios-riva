#!/usr/bin/env python3
"""Extract the Qualcomm device-tree table (QCDT) from a stock Android boot.img.

LK/ABL does not read DTBs from the filesystem: it looks for a table appended to
the kernel image at `kernel_addr + image_size`. That is how the shim gets a
DTB for the board at all, so a port needs the *stock* table from the target's
own boot.img and not one built from a similar device.

  extract_qcdt.py BOOT.img OUT.bin [--info] [--pagesize N]

The table is found by its 'QCDT' magic, validated against its own entry list,
and copied verbatim from the magic to the end of the kernel field (LK expects
the trailing padding too).

Entry layout (little endian), after {magic[4], version u32, num_entries u32}:
  platform_id u32, variant_id u32, soc_rev u32, [pad], offset, size, id
The offset/size width and the padding differ between dtbTool generations, so
the layout is *detected*: a candidate is accepted only when every entry points
at a real FDT (0xd00dfeed) inside the table. Guessing one stride would silently
mis-parse boot images from the other generation.
"""
import argparse
import struct
import sys

QCDT_MAGIC = b'QCDT'
BOOT_MAGIC = b'ANDROID!'
FDT_MAGIC = b'\xd0\x0d\xfe\xed'
# dtbTool writes one stride per QCDT generation, and LK derives it from the
# version field exactly like this. A 40-byte table labelled v1 is why an
# earlier attempt came back as "dtb not found".
ENTRY_SIZE = {1: 20, 2: 24, 3: 40}


def boot_header(blob):
    """Return (page_size, kernel_offset, kernel_size, header_version)."""
    if blob[:8] != BOOT_MAGIC:
        raise SystemExit('not an Android boot image (magic mismatch)')
    kernel_size = struct.unpack_from('<I', blob, 8)[0]
    version = struct.unpack_from('<I', blob, 40)[0]
    if version >= 1:
        page_size = struct.unpack_from('<I', blob, 36)[0]
        if page_size not in (2048, 4096, 8192, 16384, 32768, 65536):
            raise SystemExit(f'implausible page size {page_size}')
    else:
        page_size = 2048
    if not 0 < page_size <= len(blob):
        raise SystemExit(f'page size {page_size} exceeds image size {len(blob)}')
    return page_size, page_size, kernel_size, version


FDT_MAGIC = b'\xd0\x0d\xfe\xed'

# (name, entry stride, where the offset/size pair lives in the entry)
LAYOUTS = (
	('64-bit aligned', 40, 16, '<QQ'),
	('64-bit packed', 36, 12, '<QQ'),
	('32-bit aligned', 32, 16, '<II'),
	('32-bit packed', 28, 12, '<II'),
)


def qcdt_entries(table):
	"""Parse a QCDT table written by dtbTool (v1/v2/v3) or raise.

	Entry stride comes from the version -- v1 20 bytes, v2 24, v3 40 (v3 adds a
	subtype and four pmic ids). Offsets are 32-bit and page aligned; every entry
	has to point at a real FDT, which is what makes a wrong stride detectable.
	"""
	if table[:4] != QCDT_MAGIC:
		raise ValueError('no QCDT magic')
	if len(table) < 12:
		raise ValueError('truncated header')
	version, count = struct.unpack_from('<II', table, 4)
	if version not in ENTRY_SIZE:
		raise ValueError(f'unsupported version {version}')
	stride = ENTRY_SIZE[version]
	if not 1 <= count <= 4096:
		raise ValueError(f'implausible entry count {count}')
	if 12 + stride * count + 4 > len(table):
		raise ValueError('entries run past the kernel field')
	out = []
	for i in range(count):
		base = 12 + i * stride
		chipset, platform = struct.unpack_from('<II', table, base)
		o = base + 8
		subtype = 0
		if version >= 2:
			subtype = struct.unpack_from('<I', table, o)[0]
			o += 4
		rev = struct.unpack_from('<I', table, o)[0]
		o += 4
		pmic = (0, 0, 0, 0)
		if version >= 3:
			pmic = struct.unpack_from('<4I', table, o)
			o += 16
		off, size = struct.unpack_from('<II', table, o)
		if size < 8 or off + size > len(table):
			raise ValueError(f'entry {i}: dtb {off:#x}+{size:#x} outside the table')
		if off < 12 + stride * count:
			raise ValueError(f'entry {i}: dtb offset {off:#x} inside the entries')
		if table[off:off + 4] != FDT_MAGIC:
			raise ValueError(f'entry {i}: no FDT magic at {off:#x}')
		out.append({'chipset': chipset, 'platform': platform, 'subtype': subtype,
		            'rev': rev, 'pmic': pmic, 'offset': off, 'size': size})
	return version, f'v{version}/{stride}B', out


def find_tables(kernel):
    """Yield (offset, blob) for every valid QCDT in a kernel field."""
    start = 0
    while True:
        at = kernel.find(QCDT_MAGIC, start)
        if at < 0:
            return
        blob = kernel[at:]
        try:
            qcdt_entries(blob)
        except ValueError:
            start = at + 1
            continue
        yield at, blob
        return


def raw_dtb_run(kernel):
    """Return (offset, count) for bare FDTs that tile up to the kernel end.

    MIUI appends Qualcomm's whole reference board set behind the compressed
    Image with no lookup table at all (riva: 85 blobs, 18 MiB of a 28 MiB kernel
    field). Each blob has to end exactly where the next begins, which is what
    distinguishes this layout from FDT magic that merely occurs inside
    compressed data.
    """
    end, count, start = len(kernel), 0, None
    while True:
        at = kernel.rfind(FDT_MAGIC, 0, end)
        if at < 0:
            break
        size = struct.unpack_from('>I', kernel, at + 4)[0]
        if size != end - at:
            break
        start, count, end = at, count + 1, at
    return start, count


def root_boards(fdt, limit=4):
    """Root-node 'compatible' strings of one bare FDT, best effort."""
    off_struct, off_strings = struct.unpack_from('>II', fdt, 8)

    def name_at(o):
        return fdt[o:fdt.index(b'\0', o)].decode('latin-1')

    p, depth = off_struct, 0
    while p < len(fdt):
        tok = struct.unpack_from('>I', fdt, p)[0]
        if tok == 1:
            depth += 1
            p = (fdt.index(b'\0', p + 4) + 1 + 3) & ~3
        elif tok == 2:
            depth -= 1
            p += 4
        elif tok == 3:
            plen, nameoff = struct.unpack_from('>II', fdt, p + 4)
            if depth == 1 and name_at(off_strings + nameoff) == 'compatible':
                raw = fdt[p + 12:p + 12 + plen]
                return [s.decode('latin-1') for s in raw.split(b'\0') if s][:limit]
            p += 12 + ((plen + 3) & ~3)
        elif tok == 4:
            p += 4
        else:
            break
    return []


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('boot_img')
    ap.add_argument('out', nargs='?')
    ap.add_argument('--info', action='store_true', help='describe only, write nothing')
    ap.add_argument('--pagesize', type=int, default=None,
                    help='override for v0 images that are not 2048-byte paged')
    a = ap.parse_args()

    blob = open(a.boot_img, 'rb').read()
    page, koff, ksize, version = boot_header(blob)
    if a.pagesize:
        page = a.pagesize
        koff = page
    if koff + ksize > len(blob):
        raise SystemExit(f'kernel field {ksize:#x} runs past the image')
    kernel = blob[koff:koff + ksize]
    print(f'{a.boot_img}: header v{version}, page {page}, '
          f'kernel {ksize} bytes at {koff:#x}')

    found = list(find_tables(kernel))
    if not found:
        start, count = raw_dtb_run(kernel)
        if count:
            total = len(kernel) - start
            size = struct.unpack_from('>I', kernel, start + 4)[0]
            boards = root_boards(kernel[start:start + size])
            raise SystemExit(
                'no QCDT table in the kernel field: this board appends bare FDTs '
                'behind the kernel instead\n'
                f'  {count} FDTs, {total} bytes, at kernel+{start:#x}, no lookup table\n'
                f'  first board(s): {", ".join(boards) or "?"}\n'
                '  Nothing here is appendable: on this board the shim image carries\n'
                '  no DTB table at all (see docs/riva-flash.md step 2).')
        raise SystemExit('no QCDT table and no appended FDTs in the kernel field: '
                         'this does not look like a stock Qualcomm boot image')
    if len(found) > 1:
        raise SystemExit(f'ambiguous: {len(found)} QCDT tables found')
    at, table = found[0]
    version_q, layout, entries = qcdt_entries(table)
    print(f'QCDT v{version_q} ({layout}) at kernel+{at:#x}, {len(entries)} DTBs, '
          f'{len(table)} bytes to end of kernel field')
    for i, e in enumerate(entries):
        print(f'  [{i}] chipset={e["chipset"]:#x} platform={e["platform"]:#x} '
              f'subtype={e["subtype"]:#x} rev={e["rev"]:#x} pmic={e["pmic"]} '
              f'dtb {e["offset"]:#x}+{e["size"]:#x}')
    if a.info:
        return
    if not a.out:
        raise SystemExit('need an output path (or --info)')
    with open(a.out, 'wb') as f:
        f.write(table)
    print(f'wrote {a.out}: {len(table)} bytes')


if __name__ == '__main__':
    sys.exit(main())
