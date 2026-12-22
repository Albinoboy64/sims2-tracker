"""Shrinking oversized textures in a package (texshrink.py). Temporary folders only.
Since phase 4c texshrink is core code only (texcore, pkgwrite), so these run without the studio folder too."""
import hashlib
import os
import shutil
import struct
import tempfile
import time
import unittest
from unittest import mock

import helpers
import dbpf
import texshrink as ts

import pkgwrite as w

T_TXMT = 0x49596978
T_ODD = 0x12345678     # a resource type nothing here knows


def levels_for(fmt, side, height=None, count=None):
    """Levels smallest first, each filled with its own byte (so a kept level can be told apart)."""
    height = height or side
    n = count or ts._full_chain(side, height)
    out = []
    for k in range(n - 1, -1, -1):
        lw, lh = max(1, side >> k), max(1, height >> k)
        out.append(bytes([k + 1]) * ts.level_bytes(fmt, lw, lh))
    return out


def s7(text):
    b = text.encode("latin1")
    return bytes([len(b)]) + b


def rcol_head(block, t, name, version):
    return (struct.pack("<2I", 0xFFFF0001, 0) + struct.pack("<2I", 1, t) + s7(block) + struct.pack("<2I", t, version)
            + s7("cSGResource") + struct.pack("<2I", 0, 2) + s7(name))


def txtr_bytes(name, width, height, fmt, levels):
    """A texture whose levels are bytes (kept inside) or names (kept in a LIFO), smallest first."""
    body = struct.pack("<4I", width, height, fmt, len(levels)) + struct.pack("<f2I", 1.0, 1, 0) + s7("")
    body += struct.pack("<I", len(levels))
    for lv in levels:
        body += (b"\1" + s7(lv)) if isinstance(lv, str) else (b"\0" + struct.pack("<I", len(lv)) + lv)
    return rcol_head("cImageData", ts.T_TXTR, name, 9) + body + struct.pack("<2I", 0xFFFFFFFF, 0x41200000)


def lifo_bytes(name, width, height, data):
    return rcol_head("cLevelInfo", ts.T_LIFO, name, 7) + struct.pack("<4I", width, height, 0, len(data)) + data


def load(path):
    with open(path, "rb") as f:
        return f.read()


def save(path, data):
    with open(path, "wb") as f:
        f.write(data)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def textures_in(path):
    """{name: read texture, with its bytes} of every texture in a package."""
    pkg = dbpf.Package(path)
    out = {}
    for e in pkg.of_type(ts.T_TXTR):
        d = pkg.data(e)
        tx = ts._read_txtr(d)
        tx["raw"] = d
        out[tx["name"]] = tx
    return out


class ShrinkTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.t0 = time.monotonic()

    def path(self, name):
        return os.path.join(self.tmp, name)

    def write(self, name, resources):
        """A package of resources (type, group, instance, bytes): laid out by the tracker's own writer (index type 2)
        where it can, or as the game's own are (type 1) for parts bigger than that writer takes (16 MB)."""
        p = self.path(name)
        if max(len(r[3]) for r in resources) > 16 << 20:
            return helpers.package(p, [r + (False,) for r in resources])
        with open(p, "wb") as f:
            f.write(w.package_bytes([(t, g, i, 0, d) for t, g, i, d in resources]))
        return p

    def shrink(self, src, min_side=2048):
        dst = self.path("out.package")
        before = sha(src)
        report = ts.shrink(src, dst, min_side)
        self.assertEqual(sha(src), before, "the source was changed")
        self.assertEqual(ts.plan(src, min_side), report, "plan() and shrink() disagree")
        self.assertEqual(ts.plan(dst, min_side)["textures"], [], "the copy still has something to shrink")
        self.assertFalse([n for n in os.listdir(self.tmp) if n.endswith(".tracker-part")])
        return dst, report

    def assert_others_kept(self, src, dst):
        """Every resource but textures, their LIFOs and the compression list is the same in the copy."""
        a, b = dbpf.Package(src), dbpf.Package(dst)
        got = {e[:4]: b.data(e) for e in b.entries}
        for e in a.entries:
            if e[0] not in (ts.T_TXTR, ts.T_LIFO, dbpf.T_DIR):
                self.assertEqual(got[e[:4]], a.data(e), f"resource {e[:4]} changed")

    # ---- the quick way: the texture's own smaller sizes

    def test_each_format_2048_and_4096(self):
        res, n = [], 0
        for fmt in (4, 5, 8, 1, 2):
            for side in (2048, 4096):
                n += 1
                res.append((ts.T_TXTR, 0x1C050000, n, txtr_bytes(f"tex_{fmt}_{side}_txtr", side, side, fmt,
                                                                  levels_for(fmt, side))))
        res.append((T_ODD, 1, 2, b"keep me as I am"))
        src = self.write("big.package", res)
        dst, report = self.shrink(src)
        self.assertEqual(len(report["textures"]), 10)
        self.assertEqual(report["skipped"], [])
        got = textures_in(dst)
        for t in report["textures"]:
            side, fmt = t["width"], int(t["name"].split("_")[1])
            want = 1024
            self.assertEqual((t["new_width"], t["new_height"]), (want, want))
            nf = {5: 8, 1: 8, 2: 4}.get(fmt, fmt)   # (owner, 20 Dec: only DXT1 or DXT5 written, the gate's rules)
            self.assertEqual(t["remade"], nf != fmt)
            self.assertEqual(t.get("new_format"), {8: "DXT5", 4: "DXT1"}[nf] if nf != fmt else None)
            tx = got[t["name"]]
            self.assertEqual((tx["w"], tx["h"], tx["fmt"]), (want, want, nf))
            levels = tx["pictures"][0][1]
            self.assertEqual(len(levels), 11)                            # 1024 down to 1 by 1
            self.assertEqual(struct.unpack_from("<I", tx["raw"], tx["at"] + 12)[0], 11)
            k = side.bit_length() - want.bit_length()
            if nf == fmt:
                for j, lv in enumerate(levels):                          # the original's own smaller sizes
                    self.assertEqual(lv[3], levels_for(fmt, side)[j])
            self.assertEqual(t["bytes_after"], ts.chain_bytes(nf, want, want, 11))
            self.assertEqual(t["bytes_before"], ts.chain_bytes(fmt, side, side, 11 + k))
            self.assertEqual(t["format"], {4: "DXT1", 5: "DXT3", 8: "DXT5"}.get(fmt, "raw"))
        self.assertEqual(report["bytes_before"], sum(t["bytes_before"] for t in report["textures"]))
        self.assert_others_kept(src, dst)
        self.assertLess(os.path.getsize(dst), os.path.getsize(src) / 3)

    def test_nothing_to_shrink_is_an_exact_copy(self):
        src = self.write("small.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("s_txtr", 1024, 512, 4, levels_for(4, 1024, 512))),
                                           (T_ODD, 1, 2, b"x")])
        dst, report = self.shrink(src)
        self.assertEqual(report, {"textures": [], "bytes_before": 0, "bytes_after": 0, "skipped": []})
        self.assertEqual(sha(src), sha(dst))

    def test_not_a_power_of_two_and_not_square(self):
        """Made a power of two with every smaller size, as any texture the tracker writes (owner, 20 Dec; before, the
        sides were halved and kept odd, which the game can't shrink)."""
        src = self.write("odd.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("odd_txtr", 3000, 2000, 4,
                                                                                levels_for(4, 3000, 2000, 4)))])
        dst, report = self.shrink(src)
        t = report["textures"][0]
        self.assertEqual((t["new_width"], t["new_height"], t["remade"]), (1024, 1024, True))
        tx = textures_in(dst)["odd_txtr"]
        self.assertEqual((tx["fmt"], len(tx["pictures"][0][1])), (4, 11))

    def test_wide_texture_halved_until_under_the_limit(self):
        src = self.write("wide.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("w_txtr", 4096, 256, 8, levels_for(8, 4096, 256)))])
        _, report = self.shrink(src)
        t = report["textures"][0]
        self.assertEqual((t["new_width"], t["new_height"]), (1024, 64))

    def test_min_side_is_respected(self):
        src = self.write("m.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("m_txtr", 1024, 1024, 4, levels_for(4, 1024)))])
        self.assertEqual(ts.plan(src)["textures"], [])
        _, report = self.shrink(src, min_side=512)
        self.assertEqual(report["textures"][0]["new_width"], 256)

    def test_compressed_parts_and_their_list(self):
        """A type-1 package (as the game's own) with compressed parts: the list still matches the copy."""
        small = txtr_bytes("c_small_txtr", 64, 64, 4, levels_for(4, 64))
        big = txtr_bytes("c_big_txtr", 2048, 2048, 4, [b"\x11" * ts.level_bytes(4, 1024, 1024),
                                                     b"\x11" * ts.level_bytes(4, 2048, 2048)])
        src = helpers.package(self.path("c.package"), [(ts.T_TXTR, 0x1C050000, 1, big, True),
                                                       (ts.T_TXTR, 0x1C050000, 2, small, True),
                                                       (T_ODD, 1, 3, b"plain" * 20, False),
                                                       (T_TXMT, 1, 4, b"names c_big_txtr" * 10, True)])
        dst, report = self.shrink(src)
        self.assertEqual([t["name"] for t in report["textures"]], ["c_big_txtr"])
        a, b = dbpf.Package(src), dbpf.Package(dst)
        # (phase 4c) the rewritten texture was stored compressed, so it is again, with its new size on the list
        big_key = (ts.T_TXTR, 0x1C050000, 1, 0)
        self.assertEqual(set(b.compressed), {big_key, (ts.T_TXTR, 0x1C050000, 2, 0), (T_TXMT, 1, 4, 0)})
        self.assertEqual(b.compressed[big_key], len(b.data(next(e for e in b.entries if e[:4] == big_key))))
        stored_a = {e[:4]: a.raw[e[4]:e[4] + e[5]] for e in a.entries}
        for e in b.entries:
            if e[:4] in b.compressed and e[:4] != big_key:              # kept compressed, byte for byte
                self.assertEqual(b.raw[e[4]:e[4] + e[5]], stored_a[e[:4]])
        self.assertEqual(textures_in(dst)["c_big_txtr"]["w"], 1024)
        self.assert_others_kept(src, dst)

    def test_texture_named_by_several_materials_keeps_its_key(self):
        tex = txtr_bytes("shared_txtr", 2048, 2048, 8, levels_for(8, 2048))
        src = self.write("s.package", [(ts.T_TXTR, 0x1C050000, 7, tex),
                                       (T_TXMT, 0x1C050000, 8, b"material one names shared_txtr"),
                                       (T_TXMT, 0x1C050000, 9, b"material two names shared_txtr")])
        dst, _ = self.shrink(src)
        b = dbpf.Package(dst)
        self.assertEqual(sorted(e[:4] for e in b.entries), sorted(e[:4] for e in dbpf.Package(src).entries))
        self.assert_others_kept(src, dst)

    def test_animated_texture_shrinks_every_picture(self):
        one = txtr_bytes("anim_txtr", 2048, 2048, 4, levels_for(4, 2048))
        # two pictures: the count after the format fields, then each picture's levels and its 8-byte end
        r = ts._R(one)
        ts._rcol_head(r, "cImageData")
        at = r.o
        tx = ts._read_txtr(one)
        start, _levels, end = tx["pictures"][0]
        two = bytearray(one[:start] + one[start:end] * 2)
        struct.pack_into("<I", two, at + 20, 2)
        src = self.write("a.package", [(ts.T_TXTR, 0x1C050000, 1, bytes(two))])
        dst, report = self.shrink(src)
        got = textures_in(dst)["anim_txtr"]
        self.assertEqual([len(p[1]) for p in got["pictures"]], [11, 11])
        self.assertEqual(report["textures"][0]["bytes_after"], 2 * ts.chain_bytes(4, 1024, 1024, 11))

    # ---- large levels kept on their own (LIFO)

    def test_lifo_levels_left_out_and_dropped(self):
        side = 2048
        lv = levels_for(5, side)
        top = "##0x1c050000!big_2048_lifo"
        shared_ref = "##0x1c050000!shared_1024_lifo"
        lv = levels_for(8, side)   # (DXT5, kept the quick way; DXT3 is made DXT5 since 20 Dec: below)
        tex = txtr_bytes("big_txtr", side, side, 8, lv[:-2] + [shared_ref, top])
        other = txtr_bytes("other_txtr", 1024, 1024, 8, lv[:-2] + [shared_ref])     # another texture uses it too
        src = self.write("l.package", [(ts.T_TXTR, 0x1C050000, 1, tex), (ts.T_TXTR, 0x1C050000, 2, other),
                                       (ts.T_LIFO, 0x1C050000, 3, lifo_bytes(top, side, side, lv[-1])),
                                       (ts.T_LIFO, 0x1C050000, 4, lifo_bytes(shared_ref, 1024, 1024, lv[-2])),
                                       (ts.T_LIFO, 0x1C050000, 5, lifo_bytes("##0x1c050000!unused_lifo", 4, 4, b"\0" * 16))])
        dst, report = self.shrink(src)
        self.assertEqual(report["textures"][0]["bytes_before"], ts.chain_bytes(8, side, side, 12))
        keys = {e[2] for e in dbpf.Package(dst).entries}
        self.assertEqual(keys, {1, 2, 4, 5})     # the left-out level's LIFO is gone; the shared and unknown ones stay
        got = textures_in(dst)["big_txtr"]
        self.assertEqual(got["pictures"][0][1][-1][:1] + got["pictures"][0][1][-1][3:], ("lifo", shared_ref))
        self.assert_others_kept(src, dst)

    def test_dxt3_with_its_levels_in_lifos_comes_out_dxt5(self):
        side, lv = 2048, levels_for(5, 2048)
        names = ["##0x1c050000!d3_1024_lifo", "##0x1c050000!d3_2048_lifo"]
        src = self.write("d3.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("d3_txtr", side, side, 5, lv[:-2] + names)),
                                        (ts.T_LIFO, 0x1C050000, 2, lifo_bytes(names[0], 1024, 1024, lv[-2])),
                                        (ts.T_LIFO, 0x1C050000, 3, lifo_bytes(names[1], side, side, lv[-1]))])
        dst, report = self.shrink(src)
        self.assertEqual((report["textures"][0]["remade"], report["textures"][0]["new_format"]), (True, "DXT5"))
        tx = textures_in(dst)["d3_txtr"]
        self.assertEqual((tx["w"], tx["fmt"], len(tx["pictures"][0][1])), (1024, 8, 11))
        self.assertEqual({e[0] for e in dbpf.Package(dst).entries}, {ts.T_TXTR}, "both LIFOs left out: nothing names them")

    # ---- (owner, 20 Dec) every changed texture keeps the gate's rules for files the tracker writes

    def test_every_changed_texture_keeps_the_gates_written_rules(self):
        import gamegate
        res, n = [], 0
        for fmt in (4, 5, 8, 1, 2):
            for name, w, h, levels in ((f"full_{fmt}", 2048, 2048, levels_for(fmt, 2048)),
                                       (f"short_{fmt}", 2048, 2048, levels_for(fmt, 2048, count=4)),   # stops at 256
                                       (f"odd_{fmt}", 1500, 700, levels_for(fmt, 1500, 700, count=1)),
                                       (f"flat_{fmt}", 256, 256, levels_for(fmt, 256, count=1))):
                n += 1
                res.append((ts.T_TXTR, 0x1C050000, n, txtr_bytes(name + "_txtr", w, h, fmt, levels)))
        src = self.write("all.package", res)
        dst = self.path("out.package")
        report = ts.shrink(src, dst, odd=True)
        self.assertEqual(len(report["textures"]), 20)
        changed = {t["name"] for t in report["textures"]}
        facts = gamegate.inspect_file(dst)
        mine = dict(facts, textures=[t for t in facts["textures"] if t["name"] in changed])
        self.assertEqual(len(mine["textures"]), 20)
        self.assertEqual(gamegate.written_problems(mine), [])

    def test_short_chain_given_every_size(self):
        src = self.write("s.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("s_txtr", 2048, 2048, 8, levels_for(8, 2048, count=4)))])
        dst, report = self.shrink(src)
        self.assertTrue(report["textures"][0]["remade"])
        self.assertEqual(len(textures_in(dst)["s_txtr"]["pictures"][0][1]), 11)   # 1,024 down to 1 by 1 (was 3)

    def test_never_a_compressed_part_over_16_mb(self):
        big = (ts.T_TXTR, 0x1C050000, 1, 0, txtr_bytes("b_txtr", 2048, 2048, 8, levels_for(8, 2048)))
        odd = (T_ODD, 1, 2, 0, b"stand-in for a part listed as unpacking to 17 MB")
        listing = struct.pack("<5I", *odd[:4], 17 << 20)
        src = self.path("over.package")
        save(src, w.package_bytes([big, odd, dbpf.DIR_KEY + (listing,)]))
        with self.assertRaises(ts.CantShrink) as got:
            ts.shrink(src, self.path("out.package"))
        self.assertIn("16 MB", str(got.exception))
        self.assertFalse(os.path.exists(self.path("out.package")))

    def test_lifo_still_named_by_a_kept_texture_stays(self):
        side = 2048
        lv = levels_for(4, side)
        top = "##0x1c050000!both_lifo"
        src = self.write("b.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("a_txtr", side, side, 4, lv[:-1] + [top])),
                                       (ts.T_TXTR, 0x1C050000, 2, txtr_bytes("b_txtr", 16, 16, 4, [top])),   # (odd, but kept)
                                       (ts.T_LIFO, 0x1C050000, 3, lifo_bytes(top, side, side, lv[-1]))])
        dst, _ = self.shrink(src)
        self.assertIn(3, {e[2] for e in dbpf.Package(dst).entries})

    # ---- made again: no smaller sizes inside

    def remade(self, fmt, rgba_of, side=16, min_side=16, top=None):
        from studio import recolour, paint
        import face3d
        rgba = bytes(b for k in range(side * side) for b in rgba_of(k % side, k // side))
        bgra = recolour.mip_levels(side, side, rgba)[-1]
        if fmt in (4, 5, 8):
            data = paint.dxt(side, side, bgra, fmt != 4)
            if fmt == 4 and paint.see_through(bgra):
                data = ts._dxt1_cutouts(side, side, bgra, data)
            if fmt == 5:
                data = ts._dxt3_alpha(side, side, bgra, data)
        else:
            data = ts._encode(fmt, side, side, bgra)
        levels = [data] if top is None else [top]
        res = [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("r_txtr", side, side, fmt, levels))]
        if top is not None:
            res.append((ts.T_LIFO, 0x1C050000, 2, lifo_bytes(top, side, side, data)))
        src = self.write(f"r{fmt}.package", res)
        dst, report = self.shrink(src, min_side)
        t = report["textures"][0]
        self.assertTrue(t["remade"])
        tx = textures_in(dst)["r_txtr"]
        half, nf = side // 2, {5: 8, 1: 8, 2: 4}.get(fmt, fmt)   # (written in DXT1 or DXT5 only: owner, 20 Dec)
        self.assertEqual((tx["w"], tx["h"], tx["fmt"]), (half, half, nf))
        levels = tx["pictures"][0][1]
        self.assertEqual(len(levels), ts._full_chain(half, half))
        self.assertEqual(t["bytes_after"], ts.chain_bytes(nf, half, half, len(levels)))
        return face3d.dxt_decode(levels[-1][3], half, half, nf), dst

    def test_remade_dxt1_keeps_cut_outs(self):
        out, _ = self.remade(4, lambda x, y: (200, 40, 40, 0 if x < 8 else 255))
        self.assertEqual({out[4 * k + 3] for k in range(64) if k % 8 < 4}, {0})
        self.assertEqual({out[4 * k + 3] for k in range(64) if k % 8 >= 4}, {255})
        solid = [out[4 * k:4 * k + 3] for k in range(64) if k % 8 >= 4]
        self.assertTrue(all(abs(c[0] - 200) < 12 and abs(c[1] - 40) < 12 for c in solid))

    def test_remade_dxt1_without_alpha_stays_solid(self):
        out, _ = self.remade(4, lambda x, y: (10, 120, 250, 255))
        self.assertEqual(set(out[3::4]), {255})

    def test_remade_dxt3_and_dxt5_keep_alpha(self):   # (DXT3 comes out DXT5)
        for fmt in (5, 8):
            out, _ = self.remade(fmt, lambda x, y: (90, 90, 90, 255 if y < 8 else 68))
            self.assertEqual({out[4 * k + 3] for k in range(32)}, {255})
            self.assertTrue(all(abs(out[4 * k + 3] - 68) <= 9 for k in range(32, 64)))

    def test_remade_raw_formats(self):
        """32-bit comes out DXT5 and 24-bit DXT1 (owner, 20 Dec): the same colour, near enough, and the alpha."""
        near = lambda a, b, by: all(abs(x - y) <= by for x, y in zip(a, b))
        out, _ = self.remade(1, lambda x, y: (40, 80, 120, 100))
        self.assertTrue(near(out[:3], (40, 80, 120), 8) and abs(out[3] - 100) <= 4, out[:4])
        out, _ = self.remade(2, lambda x, y: (70, 140, 210, 255))
        self.assertTrue(near(out[:3], (70, 140, 210), 8) and out[3] == 255, out[:4])

    def test_a_new_format_alone_keeps_red_and_blue_apart(self):
        """Audit of 8.47, item 2: a texture with every size, only halved and given a new format (32-bit and DXT3 to
        DXT5, 24-bit to DXT1), came out with its red and blue swapped. DXT1 and DXT5 keep their own bytes."""
        import face3d
        import texcore
        want = (200, 40, 10, 255)
        for fmt in (1, 2, 4, 5, 8):
            levels = [ts._encode(fmt, 16 >> k, 16 >> k, bytes((10, 40, 200, 255)) * (16 >> k) ** 2) for k in range(4, -1, -1)]
            src = self.write(f"c{fmt}.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("c_txtr", 16, 16, fmt, levels))])
            dst, report = self.shrink(src, 16)
            tx = textures_in(dst)["c_txtr"]
            self.assertEqual((tx["w"], tx["h"], report["textures"][0]["remade"]), (8, 8, fmt in (1, 2, 5)))
            for k, lv in enumerate(tx["pictures"][0][1]):
                side = 1 << k
                out = face3d.dxt_decode(lv[3], side, side, tx["fmt"])
                for q in range(0, len(out), 4):
                    self.assertTrue(all(abs(a - b) <= 8 for a, b in zip(out[q:q + 4], want)), (fmt, side, tuple(out[q:q + 4])))
        # and each format _encode can write reads back as it was
        for fmt in (1, 2, 4, 5, 8):
            data = ts._encode(fmt, 4, 4, texcore.mip_levels(4, 4, bytes(want) * 16)[-1])
            back = ts._to_rgba(fmt, 4, 4, data)
            self.assertTrue(all(abs(a - b) <= 8 for a, b in zip(back[:4], want)), (fmt, tuple(back[:4])))

    def test_remade_from_a_lifo(self):
        _, dst = self.remade(8, lambda x, y: (5, 5, 5, 255), top="##0x1c050000!r_16_lifo")
        self.assertEqual([e[0] for e in dbpf.Package(dst).entries], [ts.T_TXTR])

    def test_without_studio(self):
        """(phase 4c) Core only: a texture that has to be made again is shrunk with the studio folder missing."""
        import sys
        src = self.write("n.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("one_txtr", 2048, 2048, 4, levels_for(4, 2048, count=1))),
                                       (ts.T_TXTR, 0x1C050000, 2, txtr_bytes("full_txtr", 2048, 2048, 4, levels_for(4, 2048)))])
        gone = {k: None for k in ("studio", "studio.paint", "studio.recolour", "studio.dbpf_write")}
        with mock.patch.dict(sys.modules, gone):
            dst, report = self.shrink(src)
        self.assertEqual(sorted(t["name"] for t in report["textures"]), ["full_txtr", "one_txtr"])
        self.assertEqual(report["skipped"], [])
        with open(ts.__file__, encoding="utf-8") as f:
            self.assertNotIn("from studio", f.read())

    # ---- (phase 4c) odd sizes and textures without smaller sizes (research r9)

    def test_odd_sizes_left_alone_unless_asked(self):
        src = self.write("o.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("odd_txtr", 1000, 1000, 1, levels_for(1, 1000, count=1)))])
        self.assertEqual(ts.plan(src)["textures"], [])
        dst = self.path("same.package")
        ts.shrink(src, dst)
        self.assertEqual(sha(dst), sha(src))

    def test_odd_size_made_a_power_of_two_with_every_size(self):
        def px(x, y):
            return (x % 256, y % 256, 128, 255)
        raw = bytearray()
        for y in range(1000):
            for x in range(1000):
                b, g, r, a = px(x, y)
                raw += bytes((b, g, r, a))
        src = self.write("o.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("odd_txtr", 1000, 1000, 1, [bytes(raw)]))])
        report = ts.plan(src, odd=True)
        self.assertEqual([(t["why"], t["new_width"], t["new_height"], t["remade"]) for t in report["textures"]], [("odd", 1024, 1024, True)])
        dst = self.path("out.package")
        ts.shrink(src, dst, odd=True)
        tx = textures_in(dst)["odd_txtr"]
        self.assertEqual((tx["w"], tx["h"], tx["fmt"], len(tx["pictures"][0][1])), (1024, 1024, 8, 11))   # 32-bit made DXT5
        self.assertEqual(ts.plan(dst, odd=True)["textures"], [], "nothing left to fix")
        top = tx["pictures"][0][1][-1][3]
        self.assertEqual(len(top), 1024 * 1024)
        import face3d
        self.assertEqual(face3d.dxt_decode(top, 1024, 1024, 8)[3::4].count(255), 1024 * 1024, "alpha kept solid")

    def test_wide_odd_size(self):
        src = self.write("w.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("wide_txtr", 1500, 700, 8, levels_for(8, 1500, 700, count=1)))])
        t = ts.plan(src, odd=True)["textures"][0]
        self.assertEqual((t["new_width"], t["new_height"], t["why"]), (1024, 512, "odd"))

    def test_no_mips_given_every_size(self):
        src = self.write("m.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("flat_txtr", 512, 512, 4, levels_for(4, 512, count=1)))])
        t = ts.plan(src, odd=True)["textures"][0]
        self.assertEqual((t["why"], t["new_width"], t["bytes_after"]), ("no mips", 512, ts.chain_bytes(4, 512, 512, 10)))
        dst = self.path("out.package")
        ts.shrink(src, dst, odd=True)
        tx = textures_in(dst)["flat_txtr"]
        self.assertEqual(([len(p[1]) for p in tx["pictures"]], tx["w"]), ([10], 512))

    def test_small_textures_never_listed(self):
        """32 by 32 and smaller: the game never shrinks them, so there's nothing to fix (r9 rule 2)."""
        src = self.write("s.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("tiny_txtr", 30, 30, 1, levels_for(1, 30, count=1))),
                                       (ts.T_TXTR, 0x1C050000, 2, txtr_bytes("tiny2_txtr", 32, 32, 4, levels_for(4, 32, count=1)))])
        self.assertEqual(ts.plan(src, odd=True)["textures"], [])

    def test_lifo_in_another_file_is_skipped(self):
        src = self.write("x.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("far_txtr", 2048, 2048, 4, ["##0x1c050000!far_lifo"]))])
        report = ts.plan(src)
        self.assertEqual(report["textures"], [])
        self.assertIn("another file", report["skipped"][0]["reason"])

    def test_unknown_layout_kept_and_listed(self):
        tex = txtr_bytes("late_txtr", 2048, 2048, 4, levels_for(4, 2048)) + b"extra"
        src = self.write("u.package", [(ts.T_TXTR, 0x1C050000, 1, tex)])
        dst, report = self.shrink(src)
        self.assertEqual(report["skipped"], [{"name": "late_txtr", "reason": "Couldn't read it: it has bytes after its end."}])
        self.assertEqual(sha(src), sha(dst))

    # ---- damage and refusals: a plain error, quickly, and nothing written

    def assert_refused(self, src, kind=dbpf.Damaged):
        dst = self.path("out.package")
        start = time.monotonic()
        with self.assertRaises(kind):
            ts.shrink(src, dst)
        with self.assertRaises(kind):
            ts.plan(src)
        self.assertLess(time.monotonic() - start, 2.0)
        self.assertEqual(sorted(os.listdir(self.tmp)), [os.path.basename(src)])

    def good(self):
        return self.write("g.package", [(ts.T_TXTR, 0x1C050000, 1, txtr_bytes("g_txtr", 2048, 2048, 4, levels_for(4, 2048))),
                                        (T_ODD, 1, 2, b"other")])

    def test_cut_short(self):
        src = self.good()
        data = load(src)
        for cut in (50, len(data) // 2, len(data) - 10):
            save(src, data[:cut])
            self.assert_refused(src)

    def test_bad_index(self):
        src = self.good()
        d = bytearray(load(src))
        struct.pack_into("<I", d, 0x28, len(d) + 100)          # the index starts past the end
        save(src, d)
        self.assert_refused(src)

    def test_part_past_the_end(self):
        src = self.good()
        d = bytearray(load(src))
        off = struct.unpack_from("<I", d, 0x28)[0]
        struct.pack_into("<I", d, off + 20, 1 << 24)           # the first part's size
        save(src, d)
        self.assert_refused(src)

    def test_bad_compression(self):
        tex = txtr_bytes("z_txtr", 2048, 2048, 4, [b"\x11" * ts.level_bytes(4, 1024, 1024),
                                                  b"\x11" * ts.level_bytes(4, 2048, 2048)])
        src = helpers.package(self.path("z.package"), [(ts.T_TXTR, 0x1C050000, 1, tex, True)])
        d = bytearray(load(src))
        d[96 + 4] = 0x00                                       # not a QFS signature any more
        save(src, d)
        self.assert_refused(src)
        d[96 + 4] = 0x10
        d[96 + 12:96 + 40] = b"\xff" * 28                      # commands that point before the start
        save(src, d)
        self.assert_refused(src)

    def test_the_same_part_twice(self):
        src = helpers.package(self.path("d.package"), [(T_ODD, 1, 2, b"a", False), (T_ODD, 1, 2, b"b", False)])
        self.assert_refused(src, ts.CantShrink)

    def test_never_over_the_source(self):
        src = self.good()
        before = sha(src)
        with self.assertRaises(ts.CantShrink):
            ts.shrink(src, src)
        self.assertEqual(sha(src), before)


if __name__ == "__main__":
    unittest.main()
