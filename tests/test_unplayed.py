"""Changes nobody played (plan Part 1, C1/C2): changes to a household whose lot the game didn't save are marked, a
birth or a life-stage change there is remembered for the neighbourhood (only a mod such as story progression can
do that), and from then on such births aren't scored as the player's, unless the owner turns that off."""
from helpers import TempCase


def sim(guid, first, fam, age="Adult", **extra):
    s = {"guid": guid, "first": first, "last": "Alto" if fam == 1 else "Bell", "age": age, "dead": False, "gone": False,
         "playable": True, "gender": "Female", "career": "", "job": "", "household": "Alto" if fam == 1 else "Bell",
         "family_id": fam, "aspiration": "", "ltw": "", "tree": {}}
    s.update(extra)
    return s


class Unplayed(TempCase):
    def setUp(self):
        super().setUp()
        self.lots = {1: 100.0, 2: 100.0}
        self.sims = [sim("00000001", "Ann", 1), sim("00000002", "Bea", 2)]

    def save(self, t, played=(), lots=None):
        for f in played:
            self.lots[f] = t
        fams = [{"id": f, "name": "Alto" if f == 1 else "Bell", "lot": (lots or {}).get(f, 10 * f), "funds": 100, "household": True,
                 "members": [s["guid"] for s in self.sims if s["family_id"] == f], "lot_saved": self.lots[f], "area": ""}
                for f in (1, 2)]
        self.store.ingest({"id": self.home, "stamp": t, "name": "Test Valley", "families": fams, "sims": [dict(s) for s in self.sims], "rels": []})

    def rows(self):
        with self.store.lock:
            return {(r["subject"], r["field"]): r["offscreen"] for r in self.store.conn.execute(
                "SELECT subject, field, offscreen FROM changes WHERE hood=? AND source='save'", (self.home,))}

    def seen(self):
        return self.store.hood_prefs(self.home).get("offscreen_seen")

    def test_a_played_household_is_never_marked(self):
        self.save(1000.0)
        self.sims.append(sim("00000003", "Cat", 1, age="Baby"))
        self.sims[0]["age"] = "Elder"
        self.save(2000.0, played=[1])
        self.assertEqual(self.rows(), {("00000003", "new"): 0, ("00000001", "age"): 0})
        self.assertIsNone(self.seen())
        self.assertEqual([r["field"] for r in self.store.challenge_rows(self.home)], ["new"])

    def test_an_unplayed_household_that_ages_and_has_a_baby(self):
        self.save(1000.0)
        self.sims.append(sim("00000003", "Cat", 2, age="Baby"))
        self.sims[1]["age"] = "Elder"
        self.save(2000.0, played=[1])
        self.assertEqual(self.rows(), {("00000003", "new"): 1, ("00000002", "age"): 1})
        self.assertEqual(self.seen(), 2000.0)
        self.assertEqual(self.store.challenge_rows(self.home), [], "the off-screen birth isn't the player's")
        self.assertNotIn("offscreen_seen", self.store.hood(self.home)["prefs"], "a tracker flag, not a setting")
        self.assertEqual(self.store.hood(self.home)["offscreen_seen"], 2000.0, "but the page is told")
        self.store.set_hood_pref(self.home, "offscreen_changes", "off")
        self.assertEqual([r["subject"] for r in self.store.challenge_rows(self.home)], ["00000003"], "turned off: scored as before")
        with self.assertRaises(ValueError):
            self.store.set_hood_pref(self.home, "offscreen_changes", "on")

    def test_a_visitor_dying_is_marked_but_not_remembered(self):
        self.save(1000.0)
        self.sims[1]["dead"] = True
        self.save(2000.0, played=[1])
        self.assertEqual(self.rows(), {("00000002", "dead"): 1})
        self.assertIsNone(self.seen(), "the unmodded game can do this")
        self.assertEqual(len(self.store.challenge_rows(self.home)), 1)

    def test_a_household_that_moved_counts_as_played(self):
        self.save(1000.0)
        self.sims.append(sim("00000003", "Cat", 2, age="Baby"))
        self.save(2000.0, played=[1], lots={2: 30})
        self.assertEqual(self.rows(), {("family:2", "home"): 0, ("00000003", "new"): 0})
        self.assertIsNone(self.seen())

    def test_a_household_whose_lot_file_isnt_seen_is_never_marked(self):
        self.lots[2] = None
        self.save(1000.0)
        self.sims.append(sim("00000003", "Cat", 2, age="Baby"))
        self.save(2000.0, played=[1])
        self.assertEqual(self.rows(), {("00000003", "new"): 0})
        self.assertIsNone(self.seen())

    def test_the_first_read_marks_nothing(self):
        self.save(1000.0, played=[1])
        self.assertEqual(self.rows(), {})


class SharedLot(TempCase):
    """C4: two households on one lot are both kept; map states saved before 6.96 still read the same."""

    def test_both_households_are_kept_and_old_states_still_read(self):
        import hoodmap
        fams = [{"id": 1, "name": "Alto", "lot": 10, "household": True, "members": ["a"]},
                {"id": 2, "name": "Bell", "lot": 10, "household": True, "members": ["b"]},
                {"id": 3, "name": "Cole", "lot": 20, "household": True, "members": ["c"]}]
        st = hoodmap.state_from_data({"families": fams, "lots": []})
        self.assertEqual(st["homes"], {"10": [1, "Alto", ["a"]], "20": [3, "Cole", ["c"]]}, "the first stays where it always was")
        self.assertEqual(st["homes_more"], {"10": [[2, "Bell", ["b"]]]})
        self.assertNotIn("homes_more", hoodmap.state_from_data({"families": fams[:1], "lots": []}), "only there when needed")
        old = {"stamp": 1, "lots": {}, "homes": {"10": [1, "Alto", ["a"]]}}
        later = dict(st, stamp=2)
        gone = {"stamp": 3, "lots": {}, "homes": {"10": [2, "Bell", ["b"]]}}
        got = hoodmap.periods([old, later, gone], 10)
        self.assertEqual([(p["fam"], p["from"], p["to"]) for p in got], [(1, 1, 3), (2, 2, None)])
        self.assertEqual([(p["fam"], p["from"], p["to"]) for p in hoodmap.periods([old, gone], 10)], [(1, 1, 3), (2, 3, None)],
                         "one household at a time: as before")
