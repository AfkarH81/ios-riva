# riva partition tools v2.0.0 — repartition + factory restore

Public TWRP tools for the **Redmi 5A "riva" (16 GB)**:

- `riva-repartition-100M-v2.zip` — changes the stock partition table to
  `system = 100 MiB`, `userdata = 13.075 GiB` so an iOS rootfs can live in
  `userdata`.
- `riva-restore-pabrik-parts-v2.zip` — factory-restore helper. Restores the
  stock partition table and the phone's own unique partitions after a stock
  fastboot firmware flash.
- `SHA256SUMS.txt` — SHA-256 checksums for both zips.

The zips contain **no firmware, ROM, iOS image, or device-unique partition
data** (IMEI/EFS/persist/keystore/etc.). They contain TWRP scripts, generic
GPT tables and README files. The backup described below is created from your
own phone and stays on your phone's microSD card.

---

## Before you start: firmware version

These tools do **not** include stock firmware. You supply a **stock fastboot
ROM for riva** that matches your phone — preferably the version already
installed or the latest official MIUI fastboot ROM for riva.

- The stock GPT layout used by these tools is based on the
  **MIUI 10.1.1.0 / Android 7.1** riva fastboot ROM. The repartitioner checks
  your phone's current GPT against that layout and stops if the table is
  unknown.
- **MIUI 11 compatibility of the partition layout has not been verified.**
  If your phone is on MIUI 11, use a MIUI 11 fastboot ROM for riva and verify
  that its partition layout matches before using these tools.
- **Do not downgrade a MIUI 11 phone to MIUI 10.1.1.0 just to use these
  tools.** Older bootloader/firmware may be rejected by anti-rollback
  protection or leave the phone unbootable. Use a stock fastboot ROM that
  matches your phone.
- If a stock fastboot ROM has changed your partition table, stop. Do not force
  the GPT check; the repartitioner is designed to refuse an unknown layout.

---

## Requirements

- Redmi 5A **riva**, 16 GB variant, stock partition table
  (30,535,680 sectors, 512-byte sectors).
- A writable **external microSD card** mounted in TWRP at `/sdcard1` (or
  `/external_sd`) with at least **200 MB free**. The backup is 144,515,072
  bytes (about 138 MiB), plus its `.sha256` file.
- TWRP with `unzip`, `sha256sum`, `dd`, `blockdev`, `mke2fs`, `getprop`,
  `cat`, `wc`.
- A PC with `adb` and `fastboot`, and a TWRP image for riva.
- Back up your Android data first. Repartitioning formats system, cache, cust
  and userdata.
- Disable **zip signature verification** in TWRP; these zips are unsigned.
- **Target only Redmi 5A riva.** Do not flash on Redmi 2 or any other device.

---

## What the two zips do

### `riva-repartition-100M-v2.zip`

Two stages, both run from TWRP:

**Stage 1 (stock GPT active)**

1. Checks the disk size and verifies the current GPT is the supported stock
   layout.
2. Reads this phone's own `p26..p47` partitions and saves them to the microSD
   card:
   - `/sdcard1/riva-ios16/riva-unique-p26-p47.bin`
   - `/sdcard1/riva-ios16/riva-unique-p26-p47.bin.sha256`
3. Verifies the backup size and hash.
4. Copies those partitions to their new offsets and writes the new GPT.
5. Exits with **"TAHAP 1 SELESAI"**. Do not boot Android/system here.

**Stage 2 (new GPT active)**

1. Verifies the new GPT and the microSD backup hashes.
2. Verifies `p26..p47` at the new offsets match the backup.
3. Formats:
   - system: 100 MiB
   - cache: 256 MiB
   - cust: 512 MiB
   - userdata: 13.075 GiB
4. Exits with **"TAHAP 2 SELESAI"**. The partitions are now ready for the iOS
   rootfs (the rootfs image is not part of this release).

The microSD backup contains this phone's unique data. It is not uploaded and
not included in the zip. Keep it private. When using the repartition zip, do
not remove the card.

### `riva-restore-pabrik-parts-v2.zip`

This is **factory-restore part 2**, not a full ROM. Run it only **after**
flashing the stock fastboot firmware with `flash_all_except_data_storage.sh`
from the stock MIUI fastboot ROM.

It:

1. Requires `system` to be back at 3 GiB, proving the stock fastboot ROM step
   has run.
2. Verifies the microSD backup exists and matches its `.sha256`.
3. Restores the user's own `p26..p33`, `p35..p36`, `p45..p47` from the backup
   to the stock offsets (persist, misc, keystore, config, oem, limits, mota,
   dip, syscfg, mcfg, apdp, msadp, dpo).
4. Zeros `p34` (mdtp), as the stock flash does.
5. Writes the live stock GPT with the full userdata size and original GUIDs.
6. Formats stock userdata when the kernel sees the full partition size.

It does **not** flash system, cust, cache, boot, recovery, modem or the
secure loaders p37..p44 — those come from the stock fastboot firmware. It does
not touch p1..p23 (IMEI/EFS/modemst/fsg/fsc/sec/devinfo) or the microSD card.

---

## Step-by-step A — Repartition

### A1. Prepare

1. Read the firmware-version warning above.
2. Back up your Android data; this operation wipes data partitions.
3. Copy `riva-repartition-100M-v2.zip` to your PC.
4. Insert a microSD card with at least 200 MB free.
5. Boot the phone into TWRP. With the phone in fastboot:
   ```sh
   fastboot -s <serial> boot <twrp-riva.img>
   ```
