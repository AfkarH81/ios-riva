# Running it on the Redmi 5A (riva)

Everything here is written for a **2 GB / 16 GB riva with an unlocked
bootloader**. This procedure has been executed on riva hardware: iOS 16.7.16
/ XNU 8796 boots and the touchscreen works. The final riva has a repartitioned
`userdata` (p49, ~13.4 GiB); the stock ~10 GiB `userdata` is too small for the
iOS 16 rootfs.

> **Current state (2026-12-20):** the boot partition now carries the
> known-good debug/native image (native 720x1280/2; the rdar banner is
> accepted). The stock boot backup is kept locally (`backup/boot.img` and
> `backup-riva-20261219/partitions/boot.img`). The native 0236 image
> (battery + backlight) is built/saved but not yet flashed or tested. Other
> test images are still loaded with `fastboot boot`; the stock partition
> table is unchanged. See `docs/status.md`.

Read [riva-port.md](riva-port.md) first for what was actually verified.

## 0. What you need

| Item | Why |
| --- | --- |
| riva with unlocked bootloader | `fastboot` refuses a locked bootloader. Xiaomi's Mi Unlock wipes the phone and usually imposes a waiting period. |
| Stock MIUI **fastboot** ROM for riva | The only trustworthy source of `images/boot.img`, which carries the board's device-tree table. Not the recovery-flashable zip. |
| `adb`, `fastboot` | Host tools. |
| Python 3, `clang`, `lld`, `llvm-objcopy/readelf/nm`, `cpio` | Building the shim locally, or use the CI job. |
| A macOS-built XNU kernel | `.github/workflows/xnu.yml` on your fork produces it. Cannot be built on Linux. The verified riva kernel is the FTS commit `e1e31ec` (`riva-kernel` branch). |
| iPhone X (iPhone10,3) IPSW | The userland. Needed only from step 6. Supplied by the builder; not included here. |

**Understand the risk.** This replaces the boot image and the `userdata`
partition. `userdata` is your apps and photos. The steps below back it up
first, and step 5 boots *without writing anything*, so the first test cannot
brick the phone.

## 1. Back up the stock partitions

Do this before anything else. Boot a riva TWRP (`fastboot boot twrp.img`) and:

```sh
adb shell 'ls -l /dev/block/bootdevice/by-name/'
adb shell 'dd if=/dev/block/bootdevice/by-name/boot     of=/sdcard/stock-boot.img'
adb shell 'dd if=/dev/block/bootdevice/by-name/recovery of=/sdcard/stock-recovery.img'
adb shell 'blockdev --getsize64 /dev/block/bootdevice/by-name/userdata'
adb pull /sdcard/stock-boot.img
adb pull /sdcard/stock-recovery.img
```

Keep `stock-boot.img`. It is your way back:

```sh
fastboot flash boot stock-boot.img
```

Note the `userdata` size printed above. You need it in step 6, and it is the
number that decides whether an iOS root fits at all.

## 2. Device trees: riva's stock image has no QCDT table

On santoni, LK finds its DTB through a QCDT table appended at
`kernel_addr + image_size`, so replacing the kernel destroys it and the shim
appends the stock table back. **riva is not built that way.** Measured on the
MIUI fastboot ROM's `boot.img` (30,555,466 bytes, October 2018):

| Region | Range | Content |
| --- | --- | --- |
| kernel field | `0x800` .. `0x1ada0d1` (28 MiB) | a gzip'd `Image` up to `0x905ebd`, then **85 raw FDTs** back to back |
| ramdisk | `0x1ada800` .. `0x1d23626` | MIUI gzip cpio (`ro.miui.has_cust_partition=true`) |

There is no `QCDT` magic anywhere in the file, and no `dt_table` header either.
The 85 blobs are Qualcomm's **reference** boards — `qcom,msm8917-cdp`,
`-mtp`, `-qrd-sku5`, `-rumi`, `msm8937-pmi8937-qrd-sku2`, `apq8053`,
`msmcobalt`, … — and no `xiaomi,riva` entry appears anywhere in the image (the
773 hits for `riva` are WCNSS/BT node names such as `apps-riva-bt-acl`). MIUI
ships the BSP kernel and lets LK pick a reference DTB at boot.

So there is nothing to extract and nothing to append:

```sh
python3 tools/extract_qcdt.py /path/to/images/boot.img --info   # explains this
```

