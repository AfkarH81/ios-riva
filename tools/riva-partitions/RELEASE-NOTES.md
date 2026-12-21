riva partition tools v2 — public-safe repartition + factory restore
====================================================================

This release replaces the private v1 zips. v1 was built around one phone's
backup and contained that phone's unique p26..p47 partitions (including
persist, keystore and modem configuration). Do not redistribute v1.

v2 is generic and contains no device-unique data:
- riva-repartition-100M-v2.zip
- riva-restore-pabrik-parts-v2.zip

How it works
------------
The repartition zip reads the target phone's own p26..p47 and saves them to
the external microSD at:
  /sdcard1/riva-ios16/riva-unique-p26-p47.bin
  /sdcard1/riva-ios16/riva-unique-p26-p47.bin.sha256
It then copies that backup to the new offsets and writes the new GPT.
Stage 2 verifies the backup and formats system/cache/cust/userdata.
The restore zip later restores the user's own unique partitions and the live
stock GPT after the stock fastboot firmware flash.

Requirements
------------
- Redmi 5A riva 16 GB, stock GPT, 30,535,680 sectors.
- External microSD mounted at /sdcard1 (or /external_sd), writable, >= 200 MB
  free. The backup is 144,515,072 bytes.
- TWRP. Disable zip signature verification; the zips are unsigned.
- For restore: flash stock firmware with flash_all_except_data_storage.sh
  (do NOT flash userdata or use flash_all.sh before restoring).

Safety notes
------------
- v2 does not carry IMEI/EFS/persist/keystore/modem data. The on-device
  microSD backup does contain that phone's unique data; keep it private.
- Both zips stop before writing if the microSD backup is missing, wrong size,
  or fails its SHA-256 check.
- Keep the microSD card and its riva-ios16 folder until the phone is fully
  restored.
- Target only Redmi 5A riva. Do not flash on Redmi 2 or other devices.

See the README inside each zip for the full step-by-step instructions.
