"""The last full check's backup faults: a second folder two PCs share (2359), a restore that threw away the backup it was
putting back (2360), a neighbourhood that's gone from the game (2366) and character files that went missing (2371)."""
import os
import shutil
import unittest
from unittest import mock

from helpers import TempCase, make_hood, read_marker
from test_versions import VersionBase

import hoodversions
import savebackup


class SharedFolderTests(TempCase):
    def pc(self, name):
        """One PC's backups of the same neighbourhood, its own data folder."""
        data = os.path.join(self.tmp, name)
        hood = make_hood(os.path.join(self.tmp, name + " saves"), self.CODE, name)

        def back_up(day, n=1):
            made = savebackup.make_backup(hood, data, self.home, "Pleasantview", keep=10)
            folder = savebackup.folder_for(data, self.home)
            to = f"Pleasantview 2026-01-{day:02d} 10.00.zip"
            os.rename(os.path.join(folder, made), os.path.join(folder, to))
            savebackup.copy_out(os.path.join(folder, to), self.usb, self.home, keep=n)
            for root in (folder, savebackup.copy_folder_for(self.usb, self.home)):
                if os.path.exists(os.path.join(root, to)):
                    os.utime(os.path.join(root, to), (day * 86400 + 1e9, day * 86400 + 1e9))
        return data, back_up

    def setUp(self):
        super().setUp()
        self.usb = os.path.join(self.tmp, "usb")
        os.makedirs(self.usb)

    def there(self):
        return sorted(f for f in os.listdir(savebackup.copy_folder_for(self.usb, self.home)) if f.endswith(".zip"))

    def test_one_pc_never_clears_out_anothers(self):
        _, a = self.pc("a")
        _, b = self.pc("b")
        a(1), a(2)
        self.assertEqual(self.there(), ["Pleasantview 2026-01-02 10.00.zip"], "its own older one goes")
        for d in (3, 4, 5):
            b(d)
        self.assertEqual(self.there(), ["Pleasantview 2026-01-02 10.00.zip", "Pleasantview 2026-01-05 10.00.zip"])

    def test_two_made_in_the_same_minute_are_both_kept(self):
        _, a = self.pc("a")
        _, b = self.pc("b")
        a(1), b(1)
        self.assertEqual(self.there(), ["Pleasantview 2026-01-01 10.00 (2).zip", "Pleasantview 2026-01-01 10.00.zip"])
        dest = savebackup.copy_folder_for(self.usb, self.home)
        self.assertEqual(open(os.path.join(dest, self.there()[1]), "rb").read(),
                         open(os.path.join(savebackup.folder_for(os.path.join(self.tmp, "a"), self.home), self.there()[1]), "rb").read())
        b(2)
        self.assertEqual(self.there(), ["Pleasantview 2026-01-01 10.00.zip", "Pleasantview 2026-01-02 10.00.zip"])

    def test_copies_made_before_they_were_noted(self):
        """Its own when the same backup is still kept here; otherwise it can't be told, so it stays."""
        data, a = self.pc("a")
        a(1, 5), a(2, 5)
        folder = savebackup.folder_for(data, self.home)
        os.remove(os.path.join(folder, savebackup.COPIED))
        os.remove(os.path.join(folder, "Pleasantview 2026-01-01 10.00.zip"))
        a(3)
        self.assertEqual(self.there(), ["Pleasantview 2026-01-01 10.00.zip", "Pleasantview 2026-01-03 10.00.zip"])

    def test_and_before_an_older_one_is_cleared_out_here(self):
        """2359: keeping only the newest, the one here had gone before the copy was compared with it."""
        data, a = self.pc("a")
        a(1)
        folder = savebackup.folder_for(data, self.home)
        os.remove(os.path.join(folder, savebackup.COPIED))
        savebackup.note_copies(self.usb, self.home, folder)
        os.remove(os.path.join(folder, "Pleasantview 2026-01-01 10.00.zip"))
        a(2)
        self.assertEqual(self.there(), ["Pleasantview 2026-01-02 10.00.zip"])

    def test_the_copy_of_one_kept_here_stays_while_it_does(self):
        """2394: the last good backup was kept here, and its copy in the second folder deleted."""
        data, a = self.pc("a")
        a(1)
        folder, good = savebackup.folder_for(data, self.home), "Pleasantview 2026-01-01 10.00"
        kept = os.path.join(folder, good + savebackup.KEPT_MARK + ".zip")
        os.rename(os.path.join(folder, good + ".zip"), kept)   # (as make_backup marks it)
        a(2), a(3)
        self.assertEqual(self.there(), [good + ".zip", "Pleasantview 2026-01-03 10.00.zip"])
        os.remove(kept)
        a(4)
        self.assertEqual(self.there(), ["Pleasantview 2026-01-04 10.00.zip"])

    def test_only_its_own_follow_a_version(self):
        data, a = self.pc("a")
        _, b = self.pc("b")
        a(1), b(2)
        own = savebackup.folder_for(data, self.home)
        savebackup.move_copies(self.usb, self.home, "shelf~x", own)
        self.assertEqual(self.there(), ["Pleasantview 2026-01-02 10.00.zip"])
        self.assertEqual(os.listdir(savebackup.copy_folder_for(self.usb, "shelf~x")), ["Pleasantview 2026-01-01 10.00.zip"])

    def test_a_full_drive_is_said_as_that(self):
        self.assertTrue(savebackup.no_room(savebackup.NoRoom("x")))
        self.assertTrue(savebackup.no_room(OSError(28, "No space left on device")))
        self.assertFalse(savebackup.no_room(OSError("folder not found")))


