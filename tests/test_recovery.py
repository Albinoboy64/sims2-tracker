"""v6.15: backups and restores that survive crashes, power cuts and odd file times."""
import os
import shutil
import time
import unittest
import zipfile

from helpers import TempCase, make_hood, read_marker, wait_for

import safefile

import hoodversions
import savebackup
import server


class CrashRecoveryTests(TempCase):
    def manager(self):
        return super().manager(server.Watcher(self.store, self.data, []))

    def test_a_restore_cut_short_puts_the_neighborhood_back(self):
        m = self.manager()
        folder = make_hood(self.hoods_dir, self.CODE, "mine")
        work = os.path.join(self.data, hoodversions.ROOT_NAME, "_restoring-x")
        os.makedirs(os.path.join(work, "_replaced"))
        shutil.move(folder, os.path.join(work, "_replaced", self.CODE))   # the crash happened here
        m.journal(add={"kind": "restore", "path": folder, "work": work})
        self.assertTrue(m.needs_recovery())
        m.recover()
        self.assertEqual(read_marker(folder, self.CODE), "mine")
        self.assertFalse(os.path.exists(work))
        self.assertFalse(m.needs_recovery())

    def test_a_finished_restore_only_tidies_up(self):
        """Since Part 9 a restore notes when the backup is in place ("swapped"); only then does recovery tidy what
        it replaced (one without the note keeps both: test_versions.CutShortThenChangedTests)."""
        m = self.manager()
        folder = make_hood(self.hoods_dir, self.CODE, "restored")
        work = os.path.join(self.data, hoodversions.ROOT_NAME, "_restoring-y")
        make_hood(os.path.join(work, "_replaced"), self.CODE, "old")
        m.journal(add={"kind": "restore", "path": folder, "work": work, "swapped": True,
                       "fp": hoodversions.fingerprint(folder), "at": time.time()})
        m.recover()
        self.assertEqual(read_marker(folder, self.CODE), "restored")
        self.assertFalse(os.path.exists(work))
        self.assertEqual(m.journal(), [])

    def test_a_move_to_another_drive_cut_short_is_undone(self):
        m = self.manager()
        folder = make_hood(self.hoods_dir, self.CODE, "mine")
        aside = folder + ".moving"
        os.rename(folder, aside)
        dst = os.path.join(self.data, "elsewhere", self.CODE)
        os.makedirs(dst + safefile.TEMP)   # a half copy
        m.journal(add={"kind": "move", "src": folder, "aside": aside, "dst": dst})
        m.recover()
        self.assertEqual(read_marker(folder, self.CODE), "mine")
        self.assertFalse(os.path.exists(dst + safefile.TEMP))

    def test_restore_still_works_and_leaves_nothing_behind(self):
        m = self.manager()
        folder = make_hood(self.hoods_dir, self.CODE, "v1")
        name = savebackup.make_backup(folder, self.data, self.home, "Test")
        with open(os.path.join(folder, f"{self.CODE}_Neighborhood.package"), "w") as f:
            f.write("pretend neighborhood v2")
        m.restore(self.home, name)
        self.assertEqual(read_marker(folder, self.CODE), "v1")
        root = os.path.join(self.data, hoodversions.ROOT_NAME)
        self.assertEqual([d for d in os.listdir(root) if d.startswith("_restoring")] if os.path.isdir(root) else [], [])
        self.assertFalse(m.needs_recovery())


