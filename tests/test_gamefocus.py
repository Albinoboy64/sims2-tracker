"""Giving the game the mouse and keyboard back (gamefocus.py): only when the tracker doesn't overlap the game."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gamefocus  # noqa: E402


class Apart(unittest.TestCase):
    def test_side_by_side_or_on_another_screen(self):
        self.assertTrue(gamefocus._rects_apart((0, 0, 1296, 1000), (1400, 80, 2500, 1080)))
        self.assertTrue(gamefocus._rects_apart((0, 0, 2560, 1440), (2560, 0, 3840, 1080)))   # a second screen

    def test_windows_that_only_share_their_shadows_are_apart(self):
        self.assertTrue(gamefocus._rects_apart((0, 0, 1287, 1000), (1273, 0, 2500, 1000)))

    def test_overlapping_or_a_full_screen_game(self):
        self.assertFalse(gamefocus._rects_apart((0, 0, 2560, 1440), (1500, 100, 2400, 900)))
        self.assertFalse(gamefocus._rects_apart((0, 0, 1400, 1000), (1300, 0, 2500, 1000)))

    def test_does_nothing_off_windows(self):
        with mock.patch.object(os, "name", "posix"):
            self.assertEqual(gamefocus.give_back(lambda p: True), (False, "not windows"))

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_never_acts_when_the_tracker_isnt_in_front(self):
        """The test runner's window is in front, not a "... Sims 2 Tracker" one: nothing is moved."""
        self.assertEqual(gamefocus.give_back(lambda p: True), (False, "not front"))


if __name__ == "__main__":
    unittest.main()
