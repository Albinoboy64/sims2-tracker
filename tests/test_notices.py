"""Phase 5.4 and 5.5: one change notice for each change (the game folders, Downloads, a save, a made item, a Live link
session), with every cache and view listening, and one shared reading of a Downloads folder. Each test makes the
change and checks every listener updated. Everything happens in temporary folders; Windows' watch is tried on one."""
import os
import time
import types
import unittest
from unittest import mock

from helpers import TempCase, T, bhav, package, wait_for

import ccfolder
import ccscan
import face3d
import loadorder
import modchanges
import notices
import server
import stability


class Notices(unittest.TestCase):
    def test_listeners_told_in_turn_and_a_failing_one_doesnt_stop_the_rest(self):
        got = []
        before = notices.stamp(notices.SAVE)
        notices.listen(notices.SAVE, lambda i: (_ for _ in ()).throw(RuntimeError("broken")), "test broken")
        notices.listen(notices.SAVE, lambda i: got.append(i), "test kept")
        with self.assertLogs("tracker", "ERROR"):
            n = notices.notify(notices.SAVE, hood="1~N001")
        self.assertEqual(n, before + 1)
        self.assertEqual(notices.stamp(notices.SAVE), before + 1)
        self.assertEqual((got[-1]["hood"], got[-1]["kind"], got[-1]["stamp"]), ("1~N001", "save", before + 1))
        self.assertEqual(notices.stamps()["save"], before + 1)
        with self.assertRaises(ValueError):
            notices.notify("weather")

    def test_a_listening_object_isnt_kept_alive(self):
        class Cache:
            def __init__(self):
                self.told = 0

            def on(self, info):
                self.told += 1
        c = Cache()
        notices.listen(notices.MADE, c.on, "test cache")
        notices.notify(notices.MADE)
        self.assertEqual(c.told, 1)
        del c
        import gc
        gc.collect()
        self.assertNotIn("test cache", notices.listeners(notices.MADE))