class BackupOrderTests(TempCase):
    def test_a_copied_in_zip_with_a_newer_file_time_never_pushes_out_the_new_backup(self):
        folder = make_hood(self.hoods_dir, self.CODE)
        dest = savebackup.folder_for(self.data, self.home)
        os.makedirs(dest)
        old = os.path.join(dest, "Test 2020-01-01 10.00.zip")
        with zipfile.ZipFile(old, "w") as z:
            z.writestr(f"{self.CODE}/{self.CODE}_Neighborhood.package", "old")
        future = time.time() + 86400
        os.utime(old, (future, future))
        made = savebackup.make_backup(folder, self.data, self.home, "Test", keep=1)
        self.assertEqual([b["name"] for b in savebackup.list_backups(self.data, self.home)], [made])

    def test_a_check_that_cant_run_keeps_the_older_backup(self):
        folder = make_hood(self.hoods_dir, self.CODE)
        first = savebackup.make_backup(folder, self.data, self.home, "Test", keep=1)
        time.sleep(0.01)

        def broken(_):
            raise RuntimeError("can't compare")
        savebackup.make_backup(folder, self.data, self.home, "Test", keep=1, check=broken)
        names = [b["name"] for b in savebackup.list_backups(self.data, self.home)]
        self.assertEqual(len(names), 2)
        self.assertTrue(any(savebackup.is_kept(n) for n in names), names)
        self.assertNotIn(first, names)   # renamed "(kept)", not cleared

    def test_only_the_newest_three_kept_backups_stay(self):
        folder = make_hood(self.hoods_dir, self.CODE)
        dest = savebackup.folder_for(self.data, self.home)
        os.makedirs(dest)
        for day in range(1, 6):
            with zipfile.ZipFile(os.path.join(dest, f"Test 2026-01-0{day} 10.00 (kept).zip"), "w") as z:
                z.writestr("x", "y")
        savebackup.make_backup(folder, self.data, self.home, "Test", keep=1)
        kept = sorted(b["name"] for b in savebackup.list_backups(self.data, self.home) if savebackup.is_kept(b["name"]))
        self.assertEqual(kept, [f"Test 2026-01-0{d} 10.00 (kept).zip" for d in (3, 4, 5)])


class QuitTests(TempCase):
    def test_the_weekly_compaction_runs_on_its_own_and_holds_off_closing(self):
        """Audit SV4: compacting held up finding saves; quitting halfway through it only meant doing it again."""
        import threading
        w = server.Watcher(self.store, self.data, [])
        w.versions = self.manager(w)
        inside, done = threading.Event(), threading.Event()

        def slow_compact():
            inside.set()
            done.wait(5)
            return True
        self.store.compact = slow_compact
        w.started = 0
        real = server.running_game
        server.running_game = lambda: None   # the game closed, even if it's open on this PC (it waits for the game)
        self.addCleanup(setattr, server, "running_game", real)
        w._hk_game(10 * 86400)   # returns while the compaction is still running
        self.assertTrue(inside.wait(5))
        self.assertEqual(server.busy_with(w), "tidying the tracker's data")
        done.set()
        wait_for(lambda: not w.compacting, "the compaction")
        self.assertIsNone(server.busy_with(w))

    def test_closing_waits_for_a_backup(self):
        w = server.Watcher(self.store, self.data, [])
        w.versions = self.manager(w)
        self.assertIsNone(server.busy_with(w))
        w.backing_up = self.home
        self.assertEqual(server.busy_with(w), "a backup")
        w.backing_up = None
        w.versions.job = {"running": True}
        self.assertEqual(server.busy_with(w), "a version change")
        w.versions.job = {"running": False}
        w.versions.recovering = True   # finishing a change a crash cut short (audit Part 9)
        self.assertEqual(server.busy_with(w), "a version change")

    def test_closing_waits_for_custom_content_and_extender_changes(self):
        """v6.78: quitting mid-write could cut short a custom content move or a TS2 Extender install."""
        w = server.Watcher(self.store, self.data, [])
        w.versions = self.manager(w)
        w.app = server.App(self.store, w)
        self.assertIsNone(server.busy_with(w))
        with w.app.changes.lock:
            self.assertEqual(server.busy_with(w), "a custom content change")
        with w.app.mods_lock:
            self.assertEqual(server.busy_with(w), "a TS2 Extender change")
        w.app.backup_jobs[1] = {"state": "running"}
        self.assertEqual(server.busy_with(w), "a copy of your mod list")

    def test_work_that_only_reads_is_waited_for_when_asked(self):
        """Audit M2: a custom content check, the map reading backups, the 3D index and the data copy count too."""
        w = server.Watcher(self.store, self.data, [])
        w.versions = self.manager(w)
        w.app = server.App(self.store, w)
        self.assertIsNone(server.busy_with(w, reads=True))
        w.copying_data = True
        self.assertIsNone(server.busy_with(w), "only reads: never blocks an update")
        self.assertEqual(server.busy_with(w, reads=True), "the daily copy of the tracker's data")
        w.copying_data = False
        w.app.ccjobs["1"] = {"state": "running"}
        self.assertEqual(server.busy_with(w, reads=True), "a custom content check")
        w.app.ccjobs["1"] = {"state": "done"}
        w.app.map_jobs["h"] = [0, 3]
        self.assertEqual(server.busy_with(w, reads=True), "the map reading backups")

    def test_asking_to_close_again_starts_no_second_wait(self):
        """Audit M2: the idle check asked every 2 s and each ask started another waiting thread."""
        w = server.Watcher(self.store, self.data, [])
        w.versions = self.manager(w)
        app = w.app = server.App(self.store, w)
        app.watcher = w
        w.backing_up = self.home   # keeps the first wait going
        stops = []
        class Srv:
            def shutdown(self):
                stops.append(1)
        app.server = Srv()
        import threading
        before = sum(1 for t in threading.enumerate() if t.name == "quit")
        for _ in range(5):
            server.request_quit(app)
        self.assertEqual(sum(1 for t in threading.enumerate() if t.name == "quit") - before, 1)
        w.backing_up = None
        wait_for(lambda: stops, "the tracker to close")
        self.assertEqual(stops, [1])


    def quit_setup(self):
        w = server.Watcher(self.store, self.data, [])
        w.versions = self.manager(w)
        app = w.app = server.App(self.store, w)
        app.watcher = w
        stops = []

        class Srv:
            def shutdown(self):
                stops.append(1)
        app.server = Srv()
        return w, app, stops

    def test_opening_the_window_again_calls_off_closing(self):
        """Audit SV2: closed during a backup, then opened again before it finished: the new window mustn't go dead."""
        import time
        w, app, stops = self.quit_setup()
        w.backing_up = self.home
        server.request_quit(app)
        time.sleep(1.6)
        w.last_contact = time.time()   # the new window asks for something
        w.backing_up = None
        wait_for(lambda: not app.quitting, "closing to be called off")
        time.sleep(0.5)   # and it stays open
        self.assertEqual((stops, app.quitting), ([], False))

    def test_closing_for_an_update_isnt_called_off(self):
        import time
        w, app, stops = self.quit_setup()
        w.backing_up = self.home
        server.request_quit(app, must=True)
        time.sleep(1.6)
        w.last_contact = time.time()
        w.backing_up = None
        wait_for(lambda: stops, "the tracker to close")
        self.assertEqual(stops, [1])


