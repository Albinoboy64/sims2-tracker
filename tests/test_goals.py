"""v6.86: a Sim's goal is a goal item in their household's challenge. Setting, changing and removing one, the time it
comes true, scores that don't move, and the one-off move of the old custom goals (townies' goals become notes)."""
import json
import time
import unittest

from helpers import TempCase  # noqa: I001  (first: it puts the tracker's folder on the path)
import challenges as ch  # noqa: E402
import db  # noqa: E402
from test_history import sim  # noqa: E402

RICK, OPAL, TOWNIE = "00000abc", "00000abd", "00000f00"


class GoalTests(TempCase):
    def save(self, when=None, **rick):
        fams = [{"id": 1, "name": "Contrary", "lot": 11, "funds": 100, "household": True, "members": [RICK, OPAL],
                 "lot_saved": None, "area": ""}]
        sims = [sim(**rick), sim(guid=OPAL, first="Opal", age="Adult"),
                sim(guid=TOWNIE, first="Tina", last="Townie", family_id=None, household="", playable=False)]
        self.store.ingest({"id": self.home, "stamp": when or time.time(), "name": "Test Valley", "families": fams,
                           "sims": sims, "rels": []})

    def chals(self):
        return [dict(r, data=json.loads(r["data"])) for r in self.store.challenges(self.home)]

    def test_a_goal_starts_a_custom_challenge_and_comes_true_at_a_save(self):
        self.save()
        self.assertIsNone(self.store.set_goal(self.home, RICK, "Grow up", {"kind": "age", "age": "Young Adult"}))
        [c] = self.chals()
        self.assertEqual((c["fam_id"], c["data"]["preset"], c["ended"]), (1, "custom", None))
        [it] = c["data"]["items"]
        self.assertEqual((it["kind"], it["mode"], it["points"], it["label"], it["opts"]["sim"]), ("sim_goal", "goal", 0, "Grow up", RICK))
        g = self.store.goals(self.home)[RICK]
        self.assertEqual((len(g), g[0]["title"], g[0]["achieved_at"]), (1, "Grow up", None))
        t = time.time() + 50
        self.save(t, age="Young Adult")
        self.assertEqual(self.store.goals(self.home)[RICK][0]["achieved_at"], t)
        self.assertIn(("goal", "Grow up"), {(r["field"], r["new"]) for r in self.store.history(self.home)})
        self.save(t + 50, age="Young Adult")
        self.assertEqual(self.store.goals(self.home)[RICK][0]["achieved_at"], t, "the first time is kept")

    def test_a_goal_joins_the_running_challenge_without_changing_its_score(self):
        self.save()
        data = ch.validate(ch.new_challenge(1, "advanced", None, 1.0))
        self.store.start_challenge(self.home, "c0ffee00", 1, json.dumps(data))
        ctx = ch.Ctx(sims={}, changes=[], families=[{"id": 1, "name": "Contrary", "members": [], "household": True}], notes={}, packs=0, now=2.0)
        before = ch.score(ctx, data)
        self.assertIsNone(self.store.set_goal(self.home, RICK, "Get married", {"kind": "married"}))
        [c] = self.chals()
        self.assertEqual(c["id"], "c0ffee00", "no second challenge")
        after = ch.score(ctx, ch.validate(c["data"]))
        self.assertEqual((after["total"], after["max"]), (before["total"], before["max"]))

    def test_change_tick_and_remove(self):
        self.save()
        self.store.set_goal(self.home, RICK, "Paint a lot", {"kind": "manual"})
        item = self.store.goals(self.home)[RICK][0]["item"]
        self.assertIsNone(self.store.set_goal(self.home, RICK, "Paint a masterpiece", {"kind": "manual", "done": True}, item))
        g = self.store.goals(self.home)[RICK][0]
        self.assertEqual((g["title"], g["achieved_at"] is not None), ("Paint a masterpiece", True))
        self.assertIsNone(self.store.set_goal(self.home, RICK, "", {"kind": "manual"}, item))
        self.assertNotIn(RICK, self.store.goals(self.home))
        self.assertEqual(self.store.set_goal(self.home, RICK, "", {"kind": "manual"}, item), "That goal isn't there any more.")

    def test_no_household_no_goal(self):
        self.save()
        err = self.store.set_goal(self.home, TOWNIE, "Find love", {"kind": "married"})
        self.assertIn("note", err)
        self.assertEqual(self.chals(), [])

    def test_bad_rules_are_refused(self):
        for bad in ({"kind": "fly"}, {"kind": "career_level", "career": "Science", "level": "ten"}, {"kind": "age", "age": "Ancient"}, "x"):
            with self.assertRaises(ValueError, msg=str(bad)):
                ch._rule(bad, "The goal")
        self.assertEqual(ch._rule({"kind": "funds", "amount": 5000, "extra": 1}, "g"), {"kind": "funds", "amount": 5000})


class MoveOldGoalsTests(TempCase):
    def test_old_goals_move_over_once(self):
        GoalTests.save(self)
        now = time.time()
        c = self.store.conn
        c.execute("INSERT INTO goals VALUES (?,?,?,?,?,?)", (self.home, RICK, "Top of Science", json.dumps({"kind": "career_level", "career": "Science", "level": 10}), now, None))
        c.execute("INSERT INTO goals VALUES (?,?,?,?,?,?)", (self.home, OPAL, "Be rich", json.dumps({"kind": "funds", "amount": 1000}), now, now - 100))
        c.execute("INSERT INTO goals VALUES (?,?,?,?,?,?)", (self.home, TOWNIE, "Find love", json.dumps({"kind": "married"}), now, None))
        c.execute("DELETE FROM settings WHERE key='goals_in_challenges'")
        c.commit()
        store = db.Store(self.store.path)
        try:
            goals = store.goals(self.home)
            self.assertEqual({g: [x["title"] for x in v] for g, v in goals.items()}, {RICK: ["Top of Science"], OPAL: ["Be rich"]})
            self.assertEqual(goals[OPAL][0]["achieved_at"], now - 100, "the time it came true is kept")
            self.assertEqual(goals[RICK][0]["rule"], {"kind": "career_level", "career": "Science", "level": 10})
            self.assertEqual(len(store.challenges(self.home)), 1, "both goals in one Custom challenge")
            notes = [n["text"] for n in store.journal(self.home).get(TOWNIE, [])]
            self.assertEqual(notes, ["Old goal: Find love"])
            self.assertEqual(store.conn.execute("SELECT COUNT(*) FROM goals").fetchone()[0], 3, "the old table stays for going back")
            store._migrate_goals()
            self.assertEqual(len(store.goals(self.home)[RICK]), 1, "moved once")
        finally:
            store.conn.close()

    def test_a_goal_no_challenge_can_take_is_kept_as_a_note(self):
        """Audit DB3: a goal its household's challenge couldn't take was dropped without a word."""
        GoalTests.save(self)
        now = time.time()
        c = self.store.conn
        c.execute("INSERT INTO goals VALUES (?,?,?,?,?,?)", (self.home, RICK, "Top of Science", json.dumps({"kind": "manual"}), now, None))
        c.execute("DELETE FROM settings WHERE key='goals_in_challenges'")
        c.commit()
        real = ch.validate

        def refuse(data):
            raise ValueError("full")
        ch.validate = refuse
        try:
            store = db.Store(self.store.path)
        finally:
            ch.validate = real
        try:
            self.assertEqual([n["text"] for n in store.journal(self.home).get(RICK, [])], ["Old goal: Top of Science"])
        finally:
            store.conn.close()


if __name__ == "__main__":
    unittest.main()