6. In TWRP, make sure the external SD card is mounted and writable. From the
   PC:
   ```sh
   adb shell 'ls -ld /sdcard1 /external_sd'
   ```
   Usually `/sdcard1` is the external card and `/sdcard` is internal storage.
7. Disable **Zip signature verification** in TWRP.

### A2. Stage 1 — backup and new GPT

From the PC:

```sh
adb sideload riva-repartition-100M-v2.zip
```

Wait for it to finish. Expected output includes **"TAHAP 1 SELESAI"**.
The script has now saved the backup to:
```text
/sdcard1/riva-ios16/riva-unique-p26-p47.bin
/sdcard1/riva-ios16/riva-unique-p26-p47.bin.sha256
```

Do not boot into Android. Reboot to the bootloader:

- TWRP menu: **Reboot → Bootloader**, or
- `adb reboot bootloader`

### A3. Stage 2 — format the new partitions

From the PC, with the phone in fastboot:

```sh
fastboot -s <serial> boot <twrp-riva.img>
```

When TWRP is running, sideload the **same** zip again:

```sh
adb sideload riva-repartition-100M-v2.zip
```

The script verifies the new GPT and the microSD backup, then formats
system/cache/cust/userdata. Expected output includes **"TAHAP 2 SELESAI"**.

### A4. After stage 2

The partition table is now ready for the iOS rootfs (not included in this
release). Keep the microSD card with its `riva-ios16` backup — the restore zip
needs it later.

---

## Step-by-step B — Factory restore

Prerequisites: the microSD backup from this phone, a stock fastboot ROM for
riva, TWRP for riva, and `adb`/`fastboot` on the PC.

### B1. Flash stock fastboot firmware

With the phone in fastboot, run the stock flash script from the MIUI fastboot
ROM:

```sh
# Linux / macOS
sh flash_all_except_data_storage.sh

# Windows
flash_all_except_data_storage.bat
```

The first step of that script writes the stock GPT, which makes `system` 3 GiB
again before `system.img` is flashed. This is why firmware flashing works even
though the repartitioned system partition was 100 MiB.

Use `flash_all_except_data_storage.*`. Do not use `flash_all.*` and do not
manually flash or format userdata before finishing the restore.

The phone may fail to boot Android at this point because the unique partitions
and full userdata layout have not been restored yet. That is expected; go
directly to TWRP.

### B2. Restore from the microSD backup

1. Boot TWRP:
   ```sh
   fastboot -s <serial> boot <twrp-riva.img>
   ```
2. Confirm the card is visible (`/sdcard1/riva-ios16` exists). Do not remove
   or reformat the card.
3. Sideload the restore zip:
   ```sh
   adb sideload riva-restore-pabrik-parts-v2.zip
   ```
4. The script verifies the backup and writes the unique partitions, mdtp and
   the stock GPT. If backup files are missing or hashes fail, it stops before
   writing anything.
5. If the output says the kernel is still using the old userdata size,
   reboot to recovery, boot TWRP again, and sideload the same restore zip a
   second time. The second pass formats userdata.
6. Reboot to Android after success.

---

## Safety rules

- **Never share the microSD backup file** (`riva-unique-p26-p47.bin`) or its
  contents. It contains your phone's unique identifiers/calibration/keys.
  Copy it to a safe place, but keep it private.
- Keep both the `.bin` and `.sha256` files together. The restore zip requires
  both.
- Do not delete/reformat the microSD card until restore is complete.
- Do not flash these zips on a different phone model.
- These tools do not include firmware, an Android ROM, or an iOS rootfs.
- Research software: use at your own risk. Keep a working fastboot/TWRP path
  before starting.

---

## Troubleshooting

| Message / symptom | Meaning and action |
| --- | --- |
| `microSD eksternal tidak terpasang/terbaca` | No writable external card at `/sdcard1`/`/external_sd`. Insert/mount a card with ≥200 MB free. |
| `gagal menulis backup (microSD penuh?)` | The backup could not be written. Free space or replace the card. No partition was modified yet. |
| `backup ... tidak ditemukan` during stage 2 or restore | The card/path is wrong or the backup was lost. Do not continue; do not format userdata. Use the original card or the archived backup file. |
| `hash backup tidak cocok` | The backup file or `.sha256` is corrupt/changed. Do not continue. Restore both files from a known-good copy. |
| `GPT tidak dikenal` | The current partition table does not match the supported stock layout. Stop; do not force the operation. |
| `system bukan 3 GiB; jalankan flash stock fastboot dulu` | The stock firmware step has not been run or was not applied. |
| `TAHAP 1 SELESAI` then booting Android | The first stage only installs the new GPT. Boot the bootloader and run TWRP again for stage 2. |
| Restore says `kernel masih memakai ukuran userdata lama` | Reboot to recovery, boot TWRP, and sideload the restore zip once more. |
| TWRP rejects the zip with a signature error | Disable zip signature verification in TWRP. |

---

## Files and checksums

Download all assets from this release. Verify them before flashing:

```sh
sha256sum -c SHA256SUMS.txt
```

- `riva-repartition-100M-v2.zip`
- `riva-restore-pabrik-parts-v2.zip`
- `SHA256SUMS.txt`

The same source and build script are in the
[`tools/riva-partitions`](https://github.com/AfkarH81/ios-riva/tree/riva/tools/riva-partitions)
directory of the repository.
