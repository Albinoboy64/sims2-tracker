"""Make for the game, stage 1: recipes for recolours (studio/paint.py: styles of colour, a painted layer, the smaller
picture format) and the recolour made from them. In memory only: a stand-in for the game's parts (test_recolour's),
nothing read from a real install. Skipped where the studio folder isn't present (Sims 2 Tracker Classic)."""
import math
import struct
import unittest
import zlib

import helpers  # noqa: F401  (puts the repo on the path)

try:
    import face3d
    from studio import cc_check as cc
    from studio import dbpf_write as w
    from studio import paint
    from studio import recolour as rc
    from test_recolour import FakeGame, world
except ImportError:
    paint = rc = None

RED, BLUE = [200, 30, 30], [30, 60, 200]


def png(width, height, rgba, filters=(0,), rgb=False, chunks=()):
    """A PNG made here, each row with the next of `filters` (0-4) so every one the reader takes is tried."""
    bpp = 3 if rgb else 4
    px = bytes(b for k in range(0, len(rgba), 4) for b in rgba[k:k + bpp])
    stride = width * bpp
    raw, prev = bytearray(), bytes(stride)
    for y in range(height):
        line = px[y * stride:(y + 1) * stride]
        f = filters[y % len(filters)]
        out = bytearray(stride)
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b, c = prev[i], prev[i - bpp] if i >= bpp else 0
            if f == 0:
                pred = 0
            elif f == 1:
                pred = a
            elif f == 2:
                pred = b
            elif f == 3:
                pred = (a + b) // 2
            else:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else b if pb <= pc else c
            out[i] = (line[i] - pred) & 255
        raw += bytes([f]) + out
        prev = line

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    head = struct.pack(">IIBBBBB", width, height, 8, 2 if rgb else 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + b"".join(chunk(t, d) for t, d in chunks)
            + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b""))


def picture(width, height, alpha=255):
    return bytes(v for k in range(width * height) for v in ((k * 37) % 256, (k * 11) % 256, (k * 5) % 256, alpha))


def plain(**kw):
    return dict({"style": "even", "colour": RED, "second": BLUE, "amount": 50}, **kw)


@unittest.skipIf(paint is None, "Studio isn't part of this copy")
class Recipes(unittest.TestCase):
    def test_a_colour_is_every_picture_even_in_it(self):
        got = paint.recipe_from((1, 2, 3), 2)
        self.assertEqual([r["style"] for r in got], ["even", "even"])
        self.assertEqual(got[0]["colour"], (1, 2, 3))

    def test_a_full_recipe(self):
        lay = png(4, 4, picture(4, 4))
        got = paint.recipe_from({"textures": [plain(style="ombre", amount=30, layer=lay), "keep"]}, 2)
        self.assertEqual((got[0]["style"], got[0]["amount"], got[0]["second"], got[1]), ("ombre", 30, tuple(BLUE), "keep"))
        self.assertEqual(got[0]["layer"], (4, 4, picture(4, 4)))
        self.assertEqual(paint.main_colour(got), tuple(RED))

    def test_refusals(self):
        bad = [({"textures": ["keep"]}, 1, "nothing new"), ({"textures": [plain()]}, 2, "each of"),
               ({"textures": [plain(style="zigzag")]}, 1, "style"), ({"textures": [plain(amount=4)]}, 1, "5 to 95"),
               ({"textures": [plain(amount=96)]}, 1, "5 to 95"), ({"textures": [plain(amount=True)]}, 1, "5 to 95"),
               ({"textures": [plain(amount=50.0)]}, 1, "5 to 95"), ({"textures": [plain(colour=[1, 2])]}, 1, "colours"),
               ({"textures": [plain(second=[1, 2, True])]}, 1, "colours"), ({"textures": [plain(more=1)]}, 1, "reads"),
               ({"textures": [{"style": "even"}]}, 1, "reads"), ({"textures": "keep"}, 1, "reads"), ({"textures": [], "x": 1}, 0, "reads"),
               ({"textures": [plain(layer="data:image/png")]}, 1, "too large"), ([1, 2], 1, "colours"), ("red", 1, "reads"),
               ({"textures": [plain(layer=b"x" * (paint.MAX_LAYER_BYTES + 1))]}, 1, "too large")]
        for obj, n, why in bad:
            with self.assertRaisesRegex(paint.PaintError, why, msg=repr(obj)[:80]):
                paint.recipe_from(obj, n)

    def test_a_recipes_name_is_steady_and_changes_with_it(self):
        a = paint.recipe_from({"textures": [plain(style="tips")]}, 1)
        self.assertEqual(paint.recipe_key(a), paint.recipe_key(paint.recipe_from({"textures": [plain(style="tips")]}, 1)))
        others = [plain(style="ombre"), plain(amount=51), plain(second=[1, 1, 1]), plain(style="tips", layer=png(2, 2, picture(2, 2)))]
        keys = {paint.recipe_key(paint.recipe_from({"textures": [o]}, 1)) for o in others}
        self.assertEqual(len(keys | {paint.recipe_key(a)}), 5)


