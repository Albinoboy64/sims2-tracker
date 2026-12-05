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

    def test_bad_values_are_refused(self):
        for bad in (5, {"n": 0, "at": 1}, {"n": True, "at": 1}, {"n": 3}, {"n": 3, "at": "x"}, {"n": 3, "at": 1, "x": 1}):
            with self.assertRaises(ValueError, msg=bad):
                self.store.set_hood_pref(self.home, "round_set", bad)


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

    def test_found_in_the_save(self):
        code, got = self.req({"source": "save"})
        self.assertEqual(code, 200)
        self.assertEqual([(x["n"], x["where"]) for x in got["found"]], [(9, "the Pleasant household's story")])
        self.assertEqual(self.req({"source": "elsewhere"})[0], 400)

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
        with open(path, "wb") as f:
            f.write(b"PK\x03\x04 damaged")
        code, got = self.req({"source": "sheet"})
        self.assertEqual(got["error"], "Couldn't read My rotation.csv: it isn't a spreadsheet Excel can open. Try again.")


if __name__ == "__main__":
    unittest.main()
