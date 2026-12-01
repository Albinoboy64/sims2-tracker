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
