"""Backups: making them, clearing out old ones, and never losing the last good copy."""
import os
import time
import unittest

from helpers import TempCase, make_hood

import savebackup


class BackupTests(TempCase):
    def setUp(self):
        super().setUp()
        self.hood = make_hood(self.hoods_dir, self.CODE)
        self.folder = savebackup.folder_for(self.data, self.home)

    def backup(self, keep=1, check=None):
        name = savebackup.make_backup(self.hood, self.data, self.home, "Pleasantview", keep=keep, check=check)
        # Backups made in the same second need distinct times for "newest first": each one is moved
        # into the past once made (in order), so the next new one is always the newest.
        t = time.time() - 10_000 + len(os.listdir(self.folder))
        os.utime(os.path.join(self.folder, name), (t, t))
        return name

    def names(self):
        return sorted(b["name"] for b in savebackup.list_backups(self.data, self.home))

    def test_a_cut_short_second_copy_is_tidied_next_time(self):
        """Audit S7: a .part left in the second backup folder by a crash or a pulled-out drive stayed for good."""
        copy_root = os.path.join(self.tmp, "usb")
        name = self.backup()
        dest = savebackup.copy_folder_for(copy_root, self.home)
        os.makedirs(dest)
        with open(os.path.join(dest, "Old 2026-01-01 10.00.zip.part"), "wb") as f:
            f.write(b"half")
        savebackup.copy_out(os.path.join(self.folder, name), copy_root, self.home)
        self.assertEqual(os.listdir(dest), [name])

    def test_too_many_safety_backups_go_to_the_recycle_bin(self):
        import hoodversions
        for i in range(5):
            p = os.path.join(self.folder, f"Pleasantview 2026-01-0{i + 1} 10.00{savebackup.KEPT_MARK}.zip")
            os.makedirs(self.folder, exist_ok=True)
            with open(p, "wb") as f:
                f.write(b"PK")
            os.utime(p, (1000 + i, 1000 + i))
        gone = []
        real, hoodversions.recycle = hoodversions.recycle, gone.append
        try:
            savebackup._trim_safety(self.data, self.home)
        finally:
            hoodversions.recycle = real
        self.assertEqual(len(gone), 5 - savebackup.SAFETY_KEEP)
        self.assertTrue(all("01-01" in g or "01-02" in g for g in gone), "the oldest go first")

    def test_reading_a_backup_finds_the_neighbourhood_whatever_comes_first(self):
        """A zip whose first entry is a readme still reads the neighbourhood folder."""
        import zipfile
        import sims2data
        z = os.path.join(self.tmp, "b.zip")
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("readme.txt", "hi")
            f.writestr("N001/N001_Neighborhood.package", b"DBPF")
            f.writestr("N001/Characters/N001_User00001.package", b"DBPF")
        seen = []
        real, sims2data.load_neighborhood = sims2data.load_neighborhood, lambda folder, **k: seen.append(sorted(os.listdir(folder))) or {"sims": []}
        try:
            savebackup.read_backup(z, self.tmp)
        finally:
            sims2data.load_neighborhood = real
        self.assertEqual(seen, [["Characters", "N001_Neighborhood.package"]])

    def test_keeps_only_the_newest(self):
        self.backup()
        newest = self.backup()
        self.assertEqual(self.names(), [newest])

    def test_keep_more(self):
        a = self.backup(keep=2)
        b = self.backup(keep=2)
        c = self.backup(keep=2)
        self.assertEqual(self.names(), sorted([b, c]))
        self.assertNotIn(a, self.names())

    def test_backup_before_a_restore_is_never_cleared(self):
        safety = savebackup.make_backup(self.hood, self.data, self.home, "Pleasantview (before restoring)", keep=10 ** 6)
        os.utime(os.path.join(self.folder, safety), (1, 1))
        self.backup()
        newest = self.backup()
        self.assertEqual(self.names(), sorted([safety, newest]))

    def test_older_backup_kept_when_something_went_missing(self):
        first = self.backup()
        seen = []

        def check(prev):
            seen.append(os.path.basename(prev))
            return "2 Sims"
        newest = self.backup(check=check)
        self.assertEqual(seen, [first])
        kept = first[:-4] + savebackup.KEPT_MARK + ".zip"
        self.assertEqual(self.names(), sorted([kept, newest]))
        self.assertTrue(savebackup.is_kept(kept) and savebackup.is_safety(kept))
        # a later, healthy backup still doesn't clear out the kept one
        third = self.backup(check=lambda prev: None)
        self.assertEqual(self.names(), sorted([kept, third]))

    def test_a_check_that_fails_never_stops_the_backup(self):
        first = self.backup()

        def broken(prev):
            raise RuntimeError("could not read it")
        newest = self.backup(check=broken)
        # v6.15: a check that can't run keeps the older backup too, just in case
        self.assertEqual(self.names(), sorted([first[:-4] + savebackup.KEPT_MARK + ".zip", newest]))

    def test_check_only_asked_when_something_would_be_cleared(self):
        calls = []
        self.backup(keep=3, check=lambda p: calls.append(p))
        self.backup(keep=3, check=lambda p: calls.append(p))
        self.assertEqual(calls, [])

    def test_second_copy_keeps_the_safety_backups(self):
        copy_root = os.path.join(self.tmp, "usb")
        os.makedirs(copy_root)
        safety = savebackup.make_backup(self.hood, self.data, self.home, "P (before restoring)", keep=10 ** 6)
        savebackup.copy_out(os.path.join(self.folder, safety), copy_root, self.home, keep=1)
        for _ in range(2):
            name = self.backup()
            savebackup.copy_out(os.path.join(self.folder, name), copy_root, self.home, keep=1)
        there = sorted(os.listdir(savebackup.copy_folder_for(copy_root, self.home)))
        self.assertEqual(len(there), 2)
        self.assertIn(safety, there)

    def test_empty_folder_is_refused(self):
        empty = os.path.join(self.hoods_dir, "N002")
        os.makedirs(empty)
        with self.assertRaises(ValueError):
            savebackup.make_backup(empty, self.data, "1~N002", "Empty")


if __name__ == "__main__":
    unittest.main()


class DataCopiesTests(unittest.TestCase):
    """v6.47: the daily copies of the tracker's own data: recent days, then one a week for a month."""

    def test_recent_days_then_weekly(self):
        import db
        names = ["tracker-2026-%02d-%02d.db" % (m, d) for m in (10, 11) for d in range(1, 31)] + ["tracker-2026-12-01.db"]
        got = db.keep_copies(names)
        self.assertEqual(got[-3:], ["tracker-2026-11-29.db", "tracker-2026-11-30.db", "tracker-2026-12-01.db"])
        self.assertLessEqual(len(got), 7)
        self.assertEqual(got[0], "tracker-2026-11-03.db", "about a month back")
        self.assertEqual(db.keep_copies(names, 3), got[-3:])
        self.assertEqual(db.keep_copies(["tracker-2026-12-01.db"]), ["tracker-2026-12-01.db"])

    def test_gaps_when_not_played_every_day(self):
        import db
        names = ["tracker-2026-09-01.db", "tracker-2026-11-01.db", "tracker-2026-11-20.db", "tracker-2026-12-01.db"]
        self.assertEqual(db.keep_copies(names), ["tracker-2026-11-01.db", "tracker-2026-11-20.db", "tracker-2026-12-01.db"])
