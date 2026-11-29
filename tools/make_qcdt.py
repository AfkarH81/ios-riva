#!/usr/bin/env python3
"""Build the QCDT table a Qualcomm LK wants appended behind a boot image.

LK's appended-DTB path does not read the bare FDT block that MIUI leaves behind
its *compressed* kernel (riva ships 85 reference boards that way, decoded by the
kernel instead). For a non-compressed image -- the shim -- LK reads a table at
`kernel + dtb_offset`, expects the `QCDT` magic, and answers "dtb not found"
without one.

So the table has to be made, not extracted. The layout below is dtbTool's, not
a guess:

    header      "QCDT", version u32, count u32                     (12 bytes)
    entry       chipset, platform, [subtype, revNum,] [pmic0..3,]   (20/24/40)
                dtb_offset u32, dtb_size u32
    end marker  u32 0
    padding     to page size
    dtbs        each padded to page size, offsets page aligned

Entry size is implied by the version: v1 20, v2 24, v3 40 (v3 adds subtype and
four pmic ids). LK derives the stride from that version, which is why a table
with the right magic and the wrong stride is reported as "not found" rather
than crashing -- that is exactly what happened with a 40-byte entry labelled
v1.

  make_qcdt.py BOOT.img OUT.bin [--info] [--version 1|2|3] [--page 2048]
  make_qcdt.py --raw DTBS.bin OUT.bin [--info]
"""
import argparse
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_qcdt import FDT_MAGIC, boot_header, raw_dtb_run  # noqa: E402

QCDT_MAGIC = b'QCDT'
ENTRY_SIZE = {1: 20, 2: 24, 3: 40}


def root_props(blob):
    """Every root-node property of one FDT as {name: raw bytes}."""
    mag, total, off_struct, off_strings = struct.unpack_from('>4I', blob, 0)
    if mag != 0xd00dfeed or total > len(blob):
        raise ValueError('not an FDT')

    def name_at(o):
        return blob[o:blob.index(b'\0', o)].decode('latin-1')

    out, p = {}, off_struct
    while p < len(blob):
        tok = struct.unpack_from('>I', blob, p)[0]
        if tok == 1:
            if out or p != off_struct:
                return out
            p = (blob.index(b'\0', p + 4) + 1 + 3) & ~3
        elif tok == 3:
            plen, nameoff = struct.unpack_from('>II', blob, p + 4)
            out[name_at(off_strings + nameoff)] = blob[p + 12:p + 12 + plen]
            p += 12 + ((plen + 3) & ~3)
        elif tok == 4:
            p += 4
        else:
            return out
    return out


def pairs(raw):
    """Split an FDT property into consecutive (id, revision) pairs.

    Cells are big-endian: <00 00 01 2f 00 00 00 00> is platform 0x12f, revision
    0 -- MSM8917, i.e. 303, not 0x2f010000.
    """
    return [struct.unpack_from('>II', raw, i * 8) for i in range(len(raw) // 8)]


def quads(raw):
    """qcom,pmic-id as one row of four cells (dtbTool writes exactly four)."""
    cells = struct.unpack(f'>{len(raw) // 4}I', raw[:len(raw) // 4 * 4]) if raw else ()
    return [cells[i:i + 4] for i in range(0, len(cells), 4)]


def chips(blob):
    """The (chipset, platform, subtype, rev, pmic) rows one FDT claims."""
    props = root_props(blob)
    msm = pairs(props.get('qcom,msm-id', b''))
    board = pairs(props.get('qcom,board-id', b''))
    pmic = quads(props.get('qcom,pmic-id', b'')) or [(0, 0, 0, 0)]
    return [(chipset, platform, subtype, rev, row)
            for chipset, rev in msm
            for platform, subtype in board
            for row in pmic]


def build(blobs, version=3, page=2048):
    """Return (table, rows) in dtbTool's on-disk order."""
    seen, rows = {}, []
    for blob in blobs:
        for row in chips(blob):
            key = (row[0], row[1], row[2], row[3], row[4])
            if key in seen:
                continue
            seen[key] = blob
            rows.append((row, blob))
    if not rows:
        raise SystemExit('no FDT carried a usable qcom,msm-id/qcom,board-id pair')
    rows.sort(key=lambda r: (r[0][0], r[0][1], r[0][2], r[0][3], r[0][4]))

    entry_size = ENTRY_SIZE[version]
    first = 12 + entry_size * len(rows) + 4          # header, entries, end marker
    first += (-first) % page                          # page align the DTB area

    table = bytearray(struct.pack('<4sII', QCDT_MAGIC, version, len(rows)))
    body, offsets = bytearray(), {}
    at = first
    for row, blob in rows:
        if id(blob) not in offsets:
            offsets[id(blob)] = at
            padded = len(blob) + (-len(blob) % page)
            body += blob + b'\0' * (padded - len(blob))
            at += padded
        chipset, platform, subtype, rev, pmic = row
        entry = struct.pack('<II', chipset, platform)
        if version >= 2:
            entry += struct.pack('<I', subtype)
        entry += struct.pack('<I', rev)
        if version >= 3:
            entry += struct.pack('<4I', *pmic)
        entry += struct.pack('<II', offsets[id(blob)], len(blob))
        assert len(entry) == entry_size, (len(entry), entry_size)
        table += entry
    table += struct.pack('<I', 0)                     # end of table indicator
    table += b'\0' * ((-len(table)) % page)
    assert len(table) == first, (len(table), first)
    return bytes(table + body), rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('source')
    ap.add_argument('out', nargs='?')
    ap.add_argument('--raw', action='store_true', help='source is a bare FDT block')
    ap.add_argument('--info', action='store_true', help='describe only, write nothing')
    ap.add_argument('--version', type=int, default=3, choices=(1, 2, 3))
    ap.add_argument('--page', type=int, default=2048)
    a = ap.parse_args()

    blob = open(a.source, 'rb').read()
    if a.raw:
        block, where = blob, a.source
    else:
        page, koff, ksize, _v = boot_header(blob)
        block, where = blob[koff:koff + ksize], f'{a.source} kernel field'
    start, count = raw_dtb_run(block)
    if not count:
        raise SystemExit(f'{where}: no bare FDT block to build a table from')
    blobs, p = [], start
    while p < len(block):
        size = struct.unpack_from('>I', block, p + 4)[0]
        blobs.append(block[p:p + size])
        p += size
    print(f'{where}: {count} FDTs at +{start:#x}, {len(block) - start} bytes')

    table, rows = build(blobs, a.version, a.page)
    untis = len({id(b) for _r, b in rows})
    print(f'QCDT v{a.version}: {len(rows)} entries of {ENTRY_SIZE[a.version]} bytes, '
          f'{untis} distinct FDTs, {len(table)} bytes total')
    for row, b in rows[:3]:
        if row[1] != 0x1000b:
            continue
        compat = root_props(b).get('compatible', b'').split(b'\0')[0].decode('latin-1')
        print(f'  chipset={row[0]:#x} platform={row[1]:#x} subtype={row[2]:#x} '
              f'rev={row[3]:#x} pmic={row[4]} {compat} ({len(b)} B)')
    if a.info:
        return 0
    if not a.out:
        raise SystemExit('need an output path (or --info)')
    Path(a.out).write_bytes(table)
    print(f'wrote {a.out}: {len(table)} bytes')
    return 0


if __name__ == '__main__':
    sys.exit(main())
