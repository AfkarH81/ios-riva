# ios-riva

Experimental iOS 16 / XNU 8796 bring-up for the Xiaomi Redmi 5A (`riva`),
Qualcomm MSM8917 and Adreno 308 — a port of
[ios-santoni](https://github.com/console-ramoops/ios-santoni).

| Document | Contents |
| --- | --- |
| [status](status.md) | current verified result and limits |
| [detailed status](docs/status.md) | exact build, touch, GPU/limits, provenance |
| [riva port report](docs/riva-port.md) | what differs from santoni, what was changed, what is verified |
| [running it on riva](docs/riva-flash.md) | backup, QCDT extraction, boot image, first boot, logs |
| [boot status](docs/riva-boot-status.md) | what the real riva boots have reached and what stalled |
| [iOS 12 plan](docs/ios12-plan.md) | why iOS 12 is a separate kernel chain, and what it costs |
| [legal](docs/legal.md) | copyright, provenance, no-binary redistribution policy |
| [partition tools](tools/riva-partitions/README.md) | public-safe v2 repartition and factory-restore TWRP zips for riva |

> **Status 2026-12-20: iOS 16.7.16 / XNU 8796 boots on the Redmi 5A
> (`riva`), the touchscreen works, and Setup Assistant is skipped to the
> home screen/Settings.** The iOS HFS+ root lives in the repartitioned
> `userdata` p49; test images are loaded with `fastboot boot` (RAM only), and
> the boot partition remains stock. Side buttons (Power/Volume) are the
> supported input path; the front capacitive Menu/Home/Back keys have no
> function. The GPU is an Adreno 308 (A3xx); the inherited A505/A5xx GPU chain
> is disabled and A3xx acceleration is not implemented yet. See
> [status](status.md) and
> [detailed status](docs/status.md). Build the kernel with
> `.github/workflows/xnu.yml` (macOS) and the boot image with
> `.github/workflows/riva-image.yml` (Linux).

MSM8917 is the same die family as MSM8937, and riva's GIC, TLMM, eMMC
controller, ABL splash framebuffer, PM8937 key wiring and touch bus are
bit-identical to santoni's. The port is the 4-core single-cluster topology, the
per-board ADT and boot-image packaging, and an older FocalTech touch
generation that the existing driver already auto-detects. See the
[port report](docs/riva-port.md) for the address-by-address comparison.

The text below describes the inherited santoni bring-up, whose device-driver
family name (`santoni_*`) is kept throughout this tree.

## Inherited santoni status

The device boots the iOS interface with CPU display rendering, touch and
physical buttons. Development now includes an A505 submission path, owned GPU
buffers, Mesa freedreno/IR3, an EAGL adapter and an explicitly enabled UI loader.
Shader-driven iOS UI acceleration remains unproven on hardware.

## Inherited santoni GPU status — 2026-11-11

The table below is the santoni A505 GPU status inherited from ios-santoni.
It is not a riva GPU result: riva is A308/A3xx and has no acceleration backend
in this tree.

| Area | Verified status |
| --- | --- |
| Boot and CPU display | iOS UI works on identified hardware builds |
| Input | Touch, Power lock/wake and both volume buttons work on identified builds |
| Delivery baseline | Four Cortex-A53 cores and a configured 30 Hz CPU display path |
| GPU power and command processor | Power/clock checks and controlled command markers have hardware evidence |
| GPU copies | Two full-screen offscreen BGRA copy/readback jobs have hardware evidence |
| Panel presentation | GPU copies followed by CPU BGR24 presentation have hardware evidence |
| Mesa / EAGL / UI loader | Built and screened for Cortex-A53; kernel and adapter contracts tested |
| Shader UI and sustained 30 Hz | No accepted hardware proof yet |
| Wallpaper | Separate static-overlay draft; absent from the current delivered rootfs |
| PAS / TrustZone | Structural firmware checks and allocation are separate from authentication; PAS authentication remains unproven |

The latest audited development checkpoint is
`a688893`.
Its kernel and GLES/loader CI builds passed. The complete scalar, launcher,
renderer-client, live-copy and UI binary contracts also passed. Patch 0230 adds
bounded startup traces around renderer admission and VFS operations. A four-core,
30 Hz GLES/Mesa UI trial was delivered with an explicitly requested power-test
skip. The latest user report describes a console with no Apple logo or visible
error; its exact boot filename and current log are pending. Hardware qualification
and shader UI remain unproven. Earlier results apply to their identified kernels.

[Detailed status and evidence](docs/santoni-gpu-status.md) ·
[GPU implementation plan](docs/santoni-gpu-plan.md)

## Graphics architecture

The intended UI path is CoreAnimation/OpenGL ES through the EAGL adapter,
Mesa Gallium freedreno and IR3, the Santoni IOKit client, and the A505 backend.
CPU panel conversion and physical input remain the fallback. Metal and hardware
video decoding are separate capabilities.

GPU roles are explicitly selected by the controlled boot packager:

| Role | Behavior |
| --- | --- |
| Mode 0 | GPU diagnostic disabled |
| Mode 1 | Power/clock/readback and restoration diagnostic; UI acceleration disabled |
| Mode 2 | Command-processor/SMMU diagnostic |
| Mode 3 | Separately enabled execution, copy or renderer trials |
| Allocation preflight | Owned staging only; no SMC |
| Scalar SCM probe | Convention, availability and PAS-ID13 queries; no firmware upload or PAS load/auth/reset |

The userspace renderer uses `santonigpu_renderer=1` with the graphics/raster/GLES
roles and `santonigpu_ui=0`. The latter selects the userspace route rather than
the separate kernel UI-copy bridge. An enabled route is not a hardware result.
The packager binds each image to its commit, CI run, kernel hash and binary
certificates. Higher modes require the same kernel's identified power/input pass
by default. The renderer's explicit `--skip-mode1` option records omitted hardware
validation and keeps all software gates; it does not establish UI acceleration.

## Source and validation

| Path | Purpose |
| --- | --- |
| `xnu/patches/` | Numbered production changes applied to XNU in order |
| `tools/` | Firmware intake, actual-binary audits, controlled packaging and graphics adapters |
| `tests/` | Native C/C++ and Python contracts against reconstructed production sources |
| `shim/` | Boot shim and command-line recipe |
| `resources/` | Vendor and reference implementations |

The repository contains source and validation tools. Apple runtime files, iOS
rootfs/DMG/IPSW images, device firmware, vendor blobs, and device captures are
not distributed here; they must be supplied separately by the builder.
Reconstructed sources and build artifacts are not substitutes for numbered
production patches.
Inherited Sweet/Topaz patch and shim names remain because Santoni depends on
that ordered source chain. Removing them would change the tested build.

Stored host-test receipts use `${PROJECT_ROOT}`, `${HOST_TMP}` and `${HOST_HOME}`
for machine paths. Each edited receipt identifies its original hash; recorded
results, source/input hashes, test cases and compiler flags are retained.

Local validation uses Python, clang/LLVM, git and bash:

```sh
git diff --check
bash tests/run_tests.sh
python3 -m unittest tests.test_santoni_gpu_driver
python3 -m unittest tests.test_santoni_gpu_prepare tests.test_santoni_gpu_boot_gates tests.test_santoni_gpu_kernel_audit
```

Native contracts use O0, O2 and UBSan. Kernel CI uses macOS 15, Xcode 16.0 and
`iig --deployment-target 13.5` for the XNU 8796 target. Downloaded binaries are
screened for Cortex-A53 instruction compatibility, real-register MMIO stores,
barriers, ownership and bounded failure paths.

## Project limits

This is research software with relaxed security and substantial unsupported
hardware. Experimental kernels use temporary RAM boot. The iOS HFS+ root resides
in `userdata`; writing a root image replaces that partition's contents. Boot
partitions, the partition table and the CPU display/input fallback are preserved
by the controlled bring-up process.

Source tests, binary models and CI validate software contracts. Hardware claims
require identified device results; allocation, command markers and successful
library linking do not establish shader pixels, UI performance or PAS acceptance.

## Copyright and redistribution

This repository contains build scripts, patches, tests, and documentation only.
It does not contain Apple iOS binaries/frameworks, iOS rootfs/DMG/IPSW images,
device firmware, vendor blobs, device dumps, serials/IMEI, or Apple screenshots.
Builders must supply their own legally obtained Apple and vendor files. See
[docs/legal.md](docs/legal.md) for the full provenance and redistribution
statement.
