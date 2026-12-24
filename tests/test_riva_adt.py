#!/usr/bin/env python3
"""Device-tree contracts for the MSM8937-family targets.

Guards the per-board numbers in tools/mkadt.py against the vendor/mainline
device trees they were taken from, so a topology edit cannot silently ship a
tree that disagrees with the silicon. Host-only: no device, no XNU checkout.

  python3 tests/test_riva_adt.py

Sources for the riva values:
  arch/arm64/boot/dts/qcom/msm8917.dtsi            (GIC, TLMM, sdhc_1, cpus)
  arch/arm64/boot/dts/qcom/msm8917-xiaomi-wingtech.dtsi
      (framebuffer_mem 0x90001000 720x1280x3, gpio-keys 91, i2c3 touch)
"""
import glob
import os
import re
import struct
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import adt      # noqa: E402
import mkadt    # noqa: E402


def tree(device):
    return adt.parse(adt.serialize(mkadt.build(device=device)))[0]


def child(node, name):
    for c in node.children:
        if c.name == name:
            return c
    raise AssertionError(f'no child {name!r} under {node.name!r}')


def u32(prop):
    return struct.unpack('<I', prop)[0]


def u64(prop):
    return struct.unpack('<Q', prop)[0]


def cstrs(prop):
    return [x.decode() for x in prop.split(b'\0') if x]


class RivaTopology(unittest.TestCase):
    """MSM8917: four Cortex-A53, one cluster, one L2."""

    @classmethod
    def setUpClass(cls):
        cls.root = tree('riva')
        cls.cpus = child(cls.root, 'cpus')

    def test_four_cpus_only(self):
        self.assertEqual(len(self.cpus.children), 4)
        self.assertEqual([c.name for c in self.cpus.children],
                         ['cpu0', 'cpu1', 'cpu2', 'cpu3'])

    def test_physical_ids_are_the_aff1_cluster(self):
        # msm8917.dtsi: cpu@100..cpu@103. Cluster 0 does not exist on MSM8917.
        self.assertEqual([u32(c.prop('reg')) for c in self.cpus.children],
                         [0x100, 0x101, 0x102, 0x103])

    def test_logical_ids_and_boot_cpu(self):
        self.assertEqual([u32(c.prop('cpu-id')) for c in self.cpus.children],
                         [0, 1, 2, 3])
        # XNU requires the boot CPU to be logical CPU 0; LK boots on 0x100.
        self.assertEqual([c.prop('state').rstrip(b'\0') for c in self.cpus.children],
                         [b'running', b'stopped', b'stopped', b'stopped'])

    def test_single_cache_domain(self):
        self.assertEqual({u32(c.prop('cluster-id')) for c in self.cpus.children}, {1})
        self.assertEqual({u32(c.prop('l2-cache-id')) for c in self.cpus.children}, {1})
        self.assertEqual({u32(c.prop('die-cluster-id')) for c in self.cpus.children}, {1})

    def test_core_compat_is_not_kryo470(self):
        for c in self.cpus.children:
            compat = cstrs(c.prop('compatible'))
            self.assertEqual(compat[0], 'arm,cortex-a53')
            self.assertNotIn('qcom,kryo470', compat,
                             'kryo470 is the MSM8937 naming, not MSM8917')


class RivaIdentity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tree('riva')

    def test_ios_identity_stays_iphone_x(self):
        compat = cstrs(self.root.prop('compatible'))
        self.assertEqual(compat[:2], ['D22AP', 'iPhone10,3'])
        self.assertEqual(self.root.prop('model').rstrip(b'\0'), b'iPhone10,3')

    def test_silicon_is_riva(self):
        compat = cstrs(self.root.prop('compatible'))
        self.assertIn('xiaomi,riva', compat)
        self.assertIn('qcom,msm8917', compat)
        self.assertNotIn('qcom,msm8937', compat)

    def test_firmware_version_names_the_board(self):
        chosen = child(self.root, 'chosen')
        self.assertEqual(chosen.prop('firmware-version').rstrip(b'\0'), b'riva-shim')

    def test_dram_window_matches_the_shared_budget(self):
        chosen = child(self.root, 'chosen')
        # Both boards: carve-outs end at 0x92280000 and the 4K bootstrap pmap
        # maps one 1 GiB L1 entry, so 0x98000000 + 640 MiB tops out at 0xC0000000.
        self.assertEqual(u64(chosen.prop('dram-base')), 0x98000000)
        self.assertEqual(u64(chosen.prop('dram-size')), 0x28000000)
        self.assertEqual(0x98000000 + 0x28000000, 0xC0000000)


