"""Challenges (challenges.py): the format, its checks, scoring and the Legacy presets. Hand-made data only."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import challenges as ch  # noqa: E402


def item(kind, **over):
    it = {"id": "00000001", "kind": kind, "label": "An item", "mode": "points", "points": 1, "cap": None, "round": None,
          "category": None, "on": True, "opts": {}}
    it.update(over)
    return it


class FormatTests(unittest.TestCase):
    def test_new_custom_is_empty(self):
        c = ch.new_challenge(3, "custom", None, 100.0)
        self.assertEqual((c["v"], c["preset"], c["fam"], c["founder"], c["started"], c["ended"], c["items"]),
                         (1, "custom", 3, None, 100.0, None, []))
        self.assertEqual(ch.validate(c), c)

    def test_new_core_copies_preset(self):
        c = ch.new_challenge(3, "core", "0000a001", 100.0)
        self.assertEqual(c["items"], ch.PRESETS["core"])
        if c["items"]:
            self.assertIsNot(c["items"][0], ch.PRESETS["core"][0])
        with self.assertRaises(ValueError):
            ch.new_challenge(3, "pinstar", None, 0)

    def test_validate_refuses(self):
        good = ch.new_challenge(1, "custom", None, 0)
        bad = [
            dict(good, items=[item("format_c")]),
            dict(good, items=[item("memory", points=1e9)]),
            dict(good, items=[item("memory", label="x" * 81)]),
            dict(good, items=[item("manual_count", id="%08x" % i) for i in range(121)]),
            dict(good, fam="1"),
            dict(good, items=[item("memory", opts={"kinds": "Family - Social Worker"})]),
            dict(good, items=[item("generations", opts={"first": "one"})]),
            dict(good, items=[item("memory", opts={"nonsense": True})]),
            dict(good, items=[item("memory", mode="maybe")]),
            dict(good, founder="Mortimer"),
            dict(good, manual={"00000001": "lots"}),
            dict(good, off=["x"] * 2001),
            dict(good, mini=[{"name": "No cheats", "points": 11, "kept": True}]),
            "not a dict",
        ]
        for b in bad:
            with self.assertRaises(ValueError, msg=str(b)[:120]):
                ch.validate(b)

    def test_validate_keeps_good(self):
        c = ch.new_challenge(1, "custom", "0000a001", 5.0)
        c["items"] = [item("memory", opts={"kinds": ["Family - Social Worker"], "once_per_sim": False}, points=-1),
                      item("family_friends", id="00000002", points=1 / 3, round="down", opts={"highest": True}),
                      item("manual_check", id="00000003", mode="goal", category="Master")]
        c["manual"], c["checks"], c["off"], c["confirm"] = {"00000001": 2}, {"00000003": True}, ["00000001:x"], ["00000002:y"]
        c["friends_max"], c["mini"], c["packs"] = {"n": 12, "since": 5.0}, [{"name": "No cheats", "points": 2, "kept": True}], 4
        self.assertEqual(ch.validate(copy.deepcopy(c)), c)


if __name__ == "__main__":
    unittest.main()
