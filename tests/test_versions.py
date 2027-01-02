"""Neighborhood versions: new versions, swapping, restoring, Fresh Maxis Start and deleting.
All on fake neighborhood folders in a temporary game folder."""
import os
import shutil
import time
import unittest

from helpers import TempCase, make_hood, read_marker, wait_for

import hoodversions
import savebackup


class VersionBase(TempCase):
    """A game folder with one neighbourhood and its Manager; no tests of its own (audit Part 9: the crash tests
    inherited every VersionTests test, so 17 ran twice)."""
    def setUp(self):
        super().setUp()
        self.live = make_hood(self.hoods_dir, self.CODE, "original")
        self.originals = {}   # the game's own neighborhoods, as the Manager finds them
        self.vm = self.manager(originals=None)
        self.vm._find_originals = lambda installs=None: self.originals
        self.add_family(self.home, 1, "Goth", [101])

    def stored(self):
        return [v for v in self.store.versions(self.home) if v["state"] == "stored"]

    def families(self, key):
        with self.store.lock:
            return [r[0] for r in self.store.conn.execute("SELECT name FROM families WHERE hood=?", (key,))]

    def backup_live(self):
        name = savebackup.make_backup(self.live, self.data, self.home, "Pleasantview", keep=10)
        return name

    def game_original(self):
        """The game's own untouched copy, as in its install folder."""
        install = os.path.join(self.tmp, "install")
        self.originals[self.CODE] = make_hood(install, self.CODE, "maxis")


