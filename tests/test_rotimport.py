"""Which round of the rotation you're on: typed in, found in the save, or read from a spreadsheet (rotimport.py)."""
import http.client
import json
import os
import time
import unittest

from helpers import TempCase

import rotimport
import server
from xlsx import write_workbook

FAMS = [{"id": 1, "name": "Pleasant"}, {"id": 2, "name": "Goth"}, {"id": 3, "name": "Broke"}, {"id": 4, "name": "Dreamer"}]


class MentionTests(unittest.TestCase):
    def test_the_ways_players_write_a_round(self):
        self.assertEqual(rotimport.round_mentions("Round 12 of the Pleasants; rotation #3, ROTATION: 7, Round12, round no. 9"),
                         [12, 3, 7, 12, 9])

    def test_other_numbers_are_not_rounds(self):
        self.assertEqual(rotimport.round_mentions("around 5 Sims, play each round 4 days, round 2%, a roundup 3, Round 0"), [])

    def test_found_in_the_save_highest_first_with_where(self):
        data = {"about": "Our town. Started round 2 in spring.",
                "families": [{"id": 1, "name": "Pleasant", "about": "Rotation 5: Daniel's affair"}, {"id": 2, "name": "Goth", "about": ""}],
                "pictures": [{"family": 1, "album": "Round 7", "caption": "Round 7: the wedding", "taken": 100},
                             {"family": 2, "album": "", "caption": "nothing here", "taken": 50}],
                "sims": [{"guid": "0000a001", "first": "Mary-Sue", "last": "Pleasant"}],
                "journal": {"0000a001": [{"text": "Promoted in round 6", "created": 90}], "family:2": [{"text": "Round 7 done", "created": 200}]}}
        got = rotimport.find_in_save(data)
        self.assertEqual([x["n"] for x in got], [7, 6, 5, 2])
        self.assertEqual(got[0]["where"], "your note about Goth", "the latest mention of a number is the one shown")
        self.assertEqual(got[1]["where"], "your note about Mary-Sue Pleasant")
        self.assertEqual(got[2]["where"], "the Pleasant household's story")
        self.assertEqual(rotimport.find_in_save({"families": [], "pictures": []}), [])


class SheetTests(unittest.TestCase):
    def test_a_sheet_with_a_household_column(self):
        rows = [["Rotation", "Household", "Last Name", "First Name"],
                [1, "GOTH", "Goth", "Mortimer"], ["", "", "Goth", "Cassandra"],
                [2, "The Pleasants", "Pleasant", "Daniel"], [], [3, "Dreamer family", "Dreamer", "Darren"],
                [4, "Somebody else", "Else", "Ann"]]
        sheets = rotimport.read_sheets(write_workbook([("Round 14", rows, None), ("Cemetery", [["First Name"], ["Pleasant"]], None)]), "x.xlsx")
        self.assertEqual(sheets[0][0], "Round 14")
        self.assertEqual(sheets[0][1][1], ["1", "GOTH", "Goth", "Mortimer"], "numbers read back as plain text")
        got = rotimport.from_sheets(sheets, FAMS)
        self.assertEqual(got["order"], [2, 1, 4], "only the Household column counts, so last names don't reorder it")
        self.assertEqual((got["round"], got["round_where"]), (14, "the tab “Round 14”"))
        self.assertEqual(got["missing"], ["Broke"])
        self.assertEqual(got["sheet"], "Round 14")

    def test_the_trackers_own_rotation_sheet_reads_back(self):
        data = {"name": "Pleasantview", "notes": {}, "prefs": {}, "rotation": {"order": [3, 1]},
                "families": [{"id": 1, "name": "Pleasant", "household": True, "members": ["a"], "funds": 5},
                             {"id": 3, "name": "Broke", "household": True, "members": ["b"], "funds": 9}],
                "sims": [dict(guid=g, first=f, last=l, dead=False, age="Adult", zodiac="", aspiration="", ltw="", career="",
                              level="", hobby="", partner="") for g, f, l in (("a", "Daniel", "Pleasant"), ("b", "Brandi", "Broke"))]}
        got = rotimport.from_sheets(rotimport.read_sheets(write_workbook(server.pleasant_sheets(data)), "Pleasantview Rotation.xlsx"), FAMS)
        self.assertEqual(got["order"], [3, 1])
        self.assertIsNone(got["round"])

    def test_csv_with_semicolons_and_a_round_column(self):
        blob = "Round;Family\r\n3;Broke\r\n3;Pleasant\r\n4;Goth\r\n".encode("cp1252")
        got = rotimport.from_sheets(rotimport.read_sheets(blob, "rot.csv"), FAMS)
        self.assertEqual(got["order"], [3, 1, 2])
        self.assertEqual((got["round"], got["round_where"]), (4, "the Round column"))

    def test_a_tab_per_round_takes_the_latest(self):
        tab = lambda order: [["Household"]] + [[n] for n in order]
        sheets = [("Round 1", tab(["Goth", "Broke"])), ("Round 2", tab(["Broke", "Goth"])), ("Notes", [["Current round: 2"]])]
        got = rotimport.from_sheets(sheets, FAMS)
        self.assertEqual(got["order"], [3, 2])
        self.assertEqual(got["round"], 2)

    def test_files_that_arent_spreadsheets_say_why(self):
        with self.assertRaisesRegex(rotimport.SheetError, "xlsx or .csv"):
            rotimport.read_sheets(b"\xd0\xcf\x11\xe0 old excel", "old.xls")
        with self.assertRaisesRegex(rotimport.SheetError, "Excel can open"):
            rotimport.read_sheets(b"PK\x03\x04 broken", "x.xlsx")
        self.assertEqual(rotimport.from_sheets([("", [["hello"]])], FAMS),
                         {"round": None, "round_where": None, "order": [], "sheet": None, "missing": []})


