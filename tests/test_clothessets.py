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
        others = [("aaa %d" % n, NOBODY, ["bottom"]) for n in range(6)]
        self.assertEqual(self.pick(self.planner(*others, ("SilkPJ_Top", MAKER, ["top"]), ("SilkPJ_Bottom", OTHER, ["bottom"]))), "SilkPJ_Bottom")

    def test_then_the_same_maker_nearest_in_name(self):
        others = [("aaa %d" % n, OTHER, ["bottom"]) for n in range(6)]
        self.assertEqual(self.pick(self.planner(*others, ("rose_nightwear_upper1", MAKER, ["top"]), ("zinnia_lower", MAKER, ["bottom"]), ("rose_nightwear_silk", MAKER, ["bottom"]))),
                         "rose_nightwear_silk")

    def test_its_own_makers_before_a_strangers_of_the_same_name(self):
        """(1214) "Pyjama" says little: a stranger's file called so isn't its set where its own maker has one."""
        self.assertEqual(self.pick(self.planner(("Pyjama_Top", MAKER, ["top"]), ("Pyjama_Bottom", OTHER, ["bottom"]), ("AnnaSleepPants", MAKER, ["bottom"]))), "AnnaSleepPants")
        self.assertEqual(self.pick(self.planner(("Pyjama_Top", MAKER, ["top"]), ("Pyjama_Bottom", OTHER, ["bottom"]), ("zzz", OTHER, ["bottom"]))), "Pyjama_Bottom", "or it's better than any")

    def test_a_name_of_its_own_counts_more_than_the_maker(self):
        """(1251) A stranger's exactly matching bottom lost to the top's own maker's unrelated ones."""
        others = [("aaa %d" % n, MAKER, ["bottom"]) for n in range(6)]
        for who in (OTHER, NOBODY):
            self.assertEqual(self.pick(self.planner(*others, ("Velvet_Moon_Top", MAKER, ["top"]), ("Velvet_Moon_Bottom", who, ["bottom"]))), "Velvet_Moon_Bottom", who)
        self.assertEqual(self.pick(self.planner(*others, ("Velvet_Moon_Top", MAKER, ["top"]), ("Velvet_Moon_Bottom", OTHER, ["bottom"]), ("Velvet_Moon_Pants", MAKER, ["bottom"]))), "Velvet_Moon_Pants")

    def test_names_that_are_part_colour_or_garment(self):
        """(1252) Right in 8.85, then a coin toss: what's left of each name was the same as another set's."""
        for top, right, wrong in (("Peach_Dream_Top", "Peach_Dream_Bottom", "Mint_Dream_Bottom"), ("Rose_Garden_Top", "Rose_Garden_Bottom", "Blue_Garden_Bottom"),
                                  ("Tank_Girl_Top", "Tank_Girl_Bottom", "Party_Girl_Bottom"), ("Rock_Star_Top", "Rock_Star_Bottom", "Pop_Star_Bottom"),
                                  ("silkpjshirt", "silkpjpants", "cottonpjpants")):
            for order in ((right, wrong), (wrong, right)):
                files = [(n, MAKER, ["bottom"]) for n in order]
                self.assertEqual(self.pick(self.planner((top, MAKER, ["top"]), *files)), right, order)

    def test_folders_say_which_set_too(self):
        for d in ("AnnaSilkSet", "AnnaCottonSet", "Anna", "Bella"):
            os.makedirs(os.path.join(self.dir, d))
        where = lambda p: os.path.basename(os.path.dirname(self.pkgs[self.outfits[p.bottom_for(next(k for k, v in self.outfits.items() if v[5] == 4), 3, "f")][1]]))   # noqa: E731
        self.assertEqual(where(self.planner(("AnnaSilkSet/top", MAKER, ["top"]), ("AnnaCottonSet/bottom", MAKER, ["bottom"]), ("AnnaSilkSet/bottom", MAKER, ["bottom"]))), "AnnaSilkSet")
        self.assertEqual(where(self.planner(("Bella/Bikini_Bottom_Coral", NOBODY, ["bottom"]), ("Anna/Bikini_Top_Coral", NOBODY, ["top"]), ("Anna/Bikini_Bottom_Coral", NOBODY, ["bottom"]))), "Anna")

    def test_nearest_goes_by_words_not_by_how_the_names_start(self):
        """(1215)"""
        for top, right, wrong in (("Top_SilkPJ_red", "Bottom_SilkPJ_blue", "Bottom_FlannelPJ_red"), ("anna_1234567_PJTop", "anna_1234610_PJBottom", "anna_1234568_LoungeBottom")):
            self.assertEqual(self.pick(self.planner((top, MAKER, ["top"]), (wrong, MAKER, ["bottom"]), (right, MAKER, ["bottom"]))), right)

    def test_sets_named_otherwise(self):
        """(1216) capitals or not, other words for a top, other languages, and several sets in one file."""
        others = [("aaa %d" % n, NOBODY, ["bottom"]) for n in range(6)]
        for top, low in (("SilkPJ_Top", "silkpj_bottom"), ("nuit_haut", "nuit_bas"), ("noche_arriba", "noche_abajo"), ("Cosy tee", "Cosy trousers"), ("lazy tanktop", "lazy shorts"), ("silkpj_top_red", "silkpj_bottom_blue")):
            self.assertEqual(self.pick(self.planner(*others, (top, NOBODY, ["top"]), (low, NOBODY, ["bottom"]))), low)
        p = self.planner(("All of it", MAKER, [("top", "afbodysilk_red", 16), ("bottom", "afbottomflannel_red", 16), ("bottom", "bottomsilk_blue", 16), ("bottom", "bottomcord_red", 16), ("top", "silk top red", 16), ("bottom", "silk bottom blue", 16)]))
        last = [k for k, v in self.outfits.items() if v[5] == 4][-1]
        self.assertEqual(self.outfits[p.bottom_for(last, 3, "f")][0], "silk bottom blue")

    def test_a_file_that_cant_be_opened_just_now_is_asked_again(self):
        """(1218)"""
        from unittest import mock
        p = self.planner(("rose top", MAKER, ["top"]), ("zinnia", MAKER, ["bottom"]), ("aster", OTHER, ["bottom"]))
        real = cs.safefile.open_shared
        with mock.patch.object(cs.safefile, "open_shared", side_effect=PermissionError("in use")):
            p.bottom_for(next(k for k, v in self.outfits.items() if v[5] == 4), 3, "f")
        self.assertIs(cs.safefile.open_shared, real)
        self.assertEqual(self.pick(p), "zinnia")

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
                         ({}, None, {"1c050000:00000004": MAKER}))


if __name__ == "__main__":
    unittest.main()
