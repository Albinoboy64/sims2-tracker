"""(phase 4c) The one gate into the game (gamegate.py): the memory figures from research r9, the rules for textures
the tracker writes, the gauge's words, and damaged packages through its reader. Temporary folders only."""
import os
import random
import shutil
import struct
import tempfile
import unittest

import helpers
import dbpf
import gamegate as gg
import pkgwrite
from test_texshrink import levels_for, txtr_bytes

MB = 1 << 20


def tex(name, w, h, fmt, count=None, inst=1):
    return (gg.T_TXTR, 0x1C050000, inst, 0, txtr_bytes(name, w, h, fmt, levels_for(fmt, w, h, count=count)))


def facts(*resources):
    return gg.inspect_bytes(pkgwrite.package_bytes(list(resources)))


class MemoryTests(unittest.TestCase):
    def mem(self, w, h, fmt, levels, reduction=0, pictures=1):
        return gg.texture_memory({"w": w, "h": h, "fmt": fmt, "levels": levels, "pictures": pictures}, reduction)

    def test_r9_worked_figures(self):
        """Research r9's table 2a, full mip chains: 1024 DXT1 0.67 MB, DXT5 1.3 MB, 32-bit and 24-bit 5.3 MB."""
        for fmt, want in ((4, 0.67), (8, 1.33), (5, 1.33), (1, 5.33), (2, 5.33)):
            self.assertAlmostEqual(self.mem(1024, 1024, fmt, 11) / MB, want, places=2, msg=fmt)
        self.assertAlmostEqual(self.mem(2048, 2048, 8, 12) / MB, 5.33, places=2)
        self.assertAlmostEqual(self.mem(4096, 4096, 4, 13) / MB, 10.67, places=2)

    def test_material_detail_rules(self):
        """r9 2b: Medium drops one size, Low two; never for odd sides, 32 by 32 and less, or one size."""
        full = self.mem(2048, 2048, 8, 12)
        self.assertAlmostEqual(self.mem(2048, 2048, 8, 12, 1) / full, 0.25, places=2)
        self.assertAlmostEqual(self.mem(2048, 2048, 8, 12, 2) / full, 1 / 16, places=2)
        self.assertEqual(gg.levels_kept(1000, 1000, 10, 2), 0)
        self.assertEqual(gg.levels_kept(1024, 768, 10, 2), 0)
        self.assertEqual(gg.levels_kept(32, 32, 6, 2), 0)
        self.assertEqual(gg.levels_kept(2048, 2048, 1, 2), 0)
        self.assertEqual(gg.levels_kept(2048, 2048, 2, 2), 1)
        self.assertEqual(gg.levels_kept(64, 64, 7, 2), 2)
        self.assertEqual(self.mem(2048, 2048, 8, 1, 2), self.mem(2048, 2048, 8, 1, 0))

    def test_pictures_count_each(self):
        self.assertEqual(self.mem(64, 64, 4, 7, pictures=3), 3 * self.mem(64, 64, 4, 7))


class InspectTests(unittest.TestCase):
    def test_reads_textures_meshes_and_parts(self):
        f = facts(tex("a_txtr", 512, 256, 8), (gg.T_GMDC, 1, 2, 0, b"m" * 5000), (0x12345678, 1, 3, 0, b"x"))
        self.assertEqual(f["parts"], 3)
        t = f["textures"][0]
        self.assertEqual((t["w"], t["h"], t["fmt"], t["levels"], t["pictures"]), (512, 256, 8, 10, 1))
        self.assertEqual(f["meshes"], [{"key": (gg.T_GMDC, 1, 2, 0), "bytes": 5000}])
        self.assertEqual(f["over"], [])

    def test_compressed_texture_and_mesh(self):
        tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.addCleanup(shutil.rmtree, tmp, True)
        t = tex("c_txtr", 256, 256, 4)
        mesh = b"mesh" * 4000
        p = helpers.package(os.path.join(tmp, "c.package"), [(t[0], t[1], t[2], t[4], True), (gg.T_GMDC, 1, 2, mesh, True)])
        f = gg.inspect_file(p)
        self.assertEqual(f["textures"][0]["w"], 256)
        self.assertEqual(f["meshes"][0]["bytes"], len(mesh))

    def test_part_listed_past_16_mb(self):
        """A compression list naming a part at 16 MB or more: the game refuses it (E10, r9)."""
        tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.addCleanup(shutil.rmtree, tmp, True)
        p = helpers.package(os.path.join(tmp, "o.package"), [(gg.T_TXTR, 1, 1, b"\x10" * 64, True)])
        with open(p, "rb") as fh:
            raw = bytearray(fh.read())
        entries, _, _ = dbpf.read_index(lambda o, n: bytes(raw[o:o + n]), len(raw))
        d = next(e for e in entries if e[0] == dbpf.T_DIR)
        struct.pack_into("<I", raw, d[4] + 12, dbpf.QFS_MAX)   # (type 1: four numbers a line, the size last)
        f = gg.inspect_bytes(bytes(raw))
        self.assertEqual(f["over"], [(gg.T_TXTR, 1, 1, 0)])
        self.assertIn("16 MB", gg.written_problems(f)[0])
        self.assertFalse(gg.check("install", [f])["ok"])

    def test_damaged_packages_say_damaged(self):
        """Random damage through the reader: dbpf.Damaged or a result, never anything else (fuzz)."""
        raw = pkgwrite.package_bytes([tex("a_txtr", 256, 256, 8), (gg.T_GMDC, 1, 2, 0, b"m" * 300)])
        rnd = random.Random(42)
        for _ in range(400):
            bad = bytearray(raw)
            for _ in range(rnd.randrange(1, 6)):
                bad[rnd.randrange(len(bad))] = rnd.randrange(256)
            if rnd.random() < 0.2:
                bad = bad[:rnd.randrange(len(bad))]
            try:
                gg.inspect_bytes(bytes(bad))
            except dbpf.Damaged:
                pass