class AuditTests(unittest.TestCase):
    """Audit after 7.46: odd but real spreadsheets and headings."""

    def test_round_headings_years_and_turn_lengths(self):
        self.assertEqual(rotimport.round_mentions("Round 3 Day 2"), [3])   # a journal heading
        self.assertEqual(rotimport.round_mentions("Rotation 2026 - Pleasantview"), [])   # a year
        self.assertEqual(rotimport.round_mentions("rotation 3 days"), [])   # a turn length
        self.assertEqual(rotimport.round_mentions("Round 7, 3 sim days each"), [7])

    def test_damaged_files_say_why(self):
        import io
        import zipfile
        bad = [b'Household,Round\n"Pleasant,' + b"x" * 200_000 + b"\n"]   # a quote never closed
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
            z.writestr("xl/workbook.xml", "<workbook/>")
        b = bytearray(buf.getvalue())
        b[b.find(b"<workbook/>")] ^= 1   # a bad CRC
        bad.append(bytes(b))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("xl/workbook.xml", "<workbook/>")
        b = bytearray(buf.getvalue())
        for i in range(len(b) - 3):   # the "encrypted" flag on every entry
            if b[i:i + 4] in (b"PK\x03\x04", b"PK\x01\x02"):
                b[i + (6 if b[i + 2] == 3 else 8)] |= 1
        bad.append(bytes(b))
        for blob, name in zip(bad, ("r.csv", "r.xlsx", "r.xlsx")):
            with self.subTest(name=name, size=len(blob)):
                with self.assertRaises(rotimport.SheetError):
                    rotimport.read_sheets(blob, name)

    def test_too_much_unpacked_is_refused_quickly(self):
        import io
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("xl/workbook.xml", "<workbook/>")
            z.writestr("xl/sharedStrings.xml", "<sst>" + "<si><t>x</t></si>" * 400_000 + "</sst>")   # ~7 MB
        t = time.monotonic()
        with self.assertRaises(rotimport.SheetError):
            rotimport.read_sheets(buf.getvalue(), "r.xlsx")
        self.assertLess(time.monotonic() - t, 5)

    def test_excel_unicode_text_reads(self):
        text = "Household\tRound\r\nPleasant\t12\r\n"
        self.assertEqual(rotimport.read_sheets(text.encode("utf-16"), "r.txt"), [("", [["Household", "Round"], ["Pleasant", "12"]])])

    def test_a_round_column_filled_in_ahead_counts_only_rows_used(self):
        rows = [["Household", "Round"], ["Pleasant", "3"], ["Goth", "3"]] + [["", str(n)] for n in range(4, 21)]
        got = rotimport.from_sheets([("", rows)], [{"id": 1, "name": "Pleasant"}, {"id": 2, "name": "Goth"}])
        self.assertEqual(got["round"], 3)


