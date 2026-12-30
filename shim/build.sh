#!/usr/bin/env bash
# Build the freestanding shim and wrap it in an Android boot.img v0.
#
# DEVICE selects the target of the MSM8937-family boards this tree supports:
#   santoni  Redmi 4X,   MSM8937, 8x A53, Adreno 505
#   riva     Redmi 5A,   MSM8917, 4x A53, Adreno 308   (default on this branch)
#
#   DEVICE=riva shim/build.sh            # shim + empty ramdisk diagnostics
#   DEVICE=riva shim/build.sh kernel.macho   # paid load of a built XNU
set -euo pipefail
set -euo pipefail

DEVICE="${DEVICE:-riva}"
case "$DEVICE" in
santoni) CPUS=8 ;;
riva)    CPUS=4 ;;
*) echo "error: unknown DEVICE=$DEVICE (want santoni or riva)" >&2; exit 1 ;;
esac
export SWEET_ADT_DEVICE="$DEVICE"

PAYLOAD="${1:-}"
[ -n "$PAYLOAD" ] && [ -f "$PAYLOAD" ] && PAYLOAD="$(realpath "$PAYLOAD")"

cd "$(dirname "$0")"

CC="${CC:-clang}"
OBJCOPY="${OBJCOPY:-llvm-objcopy}"
READELF="${READELF:-llvm-readelf}"
NM="${NM:-llvm-nm}"
LD="${LD:-ld.lld}"
HOST_CC="${HOST_CC:-clang}"

CFLAGS="-target aarch64-linux-gnu -O2 -ffreestanding -nostdlib -fno-pic -fno-jump-tables -mgeneral-regs-only -mstrict-align -fno-stack-protector -Wall -Wextra"

mkdir -p out

for f in start.S shim.c console.c mmu.c fdt.c loader.c gic.c timer.c wdt.c; do
	$CC $CFLAGS -c $f -o out/${f%.*}.o
done

# The image runs wherever ABL puts it with no relocation pass: only the
# header's image_size (start.o, linked at 0) may be an absolute address.
abs=$($READELF -r out/shim.o out/console.o out/mmu.o out/fdt.o out/loader.o out/gic.o out/timer.o out/wdt.o | grep -c ABS64 || true)
[ "$abs" = 0 ] || { echo "error: $abs absolute relocations in C objects" >&2; exit 1; }

$LD -T shim.ld --build-id=none -N \
	out/start.o out/shim.o out/console.o out/mmu.o out/fdt.o out/loader.o out/gic.o out/timer.o out/wdt.o -o out/shim.elf

$OBJCOPY -O binary out/shim.elf out/Image