`shim/build.sh` will print `resources/riva_appended_dtbs.bin missing`. On riva
that warning is expected — the file does not exist on this board — and does
not affect the boot image.

What this costs: the shim learns the ramdisk location from `/chosen` in
whatever DTB LK hands over. If LK hands over nothing usable, the shim prints
`no initrd in /chosen` on screen after its `EMBED`/`INITRD` lines and stops —
a readable failure, not a brick. The fallback then is to scan the header's own
`ramdisk_addr` (`0x81000000`).

> Do not borrow santoni's table: its addresses are for the same SoC family but
> a different board. If a `dtbo` partition exists on your unit (check
> `ls /dev/block/bootdevice/by-name/` from TWRP), the board overlay lives there
> and it still does not change what this image appends.

## 3. Get a kernel

On your fork, run **Actions → xnu → Run workflow** with:

| Input | Value |
| --- | --- |
| `macos_version` | `13.5` (XNU 8796, iOS 16 era) |
| `machine_config` | `SANTONI` |
| `kernel_config` | `DEVELOPMENT` |
| `userspace_only` | `false` |

No riva machine config is needed: riva is the same Cortex-A53 / ARMv8.0 board
config as santoni. Download the `xnu-kernel` artifact and take the `kernel.*`
Mach-O from it.

The job also fails loudly if any `santoni` bring-up patch was skipped, which is
the failure mode you care about — a silently unapplied hunk produces a kernel
that builds and does not boot.

For riva's FT5346 touch, the verified cmdline selects the FTS protocol with
`touchfts=1` (patch `0233`). For a visible debug console use
`SHIM_CONSOLE_DEBUG=1`: that sets `sweetfb_noconsole=0` and keeps the GUI with
the console **overlaid**. Do **not** add `sweetfb_console=1` for an overlay;
that option keeps only the console and hides the GUI.

## 4. Build the boot image

```sh
DEVICE=riva bash shim/build.sh /path/to/kernel.development.santoni
```

Outputs in `shim/out/`:

| File | What it is |
| --- | --- |
| `Image` | the shim (payload and DTBs are not appended to it on this board) |
| `riva.adt` | the Apple device tree the kernel will read |
| `riva-shim-boot.img` | an Android boot image v0 -- wrap it as below before booting |

Then wrap it in the shape LK actually accepts. riva will not take a raw kernel
with a DTB table: `dtb not found` for QCDT v1/v3, a bootloader crash into
`QHSUSB__BULK` for v2 or for bare FDTs. What it takes is MIUI's own layout -- a
gzip'd kernel with Qualcomm's bare reference FDTs behind it:

```sh
python3 tools/mkgzimage.py shim/out/riva-shim-boot.img \
        /path/to/stock/boot.img shim/out/riva-shim-gz.img
```

`shim/out/riva-shim-gz.img` is the file to boot. On hardware it answers
`Booting OKAY` and the shim runs; see [riva-boot-status.md](riva-boot-status.md)
for the full table of what each other layout did. For the visible debug
console, build with `DEVICE=riva SHIM_CONSOLE_DEBUG=1 bash shim/build.sh ...`
and wrap the resulting shim as above.

Inspect what the kernel will be told, before you trust it:

```sh
python3 tools/adt.py dump shim/out/riva.adt | head -40
```

You should see four `cpu` nodes at `reg = 0x100…0x103`, `dram-base
0x98000000`, `dram-size` 640 MiB, and `firmware-version = 'riva-shim'`.

Sanity-check the packaged header:

```sh
python3 - <<'PY'
import struct
b = open('shim/out/riva-shim-boot.img','rb').read()
print(b[:8], struct.unpack_from('<4I', b, 8))
print(b[64:64+512].split(b'\0')[0].decode())
PY
```

The kernel must load at `0x80008000` with a 2048-byte page (base `0x80000000`,
offset `0x8000`). If your stock `boot.img` reports a different page size, pass
it through — a mismatch is an immediate, silent bootloader failure.

## 5. First boot, writing nothing

```sh
fastboot boot shim/out/riva-shim-gz.img
```

`fastboot boot` loads the image into RAM and runs it. It does not write flash,
so a failure costs a reboot.

What you should see, in order:

1. On screen, shim console lines: `EMBED` or `INITRD`, `PHYS base=… size=…`,
   `SEGS n=… end=…`, `BOOT_CPU mpidr=…`, `BOOTARG pa=… top=…`, `JUMP …`.
