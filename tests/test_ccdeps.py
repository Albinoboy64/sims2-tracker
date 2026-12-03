"""v6.38: what a custom content file is (ccscan.describe), and who depends on it (ccdeps): Sims wearing its
parts and lots with its objects. Fake files laid out like the game's (checked on Riverblossom Hills and on
mods from Mod The Sims, 2026-12-01)."""
import os
import struct
import unittest

from helpers import TempCase, T, bhav, gzps, idr, objd, package, pixels, txtr

import ccdeps
import ccscan


def objt(guids):
    """A lot's object list: each entry is the object's ID, a name, then the ID again."""
    body = b"tjbo" + struct.pack("<II", len(guids), 0)
    for guid, name in guids:
        body += struct.pack("<I", guid) + bytes(24) + bytes([len(name)]) + name.encode() + bytes(4) + struct.pack("<I", guid)
    return bytes(64) + body


class DescribeTests(TempCase):
    def test_a_hair_recolour(self):
        path = package(os.path.join(self.tmp, "dl", "red hair.package"), [
            (T["GZPS"], 0x5F8BA5E6, 1, gzps(age=0x02 | 0x04 | 0x08, gender=1, outfit=1, name="cfhairpigtails_black"), False),
            (T["TXTR"], 0x5F8BA5E6, 0xFF000001, txtr("red_txtr", 256, 256, (0, 0, 200, 255)), False)])
        d = ccscan.describe(path)
        self.assertEqual((d["kind"], d["details"]), ("Hair", ["For child, teen and adult Sims", "Female", "Create-a-Sim item (a recolour)"]))
        self.assertEqual(d["names"], [], "a copied Maxis name means nothing to a player")
        w, h, px = pixels(d["picture"])
        self.assertEqual((w, h), (128, 128), "a picture no bigger than it needs to be")
        self.assertGreater(px(5, 5)[0], 150)

    def test_a_mod_says_what_it_changes(self):
        path = package(os.path.join(self.tmp, "dl", "school.package"), [(T["BCON"], 0x7F17E3A4, 0x2002, bhav("Tuning - Class Generals"), False)])
        d = ccscan.describe(path)
        self.assertEqual((d["kind"], d["names"], d["picture"]), ("Mod", ["Tuning - Class Generals"], None))

    def test_an_object(self):
        path = package(os.path.join(self.tmp, "dl", "chair.package"), [(T["OBJD"], 0xFFFFFFFF, 0x41A8, objd("Comfy Chair", 0x52A19D73), False)])
        self.assertEqual(ccscan.describe(path)["names"], ["Comfy Chair"])


class DependentsTests(TempCase):
    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.game, "Downloads")
        package(os.path.join(self.dl, "Hair", "red hair.package"), [(T["GZPS"], 0x5F8BA5E6, 7, gzps(outfit=1), False)])
        package(os.path.join(self.dl, "chair.package"), [(T["OBJD"], 0xFFFFFFFF, 0x41A8, objd("Comfy Chair", 0x52A19D73), False)])
        package(os.path.join(self.dl, "unused.package"), [(T["GZPS"], 0x5F8BA5E6, 8, gzps(outfit=1), False)])
        hood = os.path.join(self.hoods_dir, self.CODE)
        package(os.path.join(hood, "Characters", f"{self.CODE}_User00001.package"), [(T["3IDR"], 1, 1, idr([(0x5F8BA5E6, 7), (0x7F000000, 3)]), False)])
        package(os.path.join(hood, "Characters", f"{self.CODE}_User00002.package"), [(T["3IDR"], 1, 1, idr([(0x7F000000, 3)]), False)])
        package(os.path.join(hood, "Lots", f"{self.CODE}_Lot5.package"), [(ccdeps.T_OBJT, 1, 1, objt([(0xB03F156F, "Holiday Roast"), (0x52A19D73, "Comfy Chair")]), False)])
        package(os.path.join(hood, "Lots", f"{self.CODE}_Lot6.package"), [(ccdeps.T_OBJT, 1, 1, objt([(0xB03F156F, "Holiday Roast")]), False)])

    def test_who_uses_each_file(self):
        index = ccdeps.downloads_index(self.dl)
        used = ccdeps.dependents(self.game, index, {self.CODE: "Test Valley"})
        self.assertEqual(sorted(used), [os.path.join("Hair", "red hair.package"), "chair.package"])
        self.assertEqual(len(used[os.path.join("Hair", "red hair.package")]["sims"]), 1)
        self.assertEqual(used["chair.package"]["lots"], [("Test Valley", "Lot 5", "Comfy Chair")])

    def test_nothing_to_find(self):
        self.assertEqual(ccdeps.dependents(os.path.join(self.tmp, "nowhere"), ccdeps.downloads_index(self.dl)), {})


if __name__ == "__main__":
    unittest.main()
