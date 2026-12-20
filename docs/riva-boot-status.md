# Booting riva: first hardware run, 2026-11-30

The device layer had only ever been host-verified. This is what the first real
boots on a Redmi 5A 2/16 (unlocked bootloader, MIUI, Android 7.1.2) actually
did, in the order it happened, so the next session does not repeat it.

## 1. The boot image shape LK accepts

`fastboot boot` on riva refuses or kills several shapes. Every line below is a
real attempt against the same shim and the same kernel payload:

| Kernel field | LK's answer |
| --- | --- |
| shim, no DTB at all (`dtb offset` = 0) | `FAILED (remote: 'dtb not found')` |
| shim + QCDT v1, 5 entries, 20-byte entries | `dtb not found` |
| shim + QCDT v3, 116 entries, all 85 reference boards | `dtb not found` |
| shim + QCDT v3, 162 entries covering every plausible id encoding | `dtb not found` |
| shim + QCDT v2 (24-byte entries) | connection drop → `QHSUSB__BULK` |
| shim + the 85 bare FDTs, no table | connection drop → `QHSUSB__BULK` |
| **`gzip(shim)` + the 85 bare FDTs from the stock image** | **`Booting OKAY`, shim runs, XNU runs** |

So riva is not a QCDT board in practice. Its stock `boot.img` carries a gzip'd
`Image` followed by Qualcomm's bare reference FDTs, and LK hands that shape to
the kernel, which selects by `qcom,msm-id`/`qcom,board-id` itself. Reproducing
that shape is what booted:

```sh
python3 tools/mkgzimage.py shim/out/riva-shim-boot.img \
        /path/to/stock/boot.img shim/out/riva-shim-gz.img
```

The tool's output is byte-identical to the image that booted, so the packaging
is reproducible rather than hand-assembled. `tools/make_qcdt.py` still exists
(the table format is real and documented from dtbTool); it is simply not what
this bootloader wants.

`docs/riva-flash.md` step 2 still stands: the stock image has no QCDT table to
extract, and `resources/riva_appended_dtbs.bin` is not needed on this board.

## 2. What the first accepted boot printed

The shim ran, cleared the screen, and XNU printed to the framebuffer described
by the ADT (`b=90001000, w=720, h=1280, r=2160`) — the display path is exactly
what `mkadt.py` describes:

```
SWEET EARLY 1: arm_init entered (MMU on)
SWEET EARLY 2: PE_init_platform done
...
SWEET EARLY 20: kprintf startup complete
Initialize_screen: b=90001000, w=000002d0, h=00000500, r=00000870, d=00000008
pe_arm_init_interrupts: args: 0xfffffff007bc0730
pe_arm_map_interrupt_controller: soc_phys: 0x1000000
pe_arm_map_interrupt_controller: Failed to find the interrupt-controller.
pe_arm_init_debug: Failed to find cpu-debug-interface
SWEET GIC: cpu=0 mpidr=0x100 target=0x01 gic_iface=0
IOKit IOMD setownership ENABLED
ARM subsystem is initialized
Telemetry: Sampling all tasks once per 1 second
Scheduler: Default of clutch
Setting scheduler priority decay band limit 18
IPC_THREAD_PRIORITY subsystem is initialized
BMK subsystem is initialized
panic_trace: PE_arm_debug_enable_trace enter
panic_trace: PE_arm_debug_enable_trace exit
Registered coredump handler for kernel
Initializing serial KDP
SWEET PMGR: MMSC-SM8362 registered
ulock_initialize>thread_max=2560, ul1_hash_buckets=1024
SWEET pthread: libpthread-514.100.2 registered      <- last line, then nothing
```

`pe_arm_map_interrupt_controller` failing is inherited from santoni (identical
ADT structure); the `SWEET GIC` line right after shows patch `0167` works
around it and reads the banked target correctly (interface 0, target `0x01`,
virtual timer PPI 20).

The red area below the text is **unpainted ABL splash**, not a panic: the
console fills `0xFF000000` behind every glyph cell it writes, and it stopped
writing. No panic text appeared anywhere.

## 3. Where it stops

> **Correction (see §6):** the startup trace later showed this was not a
> startup-table stall. XNU reached `PE_lockdown_iokit`; the missing SweetCPU
> match left `kperf_init_early()` waiting in `ml_wait_max_cpus()`.