class WrittenRulesTests(unittest.TestCase):
    def test_good_dxt_passes(self):
        self.assertEqual(gg.written_problems(facts(tex("a_txtr", 256, 128, 4), tex("b_txtr", 64, 64, 8, inst=2))), [])

    def test_each_rule(self):
        self.assertIn("sides such as 256", gg.written_problems(facts(tex("odd_txtr", 100, 64, 8)))[0])
        self.assertIn("1 of its 9 sizes", gg.written_problems(facts(tex("flat_txtr", 256, 256, 8, count=1)))[0])
        self.assertIn("DXT1 or DXT5", gg.written_problems(facts(tex("raw_txtr", 64, 64, 1)))[0])
        self.assertIn("DXT1 or DXT5", gg.written_problems(facts(tex("dxt3_txtr", 64, 64, 5)))[0])

    def test_full_colour_only_when_chosen(self):
        f = facts(tex("raw_txtr", 64, 64, 1))
        self.assertEqual(gg.written_problems(f, full_colour=True), [])
        self.assertTrue(gg.written_problems(facts(tex("rgb_txtr", 64, 64, 2)), full_colour=True))


class CostAndGaugeTests(unittest.TestCase):
    def test_copies_count_once_and_installed_not_at_all(self):
        a = facts(tex("a_txtr", 1024, 1024, 8), (gg.T_GMDC, 1, 2, 0, b"m" * 1000))
        b = facts(tex("a_txtr", 1024, 1024, 8), (gg.T_GMDC, 1, 2, 0, b"m" * 1000))
        one = gg.cost([a])
        two = gg.cost([a, b])
        self.assertEqual(two["textures"], one["textures"])
        self.assertEqual(two["meshes"], 1000)
        self.assertEqual(two["index"], 4 * gg.INDEX_BYTES)
        skipped = gg.cost([a], skip={a["textures"][0]["key"]})
        self.assertEqual(skipped["textures"], 0)

    def test_stuck_textures_counted(self):
        c = gg.cost([facts(tex("odd_txtr", 1000, 1000, 8, count=1), tex("small_txtr", 30, 30, 8, count=1, inst=2))])
        self.assertEqual(c["stuck"], 1)

    def test_no_session_yet(self):
        for peak in (None, {"mb": 1000, "limit_mb": 4096}):   # (322) it read "about under 1 MB"
            self.assertIn("This adds under 1 MB", gg.gauge(peak, 1000)["line"])
        g = gg.gauge(None, 50 * MB)
        self.assertFalse(g["known"])
        self.assertIn("about 50 MB", g["line"])
        self.assertIn("Play once with the tracker open", g["line"])

    def test_line_with_a_peak(self):
        g = gg.gauge({"mb": 3000, "limit_mb": 4096}, 200 * MB, 50 * MB)
        self.assertEqual((g["pct"], g["pct_before"], g["near"]), (78, 73, False))
        self.assertIn("about 78% of its memory", g["line"])
        self.assertIn("Material Detail at Medium, it would be about 74%", g["line"])
        self.assertIn("once you've quit the game from the neighbourhood screen", g["line"])   # Sitting A: not on quitting from a lot
        near = gg.gauge({"mb": 3500, "limit_mb": 4096}, 300 * MB)
        self.assertTrue(near["near"])
        self.assertIn("close enough to the limit", near["line"])
        none = gg.gauge({"mb": 1000, "limit_mb": 2048}, 0)
        self.assertIn("reached 49% of its memory", none["line"])

    def test_words(self):
        """UK English and no exclamation marks in every line the gate can say."""
        lines = [gg.gauge(None, 0)["line"], gg.gauge({"mb": 3800, "limit_mb": 4096}, 300 * MB, 10 * MB)["line"],
                 *gg.check("install", [facts(tex("odd_txtr", 1000, 1000, 8, count=1))])["notes"]]
        for line in lines:
            self.assertNotIn("!", line)
            self.assertNotIn("color", line.lower())

    def test_check_report(self):
        good = facts(tex("big_txtr", 2048, 2048, 8))
        r = gg.check("install", [good, None], peak={"mb": 1000, "limit_mb": 4096}, names=["big.package", "bad.package"])
        self.assertFalse(r["ok"])
        self.assertEqual(r["problems"], ["bad.package couldn't be read as a package"])
        self.assertEqual(r["fixable"], ["big.package"])
        self.assertTrue(r["gauge"]["known"])
        with self.assertRaises(ValueError):
            gg.check("nowhere", [])


