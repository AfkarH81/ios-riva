#!/usr/bin/env python3
"""Build the public riva repartition/restore zips.

No device-unique partition images are bundled. The GPT binaries are generated
from the text layout in riva-gpt.json, and the created zips contain only the
TWRP scripts, GPT tables, layout metadata and these README files.
"""
import argparse
import hashlib
import json
import struct
import tempfile
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ZERO34_SIZE = 32 * 1024 * 1024
UPDATER_SCRIPT = "# shell update-binary\n"


def make_entry(entry, kind):
    name = entry["name"].encode("utf-16le")
    if len(name) > 72:
        raise ValueError("partition name too long: " + entry["name"])
    return (
        bytes.fromhex(entry["type"])
        + bytes.fromhex(entry["unique"])
        + struct.pack("<QQQ", entry[kind + "_first"], entry[kind + "_last"], entry["attrs"])
        + name
        + b"\0" * (72 - len(name))
    )


def make_gpt(layout, kind, backup):
    entries = bytearray(layout["num_entries"] * layout["entry_size"])
    for entry in layout["entries"]:
        raw = make_entry(entry, kind)
        start = (entry["index"] - 1) * layout["entry_size"]
        entries[start:start + layout["entry_size"]] = raw
    entries_crc = zlib.crc32(entries) & 0xffffffff

    current = layout["backup_lba"] if backup else layout["primary_lba"]
    alternate = layout["primary_lba"] if backup else layout["backup_lba"]
    entry_lba = layout["entry_lba_backup"] if backup else layout["entry_lba_primary"]
    header = bytearray(92)
    struct.pack_into(
        "<8sIIIIQQQQ16sQIII",
        header,
        0,
        b"EFI PART",
        layout["revision"],
        92,
        0,
        0,
        current,
        alternate,
        layout["first_usable_lba"],
        layout["last_usable_lba"],
        bytes.fromhex(layout["disk_guid"]),
        entry_lba,
        layout["num_entries"],
        layout["entry_size"],
        entries_crc,
    )
    struct.pack_into("<I", header, 16, zlib.crc32(header) & 0xffffffff)

    if backup:
        data = bytearray(layout["backup_sectors"] * 512)
        data[:len(entries)] = entries
        data[-512:] = bytes(header) + b"\0" * (512 - len(header))
    else:
        data = bytearray(layout["primary_sectors"] * 512)
        data[:512] = bytes.fromhex(layout["protective_mbr"])
        data[512:604] = header
        data[1024:1024 + len(entries)] = entries
    return bytes(data)


def unique_parts_text(layout):
    lines = []
    offset = 0
    for entry in layout["entries"]:
        if 26 <= entry["index"] <= 47:
            size = entry["stock_last"] - entry["stock_first"] + 1
            lines.append(f"{entry['index']} {size} {offset}")
            offset += size
    if offset * 512 != 144515072:
        raise ValueError(f"unexpected p26..p47 size: {offset * 512}")
    return "\n".join(lines) + "\n"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def add_bytes(zf, name, data, mode=0o644):
    info = zipfile.ZipInfo(name)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = (mode & 0xFFFF) << 16
    zf.writestr(info, data)


def build_zip(path, files):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name, data, mode in files:
            add_bytes(zf, name, data, mode)
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "dist"))
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    layout = json.loads((ROOT / "riva-gpt.json").read_text())
    layout_env = (ROOT / "layout.env").read_bytes()
    unique_parts = unique_parts_text(layout).encode()
    zero34 = (sha256_bytes(b"\0" * ZERO34_SIZE) + "\n").encode()

    gpts = {
        "stock-primary.bin": make_gpt(layout, "stock", False),
        "stock-backup.bin": make_gpt(layout, "stock", True),
        "new-primary.bin": make_gpt(layout, "new", False),
        "new-backup.bin": make_gpt(layout, "new", True),
    }
    for name, expected in layout["expected_sha256"].items():
        if sha256_bytes(gpts[name]) != expected:
            raise SystemExit(f"generated GPT {name} does not match the pinned layout")

    updater_script = UPDATER_SCRIPT.encode()
    meta = "META-INF/com/google/android/"
    repart_update = (ROOT / "repartition" / "update-binary").read_bytes()
    repart_readme = (ROOT / "repartition" / "README.txt").read_bytes()
    restore_update = (ROOT / "restore" / "update-binary").read_bytes()
    restore_readme = (ROOT / "restore" / "README.txt").read_bytes()

    repart_zip = out / "riva-repartition-100M-v2.zip"
    repart_files = [
        (meta + "update-binary", repart_update, 0o755),
        (meta + "updater-script", updater_script, 0o644),
        ("gpt/stock-primary.bin", gpts["stock-primary.bin"], 0o644),
        ("gpt/stock-backup.bin", gpts["stock-backup.bin"], 0o644),
        ("gpt/new-primary.bin", gpts["new-primary.bin"], 0o644),
        ("gpt/new-backup.bin", gpts["new-backup.bin"], 0o644),
        ("layout.env", layout_env, 0o644),
        ("unique-parts.txt", unique_parts, 0o644),
        ("README.txt", repart_readme, 0o644),
    ]
    build_zip(repart_zip, repart_files)

    restore_zip = out / "riva-restore-pabrik-parts-v2.zip"
    restore_files = [
        (meta + "update-binary", restore_update, 0o755),
        (meta + "updater-script", updater_script, 0o644),
        ("gpt/stock-primary.bin", gpts["stock-primary.bin"], 0o644),
        ("gpt/stock-backup.bin", gpts["stock-backup.bin"], 0o644),
        ("layout.env", layout_env, 0o644),
        ("unique-parts.txt", unique_parts, 0o644),
        ("zero34.sha256", zero34, 0o644),
        ("README.txt", restore_readme, 0o644),
    ]
    build_zip(restore_zip, restore_files)

    # Public-safety guard: neither zip may carry partition images or a
    # device-specific manifest.
    for archive in (repart_zip, restore_zip):
        with zipfile.ZipFile(archive) as zf:
            names = zf.namelist()
            bad = [n for n in names if n.startswith("images/") or "manifest" in n]
            if bad:
                raise SystemExit(f"{archive.name} contains forbidden entries: {bad}")
            if zf.testzip() is not None:
                raise SystemExit(f"{archive.name} failed its zip CRC check")
            print(f"{archive.name}: {len(names)} entries, {archive.stat().st_size} bytes")

    sums = []
    for archive in (repart_zip, restore_zip):
        sums.append(f"{sha256_bytes(archive.read_bytes())}  {archive.name}\n")
    (out / "SHA256SUMS.txt").write_text("".join(sums))
    print((out / "SHA256SUMS.txt").read_text(), end="")


if __name__ == "__main__":
    main()