@unittest.skipIf(paint is None, "Studio isn't part of this copy")
class Pictures(unittest.TestCase):
    def test_every_row_filter_and_rgb(self):
        px = picture(16, 8, 200)
        self.assertEqual(paint.png_read(png(16, 8, px, filters=(0, 1, 2, 3, 4))), (16, 8, px))
        solid = bytearray(px)
        solid[3::4] = b"\xff" * (16 * 8)
        self.assertEqual(paint.png_read(png(16, 8, px, filters=(4, 3, 2, 1, 0), rgb=True)), (16, 8, bytes(solid)))

    def test_the_trackers_own_png_and_ancillary_chunks(self):
        px = picture(8, 8)
        self.assertEqual(paint.png_read(face3d.png(8, 8, px)), (8, 8, px))
        self.assertEqual(paint.png_read(png(8, 8, px, chunks=[(b"tEXt", b"a\0b")])), (8, 8, px))

    def test_refusals(self):
        good = png(8, 8, picture(8, 8))
        head = good.index(b"IHDR")
        broken = [b"", good[:20], b"GIF89a" + good[6:], good[:-5], good.replace(b"IEND", b"IENX"),
                  good[:head + 4] + bytes([good[head + 4] ^ 1]) + good[head + 5:],        # (a damaged header: its check fails)
                  png(8, 8, picture(8, 8), chunks=[(b"PLTE", b"\0\0\0")]),                 # (a chunk it must understand)
                  png(6, 8, picture(6, 8)), png(2048, 1, bytes(2048 * 4)), png(8, 8, picture(8, 8))[:-12]]
        for d in broken:
            with self.assertRaises(paint.PaintError):
                paint.png_read(d)
        for depth, ctype, inter in ((16, 6, 0), (8, 3, 0), (8, 6, 1), (8, 0, 0)):
            h = struct.pack(">IIBBBBB", 8, 8, depth, ctype, 0, 0, inter)
            d = good[:head - 4] + struct.pack(">I", 13) + b"IHDR" + h + struct.pack(">I", zlib.crc32(b"IHDR" + h) & 0xFFFFFFFF) + good[head + 21:]
            with self.assertRaises(paint.PaintError):
                paint.png_read(d)

    def test_a_short_or_long_picture_is_refused(self):
        def with_data(raw):
            c = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
            return (b"\x89PNG\r\n\x1a\n" + c(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 6, 0, 0, 0))
                    + c(b"IDAT", zlib.compress(raw)) + c(b"IEND", b""))
        self.assertEqual(paint.png_read(with_data(bytes(18)))[:2], (2, 2))
        for raw in (bytes(17), bytes(19), b"\x07" + bytes(17)):
            with self.assertRaises(paint.PaintError):
                paint.png_read(with_data(raw))


