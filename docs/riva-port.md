# riva port report — Redmi 5A (MSM8917) on the Sweet XNU chain

```
status:  iOS 16.7.16 / XNU 8796 boots on hardware; native 720x1280 @2x display
         with CPU rendering; touch works; battery/charging works; side buttons
         (Power/Volume) supported; front capacitive keys not functional; RTC
         write/seed under test; GPU A308/A3xx not implemented; rootfs on
         userdata p49
branch:  riva
base:    531aeac (ios-santoni, santoni branch)
target:  Xiaomi Redmi 5A, 2 GB / 16 GB (riva), MSM8917, Adreno 308
```

This branch ports the santoni bring-up to the Redmi 5A. It keeps the XNU 8796
/ iOS 16 kernel with the iPhone X (D22AP) userland identity; a kernel/userland
re-base is not planned.

## Why this port is small

MSM8917 is the same die family as MSM8937, and the two boards were built from
the same Qualcomm reference design. Measured against
`arch/arm64/boot/dts/qcom/msm8917.dtsi` and
`msm8917-xiaomi-wingtech.dtsi`, the following are **bit-identical** to santoni:

| Block | Address / value | Consequence |
| --- | --- | --- |
| QGIC2 distributor / CPU interface | `0x0b000000` / `0x0b002000` | GICv2 patch untouched |
| TLMM (SOC base) | `0x01000000`, size `0x300000` | no pin-base change |
| eMMC `sdhc_1` | core `0x07824000`, hc `0x07824900`, 8-bit | SDHCI driver untouched |
| ABL continuous-splash framebuffer | `0x90001000`, 720×1280×3 | shim/`boot_args` untouched |
| Reserved-memory ceiling | carve-outs end `0x92280000` | same 640 MiB budget |
| PMIC | PM8937 (PON KPDPWR + RESIN) | power/vol-down keys untouched |
| Volume Up | TLMM GPIO 91, active low | key patch untouched |
| Touch wiring | I2C3 `0x078b7000`, GPIO10/11 SDA/SCL, RST 64, INT 65, addr `0x38` | touch driver untouched |
| Touch rails | PM8937 L10 (VCC) + L5 (IOVCC) | RPM rail votes untouched |
| XO / generic timer | 19.2 MHz, virtual-timer PPI 20 | rtclock untouched |

Only three things actually differ:

| Difference | santoni | riva | Handled by |
| --- | --- | --- | --- |
| CPU array | 8× A53, clusters at `0x100` and `0x000` | 4× A53, cluster at `0x100` only | ADT `cpus` node + `cpus=4` |
| Touch controller | FocalTech FT5435 (M06 report) | FT5346 (FTS protocol, command 0x01, 62-byte report) | patch `0233`, selected by `touchfts=1` |
| GPU | Adreno 505 | Adreno 308 | GPU path left disabled |

The touch case deserves a note: the riva unit uses FT5346 and needs the FTS
protocol, not the inherited generic 33-byte report at `0x00`.
`0233-riva-touch-fts-ft5346.patch` reads command `0x01` (62 bytes, count at
byte 1, points from byte 2, up to 10) when `touchfts=1`; the old generic/M06
paths remain for other boards. The FT5346 firmware/model read uses `0xa6` /
`0xa8`, as in `0165`.

The GPU is a different piece of silicon with a different command processor and
a different firmware blob. The whole A505 chain (patches `0180`–`0230`) is left
in place because ripping 60 patches out of an ordered chain would change the
tested build for no benefit, but nothing enables it: the boot command line
carries no `santonigpu*` argument, so the GPU stays in mode 0 (disabled). The
riva build also skips the A505 host contracts (see *Verification*). Riva's GPU
is Adreno 308 (A3xx); an A3xx backend, A300 firmware, command processor and
Mesa/freedreno A3xx userspace are not implemented yet. The UI uses CPU display
rendering. GPU is the next milestone; Metal is later.

## Changes in this branch

| File | Change |
| --- | --- |
| `tools/mkadt.py` | Added a `DEVICES` table (`santoni`, `riva`) and `--device` / `SWEET_ADT_DEVICE`. CPU topology, core compatible, ECID, `firmware-version` and the root `compatible` list now come from the table. Default target is unchanged for santoni. |
| `shim/build.sh` | `DEVICE=` selects the board (default `riva` on this branch). Sets `cpus=4` vs `cpus=8`, names the ADT and boot image per board, appends `resources/${DEVICE}_appended_dtbs.bin`, and warns loudly when that table is missing. |
| `shim/loader.c` | The image-end symbol is now indirected (`SHIM_IMAGE_END_SYMBOL`). On the device it is still the linker's `_end`; the host test substitutes a buffer because ELF reserves `_end` for end-of-`.bss`. |
| `shim/loader_test.c` | Uses the substitute symbol instead of a colliding `_end`, and gives the mock image two pages so the embedded-payload probe lands in mapped memory. |
| `tests/test_riva_adt.py` | New: 19 host contracts pinning every riva number to the DTS it came from, plus santoni no-drift checks and per-device build checks. |
| `tests/run_tests.sh` | Runs the new ADT contracts; the A505 graphics block is opt-out via `SWEET_SKIP_GRAPHICS_TESTS=1`. |
| `tools/extract_qcdt.py` | New: pulls the Qualcomm device-tree table out of a stock boot.img so LK can hand the shim a DTB. Layout is detected, not assumed. |
| `tests/test_santoni_startup_publication.c` | Annotated a fixture that only the santoni-specific branch reads (`-Wunused-but-set-global` on clang ≥ 19). |
| `tests/test_santoni_gpu_mock.c` | `aligned_alloc` instead of `posix_memalign`, and a guarded `_POSIX_C_SOURCE`: the file is `#include`d after system headers, where the POSIX macro is already fixed. |
| `.github/workflows/riva-image.yml` | New Linux job: builds the shim, ADT and boot.img, asserts the packaged header (load address, `cpus=`, board label) and uploads the artefacts. |
| `xnu/patches/0233-riva-touch-fts-ft5346.patch` | FT5346 FTS protocol: read command `0x01`, 62-byte report, selected by `touchfts=1`. |
| `shim/build.sh` | `SHIM_CONSOLE_DEBUG=1` selects the visible console (`sweetfb_noconsole=0`); overlay only, not `sweetfb_console=1`. |

