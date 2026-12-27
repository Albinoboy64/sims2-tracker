"""(8.47, OUTSTANDING 32) A short video in one of the game's paintings (studio/movingpicture.py, furniture.make's moving). In memory only, with
test_furniture's stand-in piece as the painting."""
import unittest
from unittest import mock
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)

import test_furniture as tf

try:
    from studio import cc_check as cc
    from studio import dbpf_write as w
    from studio import furniture as fu
    from studio import movingpicture as mp
except ImportError:   # (a copy without Studio)
    mp = None


def frames(across, down, colour=(10, 200, 30), hole=False):
    """A sheet as the page draws it: each cell its own shade, see-through along its top row of pixels with hole."""
    px, cw, ch = bytearray(), mp.SIDE // across, mp.SIDE // down
    for y in range(mp.SIDE):
        row = b"".join(bytes((*[(c + 9 * ((y // ch) * across + a)) % 256 for c in colour], 0 if hole and y % ch == 0 else 255)) * cw for a in range(across))
        px += row
    return bytes(px)


@unittest.skipIf(mp is None, "Studio isn't part of this copy")
class Moving(unittest.TestCase):
    def test_sheets_that_fit_each_shape(self):
        self.assertEqual(mp.grids(512, 512), [(2, 2), (4, 4), (8, 8)])
        self.assertEqual(mp.grids(256, 512), [(4, 2), (8, 4)])
        self.assertEqual(mp.grids(1024, 256), [(1, 4), (2, 8), (4, 16)])
        for size in ((512, 512), (256, 512), (512, 256), (1024, 256), (256, 128)):
            for a, d in mp.grids(*size):
                self.assertEqual((mp.SIDE // a) * size[1], (mp.SIDE // d) * size[0], "cells of the painting's shape")

    def test_only_what_the_page_sends(self):
        ask = {"across": 4, "down": 4, "fps": 5, "sheet": b"png"}
        good = lambda d: (mp.SIDE, mp.SIDE, bytes(4))
        self.assertEqual(mp.checked(ask, 512, 512, good)["fps"], 5.0)
        for bad in ({"across": 3}, {"across": 16}, {"fps": 90}, {"fps": True}, {"fps": "5"}, {"extra": 1}):
            with self.assertRaises(mp.MovingError, msg=bad):
                mp.checked({**ask, **bad}, 512, 512, good)
        with self.assertRaises(mp.MovingError):
            mp.checked(ask, 512, 512, lambda d: (512, 512, b""))

    def test_the_games_picture_under_every_frame(self):
        base = b"".join(bytes((x * 16, y * 16, 7, 255)) for y in range(16) for x in range(16))
        got = mp.sheet(16, 16, base, {"across": 4, "down": 4, "fps": 5, "pixels": frames(4, 4, hole=True)})
        self.assertEqual(len(got), 4 * mp.SIDE ** 2)
        at = lambda x, y: tuple(got[4 * (y * mp.SIDE + x):][:4])
        self.assertEqual((at(0, 0), at(256 + 128, 256)), ((0, 0, 7, 255), (128, 0, 7, 255)), "see-through: the painting's own, small, in each cell")
        self.assertEqual((at(0, 1), at(256, 1)), ((10, 200, 30, 255), (19, 209, 39, 255)), "the frames in reading order")

    def test_a_moving_painting_passes_the_checker(self):
        moving = {"part": 0, "across": 4, "down": 4, "fps": 4.5, "pixels": frames(4, 4)}
        with mock.patch.dict(fu.PAINTINGS, {"sofatest_cres": ("fabric", "Test painting")}):
            k = [p["subset"] for p in fu.parts(tf.FakeGame(), "sofatest_cres")].index("fabric")
            target = {"textures": ["keep" if n != k else {"colour": [1, 2, 3]} for n in range(2)]}
            got = fu.make(tf.FakeGame(), "sofatest_cres", target, "Sea", moving=dict(moving, part=k))
            rep = cc.check(w.package_bytes(got["resources"]), tf.world())
            self.assertTrue(rep.ok, rep.problems)
            mat = next(cc.read_rcol(r[4], r[0])["block"]["props"] for r in got["resources"] if r[0] == cc.T["TXMT"])
            self.assertEqual(mp.reads(mat), (4, 4, 4.5))
            self.assertEqual(mat["stdMatSpecPower"], "2", "the painting's other settings kept")
            tex = next(cc.read_rcol(r[4], r[0])["block"] for r in got["resources"] if r[0] == cc.T["TXTR"])
            self.assertEqual((tex["width"], tex["height"]), (mp.SIDE, mp.SIDE))
            other = fu.make(tf.FakeGame(), "sofatest_cres", target, "Sea", moving=dict(moving, part=k, pixels=frames(4, 4, (90, 0, 0))))
            self.assertNotEqual(other["name"], got["name"], "another video is another painting")
        with self.assertRaisesRegex(fu.FurnitureError, "only a painting"):
            fu.make(tf.FakeGame(), "sofatest_cres", (1, 2, 3), "Sea", moving=moving)
        self.assertIsNone(mp.reads({}))


if __name__ == "__main__":
    unittest.main()