def quad(top=1.9, low=1.5):
    """A flat strip of 'hair' facing +y: its texture's top row at the top (z up), uv (0, 0) at the top left."""
    pos = [(-0.1, 0.1, top), (0.1, 0.1, top), (-0.1, 0.1, low), (0.1, 0.1, low)]
    uv = [(0, 0), (1, 0), (0, 1), (1, 1)]
    return pos, uv, [(0, 1, 2), (1, 3, 2)]


@unittest.skipIf(paint is None, "Studio isn't part of this copy")
class Shape(unittest.TestCase):
    def test_height_runs_down_the_part_whatever_its_picture(self):
        pos, uv, tris = quad()
        maps = paint.uv_maps([(pos, uv, tris, 0)], 2)
        self.assertEqual(sorted(maps), [0])                      # (a picture nothing draws is left out)
        hs = maps[0][0]
        row = lambda y: sum(hs[y * paint.MAP:(y + 1) * paint.MAP]) / paint.MAP
        self.assertLess(row(0), 0.02)
        self.assertGreater(row(paint.MAP - 1), 0.98)
        self.assertTrue(all(row(y) <= row(y + 1) + 1e-9 for y in range(paint.MAP - 1)))
        flipped = paint.uv_maps([(pos, [(u, 1 - v) for u, v in uv], tris, 0)], 1)[0][0]   # (the picture upside down)
        self.assertGreater(flipped[0], 0.98)

    def test_the_turn_round_the_head_wraps_smoothly(self):
        # a ring of strips round the head: across and along stay a unit pair everywhere, even at the back
        pos, uv, tris = [], [], []
        for k in range(8):
            for j in (k, k + 1):
                a = 2 * math.pi * j / 8
                pos += [(math.sin(a) * 0.1, math.cos(a) * 0.1, 1.9), (math.sin(a) * 0.1, math.cos(a) * 0.1, 1.5)]
                uv += [(j / 8, 0), (j / 8, 1)]
            b = 4 * k
            tris += [(b, b + 2, b + 1), (b + 2, b + 3, b + 1)]
        hs, sn, cs = paint.uv_maps([(pos, uv, tris, 0)], 1)[0]
        self.assertTrue(all(abs(s * s + c * c - 1) < 1e-6 for s, c in zip(sn, cs)))
        share = paint.second_share(paint.recipe_from({"textures": [plain(style="streaks", amount=40)]}, 1)[0], (hs, sn, cs), 64, 64)
        self.assertTrue(0.1 < sum(share) / len(share) < 0.6)
        self.assertTrue(all(0.0 <= s <= 1.0 for s in share))

    def test_styles(self):
        the_map = paint.rows_map()
        r = lambda **kw: paint.recipe_from({"textures": [plain(**kw)]}, 1)[0]
        self.assertIsNone(paint.second_share(r(), the_map, 8, 8))
        om = paint.second_share(r(style="ombre", amount=50), the_map, 1, 32)
        self.assertEqual((om[0], om[-1]), (0.0, 1.0))
        self.assertTrue(all(a <= b for a, b in zip(om, om[1:])))
        tips = paint.second_share(r(style="tips", amount=20), the_map, 1, 64)
        self.assertEqual(tips[: 64 * 7 // 10], [0.0] * (64 * 7 // 10))
        self.assertEqual(tips[-1], 1.0)
        st = paint.second_share(r(style="streaks", amount=50), the_map, 64, 4)
        self.assertEqual(st, paint.second_share(r(style="streaks", amount=50), the_map, 64, 4))   # (the same every time)
        thin = paint.second_share(r(style="streaks", amount=10), the_map, 64, 4)
        self.assertLess(sum(thin), sum(st))


@unittest.skipIf(paint is None, "Studio isn't part of this copy")
class Painting(unittest.TestCase):
    def test_even_is_the_077_recolour(self):
        size, _, px = FakeGame().px
        recipe = paint.recipe_from((40, 90, 220), 1)[0]
        self.assertEqual(rc.painted(size, size, px, recipe), rc.recolour_pixels(size, size, px, (40, 90, 220))[0])

    def test_the_second_colour_goes_where_the_style_says(self):
        size, _, px = FakeGame().px
        recipe = paint.recipe_from({"textures": [plain(style="ombre", amount=50)]}, 1)[0]
        got = rc.painted(size, size, px, recipe)
        top = rc.mean_lab(size, 2, got[:size * 2 * 4])
        low = rc.mean_lab(size, 2, got[-size * 2 * 4:])
        self.assertGreater(top[1], 20)       # (red at the top: a* high)
        self.assertLess(low[2], -20)         # (blue at the ends: b* low)
        self.assertEqual(got[3::4], px[3::4])

    def test_a_layer_keeps_the_shading_and_its_clear_parts_leave_the_colour(self):
        size, _, px = FakeGame().px
        layer = bytearray(picture(size, size))
        for k in range(size * size):
            layer[4 * k:4 * k + 4] = bytes((20, 200, 40, 255 if k < size * size // 2 else 0))
        recipe = paint.recipe_from({"textures": [plain(layer=png(size, size, bytes(layer)))]}, 1)[0]
        got = rc.painted(size, size, px, recipe)
        even = rc.recolour_pixels(size, size, px, tuple(RED))[0]
        half = size * size // 2 * 4
        self.assertEqual(got[half:], even[half:])                            # (clear: the colour below)
        self.assertTrue(all(got[4 * k + 1] > got[4 * k] for k in range(size * size // 2)))   # (green where it's painted)
        lum = lambda d, k: sum(d[4 * k:4 * k + 3])
        pairs = [(a, b) for a in range(0, size * size // 2, 3) for b in range(1, size * size // 2, 5) if lum(px, a) > lum(px, b) + 40]
        self.assertTrue(pairs)
        self.assertTrue(all(lum(got, a) >= lum(got, b) for a, b in pairs))  # (its light and dark stay)
        self.assertEqual(got[3::4], px[3::4])

    def test_a_flat_layer_is_laid_on_as_drawn(self):
        # (Phase 6: a photo in a painting or on a wall, where the old picture's light and dark would show through it)
        size, _, px = FakeGame().px
        layer = bytes((20, 200, 40, 255)) * (size * size)
        shaded = rc.painted(size, size, px, paint.recipe_from({"textures": [plain(layer=png(size, size, layer))]}, 1)[0])
        flat = paint.recipe_from({"textures": [plain(layer=png(size, size, layer), flat=True)]}, 1)[0]
        got = rc.painted(size, size, px, flat)
        self.assertEqual(set(zip(got[0::4], got[1::4], got[2::4])), {(20, 200, 40)})
        self.assertGreater(len(set(zip(shaded[0::4], shaded[1::4], shaded[2::4]))), 1)
        self.assertEqual(got[3::4], px[3::4])

    def test_flat_is_a_true_or_false_and_names_the_recipe(self):
        lay = png(2, 2, picture(2, 2))
        for v in (1, "yes", None):
            with self.assertRaisesRegex(paint.PaintError, "reads"):
                paint.recipe_from({"textures": [plain(layer=lay, flat=v)]}, 1)
        shaded = paint.recipe_from({"textures": [plain(layer=lay)]}, 1)
        self.assertNotIn("flat", shaded[0])
        self.assertEqual(paint.recipe_from({"textures": [plain(layer=lay, flat=False)]}, 1), shaded)
        self.assertNotIn("flat", paint.recipe_from({"textures": [plain(flat=True)]}, 1)[0])   # (nothing to lay on)
        flat = paint.recipe_from({"textures": [plain(layer=lay, flat=True)]}, 1)
        self.assertNotEqual(paint.recipe_key(flat), paint.recipe_key(shaded))
        self.assertEqual(paint.recipe_key(shaded), "%06x" % (zlib.crc32(("even:c81e1e:1e3cc8:50:%08x" % (
            zlib.crc32(shaded[0]["layer"][2]) ^ 2 << 16 ^ 2)).encode()) & 0xFFFFFF))   # (as before Phase 6)

    def test_a_layer_of_another_size(self):
        size, _, px = FakeGame().px
        for side in (4, 32):
            layer = png(side, side, bytes((0, 0, 255, 255)) * side * side)
            got = rc.painted(size, size, px, paint.recipe_from({"textures": [plain(layer=layer)]}, 1)[0])
            self.assertTrue(all(got[4 * k + 2] >= got[4 * k] for k in range(size * size)))


@unittest.skipIf(paint is None, "Studio isn't part of this copy")
class Smaller(unittest.TestCase):
    def roundtrip(self, width, height, rgba):
        levels = rc.mip_levels(width, height, rgba)
        fmt, out = paint.dxt_levels(width, height, levels)
        for k, lv in enumerate(out):
            lw, lh = max(1, width >> (len(out) - 1 - k)), max(1, height >> (len(out) - 1 - k))
            self.assertEqual(len(lv), ((lw + 3) // 4) * ((lh + 3) // 4) * (8 if fmt == 4 else 16))
        return fmt, face3d.dxt_decode(out[-1], width, height, fmt)

    def test_solid_pictures_are_dxt1_and_close(self):
        # (a shaded cloth: colours along one line in each block, as real textures mostly are; on the game's own
        # hair and a wedding dress the smaller format measured 39 and 42 dB against 32-bit, 12 Dec)
        px = bytes(v for y in range(32) for x in range(32) for t in [(x * 5 + y * 3) / 248] for v in
                   (round(60 + 150 * t), round(30 + 90 * t), round(20 + 40 * t), 255))
        fmt, back = self.roundtrip(32, 32, px)
        self.assertEqual(fmt, 4)
        diffs = [abs(a - b) for a, b in zip(back, px)]
        self.assertLessEqual(sum(diffs) / len(diffs), 1.5)
        self.assertLessEqual(max(diffs), 8)
        self.assertEqual(back[3::4], px[3::4])
        # a ramp both ways inside each block can't lie on one line: the format's own limit, about 5 off on average
        ramp = bytes(v for y in range(32) for x in range(32) for v in (x * 8, y * 8, 128, 255))
        diffs = [abs(a - b) for a, b in zip(self.roundtrip(32, 32, ramp)[1], ramp)]
        self.assertLessEqual(sum(diffs) / len(diffs), 4)

    def test_see_through_pictures_are_dxt5_and_keep_their_edges(self):
        px = bytes(v for y in range(16) for x in range(16) for v in (90, 60, 30, 0 if x < 8 else 255 if y < 8 else 128))
        fmt, back = self.roundtrip(16, 16, px)
        self.assertEqual(fmt, 8)
        self.assertEqual(back[3::4], px[3::4])
        self.assertLessEqual(max(abs(a - b) for a, b in zip(back, px)), 6)

    def test_one_colour_and_tiny_sizes(self):
        for c in ((0, 0, 0), (255, 255, 255), (17, 200, 3)):
            fmt, back = self.roundtrip(8, 8, bytes(c + (255,)) * 64)
            self.assertTrue(all(abs(a - b) <= 4 for a, b in zip(back, bytes(c + (255,)) * 64)), c)
        self.roundtrip(1, 1, bytes((1, 2, 3, 255)))
        self.roundtrip(2, 8, bytes((1, 2, 3, 9)) * 16)


@unittest.skipIf(paint is None, "Studio isn't part of this copy")
class Making(unittest.TestCase):
    def test_a_recipe_in_the_smaller_format_passes_the_checker(self):
        g = FakeGame()
        recipe = {"textures": [plain(style="streaks", amount=40, layer=png(16, 16, picture(16, 16, 90)))]}
        got = rc.make(g, "2c17b74a:00000001", recipe, "Bea", small=True)
        tex = [cc.read_rcol(r[4], r[0])["block"] for r in got["resources"] if r[0] == cc.T["TXTR"]]
        self.assertEqual([t["format"] for t in tex], [8])                 # (the stand-in's texture has see-through texels)
        self.assertTrue(got["name"].endswith("_s") and "_r" in got["name"])
        rep = cc.check(w.package_bytes(got["resources"]), world())
        self.assertTrue(rep.ok, rep.problems)
        self.assertEqual(rc.make(g, "2c17b74a:00000001", recipe, "Bea", small=True)["resources"], got["resources"])
        self.assertEqual(got["hairtone"], "red")                           # (listed under its main colour)
        big = rc.make(g, "2c17b74a:00000001", recipe, "Bea")
        self.assertNotEqual({r[:3] for r in big["resources"]}, {r[:3] for r in got["resources"]})   # (both can be in the game)

    def test_a_kept_picture_keeps_the_games_material(self):
        g = FakeGame()
        mat2 = w.material("s2t_game_hat", "SimSkin", [("stdMatBaseTextureName", "ufhat")], ["ufhat"])
        U, I, S = 0xEB61E4F7, 0x0C264712, 0x0B8BEA18
        own = [x for x in g.parts["2c17b74a:00000001"] if not x[1].startswith("override") and x[1] != "numoverrides"]
        g.parts["2c17b74a:00000001"] = own + [(U, "numoverrides", 2), (U, "override0resourcekeyidx", 2), (I, "override0shape", 0),
                                              (S, "override0subset", "hair"), (U, "override1resourcekeyidx", 3),
                                              (I, "override1shape", 0), (S, "override1subset", "hat")]
        g.family = lambda fam: []
        g.parts_list = lambda key: [(0xE519C933, 0x1C0532FA, 0xFFE4E09C, 0xB77679DA), (0xFC6EB1F7, 0x1C0532FA, 0xFF5E8692, 0x92D0B032),
                                    g.mat[:4], mat2[:4]]
        mats = {g.mkey: g.mat[4], mat2[:3]: mat2[4]}
        g.ref = lambda t, gg, i: mats.get((t, gg, i))
        g.texture = lambda name, want=1024: g.px if name in ("ufhair-brown", "ufhat") else None
        pl = rc.plan(g, "2c17b74a:00000001")
        self.assertEqual((pl["textures"], pl["labels"]), (["ufhair-brown", "ufhat"], ["hair", "hat"]))
        got = rc.make(g, "2c17b74a:00000001", {"textures": [plain(), "keep"]}, "x")
        idr = next(r for r in got["resources"] if r[0] == cc.T["3IDR"] and r[2] == next(x for x in got["resources"] if x[0] == cc.T["GZPS"])[2])
        refs = cc.read_idr(idr[4])
        self.assertIn(tuple(mat2[:4]), refs)                 # (the hat's material is the game's)
        self.assertNotIn(tuple(g.mat[:4]), refs)             # (the hair's is the new one)
        self.assertEqual([r[0] for r in got["resources"]].count(cc.T["TXTR"]), 1)
        self.assertEqual(len(rc.previews(g, "2c17b74a:00000001", {"textures": [plain(), "keep"]}, 16)), 2)

    def test_a_material_the_part_never_draws_stays_the_games(self):
        g = FakeGame()
        other = w.material("s2t_game_hair_grey", "SimSkin", [("stdMatBaseTextureName", "ufhair-grey")], ["ufhair-grey"])
        g.parts_list = lambda key: [(0xE519C933, 0x1C0532FA, 0xFFE4E09C, 0xB77679DA), (0xFC6EB1F7, 0x1C0532FA, 0xFF5E8692, 0x92D0B032),
                                    g.mat[:4], other[:4]]
        self.assertEqual(rc.plan(g, "2c17b74a:00000001")["textures"], ["ufhair-brown"])

    def test_the_family_list_answers_its_first_question(self):
        class Ins:
            idx = {"gzps": {"a:1": ["n", 0, "fam"], "a:2": ["m", 0, "fam"], "a:3": ["o", 0, ""]}}
        src = rc.InstallSource(Ins(), None)
        self.assertEqual(src.family("fam"), ["a:1", "a:2"])
        self.assertEqual(src.family("other"), [])


if __name__ == "__main__":
    unittest.main()
