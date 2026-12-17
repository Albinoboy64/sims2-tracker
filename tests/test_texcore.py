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


# (17 Dec 2026) mip_levels, dxt, _colour_block and _fit were written out to make skin tones quicker (about 2.5 times).
# Below are the plain versions they replaced, as they were, so the quicker ones are proved to give the same bytes.
def _plain_mip_levels(width, height, rgba):
    """Every size of a texture, smallest first, each half the last (2 by 2 averaged), as BGRA (the game's 32-bit
    order)."""
    levels = [(width, height, rgba)]
    while width > 1 or height > 1:
        nw, nh = max(1, width // 2), max(1, height // 2)
        src = levels[-1][2]
        out = bytearray(nw * nh * 4)
        for y in range(nh):
            for x in range(nw):
                xs = (2 * x, min(width - 1, 2 * x + 1)) if width > 1 else (0, 0)
                ys = (2 * y, min(height - 1, 2 * y + 1)) if height > 1 else (0, 0)
                q = 4 * (y * nw + x)
                for j in range(4):
                    out[q + j] = sum(src[4 * (yy * width + xx) + j] for yy in ys for xx in xs) // 4
        levels.append((nw, nh, bytes(out)))
        width, height = nw, nh
    bgra = []
    for lw, lh, px in reversed(levels):
        b = bytearray(px)
        b[0::4], b[2::4] = px[2::4], px[0::4]
        bgra.append(bytes(b))
    return bgra


def _plain_colour_block(px):
    """8 bytes of DXT colour for 16 RGB(A) texels (four-colour mode: c0 > c1, so no texel is cut out)."""
    n = len(px)
    mr, mg, mb = (sum(p[j] for p in px) / n for j in range(3))
    # the line through the colours: the covariance's main direction (a few power steps)
    cov = [[0.0] * 3 for _ in range(3)]
    for p in px:
        d = (p[0] - mr, p[1] - mg, p[2] - mb)
        for i in range(3):
            for j in range(3):
                cov[i][j] += d[i] * d[j]
    v = [1.0, 1.0, 1.0]
    for _ in range(6):
        v = [sum(cov[i][j] * v[j] for j in range(3)) for i in range(3)]
        m = max(abs(x) for x in v)
        if m < 1e-9:
            v = [1.0, 1.0, 1.0]
            break
        v = [x / m for x in v]
    proj = [(p[0] - mr) * v[0] + (p[1] - mg) * v[1] + (p[2] - mb) * v[2] for p in px]
    lo, hi = px[proj.index(min(proj))], px[proj.index(max(proj))]
    best = _plain_fit(px, texcore._565(hi), texcore._565(lo))
    if best[3] <= 48 * len(px):   # (close already, about 4 a channel: most blocks of a real texture)
        return texcore.struct.pack("<HHI", *best[:3])
    # then the two end colours that best fit the texels' choices (least squares), kept if they do better
    weights = (1.0, 0.0, 2 / 3, 1 / 3)
    ws = [weights[best[2] >> 2 * k & 3] for k in range(len(px))]
    a2 = sum(x * x for x in ws)
    b2 = sum((1 - x) * (1 - x) for x in ws)
    ab = sum(x * (1 - x) for x in ws)
    det = a2 * b2 - ab * ab
    if abs(det) > 1e-9:
        ends = []
        for j in range(3):
            ax = sum(x * p[j] for x, p in zip(ws, px))
            bx = sum((1 - x) * p[j] for x, p in zip(ws, px))
            ends.append((min(255, max(0, round((ax * b2 - bx * ab) / det))), min(255, max(0, round((bx * a2 - ax * ab) / det)))))
        again = _plain_fit(px, texcore._565(tuple(e[0] for e in ends)), texcore._565(tuple(e[1] for e in ends)))
        if again[3] < best[3]:
            best = again
    return texcore.struct.pack("<HHI", *best[:3])


def _plain_fit(px, c0, c1):
    """(c0, c1, index bits, squared error) of the texels on the line between two 565 colours, c0 > c1 (so no texel
    is cut out: four-colour mode)."""
    if c0 < c1:
        c0, c1 = c1, c0
    if c0 == c1:   # (one colour: every texel takes c0; c1 a step below so four-colour mode holds)
        if c0 == 0:
            c0, c1, bits = 1, 0, 0x55555555
        else:
            c1, bits = c0 - 1, 0
        pal = texcore._from565(c0 if bits == 0 else c1)
        return c0, c1, bits, sum((p[0] - pal[0]) ** 2 + (p[1] - pal[1]) ** 2 + (p[2] - pal[2]) ** 2 for p in px)
    a, b = texcore._from565(c0), texcore._from565(c1)
    pal = [a, b, tuple((2 * x + y) // 3 for x, y in zip(a, b)), tuple((x + 2 * y) // 3 for x, y in zip(a, b))]
    bits = err = 0
    for k, p in enumerate(px):
        d = [(p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2 + (p[2] - c[2]) ** 2 for c in pal]
        i = d.index(min(d))
        bits |= i << 2 * k
        err += d[i]
    return c0, c1, bits, err


def _plain_dxt(width, height, bgra, see_through):
    """One level (the game's BGRA order, as mip_levels gives) as DXT5 if see_through else DXT1."""
    out = bytearray()
    memo = {}
    for by in range(0, height, 4):
        for bx in range(0, width, 4):
            px = []
            for k in range(16):
                x, y = min(width - 1, bx + (k & 3)), min(height - 1, by + (k >> 2))
                q = 4 * (y * width + x)
                px.append((bgra[q + 2], bgra[q + 1], bgra[q], bgra[q + 3]))
            key = tuple(px) if see_through else tuple(p[:3] for p in px)
            got = memo.get(key)
            if got is None:
                got = _plain_colour_block(px)
                if see_through:
                    got = texcore._alpha_block([p[3] for p in px]) + got
                if len(memo) < 200000:
                    memo[key] = got
            out += got
    return bytes(out)


class QuickerSameBytes(unittest.TestCase):
    # a block of a game skin texture (afbodynaked-nude-s1) where adding a + b + c instead of sum() picked another end
    # colour: Python's sum() adds floats with compensation, so the power step has to stay sum()
    SKIN = [(227, 172, 141, 255), (227, 172, 142, 255), (227, 172, 142, 255), (227, 172, 142, 255), (227, 172, 141, 255),
            (227, 172, 141, 255), (227, 173, 141, 255), (227, 173, 141, 255), (227, 172, 141, 255), (225, 171, 140, 255),
            (225, 171, 140, 255), (226, 171, 140, 255), (225, 170, 139, 255), (225, 171, 140, 255), (225, 171, 140, 255),
            (227, 173, 141, 255)]

    def test_the_skin_block(self):
        self.assertEqual(texcore._colour_block(self.SKIN), _plain_colour_block(self.SKIN))
        self.assertEqual(texcore._colour_block(self.SKIN).hex(), "51e551ddaaaafebf")

    def test_mips_and_blocks_as_before(self):
        rnd = random.Random(7)
        for k in range(900):
            w, h = rnd.choice([1, 2, 3, 4, 5, 8, 16, 7, 12]), rnd.choice([1, 2, 3, 4, 6, 8, 16, 9])
            if k % 3 == 0:
                px = bytes(rnd.randrange(256) for _ in range(w * h * 4))
            elif k % 3 == 1:   # (near one colour, as most of a real texture is)
                base = [rnd.randrange(256) for _ in range(4)]
                px = bytes(min(255, max(0, base[i % 4] + rnd.randrange(-3, 4))) for i in range(w * h * 4))
            else:
                px = bytes(rnd.choice((0, 128, 255)) for _ in range(w * h * 4))
            levels = texcore.mip_levels(w, h, px)
            self.assertEqual(levels, _plain_mip_levels(w, h, px), (w, h))
            for see in (False, True):
                self.assertEqual(texcore.dxt(w, h, levels[-1], see), _plain_dxt(w, h, levels[-1], see), (w, h, see))

if __name__ == "__main__":
    unittest.main()
