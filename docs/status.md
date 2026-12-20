# riva status — verified build, limits, and provenance

Last updated: 2026-12-20.

## Verified on device

- **Boot:** iOS 16.7.16 (20H392) / XNU 8796 boots on the Redmi 5A (`riva`,
  MSM8917, 4× Cortex-A53, 2 GB RAM / 16 GB eMMC) with the iOS HFS+ root on the
  repartitioned `userdata` p49.
- **Touchscreen:** works. The riva panel uses a FocalTech FT5346; the FTS
  protocol is selected with `touchfts=1` (patch
  `0233-riva-touch-fts-ft5346.patch`). Touch data reaches `SWEET HID`.
- **Display (2026-12-20):** the native 720x1280 @2x panel (360x640 pt) is
  restored with `sweetfb_native=1`; the owner chose to disable the iPhone X
  1125x2436 scaling for CPU cost and accept the red `rdar:45025538` banner.
  The scaled mode had been verified: the banner went away, the home bar and
  status bar (clock/charging icon) appeared, and the UI was smaller/squashed
  (19.5:9 into 16:9). Patch 0234 remains in the kernel but is inactive on
  the native panel. The debug-flood image used `sweetfb_stayon=0` without the
  0236 backlight and showed a blank screen/no logs after flashing. The native
  0236 normal image is built and saved
  (`ios16-work/images/riva-shim-ios16-native.img`, SHA-256
  `8f610974a40de42a714ac8582d6d2e56aacf76b8a5822025fc24beb23c7a19b6`,
  35,663,872 B); the native debug-console image is pending. The boot partition
  now carries the known-good debug/native image (SHA-256
  `c26d312524850de2100e33a8d489324f3c7718d176850016791ea2681aa536bf`).
  Keyboard/typing remains to be verified.

  Root cause of the native-panel status bar/keyboard mismatch (2026-12-21):
  `tools/mkadt.py` hardcodes the `/product` node from **D22AP (iPhone X /
  iPhone10,3)** for every device, so even the earlier 750x1334 "iPhone 8"
  screen test still ran with the iPhone X product. A true 360x640 match
  would use the **iPhone 8 Plus D21AP / iPhone10,2** product (DeviceTree
  from the iPhone 8 Plus IPSW); likely fixes rdar/keyboard but drops the
  iPhone X home bar. Waiting for the owner's go-ahead; test would be
  `fastboot boot`, no flash.
- **Setup:** Setup Assistant is skipped; the home screen and Settings are
  accessible. The first rootfs after touch (`1fbceef1...`) lacked the
  Setup-skip plists and stopped at "Apps & Data"; adding them fixed it.
- **Boot mode:** the boot partition now carries the known-good debug/native
  image (native 720x1280/2; flashed 2026-12-20 with the owner's
  authorization; the stock boot backup is kept locally). The native 0236
  image (battery + backlight) is built/saved but not yet flashed or tested.
  Other test images are loaded with `fastboot boot`; the stock partition
  table and `userdata` p49 are unchanged.
- **Verified by the device owner** on 2026-12-20. No serial number or IMEI is
  recorded in this repository.

## Build used for the verified boot

- kernel: FTS kernel from commit `e1e31ec` / branch `riva-kernel` (CI run
  50512376603).
- boot image: shim + FTS kernel + debug console overlay. The overlay is
  `sweetfb_noconsole=0` **without** `sweetfb_console=1`; `sweetfb_console=1`
  is console-only and hides the GUI.
- rootfs: iOS 16.7.16 HFS+ image on p49 with:
  - `LastSystemVersion=20H392` and
    `DMUserDataDisposition={'SyntheticDidUpgrade': False, 'buildVersion': '20H392'}`
    in `com.apple.migration.plist`, plus ByHost `LastSystemVersion` files;
  - CommCenter launchd jobs and `com.apple.CommCenter*.plist` disabled (no
    baseband; CommCenter otherwise crash-loops).
  - Setup-skip plists: `com.apple.purplebuddy`, `com.apple.purplebuddy.notbackedup`,
    `com.apple.managedconfiguration.notbackedup`, `com.apple.springboard`
    (SetupDone/SetupFinishedAllSteps, mini-buddy flags off, BKNoWatchdogs,
    MCForceShowCloudConfigurationUI off).