class VersionTests(VersionBase):

    def test_new_version_leaves_the_game_alone(self):
        self.vm.copy_live(self.home, "Copy A")
        [v] = self.stored()
        self.assertEqual(v["name"], "Copy A")
        self.assertEqual(read_marker(self.live, self.CODE), "original")
        copy = self.vm.stored_path(v)
        self.assertEqual(read_marker(copy, self.CODE), "original")
        self.assertTrue(os.path.isfile(os.path.join(self.vm.shelf(v["id"]), "version.json")))
        self.assertEqual(self.families(hoodversions.shelf_key(v["id"])), ["Goth"], "its tracker data is copied too")
        self.assertEqual(self.families(self.home), ["Goth"])

    def test_swap_stores_the_one_in_the_game_first(self):
        self.vm.copy_live(self.home, "Copy A")
        [a] = self.stored()
        make_hood(self.vm.stored_path(a).rsplit(os.sep, 1)[0], self.CODE, "copyA")   # make the copy different
        bk = self.backup_live()
        self.vm.switch(a["id"], store_as="Main")
        self.assertEqual(read_marker(self.live, self.CODE), "copyA")
        [main] = self.stored()
        self.assertEqual(main["name"], "Main")
        self.assertEqual(read_marker(self.vm.stored_path(main), self.CODE), "original")
        main_key = hoodversions.shelf_key(main["id"])
        self.assertEqual([b["name"] for b in savebackup.list_backups(self.data, main_key)], [bk], "backups follow their version")
        self.assertEqual(savebackup.list_backups(self.data, self.home), [])
        self.assertEqual(self.families(main_key), ["Goth"], "notes and history follow their version")
        # and back again
        self.vm.switch(main["id"])
        self.assertEqual(read_marker(self.live, self.CODE), "original")

    def test_restore_makes_a_safety_backup_first(self):
        bk = self.backup_live()
        make_hood(self.hoods_dir, self.CODE, "played-on")
        self.vm.restore(self.home, bk)
        self.assertEqual(read_marker(self.live, self.CODE), "original")
        names = [b["name"] for b in savebackup.list_backups(self.data, self.home)]
        self.assertTrue(any("(before restoring)" in n for n in names), names)
        self.assertFalse(os.path.exists(os.path.join(self.data, hoodversions.ROOT_NAME, "_restoring")))

    def test_new_version_from_a_backup(self):
        bk = self.backup_live()
        make_hood(self.hoods_dir, self.CODE, "played-on")
        self.vm.from_backup(self.home, bk, "From backup")
        [v] = self.stored()
        self.assertEqual(read_marker(self.vm.stored_path(v), self.CODE), "original")
        self.assertEqual(read_marker(self.live, self.CODE), "played-on", "the game isn't changed")

    def test_fresh_maxis_start(self):
        self.game_original()
        self.vm.maxis(self.home, store_as="My Pleasantview")
        self.assertEqual(read_marker(self.live, self.CODE), "maxis", "a brand-new copy is in the game")
        [v] = self.stored()
        self.assertEqual(v["name"], "My Pleasantview")
        self.assertEqual(read_marker(self.vm.stored_path(v), self.CODE), "original")
        self.assertEqual(self.families(self.home), [], "the fresh copy starts with no tracker history")
        self.assertEqual(self.families(hoodversions.shelf_key(v["id"])), ["Goth"])

    def test_fresh_maxis_start_when_only_stored(self):
        self.game_original()
        self.vm.copy_live(self.home, "Copy A")
        import shutil
        shutil.rmtree(self.live)
        os.makedirs(self.live)            # an empty leftover folder, as when removed by hand
        self.vm.maxis(self.home)
        self.assertEqual(read_marker(self.live, self.CODE), "maxis")
        self.assertEqual(len(self.stored()), 1)

    def test_a_folder_link_inside_is_not_followed(self):
        """Readiness review: copytree followed junctions, so one inside a neighbourhood copied whatever it led to, or
        went round for ever when it led back into the neighbourhood."""
        import _winapi
        src, outside = os.path.join(self.tmp, "src"), os.path.join(self.tmp, "outside")
        os.makedirs(os.path.join(src, "Lots"))
        os.makedirs(outside)
        for p in (os.path.join(src, "Lots", "a.package"), os.path.join(outside, "big.bin")):
            with open(p, "wb") as f:
                f.write(b"x" * 100)
        _winapi.CreateJunction(outside, os.path.join(src, "out"))
        _winapi.CreateJunction(src, os.path.join(src, "Lots", "loop"))
        self.assertEqual(hoodversions.folder_size(src), (100, 1))
        dst = os.path.join(self.tmp, "copy")
        hoodversions.copy_tree(src, dst)
        self.assertEqual(sorted(os.listdir(dst)), ["Lots"])
        self.assertEqual(os.listdir(os.path.join(dst, "Lots")), ["a.package"])

    def test_failed_fresh_copy_puts_yours_back(self):
        self.game_original()
        real = hoodversions.copy_tree

        def broken(src, dst, progress=None):
            raise ValueError("The copy didn't check out")
        hoodversions.copy_tree = broken
        try:
            with self.assertRaises(ValueError):
                self.vm.maxis(self.home, store_as="Mine")
        finally:
            hoodversions.copy_tree = real
        self.assertEqual(read_marker(self.live, self.CODE), "original", "your version is back in the game")
        self.assertEqual(self.stored(), [])
        self.assertEqual(self.families(self.home), ["Goth"])

    def test_a_half_copy_into_the_game_is_cleared_at_the_next_start(self):
        """Audit VB5: a crash while copying a brand-new neighbourhood into the game left its half-copy there."""
        self.game_original()
        real = hoodversions.copy_tree
        target = os.path.join(self.hoods_dir, self.CODE)

        def cut_short(src, dst, progress=None):
            os.makedirs(dst + hoodversions.safefile.TEMP)
            raise KeyboardInterrupt   # the power going off, as near as a test gets
        hoodversions.copy_tree = cut_short
        try:
            with self.assertRaises(KeyboardInterrupt):
                self.vm.maxis(self.home, store_as="Mine")
        finally:
            hoodversions.copy_tree = real
        half = target + hoodversions.safefile.TEMP
        self.assertTrue(os.path.isdir(half))
        self.assertTrue(any(i.get("kind") == "copy-in" for i in self.vm.journal()))
        self.vm.recover()
        self.assertFalse(os.path.exists(half))
        self.assertFalse(any(i.get("kind") == "copy-in" for i in self.vm.journal()))

    def test_a_failed_backup_folder_move_puts_the_data_back_too(self):
        """v6.48: the neighborhood went back to the game but its notes and history stayed under the stored key."""
        self.game_original()
        real = self.vm._move_backups

        def locked(old, new):
            raise OSError("a file in the backups folder is open")
        self.vm._move_backups = locked
        try:
            with self.assertRaises(OSError):
                self.vm.maxis(self.home, store_as="Mine")
        finally:
            self.vm._move_backups = real
        self.assertEqual(read_marker(self.live, self.CODE), "original", "your version is back in the game")
        self.assertEqual(self.families(self.home), ["Goth"], "and so is its history")

    def test_life_stories_follow_the_neighborhood(self):
        """v6.48: the "life stories told" flag moves with a stored version, so a fresh copy in the same slot gets its own."""
        self.store.set_setting(f"hood:{self.home}:past_told", 1)
        self.game_original()
        self.vm.maxis(self.home, store_as="Mine")
        [v] = self.stored()
        self.assertIsNone(self.store.setting(f"hood:{self.home}:past_told"), "the fresh copy hasn't been told yet")
        self.assertEqual(self.store.setting(f"hood:{hoodversions.shelf_key(v['id'])}:past_told"), 1)

    def test_challenges_travel_with_versions(self):
        """v6.76: a household's challenge goes with its neighborhood version."""
        self.store.save_challenge(self.home, "c1", 1, '{"v": 1}')
        self.vm.copy_live(self.home, "Copy A")
        [a] = self.stored()
        self.vm.switch(a["id"], store_as="Main")
        [main] = self.stored()
        self.assertEqual([c["id"] for c in self.store.challenges(hoodversions.shelf_key(main["id"]))], ["c1"])
        self.assertEqual([c["id"] for c in self.store.challenges(self.home)], ["c1"], "the copy was made with it")
        self.vm.delete(main["id"])
        self.assertEqual(self.store.challenges(hoodversions.shelf_key(main["id"])), [])

    def test_fresh_maxis_start_only_for_neighborhoods_from_the_game(self):
        with self.assertRaises(ValueError):
            self.vm.maxis(self.home)
        self.assertTrue(os.path.isdir(self.live))

    def test_delete_removes_the_version_and_its_data(self):
        self.vm.copy_live(self.home, "Copy A")
        [v] = self.stored()
        key = hoodversions.shelf_key(v["id"])
        self.vm.delete(v["id"])
        self.assertEqual(self.stored(), [])
        self.assertFalse(os.path.exists(self.vm.shelf(v["id"])))
        self.assertEqual(self.families(key), [])
        self.assertEqual(read_marker(self.live, self.CODE), "original")

    def test_history_follows_each_version(self):
        self.vm.copy_live(self.home, "Copy A")
        [a] = self.stored()
        a_key = hoodversions.shelf_key(a["id"])
        self.vm.rename(a_key, "Legacy run")
        self.vm.switch(a["id"], store_as="Main")
        [main] = self.stored()
        live = [e["text"] for e in self.store.version_history(self.home)]
        self.assertEqual(live[0], "Put in your game")
        self.assertTrue(any(t.startswith("Renamed from") for t in live), live)
        self.assertTrue(any(t.startswith("Made as a new version") for t in live), live)
        stored = [e["text"] for e in self.store.version_history(hoodversions.shelf_key(main["id"]))]
        self.assertEqual(stored[0], "Taken out of your game and stored in the tracker")

    def test_progress_is_reported_while_copying(self):
        seen = []
        hoodversions.copy_tree(self.live, os.path.join(self.tmp, "copy", self.CODE), lambda d, t: seen.append((d, t)))
        self.assertTrue(seen)
        self.assertEqual(seen[-1][0], seen[-1][1], "ends at 100%")
        self.vm.copy_live(self.home, "Copy B")
        self.assertEqual(self.vm.job.get("pct"), 100)

    def test_rename_and_bad_names(self):
        self.vm.copy_live(self.home, "Copy A")
        [v] = self.stored()
        self.vm.rename(hoodversions.shelf_key(v["id"]), "  Legacy   run ")
        self.assertEqual(self.store.version(v["id"])["name"], "Legacy run")
        with self.assertRaises(ValueError):
            self.vm.rename(hoodversions.shelf_key(v["id"]), "   ")

    def test_backup_with_unsafe_paths_is_refused(self):
        import zipfile
        bad = os.path.join(savebackup.folder_for(self.data, self.home), "evil.zip")
        os.makedirs(os.path.dirname(bad), exist_ok=True)
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr(f"{self.CODE}/../../escaped.txt", "x")
            z.writestr(f"{self.CODE}/{self.CODE}_Neighborhood.package", "x")
        os.utime(bad, (time.time(), time.time()))
        with self.assertRaises(ValueError):
            self.vm.from_backup(self.home, "evil.zip", "Evil")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "escaped.txt")))
        self.assertEqual(self.stored(), [])


