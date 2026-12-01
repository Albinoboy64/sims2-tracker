"""The change history for details read since 6.7 (grade, college major, attraction)."""
import time
import unittest

from helpers import TempCase


def sim(**extra):
    s = {"guid": "00000abc", "first": "Rick", "last": "Contrary", "age": "Teen", "dead": False, "gone": False,
         "playable": True, "gender": "Male", "career": "", "job": "", "funds": 100, "household": "Contrary",
         "family_id": 1, "skills": {}, "personality": {}, "asp_points": 0, "age_days_left": 5, "turn_ons": [],
         "turn_offs": [], "hobbies": {}, "aspiration": "", "zodiac": "", "ltw": "", "tree": {}}
    s.update(extra)
    return s


class HistoryTests(TempCase):
    def save(self, s, when):
        fams = [{"id": 1, "name": "Contrary", "lot": 11, "funds": 100, "household": True, "members": [s["guid"]],
                 "lot_saved": None, "area": ""}]
        self.store.ingest({"id": self.home, "stamp": when, "name": "Test Valley", "families": fams, "sims": [s], "rels": []})

    def logged(self):
        return {(r["field"], r["old"], r["new"]) for r in self.store.history(self.home)}

    def test_first_save_after_updating_logs_nothing_new(self):
        t = time.time()
        self.save(sim(), t)                                                  # saved by tracker 6.6
        self.save(sim(grade="B", attracted_to=""), t + 10)                   # first read by 6.7
        fields = {f for f, _, _ in self.logged()}
        self.assertNotIn("grade", fields)
        self.assertNotIn("attracted_to", fields)

    def test_real_changes_are_logged(self):
        t = time.time()
        self.save(sim(grade="B", attracted_to=""), t)
        self.save(sim(grade="C", attracted_to="Women"), t + 10)
        got = self.logged()
        self.assertIn(("grade", "B", "C"), got)
        self.assertIn(("attracted_to", "", "Women"), got)

    def test_growing_up_out_of_school_is_not_a_grade_change(self):
        t = time.time()
        self.save(sim(grade="A", attracted_to="Women"), t)
        self.save(sim(age="Young Adult", attracted_to="Women", major="Undeclared"), t + 10)
        self.save(sim(age="Young Adult", attracted_to="Women", major="Biology"), t + 20)
        got = self.logged()
        self.assertFalse(any(f == "grade" for f, _, _ in got))
        self.assertIn(("major", "Undeclared", "Biology"), got)


if __name__ == "__main__":
    unittest.main()