- The rootfs image is a local build artifact and is not distributed here.

- Built-in apps (2026-12-21): `/Applications` originally held only the six
  base apps plus services; the 32 built-in apps were in
  `/private/var/staged_system_apps` (matching 32
  `/System/Library/AppPlaceholders`). Copied them to `/Applications` (owner
  0:80) and added `SetupDone`/`SetupFinishedAllSteps`/`SetupVersion` to
  `com.apple.springboard` (previously only `com.apple.purplebuddy` had them).
  Rootfs image SHA-256
  `5c8c6592b744b031677d84efd65c9c341026fb6f5c42317d371c5563e6bf49ed`;
  reflashed to userdata p49 (49/49 sparse chunks, 856.8 s, exit 0) and
  rebooted into debug/native. On-device verification of the full app set is
  pending.

- Native debug-console image (2026-12-21): kernel 0236 (`bd225ab`), native
  720x1280/2 (`--native`, display-scale 2), `SHIM_CONSOLE_DEBUG=1` (console
  overlay), `sweetfb_stayon=1` (display stays on for the log),
  `sweetbattery=1`. Wrapped as
  `ios16-work/images/riva-shim-ios16-native-flood.img` (35,663,872 B, SHA-256
  `c71862746fdc9c475f7f9cca313ac6b3f31fed5d1949f495d052a1761de91670`); host
  tests initially failed only because local `jq` was missing from PATH
  (`test_gofile_upload`); after restoring `jq` those tests pass 5/5. Not yet
  booted.

- iPhone 8 Plus product experiment (2026-12-21): the iPhone 8 Plus 16.7.16
  `DeviceTree.d21ap.im4p` was fetched from Apple's CDN and decoded to
  `research/ipsw-x/d21ap.adt`. `mkadt` now has an `iphone8plus` device
  (riva MSM8917 hardware + D21AP/iPhone10,2 product, `home-button-type` 0),
  and `shim/build.sh` accepts `ADT_DEVICE=iphone8plus`. Image with kernel
  0236 built/wrapped as
  `ios16-work/images/riva-shim-ios16-iphone8plus.img` (35,663,872 B, SHA-256
  dcda630bcfa866a367fe3ba01441030a868321708f4736b2454e01cfa6357600);
  host tests passed (`BUILD_RC=0`); not yet booted. The iPhone X home bar would
  disappear; keyboard/rdar should improve. Test via `fastboot boot`.

- Later display/battery work (2026-12-20): the verified scaled-display kernel
  is from commit `2236ea0` / `riva-kernel` `68ac023`; the debug-flood image
  on the boot partition uses kernel `68b702d` with `SHIM_CONSOLE_DEBUG=1`.
  The BQ27426/BQ25601 battery driver (`0235`) and PM8937 LPG backlight
  (`0236`, `riva-kernel` `bd225ab`) pass CI; on-device verification is
  pending. `sweetfb_stayon=0` for riva permits the display-off request.
  After the flood image showed a blank screen, the owner asked to return to
  the native panel and leave the rdar bug; `mkadt` now uses `--native` and
  `display-scale 2`, and `shim/build.sh` no longer strips `sweetfb_native`.
  The native normal 0236 image is built/saved; the boot partition carries the
  known-good debug/native image (native, rdar accepted). The native
  debug-console image is the next test artifact.

## Input

- **Touchscreen:** FT5346 via FTS; verified.
- **Side buttons:** Power, Volume Up and Volume Down are the supported path.
  The inherited PM8937 PON / TLMM GPIO91 button driver is present and its
  `SANTONI KEYS` + `SWEET HID` (`0x30`, `0xe9`, `0xea`) events appear in logs.
  **Power locks and wakes the display** (verified 2026-12-20); final Volume
  behavior needs the audio driver.
- **Front capacitive keys:** the Menu/Home/Back buttons have no function in
  this port. The riva DTS has `focaltech,have-key` but no key coordinates/key
  map, and the XNU FTS patch does not implement touch keys.

