"""Any copy of the game (plan Part 1, A): CD/DVD installs with one folder per pack, other languages, dotted names
and wrapper folders, copies the owner adds by hand, and which game plays a save folder. All fake folders."""
import json
import os
from unittest import mock

from helpers import TempCase

import discovery
import gamemods
import server


def touch(*parts, data=b""):
    path = os.path.join(*parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    return path


DISC_PACKS = [("The Sims 2", "Sims2.exe"), ("The Sims 2 University", "Sims2EP1.exe"), ("The Sims 2 Nightlife", "Sims2EP2.exe"),
              ("The Sims 2 Open for Business", "Sims2EP3.exe"), ("The Sims 2 Pets", "Sims2EP4.exe"), ("The Sims 2 Seasons", "Sims2EP5.exe"),
              ("The Sims 2 Bon Voyage", "Sims2EP6.exe"), ("The Sims 2 FreeTime", "Sims2EP7.exe"), ("The Sims 2 Apartment Life", "Sims2EP8.exe"),
              ("The Sims 2 Family Fun Stuff", None), ("The Sims 2 Glamour Life Stuff", None), ("The Sims 2 Happy Holiday Stuff", None),
              ("The Sims 2 Celebration! Stuff", None), ("The Sims 2 H&M Fashion Stuff", None), ("The Sims 2 Teen Style Stuff", None),
              ("The Sims 2 Kitchen & Bath Interior Design Stuff", None), ("The Sims 2 Mansion and Garden Stuff", "Sims2EP9.exe")]


class Games(TempCase):
    def setUp(self):
        super().setUp()
        self.ea = os.path.join(self.tmp, "Program Files", "EA GAMES")
        self._found, self._added, self._for = discovery._found_installs, discovery.added_folders, discovery.choose_for
        discovery._installs_cache = discovery._found_cache = (None, 0.0, [])

    def tearDown(self):
        discovery._found_installs, discovery.added_folders, discovery.choose_for = self._found, self._added, self._for
        discovery._installs_cache = discovery._found_cache = (None, 0.0, [])
        super().tearDown()

    def disc(self, n, parent=None):
        parent = parent or self.ea
        folders = []
        for name, exe in DISC_PACKS[:n]:
            folder = os.path.join(parent, name)
            os.makedirs(os.path.join(folder, "TSData", "Res"), exist_ok=True)
            if exe:
                touch(folder, "TSBin", exe, data=b"MZ")
            folders.append(folder)
        return folders

    def same(self, a, b, msg=None):
        self.assertEqual(os.path.normcase(a), os.path.normcase(b), msg)

    def test_the_search_for_installs_is_remembered_briefly_but_added_folders_are_always_current(self):
        """7.33: every 3D face searched the registry and the drives twice (~70 ms each)."""
        import server
        searches, added = [], []

        def found(extra=()):
            searches.append(1)
            return [r"C:\Games\A"]
        discovery._found_installs = found
        discovery.added_folders = lambda: list(added)
        self.assertEqual(discovery.game_installs(), [r"C:\Games\A"])
        added.append(self.disc(1)[0])
        self.assertEqual(len(discovery.game_installs()), 2, "a folder added by hand shows straight away")
        self.assertEqual(len(searches), 1)
        server.forget_game_caches()
        discovery.game_installs()
        self.assertEqual(len(searches), 2, "adding or removing a game folder searches again")
        discovery._found_cache = (discovery._found_cache[0], discovery._found_cache[1] - discovery.FOUND_FOR - 1, discovery._found_cache[2])
        discovery.game_installs()
        self.assertEqual(len(searches), 3, "and so does time passing")

    def test_a_disc_install_is_one_game_under_its_base_folder(self):
        for n in (1, 4, 17):
            folders = self.disc(n, os.path.join(self.tmp, f"disc{n}"))
            got = discovery._group_disc_folders(list(reversed(folders)))
            self.assertEqual(len(got), 1, n)
            self.same(got[0], folders[0])
            [packs] = discovery.installed_packs(got)
            self.assertEqual(len(packs["packs"]), n, packs)
            self.assertEqual(discovery.game_from_root(got[0]).edition, "disc")
        self.assertEqual(discovery.installed_packs([os.path.join(self.tmp, "disc17", "The Sims 2")])[0]["packs"],
                         sorted(["BASE", "EP1", "EP2", "EP3", "EP4", "EP5", "EP6", "EP7", "EP8", "SP1", "SP2", "SP3", "SP4", "SP5", "SP6", "SP7", "SP9"]))

    def test_the_newest_packs_program_plays_it_and_its_program_maps_to_the_game(self):
        folders = self.disc(17)
        base = folders[0]
        self.assertEqual(os.path.basename(discovery.game_exe(base)), "Sims2EP9.exe")
        self.same(discovery.install_of(os.path.join(folders[-1], "TSBin", "Sims2EP9.exe"), [base]), base)
        self.same(discovery.install_of(os.path.join(folders[3], "TSBin", "Sims2EP3.exe"), [base]), base)
        self.assertEqual(discovery.game_folders([base])[0], base)
        self.assertEqual(len(discovery.game_folders([base])), 17)

    def test_base_game_alone(self):
        [base] = self.disc(1)
        self.assertEqual(discovery.installed_packs([base])[0]["packs"], ["BASE"])
        self.assertEqual(os.path.basename(discovery.game_exe(base)), "Sims2.exe")

    def test_packs_named_in_another_language_are_told_by_their_program(self):
        parent = os.path.join(self.tmp, "Programme", "EA GAMES")
        for name, exe in (("Die Sims 2", "Sims2.exe"), ("Die Sims 2 Wilde Campus-Jahre", "Sims2EP1.exe"),
                          ("Die Sims 2 Gute Reise", "Sims2EP6.exe"), ("Die Sims 2 Vier Jahreszeiten", "Sims2EP5.exe")):
            os.makedirs(os.path.join(parent, name, "TSData"))
            touch(parent, name, "TSBin", exe, data=b"MZ")
        base = os.path.join(parent, "Die Sims 2")
        self.assertEqual(discovery.installed_packs([base])[0]["packs"], ["BASE", "EP1", "EP5", "EP6"])
        self.assertTrue(discovery._game_name("Les Sims 2") and discovery._game_name("The.Sims.2.Legacy.Collection"))

    def test_a_dotted_download_with_a_wrapper_folder(self):
        top = os.path.join(self.tmp, "Downloads", "The.Sims.2.Legacy.Collection")
        for pack in ("Base", "EP1", "EP9", "SP8"):
            os.makedirs(os.path.join(top, "game", pack, "TSData"))
        touch(top, "game", "EP9", "TSBin", "Sims2EP9.exe", data=b"MZ")
        root, why = discovery.game_from_folder(top)
        self.assertIsNone(why)
        self.same(root, os.path.join(top, "game"))
        self.assertEqual(discovery.edition_of(root), "legacy")
        self.same(discovery.normalise_root(os.path.join(top, "game", "EP9")), os.path.join(top, "game"),
                  "one pack folder of the Legacy layout: the folder above it, and no higher")

    def test_an_added_folder_isnt_worked_out_again_each_time(self):
        """(436) It looks through the folders beside it, and the list of games is asked for with every page."""
        top = os.path.join(self.tmp, "added")
        touch(top, "Base", "TSData", "x"); touch(top, "EP9", "TSBin", "Sims2EP9.exe", data=b"MZ"); touch(top, "EP9", "TSData", "x")
        asked, real = [], discovery.normalise_root
        with mock.patch.object(discovery, "added_folders", lambda: [top]), mock.patch.object(discovery, "_found_installs", lambda *a: []), \
                mock.patch.object(discovery, "normalise_root", lambda p: asked.append(p) or real(p)):
            first = discovery.game_installs()
            self.assertEqual((len(first), discovery.game_installs(), len(asked)), (1, first, 1))
            self.assertTrue(gamemods.added(first[0]))
            self.assertEqual(len(asked), 1, "(619) nor to name it")
            os.rename(top, top + " gone")
            self.assertEqual(discovery.game_installs(), [])

    def test_folders_that_arent_the_game_are_refused(self):
        os.makedirs(os.path.join(self.tmp, "Photos", "Holiday"))
        self.assertEqual(discovery.game_from_folder(os.path.join(self.tmp, "Photos")), (None, "it doesn't look like a Sims 2 game folder"))
        lonely = os.path.join(self.tmp, "Nightlife only", "The Sims 2 Nightlife")
        os.makedirs(os.path.join(lonely, "TSData"))
        touch(lonely, "TSBin", "Sims2EP2.exe", data=b"MZ")
        self.assertEqual(discovery.game_from_folder(lonely)[1], "the base game's files aren't in it")
        nogame = os.path.join(self.tmp, "Copied data", "Base")
        os.makedirs(os.path.join(nogame, "TSData"))
        self.assertIn("no game program", discovery.game_from_folder(os.path.dirname(nogame))[1])
        self.assertIsNone(discovery.normalise_root(self.tmp), "never the folder above everything")

    def test_add_and_remove_a_game_folder_through_the_picker_only(self):
        srv = self.start_server()
        port = srv.server_address[1]
        discovery._found_installs = lambda extra=(): []
        discovery.added_folders = lambda: list(self.store.setting("game_folders", []) or [])
        [base] = self.disc(1)
        picked = []
        server.pick_folder = lambda *a, **k: picked.append(1) or base

        def post(body):
            import http.client
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            c.request("POST", "/api/games", json.dumps(body), {"Content-Type": "application/json", "Host": f"127.0.0.1:{port}",
                                                               "Sec-Fetch-Site": "same-origin"})
            r = c.getresponse()
            try:
                return r.status, json.loads(r.read() or b"{}")
            finally:
                c.close()
        code, body = post({"action": "add", "dialog": "yes", "path": base})
        self.assertEqual((code, body.get("cancelled")), (200, True), "a typed path is never accepted")
        code, body = post({"action": "add", "dialog": True})
        self.assertEqual(code, 200, body)
        self.same(body["root"], base)
        [g] = body["games"]
        self.assertEqual((g["found"], g["packs"], g["last_seen"]), ("added", ["BASE"], None))
        self.same(discovery.cached_installs()[0], base)
        self.store.game_seen(1000.0, base)
        self.assertEqual(self.store.game_last_seen(base) > 0, True)
        st = gamemods.scan(base)
        self.assertEqual(st["kind"], "disc-added")
        self.assertEqual(st["blocked"], gamemods.NEEDS_EP9, "TS2 Extender needs Sims2EP9.exe, which this copy doesn't have")
        self.assertEqual(post({"action": "remove", "root": os.path.join(self.tmp, "elsewhere")})[0], 400)
        code, body = post({"action": "remove", "root": base})
        self.assertEqual((code, body["games"]), (200, []))
        self.assertTrue(os.path.isfile(os.path.join(base, "TSBin", "Sims2.exe")), "removing never touches files")
        server.pick_folder = lambda *a, **k: os.path.join(self.tmp, "nothing here")
        os.makedirs(os.path.join(self.tmp, "nothing here"))
        code, body = post({"action": "add", "dialog": True})
        self.assertEqual(code, 400)
        self.assertTrue(body["final"], "no Try again after it: it says what to do")
        self.assertTrue(body["error"].startswith("Couldn't add this folder:") and body["error"].endswith("Choose the folder The Sims 2 is installed in."))
        self.opened.clear()   # the stand-in picker above was this test's own

    def test_a_missing_added_folder_is_kept_and_shown_not_found(self):
        discovery._found_installs = lambda extra=(): []
        gone = os.path.join(self.tmp, "USB", "The Sims 2")
        self.store.set_setting("game_folders", [gone])
        discovery.added_folders = lambda: list(self.store.setting("game_folders", []) or [])
        self.assertEqual(discovery.game_installs(), [])
        [g] = server.games_list(self.store)
        self.assertEqual((g["exists"], g["found"]), (False, "added"))
        self.assertEqual(self.store.setting("game_folders"), [gone])

    def test_the_game_the_owner_picks_plays_a_save_folder(self):
        a, b = self.disc(1, os.path.join(self.tmp, "A")), self.disc(1, os.path.join(self.tmp, "B"))
        installs = [a[0], b[0]]
        discovery.choose_for = server.choose_for(self.store)
        self.same(discovery.install_for(self.game, installs), a[0])
        self.store.set_setting(server.game_for_key(self.game), b[0])
        self.same(discovery.install_for(self.game, installs), b[0])

    def test_pack_folders_alone_arent_taken_for_the_legacy_collection(self):
        """Audit GH4: a copy with only EPn/SPn folders (a collection disc's layout, say) read as the Legacy Collection,
        so its "The Sims 2" saves weren't matched to it. Legacy needs its own Base and EP9 folders."""
        fwp = os.path.join(self.ea, "The Sims 2 Fun with Pets Collection")
        for sub in ("EP4", "SP1", "EP9"):
            os.makedirs(os.path.join(fwp, sub, "TSData"))
        touch(fwp, "EP9", "TSBin", "Sims2EP9.exe", data=b"MZ")
        self.assertNotEqual(discovery.game_from_root(fwp).edition, "legacy")
        self.assertEqual(sorted(discovery.game_from_root(fwp).folders), ["EP4", "SP1", "SP9"])
        self.assertEqual(discovery.same_edition(os.path.join(self.tmp, "EA Games", "The Sims 2"), [fwp]), [fwp])
        lc = os.path.join(self.tmp, "LC")
        for sub in ("Base", "EP1", "EP9"):
            os.makedirs(os.path.join(lc, sub, "TSData"))
        self.assertEqual(discovery.game_from_root(lc).edition, "legacy")

    def test_the_store_edition_is_recognised(self):
        """Audit GH5: the Store Edition's folder and its game program (Sims2SC.exe) weren't recognised."""
        for name, exe in (("The Sims 2", "Sims2.exe"), ("The Sims 2 Store Edition", "Sims2SC.exe")):
            os.makedirs(os.path.join(self.ea, name, "TSData"))
            touch(self.ea, name, "TSBin", exe, data=b"MZ")
        base = os.path.join(self.ea, "The Sims 2")
        self.assertEqual(discovery.installed_packs([base])[0]["packs"], ["BASE", "STORE"])
        self.assertEqual(os.path.basename(discovery.game_exe(base)), "Sims2.exe", "the base game's program comes first")
        self.assertEqual(discovery._exe_pack(os.path.join(self.ea, "The Sims 2 Store Edition")), "STORE")

    def lc(self, where, packs=("Base", "EP1", "EP9", "SP1")):
        for sub in packs:
            os.makedirs(os.path.join(where, sub, "TSData"), exist_ok=True)
        touch(where, "EP9", "TSBin", "Sims2EP9.exe", data=b"MZ")
        return where

    def test_copies_from_epic_and_in_a_games_folder_are_found(self):
        """Audit GH7: copies outside Program Files, Steam and the registry were only found when added by hand."""
        epic_game = self.lc(os.path.join(self.tmp, "Epic", "TheSims2LegacyCollection"))
        manifests = os.path.join(self.tmp, "Manifests")
        touch(manifests, "A1B2.item", data=json.dumps({"DisplayName": "The Sims 2 Legacy Collection", "InstallLocation": epic_game}).encode())
        touch(manifests, "C3D4.item", data=json.dumps({"DisplayName": "Another Game", "InstallLocation": self.tmp}).encode())
        touch(manifests, "broken.item", data=b"{not json")
        self.same(discovery._epic_installs(manifests)[0], epic_game)
        self.assertEqual(len(discovery._epic_installs(manifests)), 1)
        games = os.path.join(self.tmp, "D", "Games")
        named_oddly = self.lc(os.path.join(games, "TS2 LC", "game"))   # a wrapper folder, and a name that isn't the game's
        disc = self.disc(3, os.path.join(games, "Sims"))
        os.makedirs(os.path.join(games, "Photos", "2024"))
        os.makedirs(os.path.join(games, "Half copied", "Base", "TSData"))   # no game program: not a game
        found = discovery._by_contents([games])
        self.assertEqual(sorted(os.path.normcase(f) for f in found),
                         sorted(os.path.normcase(f) for f in (named_oddly, disc[0])))

    def test_a_legacy_copy_without_ikea_is_noted_by_its_contents(self):
        """Audit GH6: EA's Legacy Collection has no IKEA Home Stuff. Told by the pack's own files, not its number."""
        lc = self.lc(os.path.join(self.tmp, "LC"))
        self.assertFalse(discovery.has_ikea(lc))
        os.makedirs(os.path.join(lc, "SP8", "TSData"))   # an empty SP8 folder isn't IKEA
        self.assertFalse(discovery.has_ikea(lc))
        touch(lc, "Extra", discovery.IKEA_FILE)   # put back under another name
        self.assertTrue(discovery.has_ikea(lc))
        uc = os.path.join(self.tmp, "UC")
        touch(uc, "University Life", "SP8", discovery.IKEA_FILE)
        os.makedirs(os.path.join(uc, "Double Deluxe", "Base", "TSData"))
        self.assertTrue(discovery.has_ikea(uc))

    def test_the_registry_pack_list_is_matched_to_its_copy(self):
        """Audit GH10: the installers' own pack list (EPsInstalled) against the pack folders."""
        self.assertEqual(discovery.packs_from_list("Sims2EP1.exe,Sims2SP8.exe,,Sims2EP9.exe,junk"), {"EP1", "SP8", "SP9"})
        uc = os.path.join(self.tmp, "UC")
        lists = [(os.path.join(uc, "Double Deluxe", "Base"), "The Sims 2 Ultimate Collection", {"EP1", "SP8"}),
                 (None, "The Sims 2 Legacy", {"EP1", "SP9"})]
        self.assertEqual(discovery.registry_packs(uc, "ultimate", True, lists), {"EP1", "SP8"})
        self.assertEqual(discovery.registry_packs(os.path.join(self.tmp, "LC"), "legacy", True, lists), {"EP1", "SP9"})
        self.assertIsNone(discovery.registry_packs(os.path.join(self.tmp, "LC"), "legacy", False, lists), "not for a copy added by hand")
        self.assertIsNone(discovery.registry_packs(os.path.join(self.tmp, "UCX"), "ultimate", True, lists), "a folder name that only starts the same")

    def test_health_check_says_which_copies_have_no_saves_ikea_or_listed_packs(self):
        """Audit GH6, GH9, GH10 in the game folders list."""
        lc = self.lc(os.path.join(self.tmp, "LC"))
        disc = self.disc(2)
        discovery._found_installs = lambda extra=(): [lc, disc[0]]
        discovery.added_folders = lambda: []
        real = discovery._registry_pack_lists
        discovery._registry_pack_lists = lambda: [(None, "The Sims 2 Legacy", {"EP1", "SP1", "SP9", "EP2"})]
        try:
            got = {g["edition"]: g for g in server.games_list(self.store)}
        finally:
            discovery._registry_pack_lists = real
        self.assertFalse(got["legacy"]["saves"], "the save folder here is plain \"The Sims 2\", not the Legacy one")
        self.assertTrue(got["disc"]["saves"])
        self.assertFalse(got["legacy"]["ikea"])
        self.assertNotIn("ikea", got["disc"])
        self.assertEqual(got["legacy"]["registry"], {"not_listed": [], "missing": ["Nightlife"]})
        self.assertNotIn("registry", got["disc"])

    def test_steam_and_ea_app_layouts_read_as_before(self):
        uc = os.path.join(self.tmp, "EA Games", "The Sims 2 Ultimate Collection")
        for sub in ("Seasons", os.path.join("Double Deluxe", "Base"), os.path.join("Fun with Pets", "SP9")):
            os.makedirs(os.path.join(uc, sub, "TSData"))
        lc = os.path.join(self.tmp, "steamapps", "common", "The Sims 2 Legacy Collection")
        for sub in ("Base", "EP1", "EP9"):
            os.makedirs(os.path.join(lc, sub, "TSData"))
        os.makedirs(os.path.join(lc, "EP9", "TSBin"))
        open(os.path.join(lc, "EP9", "TSBin", "Sims2EP9.exe"), "wb").close()
        self.assertEqual([discovery.edition_of(uc), discovery.edition_of(lc)], ["ultimate", "legacy"])
        self.assertEqual(discovery.game_folders([uc, lc]), [uc, lc], "one folder each, exactly as before")
        self.assertEqual(discovery._group_disc_folders([uc, lc]), [uc, lc])
        self.assertEqual(gamemods.install_kind(lc), "legacy-steam")
        self.assertEqual((gamemods.scan(lc)["blocked"], gamemods.scan(lc)["warn"]), (None, None))
