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
    def test_never_acts_without_the_tracker_in_front_and_a_game(self):
        """Nothing is moved unless a "... Sims 2 Tracker" window is in front and the game's window is found. The real
        desktop decides which (audit 6 Dec 2026: with the owner's tracker in front, the old "every program is the
        game" stand-in got past the first check, and could have moved focus to another window): no program counts
        as the game here, so it can never act, whatever is on screen."""
        done, why = gamefocus.give_back(lambda p: False)
        self.assertFalse(done)
        self.assertIn(why, ("not front", "no game"))


if __name__ == "__main__":
    unittest.main()
