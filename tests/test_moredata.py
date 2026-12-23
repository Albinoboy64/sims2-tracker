"""v6.72 save reading: bios and stories, born personality, school, PlantSim sunshine, what Sims carry (illness,
hobby clubs, career rewards), the game that last saved, the PleasantSims export. Hand-made records only."""
import io
import struct
import unittest
import zipfile

import helpers  # (puts the app folder on the path)

import server  # noqa: E402
import sims2data as S  # noqa: E402
import xlsx  # noqa: E402


def sdsc(stage, ver=0x36, life=0, **at):
    d = bytearray(0x200)
    struct.pack_into("<I", d, 4, ver)
    struct.pack_into("<H", d, S.O_AGE, next(k for k, v in S.AGES.items() if v == stage))
    struct.pack_into("<H", d, S.O_LIFE, life)
    for off, (fmt, v) in at.items():
        struct.pack_into(fmt, d, int(off[1:], 16), v)
    return bytes(d)


class SimDetails(unittest.TestCase):
    def test_school_born_personality_and_sunshine(self):
        d = sdsc("Child", x0E2=("<I", 0xCC8F4C11), x06A=("<H", 700), x06C=("<H", 300), x06E=("<H", 1000),
                 x070=("<H", 0), x072=("<H", 500))
        out = S._extra_fields(d, 0x36, 0, None)
        self.assertEqual(out["school"], "Private")
        self.assertEqual(out["born_personality"], {"neat": 7, "nice": 3, "active": 10, "outgoing": 0, "playful": 5})
        self.assertNotIn("sunshine", out)
        plant = S._extra_fields(sdsc("Adult", life=0x100, x0EA=("<H", 48)), 0x36, 0, None)
        self.assertEqual(plant["sunshine"], 48)
        self.assertNotIn("school", plant, "only children and teens go to school")

    def test_no_born_personality_when_empty_or_odd(self):
        self.assertNotIn("born_personality", S._extra_fields(sdsc("Adult"), 0x36, 0, None))
        odd = sdsc("Adult", x06A=("<H", 5000))
        self.assertNotIn("born_personality", S._extra_fields(odd, 0x36, 0, None))


class AgeCountdown(unittest.TestCase):
    """Part 6 of the 3D plan: the age countdown is person data 91 (0xC2, signed), and 0x144 (person data 156) is the
    stage's full length, which the tracker read as the days left until December 2026 (research note G1)."""
    def test_countdown_and_stage_length(self):
        self.assertEqual(S.age_countdown(sdsc("Teen", x0C2=("<h", 9), x144=("<H", 14)), 0x36), (9, 14))
        self.assertEqual(S.age_countdown(sdsc("Child", x0C2=("<h", 0), x144=("<H", 7)), 0x36), (0, 7), "0 is the last day")
        self.assertEqual(S.age_countdown(sdsc("Adult", x0C2=("<h", -500), x144=("<H", 28)), 0x36), (-500, 28),
                         "signed: the Age NPCs option sets -500")
        self.assertEqual(S.age_countdown(sdsc("Elder", x0C2=("<h", 3)), 0x36), (3, None))
        college = sdsc("Adult", x0C2=("<h", 5), x144=("<H", 28), **{"x%03X" % S.O_AT_COLLEGE: ("<H", 1)})
        self.assertEqual(S.age_countdown(college, 0x36), (None, None), "young adults age by semesters")


