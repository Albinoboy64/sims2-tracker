"""The first ten minutes with a new copy (master plan, stage 6). The page's half is in page_checks_messages.js."""
import http.client
import json
import os
import shutil
import tempfile
import time
import unittest
from unittest import mock

from helpers import TempCase

import discovery
import firststart
import savebackup
import server


def touch(*parts, data=b"MZ", ago=0):
    p = os.path.join(*parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data)
    if ago:
        os.utime(p, (time.time() - ago,) * 2)


class Hoods(TempCase):
    """Three neighbourhoods; the one played last isn't the first by name."""

    def setUp(self):
        super().setUp()
        self.t = time.time() - 5000
        for n, code in enumerate(("E001", "N001", "N002")):
            touch(self.hoods_dir, code, f"{code}_Neighborhood.package", data=b"x" * 1000)
            when = self.t + (3000 if code == "N001" else n)
            os.utime(os.path.join(self.hoods_dir, code, f"{code}_Neighborhood.package"), (when, when))
        self.httpd = self.start_server()
        self.w = self.httpd.app.watcher
        self.read, self.said = [], []

        def load(path, **_):
            self.read.append(os.path.basename(path))
            self.said.append(self.w.progress.get("message"))
            return {"name": "Name of " + os.path.basename(path), "sims": [], "families": []}
        p = mock.patch.object(server.sims2data, "load_neighborhood", load)
        q = mock.patch.object(server.sims2data, "neighborhood_name", lambda f: "Name of " + os.path.basename(f)[:4])
        g = mock.patch.object(server, "running_game", lambda: None)
        m = mock.patch.object(server, "running_game_process", lambda: None)   # (its memory: the game open on this PC was read)
        for x in (p, q, g, m):
            x.start()
            self.addCleanup(x.stop)
        self.stamps = {}
        ing = mock.patch.object(self.store, "ingest", lambda data, **k: self.stamps.__setitem__(data["id"], data["stamp"]) or [])
        st = mock.patch.object(self.store, "stamp", self.stamps.get)
        for x in (ing, st, mock.patch.object(self.store, "outdated", lambda k: False), mock.patch.object(self.store, "note_rounds", lambda k: None, create=True)):
            x.start()
            self.addCleanup(x.stop)

    def get(self, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.httpd.server_address[1], timeout=20)
        c.request("POST" if body is not None else "GET", path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json"})
        r = c.getresponse()
        out = (r.status, json.loads(r.read()))
        c.close()
        return out

    def test_the_one_played_last_is_read_first_and_named(self):
        """113, 118."""
        self.w.scan_once()
        self.assertEqual(self.read[0], "N001")
        self.assertEqual(self.said[0], "Reading Name of N001 (1 of 3)…")

    def backing(self, fail=()):
        """Backups that are only noted: (the neighbourhoods in order, those in `fail` don't work)."""
        made = []

        def backup(key, path=None, auto=False):
            made.append(key)
            if key.split("~")[1] in fail:
                return False, "no room"
            self.store.set_setting("backup_stamp:" + key, self.stamps[key])
            touch(savebackup.folder_for(self.data, key), "2026-12-24 10-00-00.zip", data=b"z" * 400)
            return True, "ok"
        self.w.backup_hood = backup
        return made

    def names(self, made):
        return [k.split("~")[1] for k in made]

    def test_a_first_start_backs_up_every_neighbourhood_and_says_so(self):
        """114, 401 to 403: the one played last first, with the number and the space on the page."""
        made = self.backing()
        self.assertIsNone(self.get("/api/hoods")[1]["first"]["backup"], "nothing read yet")
        self.w.scan_once()
        said = self.get("/api/hoods")[1]["first"]["backup"]   # in the first 30 seconds too, before any backup
        self.assertEqual((said["count"], said["done"], said["bytes"], said["wait"]), (3, 0, 3000, False))
        self.w.game_running = True
        self.assertTrue(self.get("/api/hoods")[1]["first"]["backup"]["wait"], "they start once the game is closed")
        self.w.game_running = False
        self.w._auto_backup()
        self.assertEqual((self.names(made)[0], sorted(self.names(made))), ("N001", ["E001", "N001", "N002"]))
        said = self.get("/api/hoods")[1]["first"]["backup"]
        self.assertEqual((said["count"], said["done"], said["bytes"]), (3, 3, 1200), "what the backups really take")
        self.assertEqual(self.get("/api/backup-settings", {"first": "ok"})[0], 200)
        self.assertIsNone(self.get("/api/hoods")[1]["first"]["backup"])

    def test_nothing_is_said_with_automatic_backups_off(self):
        self.w.scan_once()
        self.store.set_setting("backup_auto", False)
        self.assertIsNone(self.get("/api/hoods")[1]["first"]["backup"])

    def test_a_neighbourhood_with_no_backup_never_waits_to_be_played(self):
        """401: on a tracker that already has backups, whichever way it came to have none."""
        made = self.backing()
        self.w.scan_once()
        self.w._auto_backup()
        with self.subTest("a neighbourhood newly made in the game"):
            touch(self.hoods_dir, "N003", "N003_Neighborhood.package", data=b"x" * 1000, ago=60)
            self.w.scan_once()
            made.clear()
            self.w._auto_backup()
            self.assertEqual(self.names(made), ["N003"])
        with self.subTest("a second game folder"):
            other = os.path.join(self.tmp, "second", "The Sims 2")
            touch(other, "Neighborhoods", "G001", "G001_Neighborhood.package", data=b"x" * 1000, ago=60)
            inst, _ = self.store.add_instance(other)
            self.w.scan_once()
            made.clear()
            self.w._auto_backup()
            self.assertEqual(made, [f"{inst}~G001"])
        with self.subTest("a version never backed up, put in the game by Switch to or Fresh Maxis start"):
            key = f"{self.inst}~E001"   # the switch brings the version's own settings and backups folder: none
            self.store.set_setting("backup_stamp:" + key, None)
            shutil.rmtree(savebackup.folder_for(self.data, key), ignore_errors=True)
            self.w._auto_backup()   # 8.56 noted its save time here and waited for another
            made.clear()
            self.store.set_setting("backup_stamp:" + key, None)
            shutil.rmtree(savebackup.folder_for(self.data, key), ignore_errors=True)
            self.w._auto_backup()
            self.assertEqual(made, [key])

    def test_a_first_backup_that_failed_is_tried_again_in_half_an_hour(self):
        """401: and the page doesn't say it's still being made."""
        made = self.backing(fail=("N001", "N002"))
        self.w.scan_once()
        self.w._auto_backup()
        self.w._auto_backup()
        self.assertEqual(sorted(self.names(made)), ["E001", "N001", "N002"], "not again at once")
        said = self.get("/api/hoods")[1]["first"]["backup"]
        self.assertEqual((said["count"], said["done"], said["failed"]), (3, 1, 2))
        made.clear()
        with mock.patch.object(server.time, "time", lambda t=time.time(): t + 1900):
            self.w._auto_backup()
        self.assertEqual(sorted(self.names(made)), ["N001", "N002"])

    def test_a_neighbourhood_that_goes_meanwhile_isnt_waited_for(self):
        """506: "Backing up all 3... 2 done", with no OK, until the tracker was restarted."""
        self.backing(fail=("N002",))
        self.w.scan_once()
        self.w._auto_backup()
        gone = self.get("/api/hoods")[1]["first"]["backup"]
        self.assertEqual((gone["count"], gone["done"], gone["failed"]), (3, 2, 1))
        self.w._auto_failed.clear()   # (its half hour is up: being made again)
        dirs = [d for d in self.w._hood_dirs() if not d[0].endswith("~N002")]
        with mock.patch.object(self.w, "_hood_dirs", lambda: dirs):
            said = self.get("/api/hoods")[1]["first"]["backup"]
        self.assertEqual((said["count"], said["done"], said["failed"]), (2, 2, 0))

    def test_ok_with_some_not_backed_up_yet_is_the_last_of_it(self):
        """507: it came back at each look."""
        made = self.backing(fail=("N001", "N002"))
        self.w.scan_once()
        self.w._auto_backup()
        self.get("/api/backup-settings", {"first": "ok"})
        self.assertIsNone(self.get("/api/hoods")[1]["first"]["backup"])
        self.w.first_backups.clear()   # (612) as after a restart
        self.assertIsNone(self.get("/api/hoods")[1]["first"]["backup"])
        made.clear()
        with mock.patch.object(server.time, "time", lambda t=time.time(): t + 1900):
            self.w._auto_backup()
        self.assertEqual(sorted(self.names(made)), ["N001", "N002"], "still tried again by themselves")

    def test_a_copy_that_already_backs_up_carries_on(self):
        """114: a neighbourhood with a backup is still backed up after each save."""
        self.w.scan_once()
        for key, stamp in self.stamps.items():
            self.store.set_setting("backup_stamp:" + key, stamp - 60)
        made = []
        self.w.backup_hood = lambda key, path=None, auto=False: (made.append(key.split("~")[1]), (True, "ok"))[1]
        self.w._auto_backup()
        self.assertEqual(sorted(made), ["E001", "N001", "N002"])

    def test_the_list_says_whether_the_pc_is_still_being_searched(self):
        """115."""
        self.w.deep["running"] = True
        self.assertTrue(self.get("/api/hoods")[1]["deep"]["running"])

    def test_the_tracker_s_folder_inside_onedrive_is_said(self):
        """116."""
        with mock.patch.dict(os.environ, {"OneDrive": self.tmp}):
            self.assertEqual(self.get("/api/hoods")[1]["first"]["synced"], "OneDrive")
        with mock.patch.dict(os.environ, {"OneDrive": self.data + "-elsewhere", "OneDriveConsumer": "", "OneDriveCommercial": ""}):
            self.assertIsNone(self.get("/api/hoods")[1]["first"]["synced"])

    def test_other_online_folders_are_known_by_name(self):
        for path, name in ((r"C:\Users\x\Dropbox\Sims 2 Tracker\data", "Dropbox"), (r"C:\Users\x\Dropbox (Home)\data", "Dropbox"),
                           (r"C:\Users\x\iCloudDrive\t", "iCloudDrive"), (r"C:\My Dropbox notes\t", None)):
            self.assertEqual(firststart.synced_folder(path), name, path)

    def test_the_same_game_by_another_path_isnt_learnt_again(self):
        """(437) A drive letter given to a folder, or a link to it, made it a second game at each start."""
        root = os.path.join(self.tmp, "odd", "S2")
        for d, exe in (("Base", "Sims2.exe"), ("EP9", "Sims2EP9.exe")):
            os.makedirs(os.path.join(root, d, "TSData", "Res"))
            touch(root, d, "TSBin", exe)
        other = os.path.join(self.tmp, "Link", "S2")
        exe = os.path.join(root, "EP9", "TSBin", "Sims2EP9.exe")
        real = discovery.real_case
        with mock.patch.object(discovery, "game_installs", lambda *a: [other]), \
                mock.patch.object(discovery, "real_case", lambda p: real(p.replace(os.path.join(self.tmp, "Link"), os.path.join(self.tmp, "odd")))):
            self.assertIsNone(firststart.learn_game(self.store, exe))
        self.assertEqual(self.store.setting("game_folders", []), [])

    def test_a_game_in_an_unusual_place_is_learnt_from_the_one_being_played(self):
        """118: and not again once it's taken off the list."""
        root = os.path.join(self.tmp, "odd", "S2")
        for d, exe in (("Base", "Sims2.exe"), ("EP9", "Sims2EP9.exe")):
            os.makedirs(os.path.join(root, d, "TSData", "Res"))
            touch(root, d, "TSBin", exe)
        was = discovery.added_folders
        self.addCleanup(setattr, discovery, "added_folders", was)
        discovery.added_folders = lambda: list(self.store.setting("game_folders", []) or [])
        with mock.patch.object(server, "running_game", lambda: (time.time(), os.path.join(root, "EP9", "TSBin", "Sims2EP9.exe"))), \
                mock.patch.object(self.httpd.app, "before_play", lambda *a: None):
            self.w._last_game_check = 0
            self.w._hk_game(time.time())
            discovery._installs_cache = (None, 0.0, [])
            got = self.get("/api/games")[1]["games"]
            self.assertEqual([(os.path.normcase(g["root"]), g["found"]) for g in got], [(os.path.normcase(root), "learnt")])
            self.assertEqual(self.get("/api/games", {"action": "remove", "root": got[0]["root"]})[0], 200)
            discovery._installs_cache = (None, 0.0, [])
            self.w.game_running, self.w._last_game_check = False, 0
            self.w._hk_game(time.time())
            discovery._installs_cache = (None, 0.0, [])
            self.assertEqual(self.get("/api/games")[1]["games"], [])


class WholeGame(unittest.TestCase):
    """117, 118: a pack's folder, or a bundle of packs, is part of one game."""
    LAYOUT = (("Double Deluxe", "Base", "Sims2.exe"), ("Double Deluxe", "EP2", "Sims2EP2.exe"), ("University Life", "EP1", "Sims2EP1.exe"),
              ("Fun with Pets", "SP9", "Sims2EP9.exe"), ("Seasons", "", "Sims2EP5.exe"), ("Apartment Life", "", "Sims2EP8.exe"))

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def pack(self, *parts):
        *folder, exe = parts
        d = os.path.join(self.tmp, *folder)
        os.makedirs(os.path.join(d, "TSData", "Res"), exist_ok=True)
        touch(d, "TSBin", exe)
        return os.path.normpath(d)

    def installs(self, listed):
        with mock.patch.object(discovery, "_registry_installs", lambda: list(listed)), mock.patch.object(discovery, "_steam_libraries", lambda: []), \
                mock.patch.object(discovery, "_epic_installs", lambda: []), mock.patch.object(discovery, "_plain_game_places", lambda: []), \
                mock.patch.dict(os.environ, {"ProgramFiles": "", "ProgramFiles(x86)": ""}), \
                mock.patch.object(discovery.os, "scandir", self.scandir):
            return discovery._found_installs()

    def scandir(self, p="."):
        if not os.path.normcase(str(p)).startswith(os.path.normcase(self.tmp)):
            raise OSError("not in tests")
        return self._real(p)
    _real = staticmethod(os.scandir)

    def test_an_ultimate_collection_listed_pack_by_pack_is_one_game(self):
        folders = [self.pack("UC", *(x for x in p if x)) for p in self.LAYOUT]
        got = self.installs(folders)
        self.assertEqual([os.path.normcase(p) for p in got], [os.path.normcase(os.path.join(self.tmp, "UC"))])
        self.assertEqual(sorted(discovery.game_from_root(got[0]).folders), ["BASE", "EP1", "EP2", "EP5", "EP8", "SP9"])

    def test_picking_a_pack_or_a_bundle_finds_the_whole_game(self):
        folders = [self.pack("UC", *(x for x in p if x)) for p in self.LAYOUT]
        for f in folders + [os.path.join(self.tmp, "UC", "Double Deluxe"), os.path.join(self.tmp, "UC")]:
            with self.subTest(os.path.relpath(f, self.tmp)):
                self.assertEqual(os.path.normcase(discovery.game_from_folder(f)[0] or ""), os.path.normcase(os.path.join(self.tmp, "UC")))
        for d, exe in (("Base", "Sims2.exe"), ("EP1", "Sims2EP1.exe"), ("EP9", "Sims2EP9.exe")):
            f = self.pack("L", "Legacy", d, exe)
        for d in ("Base", "EP1", "EP9", ""):
            with self.subTest("Legacy " + d):
                self.assertEqual(os.path.normcase(discovery.game_from_folder(os.path.join(self.tmp, "L", "Legacy", d))[0] or ""),
                                 os.path.normcase(os.path.join(self.tmp, "L", "Legacy")))

    def test_games_side_by_side_stay_apart(self):
        """Two whole games in one folder, and disc packs beside each other, are never taken for one collection."""
        a = [self.pack("G", "One", d, x) for d, x in (("Base", "Sims2.exe"), ("EP9", "Sims2EP9.exe"))]
        b = [self.pack("G", "Two", d, x) for d, x in (("Base", "Sims2.exe"), ("EP9", "Sims2EP9.exe"))]
        self.assertEqual({os.path.normcase(p) for p in self.installs([os.path.dirname(a[0]), os.path.dirname(b[0])])},
                         {os.path.normcase(os.path.join(self.tmp, "G", x)) for x in ("One", "Two")})
        disc = [self.pack("EA", "Games", n, x) for n, x in (("The Sims 2", "Sims2.exe"), ("The Sims 2 University", "Sims2EP1.exe"))]
        self.assertEqual([os.path.normcase(p) for p in self.installs(disc)], [os.path.normcase(disc[0])])


    def test_double_deluxe_with_later_discs_is_one_game(self):
        """414: its three packs are in one folder, and Seasons and Apartment Life in their own beside it."""
        dd = [self.pack("EA GAMES", "The Sims 2 Double Deluxe", d, x) for d, x in (("Base", "Sims2.exe"), ("EP2", "Sims2EP2.exe"), ("SP4", "Sims2SP4.exe"))]
        later = [self.pack("EA GAMES", n, x) for n, x in (("The Sims 2 Seasons", "Sims2EP5.exe"), ("The Sims 2 Apartment Life", "Sims2EP8.exe"))]
        root = os.path.dirname(dd[0])
        for listed in ([root, *later], [*later, root], later):
            self.assertEqual([os.path.normcase(p) for p in self.installs(listed)], [os.path.normcase(root)])
        g = discovery.game_from_root(root)
        self.assertEqual((sorted(g.folders), g.edition), (["BASE", "EP2", "EP5", "EP8", "SP4"], "disc"))
        self.assertEqual(os.path.basename(discovery.game_exe(root)), "Sims2EP8.exe")
        for f in [root, *later]:
            with self.subTest(os.path.basename(f)):
                self.assertEqual(os.path.normcase(discovery.game_from_folder(f)[0] or ""), os.path.normcase(root))
        # a whole collection beside a disc pack it already has is another game
        whole = [self.pack("X", "The Sims 2 Legacy Collection", d, x) for d, x in (("Base", "Sims2.exe"), ("EP5", "Sims2EP5.exe"))]
        old = self.pack("X", "The Sims 2 Seasons", "Sims2EP5.exe")
        self.assertEqual(len(self.installs([os.path.dirname(whole[0]), old])), 2)


class AfterAnUpdate(TempCase):
    def test_restarts_by_itself_only_with_a_window_of_its_own(self):
        """118: without Edge or Chrome the launcher has already ended, so nothing starts the new version."""
        httpd = self.start_server()

        def install():
            c = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=20)
            c.request("POST", "/api/update", json.dumps({"action": "install"}), {"Content-Type": "application/json"})
            got = json.loads(c.getresponse().read())
            c.close()
            return got["restart"]
        import firststart
        with mock.patch.object(server.UPDATER, "install", lambda p: (True, "ok")), mock.patch.object(server, "request_quit", lambda *a, **k: None), \
                mock.patch.object(server, "LAUNCHER", 2):
            for has in (True, False):
                with mock.patch.object(firststart, "has_window_browser", lambda has=has: has):
                    self.assertEqual(install(), has)
