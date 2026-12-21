# riva partition tools v2

Public TWRP zips for the Redmi 5A **riva** (16 GB):

- `riva-repartition-100M-v2.zip` — generic, two-stage repartition
  (system 3 GiB → 100 MiB, userdata 13.075 GiB). Reads the target phone's own
  `p26..p47` and saves them to the external microSD before moving them.
- `riva-restore-pabrik-parts-v2.zip` — factory restore part 2. Restores the
  user's own moved partitions from that microSD backup after the stock
  fastboot flash, then formats userdata.

**No device-unique partition images are included.** The zips contain only
scripts, generic GPT tables generated from `riva-gpt.json`, and the READMEs.
The backup used by the restore zip is made from the user's own phone and kept
on the external microSD card.

See [RELEASE-NOTES.md](RELEASE-NOTES.md) for the complete public step-by-step
guide.

## Firmware version

These tools do not include stock firmware. Use a stock fastboot ROM for riva
that matches the phone and preferably the currently installed firmware.

- The stock GPT layout used here is based on the MIUI 10.1.1.0 / Android 7.1
  riva fastboot ROM; the repartitioner checks the current GPT and refuses
  unknown tables.
- MIUI 11 partition-layout compatibility has not been verified.
- Do not downgrade a MIUI 11 phone to MIUI 10.1.1.0 just to use these tools;
  older bootloader/firmware can be rejected by anti-rollback protection or
  leave the phone unbootable.

## Requirements

- Redmi 5A riva, 16 GB, stock partition table (30,535,680 sectors).
- A writable external microSD card mounted at `/sdcard1` (or `/external_sd`)
  with at least 200 MB free.
- TWRP with `unzip`, `sha256sum`, `dd`, `blockdev`, `mke2fs`, `getprop`.
- Disable TWRP zip signature verification (the zips are unsigned).

## Flow

1. Sideload the repartition zip in TWRP. Stage 1 creates
   `/sdcard1/riva-ios16/riva-unique-p26-p47.bin` (+ `.sha256`), copies it to
   the new offsets and writes the new GPT.
2. Reboot to bootloader, `fastboot boot <twrp-riva.img>`, and sideload the same
   repartition zip for stage 2. It verifies the microSD backup and formats
   system/cache/cust/userdata.
3. For factory restore, flash the stock fastboot firmware with
   `flash_all_except_data_storage.sh` (never `flash_all.sh` and never
   `flash/format userdata` first), boot TWRP, then sideload the restore zip.

Keep the microSD backup + `.sha256` together. It contains the phone's unique
data and must not be shared. If the card is missing or either file is missing
or corrupt, both tools stop before writing.

## Build

```sh
python3 tools/riva-partitions/build_release.py --out dist
```

The script generates stock/new primary and backup GPT tables from
`riva-gpt.json`, checks their pinned SHA-256 values, then builds both zips and
`SHA256SUMS.txt`. GitHub Releases are created by the tag-triggered workflow
`riva-partitions-release`.