class RestoreTests(VersionBase):
    def test_the_oldest_of_three_before_restoring_can_be_put_back(self):
        folder, gone = savebackup.folder_for(self.data, self.home), []
        for i, m in enumerate(("one", "two", "three")):
            make_hood(self.hoods_dir, self.CODE, m)
            made = savebackup.make_backup(self.live, self.data, self.home, "P (before restoring)", keep=10)
            os.rename(os.path.join(folder, made), os.path.join(folder, f"P (before restoring) 2026-01-0{i + 1} 10.00.zip"))
        with mock.patch.object(hoodversions, "recycle", lambda p, **k: (gone.append(os.path.basename(p)), os.remove(p) if os.path.isfile(p) else shutil.rmtree(p))):
            self.vm.restore(self.home, "P (before restoring) 2026-01-01 10.00.zip")
        self.assertEqual(read_marker(self.live, self.CODE), "one")
        self.assertNotIn("P (before restoring) 2026-01-01 10.00.zip", gone)

    def test_a_deleted_neighbourhood_comes_back_from_its_backup(self):
        bk = self.backup_live()
        shutil.rmtree(self.live)
        self.vm.restore(self.home, bk)
        self.assertEqual(read_marker(self.live, self.CODE), "original")
        self.assertEqual(self.vm.journal(), [])
        self.assertEqual([d for d in os.listdir(os.path.join(self.data, hoodversions.ROOT_NAME)) if d.startswith("_restoring")], [])
        self.assertEqual(self.families(self.home), ["Goth"])

    def test_it_never_goes_over_a_folder_thats_there(self):
        bk = self.backup_live()
        shutil.rmtree(self.live)
        os.makedirs(self.live)
        with open(os.path.join(self.live, "mine.txt"), "w") as f:
            f.write("x")
        with self.assertRaises(ValueError):
            self.vm.restore(self.home, bk)
        self.assertEqual(os.listdir(self.live), ["mine.txt"])
        os.remove(os.path.join(self.live, "mine.txt"))   # an empty one left behind is no neighbourhood
        self.vm.restore(self.home, bk)
        self.assertEqual(read_marker(self.live, self.CODE), "original")

    def test_it_waits_for_the_game_to_close(self):
        bk = self.backup_live()
        shutil.rmtree(self.live)
        self.vm.game_open = lambda: True
        with self.assertRaises(ValueError):
            self.vm.restore(self.home, bk)
        self.assertFalse(os.path.exists(self.live))
        self.assertEqual(self.vm.journal(), [])

    def test_a_deleted_one_makes_a_version(self):
        bk = self.backup_live()
        shutil.rmtree(self.live)
        self.vm.from_backup(self.home, bk, "From backup")
        [v] = self.stored()
        self.assertEqual(read_marker(self.vm.stored_path(v), self.CODE), "original")

    def test_a_stored_version_without_its_folder(self):
        """Another version switched in after the folder was deleted: the deleted one's history and backups are a stored version."""
        self.vm.copy_live(self.home, "Copy")
        [copy] = self.stored()
        bk = self.backup_live()
        shutil.rmtree(self.live)
        self.vm.switch(copy["id"])
        [gone] = self.stored()
        key = hoodversions.shelf_key(gone["id"])
        self.vm.restore(key, bk)
        self.assertEqual(read_marker(self.vm.stored_path(gone), self.CODE), "original")
        self.vm.switch(gone["id"])
        self.assertEqual(self.vm.live_path(self.home), self.live)

    def test_one_cut_short_is_tidied(self):
        work = os.path.join(self.data, hoodversions.ROOT_NAME, "_restoring-20260101-100000-abcd")
        make_hood(work, self.CODE, "half")
        shutil.rmtree(self.live)
        self.vm.journal(add={"kind": "restore", "path": self.live, "work": work, "home": self.home, "gone": True})
        self.vm.recover()
        self.assertEqual(self.vm.journal(), [])
        self.assertFalse(os.path.exists(work) or os.path.exists(self.live))


class CharacterFileTests(unittest.TestCase):
    def test_a_sim_whose_file_has_gone_is_told(self):
        sim = lambda g, n: {"guid": g, "first": n, "last": "Goth", "dead": False, "household": "Goth", "age": "Adult", "tree": {}}
        a, b = sim("0000000a", "Cassandra"), sim("0000000b", "Darren")
        old = {"sims": [a, b], "families": []}
        self.assertEqual(savebackup.compare(old, [a, b], [])["no_file"], [], "not known: nothing said")
        got = savebackup.compare(old, [a, b], [], {"0000000b"})
        self.assertEqual([x["name"] for x in got["no_file"]], ["Cassandra Goth"])
        self.assertEqual(got["missing"], [])
        self.assertIsNone(savebackup.with_files(""))


if __name__ == "__main__":
    unittest.main()
