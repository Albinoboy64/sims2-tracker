"""The last full check of 9.10, sections C and D (31 Dec 2026): the small mends that have no test file of their own."""
import os
import unittest

from helpers import TempCase, T, bhav, package

import madefiles
import modchanges


class PutAsideSays(TempCase):
    """2392: something set aside only in part didn't say which files had moved."""

    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.game, "Downloads")
        self.names = [f"f{i}.package" for i in range(8)]
        for name in self.names:
            package(os.path.join(self.dl, name), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav(name), False)])

    def test_a_file_that_would_not_move_is_named_with_those_before_it(self):
        ch, real = modchanges.Changes(self.data), modchanges._move_checked

        def move(src, dst):
            if src.endswith("f6.package"):
                raise PermissionError(13, "in use")
            real(src, dst)
        modchanges._move_checked = move
        try:
            with self.assertRaises(OSError) as e:
                ch.put_aside(self.inst, self.dl, self.names, "test")
        finally:
            modchanges._move_checked = real
        self.assertEqual(e.exception.stuck, "f6.package")
        self.assertEqual(e.exception.set_aside, " Set aside: f0.package, f1.package, f2.package, f3.package, f4.package and 1 more.")

    def test_the_first_one_stuck_says_nothing_had_moved(self):
        ch, real = modchanges.Changes(self.data), modchanges._move_checked

        def move(src, dst):
            raise PermissionError(13, "in use")
        modchanges._move_checked = move
        try:
            with self.assertRaises(OSError) as e:
                ch.put_aside(self.inst, self.dl, self.names[:2], "test")
        finally:
            modchanges._move_checked = real
        self.assertEqual((e.exception.stuck, e.exception.set_aside), ("f0.package", ""))

    def test_the_game_opened_part_way_names_them_too(self):
        opened, real = {"now": False}, modchanges._move_checked
        ch = modchanges.Changes(self.data, game_open=lambda: opened["now"])

        def move(src, dst):
            real(src, dst)
            opened["now"] = True
            ch._game_checked = 0.0   # (as if a second had passed)
        modchanges._move_checked = move
        try:
            with self.assertRaises(InterruptedError) as e:
                ch.put_aside(self.inst, self.dl, self.names, "test")
        finally:
            modchanges._move_checked = real
        self.assertTrue(str(e.exception).endswith("Set aside: f0.package."), str(e.exception))


class MadeRecordSize(unittest.TestCase):
    def test_a_long_record_of_made_things_is_still_read(self):
        """2392: past 8 MB it was taken for something else, and Tracker's changes showed nothing made."""
        self.assertGreaterEqual(madefiles.MAX_BYTES, 64 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