2. Then XNU clears the screen and starts its own console.

Those `con_hex` lines are the shim's only output. If the screen never changes,
the shim did not run (see the failure table).

## 6. The root filesystem

Skip this until step 5 shows XNU's console. Without a root, the kernel boots and
panics looking for one — that is still a successful step 5.

The iOS root lives in `userdata` as one case-sensitive HFS+ image
(`rd=emmcroot0` on the command line).

```sh
# pull the three images out of the IPSW (range requests, no full download)
python3 tools/remotezip.py <IPSW URL> OS.dmg     work/
python3 tools/remotezip.py <IPSW URL> SYSTEMOS.dmg work/
python3 tools/remotezip.py <IPSW URL> APPOS.dmg  work/

# build the filesystem: needs apfs-fuse, root for the mount, and room
sudo bash tools/mkiosroot.sh work/OS.dmg work/SYSTEMOS.dmg work/APPOS.dmg ios.img 8G
```

**Size it against `/data`, not against hope.** `mkiosroot.sh` defaults to
`16G`. A 16 GB riva has roughly 10 GiB of `userdata`, and an iOS 16 HFS+ root
plus cryptexes will not fit in that. If `mkiosroot.sh` cannot produce an image
smaller than your `userdata`, that is a hard stop for iOS 16 on this variant —
see [ios12-plan.md](ios12-plan.md).

The riva used for the final boot has a repartitioned `userdata` p49 (~13.4
GiB); the original ~10 GiB partition cannot hold the iOS 16 root. Confirm the
partition size first. Write the rootfs from fastboot (this is destructive to
`userdata`):

```sh
fastboot -S 256M flash userdata ios.img
```

Then load the boot image **without flashing the boot partition**:

```sh
fastboot boot shim/out/riva-shim-gz.img
```

Keep the boot partition stock. For the verified riva build the rootfs also
carries a completed migration record (`LastSystemVersion=20H392` +
`DMUserDataDisposition` + ByHost) and disables CommCenter jobs and
`com.apple.CommCenter*.plist`; CommCenter crash-loops without baseband and
blocks the UI. It also carries the Setup-skip plists
(`com.apple.purplebuddy`, `.notbackedup`, `managedconfiguration.notbackedup`,
`springboard`) so the first boot reaches home/Settings instead of stopping at
"Apps & Data". The front capacitive Menu/Home/Back keys have no function; use
the side buttons (Power/Volume). The exact final build is recorded in
[status.md](status.md); the rootfs image and Apple/vendor inputs are not in
this repository.

## 7. Getting the log when it does not boot

The kernel keeps a persistent console ring (`sweetlog=1`, patch `0143`). Pull it
from a riva TWRP:

```sh
fastboot boot twrp.img
adb root
tools/sweet-log-pull.sh riva-console.txt
```

On this SoC family the ring lives at the tail of `USERDATA`, so it survives a
failed boot. `tools/gofile-upload.sh` uploads the log if you need to share it.

## Failure table

| Symptom | Most likely cause | Check |
| --- | --- | --- |
| Screen unchanged, phone reboots to MIUI | LK rejected the image: page size, base, or no matching DTB | boot.img header; QCDT entries vs `msm-id` |
| Shim lines appear, then nothing | Shim ran; kernel did not start or died in early boot | `JUMP` line present? then pull the ring |
| `no SWEETXNU payload` | kernel not appended, or `mkpayload` was not given a Mach-O | step 4 output; `EMBED`/`INITRD` line |
| `segment outside physical memory` | kernel linked for a different `phys_base` | rebuild kernel; do not mix artifacts |
| `ramdisk overlaps kernel memory` | payload too large for the 640 MiB window | kernel size vs `dram-size` |
| Shim console, then a panic about a missing root | expected without step 6 | — |
| Boots, but no touch | FTS/FT5346 controller; needs `touchfts=1` and the FTS protocol | `SANTONI TOUCH:` probe line in the ring; `SWEET HID` touch events |
| Boots, screen dark | panel/splash variant, or the ABL splash was not left lit | did MIUI's own boot logo ever show? |

## Where the risk actually is

Step 5 is cheap and reversible; steps 6 and beyond are not. The expensive
unknown is not the kernel — it is whether an iOS 16 root fits in 10 GiB of
`userdata` on a 2 GB device. Measure `userdata` in step 1 before investing in
the rootfs.
