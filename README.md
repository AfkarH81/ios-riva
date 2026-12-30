# ios-riva

Experimental iOS 16 / XNU 8796 bring-up for the Xiaomi Redmi 5A (`riva`),
Qualcomm MSM8917 and Adreno 308 — a port of
[ios-santoni](https://github.com/console-ramoops/ios-santoni).

## Current status (2026-12-30)

- **Boot/display:** iOS 16.7.16 (20H392) / XNU 8796 boots on riva. The native
  720×1280 @2x panel is active and the UI uses CPU display rendering. The
  iPhone X 1125×2436 scaling path is disabled for CPU cost and the
  `rdar:45025538` banner is accepted.
- **Input:** the FT5346 touchscreen works through the FTS protocol
  (`touchfts=1`; the RPM ACK/SMD fixes are in patch 0256). Power and Volume are
  the supported side-button path; the front capacitive Menu/Home/Back keys have
  no function.
- **Battery/charging:** the BQ27426 gauge and BQ25601 charger work (patch 0251).
- **RTC:** not yet working. The read path works, but the write/seed path is
  still under test (patches 0255/0257); the current test image is not yet a
  verified wall-clock source.
- **GPU:** riva is Adreno 308 (A3xx). The inherited A505/A5xx chain is disabled
  and no A3xx acceleration is implemented yet. GPU is the next milestone;
  Metal is later. Wi-Fi is postponed.
- **Rootfs:** iOS 16.7.16 HFS+ on the repartitioned `userdata` p49; Setup
  Assistant is skipped to home/Settings. The rootfs and Apple/vendor files are
  local build inputs and are not distributed here.

Test images are flashed to the `boot` partition; the stock boot image is kept
as a local backup. The kernel is built by `.github/workflows/xnu.yml` (macOS);
the boot image is built by `shim/build.sh` or the Linux
`.github/workflows/riva-image.yml` workflow.

## Documentation

| Document | Contents |
| --- | --- |
| [status](status.md) | current verified result and limits |
| [detailed status](docs/status.md) | features, build/CI, limitations, provenance |
| [riva port report](docs/riva-port.md) | what differs from santoni, what changed |
| [XNU build](xnu/README.md) | kernel CI and patch chain |
| [partition tools](tools/riva-partitions/README.md) | repartition and factory-restore TWRP zips |
| [legal](docs/legal.md) | copyright, provenance, no-binary redistribution |

Historical santoni (A505/A5xx) references, not riva results:
[santoni GPU status](docs/santoni-gpu-status.md),
[santoni GPU plan](docs/santoni-gpu-plan.md),
[santoni graphics transport](tools/santoni-graphics/README.md).

## Port basis

MSM8917 is the same die family as santoni's MSM8937. QGICv2, TLMM, the eMMC
controller, the ABL splash framebuffer, PM8937 key wiring and the touch bus
match santoni. The riva differences are the four-core single-cluster CPU
topology, the FT5346/FTS touch controller, and the Adreno 308 GPU. See the
[port report](docs/riva-port.md) for the details.

## Source and validation

| Path | Purpose |
| --- | --- |
| `xnu/patches/` | numbered production patches applied to XNU in order |
| `tools/` | firmware intake, audits, packaging and graphics adapters |
| `tests/` | host C/C++/Python contracts against reconstructed sources |
| `shim/` | boot shim and command-line recipe |
| `resources/` | vendor and reference implementations |

The repository contains source and validation tools only. Apple runtime files,
iOS rootfs/DMG/IPSW images, device firmware, vendor blobs, and device captures
are not distributed here; builders must supply them separately. See
[legal](docs/legal.md).
