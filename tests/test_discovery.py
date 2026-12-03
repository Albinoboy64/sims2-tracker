"""Finding save folders (discovery.py): the deep search over the PC, a folder picked by hand, and the Live link's
status line (bridge.status). Audit C2: these parts never ran in a test. Made-up folders only."""
import os

from helpers import TempCase, make_hood

import bridge
import discovery


class DeepSearch(TempCase):
    def saves(self, *parts):
        loc = os.path.join(self.tmp, "PC", *parts)
        make_hood(os.path.join(loc, "Neighborhoods"), "N001")
        return loc

    def test_finds_save_folders_anywhere_and_skips_the_games_own_and_hidden_ones(self):
        a = self.saves("Users", "me", "Documents", "EA Games", "The Sims 2")
        b = self.saves("D", "Old PC backup", "Sims 2 saves")
        self.saves("Games", "The Sims 2", "Base", "TSData", "Res", "UserData")   # the game's own templates
        self.saves(".hidden", "saves")
        os.makedirs(os.path.join(self.tmp, "PC", "Empty", "Neighborhoods"))      # no neighbourhood in it
        told = []
        found, finished = discovery.deep_scan(10, told.append, roots=[os.path.join(self.tmp, "PC")])
        key = lambda p: os.path.normcase(os.path.realpath(p))
        self.assertTrue(finished)
        self.assertEqual(sorted(map(key, found)), sorted(map(key, (a, b))))
        self.assertEqual(sorted(map(key, told)), sorted(map(key, (a, b))), "each one is reported as it's found")

    def test_it_stops_when_its_time_is_up(self):
        self.saves("Deep")
        found, finished = discovery.deep_scan(-1, roots=[os.path.join(self.tmp, "PC")])
        self.assertEqual((found, finished), ([], False))

    def test_a_folder_picked_by_hand_can_be_the_saves_their_neighbourhoods_or_one_of_them(self):
        loc = self.saves("Mine")
        key = lambda p: os.path.normcase(os.path.realpath(p))
        for picked in (loc, os.path.join(loc, "Neighborhoods"), os.path.join(loc, "Neighborhoods", "N001")):
            self.assertEqual(key(discovery.location_for(picked)), key(loc), picked)
        self.assertIsNone(discovery.location_for(os.path.join(self.tmp, "PC")))


class LiveLinkStatus(TempCase):
    def test_status_says_whether_the_script_is_in_and_up_to_date(self):
        user = os.path.join(self.tmp, "Docs", "The Sims 2 Legacy")
        self.assertEqual(bridge.status(None), {"installed": False})
        st = bridge.status(user)
        self.assertEqual((st["installed"], st["current"]), (False, False))
        bridge.install(user)
        st = bridge.status(user)
        self.assertEqual((st["installed"], st["current"]), (True, True))
        with open(bridge.script_path(user), "ab") as f:
            f.write(b"\n-- an older copy\n")
        self.assertEqual((bridge.status(user)["installed"], bridge.is_current(user)), (True, False))
        self.assertTrue(bridge.remove(user))
        self.assertFalse(bridge.installed(user))
        self.assertFalse(bridge.remove(user), "nothing of the tracker's left to remove")