# Pad to image_size so .bss/stacks exist as zeroed bytes.
size=$((16#$($NM out/shim.elf | awk '$3=="_end"{print $1}')))
truncate -s "$size" out/Image

# Build static Mach-O PID 1 init test program
echo "Building static Mach-O PID 1 init (santoni-init.S)..."
$CC -target arm64-apple-ios16.0 -c ../tools/santoni-init.S -o out/santoni-init.o
python3 ../tools/mkinit.py out/santoni-init.o out/init.macho

# Ramdisk: an xnu payload (tools/mkpayload.py) if given as $1, else an empty
# newc cpio -> diagnostics.
RAMDISK="out/ramdisk.bin"
# Use one command line for the payload and Android wrapper. Physical touch
# replaces automatic input; keep the normal muted-console baseline for the GPU
# boot-arg contract, and select the riva FTS/FT5346 touch protocol. For a
# bring-up image with the visible console, set SHIM_CONSOLE_DEBUG=1.
# santoni_varfix/santonirpm/santoniperf are the inherited driver-family
# switches (the driver C files keep the santoni_ prefix on every board of this
# family), not a board check. Only CPUS and the trailing board label are
# target-specific here.
CMDLINE="debug=0x14e serial=3 disable_kprintf_output=0 sweetfb_native=1 sweetfb_noconsole=1 sweetfb_hz=30 sweetlog=1 sweetfb_stayon=1 sweethidtest=0 touchfts=1 santoni_varfix=1 cpus=$CPUS sweetcpufreq=0 sweetbattery=0 rd=emmcroot0 emmcrw=1 rootrw=1 unentitled_ios_sim_launch=1 launchd_unsecure_cache=1 wdt=-1 wdt_test=no_user_checkin ignition_level=1 -v keepsyms=1 $DEVICE"
if [ "${SHIM_CONSOLE_DEBUG:-0}" = 1 ]; then
	CMDLINE="${CMDLINE/sweetfb_noconsole=1/sweetfb_noconsole=0}"
fi
# riva returns to the native 720x1280 panel: the iPhone X 1125x2436 scaling
# experiment is disabled for CPU cost, and the rdar:45025538 banner is
# accepted. The shared baseline above stays valid for the santoni GPU
# boot-arg contract. Keep the display on only for console-debug runs.
if [ "$DEVICE" = riva ]; then
	CMDLINE="${CMDLINE/sweetbattery=0/sweetbattery=1}"
	if [ "${SHIM_CONSOLE_DEBUG:-0}" != 1 ]; then
		CMDLINE="${CMDLINE/sweetfb_stayon=1/sweetfb_stayon=0}"
	fi
fi
# The native 720x1280@2 panel is 360x640 points, but the iPhone 8 Plus product
# lays out the keyboard and Control Center for 414x736 points. Present an
# 828x1472@2 logical screen and let SweetFramebuffer scale it to the panel.
# Set SWEETFB_LOGICAL=0 to build the old native-surface control image.
LOGICAL_W=""
LOGICAL_H=""
if [ "${ADT_DEVICE:-$DEVICE}" = iphone8plus ] && [ "${SWEETFB_LOGICAL:-1}" != 0 ]; then
	LOGICAL_W="${SWEETFB_LOGICAL_W:-828}"
	LOGICAL_H="${SWEETFB_LOGICAL_H:-1472}"
	CMDLINE="$CMDLINE sweetfb_logical_w=$LOGICAL_W sweetfb_logical_h=$LOGICAL_H"
fi
# Always materialise the ADT. mkpayload needs it, and it is also the only way to
# see exactly what the kernel will be told without a running device:
#   python3 ../tools/adt.py dump "out/$DEVICE.adt"
ADT_DEVICE="${ADT_DEVICE:-$DEVICE}"
ADT_ARGS="--native --device $ADT_DEVICE"
# IOMobileFramebuffer.framework sizes the userland canvas from disp0's
# canvas-width/height. It must match the logical surface the kernel
# advertises, otherwise the UI creates a panel-sized (720x1280) canvas and
# the logical (828x1472) swap surfaces stay blank on the panel.
if [ -n "$LOGICAL_W" ]; then
	ADT_ARGS="$ADT_ARGS --canvas ${LOGICAL_W}x${LOGICAL_H}"
fi
if [ -n "${ADT_DISPLAY_SCALE:-}" ]; then
	ADT_ARGS="$ADT_ARGS --display-scale $ADT_DISPLAY_SCALE"
fi
python3 ../tools/mkadt.py "out/$DEVICE.adt" $ADT_ARGS

if [ -n "$PAYLOAD" ]; then
	magic=$(python3 -c "import sys; f=open(sys.argv[1],'rb'); b=f.read(4); print(b.hex())" "$PAYLOAD" 2>/dev/null || true)
	if [ "$magic" = "cffaedfe" ] || [ "$magic" = "feedfacf" ]; then
		echo "Detected raw Mach-O kernel ($PAYLOAD). Packing with mkpayload.py..."
		python3 ../tools/mkpayload.py "$PAYLOAD" "out/$DEVICE.adt" out/payload.bin --cmdline "$CMDLINE" --ramdisk out/init.macho
		RAMDISK="out/payload.bin"
	else
		RAMDISK="$PAYLOAD"
	fi
else
	if command -v cpio >/dev/null 2>&1; then
		(cd out && rm -rf rd && mkdir rd && cd rd && find . | cpio -o -H newc --quiet | gzip -9 > ../ramdisk.bin)
	else
		python3 -c 'import gzip; h=b"07070100000000000000000000000000000000000000010000000000000000000000000000000000000000000000000000000b00000000TRAILER!!!\0\0\0\0"; open("out/ramdisk.bin","wb").write(gzip.compress(h + b"\0"*(512-len(h)), compresslevel=9))'
	fi
fi

# Append the Qualcomm device tree table (QCDT) so LK finds a matching DTB at
# kernel_addr + image_size. Extract it from the *stock* boot.img of the target;
# see tools/extract_qcdt.py. Without it LK has no DTB for the board and the
# bootloader will not hand the shim a /chosen node.
DTBS="../resources/${DEVICE}_appended_dtbs.bin"
if [ -f "$DTBS" ]; then
	cat "$DTBS" >> out/Image
else
	echo "warning: $DTBS missing: LK will have no DTB for $DEVICE" >&2
	echo "         (boot.img is still built; extract the table from stock first)" >&2
fi

# Packaging: wrap in boot.img v0 using tools/mkbootimg.py
python3 ../tools/mkbootimg.py \
	--kernel out/Image \
	--ramdisk "$RAMDISK" \
	--output "out/$DEVICE-shim-boot.img" \
	--base 0x80000000 \
	--pagesize 2048 \
	--header_version 0 \
	--cmdline "$CMDLINE"

# Host render of the console layout
$HOST_CC -O2 -Wall -I. -o out/host_test console.c host_test.c && ./out/host_test

# Host unit test for GICv2 MMIO lifecycle
$HOST_CC -O2 -Wall -I. -o out/gic_test gic_test.c && ./out/gic_test

# Host unit test for Mach-O segment unroller and boot_args
# The host test supplies its own image-end symbol: ELF reserves `_end`.
$HOST_CC -O2 -Wall -I. -DSHIM_IMAGE_END_SYMBOL=shim_image_end \
	-o out/loader_test loader_test.c loader.c && ./out/loader_test

# Phase 4 storage: SDHCI register mock, hardened GPT (CRC32 + SYSTEM log
# fence) and console log ring, plus unified-diff structure of xnu/patches.
# Fails the build if any of them regress or a Santoni patch is malformed.
# riva ships Adreno 308 and the GPU path disabled: the A505 graphics contracts
# do not describe this board (and assume a macOS host). Everything else runs.
if [ "$DEVICE" = riva ]; then
	export SWEET_SKIP_GRAPHICS_TESTS=1
fi
HOST_CC="$HOST_CC" OUT_DIR="$PWD/out" bash ../tests/run_tests.sh

ls -l out/Image "out/$DEVICE.adt" "out/$DEVICE-shim-boot.img"