class RivaPeripherals(unittest.TestCase):
    """Every address here is identical to santoni's, and that is the point."""

    @classmethod
    def setUpClass(cls):
        cls.root = tree('riva')

    def test_continuous_splash_framebuffer(self):
        fb = child(self.root, 'sweet-fbcon')
        reg = struct.unpack('<2Q', fb.prop('reg'))
        self.assertEqual(reg, (0x90001000, 720 * 1280 * 3))
        self.assertEqual(u32(fb.prop('width')), 720)
        self.assertEqual(u32(fb.prop('height')), 1280)
        self.assertEqual(u32(fb.prop('stride')), 720 * 3)
        self.assertEqual(u32(fb.prop('depth')), 24)

    def test_qgic2_addresses(self):
        gic = child(child(self.root, 'arm-io'), 'gic')
        gicd, gicd_size, gicc, gicc_size = struct.unpack('<4Q', gic.prop('reg'))
        soc_base = 0x01000000
        self.assertEqual((soc_base + gicd, soc_base + gicc), (0x0b000000, 0x0b002000))
        self.assertEqual((gicd_size, gicc_size), (0x1000, 0x1000))
        # GICv2 PPI 20 is the virtual timer on this SoC family.
        self.assertEqual(u32(gic.prop('virtual-timer-intid')), 20)

    def test_emmc_controller(self):
        sdhci = child(self.root, 'santoni-sdhci')
        # msm8917.dtsi sdhc_1: reg = <hc 0x07824900 0x500>, <core 0x07824000 0x800>
        self.assertEqual(struct.unpack('<2Q', sdhci.prop('reg')), (0x07824000, 0x1000))
        self.assertEqual(struct.unpack('<2Q', sdhci.prop('hc-reg')), (0x07824900, 0x500))
        self.assertEqual(u32(sdhci.prop('bus-width')), 8)

    def test_button_contract(self):
        buttons = child(self.root, 'buttons')
        self.assertEqual(cstrs(buttons.prop('button-names')), ['volup', 'voldown', 'hold'])
        # D22AP userland: no Home button.
        self.assertEqual(u32(buttons.prop('home-button-type')), 2)


class SantoniUnchanged(unittest.TestCase):
    """The existing board must not drift while riva is added."""

    def test_still_eight_cpus(self):
        root = tree('santoni')
        cpus = child(root, 'cpus')
        self.assertEqual(len(cpus.children), 8)
        self.assertEqual([u32(c.prop('reg')) for c in cpus.children],
                         [0x100, 0x101, 0x102, 0x103, 0x000, 0x001, 0x002, 0x003])

    def test_both_clusters_are_distinct_cache_domains(self):
        root = tree('santoni')
        clusters = {u32(c.prop('l2-cache-id')) for c in child(root, 'cpus').children}
        self.assertEqual(clusters, {0, 1})

    def test_unchanged_identity(self):
        compat = cstrs(tree('santoni').prop('compatible'))
        self.assertIn('xiaomi,santoni', compat)
        self.assertIn('qcom,msm8937', compat)


class CpuDriverMatch(unittest.TestCase):
    """A CPU node can only get a driver if its compatible is in the KCT."""

    @staticmethod
    def sweetcpu_names():
        names = set()
        for path in glob.glob(os.path.join(ROOT, 'xnu/patches/*.patch')):
            text = open(path, encoding='utf-8', errors='replace').read()
            for match in re.finditer(
                    r"'IOClass'\s*=\s*SweetCPU;.*?"
                    r"'IONameMatch'\s*=\s*'([^']+)'", text, re.S):
                names.add(match.group(1))
        return names

    def test_every_board_matches_a_cpu_personality(self):
        names = self.sweetcpu_names()
        self.assertIn('qcom,kryo470', names)
        self.assertIn('qcom,kryo250', names)
        for device in mkadt.DEVICES:
            with self.subTest(device=device):
                cpu = child(tree(device), 'cpus').children[0]
                self.assertTrue(set(cstrs(cpu.prop('compatible'))) & names,
                                f'{device}: no SweetCPU match in KCT')


class DeviceSelection(unittest.TestCase):
    def test_unknown_device_is_rejected(self):
        with self.assertRaises(SystemExit):
            mkadt.build(device='no-such-board')

    def test_env_default(self):
        old = os.environ.get('SWEET_ADT_DEVICE')
        try:
            os.environ['SWEET_ADT_DEVICE'] = 'riva'
            root = adt.parse(adt.serialize(mkadt.build()))[0]
            self.assertEqual(len(child(root, 'cpus').children), 4)
        finally:
            if old is None:
                os.environ.pop('SWEET_ADT_DEVICE', None)
            else:
                os.environ['SWEET_ADT_DEVICE'] = old

    def test_every_declared_device_builds(self):
        for name in mkadt.DEVICES:
            with self.subTest(device=name):
                blob = adt.serialize(mkadt.build(device=name))
                root, consumed = adt.parse(blob)
                self.assertEqual(consumed, len(blob))
                self.assertGreater(len(child(root, 'cpus').children), 0)


class DisplayCanvas(unittest.TestCase):
    @staticmethod
    def canvas(root):
        disp0 = child(child(root, 'arm-io'), 'disp0')
        return u32(disp0.prop('canvas-width')), u32(disp0.prop('canvas-height'))

    def test_iphone8plus_logical_canvas_matches_boot_arg(self):
        root = adt.parse(adt.serialize(mkadt.build(
            device='iphone8plus', native=True, canvas=(828, 1472))))[0]
        self.assertEqual(self.canvas(root), (828, 1472))
        chosen = child(root, 'chosen')
        self.assertEqual(u32(chosen.prop('display-scale')), 2)

    def test_default_native_canvas_stays_panel_sized(self):
        root = adt.parse(adt.serialize(mkadt.build(
            device='iphone8plus', native=True)))[0]
        self.assertEqual(self.canvas(root), (720, 1280))


if __name__ == '__main__':
    unittest.main()
