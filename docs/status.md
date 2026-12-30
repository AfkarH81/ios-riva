# riva status — verified features, build, and limits

Last updated: 2026-12-30.

## Verified on device

- **Boot:** iOS 16.7.16 (20H392) / XNU 8796 boots on the Redmi 5A (`riva`,
  MSM8917, 4× Cortex-A53, 2 GB RAM / 16 GB eMMC) with the iOS HFS+ root on the
  repartitioned `userdata` p49.
- **Display:** native 720×1280 @2x panel. `sweetfb_native=1` is active; the
  iPhone X 1125×2436 scaling path (0234) remains in the kernel but is disabled
  for CPU cost, and the red `rdar:45025538` banner is accepted. The UI uses CPU
  display rendering.
- **Touch:** the FocalTech FT5346 works through the FTS protocol
  (`touchfts=1`; patch 0233). Patch 0256 fixes the RPM ACK format (stock
  20-byte `msm_rpm_ack_msg`) and the SMD RX/TX recovery that previously left
  the PM8937 L5 (IOVCC) and L10 (VCC) rails unpowered. Touch events reach
  `SWEET HID`.
- **Battery/charging:** the BQ27426 gauge and BQ25601 charger (patch 0251)
  work on hardware. Charger init disables the charger watchdog and programs the
  stock USB profile; the gauge reports percentage, voltage, current and charge
  status, including unplug/plug transitions.
- **Setup:** Setup Assistant is skipped; the home screen and Settings are
  reachable.
- **Buttons:** Power and Volume are the supported side-button path. The front
  capacitive Menu/Home/Back keys have no function.
- **Rootfs:** iOS 16.7.16 HFS+ on `userdata` p49; built-in apps are staged
  into `/Applications`. The rootfs is a local build artifact and is not
  distributed here.

## In progress / not verified

- **RTC:** the read path works, but the PM8937 RTC remains invalid on the
  current test image. The write/seed sequence is under test in patches 0255
  and 0257: stock `qpnp-rtc` order (disable RTC → clear WDATA0 → write
  WDATA1..3 as one 3-byte burst → write WDATA0 → re-enable RTC), with per-step
  logs via `IOLog` so they reach the persistent log. The RTC SPMI channel
  (PPID 0x60) is owned by EE2 for interrupt routing while the alarm channel
  (0x61) is AP-owned; stock Linux checks ownership only for IRQ mapping, so
  0257 allows the data write. Do not treat the RTC as a working wall clock
  until a hardware boot confirms the write and readback.
- **GPU:** riva is Adreno 308 (A3xx). The inherited A505/A5xx chain
  (patches 0180–0230) is disabled; no A3xx command processor, A300 firmware
  path, SMMU/GPU path or Mesa/freedreno A3xx userspace is implemented. The UI
  runs on CPU display rendering. GPU is the next milestone; Metal is later.
- **Audio:** not implemented (PM8937 codec, AW8738/AW8736 speaker amplifier on
  HPHL, LPASS/ADSP path).
- **Backlight/sleep/shutdown:** separate deferred display/power issues.
- **Wi-Fi:** postponed.
- **Rootfs reproducibility:** migration/CommCenter/Setup edits are local build
  steps and are not yet automated end-to-end.

## Build and CI

- **Kernel:** `.github/workflows/xnu.yml` builds XNU `xnu-8796.141.3` on
  `macos-15-intel` using the pinned `blacktop/darwin-xnu-build`. All
  `xnu/patches/*.patch` files are applied in order; a skipped Santoni/riva
  bring-up patch fails the run. On success with `[publish-kernel]` in the head
  commit message, the workflow publishes `kernel.development.santoni` to the
  `riva-kernel` branch of `AfkarH81/ios-riva`.
- **Image:** `shim/build.sh` builds the shim, ADT and `riva-shim-boot.img`;
  `tools/mkgzimage.py` wraps that with the stock DTB table and the backup boot
  image. Test images are flashed to the `boot` partition; the stock boot image
  is kept locally.
- **Latest hardware-qualified image before the RTC write test:** kernel
  `1cf5722` (RTC 0255 + touch 0256), flashed 2026-12-30. Patch 0257 (RTC write
  attempt and `IOLog` step logs) is under CI/hardware test.
- **Host validation:** `python3 tools/check_patch.py xnu/patches/*.patch` and
  `SWEET_SKIP_GRAPHICS_TESTS=1 bash tests/run_tests.sh`. The `gofile-upload`
  tests need `jq`; the bring-up host has it at `~/.local/bin/jq`.

## Provenance and redistribution

This repository contains source code, patches, tests, build scripts and
documentation. It does not contain Apple iOS binaries or frameworks, iOS root
filesystems, `.dmg`/`.ipsw`/`.img` images, device firmware, vendor binaries,
device dumps, serial numbers/IMEI, or Apple screenshots. Builders must supply
their own legally obtained Apple and vendor files. See [legal.md](legal.md).

See the short [project status](../status.md) and the
[riva port report](riva-port.md).
