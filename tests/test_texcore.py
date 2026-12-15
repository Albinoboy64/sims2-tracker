"""(phase 4c) The core texture and package writers moved out of Studio (texcore.py, pkgwrite.py) and the QFS
compressor beside the reader (dbpf.qfs_compress). The writer fingerprints (test_writer_prints) prove Studio's output
didn't change; these check the moved code is the same code, and the new parts on their own."""
import os
import random
import unittest

import helpers  # noqa: F401  (puts the repo on the path)
import dbpf
import pkgwrite
import texcore


class MovedTests(unittest.TestCase):
    def test_studio_uses_the_core_copies(self):
        try:
            from studio import cc_check, dbpf_write, paint, recolour
        except ImportError:
            self.skipTest("Studio isn't part of this copy")
        self.assertIs(paint.dxt, texcore.dxt)
        self.assertIs(paint.see_through, texcore.see_through)
        self.assertIs(paint.dxt_levels, texcore.dxt_levels)
        self.assertIs(recolour.mip_levels, texcore.mip_levels)
        self.assertIs(dbpf_write.package_bytes, pkgwrite.package_bytes)
        self.assertEqual((cc_check.MAX_PACKAGE, cc_check.MAX_RESOURCES, cc_check.MAX_RESOURCE), (64 << 20, 4096, 16 << 20))

    def test_core_never_imports_studio(self):
        for name in ("texcore.py", "pkgwrite.py", "texshrink.py"):
            with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), name), encoding="utf-8") as f:
                self.assertNotIn("studio", "".join(l for l in f if l.startswith(("import", "from"))), name)


class ResizeTests(unittest.TestCase):
    def test_same_size_is_the_same_bytes(self):
        px = bytes(range(64))
        self.assertEqual(texcore.resize(4, 4, px, 4, 4), px)

    def test_halving_averages(self):
        px = bytes([0, 0, 0, 255, 100, 100, 100, 255, 200, 200, 200, 255, 100, 100, 100, 255])
        self.assertEqual(texcore.resize(2, 2, px, 1, 1), bytes([100, 100, 100, 255]))

    def test_three_to_two_weights_the_middle_texel(self):
        px = bytes([0] * 4 + [90] * 4 + [180] * 4)
        self.assertEqual(list(texcore.resize(3, 1, px, 2, 1)), [30] * 4 + [150] * 4)

    def test_growing_repeats(self):
        out = texcore.resize(1, 1, bytes([1, 2, 3, 4]), 4, 2)
        self.assertEqual(out, bytes([1, 2, 3, 4]) * 8)

    def test_wrong_size_refused(self):
        with self.assertRaises(ValueError):
            texcore.resize(2, 2, bytes(15), 1, 1)

    def test_nearest_power_of_two(self):
        for n, want in ((1000, 1024), (700, 512), (768, 1024), (1500, 1024), (3, 4), (1, 1), (5000, 1024)):
            self.assertEqual(texcore.nearest_power_of_two(n), want, n)
        self.assertEqual(texcore.nearest_power_of_two(1000, most=512), 512)
        self.assertTrue(texcore.power_of_two(1024))
        self.assertFalse(texcore.power_of_two(1000))
        self.assertFalse(texcore.power_of_two(0))


class QfsTests(unittest.TestCase):
    def round_trip(self, data):
        packed = dbpf.qfs_compress(data)
        self.assertEqual(bytes(dbpf.qfs_decompress(packed, size=len(data))), data)
        return packed

    def test_round_trips(self):
        rnd = random.Random(4)
        cases = [b"", b"a", b"abc", b"abcd" * 3, bytes(1000), bytes(rnd.getrandbits(8) for _ in range(5000)),
                 b"".join(bytes([rnd.randrange(4)]) * rnd.randrange(1, 40) for _ in range(3000))]
        for data in cases:
            with self.subTest(n=len(data)):
                self.round_trip(data)

    def test_far_matches(self):
        """A 4-byte match more than 16 KB back (the helper's fix of 13 Dec) and one 100 KB back."""
        rnd = random.Random(7)
        block = bytes(rnd.getrandbits(8) for _ in range(20000))
        data = block + bytes(rnd.getrandbits(8) for _ in range(100000)) + block[:9000] + block[:4] + b"x"
        packed = self.round_trip(data)
        self.assertLess(len(packed), len(data))

    def test_repeats_get_smaller(self):
        data = b"texture " * 50000
        self.assertLess(len(self.round_trip(data)), len(data) // 20)

    def test_past_the_limit_refused(self):
        with self.assertRaises(ValueError):
            dbpf.qfs_compress(bytes(dbpf.QFS_MAX))

    def test_damaged_blocks_refused_not_crashing(self):
        """Every byte of a compressed block changed in turn: the reader says Damaged or reads something, never
        anything else."""
        data = b"The Sims 2 texture " * 40
        packed = bytearray(dbpf.qfs_compress(data))
        for k in range(4, len(packed)):
            for v in (0, 0xFF, packed[k] ^ 0x5A):
                bad = bytearray(packed)
                bad[k] = v
                try:
                    dbpf.qfs_decompress(bytes(bad), size=len(data))
                except dbpf.Damaged:
                    pass


class PackageTests(unittest.TestCase):
    def test_layout(self):
        raw = pkgwrite.package_bytes([(2, 1, 1, 0, b"b"), (1, 1, 1, 0, b"a")])
        entries, compressed, inst2 = dbpf.read_index(lambda o, n: raw[o:o + n], len(raw))
        self.assertEqual([e[:4] for e in entries], [(1, 1, 1, 0), (2, 1, 1, 0)])
        self.assertTrue(inst2)
        self.assertEqual(compressed, {})

    def test_refusals(self):
        for bad in ([], [(1, 1, 1, 0, b"")], [(1, 1, 1, 0, b"a"), (1, 1, 1, 0, b"b")], [(-1, 1, 1, 0, b"a")]):
            with self.assertRaises(ValueError):
                pkgwrite.package_bytes(bad)


if __name__ == "__main__":
    unittest.main()