class SharedReading(TempCase):
    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.game, "Downloads")
        for name in ("b.package", os.path.join("Hair", "z.package"), os.path.join("hair2", "a.txt"),
                     os.path.join("Hair", "Deep", "c.package"), "A.package"):
            os.makedirs(os.path.dirname(os.path.join(self.dl, name)), exist_ok=True)
            with open(os.path.join(self.dl, name), "wb") as f:
                f.write(b"x" * (len(name) + 1))
        ccfolder.forget()

    def test_walk_plays_back_exactly_what_os_walk_gave(self):
        got = ccfolder.reading(self.dl)
        self.assertEqual(list(got.walk()), [(d, n, f) for d, n, f in os.walk(self.dl)])
        for key in (str, str.lower):
            mine = []
            for dp, dirs, files in got.walk(dir_key=key):
                mine.append((dp, list(dirs), files))
            theirs = []
            for dp, dirs, files in os.walk(self.dl):
                dirs.sort(key=key)
                theirs.append((dp, list(dirs), files))
            self.assertEqual(mine, theirs)
        self.assertEqual(got.stat(os.path.join(self.dl, "b.package")).st_size, os.stat(os.path.join(self.dl, "b.package")).st_size)
        with self.assertRaises(OSError):
            got.stat(os.path.join(self.dl, "gone.package"))

    def test_the_3d_index_lists_paths_as_its_folder_is_spelled(self):
        """(phase 4.2 speed check) A reading made by the Downloads check with the folder spelled one way mustn't
        change the 3D index's file list when it asks with another spelling (Windows ignores letter case), or the
        kept index looks out of date and is read again on the next start."""
        other = self.dl.upper() if self.dl.upper() != self.dl else self.dl.lower()
        mine = face3d.Install._cc_packages(self.dl, ccfolder.reading(self.dl, fresh=True))
        sig = face3d.Install._sig(mine)
        got = ccfolder.reading(other, fresh=True)   # (the shared reading, spelled the other way)
        cc = face3d.Install._cc_packages(self.dl, got)
        self.assertEqual(cc, mine)
        self.assertEqual(face3d.Install._sig(cc, got), sig)

    def test_folders_that_couldnt_be_opened_are_told_in_the_same_place(self):
        failed = []
        with mock.patch.object(os, "walk", lambda top, onerror=None, **k: (onerror(PermissionError(13, "denied", os.path.join(top, "locked"))), iter(()))[1]):
            got = ccfolder.reading(self.dl, fresh=True)
        list(got.walk(onerror=lambda e: failed.append(e.filename)))
        self.assertEqual(failed, [os.path.join(self.dl, "locked")])

    def test_an_unwatched_folder_is_read_again_each_time_unless_the_reader_allows_older(self):
        n = ccfolder._reads[0]
        a = ccfolder.reading(self.dl)
        b = ccfolder.reading(self.dl)
        self.assertIsNot(a, b, "nothing reads an older folder than it did before")
        c = ccfolder.reading(self.dl, max_age=120)
        self.assertIs(b, c, "a reader may allow an older one")
        self.assertEqual(ccfolder._reads[0], n + 2)

    def test_a_watched_folder_is_shared_until_it_changes(self):
        with mock.patch.object(notices, "watched", return_value=True):
            a = ccfolder.reading(self.dl)
            self.assertIs(ccfolder.reading(self.dl), a)
            self.assertIs(ccfolder.reading(self.dl, fresh=False), a)
            notices.notify(notices.DOWNLOADS, folder=os.path.join(self.dl, "Hair"))   # (inside it: covers it)
            b = ccfolder.reading(self.dl)
            self.assertIsNot(b, a)
            notices.notify(notices.DOWNLOADS, folder=os.path.join(self.tmp, "elsewhere"))
            self.assertIsNot(ccfolder.reading(self.dl), b, "any notice since it was read: read again (the stamp moved)")
            self.assertIsNot(ccfolder.reading(self.dl, fresh=True), b)

    def test_every_reader_sees_the_same_files_as_before(self):
        """ccscan, modchanges, stability, the 3D index and Studio's clash check, each against its own old walk."""
        old_files = sorted((os.path.join(dp, f) for dp, dn, fn in os.walk(self.dl) for f in fn),
                           key=lambda p: ccscan.loadorder.key(os.path.relpath(p, self.dl)))
        self.assertEqual(ccscan._files(self.dl), old_files)
        old_cc = [p for p in old_files if p.lower().endswith(".package")]
        self.assertEqual(face3d.Install._cc_packages(self.dl), old_cc)
        found = []
        for dp, dirs, files in os.walk(self.dl):
            dirs.sort(key=str.lower)
            found.extend(os.path.relpath(os.path.join(dp, f), self.dl) for f in files)
        self.assertEqual([r[0] for r in modchanges.snapshot(self.dl)], sorted(found, key=loadorder.key))   # (as the game reads them)
        got = stability.added_before(self.dl, time.time() + 60)
        self.assertEqual(got["count"], 5)

    def test_the_watch_on_a_real_folder(self):
        """Windows' own watch: a file added inside gives a Downloads notice for the folder, with no reading."""
        if os.name != "nt":
            self.skipTest("Windows only")
        told = []
        notices.listen(notices.DOWNLOADS, lambda i: told.append(i), "test watch")
        w = notices.DownloadsWatch()
        self.addCleanup(w.stop)
        with mock.patch.object(notices, "QUIET", 0.2):
            w.watch([self.dl])
            self.assertTrue(w.watched(self.dl))
            self.assertTrue(w.watched(os.path.join(self.dl, "Hair")), "and everything inside it")
            told.clear()
            with open(os.path.join(self.dl, "Hair", "new.package"), "wb") as f:
                f.write(b"new")
            wait_for(lambda: any(i.get("why") == "changed" and notices.same_folder(i.get("folder"), self.dl) for i in told),
                     "a changed notice for the Downloads folder")
            at = next(i["at"] for i in told if i.get("why") == "changed")
            self.assertLess(at, time.time() - 0.19, "(2234) it says when it changed, not when this was told")
            told.clear()
            os.utime(os.path.join(self.dl, "Hair"), (1e9, 1e9))
            time.sleep(0.8)
            self.assertEqual(told, [], "(2260) a folder's own date isn't a change")
        w.stop()
        self.assertFalse(w.watched(self.dl))

    def test_the_game_folder_can_be_moved_while_its_watched(self):
        """613: the watch on Downloads kept Windows from renaming the game folder. Its other files don't count as Downloads' changes."""
        if os.name != "nt":
            self.skipTest("Windows only")
        told = []
        notices.listen(notices.DOWNLOADS, lambda i: told.append(i["why"]), "test move")
        w, game, inside = notices.DownloadsWatch(), os.path.dirname(self.dl), os.path.join(self.dl, "Hair", "new.package")
        self.addCleanup(w.stop)
        with mock.patch.object(notices, "QUIET", 0.1):
            w.watch([self.dl])
            told.clear()
            for n in range(3):
                with open(os.path.join(game, "save.package"), "wb") as f:
                    f.write(b"x" * n)
            time.sleep(0.6)
            self.assertEqual(told, [], "a save isn't a change in Downloads")
            os.rename(game, game + " away")
            wait_for(lambda: "changed" in told, "a notice that it went")
            os.rename(game + " away", game)
            time.sleep(0.4)
            told.clear()
            with open(inside, "wb") as f:
                f.write(b"new")
            wait_for(lambda: "changed" in told, "still watched when it's back")


