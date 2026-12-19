# Phase 2 — iOS 12 on riva

```
status:  started 2026-12-19; valid IPSW/root extracted, XNU 4903 build needs a 10.14 toolchain
target:  XNU 4903 (iOS 12.4.1; exact kernel xnu-4903.272.1) + iPhone X (D22AP) iOS 12.4.1 userland
```

> **Update 2026-12-19:** a valid iPhone X global/GSM 12.4.1 (16G102) IPSW is
> in the workspace (SHA-256 `42b64dfa9b508719d4895d4aece2e35a037b1ca526f710a94e03ba97b8e0ad6a`),
> and `048-77461-095.dmg` extracts cleanly. The exact kernelcache reports
> `xnu-4903.272.1~1` (Darwin 18.7.0, RELEASE_ARM64_T8015); the latest public
> Apple tag on the 4903 line is `xnu-4903.270.47`, so that is the source base.
> `DeviceTree.d22ap.im4p` is extracted to `research/ipsw12/d22ap.adt`.
>
> **Toolchain gate:** the pinned `blacktop/darwin-xnu-build` used by the iOS 16
> CI supports only macOS 12.5+ and its history/tags never included 10.14.6;
> `pwn0rz/xnu-build` is hardcoded to xnu-8792.61.2. XNU 4903 therefore needs a
> macOS 10.14.6 / Xcode 10 build environment, or a modern-Xcode compatibility
> port, before step 2 can run. This is the current blocker for the iOS 12 chain.

Phase 1 (this branch) is iOS **16** / XNU **8796**. "iOS 12" is not a setting on
that tree: it is a different kernel source and a different userland. This file
is the honest accounting of what that costs, so the decision is made on facts.

## Why you probably do want it

The 2/16 variant has two ceilings, and the second is the hard one:

| Limit | riva 2/16 | iOS 16 chain | iOS 12 |
| --- | --- | --- | --- |
| Usable RAM budget | 640 MiB (`0x98000000`–`0xC0000000`, fixed by the 4 KiB bootstrap pmap) | fixed, and tight | fixed, comfortable |
| `userdata` | ~10 GiB | HFS+ root + two cryptexes; `mkiosroot.sh` defaults to **16 GiB** | single root volume, no cryptexes, roughly 3–4 GiB |

RAM is *not* improved by going to iOS 12 — the 640 MiB window is a boot-chain
constant, not an iOS limit. **Storage is what changes**, and on a 16 GB phone
that is likely decisive. Measure it first (`adb shell blockdev --getsize64
/dev/block/bootdevice/by-name/userdata`); if it is under ~11 GiB, plan on iOS 12
being required rather than preferred.

## What iOS 12 actually replaces

| Layer | Phase 1 (works today) | Phase 2 |
| --- | --- | --- |
| Kernel source | XNU 8796 (macOS 13.5) + 239 ordered patches | XNU 4903 (macOS 10.14.6; latest public `xnu-4903.270.47`; exact 12.4.1 kernelcache is `xnu-4903.272.1`) — **new chain** |
| Userland | iPhone X iOS 16 IPSW | iPhone X **iOS 12.4.1** IPSW (last iOS 12 for iPhone10,3) |
| Root volume | HFS+ image + OS/App cryptexes | HFS+ image, no cryptexes |
| Shared cache | chained fixups, `ignition_level=1`, dyld4 | classic bind opcodes, dyld3-era closures |
| ADT | `--device riva`, `/product` from iOS 16 D22AP tree | same builder, `/product` from the **iOS 12** D22AP tree |

### What carries over unchanged

These are device facts and tooling, not iOS API surface:

- the entire riva hardware description (addresses, CPU topology, `cpus=4`);
- `tools/mkadt.py` (the ADT schema itself barely changed between 4903 and 8796);
- `shim/` — the shim is kernel-agnostic. It loads a Mach-O, places the ADT and
  `boot_args`, and jumps. It does not care which XNU it starts;
- `tools/mkbootimg.py`, `tools/extract_qcdt.py`, the QCDT table and the boot.img
  geometry;
