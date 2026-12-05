"""Neighborhood versions: new versions, swapping, restoring, Fresh Maxis Start and deleting.
All on fake neighborhood folders in a temporary game folder."""
import os
import shutil
import time
import unittest

from helpers import TempCase, make_hood, read_marker

import hoodversions
import savebackup


class VersionTests(TempCase):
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

    def game_original(self):
        """The game's own untouched copy, as in its install folder."""
        install = os.path.join(self.tmp, "install")
        self.originals[self.CODE] = make_hood(install, self.CODE, "maxis")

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


if __name__ == "__main__":
    unittest.main()


class CrashTests(VersionTests):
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