class MaterialDetailTests(unittest.TestCase):
    """r9b: Config\\userProps.xml's optionMaterialDetail (1 Low, 2 Medium, 3 High) as the game's reduction."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def props(self, line):
        os.makedirs(os.path.join(self.dir, "Config"), exist_ok=True)
        with open(os.path.join(self.dir, "Config", "userProps.xml"), "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" ?>\n<Properties>\n'
                    '  <AnyUint32 key="optionObjectDetail" type="0xeb61e4f7">1</AnyUint32>\n'
                    f"  {line}\n</Properties>\n")

    def test_each_setting(self):
        for value, reduction in (("1", 2), ("2", 1), ("3", 0)):
            self.props(f'<AnyUint32 key="optionMaterialDetail" type="0xeb61e4f7">{value}</AnyUint32>')
            self.assertEqual(gg.material_detail(self.dir), reduction)

    def test_missing_line_is_high_and_missing_file_unknown(self):
        self.assertIsNone(gg.material_detail(self.dir))
        self.props("")
        self.assertEqual(gg.material_detail(self.dir), 0)
        self.props('<AnyUint32 key="optionMaterialDetail" type="0xeb61e4f7">9</AnyUint32>')
        self.assertIsNone(gg.material_detail(self.dir))

    def test_medium_shrinks_the_cost_and_says_so(self):
        f = facts(*(tex(f"big{k}_txtr", 2048, 2048, 8, inst=k + 1) for k in range(3)))
        high = gg.check("install", [f], peak={"mb": 1000, "limit_mb": 4096}, reduction=0)
        medium = gg.check("install", [f], peak={"mb": 1000, "limit_mb": 4096}, reduction=1)
        self.assertLess(medium["cost"]["bytes"] * 3.9, high["cost"]["bytes"])
        self.assertIn("With Material Detail at Medium", high["gauge"]["line"])
        self.assertNotIn("With Material Detail at Medium", medium["gauge"]["line"])
        self.assertFalse(any("can't read your Material Detail" in n for n in medium["notes"]))


class MadeFolderTests(unittest.TestCase):
    def test_made_folder_refuses_a_texture_without_smaller_sizes(self):
        try:
            from studio import dbpf_write as w
        except ImportError:
            self.skipTest("Studio isn't part of this copy")
        tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.addCleanup(shutil.rmtree, tmp, True)
        downloads = os.path.join(tmp, "game", "Downloads")
        os.makedirs(downloads)
        made = w.MadeFolder(downloads, os.path.join(tmp, "data"), lambda: False)

        class World:
            def clash(self, *a):
                return False

            def add_download(self, *a):
                pass
        from studio import cc_check
        real = cc_check.check

        class Ok:
            ok, problems, resources, needs_downloads = True, [], [], []
        raw = pkgwrite.package_bytes([tex("s2t_flat_txtr", 256, 256, 8, count=1)])
        cc_check.check = lambda raw, world: Ok()
        try:
            with self.assertRaisesRegex(w.Refused, "1 of its 9 sizes"):
                made.save("Sims 2 Tracker flat", raw, World(), "the test")
        finally:
            cc_check.check = real
        self.assertFalse(os.path.exists(os.path.join(downloads, w.FOLDER, "Sims 2 Tracker flat.package")))


if __name__ == "__main__":
    unittest.main()