class OwnerChoicesPart9(unittest.TestCase):
    """The owner's choices of 12 Dec 2026: the aspiration meter at the save (person data 160), permanent platinum
    (person data 84, 0x2) and the whole age in Sim days (person data 92 with the countdown and the bar)."""
    def days(self, stage, before, left, bar, **kw):
        return S.sim_days(sdsc(stage, x0C4=("<h", before), x0C2=("<h", left), x144=("<H", bar), **kw), 0x36)

    def test_age_in_sim_days(self):
        self.assertEqual(self.days("Baby", 0, 2, 2), 0, "a newborn")
        # (323, 23 Dec 2026) as the game's own age bar says it: an elder with 14 of 14 days left "Is 54 days old", and 55
        # the day after. No extra day for each stage gone by, which made the tracker say 59.
        self.assertEqual(self.days("Elder", 54, 14, 14), 54)
        self.assertEqual(self.days("Elder", 54, 13, 14), 55)
        self.assertEqual(self.days("Toddler", 2, 3, 3), 2)
        self.assertEqual(self.days("Child", 5, 7, 7), 5)
        self.assertEqual(self.days("Teen", 12, 7, 14), 12 + 7)
        self.assertEqual(self.days("Adult", 26, 2, 28), 26 + 26)
        self.assertEqual(self.days("Adult", 26, 30, 31), 26 + 1, "an elixir raised the bar to match")

    def test_untrusted_ages_show_nothing(self):
        self.assertIsNone(self.days("Adult", 0, 20, 28), "0 days before: the game never set it")
        self.assertIsNone(self.days("Adult", -100, 20, 28), "Strangetown's premade numbers")
        self.assertIsNone(self.days("Teen", 26, 7, 14), "not this stage's sum")
        self.assertIsNone(self.days("Adult", 26, -500, 28), "the Age NPCs option")
        self.assertIsNone(self.days("Adult", 26, 100, 28), "more days left than the bar")
        self.assertIsNone(self.days("Adult", 54, 14, 14), "an adult's bar can't be 14")
        self.assertIsNone(self.days("Adult", 26, 20, 0), "no bar")
        college = {"x%03X" % S.O_AT_COLLEGE: ("<H", 1)}
        self.assertIsNone(self.days("Adult", 26, 20, 28, **college), "young adults age by semesters")
        pet = {"x%03X" % S.O_SPECIES: ("<H", 3)}
        self.assertIsNone(self.days("Adult", 26, 20, 28, **pet), "pets left out")

    def test_aspiration_meter_and_permanent_platinum(self):
        know = {"x%03X" % S.O_ASP: ("<H", 32)}
        got = S._extra_fields(sdsc("Teen", x14C=("<h", -17), **know), 0x36, 0, None)
        self.assertEqual(got["asp_save"], -17)
        self.assertNotIn("perm_platinum", got)
        for stage in ("Baby", "Toddler"):
            self.assertNotIn("asp_save", S._extra_fields(sdsc(stage, x14C=("<h", 40), **know), 0x36, 0, None), stage)
        self.assertNotIn("asp_save", S._extra_fields(sdsc("Adult", x14C=("<h", 300), **know), 0x36, 0, None), "out of range")
        self.assertNotIn("asp_save", S._extra_fields(sdsc("Adult", x14C=("<h", 30)), 0x36, 0, None), "no aspiration")
        plat = S._extra_fields(sdsc("Adult", life=0x2, x14C=("<h", 100), **know), 0x36, 0, None)
        self.assertEqual((plat["perm_platinum"], plat["asp_save"]), (1, 100))
        vamp = S._extra_fields(sdsc("Adult", life=0xC), 0x36, 0, None)
        self.assertNotIn("perm_platinum", vamp, "0x4 and 0x8 are a vampire's, not permanent platinum")
        self.assertEqual(S.life_states(sdsc("Adult", life=0x2)), [], "permanent platinum isn't a life state")
        self.assertEqual(S._extra_fields(sdsc("Adult", x0C4=("<h", 26), x0C2=("<h", 8), x144=("<H", 28)), 0x36, 0, None)["sim_days"], 46)


class Inventory(unittest.TestCase):
    NAMES = {1: "Disease - Token", 2: "Token - Disease Immunity", 3: "Token - Hobby - Membership",
             4: "Career - Tiki", 5: "Sculpture - Table - Tiki", 6: "Memory - Love - First Kiss",
             7: "Potion - Turn Off/On ", 8: "Aspiration - Romance", 9: "Collection - Bug Box", 10: "Witch - Spellbook"}

    def test_status(self):
        toks = [(1, [5, 4]), (3, [0xCC + 9]), (4, [1, 7]), (5, []), (6, []), (7, []), (8, [0]), (9, []), (10, []), (99, [])]
        self.assertEqual(S.token_status(toks, self.NAMES),
                         {"ill": True, "club": "Music & Dance",
                          "carrying": ["Tiki (career reward)", "Tiki Table sculpture", "Bug Box", "Spellbook"]})
        self.assertEqual(S.token_status([(2, [11])], self.NAMES), {"immune": True})
        self.assertEqual(S.token_status([(3, [7])], self.NAMES), {}, "a club number out of range isn't guessed")
        self.assertEqual(S.token_status([], self.NAMES), {})


class Texts(unittest.TestCase):
    def test_windows_quotes_in_premade_stories(self):
        self.assertEqual(S._text("Leod\x92s farm\x85".encode("latin-1")), "Leod’s farm…")
        self.assertEqual(S._text("The Sims™ 2".encode("utf-8")), "The Sims™ 2")

    def test_saved_by(self):
        def kv(kind, k, v):
            return struct.pack("<II", kind, len(k)) + k + struct.pack("<I", len(v)) + v
        blob = (struct.pack("<IHI", 0xCBE750E0, 2, 3) + kv(0x0B8BEA18, b"0", "The Sims™ 2 Legacy".encode())
                + kv(0x0B8BEA18, b"1", b"1.18.0.187") + kv(0xEB61E4F7, b"2", b"\x01"))

        class P:
            def of_type(self, t):
                return [("e",)] if t == S.T_VERS else []

            def data(self, e):
                return blob
        self.assertEqual(S.saved_by(P()), {"game": "The Sims™ 2 Legacy", "version": "1.18.0.187"})