class CrashTests(VersionBase):
    """Audit batch A2.5: a damaged journal is kept aside (D5), a move that can't be settled stays listed (D5), and a
    crash between moving a version's folder and updating the tracker's records is put right (VB3)."""
    def test_a_damaged_journal_is_kept_aside(self):
        path = self.vm.journal.path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("{not json")
        self.assertEqual(self.vm.journal(), [])
        kept = [n for n in os.listdir(os.path.dirname(path)) if ".damaged-" in n]
        self.assertEqual(len(kept), 1)
        self.vm.journal(add={"kind": "move", "src": "a", "aside": "b", "dst": "c"})
        self.assertEqual(len([n for n in os.listdir(os.path.dirname(path)) if ".damaged-" in n]), 1, "never written over")

    def test_a_move_that_cant_be_settled_stays_listed(self):
        aside = self.live + ".moving"
        make_hood(os.path.dirname(aside), os.path.basename(aside), "half")   # both the folder and its moving copy
        entry = {"kind": "move", "src": self.live, "aside": aside, "dst": os.path.join(self.tmp, "elsewhere", self.CODE)}
        self.vm.journal(add=entry)
        self.vm.recover()
        self.assertEqual(self.vm.journal(), [entry])
        self.assertFalse(self.vm.needs_recovery(), "tried again later, not every few seconds")

    def crash_storing(self):
        """Storing the version in the game, cut off just after its folder moved."""
        vid = hoodversions.new_id()
        self.store.add_version(vid, self.home, "Main", "Was in your game", state="live")
        v = self.store.version(vid)
        self.vm.journal(add={"kind": "store", "vid": vid, "home": self.home, "live": self.live, "stored": self.vm.stored_path(v)})
        hoodversions.move_tree(self.live, self.vm.stored_path(v))
        return vid

    def test_a_crash_while_storing_is_put_right(self):
        vid = self.crash_storing()
        self.assertEqual(self.store.version(vid)["state"], "live", "the folder moved, the records didn't")
        vm = self.manager()
        vm.recover()
        self.assertEqual(self.store.version(vid)["state"], "stored")
        self.assertEqual(self.families(hoodversions.shelf_key(vid)), ["Goth"], "its history went with it")
        self.assertEqual(self.families(self.home), [])
        self.assertEqual(vm.journal(), [])

    def test_a_crash_while_putting_it_back_is_put_right(self):
        vid = self.crash_storing()
        self.manager().recover()
        v = self.store.version(vid)
        self.vm.journal(add={"kind": "put", "vid": vid, "home": self.home, "live": self.live, "stored": self.vm.stored_path(v)})
        hoodversions.move_tree(self.vm.stored_path(v), self.live)
        self.store.ingest({"id": self.home, "stamp": 5.0, "name": "Fresh", "families": [], "sims": []})   # read afresh meanwhile
        vm = self.manager()
        vm.recover()
        self.assertEqual(self.store.version(vid)["state"], "live")
        self.assertEqual(self.families(self.home), ["Goth"], "the history came back, not the fresh reading")
        self.assertEqual(vm.journal(), [])

    def test_notes_added_after_a_crash_putting_it_back_are_kept(self):
        """Audit 7.56: played before the recovery could run (it waits for the game to close), with a note typed
        meanwhile: the recovery deleted that reading's data, the note with it. Both are kept now."""
        vid = self.crash_storing()
        self.manager().recover()
        v = self.store.version(vid)
        self.vm.journal(add={"kind": "put", "vid": vid, "home": self.home, "live": self.live, "stored": self.vm.stored_path(v)})
        hoodversions.move_tree(self.vm.stored_path(v), self.live)
        self.store.ingest({"id": self.home, "stamp": 5.0, "name": "Fresh", "families": [], "sims": []})
        self.store.add_note(self.home, "hood", "Typed after the crash")
        vm = self.manager()
        vm.recover()
        self.assertEqual(self.store.version(vid)["state"], "live")
        self.assertEqual([r[0] for r in self.store.conn.execute("SELECT text FROM journal WHERE hood=?", (self.home,))], ["Typed after the crash"])
        self.assertEqual(self.families(self.home), ["Goth"], "the version's history came back too")
        self.assertEqual(vm.journal(), [])

    def test_a_restore_cut_short_after_a_copy_leaves_no_spare_folder(self):
        """Audit 7.56: a cross-drive restore cut short just after copying the old folder aside: the restore was put
        right first, and the move's spare copy (NAME.moving) then stayed beside the neighbourhoods for good."""
        work = os.path.join(self.tmp, "work")
        replaced = os.path.join(work, "_replaced", self.CODE)
        aside = self.live + ".moving"
        os.makedirs(os.path.dirname(replaced))
        shutil.copytree(self.live, replaced)          # the copy to _replaced finished...
        os.rename(self.live, aside)                   # ...the original is still beside it, renamed
        self.vm.journal(add={"kind": "restore", "path": self.live, "work": work})
        self.vm.journal(add={"kind": "move", "src": self.live, "aside": aside, "dst": replaced})
        self.vm.recover()
        self.assertTrue(os.path.isdir(self.live), "the neighbourhood is back")
        self.assertFalse(os.path.exists(aside), "no spare copy left in the game's folder")
        self.assertEqual(self.vm.journal(), [])

    def test_a_failed_undo_keeps_the_first_error(self):
        def boom(old, new):
            raise ValueError("first problem")
        self.store.rekey = boom
        real = hoodversions.move_tree
        calls = []
        def move(src, dst, *a, **k):
            calls.append(src)
            if len(calls) > 1:
                raise OSError("undo failed too")
            return real(src, dst, *a, **k)
        hoodversions.move_tree = move
        try:
            with self.assertRaisesRegex(ValueError, "first problem"):
                self.vm._store_live(self.home, "Main")
        finally:
            hoodversions.move_tree = real
            del self.store.rekey
        self.assertEqual([i["kind"] for i in self.vm.journal()], ["store"], "kept for the next start")
        self.manager().recover()
        self.assertEqual([v["state"] for v in self.store.versions(self.home)], ["stored"])


