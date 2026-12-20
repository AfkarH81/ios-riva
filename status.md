# riva status — 2026-12-20

**iOS 16.7.16 (20H392) / XNU 8796 boots on the Redmi 5A (`riva`); touchscreen
works. The native 720x1280/2 display is restored; the iPhone X 1125x2436
scaling is disabled for CPU cost and the rdar:45025538 banner is accepted.**

- Rootfs: iOS 16.7.16 HFS+ image on the repartitioned `userdata` p49. The root
  image is not distributed in this repository. All 32 built-in apps are now
  staged into `/Applications` and the SpringBoard setup gate is closed
  (`SetupDone`), so home should show the full app set; rootfs image SHA-256
  `5c8c6592...`, reflashed 2026-12-21; on-device verification pending.
- Boot: the boot partition now carries the known-good debug/native image
  (native 720x1280/2; flashed 2026-12-20 with the owner's authorization;
  the stock boot backup is kept locally). The native 0236 image (battery +
  backlight) is built and saved but not yet flashed/tested. Other test
  images use `fastboot boot`; the stock partition table and `userdata` p49
  are unchanged.
- Display: native 720x1280 @2x (360x640 pt), `sweetfb_native=1`. The iPhone X
  1125x2436 scaling (patch 0234) is kept in the kernel but disabled; the
  red `rdar:45025538` banner is accepted for CPU cost. The debug-flood image
  used `sweetfb_stayon=0` without the 0236 backlight and showed a blank
  screen/no logs. The native 0236 normal image is built and saved
  (`ios16-work/images/riva-shim-ios16-native.img`, SHA-256 `8f610974...`,
  35,663,872 B); the native debug-console image is pending. Keyboard/typing
  verification is still pending.
- Touch: FocalTech FT5346 via the FTS protocol (`touchfts=1`, patch 0233);
  touch events reach `SWEET HID`.
- Setup: Setup Assistant is skipped; the home screen and Settings are
  accessible (rootfs with Setup-skip plists).
- Buttons: Power locks and wakes the display (verified); Volume Up/Down HID
  events appear; final volume behavior needs the audio driver. The front
  capacitive Menu/Home/Back keys have no function in this port.
- Battery/charging and backlight: BQ27426 + BQ25601 (patch 0235, i2c-5
  GPIO18/19) and the PM8937 LPG backlight (patch 0236) are in the kernel and
  pass CI; on-device verification is pending. `sweetfb_stayon=0` for riva
  allows the display to turn off.
- Audio/speaker: not implemented; riva uses `int_codec` + external speaker
  amplifier GPIO124; the mainline UCM (`ucm2/Xiaomi/riva/HiFi.conf`) says
  the speaker is an **AW8738/AW8736** amp on **HPHL**, all analog I/O on
  the **PM8937** internal codec, PCM **PRI_MI2S_RX/TERT_MI2S_TX**. The Nura
  wiki riva page reports **audio works** and
  **3D acceleration works** on mainline (`msm89x7-mainline`,
  `linux-postmarketos-qcom-msm89x7`, `device-qcom-msm89x7`); hackios audio
  remains the closest iOS HAL reference (source checkout af2c289 restored in
  `/tmp`, including `/dev/hakios-audio`, `sound.c`, `speaker.c`, `adsp.c`
  and the AudioServerPlugIn plugin).
- Debug-console image (2026-12-21): native 720x1280/2 + kernel 0236 + console
  overlay with `sweetfb_stayon=1`, built/wrapped as
  `ios16-work/images/riva-shim-ios16-native-flood.img` (SHA-256 `c7186274...`);
  host tests only hit a local `jq` PATH issue, fixed; not yet booted.
- GPU: riva is Adreno 308 (A3xx). The inherited A505/A5xx GPU chain stays
  disabled; `a300_pfp.fw`/`a300_pm4.fw` are available locally, but A3xx
  acceleration is not implemented yet.
- No Apple iOS binaries, rootfs/DMG/IPSW images, firmware/vendor blobs, device
  dumps, serials/IMEI, or Apple screenshots are distributed here. See
  [docs/legal.md](docs/legal.md).

Detailed status: [docs/status.md](docs/status.md) · Boot history:
[docs/riva-boot-status.md](docs/riva-boot-status.md) · Port report:
[docs/riva-port.md](docs/riva-port.md).