class PleasantExport(unittest.TestCase):
    def test_layout_and_cemetery(self):
        sim = lambda g, first, dead=False, **kw: {"guid": g, "first": first, "last": "Roth", "dead": dead, "age": "Adult",
                                                  "zodiac": "Leo", "aspiration": "Family", "ltw": "", "career": "",
                                                  "level": "", "hobby": "", "partner": "", **kw}
        data = {"name": "Riverblossom Hills", "notes": {}, "prefs": {}, "rotation": {"order": [1]},
                "families": [{"id": 1, "name": "Roth", "household": True, "funds": 20000, "members": ["a", "b", "c"]}],
                "sims": [sim("a", "Morty", genes={"hair": ["Black"], "eyes": ["Grey"], "skin": ["Light"]}),
                         sim("b", "Stella"), sim("c", "Grandpa", dead=True)]}
        (tab, rows, _), (ctab, cem, _) = server.pleasant_sheets(data)
        self.assertEqual(rows[0], server.PLEASANT_HEADERS)
        self.assertEqual(rows[1][:4], ["ROTH", "", "Morty", "Roth"])
        self.assertEqual(rows[1][11], 20000)
        self.assertEqual(rows[1][14:17], ["Grey", "Black", "Light"])
        self.assertEqual(rows[2][0], "", "the household name is on its first row only")
        self.assertEqual((ctab, [r[0] for r in cem[1:]]), ("Cemetery", ["Grandpa"]))
        z = zipfile.ZipFile(io.BytesIO(xlsx.write_workbook([(tab, rows, None), (ctab, cem, None)])))
        self.assertIn("xl/worksheets/sheet2.xml", z.namelist())
        self.assertIn(b'name="Cemetery"', z.read("xl/workbook.xml"))


if __name__ == "__main__":
    unittest.main()


class Stories(helpers.TempCase):
    def test_hood_and_household_stories_are_kept(self):
        s = {"guid": "00000abc", "first": "Leod", "last": "McGreggor", "age": "Adult", "dead": False, "playable": True,
             "household": "McGreggor", "family_id": 1, "tree": {}, "bio": "Comes from a long line of farmers."}
        fams = [{"id": 1, "name": "McGreggor", "about": "Leod has a farm…", "lot": 11, "funds": 100, "household": True,
                 "members": ["00000abc"], "lot_saved": None, "area": ""}]
        self.store.ingest({"id": self.home, "stamp": 1000.0, "name": "Riverblossom Hills", "families": fams, "sims": [s],
                           "rels": [], "about": "Many Sims have relocated to the countryside.",
                           "saved_by": {"game": "The Sims™ 2 Legacy", "version": "1.18.0.187"}})
        h = self.store.hood(self.home)
        self.assertEqual(h["about"], "Many Sims have relocated to the countryside.")
        self.assertEqual(h["saved_by"]["version"], "1.18.0.187")
        self.assertEqual(h["families"][0]["about"], "Leod has a farm…")
        self.assertEqual(h["sims"][0]["bio"], "Comes from a long line of farmers.")


def ngbh(new, sims):
    """A hand-made neighborhood memory record in the newer (0xCB: slot marker, 8 extra bytes per item) or the
    base game's layout (0x6F: neither). sims: {instance: [(guid, [values])]}."""
    def items(its):
        out = struct.pack("<I", len(its))
        for g, vals in its:
            out += struct.pack("<IH", g, 0) + (b"\0" * 8 if new else b"") + struct.pack("<I", len(vals))
            out += struct.pack("<%dH" % len(vals), *vals)
        return out

    def slot(inst, its):
        return struct.pack("<I", inst) + (struct.pack("<I", 0xBE) if new else b"") + items([]) + items(its)
    climate = b"Temperate"
    d = b"HBGN" + struct.pack("<I", 0xCB if new else 0x6F) + b"\0" * 12 + struct.pack("<I", len(climate)) + climate + b"\0" * 28
    d += slot(0, [])
    d += struct.pack("<I", 1) + slot(5, [(0xAAAA, [1])])      # lots
    d += struct.pack("<I", 0)                                  # families
    d += struct.pack("<I", len(sims)) + b"".join(slot(i, its) for i, its in sims.items())
    return d + b"\0" * (5 if new else 1)


