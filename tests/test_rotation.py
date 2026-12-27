"""Rotation: rounds, Up Next, and noticing (and handling) a household that was skipped."""
import time
import unittest

from helpers import TempCase

import db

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

    def test_a_place_typed_as_inf_or_nan_is_left_out(self):
        """Audit 20 Dec: "inf" or "nan" in a household's Rotation box raised, and the Rotation panel disappeared."""
        self.play(1, 2, 3, 4)
        for typed in ("inf", "nan", "-inf"):
            r = self.store.rotation(self.home, self.sims, {"family:2": {"rotation": typed}})
            self.assertIsNotNone(r, typed)
            self.assertIn(2, r["order"], typed)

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

    def test_played_by_hand(self):
        """(E20) "Played, move on": counts as their turn this round, and the round can finish on it."""
        self.play(1, 2)
        self.choose(3, "played")
        r = self.rot()
        self.assertEqual((r["up_next"], r["marked"], r["skipped"], r["passed"]), (4, [3], [], []))
        self.assertIn(3, r["round"]["played"])
        self.play(4)
        self.assertTrue(self.rot()["round"]["complete"])
        self.play(1)                # round 2: the mark was for round 1
        r = self.rot()
        self.assertEqual((r["round"]["n"], r["marked"], r["round"]["played"]), (2, [], [1]))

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

    def away(self, fam, area="university"):
        with self.store.lock, self.store.conn:
            self.store.conn.execute("UPDATE families SET area=? WHERE hood=? AND fam_id=?", (area, self.home, fam))

    def test_households_away_from_home_are_in_the_rotation_by_default(self):
        self.away(4)
        r = self.rot()
        self.assertIn(4, r["order"])
        self.assertEqual(r["away_fams"], [4])
        self.assertEqual(r["away_mode"], "together")

    def test_households_away_from_home_can_be_left_out(self):
        self.away(4)
        self.store.set_hood_pref(self.home, "rotation_away", "out")
        self.play(1, 2, 3)
        r = self.rot()
        self.assertNotIn(4, r["order"])
        self.assertTrue(r["round"]["complete"], "the round finishes without the household at university")
        self.assertNotIn("away", r)

    def test_households_away_from_home_can_have_their_own_rotation(self):
        self.away(3)
        self.away(4)
        self.store.set_hood_pref(self.home, "rotation_away", "separate")
        self.play(1, 2, 3)
        r = self.rot()
        self.assertEqual(sorted(r["order"]), [1, 2])
        self.assertTrue(r["round"]["complete"], "playing a college household doesn't count in the main round")
        self.assertEqual(sorted(r["away"]["order"]), [3, 4])
        self.assertEqual(r["away"]["up_next"], 4)
        self.assertEqual(r["away"]["round"]["played"], [3])

    def test_storing_a_neighborhood_keeps_where_households_live(self):
        """End to end through the database: a freshly read neighborhood is stored and read back."""
        sims = [{"guid": "%08x" % (1000 + f), "first": n, "last": "Fam", "age": "Adult", "dead": False, "gone": False,
                 "playable": True, "gender": "Female", "career": "", "job": "", "funds": 100, "household": n,
                 "family_id": f, "skills": {}, "personality": {}, "asp_points": 0, "age_days_left": 20,
                 "turn_ons": [], "turn_offs": [], "hobbies": {}, "aspiration": "", "zodiac": "", "ltw": "", "tree": {}}
                for f, n in FAMS.items()]
        fams = [{"id": f, "name": n, "lot": 10 + f, "funds": 100, "household": True, "members": ["%08x" % (1000 + f)],
                 "lot_saved": None, "area": "university" if f == 4 else ""} for f, n in FAMS.items()]
        self.store.ingest({"id": self.home, "stamp": time.time(), "name": "Test Valley", "families": fams, "sims": sims, "rels": []})
        got = {f["id"]: f["area"] for f in self.store.hood(self.home)["families"]}
        self.assertEqual(got[4], "university")
        self.assertEqual(got[1], "")

    def test_bad_rotation_away_choice_is_refused(self):
        with self.assertRaises(ValueError):
            self.store.set_hood_pref(self.home, "rotation_away", "sometimes")

    def test_bad_skip_choices_are_refused(self):
        for bad in ["x", [{"fam": "1", "kind": "skip", "at": 1}], [{"fam": 1, "kind": "zap", "at": 1}], [{"fam": 1, "kind": "skip"}]]:
            with self.assertRaises(ValueError):
                self.store.set_hood_pref(self.home, "round_skips", bad)


