"""The Steam edition (The Sims 2 Legacy Collection), built as fake folders in the layout it really uses:
  <library>\\steamapps\\common\\The Sims 2 Legacy Collection\\Base|EP1..EP9|SP1..SP8\\TSData\\...
  game program in EP9\\TSBin, saves in Documents\\EA Games\\The Sims 2 Legacy\\Neighborhoods."""
import os
import shutil
import tempfile
import time
import unittest

from helpers import hide_the_pcs_game, make_hood

import discovery
import hoodversions
import server


class SteamTests(unittest.TestCase):
    def setUp(self):
        hide_the_pcs_game(self)   # (only the made-up Steam library is found)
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

    def tearDown(self):
        discovery.documents_folders = self._docs
        discovery.game_installs = self._installs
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

    def test_one_unreadable_folder_doesnt_hide_the_saves(self):
        """Audit GH2: a locked neighbourhood folder (or a OneDrive placeholder) hid the whole save location."""
        nb = os.path.join(self.saves, "Neighborhoods")
        locked = os.path.join(nb, "A000")
        os.makedirs(locked, exist_ok=True)
        real = discovery.os.listdir

        def listdir(p):
            if os.path.normcase(p) == os.path.normcase(locked):
                raise PermissionError(5, "Access is denied")
            return real(p)
        discovery.os.listdir = listdir
        try:
            self.assertTrue(discovery.is_location(self.saves))
        finally:
            discovery.os.listdir = real

    def test_install_templates_are_not_mistaken_for_saves(self):
        self.assertFalse(discovery.is_location(os.path.join(self.install, "Base", "TSData", "Res", "UserData")))

    def test_fresh_maxis_start_uses_the_newest_whole_neighborhood(self):
        discovery.game_installs = lambda *a, **k: [self.install]
        originals = hoodversions.find_maxis_originals()
        self.assertEqual(os.path.normcase(originals["N001"]), os.path.normcase(self.new))
        self.assertNotIn("U001", originals, "sub-neighborhood templates are never whole neighborhoods")

    def test_originals_found_in_every_layout_without_searching_inside_tsdata(self):
        """7.33: the search went through every folder of the install (~0.7 s on each start). Pack folders one, two or
        three down are found straight away; an odd layout still gets the full search."""
        def original(*parts):
            folder = os.path.join(self.tmp, *parts)
            make_hood(os.path.dirname(folder), os.path.basename(folder), "x")
            return folder
        disc = original("Disc", "TSData", "Res", "UserData", "Neighborhoods", "N002")
        uc = original("UC", "Double Deluxe", "Base", "TSData", "Res", "UserData", "Neighborhoods", "N003")
        odd = original("Odd", "Stuff", "UserData", "Neighborhoods", "G001")
        looked = []
        real = hoodversions.os.scandir

        def scandir(p):
            looked.append(os.path.normcase(p))
            return real(p)
        hoodversions.os.scandir = scandir
        self.addCleanup(setattr, hoodversions.os, "scandir", real)
        for root, code, want in (("Disc", "N002", disc), ("UC", "N003", uc), ("Odd", "G001", odd)):
            looked.clear()
            got = hoodversions.find_maxis_originals([os.path.join(self.tmp, root)])
            self.assertEqual(os.path.normcase(got[code]), os.path.normcase(want))
            if root != "Odd":
                self.assertFalse([p for p in looked if os.sep + "tsdata" + os.sep in p + os.sep and not p.endswith("tsdata")
                                  and os.path.join("userdata", "neighborhoods") not in p],
                                 "nothing else inside TSData is listed to find it")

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