class RoundNumberTests(TempCase):
    def setUp(self):
        super().setUp()
        self.sims = []
        for f in FAMS[:3]:
            self.add_family(self.home, f["id"], f["name"], [1000 + f["id"]])
            self.sims.append({"guid": 1000 + f["id"], "dead": False, "gone": False})
        self.t = time.time() - 100_000

    def play(self, *fams):
        for f in fams:
            self.t += 100
            self.add_play(self.home, f, self.t)

    def rot(self):
        return self.store.rotation(self.home, self.sims, {})

    def test_counted_from_the_number_you_gave(self):
        self.play(1, 2, 3, 1)
        self.assertEqual(self.rot()["round"]["n"], 2)
        self.store.set_hood_pref(self.home, "round_set", {"n": 12, "at": self.t + 1})
        r = self.rot()
        self.assertEqual((r["round"]["n"], r["round"]["tracked"], r["round"]["first"]), (12, 2, 11))
        self.assertEqual([x["round"] for x in r["log"]], [12, 11, 11, 11])
        self.play(2, 3, 1)
        self.assertEqual(self.rot()["round"]["n"], 13, "and goes on counting from there")
        self.store.set_hood_pref(self.home, "round_set", None)
        self.assertEqual(self.rot()["round"]["n"], 3)

    def test_given_before_anything_was_played(self):
        self.store.set_hood_pref(self.home, "round_set", {"n": 7, "at": self.t})
        self.assertEqual(self.rot()["round"]["n"], 7)
        self.play(1, 2, 3, 1)
        self.assertEqual(self.rot()["round"]["n"], 8)

    def test_not_played_since_the_tracker_started_waited_longest_goes_first(self):
        with self.store.lock, self.store.conn:   # an old save: the lots' own save times, nothing seen played
            for f, t in ((1, 300), (2, 100), (3, 200)):
                self.store.conn.execute("UPDATE families SET lot_saved=? WHERE hood=? AND fam_id=?", (t, self.home, f))
        r = self.rot()
        self.assertEqual((r["order"], r["up_next"]), ([2, 3, 1], 2))
        self.assertEqual(r["pattern"]["verdict"], "likely")
        with self.store.lock, self.store.conn:   # all saved in the same second: the game saving the neighbourhood
            self.store.conn.execute("UPDATE families SET lot_saved=500 WHERE hood=?", (self.home,))
        self.assertEqual(self.rot()["order"], [3, 2, 1], "no order to go by: by name (Broke, Goth, Pleasant)")

    def test_plays_in_old_copies_count(self):
        copy = lambda saved: {"sims": [], "families": [{"id": f, "household": True, "lot": 10 + f, "lot_saved": t, "members": [], "funds": 0, "name": "x"} for f, t in saved.items()]}
        snaps = [(1000, "a", copy({1: 100, 2: 200, 3: 300})), (2000, "b", copy({1: 400, 2: 500, 3: 600})),
                 (3000, "c", copy({1: 700, 2: 800, 3: 900}))]
        self.store.add_copies(self.home, snaps, {"sims": [], "families": []})
        p = self.rot()["pattern"]
        self.assertEqual((p["verdict"], p["rounds"], p["plays"]), ("rotation", 3, 9))
        self.store.forget_copies(self.home)
        self.assertIsNone(self.store.hood_prefs(self.home).get("copy_plays"))

    def test_sim_days_before_the_tracker_from_old_copies(self):
        self.assertIsNone(self.rot()["before"], "no copies: nothing to measure")
        for f in FAMS[:3]:   # Sims' IDs as the save gives them (text)
            self.add_family(self.home, f["id"], f["name"], [str(1000 + f["id"])])
        bars = lambda left: {"1001": ["Adult", left[0]], "1002": ["Adult", left[1]], "1003": ["Child", left[2]]}
        with self.store.lock, self.store.conn:   # the first reading (the tracker's own), then two copies before it
            self.store.conn.execute("INSERT INTO settings VALUES (?,?)", (f"hood:{self.home}:old_copies", json.dumps(
                [{"date": 1000, "label": "a", "sims": 3}, {"date": 2000, "label": "b", "sims": 3}])))
            self.store.conn.execute("INSERT INTO stats VALUES (?,?,?)", (self.home, 3000, json.dumps({"ages": bars([20, 25, 2]), "ages_from": "countdown"})))
            for t, left in ((1000, [27, 25, 7]), (2000, [23, 25, 5])):
                self.store.conn.execute("INSERT INTO stats VALUES (?,?,?)", (self.home, t, json.dumps({"ages": bars(left), "ages_from": "countdown"})))
        self.store._ages.clear()
        b = self.rot()["before"]
        # Pleasant 27 -> 23 -> 20: 7 days in two turns; Goth not played; Broke's child 7 -> 5 -> 2: 5 days
        self.assertEqual(b["fams"], {"1": {"days": 7, "turns": 2}, "3": {"days": 5, "turns": 2}})
        self.assertEqual((b["from"], b["to"], b["copies"]), (1000, 3000, 2))
        # rows from before December 2026 held each stage's full length (it never went down): left out, not counted
        with self.store.lock, self.store.conn:
            self.store.conn.execute("UPDATE stats SET data=? WHERE hood=? AND stamp=1000", (json.dumps({"ages": bars([28, 28, 7])}), self.home))
        self.store._ages.clear()
        b = self.rot()["before"]
        self.assertEqual((b["fams"], b["copies"]), ({"1": {"days": 3, "turns": 1}, "3": {"days": 3, "turns": 1}}, 1))

    def test_bad_values_are_refused(self):
        for bad in (5, {"n": 0, "at": 1}, {"n": True, "at": 1}, {"n": 3}, {"n": 3, "at": "x"}, {"n": 3, "at": 1, "x": 1}):
            with self.assertRaises(ValueError, msg=bad):
                self.store.set_hood_pref(self.home, "round_set", bad)