`SWEET pthread` is emitted by `STARTUP(EARLY_BOOT, STARTUP_RANK_SECOND, …)` in
patch `0019`, so the stall is inside XNU's early startup table: before
`bsd_init`, before IOKit, and before any driver (`SWEET CPU: boot CPU …
registered` never appears).

Two mistakes cost cycles and are worth recording:

* Editing the command line in the **boot image** does nothing. The shim takes
  the command line from the payload built by `tools/mkpayload.py`; `cpus=1`
  therefore never reached the kernel and SMP is still untested, not innocent.
* The persistent console ring (`sweetlog=1`, the last 4 MiB + 4 KiB of
  `userdata`) is only written by a thread that starts once the storage driver
  is up. It never ran, so the ring was empty — the screen is the only log at
  this stage.

The next instrumented build appends `startup_debug=1` to the **payload**
command line: `kernel_startup_initialize_upto()` then prints subsystem, rank
and function address before every startup entry, so the last line names the
function that hangs. `shim/out/riva-shim-trace.img` is that image.

## 4. Device facts measured on the phone

Fastboot (`product: riva`, `kernel: lk`, `secure: yes`) and a TWRP root shell:

| Fact | Value |
| --- | --- |
| `androidboot.verifiedbootstate` | `orange` — unlocked, unsigned images allowed |
| live device tree | `qcom,msm8917-qrd-sku5` (one of the 85 reference FDTs) |
| panel | `qcom,mdss_dsi_ili9881c_ebbg_c3b_720p_video` |
| ramdisk load address | LK relocates it to `0x83600000`, not the header's `0x81000000` |
| `dtbo` partition | **absent** — the boot image is the only DTB carrier |
| `userdata` | `10,601,086,464` B = 9.87 GiB (this decides whether a rootfs fits) |
| stock backups | `backup/boot.img`, `backup/recovery.img`, `backup/aboot.img`; `boot` verified against the device's own `sha256sum` (`c54abb30…`) |

## 5. State to resume from

> Superseded by §6–§7.

* MIUI stopped booting after the session's many hard resets and one flashed
  stock boot/recovery pair; `userdata` is the likely casualty. That partition
  is going to be replaced by the iOS rootfs anyway, but a wipe loses the
  phone's apps and photos, so it is the owner's decision.
* Nothing on the phone was ever written by the iOS boot attempts themselves:
  every boot was `fastboot boot` (RAM only).
* `shim/out/riva-shim-trace.img` (35,659,776 B) is ready and needs one boot to
  say which startup entry hangs.

## 6. Second hardware session: the startup stall was the missing CPU match

The trace boot (`incoming/1.jpg`) with `startup_debug=1` showed the whole
startup table through subsystem 16 and `kernel_startup_initialize_upto:
reached phase -1`, followed by the bootstrap markers through
`PE_lockdown_iokit`. The lines below that point were older console content:
the early console is an 80-row ring (720x1280, 8x16 cells) that wraps to the
top and never scrolls. The newest line was `PE_lockdown_iokit`; the earlier
`SWEET pthread` conclusion was wrong.

The first silent stall was `kperf_init_early()` waiting in
`ml_wait_max_cpus()`. The SweetCPU IOKit personality matched only
`qcom,kryo470` (MSM8937), while riva's CPU nodes use `qcom,kryo250`
(MSM8917). No CPU driver attached, so no processors were registered.
`0231-riva-sweetcpu-match.patch` adds the MSM8917 match.

With the match corrected, all four CPUs came up (`SWEET CPU: cpu=1..3 PSCI
CPU_ON rc=0`, `arm_cpu_init(): cpu 1..3 online`), XNU passed `bsd_init` and
the skywalk self-tests, and printed `bsd_autoconf: calling kminit`
(`incoming/2.jpg`). There is no console output between `kminit` and the eMMC
probe at `setconf`, so the next silent stage is not identified yet.
`0232-riva-debug-bsdinit.patch` enables the existing `bsd_init_kprintf`
markers (`bsd_init: calling ...`) to name that stage on the next CI kernel.
The workflow publishes the built kernel to the `riva-kernel` branch when the
commit message contains `[publish-kernel]`.

