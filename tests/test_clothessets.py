"""Which Downloads bottom goes with a Downloads top that isn't for every day (clothessets.py, plan 1144)."""
import os
import shutil
import tempfile
import unittest

import helpers  # noqa: F401  (puts the repo on the path)
import clothessets as cs
import face3d

MAKER, OTHER = "97c51218-42bb-9f40-0703-a1b6f126a39c", "11111111-42bb-9f40-0703-a1b6f126a39c"
NOBODY = "00000000-0000-0000-0000-000000000000"


def part(creator):
    """A Create-a-Sim part's record with a creator, as bytes."""
    from studio import recolour
    return recolour.cpf_bytes([(0x0B8BEA18, "creator", creator), (0x0B8BEA18, "name", "x"), (0x0B8BEA18, "type", "skin")])


class FileNames(unittest.TestCase):
    def test_the_words_that_say_which_set(self):
        for name, words in (("SilkPJ_Top_red", ("silk", "pj", "red")), ("SilkPJ_Bottom_red", ("silk", "pj", "red")), ("silkpjtop", ("silkpj",)), ("silkpjbottoms", ("silkpj",)),
                            ("Sims 2 Tracker Bea pyjamas top", ("bea", "pyjamas")), ("Sims 2 Tracker top 2", ()), ("Top1", ()), ("bottom", ()), ("Ночь top", ("ночь",))):
            self.assertEqual(cs.file_words(os.path.join("x", name + ".package")), words, name)


