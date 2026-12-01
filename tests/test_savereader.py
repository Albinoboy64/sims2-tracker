"""Reading hobby enthusiasm and the game's stored chemistry (layouts checked in game, 2026-12-01)."""
import struct
import unittest

import helpers  # noqa: F401  (puts the app folder on the path)
import db
import sims2data as S


def sim_record(enthusiasm, ver=0x33, born_to_love=None):
    d = bytearray(0x1D0)
    struct.pack_into("<I", d, 4, ver)
    for i, v in enumerate(enthusiasm):
        struct.pack_into("<H", d, S.O_HOBBY_ENTHUSIASM + 2 * i, v)
    if born_to_love is not None:
        struct.pack_into("<H", d, S.O_HOBBY, 0xCC + S.HOBBIES.index(born_to_love))
    return bytes(d)


class SaveReaderTests(unittest.TestCase):
    def test_hobby_enthusiasm_in_the_games_order(self):
        # Victor Aspir in the game: Nature 2 bars; Luis: Tinkering 6; Elizabeth: Arts & Crafts 4
        d = sim_record([0, 400, 0, 0, 0, 200, 600, 0, 0, 0], born_to_love="Tinkering")
        self.assertEqual(S.hobby_levels(d, 0x33), {"Arts & Crafts": 4.0, "Nature": 2.0, "Tinkering": 6.0})
        self.assertEqual(S.HOBBIES[(struct.unpack_from("<H", d, S.O_HOBBY)[0] - 0xCC)], "Tinkering")

    def test_no_hobbies_before_free_time(self):
        self.assertEqual(S.hobby_levels(sim_record([500] * 10, ver=0x32), 0x32), {})

    def test_nonsense_values_are_ignored(self):
        self.assertEqual(S.hobby_levels(sim_record([0, 65535, 1000, 0, 0, 0, 0, 0, 0, 0]), 0x33), {"Film & Literature": 10.0})

    def test_stored_chemistry(self):
        self.assertEqual(S.chemistry_value([98, 49211, 96, 9, 0, 0, 0, 0, 25, 0]), 25)     # Victor -> Elizabeth
        self.assertEqual(S.chemistry_value([60, 49200, 58, 0, 0, 0, 0, 0, -29, 0]), -29)   # Luis -> Elizabeth
        self.assertEqual(S.chemistry_value([20, 49152, 20, 5, 0, 0, 0]), 0, "older records have no figure")
        self.assertEqual(S.chemistry_value([0] * 8 + [99999, 0]), 0, "a nonsense figure is ignored")

    def test_relationship_history_handles_the_chemistry_value(self):
        before = [["a", "b", 50, 50, 0], ["b", "a", 50, 50, 0]]                      # saved by older versions
        after = [["a", "b", 60, 60, db_flag("friend"), 25], ["b", "a", 60, 60, db_flag("friend"), 0]]
        self.assertIsInstance(db._rel_changes(before, after, {"a": {"first": "A", "last": "", "guid": "a"},
                                                               "b": {"first": "B", "last": "", "guid": "b"}}), list)


def db_flag(name):
    return {"crush": 1, "love": 2, "engaged": 4, "married": 8, "friend": 16, "best": 32, "steady": 64, "enemy": 128}[name]


if __name__ == "__main__":
    unittest.main()
