"""Neighborhood versions: new versions, swapping, restoring, Fresh Maxis Start and deleting.
All on fake neighborhood folders in a temporary game folder."""
import os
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