class PortraitTests(TempCase):
    def test_current_portrait_comes_from_the_life_stages(self):
        from helpers import sim
        fams = [{"id": 1, "name": "Contrary", "lot": 11, "funds": 100, "household": True, "members": ["00000abc"],
                 "lot_saved": None, "area": ""}]
        faces = {"00000abc": {"current": b"\xff\xd8\xffteen", "stages": {"Child": b"\xff\xd8\xffchild", "Teen": b"\xff\xd8\xffteen"}}}
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "T", "families": fams, "sims": [sim()], "rels": [], "faces": faces})
        self.assertEqual(self.store.face(self.home, "00000abc"), b"\xff\xd8\xffteen")
        self.assertEqual(self.store.conn.execute("SELECT COUNT(*) FROM faces").fetchone()[0], 0, "no second copy is stored")
        self.assertEqual(self.store.face_ids(self.home), ["00000abc"])
        self.store.compact()

    def test_a_sim_with_no_portrait_for_their_age_shows_their_latest_one(self):
        """7.24 to 7.33: a second STAGE_ORDER (a tuple) made this fallback fail, so such a Sim's portrait never showed."""
        from helpers import sim
        fams = [{"id": 1, "name": "Contrary", "lot": 11, "funds": 100, "household": True, "members": ["00000abc"],
                 "lot_saved": None, "area": ""}]
        faces = {"00000abc": {"stages": {"Child": b"\xff\xd8\xffchild", "Teen": b"\xff\xd8\xffteen"}}}
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "T", "families": fams,
                           "sims": [dict(sim(), age="Elder")], "rels": [], "faces": faces})
        self.assertEqual(self.store.face(self.home, "00000abc"), b"\xff\xd8\xffteen")


if __name__ == "__main__":
    unittest.main()