class SessionSpeedTests(TempCase):
    def test_sessions_are_the_same_as_walking_every_run(self):
        """Audit D11: sessions() walked every game run for every lot save (3.4 s for four years of play). The quick
        way must give exactly what the slow way gave, overlapping runs and other copies of the game included."""
        import random
        rnd = random.Random(7)
        t0 = 1_700_000_000
        runs, k = [], t0
        for _ in range(300):
            k += rnd.randint(200, 9000)
            runs.append((k, k + rnd.randint(-50, 12000), rnd.choice([None, None, "C:/Games/A", "C:/Games/B"])))
        with self.store.conn:
            self.store.conn.executemany("INSERT INTO game_runs (start, seen, install) VALUES (?,?,?)", runs)
            for _ in range(2000):
                self.store.conn.execute("INSERT INTO plays VALUES (?,?,?)",
                                        (rnd.choice([self.home, "1~N002"]), rnd.randint(1, 6), rnd.randint(t0, k + 12000)))
        self.store.install_of_hood = lambda hood: "C:/Games/A" if hood == self.home else None
        got = self.store.sessions()

        def slow():   # sessions() as it was before 7.08
            with self.store.lock:
                events = self.store.conn.execute("SELECT hood, fam_id, stamp FROM plays ORDER BY stamp").fetchall()
                rs = self.store.conn.execute("SELECT start, seen, install FROM game_runs ORDER BY start").fetchall()

            def run_of(t, hood):
                own = self.store.install_of_hood(hood)
                for r in rs:
                    if r["start"] - 5 <= t <= r["seen"] + 180 and (own is None or r["install"] is None or r["install"] == own):
                        return r["start"]
                return None
            out, prev = [], None
            for e in events:
                run = run_of(e["stamp"], e["hood"])
                if prev and out and (prev["hood"], prev["fam_id"]) == (e["hood"], e["fam_id"]) and run is not None                         and run == run_of(prev["stamp"], prev["hood"]):
                    out[-1]["end"] = e["stamp"]
                else:
                    start = None
                    if run is not None:
                        start = run
                        if prev and run_of(prev["stamp"], prev["hood"]) == run:
                            start = max(start, prev["stamp"])
                    out.append({"hood": e["hood"], "fam": e["fam_id"], "start": start, "first": e["stamp"], "end": e["stamp"]})
                prev = e
            return out
        self.assertEqual(got, slow())
        self.assertTrue(any(s["start"] is not None for s in got) and any(s["start"] is None for s in got))


if __name__ == "__main__":
    unittest.main()


class AgeCacheTests(TempCase):
    """v6.48: the rotation's age bars are read once and again only when a save adds or changes a stats row."""

    def test_a_new_save_is_seen(self):
        def save(t, days):
            sims = [{"guid": "00000001", "first": "Ann", "last": "Alto", "age": "Adult", "dead": False, "gone": False, "playable": True,
                     "household": "Alto", "family_id": 1, "age_days_left": days, "tree": {}}]
            fams = [{"id": 1, "name": "Alto", "lot": 10, "funds": 100, "household": True, "members": ["00000001"], "lot_saved": None, "area": ""}]
            self.store.ingest({"id": self.home, "stamp": t, "name": "Test Valley", "families": fams, "sims": sims, "rels": []})
        save(1000.0, 20)
        first = self.store._age_rows(self.home)
        self.assertIs(self.store._age_rows(self.home), first, "read once")
        save(2000.0, 18)
        self.assertEqual(len(self.store._age_rows(self.home)), len(first) + 1, "the new save is in")

    def test_days_across_a_grow_up(self):
        """A child on their last day (0 left) who is a teen with 12 left: the 6 pm tick took them to -1 and they grew
        up (1 day), then the teen countdown started at 14 and dropped twice (2 days) (Part 6, research note G1)."""
        self.assertEqual(db.Store._days_between({"g": ["Child", 0]}, {"g": ["Teen", 12]}, ["g"]), 3)
        self.assertEqual(db.Store._days_between({"g": ["Adult", 20]}, {"g": ["Adult", 17]}, ["g"]), 3)
        self.assertEqual(db.Store._days_between({"g": ["Adult", 0]}, {"g": ["Adult", -1]}, ["g"]), 1, "asleep through it")