## 7. State to resume from (2026-12-18)

* Boots remain RAM-only (`fastboot boot`); no flash has been written.
* The `DEBUG_BSDINIT` kernel reaches eMMC/root setup and loops between
  `bsd_init: calling setconf` and `bsd_init: vfs_mountroot`. That is the
  root-mount retry loop: no valid HFS+ root is installed on `userdata` yet.
* The 16 GiB / 9.87 GiB `userdata` limit still applies to the rootfs plan.
* The correct iPhone X iOS 12.4.1 IPSW is now in the main workspace
  (`iPhone10,3,iPhone10,6_12.4.1_16G102_Restore.ipsw`; iPhone10,3/10,6,
  build 16G102, with `DeviceTree.d22ap.im4p`). It is not a userland for the
  XNU 8796/iOS 16 kernel; that needs the iOS 12/XNU 4903 chain. The iOS 16
  userland still needs iPhone X 16.7.16 (20H392). The old iPhone 5s 12.5.8
  IPSW in the other workspace is not useful for this port.

## 8. Root-mount gate and mockfs checkpoint (2026-12-18)

With `DEBUG_BSDINIT=1` the console moved past `kminit` and showed
`bsd_init: calling setconf` and `bsd_init: vfs_mountroot` repeating. That is
the root-mount retry loop, not a hang; the kernel is alive and has no valid
HFS+ root to mount yet.

Prepared boot images:

| Image | Purpose |
| --- | --- |
| `shim/out/riva-shim-bsdinit.img` | debug kernel, eMMC root (`rd=emmcroot0`) |
| `shim/out/riva-shim-mockfs.img` | debug kernel, built-in mockfs static init (`rd=md0`) |

The mockfs image tests exec/devfs/console without an iOS rootfs. The host
currently lacks `apfs-fuse`, `mkfs.hfsplus` and `fsck.hfsplus`, and sudo asks
for a password, so building an HFS+ root image here needs those tools or a
prebuilt image.

## 9. Final boot — iOS 16.7.16 on riva, touchscreen working (2026-12-20)

**Verified on the phone by the owner: iOS 16.7.16 (20H392) / XNU 8796 boots
and the touchscreen works.**

What the verified boot used:

- FTS kernel from commit `e1e31ec` (published on the `riva-kernel` branch);
  FocalTech FT5346 selected with `touchfts=1` (patch `0233`).
- iOS 16.7.16 HFS+ root on the repartitioned `userdata` p49.
- Rootfs migration record:
  `LastSystemVersion=20H392` plus
  `DMUserDataDisposition={'SyntheticDidUpgrade': False, 'buildVersion': '20H392'}`
  in `com.apple.migration.plist`, with ByHost `LastSystemVersion` files.
- CommCenter launchd jobs and `com.apple.CommCenter*.plist` disabled. Without
  this, CommCenter crash-loops (SIGSEGV) with no baseband and the boot does not
  present the UI.
- Debug overlay: `sweetfb_noconsole=0` **without** `sweetfb_console=1`; the
  console text overlays the GUI. `sweetfb_console=1` is console-only and hides
  the GUI.
- Boot image loaded with `fastboot boot` (RAM only); the boot partition stays
  stock.

Touch: the FT5346 FTS reports reach `SWEET HID`; the initial probe can return
-2 (count > 10 before the chip is ready) and the PMIC L10/L5 rails can report
-1, but runtime touch works. The FTS probe/rail cleanup is still pending.

The iOS rootfs image, Apple IPSW/DMG, and vendor firmware are local build
inputs and are not in this repository. See [status.md](status.md) and
[legal.md](legal.md).

### Setup Assistant follow-up

The first rootfs after touch (`1fbceef1`) still stopped in Setup Assistant at
"Apps & Data": it lacked the Setup-skip plists. Adding
`com.apple.purplebuddy`, `com.apple.purplebuddy.notbackedup`,
`com.apple.managedconfiguration.notbackedup`, and `com.apple.springboard`
(rootfs `46a6dd4b`) skipped Setup; the home screen and Settings are accessible
(2026-12-20). The front capacitive Menu/Home/Back keys have no function; the
side buttons (Power/Volume) are the supported input path, with final iOS
lock/wake and volume verification pending.
