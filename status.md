# riva status — 2026-12-30

**iOS 16.7.16 (20H392) / XNU 8796 boots on the Redmi 5A (`riva`). Touch and
battery/charging work. RTC write/seed is still under test; GPU (Adreno
308/A3xx) is the next milestone.**

- **Boot/display:** native 720×1280 @2x panel with CPU display rendering. The
  iPhone X 1125×2436 scaling path is disabled for CPU cost and the
  `rdar:45025538` banner is accepted.
- **Touch:** FT5346 via the FTS protocol (`touchfts=1`); verified working on
  hardware. Patch 0256 fixes the RPM ACK parser and SMD recovery that previously
  left the L5/L10 touch rails unpowered.
- **Battery/charging:** BQ27426 gauge and BQ25601 charger (patch 0251);
  verified working on hardware (charger init, percentage, charge current,
  unplug/plug).
- **RTC:** the current image does not set the RTC. The read path works, while
  the write/seed path is under test (patches 0255/0257). Log lines such as
  `SWEET RTC: raw ... is before 2000; ignoring` are expected while the PM8937
  RTC is invalid.
- **Buttons:** Power and Volume are the supported input path; the front
  capacitive Menu/Home/Back keys have no function.
- **Rootfs:** iOS 16.7.16 HFS+ on the repartitioned `userdata` p49; Setup
  Assistant is skipped to home/Settings. The rootfs is a local build artifact
  and is not distributed here.
- **GPU:** Adreno 308 (A3xx); the inherited A505/A5xx path is disabled and no
  A3xx acceleration backend is implemented. The UI uses CPU rendering. GPU is
  the next milestone; Metal later. Wi-Fi is postponed.
- **Other deferred areas:** audio is not implemented; backlight, sleep and
  shutdown behavior remain separate known issues.
- **Boot image:** test images are flashed to `boot`; the stock boot image is
  kept as a local backup.

Detailed status: [docs/status.md](docs/status.md) · Port report:
[docs/riva-port.md](docs/riva-port.md) · Partition tools:
[tools/riva-partitions/README.md](tools/riva-partitions/README.md) · Legal:
[docs/legal.md](docs/legal.md).