class PatternTests(unittest.TestCase):
    def test_one_save_gives_the_order_but_not_how_often(self):
        got = rotimport.rotation_pattern([(300, 2), (100, 3), (200, 1), (400, 4)], [1, 2, 3, 4])
        self.assertEqual((got["verdict"], got["order"], got["rounds"]), ("likely", [3, 1, 2, 4], 1))

    def test_households_saved_together_werent_played(self):
        events = [(100, 1), (100.5, 2), (101, 3), (500, 4)]   # the game saving the new neighbourhood, then one played
        got = rotimport.rotation_pattern(events, [1, 2, 3, 4])
        self.assertEqual((got["verdict"], got["never"], got["order"]), ("favourites", [1, 2, 3], [1, 2, 3, 4]))

    def test_old_copies_show_rounds(self):
        seq = [1, 2, 3, 2, 1, 3, 1, 3, 2]   # three rounds, each household once a round (saved twice in a turn: one play)
        events = [(10 * i, f) for i, f in enumerate(seq)] + [(15, 2)]
        got = rotimport.rotation_pattern(events, [1, 2, 3], before=65)
        self.assertEqual((got["verdict"], got["rounds"], got["rounds_before"], got["repeats"]), ("rotation", 3, 2, 0))

    def test_favourites_played_over_and_over(self):
        seq = [1, 2, 1, 2, 1, 2, 3, 1, 2, 1]
        got = rotimport.rotation_pattern([(10 * i, f) for i, f in enumerate(seq)], [1, 2, 3])
        self.assertEqual(got["verdict"], "favourites")
        self.assertEqual(rotimport.rotation_pattern([], [1, 2, 3])["verdict"], "unknown")


class ZippedCopyTests(TempCase):
    def test_lot_save_times_come_from_the_zip(self):
        import zipfile
        import oldcopies
        zp = os.path.join(self.tmp, "old.zip")
        with zipfile.ZipFile(zp, "w") as z:
            z.writestr("Backup/N001/N001_Neighborhood.package", b"x")
            z.writestr(zipfile.ZipInfo("Backup/N001/Lots/N001_Lot11.package", (2025, 3, 4, 10, 20, 30)), b"lot")
        real = oldcopies.sims2data.load_neighborhood
        oldcopies.sims2data.load_neighborhood = lambda folder: {"families": [
            {"id": 1, "household": True, "lot": 11, "lot_saved": None}, {"id": 2, "household": True, "lot": 12, "lot_saved": None}]}
        try:
            d = oldcopies.read_copy({"kind": "zip", "path": zp, "entry": "Backup/N001/N001_Neighborhood.package"}, os.path.join(self.data, "w"))
        finally:
            oldcopies.sims2data.load_neighborhood = real
        self.assertEqual(d["families"][0]["lot_saved"], time.mktime((2025, 3, 4, 10, 20, 30, 0, 0, -1)))
        self.assertIsNone(d["families"][1]["lot_saved"], "a lot that isn't in the zip")


