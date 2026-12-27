"""A suggested load order (loadorder.py): the fewest renames that make each clash go the way the player wants."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)
import loadorder  # noqa: E402

H = "Hair\\b.package"


def order(files, renames):
    """The reading order after the renames."""
    new = dict(renames)
    return sorted((new.get(f, f) for f in files), key=loadorder.key)


class Key(unittest.TestCase):
    def test_the_order_windows_lists_files_in(self):
        """NTFS compares names in capitals, so _ [ and ~ come after the letters; a folder counts at its own name's
        place and its files follow it; numbers aren't read as numbers (G8 follow-up 2)."""
        names = ["[x] hair.package", "Mod_A.package", "x hair.package", "AB.package", "aa.package", "ModA.package",
                 "aa\\b.package", "mod9.package", "mod10.package", "~last.package", "z_a.package", "zz_a.package"]
        self.assertEqual(sorted(names, key=loadorder.key),
                         ["aa\\b.package", "aa.package", "AB.package", "mod10.package", "mod9.package", "ModA.package",
                          "Mod_A.package", "x hair.package", "zz_a.package", "z_a.package", "[x] hair.package",
                          "~last.package"])   # ([ comes after Z too)

    def test_load_last_beats_names_in_brackets(self):
        """Creator tags such as [Pfeil] sort after every z_ name: Load last then puts ~ in front as well."""
        self.assertEqual(loadorder.later_name("hair.package", ["[Pfeil] hair.package"]), "~z_hair.package")
        self.assertEqual(loadorder.later_name("hair.package", ["zebra.package"]), "z_hair.package")
        self.assertEqual(loadorder.key("A/b.package"), loadorder.key("a\\B.PACKAGE"))
        self.assertEqual(loadorder.key("straße.package"), ("STRAßE.PACKAGE",), "one letter stays one letter")


class Plan(unittest.TestCase):
    def test_nothing_to_do_when_every_clash_goes_the_right_way(self):
        p = loadorder.plan([{"files": ["a.package", "b.package"], "win": "b.package", "chosen": True}])
        self.assertEqual(p["renames"], [])
        self.assertEqual(p["clashes"][0]["state"], "ok")

    def test_unchosen_clashes_keep_todays_winner(self):
        p = loadorder.plan([{"files": ["a.package", "b.package"]}, {"files": ["c.package", "d.package"], "win": None}])
        self.assertEqual(p["renames"], [])
        self.assertEqual([c["win_after"] for c in p["clashes"]], ["b.package", "d.package"])

    def test_one_choice_one_rename(self):
        p = loadorder.plan([{"files": ["a.package", H], "win": "a.package", "chosen": True}])
        self.assertEqual(p["renames"], [["a.package", "z_a.package"]])
        self.assertEqual(p["clashes"][0], {"win_now": H, "win_after": "a.package", "state": "fixed"})

    def test_a_file_that_moves_takes_what_must_beat_it_along(self):
        """c must beat a (today's winner, kept); the player wants a over b, so a moves, and c has to move after it."""
        clashes = [{"files": ["a.package", "c.package"]},                                    # c wins today, unchosen
                   {"files": ["a.package", "b.package"], "win": "a.package", "chosen": True}]
        p = loadorder.plan(clashes)
        self.assertEqual([r[0] for r in p["renames"]], ["a.package", "c.package"])
        after = order(["a.package", "b.package", "c.package"], p["renames"])
        self.assertLess(after.index("z_a.package"), after.index(dict(p["renames"])["c.package"]))
        self.assertGreater(after.index("z_a.package"), after.index("b.package"))
        self.assertEqual([c["state"] for c in p["clashes"]], ["ok", "fixed"])

    def test_opposite_choices_between_the_same_files_are_stuck(self):
        clashes = [{"files": ["a.package", "b.package"], "win": "a.package", "chosen": True},
                   {"files": ["a.package", "b.package"], "win": "b.package", "chosen": True}]
        p = loadorder.plan(clashes)
        self.assertEqual([c["state"] for c in p["clashes"]], ["fixed", "stuck"])
        self.assertEqual(p["renames"], [["a.package", "z_a.package"]])

    def test_a_circle_of_choices_is_stuck_but_the_rest_still_works(self):
        clashes = [{"files": ["a.package", "b.package"], "win": "b.package", "chosen": True},
                   {"files": ["b.package", "c.package"], "win": "c.package", "chosen": True},
                   {"files": ["a.package", "c.package"], "win": "a.package", "chosen": True},
                   {"files": ["d.package", "e.package"], "win": "d.package", "chosen": True}]
        p = loadorder.plan(clashes)
        self.assertEqual([c["state"] for c in p["clashes"]], ["ok", "ok", "stuck", "fixed"])
        self.assertEqual(p["renames"], [["d.package", "z_d.package"]])

    def test_a_choice_beats_todays_winner_elsewhere_and_says_so(self):
        """Unchosen: b beats a today. Chosen elsewhere: a over b (another part). The choice holds; the other flips."""
        clashes = [{"files": ["a.package", "b.package"]},
                   {"files": ["a.package", "b.package"], "win": "a.package", "chosen": True}]
        p = loadorder.plan(clashes)
        self.assertEqual([c["state"] for c in p["clashes"]], ["changed", "fixed"])
        self.assertEqual(p["clashes"][0]["win_after"], "a.package")

    def test_three_files_and_folders(self):
        files = ["Hacks\\x.package", "Hair\\y.package", "zzz Mods\\w.package"]
        p = loadorder.plan([{"files": files, "win": "Hair\\y.package", "chosen": True}])
        self.assertEqual(p["renames"], [["Hair\\y.package", "z_y.package"]])   # (_ comes after the letters: "z_" after "zzz ")
        self.assertEqual(order(files, p["renames"])[-1], "z_y.package")

    def test_every_rule_holds_on_a_tangle(self):
        import random
        rnd = random.Random(4)
        for _ in range(200):
            names = [f"{rnd.choice(['', 'A\\', 'z\\'])}{c}.package" for c in "abcdefg"]
            clashes = []
            for _ in range(rnd.randint(1, 6)):
                fs = rnd.sample(names, rnd.randint(2, 3))
                clashes.append({"files": fs, "win": rnd.choice(fs), "chosen": rnd.random() < 0.6})
            p = loadorder.plan(clashes)
            new = dict(p["renames"])
            self.assertEqual(len(set(new.values())), len(new), "two files got the same name")
            for c, got in zip(clashes, p["clashes"]):
                last = max(c["files"], key=lambda f: loadorder.key(new.get(f, f)))
                self.assertEqual(got["win_after"], last)
                if got["state"] in ("ok", "fixed") and (c["chosen"] or got["state"] == "fixed"):
                    self.assertEqual(last, c["win"] if c["chosen"] else got["win_now"])
                if not c["chosen"] and got["state"] == "ok":
                    self.assertEqual(last, got["win_now"], "an unchosen clash changed winner without saying so")

    def test_names_that_are_taken_are_skipped(self):
        p = loadorder.plan([{"files": ["a.package", "b.package"], "win": "a.package", "chosen": True}],
                           exists=lambda r: r == "z_a.package")
        self.assertEqual(p["renames"], [["a.package", "z_z_a.package"]])


if __name__ == "__main__":
    unittest.main()