class Changes(TempCase):
    """Each change gives its notice, and each listener reacts."""

    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.game, "Downloads")
        package(os.path.join(self.dl, "a.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("a"), False)])
        self.told = {k: [] for k in notices.KINDS}
        for k in notices.KINDS:
            notices.listen(k, lambda i, k=k: self.told[k].append(i), "test " + k)

    def test_game_folder(self):
        other = os.path.join(self.tmp, "other")
        os.makedirs(os.path.join(other, "Neighborhoods"))
        self.store.add_instance(other, "manual")
        self.assertEqual(self.told["game_folder"][-1]["why"], "added")
        n = len(self.told["game_folder"])
        self.store.add_instance(other, "manual")   # (already there: nothing changed)
        self.store.update_instance(self.inst, label="Renamed")
        self.assertEqual(len(self.told["game_folder"]), n, "a new name changes nothing anything reads")
        self.store.update_instance(self.inst, enabled=0)
        self.assertEqual(self.told["game_folder"][-1]["why"], "changed")

    def test_downloads_after_a_custom_content_change_and_its_undo(self):
        ch = modchanges.Changes(self.data)
        ch.put_aside(self.inst, self.dl, ["a.package"], "test")
        self.assertEqual((self.told["downloads"][-1]["why"], self.told["downloads"][-1]["folder"]), ("put_aside", self.dl))
        ch.undo(self.inst)
        self.assertEqual(self.told["downloads"][-1]["why"], "undo")

    def test_made_item_added_or_undone(self):
        from studio import dbpf_write
        made = dbpf_write.MadeFolder(self.dl, self.data, lambda: False)
        made._write_manifest({"made": []}, "test")
        self.assertTrue(self.told["made"][-1]["record"].endswith("manifest.json"))
        self.assertTrue(notices.same_folder(self.told["downloads"][-1]["folder"], os.path.join(self.dl, dbpf_write.FOLDER)))

    def test_extender_change_is_a_game_folder_change(self):
        import modinstall
        inst = modinstall.Installer(self.data, game_open=lambda: False)
        n = len(self.told["game_folder"])
        with self.assertRaises(Exception):
            inst.apply("no such plan")
        self.assertEqual(len(self.told["game_folder"]), n + 1)
        self.assertEqual(self.told["game_folder"][-1]["why"], "extender apply")

    def test_live_link_session_starts_and_ends(self):
        app = types.SimpleNamespace()
        view = {"hood": self.home, "household": {"id": 3}, "lot": 7, "lot_since": 100}
        server.App._live_session(app, None)
        self.assertEqual(self.told["live"], [])
        server.App._live_session(app, view)
        self.assertEqual(self.told["live"][-1]["event"], "started")
        server.App._live_session(app, dict(view))
        self.assertEqual(len(self.told["live"]), 1, "the same visit read again is no change")
        server.App._live_session(app, dict(view, lot=8, lot_since=200))
        self.assertEqual([i["event"] for i in self.told["live"][1:]], ["ended", "started"])
        server.App._live_session(app, None)
        self.assertEqual((self.told["live"][-1]["event"], self.told["live"][-1]["lot"]), ("ended", 8))

    def test_a_finished_visit_is_kept_at_once(self):
        app = types.SimpleNamespace(store=self.store, last_visit={self.home: {"household": 3, "until": 5}}, _visits_saved=time.time())
        server.App._live_changed(app, {"event": "started"})
        self.assertIsNone(self.store.setting("last_visits"))
        server.App._live_changed(app, {"event": "ended"})
        self.assertEqual(self.store.setting("last_visits"), {self.home: {"household": 3, "until": 5}})

    def test_game_folder_notice_clears_the_game_caches(self):
        app = types.SimpleNamespace(packs_cache=(1.0, ["x"]), parts=types.SimpleNamespace(_checked=99.0))
        server.App._game_folder_changed(app, {})
        self.assertEqual((app.packs_cache, app.parts._checked), ((0.0, None), 0.0))

    def test_route_gives_the_stamps(self):
        import http.client
        import json
        httpd = self.start_server()
        notices.notify(notices.SAVE, hood=self.home)
        c = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
        c.request("GET", "/api/changes")
        got = json.loads(c.getresponse().read())["changes"]
        c.close()
        self.assertEqual(set(got), set(notices.KINDS))
        self.assertEqual(got["save"], notices.stamp(notices.SAVE))


class SaveKinds(TempCase):
    """Which reads count as a save made in play (R7: starting the game rewrites every hood)."""

    def test_one_hood_saved_in_play(self):
        self.assertEqual(server.played_saves({"1~N001": 200.0, "1~N002": 50.0}, {"1~N001": 100.0, "1~N002": 50.0}),
                         {"1~N001"})

    def test_every_hood_rewritten_together_is_not_a_play_save(self):
        mains = {"1~N001": 200.0, "1~N002": 200.2, "1~G001": 201.0}
        self.assertEqual(server.played_saves(mains, {k: 100.0 for k in mains}), set())

    def test_quitting_or_leaving_a_lot_is_not_a_play_save(self):
        """(17 Dec sitting, R7 watch) Quitting rewrote Belladonna Cove's main package with NeighborhoodManager.package
        in the same 0.2 s; with only that neighbourhood watched it counted as a save made in play."""
        seen = {"1~E001": 100.0}
        self.assertEqual(server.played_saves({"1~E001": 200.0}, seen, {"1~E001": 200.1}), set())
        self.assertEqual(server.played_saves({"1~E001": 200.0}, seen, {"1~E001": 150.0}), {"1~E001"})   # a lot save
        self.assertEqual(server.played_saves({"1~E001": 200.0}, seen, {"1~E001": None}), {"1~E001"})
        hood = os.path.join(self.tmp, "Neighborhoods", "E001")
        os.makedirs(hood)
        self.assertIsNone(server.manager_time(hood))
        with open(os.path.join(self.tmp, "Neighborhoods", "NeighborhoodManager.package"), "wb") as f:
            f.write(b"DBPF")
        self.assertIsNotNone(server.manager_time(hood + os.sep))

    def test_first_read_and_missing_main_package_are_not_play_saves(self):
        self.assertEqual(server.played_saves({"1~N001": 200.0, "1~N002": None}, {"1~N002": 100.0}), set())

    def test_main_package_time_ignores_temp_files(self):
        hood = os.path.join(self.tmp, "N001")
        os.makedirs(hood)
        self.assertIsNone(server.main_package_time(hood))   # mid-swap: not there for a moment
        for name in ("TempDBSegmentPackedFile_9.tmp", "RZ_3.tmp", "N001_Neighborhood.package"):
            open(os.path.join(hood, name), "wb").close()
        os.utime(os.path.join(hood, "N001_Neighborhood.package"), (1000, 1000))
        self.assertEqual(server.main_package_time(hood), 1000)
        self.assertEqual(server.hood_stamp(hood), 1000)   # the game's temp files don't count as a save


class IndexListens(unittest.TestCase):
    """The 3D index looks at Downloads again on a notice instead of every 2 minutes; what's made from it follows."""

    def test_index_checked_again_only_after_a_notice_when_watched(self):
        inst = face3d.Install(os.path.join(os.path.dirname(__file__)), lambda: False)
        inst.cache = os.path.join(os.path.dirname(__file__), "no-such-index.json")
        inst.idx = {"sig": "x"}
        inst.downloads = None
        inst._seen = inst._stamps()
        inst._checked = time.time() - 600   # long past the 2 minutes
        with mock.patch.object(face3d.Install, "_packages", side_effect=AssertionError("read")) as pk:
            with mock.patch.object(face3d.Install, "_kept_folder", return_value=None):
                with self.assertRaises(AssertionError):
                    inst.ready()   # (no Downloads folder: game files every 2 minutes as before)
            inst._seen = inst._stamps()
            inst._checked = time.time()
            self.assertIs(inst.ready(), inst.idx)
            notices.notify(notices.GAME_FOLDER, why="test")
            with self.assertRaises(AssertionError):
                inst.ready()
            self.assertTrue(pk.called)

    def test_watched_downloads_kept_until_a_notice(self):
        inst = face3d.Install(os.path.dirname(__file__), lambda: False)
        folder = os.path.normcase(os.path.abspath(os.path.dirname(__file__)))
        inst.idx, inst.downloads = {"sig": "x"}, folder
        inst._seen, inst._checked = inst._stamps(), time.time() - 300
        with mock.patch.object(face3d.Install, "_packages", side_effect=AssertionError("read")), \
                mock.patch.object(notices, "watched", return_value=True):
            self.assertIs(inst.ready(folder), inst.idx, "watched: no look at the folder after 2 minutes")
            notices.notify(notices.DOWNLOADS, folder=folder)
            with self.assertRaises(AssertionError):
                inst.ready(folder)
            inst._seen, inst._checked = inst._stamps(), time.time() - notices.BACKSTOP - 1
            with self.assertRaises(AssertionError):
                inst.ready(folder)   # (a notice that came late: looked at again after 10 minutes)

    def test_lists_made_from_the_index_follow_a_new_one(self):
        p = face3d.Planner.__new__(face3d.Planner)
        p.install = types.SimpleNamespace(on_new_index=[])
        p._made_from, p._hair_names = None, {"a": 1}
        p._index_changed({"one": 1})
        first = p._made_from
        p._hdb, p._hair_tex, p._photo_hdb = {"x": 1}, {"y": 1}, {"z": 1}
        p._index_changed(first)
        self.assertEqual((p._hdb, p._hair_names), ({"x": 1}, {"a": 1}), "the same index keeps them")
        p._index_changed({"two": 2})
        self.assertIsNone(p._hair_names)
        for name in ("_hdb", "_hair_tex", "_photo_hdb"):
            self.assertNotIn(name, p.__dict__)

    def test_meshes_follow_a_new_index(self):
        """A custom mesh added after it was looked for, or changed under the same name, is drawn as it now is
        without a restart; meshes the new index still finds in the same place are kept."""
        p = face3d.Planner.__new__(face3d.Planner)
        p.install = types.SimpleNamespace(on_new_index=[])
        p._made_from, p._hair_names = None, None
        first = {"gmdc": {"head_tslocator_gmdc": [0, 1], "bob_tslocator_gmdc": [5, 2]}}
        p._index_changed(first)
        head, bob = object(), object()
        p.model = types.SimpleNamespace(meshes={"head": head, "Bob": bob, "newhair": None, "nothere": None})
        p._unfilled_model = types.SimpleNamespace(meshes={"head": head, "newhair": None})
        p._index_changed(first)
        self.assertEqual(len(p.model.meshes), 4, "the same index keeps them all")
        p._index_changed({"gmdc": {"head_tslocator_gmdc": [0, 1], "bob_tslocator_gmdc": [6, 2],
                                   "newhair_tslocator_gmdc": [6, 3]}})
        self.assertEqual(p.model.meshes, {"head": head}, "not found before, or moved: read again")
        self.assertEqual(p._unfilled_model.meshes, {"head": head})

    def test_a_new_planner_listens_to_its_index(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = face3d.Planner(d)
            self.assertIn(p._index_changed, p.install.on_new_index)
            p.install.idx = {"new": 1}
            p.install._tell_new()
            self.assertIs(p._made_from, p.install.idx)


if __name__ == "__main__":
    unittest.main()
