"""8.45: a picture on every kind of card in Make for the game (studio/server_parts/make_cards.py)."""
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)

from studio import studio_server as studio


class Cards(unittest.TestCase):
    def test_cut_to_what_shows(self):
        w, h = 64, 32
        px = bytearray(4 * w * h)
        for y in range(10, 14):
            for x in range(40, 50):
                px[4 * (y * w + x):4 * (y * w + x) + 4] = bytes((200, 0, 0, 255))
        n, m, out = studio._cropped((w, h, bytes(px)))
        self.assertEqual((n, m, len(out)), (14, 14, 4 * 14 * 14))
        self.assertEqual(sum(out[i:i + 3] == bytes((200, 0, 0)) for i in range(0, len(out), 4)), 40)
        self.assertEqual({out[i + 3] for i in range(0, len(out), 4)}, {255})
        self.assertIsNone(studio._cropped((4, 4, bytes(64))), "nothing on it")
        self.assertIsNone(studio._cropped(None))

    def test_one_that_cant_be_read_has_no_picture(self):
        from studio import makeup
        with mock.patch.object(studio, "_makeup_source", lambda *a: mock.Mock()), mock.patch.object(makeup, "plan", side_effect=makeup.MakeupError("gone")):
            self.assertIsNone(studio._card_texture(None, None, "makeup", "x"))


if __name__ == "__main__":
    unittest.main()
