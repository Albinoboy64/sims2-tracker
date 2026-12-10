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

    def turn_record(self, ver, length=0x1E0):
        d = bytearray(max(length, 0x1E0))
        struct.pack_into("<I", d, 4, ver)
        struct.pack_into("<H", d, S.O_TURN_ON, 1 << 3)         # Fitness (low half)
        struct.pack_into("<H", d, S.O_TURN_ON + 2, 1 << 10)    # Great Cook (bit 26: high half)
        struct.pack_into("<H", d, S.O_TURN_OFF, 1 << 10)       # Makeup
        return bytes(d[:length])

    def test_turn_ons_whichever_pack_wrote_the_save(self):
        # Nightlife (0x29) onwards, e.g. Pets 0x2C, Free Time 0x33, Apartment Life 0x36: same place
        for ver in (0x29, 0x2C, 0x33, 0x36):
            d = self.turn_record(ver)
            self.assertEqual(S._turns(d, ver, S.O_TURN_OFF), ["Makeup"], hex(ver))
            self.assertEqual(S._turns(d, ver, S.O_TURN_ON), ["Fitness", "Great Cook"], hex(ver))

    def test_no_turn_ons_before_nightlife(self):
        for ver in (0x20, 0x22):   # base game, University
            self.assertEqual(S._turns(self.turn_record(ver), ver, S.O_TURN_OFF), [], hex(ver))

    def test_short_records_are_safe(self):
        self.assertEqual(S._turns(self.turn_record(0x33, length=0x170), 0x33, S.O_TURN_OFF), [])
        self.assertEqual(S.hobby_levels(b"\0" * 0x100, 0x33), {})

    def test_college_students_are_young_adults(self):
        d = bytearray(0x1E0)
        struct.pack_into("<I", d, 4, 0x36)
        struct.pack_into("<H", d, S.O_AGE, 0x13)                 # the game's Adult code
        self.assertEqual(S.life_stage(bytes(d), 0x36), "Adult")
        struct.pack_into("<H", d, S.O_AT_COLLEGE, 1)              # lives at college (Rick Contrary, checked in game)
        self.assertEqual(S.life_stage(bytes(d), 0x36), "Young Adult")
        self.assertEqual(S.life_stage(bytes(d), 0x20), "Adult", "no University data before University")
        struct.pack_into("<H", d, S.O_AGE, 0x33)                  # an elder is never a student
        self.assertEqual(S.life_stage(bytes(d), 0x36), "Elder")

    def details(self, age=0x13, **vals):
        d = bytearray(0x1E0)
        struct.pack_into("<I", d, 4, 0x36)
        struct.pack_into("<H", d, S.O_AGE, age)
        for off, (fmt, v) in vals.items():
            struct.pack_into(fmt, d, int(off[1:], 16), v)
        return bytes(d)

    def test_attraction(self):
        self.assertEqual(S.attracted_to(10, -10), "Men")
        self.assertEqual(S.attracted_to(-3, 16), "Women")
        self.assertEqual(S.attracted_to(12, 4), "Men and women")
        self.assertEqual(S.attracted_to(0, 0), "", "not settled yet")
        d = self.details(**{"o38": ("<h", -10), "o3A": ("<h", 10)})
        self.assertEqual(S._extra_fields(d, 0x36, 0, None)["attracted_to"], "Women")
        self.assertNotIn("attracted_to", S._extra_fields(self.details(age=0x03), 0x36, 0, None), "children have none")

    def test_school_grades_as_the_game_shows_them(self):
        # In game: Rick Contrary 9 = B, Daniel Bell 12 = A; new children start at 6
        self.assertEqual([S.grade_name(v) for v in (0, 3, 6, 9, 12, 13)], ["F", "D", "C", "B", "A", "A+"])
        self.assertEqual(S._extra_fields(self.details(age=0x10, o7C=("<H", 9)), 0x36, 0, None)["grade"], "B")
        self.assertNotIn("grade", S._extra_fields(self.details(o7C=("<H", 9)), 0x36, 0, None), "adults have no grade")

    def test_interests_and_job_performance(self):
        d = self.details(o104=("<H", 600), o106=("<H", 900), o8A=("<h", -150))
        x = S._extra_fields(d, 0x36, 0x12345678, None)
        self.assertEqual(x["interests"][:3], [6.0, 9.0, 0.0])
        self.assertEqual(len(x["interests"]), 18)
        self.assertEqual(x["performance"], -100, "kept on the game's -100 to 100 scale")
        self.assertNotIn("performance", S._extra_fields(d, 0x36, 0, None), "no job, no performance")

    def test_groups_and_service_jobs(self):
        fam = {"id": 0x7FDF, "household": False, "friends": 1}
        self.assertEqual(S._extra_fields(self.details(), 0x36, 0, fam)["group"], "Socialite")
        fam = {"id": 0x7FFF, "household": False, "friends": 0}
        self.assertEqual(S._extra_fields(self.details(o142=("<H", 19)), 0x36, 0, fam)["group"], "Maid")
        fam = {"id": 3, "household": True, "friends": 4}
        self.assertEqual(S._extra_fields(self.details(), 0x36, 0, fam)["family_friends"], 4)

    def test_short_records_leave_the_details_out(self):
        x = S._safe_extra_fields(b"\0" * 0x60, 0x36, 0, None)   # never raises
        self.assertFalse(any(x.get("interests", [])))
        self.assertNotIn("college", x)

    def test_fitness_and_influence(self):
        # In game: Isabel Baldwin stored 100 shows nine-tenths fit; Sofia 400 six-tenths
        x = S._extra_fields(self.details(oB0=("<H", 100), o170=("<H", 2000)), 0x36, 0, None)
        self.assertEqual(x["fitness"], 90)
        self.assertEqual(x["influence"], 2000)
        self.assertEqual(S._extra_fields(self.details(oB0=("<H", 400)), 0x36, 0, None)["fitness"], 60)
        self.assertNotIn("influence", S._extra_fields(self.details(age=0x03, o170=("<H", 500)), 0x36, 0, None),
                         "children have no influence")

    def test_body_flags(self):
        # (Studio 0.72) person data 0xAE: fat, the three pregnancy stages and fit, kept only when one is set
        self.assertEqual(S._extra_fields(self.details(oAE=("<H", 0x11)), 0x36, 0, None)["body"], 0x11)
        self.assertEqual(S._extra_fields(self.details(oAE=("<H", 0x24)), 0x36, 0, None)["body"], 0x4, "only the five known bits")
        self.assertNotIn("body", S._extra_fields(self.details(), 0x36, 0, None))

    def test_voice_type(self):
        # (Studio 0.84) person data 0x58, Voice Type: the whole number is kept (its lowest bit picks an adult's voice)
        self.assertEqual(S._extra_fields(self.details(oBC=("<H", 28573)), 0x36, 0, None)["voice"], 28573)
        self.assertEqual(S._extra_fields(self.details(), 0x36, 0, None)["voice"], 0)

    def test_apartment_life_reputation(self):
        x = S._extra_fields(self.details(o1D4=("<h", -50)), 0x36, 0, None)
        self.assertEqual(x["reputation"], -50)
        self.assertNotIn("reputation", S._extra_fields(self.details(o1D4=("<h", 30)), 0x33, 0, None),
                         "no reputation before Apartment Life")
        self.assertNotIn("reputation", S._extra_fields(self.details(), 0x36, 0, None), "0 isn't shown")

    def test_hidden_skills_from_tokens(self):
        names = {0x11111111: "Memory - EP6 - Learned to Teleport", 0x22222222: "Memory - Grow Up - Potty Trained",
                 0x33333333: "Memory - Love - Very First Kiss"}
        tokens = [(0x0DA265F4, [8, 0]),                   # dance skill 8
                  (S.TOKEN_MISC_SKILL, [0, 15, 3, 4]),     # painting 15, pool 4
                  (S.TOKEN_WITCH, [65536 - 1000, 1000]),   # an evil witch
                  (0x11111111, [0]), (0x22222222, [0]), (0x33333333, [0])]
        hidden, learned, align = S.hidden_from_tokens(tokens, names)
        self.assertEqual(hidden, {"dance": 8, "painting": 15, "pool": 4})
        self.assertEqual(learned, ["Potty trained", "Teleporting"], "in the order a Sim learns them")
        self.assertEqual(align, -1000)
        self.assertEqual(S.hidden_from_tokens([(0x0DA265F4, [99])], {})[0]["dance"], 10, "kept on the 0-10 scale")
        self.assertEqual(S.hidden_from_tokens([], {}), ({}, [], None))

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