## Not implemented / known limitations

- **GPU acceleration:** the riva GPU is an Adreno 308 (A3xx). The inherited
  XNU GPU code is santoni A505/A5xx and is disabled; an A3xx backend, A300
  firmware, command processor and Mesa/freedreno A3xx userspace are not
  implemented. `a300_pfp.fw` and `a300_pm4.fw` are available locally but the
  A3xx backend is still missing. The UI runs with CPU display rendering.
- **Audio/speaker:** not implemented. Riva uses `int_codec` with an external
  speaker amplifier on GPIO124; the hackios `/dev/hakios-audio` +
  AudioServerPlugIn stack is the closest iOS reference. The Nura wiki riva
  page reports **audio works** and **3D acceleration works** on the
  mainline MSM89x7 port (`msm89x7-mainline`,
  `linux-postmarketos-qcom-msm89x7`, `device-qcom-msm89x7`). Volume buttons
  cannot be fully verified without it.

  Mainline UCM detail (2026-12-21,
  `msm89x7-mainline/alsa-ucm-conf/ucm2/Xiaomi/riva/HiFi.conf`): all analog
  I/O is on the internal **PM8937 codec**; the speaker is an
  **AW8738/AW8736** amplifier on **HPHL**; PCM is
  **PRI_MI2S_RX/TERT_MI2S_TX**; codec sequences are `msm8953-wcd`; the riva
  DTS has `qcom,msm-spk-ext-pa = <&tlmm 124 0>`. Mainline kernel drivers are
  `lpass` + `qdsp6` (ADSP) + codec drivers.

  Hackios audio source restored from the `/tmp` archive (commit af2c289):
  `components/audio/audio_plugin.c` (AudioServerPlugIn HAL),
  `drivers/board/audio.c` (`/dev/hakios-audio`), `sound.c`, `speaker.c`,
  `adsp.c`, `guard.c`, `mic.c` and `include/board/audio.h`. Next audio step
  is porting the `/dev/hakios-audio` device and HAL plugin, then the riva
  LPASS/ADSP/PM8937-codec speaker sink.
- **Battery/charging and backlight:** drivers are in the kernel (BQ27426 +
  BQ25601 on i2c-5 GPIO18/19, patch `0235`; PM8937 LPG PWM backlight, patch
  `0236`) and pass CI, but are not yet verified on the device.
- **Keyboard/typing:** still to be verified with the scaled display.
- **Userland hang:** the scaled-display boot log repeats `exec xpcproxy`,
  `fairplayd.H2` and `bluetoothd` spawns; this is a userland issue, not a
  kernel panic. The debug/native image remains the stable fallback.
- **AKS selectors:** `securityd sel 10` (wrap_key) and `profiled sel 31`
  (get_configuration) still return unsupported; boot and touch work without
  them. The riva kernel has AKS 35/101 support.
- **FTS probe:** the initial probe can return -2 (count > 10 before the chip is
  ready); the runtime loop still produces valid touch data. PMIC rails
  L10/L5 may report -1. Probe retry/rail cleanup is pending.
- **Rootfs reproducibility:** the migration-record and CommCenter edits were
  applied to the rootfs image; build-tool defaults for these steps still need
  to be made reproducible.
- **Buttons:** the front capacitive Menu/Home/Back keys are not functional;
  Power is verified, Volume awaits the audio driver.
- **iOS 12** is a separate, larger kernel chain; see
  [ios12-plan.md](ios12-plan.md).

## Logs and evidence

Local boot rings and ring/serial captures are kept outside this repository
(they can contain device-specific data). Public documentation records results
only. The evidence for the final result is the owner's on-device verification.

## Provenance and redistribution

This repository contains source code, patches, tests, build scripts, and
documentation. It does **not** contain Apple iOS binaries or frameworks, iOS
root filesystems, `.dmg`/`.ipsw`/`.img` images, device firmware, vendor
binaries, device dumps, serial numbers/IMEI, or Apple screenshots. Builders
must supply their own legally obtained Apple and vendor files. See
[legal.md](legal.md).