class EditionTests(unittest.TestCase):
    """The Ultimate Collection (EA app) and the Legacy Collection (Steam, and a second copy from the EA app) side by
    side, each with its own save folder: everything uses the save folder's own edition (v6.78)."""
    def setUp(self):
        import db
        self.tmp = tempfile.mkdtemp(prefix="s2t-editions-")
        ea = os.path.join(self.tmp, "Program Files", "EA Games")
        self.uc = os.path.join(ea, "The Sims 2 Ultimate Collection")
        self.lc = os.path.join(self.tmp, "SteamLibrary", "steamapps", "common", "The Sims 2 Legacy Collection")
        self.lc_ea = os.path.join(ea, "The Sims 2 Legacy Collection")
        for inst, pack in ((self.uc, os.path.join("Fun with Pets", "SP9")), (self.lc, "Base"), (self.lc_ea, "Base")):
            os.makedirs(os.path.join(inst, pack, "TSBin"))
            make_hood(os.path.join(inst, pack, "TSData", "Res", "UserData", "Neighborhoods"), "N001",
                      "uc" if inst == self.uc else "lc")
        docs = os.path.join(self.tmp, "Documents", "EA Games")
        self.uc_saves, self.lc_saves = os.path.join(docs, "The Sims 2 Ultimate Collection"), os.path.join(docs, "The Sims 2 Legacy")
        for saves in (self.uc_saves, self.lc_saves):
            make_hood(os.path.join(saves, "Neighborhoods"), "N001", "mine")
        self._installs, self._choose = discovery.game_installs, discovery.choose_copy
        self.installs = [self.uc, self.lc]
        discovery.game_installs = lambda *a, **k: list(self.installs)
        self.store = db.Store(os.path.join(self.tmp, "tracker.db"))

    def tearDown(self):
        discovery.game_installs, discovery.choose_copy = self._installs, self._choose
        import health
        health._templates.clear()
        self.store.conn.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def same(self, a, b):
        self.assertEqual(os.path.normcase(a), os.path.normcase(b))

    def test_each_save_folder_maps_to_its_own_install(self):
        self.same(discovery.install_for(self.uc_saves), self.uc)
        self.same(discovery.install_for(self.lc_saves), self.lc)
        self.installs.reverse()
        self.same(discovery.install_for(self.uc_saves), self.uc)

    def test_fresh_maxis_start_and_the_health_check_use_that_editions_originals(self):
        import health
        from helpers import read_marker
        for saves, want in ((self.uc_saves, "uc"), (self.lc_saves, "lc")):
            got = hoodversions.find_maxis_originals(discovery.own_installs(saves, discovery.game_installs()))
            self.assertEqual(read_marker(got["N001"], "N001"), want, saves)
            tpl = health._template_index(health._own_roots(os.path.join(saves, "Neighborhoods", "N001")))["id:N001"]
            self.assertEqual(read_marker(tpl, "N001"), want, saves)
        self.installs.remove(self.lc)   # its edition isn't installed: any install's originals will do
        self.assertEqual(read_marker(hoodversions.find_maxis_originals(discovery.own_installs(self.lc_saves, discovery.game_installs()))["N001"], "N001"), "uc")

    def test_playing_one_edition_doesnt_answer_for_the_others_custom_content(self):
        exe = os.path.join(self.lc, "Base", "TSBin", "Sims2EP9.exe")
        self.same(discovery.install_of(exe), self.lc)
        self.store.game_seen(1000.0, discovery.install_of(exe))
        self.assertEqual(self.store.game_runs_since(500, server.install_of_location(self.uc_saves)), [])
        self.assertEqual(self.store.game_runs_since(500, server.install_of_location(self.lc_saves)), [1000])
        self.store.conn.execute("INSERT INTO game_runs (start, seen) VALUES (2000, 2100)")   # from before v6.78
        self.assertEqual(self.store.game_runs_since(500, self.uc), [2000], "a run that doesn't say still counts")

    def test_two_legacy_copies_pick_the_one_that_ran_last(self):
        self.installs.append(self.lc_ea)
        discovery.choose_copy = server.choose_copy(self.store)
        self.same(discovery.install_for(self.lc_saves), self.lc)        # nothing ran yet: the first found
        self.store.set_setting("game_copy", self.lc_ea)                 # "Which copy do you play?"
        self.same(discovery.install_for(self.lc_saves), self.lc_ea)
        self.store.game_seen(1000.0, self.lc)
        self.same(discovery.install_for(self.lc_saves), self.lc)
        self.store.game_seen(2000.0, self.lc_ea)
        self.same(discovery.install_for(self.lc_saves), self.lc_ea)
        self.same(discovery.install_for(self.uc_saves), self.uc)

    def test_helper_programs_arent_the_game(self):
        tsbin = os.path.join(self.uc, "Fun with Pets", "SP9", "TSBin")
        for helper in ("TS2UPD.exe", "ActivationUI.exe", "EADM.exe"):
            self.assertFalse(server.is_game_exe(os.path.join(tsbin, helper)), helper)
        self.assertTrue(server.is_game_exe(os.path.join(tsbin, "Sims2EP9.exe")))

    def test_edition_names(self):
        import gamemods
        self.assertEqual([gamemods.edition_name(p) for p in (self.uc, self.lc, self.lc_ea)],
                         ["Ultimate Collection · EA app", "Legacy Collection · Steam", "Legacy Collection · EA app"])


if __name__ == "__main__":
    unittest.main()
