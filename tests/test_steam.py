"""The Steam edition (The Sims 2 Legacy Collection), built as fake folders in the layout it really uses:
  <library>\\steamapps\\common\\The Sims 2 Legacy Collection\\Base|EP1..EP9|SP1..SP8\\TSData\\...
  game program in EP9\\TSBin, saves in Documents\\EA Games\\The Sims 2 Legacy\\Neighborhoods."""
import os
import shutil
import tempfile
import time
import unittest

from helpers import make_hood

import discovery
import hoodversions
import server


class SteamTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-steam-")
        self.lib = os.path.join(self.tmp, "SteamLibrary")
        self.install = os.path.join(self.lib, "steamapps", "common", "The Sims 2 Legacy Collection")
        for pack in ("Base", "EP1", "EP9", "SP8"):
            os.makedirs(os.path.join(self.install, pack, "TSData", "Res"))
        os.makedirs(os.path.join(self.install, "EP9", "TSBin"))
        base_hoods = os.path.join(self.install, "Base", "TSData", "Res", "UserData", "Neighborhoods")
        self.old = make_hood(base_hoods, "N001", "base")
        self.new = make_hood(os.path.join(self.install, "EP9", "TSData", "Res", "UserData", "Neighborhoods"), "N001", "ep9")
        t = time.time()
        os.utime(os.path.join(self.old, "N001_Neighborhood.package"), (t - 1000, t - 1000))
        make_hood(os.path.join(self.install, "EP1", "TSData", "Res", "NeighborhoodTemplate"), "U001", "uni")
        self.docs = os.path.join(self.tmp, "Documents")
        self.saves = os.path.join(self.docs, "EA Games", "The Sims 2 Legacy")
        make_hood(os.path.join(self.saves, "Neighborhoods"), "N001", "mine")
        self._docs = discovery.documents_folders
        self._installs = discovery.game_installs
        hoodversions._maxis = None

    def tearDown(self):
        discovery.documents_folders = self._docs
        discovery.game_installs = self._installs
        hoodversions._maxis = None
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_install_found_in_a_steam_library(self):
        found = [os.path.normcase(p) for p in discovery.game_installs(extra_steam_libraries=[self.lib])]
        self.assertIn(os.path.normcase(self.install), found)

    def test_library_list_with_escaped_paths(self):
        vdf = os.path.join(self.tmp, "libraryfolders.vdf")
        with open(vdf, "w") as f:
            f.write('"libraryfolders"\n{\n "0"\n {\n  "path"\t\t"C:\\\\Program Files (x86)\\\\Steam"\n }\n'
                    ' "1"\n {\n  "path"\t\t"D:\\\\SteamLibrary"\n }\n}\n')
        self.assertEqual(discovery.parse_library_folders(vdf), [r"C:\Program Files (x86)\Steam", r"D:\SteamLibrary"])

    def test_saves_found_in_documents(self):
        discovery.documents_folders = lambda: [self.docs]
        self.assertEqual([os.path.normcase(p) for p in discovery.quick_scan()], [os.path.normcase(os.path.realpath(self.saves))])

    def test_install_templates_are_not_mistaken_for_saves(self):
        self.assertFalse(discovery.is_location(os.path.join(self.install, "Base", "TSData", "Res", "UserData")))

    def test_fresh_maxis_start_uses_the_newest_whole_neighborhood(self):
        discovery.game_installs = lambda *a, **k: [self.install]
        originals = hoodversions.maxis_originals()
        self.assertEqual(os.path.normcase(originals["N001"]), os.path.normcase(self.new))
        self.assertNotIn("U001", originals, "sub-neighborhood templates are never whole neighborhoods")

    def test_packs_in_the_legacy_collection(self):
        [found] = discovery.installed_packs([self.install])
        self.assertEqual(found["packs"], ["BASE", "EP1", "SP8", "SP9"], "EP9 is Mansion & Garden Stuff in the Legacy Collection")

    def test_packs_in_the_ultimate_collection_and_disc_installs(self):
        uc = os.path.join(self.tmp, "The Sims 2 Ultimate Collection")
        for sub in ("Seasons", "Free Time", "Glamour Life Stuff", os.path.join("Double Deluxe", "Base"),
                    os.path.join("Double Deluxe", "EP2"), os.path.join("Fun with Pets", "SP9"), "Support"):
            os.makedirs(os.path.join(uc, sub, "TSData") if sub != "Support" else os.path.join(uc, sub))
        disc = os.path.join(self.tmp, "The Sims 2 Nightlife")
        os.makedirs(os.path.join(disc, "TSData"))
        got = {os.path.basename(i["path"]): i["packs"] for i in discovery.installed_packs([uc, disc])}
        self.assertEqual(got["The Sims 2 Ultimate Collection"], ["BASE", "EP2", "EP5", "EP7", "SP2", "SP9"])
        self.assertEqual(got["The Sims 2 Nightlife"], ["EP2"])

    def test_game_program_is_recognised(self):
        tsbin = os.path.join(self.install, "EP9", "TSBin")
        self.assertTrue(server.is_game_exe(os.path.join(tsbin, "Sims2EP9.exe")))
        self.assertTrue(server.is_game_exe(os.path.join(tsbin, "TS2LegacyCollection.exe")), "a differently named program in TSBin")
        self.assertFalse(server.is_game_exe(os.path.join(tsbin, "TS2BodyShop.exe")), "Body Shop isn't the game")
        self.assertFalse(server.is_game_exe(r"C:\Other Game\TSBin\game.exe"))
        self.assertTrue(server.is_game_exe(r"C:\Program Files\EA Games\The Sims 2 Ultimate Collection\Fun with Pets\SP9\TSBin\Sims2EP9.exe"))


if __name__ == "__main__":
    unittest.main()
