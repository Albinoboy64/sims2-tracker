"""Finding save folders (discovery.py): the deep search over the PC, a folder picked by hand, and the Live link's
status line (bridge.status). Audit C2: these parts never ran in a test. Made-up folders only."""
import os
from unittest import mock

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

    def test_the_shared_folder_helpers(self):
        # (step 7, D4 and D10: one way to get a neighbourhood's user folder and Downloads, and to tell a
        # neighbourhood folder)
        loc = self.saves("Mine")
        hood = os.path.join(loc, "Neighborhoods", "N001")
        self.assertEqual(discovery.user_dir_of(hood), loc)
        self.assertEqual(discovery.downloads_of(loc), os.path.join(loc, "Downloads"))
        self.assertTrue(discovery.has_hood_file(hood))
        lower = os.path.join(loc, "Neighborhoods", "N002")   # any letter case (audit WC2)
        os.makedirs(lower)
        open(os.path.join(lower, "n002_neighborhood.package"), "wb").close()
        self.assertTrue(discovery.has_hood_file(lower))
        self.assertFalse(discovery.has_hood_file(os.path.join(loc, "Neighborhoods")))
        self.assertFalse(discovery.has_hood_file(os.path.join(loc, "missing")), "a folder that can't be read is no")
        with mock.patch.object(discovery, "_known_folder", lambda guid: None):   # Windows can't say: <home>\Downloads
            self.assertEqual(discovery.windows_downloads(), os.path.join(os.path.expanduser("~"), "Downloads"))
        with mock.patch.object(discovery, "_known_folder", lambda guid: r"D:\Moved\Downloads" if guid == discovery.DOWNLOADS_GUID else None):
            self.assertEqual(discovery.windows_downloads(), r"D:\Moved\Downloads")


    def test_no_app_code_builds_those_folders_by_hand(self):
        """(16 Dec, Phase 5's D4 follow-ups) a Downloads folder or a neighbourhood's user folder is always got from
        downloads_of / user_dir_of, so the rule lives in one place."""
        import re
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        by_hand = re.compile(r'os\.path\.join\([^()]*,\s*"Downloads"\)|os\.path\.dirname\(os\.path\.dirname\(hood_dir\)\)')
        found = []
        for sub in ("", "studio"):
            for name in sorted(os.listdir(os.path.join(here, sub))):
                if name.endswith(".py") and name != "discovery.py":
                    with open(os.path.join(here, sub, name), encoding="utf-8") as f:
                        found += [f"{sub}/{name}:{i}" for i, line in enumerate(f, 1) if by_hand.search(line)]
        self.assertEqual(found, [])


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

    def test_adding_the_live_link_tidies_its_own_crash_leftovers_only(self):
        """Audit 7.56: a crash mid-write left TS2Tracker.lua.<n>.<n>.tracker-part beside the Live link for good."""
        user = os.path.join(self.tmp, "Docs", "The Sims 2 Legacy")
        for rel in ("Lua/TS2Tracker.lua.1.2.tracker-part", "Lua/someone_else.lua.tracker-part", "TS2Tracker/want.txt.3.4.tracker-part",
                    "TS2Tracker/live.json"):
            os.makedirs(os.path.dirname(os.path.join(user, rel)), exist_ok=True)
            open(os.path.join(user, rel), "w").close()
        bridge.install(user)
        self.assertEqual(sorted(os.listdir(os.path.join(user, "Lua"))), ["TS2Tracker.lua", "someone_else.lua.tracker-part"])
        self.assertEqual(os.listdir(os.path.join(user, "TS2Tracker")), ["live.json"])