### The CPU change, precisely

`mkadt.py` lists CPUs in *logical* order, and XNU requires the boot CPU to be
logical CPU 0. LK/ABL enters on the `Aff1=1` cluster, so that cluster is listed
first on both boards.

```
santoni  cpu0..cpu3 = MPIDR 0x100..0x103   (Aff1=1)
         cpu4..cpu7 = MPIDR 0x000..0x003   (Aff1=0)
riva     cpu0..cpu3 = MPIDR 0x100..0x103   (Aff1=1, the only cluster)
```

`sweet_gic_cpu_iface()` (`0148`) maps logical cpu0–3 to GIC interfaces 4–7 and
cpu4–7 to 0–3, derived from that same Aff1 layout. riva keeps cpu0–3 on the
`Aff1=1` cluster, so the mapping is unchanged and no GIC code was touched.

`cpus=4` on the command line bounds the logical count; the ADT supplies exactly
four CPU nodes. `SWEET_SMP_MAX_CPUS` stays 8, which is harmless — it is a cap,
not a count.

## Verification

Run on this Linux host (Arch, clang 23, Python 3.14):

| Check | Result |
| --- | --- |
| `DEVICE=riva bash shim/build.sh` | builds `out/Image`, `out/riva.adt`, `out/riva-shim-boot.img` |
| Host contracts (`tests/run_tests.sh`) | pass, with the A505 graphics block skipped for riva |
| `python3 -m unittest tests.test_riva_adt` | 19/19 pass |
| ADT size / CPU nodes | riva 7292 B / 4 CPUs; santoni 10536 B / 8 CPUs (unchanged) |
| `tools/extract_qcdt.py` | finds and validates a synthetic QCDT; refuses an image without one |

Hardware verification (updated 2026-12-30):

1. **The kernel is compiled for riva** by `.github/workflows/xnu.yml`
   (`macos-15-intel`, `MACHINE_CONFIG=SANTONI`; the riva ADT and command line
   are per-board). The kernel is published to the `riva-kernel` branch.
2. **The phone boots iOS 16.7.16 / XNU 8796** with the rootfs on userdata p49;
   touch and battery/charging work (see [../status.md](../status.md) and
   [status.md](status.md)).
3. RTC write/seed is under test (patches 0255/0257); GPU acceleration
   (A308/A3xx) is **not** implemented; the A505 chain stays disabled.

## Open risks

| Risk | Why it matters | How it is settled |
| --- | --- | --- |
| Panel variant | riva shipped more than one panel supplier. Nothing drives the panel (the UI is copied into ABL's continuous-splash buffer), so this only matters if the splash is dark or the resolution differs. | `adb shell dmesg` on stock, or the vendor DTS `qcom,mdss_dsi_*` node |
| Touch variant | Some units use GT911 rather than FT5306 at `0x5d` instead of `0x38`. | vendor DTS + `SANTONI TOUCH:` probe line in the kernel log |
| 2 GB RAM | Usable budget is 640 MiB (pmap window), same as santoni, so it is not a new constraint — but iOS 16 in 640 MiB is tight. | boot time and jetsam behaviour |
| 16 GB storage | The stock `userdata` (~10 GiB) is too small for the iOS 16 HFS+ root; the device has been repartitioned (`system` 100 MiB, `userdata` ~13.1 GiB) with the v2 tools. | [partition tools](../tools/riva-partitions/README.md); confirm the target layout before flashing |
| DTB table | Without the stock QCDT, LK has no DTB for the board and the shim gets no `/chosen`. | `tools/extract_qcdt.py` on the stock boot.img |

## What the vendor source should confirm

Mainline DTS was sufficient for every address in this port. The Xiaomi riva
kernel tree is still worth having for three things mainline cannot answer:

- the panel init sequence and its `qcom,mdss_dsi_*` compatible, if a panel ever
  needs driving for real;
- the exact touch controller per hardware revision (`ft5x06` vs `gt911`) and
  its firmware version;
- the `qcom,board-id` / `msm-id` values, needed if the QCDT table has to be
  *rebuilt* rather than extracted.

## Hardware status

Current hardware state (2026-12-30): iOS 16.7.16 / XNU 8796 boots with the
native 720x1280 @2x display; touch and battery/charging work; Setup Assistant
is skipped to home/Settings; the rootfs lives on userdata p49. The front
capacitive Menu/Home/Back keys have no function; Power/Volume are the supported
side-button path. RTC write/seed is under test; GPU A308/A3xx acceleration is
not implemented and is the next milestone (Metal later). See
[../status.md](../status.md) for the current status.
