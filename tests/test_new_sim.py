"""Sims made without a photo (N1, N2, N4): how far each slider goes, the random faces' spread, and what the page is told."""
import unittest

import helpers  # noqa: F401 - puts the tracker's folder on the path; the PC's real game can't be changed from here on

try:
    from studio import studio_server as studio
except ImportError:   # (a copy without Studio)
    studio = None


@unittest.skipUnless(studio, "the studio folder isn't here")
class SliderReach(unittest.TestCase):
    def test_each_end_within_what_a_record_holds(self):
        """N4: every end is at least 1 (the plain slider's) and at most 2 (what a photo Sim's record takes), and each name is one of the 57."""
        self.assertEqual(len(studio.KNOWN_SLIDERS), 57)
        self.assertEqual(set(studio.SLIDER_REACH) - studio.KNOWN_SLIDERS, set())
        for n in studio.KNOWN_SLIDERS:
            lo, hi = studio.slider_reach("uumod" + n)
            self.assertTrue(-studio.SLIDER_LIMIT <= lo <= -1 and 1 <= hi <= studio.SLIDER_LIMIT, n)
        self.assertEqual(studio.slider_reach("uumodnotlookedat"), [-1.5, 1.5])   # (a slider from a mod: the game's own end)

    def test_a_record_and_a_scene_hold_the_wider_values(self):
        self.assertEqual(studio._fit_value("uumodjawbackfwd", -2), -2)
        self.assertEqual(studio._face({"jaw": 1.75, "brow": -2}), {"jaw": 1.75, "brow": -2})
        for bad in ({"jaw": 2.1}, {"jaw": "2"}):
            with self.assertRaises(studio.Bad):
                studio._face(bad)
        with self.assertRaises(studio.Bad):
            studio._fit_value("uumodjawbackfwd", 2.05)
        with self.assertRaises(studio.Bad):   # (a face template is never past the whole of it)
            studio._fit_value("Heart", 1.2)

    def test_spread_of_real_faces(self):
        """N1: named as the game's sliders are, both sexes, and nothing without the game's files."""
        class Faces:
            sliders = {"uumodnosebridgenarrwide": {"name": "Bridge Width"}, "uumodother": {"name": "Not one of them"}}
        got = studio.face_spread(Faces)
        self.assertEqual(sorted(got), ["f", "m"])
        self.assertEqual(list(got["f"]), ["uumodnosebridgenarrwide"])
        self.assertEqual(len(got["f"]["uumodnosebridgenarrwide"]), 2)
        self.assertEqual(studio.face_spread(None), {})


if __name__ == "__main__":
    unittest.main()