SIMS = [{"guid": "g1", "first": "Don", "last": "Lothario"}, {"guid": "g2", "first": "Mortimer", "last": "Goth", "dead": True},
        {"guid": "g3", "first": "Mary-Sue", "last": "Pleasant"}, {"guid": "g4", "first": "Daniel", "last": "Pleasant"},
        {"guid": "g5", "first": "John", "last": "Smith"}, {"guid": "g6", "first": "John", "last": "Smith"}]
HOUSES = [{"id": 1, "name": "Pleasant"}, {"id": 2, "name": "Lothario"}]


class FanSheetTests(unittest.TestCase):
    """7.55: the fan-made trackers players share, in their own layouts (checked against the real sheets on 5 Dec
    2026; these are made-up copies of their layouts, not the sheets themselves)."""

    def read(self, sheets):
        return rotimport.tracker_import(rotimport.read_sheets(write_workbook(sheets), "x.xlsx"), SIMS, HOUSES)

    def test_pleasant_sims_layout(self):
        rows = [["Rotation", "Household", "Last Name", "First Name", "Role", "Age", "Zodiac", "Aspiration", "2nd Asp", "LTW",
                 "Career", "Level", "Job", "Hobby", "Sub-Hobby", "Bank Acct", "Generation", "Partner", "Notes"],
                ["1", "PLEASANT", "Pleasant", "Mary-Sue", "Founder", "Adult"] + [""] * 12 + ["Suspects Daniel"],
                ["", "", "Pleasant", "Daniel", "Husband", "Adult"] + [""] * 13,
                ["2", "LOTHARIO", "Lothario", "Don", "Founder", "Adult"] + [""] * 12 + ["Dating three Sims"],
                ["", "", "Nobody", "Zed", "", "Adult"] + [""] * 12 + ["Not in this neighbourhood"]]
        got = self.read([("Sheet1", rows, None)])
        self.assertEqual(got["layout"], "Pleasant Sims' tracker")
        self.assertEqual(got["notes"], [{"guid": "g3", "text": "Suspects Daniel"}, {"guid": "g1", "text": "Dating three Sims"}])
        self.assertEqual((got["matched"], got["unmatched"]), (3, ["Zed Nobody"]))
        self.assertEqual(got["order"], [1, 2])

    def test_a_hostile_sheet_is_read_quickly_and_capped(self):
        """Audit 7.56: thousands of rows for one Sim, and a name cell of a thousand words, kept the import busy for a
        very long time (duplicate checks that grew with the square of the notes, every way to split the name)."""
        head = ["First Name", "Last Name", "Notes"]
        rows = [head] + [["Mary-Sue", "Pleasant", f"note {i}"] for i in range(4999)]
        t = time.monotonic()
        got = self.read([("Sheet1", rows, None)])
        self.assertEqual(len(got["notes"]), rotimport.MAX_NOTES)
        long = [["Full Name", "Notes"], [" ".join(["Mary"] * 1000) + " Pleasant", "x"]]
        self.read([("Sheet1", long, None)])
        self.assertLess(time.monotonic() - t, 5)
        note = [head, ["Don", "Lothario", "y" * 30000]]
        self.assertEqual(len(self.read([("Sheet1", note, None)])["notes"][0]["text"]), 20000, "as long as a note can be")

    def test_belladovah_layout_with_upcoming_events(self):
        rows = [["Rotation", "Household", "Last Name", "First Name", "Age", "Gen", "Personality", "TS3 Traits", "Aspiration",
                 "2nd Asp", "LTW", "Major", "Career", "Level", "Job", "Hours", "Hobby", "SubHobby", "Likes", "Dislikes", "TOs",
                 "Hair Color", "Eye Color", "Sexuality", "Love Interests", "Bank", "Upcoming Events", "Notes"],
                ["", "LOTHARIO", "Lothario", "Don", "Adult", "1"] + [""] * 20 + ["Wedding on Friday", "Loves Nina"]]
        got = self.read([("Sheet1", rows, None)])
        self.assertEqual(got["layout"], "BellaDovah's tracker")
        self.assertEqual([n["text"] for n in got["notes"]], ["Loves Nina", "Upcoming: Wedding on Friday"])

    def test_sims2squared_layout_title_template_placeholders_and_graveyard(self):
        head = ["Rotation", "Household", "Last Name", "First Name", "Role", "Birthdate", "Age", "Life Stage", "Days Left",
                "Generation", "Father", "Mother", "Partner(s)", "Notes"]
        main = [["Pleasantview Rotation"], head,
                ["", "TEMPLATE", "Last Name", "First Name", "Pick ˅", "Fall 1, Year 1", "", "Pick ˅", "", "", "Name", "Name", "Name", "x"],
                ["", "PLEASANT", "Pleasant (nee Oldie)", "Mary-Sue", "Founder", "(premade)", "40", "Adult", "20", "1", "", "", "", "Pick ˅"],
                ["", "", "Pleasant", "Daniel", "Husband", "(premade)", "40", "Adult", "20", "1", "", "", "", "Has a crush on Kaylynn"]]
        grave = [["Pleasantview Memorial"], ["Generation", "Birthdate", "Deathdate", "Last Name", "First Name", "Role",
                                             "Age at Death", "Life Stage", "Cause of Death", "Notes"],
                 ["The Goth Family"], ["1", "", "", "Goth", "Mortimer", "Founder", "90", "Elder", "Old age", "Missed Bella"]]
        got = self.read([("Pleasantview", main, None), ("Aspiration Calc", [["Input Interest Points"], ["Politics", "6"]], None),
                         ("Graveyard", grave, None)])
        self.assertEqual(got["layout"], "Sims2Squared's tracker")
        self.assertEqual(sorted((n["guid"], n["text"]) for n in got["notes"]),
                         [("g2", "Cause of death: Old age"), ("g2", "Missed Bella"), ("g4", "Has a crush on Kaylynn")])
        self.assertEqual(got["unmatched"], [], "the TEMPLATE row and placeholders aren't Sims")

    def test_serencie93_layout_full_names(self):
        sims = [["", "", "Sims"], ["", "", "Full Name", "", "", "", "Species", "Zodiac", "Notes"],
                ["", "", "Lothario, Don", "", "", "", "Normal", "Leo", "Romance Sim"]]
        got = self.read([("Sims", sims, None)])
        self.assertEqual(got["layout"], "Serencie93's tracker")
        self.assertEqual(got["notes"], [{"guid": "g1", "text": "Romance Sim"}])

    def test_a_married_name_with_the_maiden_name_in_brackets(self):
        """"Cassandra Lothario (nee Goth)" in the sheet; still Cassandra Goth in the save."""
        rows = [["Household", "Last Name", "First Name", "Notes"], ["LOTHARIO", "Lothario (née Goth)", "Mortimer", "Odd but fine"]]
        self.assertEqual(self.read([("Sheet1", rows, None)])["notes"], [{"guid": "g2", "text": "Odd but fine"}])

    def test_a_home_made_tracker_with_other_headings(self):
        """7.55: a custom tracker: a title and a blank row first, "Given name" / "Surname" / "Family", and
        "Comments" and "Plans" for the notes."""
        rows = [["My Pleasantview save"], [], ["#", "Family", "Given name", "Surname", "Age", "Comments", "Plans"],
                ["1", "Pleasant", "Mary-Sue", "Pleasant", "Adult", "Suspicious", "Hire a detective"]]
        got = self.read([("Main", rows, None)])
        self.assertEqual(got["layout"], "a tracking spreadsheet")
        self.assertEqual(got["notes"], [{"guid": "g3", "text": "Suspicious"}, {"guid": "g3", "text": "Upcoming: Hire a detective"}])

    def test_one_name_column_either_way_round(self):
        rows = [["Sim", "Notes"], ["Mary-Sue Pleasant", "One"], ["Pleasant, Daniel", "Two"], ["Don", "Only a first name"],
                ["Cassandra Lothario (nee Goth)", "Not in this save"]]
        got = self.read([("Sheet1", rows, None)])
        self.assertEqual(got["notes"], [{"guid": "g3", "text": "One"}, {"guid": "g4", "text": "Two"}])
        self.assertEqual(got["unmatched"], ["Don", "Cassandra Lothario (nee Goth)"])

    def test_a_sheet_without_names_isnt_read(self):
        rows = [["Household", "Funds", "Notes"], ["Pleasant", "5000", "Rich"]]
        got = self.read([("Sheet1", rows, None)])
        self.assertEqual((got["layout"], got["notes"], got["matched"]), (None, [], 0))

    def test_two_sims_with_one_name_arent_guessed(self):
        rows = [["Household", "Last Name", "First Name", "Notes"], ["SMITH", "Smith", "John", "Which one?"]]
        got = self.read([("Sheet1", rows, None)])
        self.assertEqual((got["notes"], got["unmatched"]), ([], ["John Smith"]))

    def test_the_trackers_own_export_reads_back(self):
        got = rotimport.tracker_import(rotimport.read_sheets(write_workbook(server.pleasant_sheets(FanSheetTests.hood())), "x.xlsx"),
                                       FanSheetTests.hood()["sims"], [{"id": 1, "name": "Pleasant"}])
        self.assertEqual(got["layout"], "Pleasant Sims' tracker")
        self.assertGreaterEqual(got["matched"], 1)

    @staticmethod
    def hood():
        sim = {"guid": "0000a001", "first": "Mary-Sue", "last": "Pleasant", "age": "Adult", "dead": False, "gone": False,
               "playable": True, "gender": "Female", "career": "", "job": "", "level": "", "household": "Pleasant",
               "family_id": 1, "skills": {}, "personality": {}, "asp_points": 0, "turn_ons": [], "turn_offs": [], "hobbies": {},
               "aspiration": "", "zodiac": "", "ltw": "", "hobby": "", "partner": "", "tree": {"parents": [], "spouses": [], "siblings": [], "children": []}}
        return {"name": "Test", "sims": [sim], "families": [{"id": 1, "name": "Pleasant", "lot": 11, "funds": 0, "household": True,
                                                            "members": ["0000a001"]}], "notes": {}, "rotation": {"order": [1]}, "prefs": {}}