class NeighborhoodMemories(unittest.TestCase):
    SIMS = {0x1D: [(0x12345678, [0, 1997, 0, 0, 0, 0xA9E, 0x9263]), (0xED4CB1A4, [9, 0x1D, 2, 2])], 0x21: []}

    def test_both_layouts(self):
        for new in (True, False):
            self.assertEqual(S._sim_tokens(ngbh(new, self.SIMS)), self.SIMS, "newer layout" if new else "base game layout")

    def test_never_silently_empty(self):
        bad = ngbh(False, self.SIMS)[:-40]
        with self.assertRaises(ValueError):
            S._sim_tokens(bad)
        with self.assertRaises(ValueError):
            S._sim_tokens(b"not a record at all, not even close")


class NeighborhoodMemoriesCutShort(unittest.TestCase):
    def test_a_record_read_past_its_end_never_matches(self):
        """Audit SR4: a layout that ran past the end read zeros and still counted as a match."""
        for new in (True, False):
            for cut in (1, 4, 20):
                d = ngbh(new, NeighborhoodMemories.SIMS)[:-cut]
                try:
                    got = S._sim_tokens(d)
                except ValueError:
                    continue
                self.assertEqual(got, NeighborhoodMemories.SIMS, "a match must be the real thing, not zeros past the end")


class BaseGameWants(unittest.TestCase):
    def test_want_names_without_a_stray_dollar(self):
        """Part 8, 38: "Earn $$int" with no amount read "Earn $"."""
        from unittest import mock
        names = {"00000001": {"name": "Earn $$int"}, "00000002": {"name": "Buy $category at least $$int"},
                 "00000003": {"name": "Reach $skill Level $int"}, "00000004": {"name": "Flirt with $object"}}
        with mock.patch.dict(S.WANTS, names, clear=True):
            self.assertEqual(S.want_name(1), "Earn money")
            self.assertEqual(S.want_name(2), "Buy something pricey", "no lone $ and no dangling 'at least'")
            self.assertEqual(S.want_name(3, 4), "Reach Level 4")
            self.assertEqual(S.want_name(4), "Flirt")

    def test_want_amounts(self):
        """Review of b446a54: "$$int" goes as one with no amount, and an amount of money keeps the game's sign."""
        from unittest import mock
        names = {"00000001": {"name": "Earn $$int"}, "00000002": {"name": "Buy $category at least $$int (non-exclusive)"},
                 "00000003": {"name": "Buy $category at least $$int"}, "00000004": {"name": "Earn $5000"},
                 "00000005": {"name": "Earn $50,000"}}
        with mock.patch.dict(S.WANTS, names, clear=True):
            self.assertEqual(S.want_name(1, 500), "Earn §500", "it read 'Earn'")
            self.assertEqual(S.want_name(1, 12000), "Earn §12,000")
            self.assertEqual(S.want_name(1), "Earn money")
            self.assertEqual(S.want_name(2), "Buy something pricey (non-exclusive)", "it read 'Buy at least $(non-exclusive)'")
            # (owner, 12 Dec 2026) a number not known to be money is left out, with its dangling "at least"
            self.assertEqual(S.want_name(2, 300), "Buy something pricey (non-exclusive)", "not known to be money: no number")
            self.assertEqual(S.want_name(3, 10045), "Buy something pricey")
            self.assertEqual(S.want_name(3), "Buy something pricey")
            self.assertEqual(S.want_name(4), "Earn §5,000", "a fixed amount read 'Earn'")
            self.assertEqual(S.want_name(5), "Earn §50,000")

    def test_version_1_records(self):
        meet, marry = 0x0D9ACDBC, 0x0D9ACDD3   # from wants.json, as in test_saveparts
        # a kind 1 value takes 6 bytes in a version 7 entry and 8 in a version 8 one; then the points and a flag
        entry = lambda ver, inst, g: struct.pack("<IHI", ver, inst, g) + b"\x01" + b"\0" * (6 if ver == 7 else 8) + struct.pack("<i", 500) + b"\x06"
        rec = (struct.pack("<II", 1, 2) + entry(8, 3, meet) + entry(7, 3, marry)
               + struct.pack("<I", 1) + entry(7, 3, meet))
        self.assertEqual(S._wants_fears(rec, 3), (["Meet", "Marry"], ["Meet"]))
        self.assertEqual(S._wants_fears(rec, 4), ([], []), "another Sim's number matches nothing")
