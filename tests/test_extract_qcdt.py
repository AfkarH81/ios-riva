"""The stock-image DTB reader must explain both layouts it can meet.

santoni ships a QCDT table after the kernel; riva ships Qualcomm's bare
reference FDTs with no table at all. Mis-reporting the second one as a broken
image sent the riva port looking for a `dtbo` partition that does not exist.
"""
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'tools/extract_qcdt.py'
MKB = ROOT / 'tools/mkbootimg.py'
FDT_MAGIC = b'\xd0\x0d\xfe\xed'


def fdt(board):
    """Smallest useful FDT: a root node with one compatible string."""
    strings = b'compatible\0'
    compat = board.encode() + b'\0'
    nameoff = 0

    def pad4(b):
        return b + b'\0' * (-len(b) % 4)

    struct_block = b''.join([
        struct.pack('>I', 1), pad4(b'\0'),                  # BEGIN_NODE "", NUL padded
        struct.pack('>III', 3, len(compat), nameoff), pad4(compat),
        struct.pack('>I', 2),                               # END_NODE
        struct.pack('>I', 9),                               # END
    ])
    header_size = 40
    rsvmap = b'\0' * 16
    off_rsv = header_size
    off_struct = off_rsv + len(rsvmap)
    off_strings = off_struct + len(struct_block)
    total = off_strings + len(strings)
    head = struct.pack('>10I', 0xd00dfeed, total, off_struct, off_strings,
                       off_rsv, 17, 16, 0, len(strings), len(struct_block))
    return head + rsvmap + struct_block + strings


def boot_img(kernel, page=2048):
    def pages(n):
        return (n + page - 1) // page
    ramdisk = b'\x1f\x8b\x08\x00' + b'\0' * 60
    head = bytearray(page)
    struct.pack_into('<8s10I16s512s32s1024s', head, 0,
                     b'ANDROID!', len(kernel), 0x80008000,
                     len(ramdisk), 0x81000000, 0, 0x80f00000, 0x80000100,
                     page, 0, 0, b'', b'', b'\0' * 32, b'' * 1024)
    out = bytes(head) + kernel + b'\0' * (pages(len(kernel)) * page - len(kernel))
    out += ramdisk + b'\0' * (pages(len(ramdisk)) * page - len(ramdisk))
    return out


def run(img):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / 'boot.img'
        path.write_bytes(img)
        return subprocess.run([sys.executable, str(TOOL), str(path), '--info'],
                              capture_output=True, text=True)


class BareFdtLayout(unittest.TestCase):
    def test_reports_the_reference_block_instead_of_a_dtbo_guess(self):
        kernel = b'\x1f\x8b\x08\x00' + b'\x5a' * 4096
        kernel += fdt('qcom,msm8917-qrd-sku5') + fdt('qcom,msm8917-cdp')
        r = run(boot_img(kernel))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('2 FDTs', r.stderr)
        self.assertIn('qcom,msm8917-qrd-sku5', r.stderr)
        self.assertIn('no lookup table', r.stderr)
        self.assertNotIn('dtbo partition', r.stderr)

    def test_fdt_magic_inside_the_image_is_not_an_appended_block(self):
        # An FDT that ends before the kernel field does must not tile.
        kernel = b'\x1f\x8b\x08\x00' + fdt('qcom,msm8917-cdp') + b'\x5a' * 4096
        r = run(boot_img(kernel))
        self.assertEqual(r.returncode, 1)
        self.assertIn('does not look like a stock Qualcomm boot image', r.stderr)


if __name__ == '__main__':
    unittest.main()
