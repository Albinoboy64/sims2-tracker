"""v6.86: a Sim's goal is a goal item in their household's challenge. Setting, changing and removing one, the time it
comes true, scores that don't move, and the one-off move of the old custom goals (townies' goals become notes)."""
import json
import time
import unittest

from helpers import TempCase, sim
import challenges as ch  # noqa: E402
import db  # noqa: E402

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

    def test_a_goal_is_kept_on_its_own_and_comes_true_at_a_save(self):
        """8.37 (interface item 16): a first goal starts a goals holder, not a Custom challenge."""
        self.save()
        self.assertIsNone(self.store.set_goal(self.home, RICK, "Grow up", {"kind": "age", "age": "Young Adult"}))
        [c] = self.chals()
        self.assertEqual((c["fam_id"], c["data"]["preset"], c["ended"]), (1, "goals", None))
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

    def test_a_challenge_started_later_takes_the_goals_in(self):
        self.save()
        self.store.set_goal(self.home, RICK, "Get married", {"kind": "married"})
        self.store.set_goal(self.home, OPAL, "Paint", {"kind": "manual", "done": True})
        met = self.store.goals(self.home)[OPAL][0]["achieved_at"]
        self.assertIsNotNone(met)
        data = ch.validate(ch.new_challenge(1, "core", RICK, 1.0))
        self.assertTrue(self.store.start_challenge(self.home, "c0ffee00", 1, json.dumps(data)), "goals don't block a challenge")
        [c] = self.chals()
        self.assertEqual((c["id"], c["data"]["preset"]), ("c0ffee00", "core"))
        self.assertEqual(sorted(i["label"] for i in c["data"]["items"] if i["kind"] == "sim_goal"), ["Get married", "Paint"])
        self.assertEqual(self.store.goals(self.home)[OPAL][0]["achieved_at"], met, "a goal that came true stays true")
        self.assertFalse(self.store.start_challenge(self.home, "c0ffee01", 1, json.dumps(data)), "a real challenge still blocks a second")

    def test_finishing_or_deleting_a_challenge_keeps_the_goals(self):
        self.save()
        data = ch.validate(ch.new_challenge(1, "custom", None, 1.0))
        self.store.start_challenge(self.home, "c0ffee00", 1, json.dumps(data))
        self.store.set_goal(self.home, RICK, "Get married", {"kind": "married"})
        self.store.end_challenge(self.home, "c0ffee00", 5.0)
        g = self.store.goals(self.home)[RICK]
        self.assertEqual([(x["title"], x["ended"]) for x in g], [("Get married", None)], "still a running goal")
        ended = next(c for c in self.chals() if c["id"] == "c0ffee00")
        self.assertEqual((ended["ended"], ended["data"]["ended"], ended["data"]["items"]), (5.0, 5.0, []))
        self.store.start_challenge(self.home, "c0ffee01", 1, json.dumps(data))
        self.store.delete_challenge(self.home, "c0ffee01")
        self.assertEqual([x["title"] for x in self.store.goals(self.home)[RICK]], ["Get married"], "deleting keeps them too")
        self.assertEqual([c["data"]["preset"] for c in self.chals() if c["ended"] is None], ["goals"])

    def test_a_goals_holder_holds_only_goals(self):
        h = ch.new_goals(1, 1.0)
        ch.validate(h)
        for bad in (dict(h, founder=RICK), dict(h, ended=2.0), dict(h, items=[{"id": "00000001", "kind": "manual_count"}])):
            with self.assertRaises(ValueError):
                ch.validate(bad)
        with self.assertRaises(ValueError):
            ch.new_challenge(1, "goals", None, 1.0)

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

    def test_a_goal_saved_unchanged_is_not_told_again(self):
        """(427) An edit is one line with what it was; pressing Save on the same goal is none."""
        self.save()
        self.store.set_goal(self.home, RICK, "Paint", {"kind": "funds", "amount": 5000})
        item = json.loads(self.store.conn.execute("SELECT data FROM challenges").fetchone()["data"])["items"][-1]["id"]
        told = lambda: [(r["old"], r["new"]) for r in self.store.conn.execute("SELECT old, new FROM changes WHERE field='custom_ltw' ORDER BY id")]   # noqa: E731
        self.store.set_goal(self.home, RICK, "Paint", {"kind": "funds", "amount": 5000}, item)
        self.assertEqual(told(), [("", "Paint")])
        self.store.set_goal(self.home, RICK, "Paint more", {"kind": "funds", "amount": 5000}, item)
        self.assertEqual(told()[1:], [("Paint", "Paint more")])

    def test_ticking_a_goal_done_isnt_a_change_to_it(self):
        """(618) "Custom goal changed" came just before "Reached their goal"."""
        self.save()
        self.store.set_goal(self.home, RICK, "Be happy", {"kind": "manual"})
        item = json.loads(self.store.conn.execute("SELECT data FROM challenges").fetchone()["data"])["items"][-1]["id"]
        self.store.set_goal(self.home, RICK, "Be happy", {"kind": "manual", "done": True}, item)
        fields = [r["field"] for r in self.store.conn.execute("SELECT field FROM changes WHERE subject=? ORDER BY id", (RICK,))]
        self.assertEqual(fields.count("custom_ltw"), 1, fields)
        self.assertTrue(self.store.goals(self.home)[RICK][-1]["achieved_at"])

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


class GoalsHoldersTests(TempCase):
    """8.37: Custom challenges a first goal started become goals holders, once."""
    def test_goal_only_custom_challenges_become_holders(self):
        GoalTests.save(self)
        goal = ch.sim_goal_item("00000001", RICK, "Grow up", {"kind": "manual", "done": True})
        running = dict(ch.new_challenge(1, "custom", None, 1.0), items=[goal])
        finished = dict(ch.new_challenge(2, "custom", None, 1.0), items=[dict(goal, label="Be rich")], met={"00000001": 3.0})
        mine = dict(ch.new_challenge(3, "custom", None, 1.0), items=[goal], manual={"00000001": 2})
        c = self.store.conn
        for cid, fam, ended, d in (("aaaa0001", 1, None, running), ("aaaa0002", 2, 4.0, finished), ("aaaa0003", 3, None, mine)):
            c.execute("INSERT INTO challenges VALUES (?,?,?,?,?,?)", (self.home, cid, fam, 1.0, ended, json.dumps(dict(d, ended=ended))))
        c.execute("DELETE FROM settings WHERE key='goals_holders'")
        c.commit()
        store = db.Store(self.store.path)
        try:
            rows = {r["fam_id"]: (r["id"], r["ended"], json.loads(r["data"])) for r in store.challenges(self.home)}
            self.assertEqual(rows[1][2]["preset"], "goals")
            self.assertIsNone(rows[2][1], "a finished one's goals are running again")
            self.assertEqual((rows[2][2]["preset"], [i["label"] for i in rows[2][2]["items"]]), ("goals", ["Be rich"]))
            self.assertEqual(list(rows[2][2]["met"].values()), [3.0])
            self.assertEqual(rows[3][2]["preset"], "custom", "one the player kept counts in stays a challenge")
            self.assertEqual(len(store.challenges(self.home)), 3)
        finally:
            store.conn.close()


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
