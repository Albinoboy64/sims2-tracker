"""Safety rules: the tracker never fills a drive, and never touches anything outside its own folders and
whole neighborhood folders inside the game's Neighborhoods folder."""
import os
import unittest
from unittest import mock

from helpers import TempCase, make_hood

import hoodversions
import savebackup
import server


class SafetyTests(TempCase):
    def test_backup_refused_when_it_would_eat_the_reserve(self):
        hood = make_hood(self.hoods_dir, self.CODE)
        with mock.patch.object(savebackup, "free_space", return_value=savebackup.RESERVE + 10):
            with self.assertRaises(ValueError) as e:
                savebackup.make_backup(hood, self.data, self.home, "Pleasantview")
        self.assertIn("leaves at least", str(e.exception))
        self.assertEqual(savebackup.list_backups(self.data, self.home), [], "nothing half-written is left behind")

    def test_version_copy_refused_when_it_would_eat_the_reserve(self):
        make_hood(self.hoods_dir, self.CODE)
        vm = hoodversions.Manager(self.store, self.data, None, lambda: False)
        with mock.patch.object(savebackup, "free_space", return_value=savebackup.RESERVE):
            with self.assertRaises(ValueError):
                vm.copy_live(self.home, "Copy")
        self.assertEqual([v for v in self.store.versions(self.home) if v["state"] == "stored"], [])

    def test_second_copy_never_fills_the_other_drive(self):
        hood = make_hood(self.hoods_dir, self.CODE)
        name = savebackup.make_backup(hood, self.data, self.home, "P")
        zip_path = os.path.join(savebackup.folder_for(self.data, self.home), name)
        with mock.patch.object(savebackup, "free_space", return_value=1000):
            with self.assertRaises(OSError):
                savebackup.copy_out(zip_path, os.path.join(self.tmp, "usb"), self.home)

    def test_daily_data_copy_skipped_when_short_of_space(self):
        folder = os.path.join(self.data, "backups")
        with mock.patch.object(savebackup, "free_space", return_value=10):
            self.assertIsNone(self.store.backup(folder))
        self.assertFalse(any(f.endswith(".part") for f in os.listdir(folder)))

    def test_plenty_of_space_is_fine(self):
        savebackup.check_space(self.data, 10_000_000)   # this test machine has more than 1 GB free

    def test_neighborhood_keys_are_single_folder_names(self):
        for good in ("1~N001", "3~Tutorial", "12~E001"):
            self.assertTrue(server.HOOD_KEY_RE.fullmatch(good), good)
        for bad in ("1~..", "1~.", "1~", "1~a.", "1~ x", "1~a/b", "1~a\\b", "1~C:x", "x~N001"):
            self.assertFalse(server.HOOD_KEY_RE.fullmatch(bad), bad)

    def test_game_folder_never_escapes_the_neighborhoods_folder(self):
        vm = hoodversions.Manager(self.store, self.data, None, lambda: False)
        self.assertEqual(os.path.dirname(vm.game_folder(self.home)), os.path.normpath(self.hoods_dir))
        for sneaky in ("..", ".", "../Downloads", "N001/../.."):
            with self.assertRaises(ValueError, msg=sneaky):
                vm.game_folder(f"{self.inst}~{sneaky}")


if __name__ == "__main__":
    unittest.main()
