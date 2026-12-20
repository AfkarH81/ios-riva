# riva status — 2026-12-20

**iOS 16.7.16 (20H392) / XNU 8796 boots on the Redmi 5A (`riva`); touchscreen
works.**

- Rootfs: iOS 16.7.16 HFS+ image on the repartitioned `userdata` p49. The root
  image is not distributed in this repository.
- Boot: RAM-only `fastboot boot`; the boot partition remains stock.
- Touch: FocalTech FT5346 via the FTS protocol (`touchfts=1`, patch 0233);
  touch events reach `SWEET HID`.
- Setup: Setup Assistant is skipped; the home screen and Settings are
  accessible (rootfs with Setup-skip plists).
- Buttons: side buttons (Power, Volume Up/Down) are the supported path; the
  front capacitive Menu/Home/Back keys have no function in this port.
- GPU: riva is Adreno 308 (A3xx). The inherited A505/A5xx GPU chain stays
  disabled; A3xx acceleration is not implemented yet.
- No Apple iOS binaries, rootfs/DMG/IPSW images, firmware/vendor blobs, device
  dumps, serials/IMEI, or Apple screenshots are distributed here. See
  [docs/legal.md](docs/legal.md).

Detailed status: [docs/status.md](docs/status.md) · Boot history:
[docs/riva-boot-status.md](docs/riva-boot-status.md) · Port report:
[docs/riva-port.md](docs/riva-port.md).
