"""The change history for details read since 6.7 (grade, college major, attraction)."""
import json
import time
import unittest

from helpers import TempCase, sim

import db


class HistoryTests(TempCase):
    def save(self, s, when):
        fams = [{"id": 1, "name": "Contrary", "lot": 11, "funds": 100, "household": True, "members": [s["guid"]],
                 "lot_saved": None, "area": ""}]
        self.store.ingest({"id": self.home, "stamp": when, "name": "Test Valley", "families": fams, "sims": [s], "rels": []})

    def logged(self):
        return {(r["field"], r["old"], r["new"]) for r in self.store.history(self.home)}

    def test_a_household_moving_house_is_logged(self):
        """8.44: only their money showed before; the lots' names at the time, and the Family Bin as nothing."""
        t = time.time()
        fam = {"id": 1, "name": "Contrary", "funds": 100, "household": True, "members": ["00000abc"], "lot_saved": None, "area": ""}
        lots = [{"id": 11, "name": "15 Main Street", "type": 0}, {"id": 12, "name": "2 Sim Lane", "type": 0}]
        states = []
        for n, lot in enumerate((11, 11, 12, 0, 99, 99)):   # (lot 99 has no name in the save)
            d = {"id": self.home, "stamp": t + 10 * n, "name": "Test Valley", "families": [dict(fam, lot=lot)], "sims": [sim()],
                 "rels": [], "lots": lots}
            states.append(json.loads(json.dumps(d)))
            self.store.ingest(d)
        want = [("15 Main Street", "2 Sim Lane"), ("2 Sim Lane", ""), ("", "a lot")]
        got = [r for r in reversed(self.store.history(self.home)) if r["field"] == "home"]
        self.assertEqual([(r["old"], r["new"]) for r in got], want)
        self.assertEqual({(r["subject"], r["label"]) for r in got}, {("family:1", "Home")})
        self.assertEqual([x for a, b in zip(states, states[1:]) for x in db.diff_snapshots(a, b)],
                         [("family:1", "home", *w) for w in want], "old copies say the same")

    def test_a_household_first_seen_isnt_a_move(self):
        t = time.time()
        self.save(sim(), t)
        fam = {"id": 2, "name": "New", "lot": 12, "funds": 1, "household": True, "members": [], "lot_saved": None, "area": ""}
        self.store.ingest({"id": self.home, "stamp": t + 10, "name": "Test Valley", "families": [fam], "sims": [sim()], "rels": []})
        self.assertNotIn("home", {f for f, _, _ in self.logged()})

    def test_first_save_after_updating_logs_nothing_new(self):
        t = time.time()
        self.save(sim(), t)                                                  # saved by tracker 6.6
        self.save(sim(grade="B", attracted_to=""), t + 10)                   # first read by 6.7
        fields = {f for f, _, _ in self.logged()}
        self.assertNotIn("grade", fields)
        self.assertNotIn("attracted_to", fields)

    def memories_logged(self, when=None):
        return sorted((r["old"], r["new"]) for r in self.store.history(self.home)
                      if r["field"] == "memory" and (when is None or r["stamp"] == when))

    def test_new_memories_are_logged(self):
        """v6.76: each memory a Sim didn't have at the last save goes into their History, with that save's time."""
        t = time.time()
        promo = ["Wealth - Career - Promotion", ""]
        self.save(sim(memories=[promo]), t)
        self.save(sim(memories=[promo, ["Family - Social Worker", "0000a009"], promo]), t + 10)
        self.assertEqual(self.memories_logged(t + 10), [("Family - Social Worker", "0000a009"), ("Wealth - Career - Promotion", "")])
        self.assertEqual(self.store.history(self.home)[0]["label"], "Memory")

    def test_first_reading_logs_no_memories(self):
        t = time.time()
        self.save(sim(memories=[["Wealth - Career - Promotion", ""]] * 50), t)
        self.assertEqual(self.memories_logged(), [])
        baby = sim(guid="00000abd", first="Ada", memories=[["Family - Social Worker", ""]])
        fams = [{"id": 1, "name": "Contrary", "lot": 11, "funds": 100, "household": True, "members": ["00000abc", "00000abd"],
                 "lot_saved": None, "area": ""}]
        self.store.ingest({"id": self.home, "stamp": t + 10, "name": "Test Valley", "families": fams,
                           "sims": [sim(memories=[["Wealth - Career - Promotion", ""]] * 50), baby], "rels": []})
        self.assertEqual(self.memories_logged(), [])   # a Sim new in this save: their memories aren't news

    def test_first_save_after_updating_logs_no_memories(self):
        t = time.time()
        self.save(sim(), t)                                             # stored before memories were read
        self.save(sim(memories=[["Family - Social Worker", ""]]), t + 10)
        self.assertEqual(self.memories_logged(), [])

    def test_memory_window_slide(self):
        """The save reader keeps each Sim's latest 60: the oldest dropping off isn't news, a new one is."""
        t = time.time()
        old = [[f"Memory {i}", ""] for i in range(60)]
        self.save(sim(memories=old), t)
        self.save(sim(memories=old[1:] + [["Memory 0", ""]]), t + 10)   # the same kind again, as a new memory
        self.assertEqual(self.memories_logged(t + 10), [("Memory 0", "")])

    def test_real_changes_are_logged(self):
        t = time.time()
        self.save(sim(grade="B", attracted_to=""), t)
        self.save(sim(grade="C", attracted_to="Women"), t + 10)
        got = self.logged()
        self.assertIn(("grade", "B", "C"), got)
        self.assertIn(("attracted_to", "", "Women"), got)

    def test_a_name_that_couldnt_be_read_isnt_logged_as_a_change(self):
        """Audit 20 Dec: a character file that couldn't be read this time gave a blank name, logged as a change and back."""
        t = time.time()
        self.save(sim(), t)
        self.save(sim(first="", last=""), t + 10)
        self.assertFalse({k for k in self.logged() if k[0] in ("first", "last")})
        self.assertEqual([(x["first"], x["last"]) for x in self.store.hood(self.home)["sims"]], [("Rick", "Contrary")])

    def test_growing_up_out_of_school_is_not_a_grade_change(self):
        t = time.time()
        self.save(sim(grade="A", attracted_to="Women"), t)
        self.save(sim(age="Young Adult", attracted_to="Women", major="Undeclared"), t + 10)
        self.save(sim(age="Young Adult", attracted_to="Women", major="Biology"), t + 20)
        got = self.logged()
        self.assertFalse(any(f == "grade" for f, _, _ in got))
        self.assertIn(("major", "Undeclared", "Biology"), got)


    def saves(self, *readings):
        for when, sims in readings:
            fams = [{"id": 1, "name": "Contrary", "lot": 11, "funds": 100, "household": True,
                     "members": [s["guid"] for s in sims if s.get("household")], "lot_saved": None, "area": ""}]
            self.store.ingest({"id": self.home, "stamp": when, "name": "Test Valley", "families": fams, "sims": sims, "rels": []})

    def test_a_death_isnt_also_a_break_up_or_a_move(self):
        """Part 6 (Legacy, 11 Dec 2026): a Sim who dies loses their partner and household in the same save."""
        t = time.time()
        wife = sim(guid="00000abd", first="Mary", age="Adult", partner="Rick Contrary")
        self.saves((t, [sim(age="Adult", partner="Mary Contrary"), wife]),
                   (t + 10, [sim(age="Adult", partner="Mary Contrary"), dict(wife, partner="Rick Contrary", household="Contrary")]),
                   (t + 20, [sim(age="Adult", partner=""), dict(wife, dead=True, partner="", household="")]))
        mary = {(r["field"], r["old"], r["new"]) for r in self.store.history(self.home, "00000abd")}
        self.assertEqual(mary, {("dead", "", "Yes")})
        self.assertIn(("partner", "Mary Contrary", ""), self.logged())   # the one left behind is still told

    def test_a_new_baby_is_marked(self):
        t = time.time()
        twins = [sim(guid="00000ab%d" % i, first="Twin%d" % i, age="Baby") for i in (1, 2)]
        self.saves((t, [sim(age="Adult")]), (t + 10, [sim(age="Adult")] + twins),
                   (t + 20, [sim(age="Adult"), dict(twins[0], age="Toddler"), twins[1]]),
                   (t + 30, [sim(age="Adult"), dict(twins[0], age="Toddler"), twins[1], sim(guid="00000ac0", first="Kid", age="Child")]))
        news = {r["subject"]: r.get("baby", False) for r in self.store.history(self.home) if r["field"] == "new"}
        self.assertEqual(news, {"00000ab1": True, "00000ab2": True, "00000ac0": False})


if __name__ == "__main__":
    unittest.main()
