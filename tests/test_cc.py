"""v6.26: the custom content check (fake game parts, fake Downloads folder, fake Sims)."""
import os
import struct
import unittest

from helpers import TempCase, make_hood

import cc
import face3d

GAME_GROUP, CC_GROUP, OTHER_CC = 0x2C17B74A, 0x1C0532FA, 0x1C0AABCD


def package(path, parts):
    """A package whose index lists GZPS parts (group, instance), like a Downloads file."""
    head = bytearray(96)
    head[:4] = b"DBPF"
    struct.pack_into("<2I", head, 0x24, len(parts), 96)
    body = b"".join(struct.pack("<5I", face3d.T_GZPS, g, i, 0, 0) for g, i in parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(bytes(head) + body)


class GamePartsTests(TempCase):
    def test_a_pack_added_while_running_is_noticed_and_a_cache_that_cant_be_written_is_ok(self):
        """Audit CC7: the game's parts were read once per run, and a cache that couldn't be written stopped the check."""
        pkgs = []
        real_pk, real_idx = cc.GameParts._packages, face3d._package_index
        cc.GameParts._packages = staticmethod(lambda: list(pkgs))
        face3d._package_index = lambda p: [(face3d.T_GZPS, 1, int(os.path.basename(p)[1:].split(".")[0]))]
        try:
            for n in (1, 2):
                p = os.path.join(self.tmp, f"p{n}.package")
                with open(p, "wb") as f:
                    f.write(b"x" * n)
            pkgs.append(os.path.join(self.tmp, "p1.package"))
            gp = cc.GameParts(os.path.join(self.tmp, "no such folder"))   # the cache can't be written there
            self.assertEqual(gp.ready()[0], {(1, 1)})
            pkgs.append(os.path.join(self.tmp, "p2.package"))
            self.assertEqual(gp.ready()[0], {(1, 1)}, "not looked at again within 10 minutes")
            gp._checked -= cc.RECHECK + 1
            self.assertEqual(gp.ready()[0], {(1, 1), (1, 2)}, "the new pack is noticed")
        finally:
            cc.GameParts._packages, face3d._package_index = real_pk, real_idx


class CustomContentTests(TempCase):
    def setUp(self):
        super().setUp()
        self.folder = make_hood(self.hoods_dir, self.CODE)
        chars = os.path.join(self.folder, "Characters")
        self.refs = {}
        for n, refs in enumerate([[(GAME_GROUP, 1)],                       # the game's own hair
                                  [(GAME_GROUP, 99), (0xFFFFFFFF, 1)],      # a game leftover and a part in the Sim's own file
                                  [(CC_GROUP, 5)],                          # custom hair that's in Downloads
                                  [(CC_GROUP, 6), (OTHER_CC, 7)]], 1):      # custom parts that are missing
            f = os.path.join(chars, f"{self.CODE}_User{n:05d}.package")
            open(f, "w").close()
            self.refs[f] = ["%08x:%08x" % k for k in refs]
        self.real = face3d.character_info
        face3d.character_info = lambda path: {"hair": self.refs.get(path, []), "faces": {}, "sex": None}
        self.game = ({(GAME_GROUP, 1), (GAME_GROUP, 2)}, {GAME_GROUP})

    def tearDown(self):
        face3d.character_info = self.real
        super().tearDown()

    def test_no_downloads_folder(self):
        r = cc.check(self.folder, self.game_dir(), self.game)
        self.assertFalse(r["downloads"]["exists"])
        self.assertEqual((r["checked"], r["sims_using_cc"], len(r["missing"])), (5, 2, 2))   # 4 here + 1 from make_hood

    def test_no_game_found_means_no_sim_is_called_missing(self):
        """Audit P9: with the install not found, every part counted as custom and every Sim as missing it."""
        r = cc.check(self.folder, self.game_dir(), (set(), set()))
        self.assertEqual((r["checked"], r["missing"], r["no_game"]), (0, [], True))
        self.assertIn("couldn't find where The Sims 2 is installed", r["note"])
        self.assertFalse(cc.check(self.folder, self.game_dir(), self.game)["no_game"])

    def game_dir(self):
        return os.path.dirname(self.hoods_dir)

    def test_missing_custom_content_is_found_and_game_leftovers_are_not(self):
        package(os.path.join(self.game_dir(), "Downloads", "hair", "longhair.package"), [(CC_GROUP, 5)])
        r = cc.check(self.folder, self.game_dir(), self.game)
        self.assertEqual(r["downloads"]["files"], 1)
        self.assertEqual(r["downloads"]["parts"], 1)
        self.assertEqual(len(r["missing"]), 1)
        self.assertEqual(r["missing"][0]["parts"], ["1c0532fa:00000006", "1c0aabcd:00000007"])

    def test_the_same_part_in_two_files_is_reported(self):
        package(os.path.join(self.game_dir(), "Downloads", "a.package"), [(CC_GROUP, 5)])
        package(os.path.join(self.game_dir(), "Downloads", "b.package"), [(CC_GROUP, 5), (CC_GROUP, 6)])
        with open(os.path.join(self.game_dir(), "Downloads", "broken.package"), "w") as f:
            f.write("not a package")
        d = cc.check(self.folder, self.game_dir(), self.game)["downloads"]
        self.assertEqual((d["files"], d["duplicates"], d["duplicate_files"], d["unreadable"]), (3, 1, ["a.package", "b.package"], 1))

    def test_game_parts_are_cached(self):
        parts = cc.GameParts(self.data)
        parts._packages = lambda: []
        self.assertEqual(parts.ready(), (set(), set()))
        self.assertTrue(os.path.exists(parts.cache))
        again = cc.GameParts(self.data)
        again._packages = lambda: []
        self.assertEqual(again.ready(), (set(), set()))


if __name__ == "__main__":
    unittest.main()