- the iOS-identity strategy (claim to be a D22AP so MobileGestalt is happy);
- everything learned about PM8937 key handling, the FT5x06 touch protocol, the
  ABL continuous-splash framebuffer, and the SDHCI core.

### What does not carry over

The 239 patches are written against 8796 internals. Between 4903 and 8796 the
arm64 pmap, the IOKit matching/registry code, the HID event stack,
IOMobileFramebuffer, and the whole boot path changed. They cannot be applied,
reordered, or "adjusted"; the ones that matter have to be rewritten against
4903 source. The *reasons* behind each patch carry over — which is most of the
value — but not the diffs.

Concretely, four things in the shim need work that phase 1 did not:

1. **`tools/mkpayload.py` resolves chained fixups.** A 4903 kernel predates
   them. It needs a classic-fixup path before it can package an iOS 12 kernel.
2. **4 KiB page entry** (`0082`/`0084`). Both kernels use 16 KiB pages on
   Apple hardware; the 4 KiB bootstrap pmap work must be redone against 4903's
   pmap, which is a different file layout.
3. **`/product` node.** Extract `DeviceTree.d22ap.im4p` from the **iOS 12**
   IPSW, not the iOS 16 one; `mkadt.py` reads it from `research/ipsw-x/`.
4. **`mkiosroot.sh`** simplifies: no `SYSTEMOS.dmg`/`APPOS.dmg`, no cryptex
   links, no `ignition_level`. It gets shorter, not longer.

## Ordered plan, cheapest gate first

Each step has a concrete pass condition. Stop at the first failure and fix it
there; do not stack unverified steps.

| # | Step | Pass condition |
| --- | --- | --- |
| 1 | Measure `userdata` on the phone | decides 16 vs 12; if > 11 GiB, iOS 16 may be viable and this plan unnecessary |
| 2 | Get `xnu-4903.270.47` (closest public tag to the exact 4903.272.1), build it for `MACHINE_CONFIG=SANTONI` on the macOS CI with **no** bring-up patches | compiles and links as a plain Mach-O |
| 3 | Port the build plumbing only (`0001`–`0085` equivalents: machine config, armv8.0 codegen, no PAN, 4 KiB entry, board target) | links; `mkpayload` packages it |
| 4 | Add the classic-fixup path to `mkpayload.py` | packaged payload passes `qemu-sweet.py` on the host |
| 5 | Boot it on riva with the existing shim and ADT, **no root** | shim lines, then XNU's own console, then a "no root" panic |
| 6 | Storage: SDHCI + HFS+ + mockfs against 4903 | kernel mounts the HFS+ image |
| 7 | Input: PM8937 keys, then FT5x06 touch | key events and touch reports in the log |
| 8 | Display: IOMobileFramebuffer onto the ABL splash buffer | kernel console renders on the panel |
| 9 | Userland: iOS 12.4.1 root, dyld cache, launchd | SpringBoard draws |

Steps 2–5 are the real risk. Steps 6–9 are known work with known answers from
phase 1, re-done against older APIs.

## What I need to start it

1. **The IPSW**: iPhone10,3 iOS **12.4.1** (not 12.5.7 — that release is for
   devices stuck on iOS 12, and the iPhone X is not one of them).
2. **A decision on the XNU source and build environment**: `xnu-4903.270.47`
   is the latest published 4903 tag (macOS 10.14.6); the exact iOS 12.4.1
   kernelcache is `xnu-4903.272.1~1`. The 4903 source needs a macOS 10.14.6 /
   Xcode 10 build environment or a modern-Xcode port; the current 12.5+
   `darwin-xnu-build` cannot build it.
3. **`userdata` size** from step 1.

## Recommendation

Do phase 1 first, and stop after step 5 of
[riva-flash.md](riva-flash.md) — a kernel console on the riva panel. That
proves the whole device layer (DTB, boot.img, shim, ADT, CPU topology, eMMC)
with the chain that is already known to work on this SoC family. Phase 2 then
changes exactly one variable: the kernel inside the payload.

Starting with iOS 12 means debugging a new kernel chain and a new device port
at the same time, with no working checkpoint in between.