class CutShortThenChangedTests(VersionBase):
    """Audit Part 9 #1 and #2: a change cut short (a power cut), then another change before recovery ran, could delete
    a neighbourhood for good or move one version's history onto another. Recovery now runs before any change, keeps
    both folders when it can't tell, and only finishes a step on the folder it moved."""

    def watched(self):
        """A Manager with a stand-in watcher, for start() (a change in the background, as the page runs it)."""
        import threading
        import types
        w = types.SimpleNamespace(scan_lock=threading.Lock(), _backup_lock=threading.Lock(), scan_once=lambda: None)
        vm = self.manager(watcher=w)
        vm._find_originals = lambda installs=None: self.originals

        def settle():   # (end plan: a change still running when a test fails would meet a closed database, and the
            end = time.monotonic() + 120   # store's close then waited on it, so the whole group hung)
            while vm.job.get("running") and time.monotonic() < end:
                time.sleep(0.05)
        self.addCleanup(settle)   # (cleanups run last first: this before the store closes)
        return vm

    def run_change(self, vm, title, fn, *args):
        vm.start(title, fn, *args)
        wait_for(lambda: not vm.job.get("running") and not vm._lock.locked(), title)   # (2429: the job says it's done just before it lets go of the lock)
        return vm.job

    def restore_cut_short(self):
        """A restore cut short just after the neighbourhood in the game moved to its work folder."""
        work = os.path.join(self.data, hoodversions.ROOT_NAME, "_restoring-" + hoodversions.new_id())
        replaced = os.path.join(work, "_replaced", self.CODE)
        os.makedirs(os.path.dirname(replaced))
        os.rename(self.live, replaced)
        self.vm.journal(add={"kind": "restore", "path": self.live, "work": work})   # as 7.83 wrote it (no "home")
        return work, replaced

    def test_recovery_never_deletes_the_neighbourhood_a_restore_replaced(self):
        """The reviewer's case: before recovery ran, another folder was put in the game. Both are kept now, the one
        the restore replaced as a stored version the player can see."""
        work, replaced = self.restore_cut_short()
        make_hood(self.hoods_dir, self.CODE, "maxis")   # put there before recovery ran
        self.manager().recover()
        self.assertEqual(read_marker(self.live, self.CODE), "maxis", "the game's folder is left alone")
        [kept] = self.stored()
        self.assertEqual(read_marker(self.vm.stored_path(kept), self.CODE), "original", "the replaced one is kept")
        self.assertIn("kept when a restore was cut short", kept["name"])
        self.assertTrue(any("restore was cut short" in e["text"]
                            for e in self.store.version_history(hoodversions.shelf_key(kept["id"]))))
        self.assertFalse(os.path.exists(work))
        self.assertEqual(self.vm.journal(), [])

    def test_a_change_finishes_a_cut_short_restore_first(self):
        """A Fresh Maxis start asked for while the restore is still unfinished puts the neighbourhood back first,
        then stores it as usual: nothing is lost."""
        self.restore_cut_short()
        self.game_original()
        vm = self.watched()
        job = self.run_change(vm, "Fresh Maxis start", vm.maxis, self.home, "Mine")
        self.assertTrue(job["ok"], job)
        self.assertEqual(read_marker(self.live, self.CODE), "maxis")
        [mine] = self.stored()
        self.assertEqual((mine["name"], read_marker(self.vm.stored_path(mine), self.CODE)), ("Mine", "original"))
        self.assertEqual(self.vm.journal(), [])

    def test_a_restore_that_finds_another_folder_in_the_game_keeps_its_work_folder(self):
        """In the restore itself: the backup couldn't go in because a folder appeared in the game meanwhile, and
        putting the old one back failed for the same reason. The old one stays in the work folder (and listed)."""
        bk = self.backup_live()
        real = hoodversions.move_tree
        calls = []

        def move(src, dst, *a, **k):
            calls.append(src)
            real(src, dst, *a, **k)
            if len(calls) == 1:
                make_hood(self.hoods_dir, self.CODE, "someone else's")
        hoodversions.move_tree = move
        try:
            with self.assertRaises(ValueError):
                self.vm.restore(self.home, bk)
        finally:
            hoodversions.move_tree = real
        [entry] = self.vm.journal()
        self.assertEqual(read_marker(os.path.join(entry["work"], "_replaced", self.CODE), self.CODE), "original")

    def put_cut_short(self):
        """X in the game, Y stored with a history of its own; X stored, then put back with the power going just
        after its folder moved (before the records changed). Returns (X's id, Y's id)."""
        self.vm.copy_live(self.home, "Y")
        [y] = self.stored()
        make_hood(os.path.dirname(self.vm.stored_path(y)), self.CODE, "Y")
        with self.store.lock, self.store.conn:
            self.store.conn.execute("UPDATE families SET name='Pleasant' WHERE hood=?", (hoodversions.shelf_key(y["id"]),))
        xid = self.vm._store_live(self.home, "X")
        time.sleep(0.05)   # the step starts after Y's files were written

        def power_cut(old, new):
            raise KeyboardInterrupt
        real, calls = hoodversions.move_tree, []

        def move(src, dst, *a, **k):
            calls.append(src)
            if len(calls) > 1:
                raise OSError("the PC is off")   # so the undo can't run either
            return real(src, dst, *a, **k)
        self.store.rekey, hoodversions.move_tree = power_cut, move
        try:
            with self.assertRaises(KeyboardInterrupt):
                self.vm._put_live(xid)
        finally:
            hoodversions.move_tree = real
            del self.store.rekey
        self.assertEqual(read_marker(self.live, self.CODE), "original")
        self.assertEqual([i["kind"] for i in self.vm.journal()], ["put"])
        return xid, y["id"]

    def test_recovery_doesnt_put_one_versions_history_on_another(self):
        """The reviewer's case: a Switch to Y ran before recovery (now refused, see the next test). Recovery used to
        delete Y's history, put X's on Y and mark both live; now the step is held and nothing is moved."""
        xid, yid = self.put_cut_short()
        vm = self.manager()
        vm.switch(yid, store_as="was X?")   # straight in, not through start()
        self.assertEqual(self.families(self.home), ["Pleasant"])
        vm.recover()
        self.assertEqual(self.families(self.home), ["Pleasant"], "Y keeps its own history")
        self.assertEqual([v["name"] for v in self.store.versions(self.home) if v["state"] == "live"], ["Y"])
        self.assertEqual(self.store.version(xid)["state"], "stored")
        self.assertEqual([bool(i.get("held")) for i in vm.journal()], [True], "kept for a look, never acted on")
        self.assertFalse(vm.needs_recovery())
        vm.recover()
        self.assertEqual(self.families(self.home), ["Pleasant"])

    def test_a_change_finishes_a_cut_short_put_first(self):
        xid, yid = self.put_cut_short()
        vm = self.watched()
        job = self.run_change(vm, "Put a version in the game", vm.switch, yid, None)
        self.assertTrue(job["ok"], job)
        self.assertEqual(read_marker(self.live, self.CODE), "Y")
        self.assertEqual(self.families(self.home), ["Pleasant"])
        x = self.store.version(xid)
        self.assertEqual((x["state"], read_marker(vm.stored_path(x), self.CODE)), ("stored", "original"))
        self.assertEqual(self.families(hoodversions.shelf_key(xid)), ["Goth"], "X's history went with it")
        self.assertEqual(vm.journal(), [])

    def test_a_change_waits_while_a_step_cant_be_finished(self):
        aside = self.live + ".moving"
        make_hood(os.path.dirname(aside), os.path.basename(aside), "half")
        self.vm.journal(add={"kind": "move", "src": self.live, "aside": aside, "dst": os.path.join(self.tmp, "gone", self.CODE)})
        vm = self.watched()
        job = self.run_change(vm, "Making a new version", vm.copy_live, self.home, "Copy")
        self.assertFalse(job["ok"])
        self.assertTrue(job["message"].startswith("Couldn't start: "), job["message"])
        self.assertEqual(self.stored(), [], "nothing was done")
        self.assertFalse(vm.recovering)
        # (Part 9 review) it doesn't block for good: at its third try the step is held, kept, and the change goes ahead
        self.assertFalse(self.run_change(vm, "Making a new version", vm.copy_live, self.home, "Copy")["ok"])
        job = self.run_change(vm, "Making a new version", vm.copy_live, self.home, "Copy")
        self.assertTrue(job["ok"], job["message"])
        [held] = vm.journal()
        self.assertIn("3 tries", held["held"])
        self.assertTrue(os.path.isdir(aside), "the held step's folder is kept")

    def test_a_spare_copy_is_tidied_after_its_copy_moved_on(self):
        """Audit Part 9 #6: the copy finished, the old copy's removal was cut short, and the copy was moved on (a
        restore's work folder deleted, a version switched back) before the next start: N001.moving stayed for good."""
        aside = self.live + ".moving"
        make_hood(os.path.dirname(aside), os.path.basename(aside), "spare")
        self.vm.journal(add={"kind": "move", "src": self.live, "aside": aside, "dst": os.path.join(self.tmp, "gone", self.CODE),
                             "copied": True})
        self.vm.recover()
        self.assertFalse(os.path.exists(aside))
        self.assertEqual(read_marker(self.live, self.CODE), "original")
        self.assertEqual(self.vm.journal(), [])

    def test_a_cross_drive_move_notes_when_its_copy_checked_out(self):
        real_rename, real_rmtree = os.rename, hoodversions.shutil.rmtree
        dst = os.path.join(self.tmp, "other", self.CODE)
        seen = []

        def rename(a, b, *k):
            if os.path.normcase(a) == os.path.normcase(self.live) and os.path.normcase(b) == os.path.normcase(dst):
                raise OSError(18, "another drive")   # errno.EXDEV
            return real_rename(a, b, *k)

        def rmtree(p, *a, **k):
            if p.endswith(".moving"):
                seen.extend(i.get("copied") for i in self.vm.journal())
                return   # a file held open: the spare copy stays
            return real_rmtree(p, *a, **k)
        hoodversions.os.rename, hoodversions.shutil.rmtree = rename, rmtree
        try:
            hoodversions.move_tree(self.live, dst, journal=self.vm.journal)
        finally:
            hoodversions.os.rename, hoodversions.shutil.rmtree = real_rename, real_rmtree
        self.assertEqual(seen, [True])
        self.assertEqual([i.get("copied") for i in self.vm.journal()], [True])
        self.vm.recover()
        self.assertFalse(os.path.exists(self.live + ".moving"))
        self.assertEqual(read_marker(dst, self.CODE), "original")

    def test_a_new_version_that_cant_be_listed_leaves_no_folder(self):
        """Audit Part 9 #8: a database step failing after the copy left a full-size folder nothing listed."""
        def busy(*a, **k):
            raise RuntimeError("database is locked")
        self.store.copy_hood_data = busy
        try:
            with self.assertRaises(RuntimeError):
                self.vm.copy_live(self.home, "Copy")
        finally:
            del self.store.copy_hood_data
        root = os.path.join(self.data, hoodversions.ROOT_NAME)
        self.assertEqual([n for n in os.listdir(root) if not n.startswith("_")] if os.path.isdir(root) else [], [])
        self.assertEqual(self.stored(), [])
        self.assertEqual(read_marker(self.live, self.CODE), "original")


if __name__ == "__main__":
    unittest.main()