class RoundFindServerTests(TempCase):
    def setUp(self):
        super().setUp()
        sims = [{"guid": "0000a00%d" % f["id"], "first": "A", "last": f["name"], "age": "Adult", "dead": False, "gone": False,
                 "playable": True, "gender": "Female", "career": "", "job": "", "level": "", "funds": 0, "household": f["name"],
                 "family_id": f["id"], "skills": {}, "personality": {}, "asp_points": 0, "turn_ons": [], "turn_offs": [],
                 "hobbies": {}, "aspiration": "", "zodiac": "", "ltw": "",
                 "tree": {"parents": [], "spouses": [], "siblings": [], "children": []}} for f in FAMS]
        fams = [{"id": f["id"], "name": f["name"], "lot": 10 + f["id"], "funds": 0, "household": True,
                 "members": ["0000a00%d" % f["id"]], "lot_saved": None, "area": "",
                 "about": "Rotation 9 starts with them" if f["id"] == 1 else ""} for f in FAMS]
        self.store.ingest({"id": self.home, "stamp": time.time(), "name": "Test Valley", "rels": [], "families": fams, "sims": sims})
        self.port = self.start_server().server_address[1]

    def req(self, body):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("POST", f"/api/roundfind/{self.home}", json.dumps(body), headers={"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"})
        r = c.getresponse()
        out = r.status, json.loads(r.read())
        c.close()
        return out

    def test_the_pattern_reaches_the_page_but_copies_play_times_dont(self):
        snap = {"sims": [], "families": [{"id": 1, "name": "Pleasant", "household": True, "lot": 11, "lot_saved": 50, "members": [], "funds": 0}]}
        self.store.add_copies(self.home, [(100, "a", snap)], {"sims": [], "families": []})
        h = self.store.hood(self.home)
        self.assertNotIn("copy_plays", h["prefs"])
        self.assertEqual(h["rotation"]["pattern"]["of"], 4)

    def test_import_route_picks_previews_applies_and_skips_what_is_there(self):
        """7.55: step pick shows what a tracking spreadsheet adds (nothing changed); step apply adds the notes; a
        second import of the same sheet adds nothing new."""
        path = os.path.join(self.data, "mine.xlsx")
        rows = [["Household", "Last Name", "First Name", "Notes"], ["PLEASANT", "Pleasant", "A", "Founder of the hood"]]
        with open(path, "wb") as f:
            f.write(write_workbook([("Sheet1", rows, None)]))
        real = server.pick_file
        server.pick_file = lambda *a, **k: path
        self.addCleanup(setattr, server, "pick_file", real)

        def imp(body):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            c.request("POST", f"/api/import/{self.home}", json.dumps(body), headers={"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"})
            r = c.getresponse()
            out = r.status, json.loads(r.read())
            c.close()
            return out
        code, got = imp({"step": "pick"})
        self.assertEqual((code, got["notes"], got["matched"]), (200, [{"guid": "0000a001", "text": "Founder of the hood"}], 1))
        self.assertEqual(self.store.journal(self.home), {}, "nothing added yet")
        code, done = imp({"step": "apply", "token": got["token"]})
        self.assertEqual((code, len(done["added"])), (200, 1))
        self.assertEqual([n["text"] for n in self.store.journal(self.home)["0000a001"]], ["Founder of the hood"])
        self.assertEqual(imp({"step": "apply", "token": got["token"]})[0], 409, "a token is used once")
        self.assertEqual(imp({"step": "pick"})[1]["notes"], [], "already there: not added twice")

    def test_found_in_the_save(self):
        code, got = self.req({"source": "save"})
        self.assertEqual(code, 200)
        self.assertEqual([(x["n"], x["where"]) for x in got["found"]], [(9, "the Pleasant household's story")])
        self.assertEqual(self.req({"source": "elsewhere"})[0], 400)

    @unittest.skipUnless(os.name == "nt", "Windows' own file window")
    def through_the_real_picker(self, path):
        """(plan 201) pick_file itself, with only Windows' last call stood in for: since 6.40 it failed before that call,
        and every test swapped the whole picker, so none saw it."""
        import ctypes
        from unittest import mock
        real, seen = ctypes.WinDLL, []

        def choose(ofn):   # (as Windows does: writes the name into the buffer it was given)
            o = ofn._obj
            seen.append((o.lpstrTitle, o.lpstrFilter, o.nMaxFile))
            ctypes.memmove(ctypes.cast(ctypes.byref(o, type(o).lpstrFile.offset), ctypes.POINTER(ctypes.c_void_p))[0],
                           ctypes.create_unicode_buffer(path), (len(path) + 1) * ctypes.sizeof(ctypes.c_wchar))
            return 1
        comdlg = type("comdlg32", (), {"GetOpenFileNameW": staticmethod(choose)})
        picker = next(f for mod, name, f in self._real_openers if name == "pick_file")
        with mock.patch.object(ctypes, "WinDLL", lambda name, *a, **k: comdlg if name == "comdlg32" else real(name, *a, **k)), \
                mock.patch.object(server, "pick_file", picker):
            code, got = self.req({"source": "sheet"})
        self.assertEqual((code, got.get("file"), got.get("round")), (200, "My rotation.csv", 21), got)
        self.assertEqual(seen, [("Choose your rotation spreadsheet", "Spreadsheets (*.xlsx, *.csv)", 1024)])

    def test_a_spreadsheet_chosen_in_windows_own_picker(self):
        self.assertEqual(self.req({"source": "sheet"}), (200, {"cancelled": True}))
        self.assertEqual(self.opened, ["pick_file"], "only Windows' own picker chooses the file")
        self.opened.clear()
        path = os.path.join(self.tmp, "My rotation.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write("Household,Round\nDreamer,21\nGoth,21\n")
        server.pick_file = lambda *a, **k: path
        code, got = self.req({"source": "sheet"})
        self.assertEqual((code, got["file"], got["round"], got["order"]), (200, "My rotation.csv", 21, [4, 2]))
        self.assertEqual(got["missing"], ["Broke", "Pleasant"])
        self.assertIsNone(self.store.hood_prefs(self.home).get("round_set"), "nothing changes until the page says so")
        self.through_the_real_picker(path)
        with open(path, "wb") as f:
            f.write(b"PK\x03\x04 damaged")
        code, got = self.req({"source": "sheet"})
        self.assertEqual(got["error"], "Couldn't read My rotation.csv: it isn't a spreadsheet Excel can open. Try again.")


if __name__ == "__main__":
    unittest.main()