@unittest.skipUnless(os.path.isdir(os.path.join(os.path.dirname(face3d.__file__), "studio")), "Studio isn't part of this copy")
class SameSet(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def planner(self, *files, everyday=False, name="mybottom"):
        """A planner whose Downloads hold files: (file name, creator, [parts: "top" or "bottom", or (part, name, category)])."""
        from studio import dbpf_write
        outfits, pkgs, n = {"2c17b74a:00000001": ["afbottomjeans_blue", 0, 8, 1, 7, 16, 0]}, ["game.package"], 1
        for file, creator, parts in files:
            path, res = os.path.join(self.dir, file + ".package"), []
            pkgs.append(path)
            for p in parts:
                kind, called, cat = p if isinstance(p, tuple) else (p, name if p == "bottom" else "mytop", 7 if everyday else 16)
                n += 1
                outfits["1c050000:%08x" % n] = [called, len(pkgs) - 1, 8, 1, cat, 4 if kind == "top" else 16, 0]
                res.append((cs.T_GZPS, 0x1C050000, n, 0, part(creator)))
            with open(path, "wb") as f:
                f.write(dbpf_write.package_bytes(res))
        p = face3d.Planner(self.dir)
        p.install.idx = {"outfits": outfits, "pkgs": pkgs, "cc_from": 1}
        p._index_changed(p.install.idx)
        self.outfits, self.pkgs = outfits, pkgs
        return p

    def pick(self, p):
        """The file (without its end) of the bottom picked for the first top, in Scene and in the game alike."""
        top = next(k for k, v in self.outfits.items() if v[5] == 4)
        low = p.bottom_for(top, 3, "f")
        self.assertEqual(low, p.bottom_for(top, 3, "f", 16) if self.outfits[top][4] == 16 else low)
        return os.path.basename(self.pkgs[self.outfits[low][1]])[:-8] if low else None

    def test_the_same_file_first(self):
        others = [("aaa %d" % n, MAKER, ["bottom"]) for n in range(6)]
        self.assertEqual(self.pick(self.planner(*others, ("Bea set", MAKER, ["top", "bottom"]), ("Bea set bottom", MAKER, ["bottom"]))), "Bea set")

    def test_then_the_same_name_but_for_the_part(self):
        others = [("aaa %d" % n, MAKER, ["bottom"]) for n in range(6)]
        self.assertEqual(self.pick(self.planner(*others, ("SilkPJ_Top", MAKER, ["top"]), ("SilkPJ_Bottom", OTHER, ["bottom"]))), "SilkPJ_Bottom")

    def test_then_the_same_maker_nearest_in_name(self):
        others = [("aaa %d" % n, OTHER, ["bottom"]) for n in range(6)]
        self.assertEqual(self.pick(self.planner(*others, ("rose_nightwear_upper1", MAKER, ["top"]), ("zinnia_lower", MAKER, ["bottom"]), ("rose_nightwear_silk", MAKER, ["bottom"]))),
                         "rose_nightwear_silk")

    def test_with_no_set_its_picked_as_before(self):
        """A creator of all noughts is nobody's: two of those aren't by the same person."""
        import zlib
        for creator in (NOBODY, OTHER, ""):
            p = self.planner(("one top", MAKER if creator == OTHER else creator, ["top"]), *[("thing %d x" % n, creator, ["bottom"]) for n in range(5)])
            top = next(k for k, v in self.outfits.items() if v[5] == 4)
            lows = [k for _, k in sorted((v[0], k) for k, v in self.outfits.items() if v[5] == 16 and v[4] == 16)]
            self.assertEqual(p.bottom_for(top, 3, "f"), lows[zlib.crc32(top.encode()) % 5])

    def test_the_tops_colour_still_counts_within_the_set(self):
        p = self.planner(("Bea set", MAKER, [("top", "silk_red", 16), ("bottom", "silk_blue", 16), ("bottom", "silk_red", 16), ("bottom", "silk_green", 16)]))
        top = next(k for k, v in self.outfits.items() if v[5] == 4)
        self.assertEqual(self.outfits[p.bottom_for(top, 3, "f")][0], "silk_red")

    def test_body_shops_names_count_in_a_set_only(self):
        """What Body Shop makes from a base-game part keeps its "CASIE_" name, which is otherwise passed over."""
        self.assertEqual(self.pick(self.planner(("Bea set", MAKER, ["top", ("bottom", "casie_afbottompj_red", 16)]), ("zzz", OTHER, ["bottom"]))), "Bea set")
        self.assertEqual(self.pick(self.planner(("Bea set", MAKER, ["top"]), ("aaa", OTHER, [("bottom", "casie_afbottompj_red", 16)]), ("zzz", OTHER, ["bottom"]))), "zzz")
        self.assertEqual(self.pick(self.planner(("Bea set", MAKER, ["top"]), ("aaa", OTHER, [("bottom", "casie_afbottompj_red", 16)]))), "aaa", "or where there's no other")

    def test_only_bottoms_for_the_same_wear_and_none_for_every_day(self):
        self.assertEqual(self.pick(self.planner(("Bea set", MAKER, ["top", ("bottom", "x", 32)]), ("zzz", OTHER, ["bottom"]))), "zzz", "a formal one doesn't go with pyjamas")
        p = self.planner(("Bea set", MAKER, ["top", "bottom"]), everyday=True)
        top = next(k for k, v in self.outfits.items() if v[5] == 4)
        self.assertEqual(p.bottom_for(top, 3, "f"), "2c17b74a:00000001", "an everyday top gets the game's, as before")

    def test_a_file_thats_gone_or_damaged_is_no_match(self):
        p = self.planner(("one top", MAKER, ["top"]), ("aaa thing", MAKER, ["bottom"]), ("zzz thing", MAKER, ["bottom"]))
        os.remove(self.pkgs[2])
        with open(self.pkgs[1], "wb") as f:
            f.write(b"DBPF" + bytes(200))
        self.assertIn(self.pick(p), ("aaa thing", "zzz thing"))
        self.assertEqual((cs.makers(self.pkgs[1], face3d.gz_props), cs.makers(self.pkgs[2], face3d.gz_props), cs.makers(self.pkgs[3], face3d.gz_props)),
                         ({}, {}, {"1c050000:00000004": MAKER}))


if __name__ == "__main__":
    unittest.main()