class NothingKeptInAGameFolder(TempCase):
    """(1188) A checking script gave the 3D faces the game's own folder to keep their lists in, and four files were left there."""

    def folder(self, *parts):
        p = os.path.join(self.tmp, *parts)
        os.makedirs(p, exist_ok=True)
        return p

    def test_a_game_folder_is_known_by_whats_in_it(self):
        steam, disc, ultimate = self.folder("Steam", "Sims 2"), self.folder("EA GAMES", "The Sims 2"), self.folder("UC")
        self.folder("Steam", "Sims 2", "Base", "TSData", "Res")
        self.folder("Steam", "Sims 2", "EP9", "TSData", "Res")
        self.folder("EA GAMES", "The Sims 2", "TSData", "Res")
        self.folder("UC", "Double Deluxe", "Base", "TSData", "Res")
        saves = self.folder("Documents", "The Sims 2")
        make_hood(os.path.join(saves, "Neighborhoods"), "N001")
        key = lambda p: p and os.path.normcase(os.path.realpath(p))
        for path, want in ((steam, steam), (self.folder("Steam", "Sims 2", "EP9", "TSBin"), os.path.join(steam, "EP9")), (self.folder("Steam", "Sims 2", "Tracker", "data"), steam),
                           (os.path.join(disc, "not", "made", "yet"), disc), (ultimate, ultimate), (saves, saves),
                           (os.path.join(saves, "Downloads", "Tracker", "data"), os.path.join(saves, "Downloads")), (os.path.join(saves, "SavedSims"), os.path.join(saves, "SavedSims")),
                           (os.path.join(saves, "Neighborhoods", "N001"), os.path.join(saves, "Neighborhoods"))):
            self.assertEqual(key(discovery.game_folder_over(path)), key(want), path)
        for path in (self.tmp, self.folder("Steam"), self.folder("EA GAMES", "Sims 2 Tracker", "data"), self.folder("Desktop", "Sims 2 Tracker", "data"),
                     self.folder("Documents", "The Sims 2", "Sims 2 Tracker", "data"), self.folder("Documents", "Downloads", "Sims 2 Tracker", "data")):
            self.assertIsNone(discovery.game_folder_over(path), path)

    def test_the_3d_faces_keep_no_list_there(self):
        import face3d
        game = self.folder("Sims 2")
        self.folder("Sims 2", "Base", "TSData", "Res")
        before = sorted(os.listdir(game))
        planner = face3d.Planner(game, lambda: False)
        with mock.patch.object(face3d.Install, "_packages", side_effect=AssertionError("the game was read")), self.assertRaisesRegex(RuntimeError, "inside the game's own folder"):
            planner.install.ready(None)
        self.assertEqual(sorted(os.listdir(game)), before)
        with open(os.path.join(game, "tracker.db"), "w"):   # (1330)
            pass
        with mock.patch.object(face3d.Install, "_packages", return_value=[]), self.assertRaisesRegex(RuntimeError, "can't find where The Sims 2 is installed"):
            planner.install.ready(None)

    def test_the_tracker_doesnt_start_with_its_data_there(self):
        import contextlib
        import io
        import server
        game = self.folder("Sims 2", "Base", "TSData") and os.path.join(self.tmp, "Sims 2")
        said = io.StringIO()
        with mock.patch("sys.argv", ["server.py", "--data", os.path.join(game, "data"), "--no-browser"]), mock.patch.object(server, "setup_logging", side_effect=AssertionError("it went on")), \
                contextlib.redirect_stdout(said):
            self.assertEqual(server.main(), server.GAME_FOLDER_EXIT)
        self.assertIn("is inside a game folder", said.getvalue())
        self.assertFalse(os.path.exists(os.path.join(game, "data")))
        # (1330) one set up there before this was checked goes on: refused, its player was left with the old version, never told why
        with open(os.path.join(self.folder("Sims 2", "data"), "tracker.db"), "w"):
            pass
        with mock.patch("sys.argv", ["server.py", "--data", os.path.join(game, "data"), "--no-browser"]), mock.patch.object(server, "setup_logging", side_effect=AssertionError("it went on")), \
                self.assertRaisesRegex(AssertionError, "it went on"):
            server.main()
