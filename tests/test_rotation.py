"""Rotation: rounds, Up Next, and noticing (and handling) a household that was skipped."""
import time
import unittest

from helpers import TempCase

FAMS = {1: "Alto", 2: "Burb", 3: "Capp", 4: "Dreamer"}


class RotationTests(TempCase):
    def setUp(self):
        super().setUp()
        self.sims = []
        for fid, name in FAMS.items():
            g = 1000 + fid
            self.add_family(self.home, fid, name, [g])
            self.sims.append({"guid": g, "dead": False, "gone": False})
        self.t = time.time() - 100_000

    def play(self, *fams):
        for f in fams:
            self.t += 100
            self.add_play(self.home, f, self.t)

    def rot(self):
        return self.store.rotation(self.home, self.sims, {})

    def choose(self, fam, kind):
        choices = self.store.hood_prefs(self.home).get("round_skips") or []
        choices.append({"fam": fam, "kind": kind, "at": self.t + 1})
        self.store.set_hood_pref(self.home, "round_skips", choices)
        self.t += 2

    def test_round_completes_when_everyone_has_played(self):
        self.play(1, 2, 3)
        r = self.rot()
        self.assertFalse(r["round"]["complete"])
        self.assertEqual(r["up_next"], 4)
        self.play(4)
        r = self.rot()
        self.assertTrue(r["round"]["complete"])
        self.assertEqual(r["round"]["n"], 1)

    def test_nothing_is_flagged_in_the_first_round(self):
        self.play(2, 3)
        self.assertEqual(self.rot()["passed"], [])

    def test_skipping_up_next_is_noticed(self):
        self.play(1, 2, 3, 4)       # round 1 sets the order
        self.play(2)                # round 2: Burb played while Alto was up next
        r = self.rot()
        self.assertEqual(r["round"]["n"], 2)
        self.assertEqual(r["passed"], [1])
        self.assertEqual(r["up_next"], 1, "the skipped household stays up next until you decide")

    def test_keep_up_next_clears_the_flag(self):
        self.play(1, 2, 3, 4, 2)
        self.choose(1, "keep")
        r = self.rot()
        self.assertEqual(r["passed"], [])
        self.assertEqual(r["up_next"], 1)

    def test_skip_this_round(self):
        self.play(1, 2, 3, 4, 2)
        self.choose(1, "skip")
        r = self.rot()
        self.assertEqual(r["skipped"], [1])
        self.assertEqual(r["passed"], [])
        self.assertEqual(r["up_next"], 3)
        self.assertEqual(r["order"][-1], 1, "a skipped household waits at the bottom")
        # the round finishes without it...
        self.play(3, 4)
        r = self.rot()
        self.assertTrue(r["round"]["complete"])
        # ...and next round it's back, in its usual place
        self.play(2)
        r = self.rot()
        self.assertEqual(r["round"]["n"], 3)
        self.assertEqual(r["skipped"], [])
        self.assertEqual(r["order"][:2], [2, 1])
        self.assertEqual(r["up_next"], 1)

    def test_undo_a_skip(self):
        self.play(1, 2, 3, 4, 2)
        self.choose(1, "skip")
        self.store.set_hood_pref(self.home, "round_skips", [])
        r = self.rot()
        self.assertEqual(r["skipped"], [])
        self.assertEqual(r["passed"], [1])

    def test_left_out_household_is_not_in_the_rotation(self):
        self.store.set_hood_pref(self.home, "rotation_out", [3])
        self.play(1, 2, 4)
        r = self.rot()
        self.assertNotIn(3, r["order"])
        self.assertTrue(r["round"]["complete"])
        self.assertFalse(r["fams"]["3"]["in"])

    def test_bad_skip_choices_are_refused(self):
        for bad in ["x", [{"fam": "1", "kind": "skip", "at": 1}], [{"fam": 1, "kind": "zap", "at": 1}], [{"fam": 1, "kind": "skip"}]]:
            with self.assertRaises(ValueError):
                self.store.set_hood_pref(self.home, "round_skips", bad)


if __name__ == "__main__":
    unittest.main()
