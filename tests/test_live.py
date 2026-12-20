"""Live data through the tracker bridge (live.py, TS2Tracker.lua bridge 3 to 11). Never touches the game or real saves."""
import json
import os
import re
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import bridge  # noqa: E402
import live  # noqa: E402

REPO = os.path.dirname(HERE)
LUA = os.path.join(REPO, "TS2Tracker.lua")

try:
    from lupa import lua51
except ImportError:   # a dev-only checker; the rest of the tests don't need it
    lua51 = None


def snapshot(sims=None, rels=None, clock=None, **extra):
    d = {"v": 1, "bridge": 2, "t": 1_780_000_000, "up": 12.0, "ext": "1.0.0-LC", "where": "lot", "hood": None, "lot": None,
         "every": 5, "ms": 1.5, "clock": clock if clock is not None else {"0": 17, "5": 2, "9": 1, "10": 11, "16": 2, "17": 0},
         "sims": sims if sims is not None else [], "rels": rels if rels is not None else []}
    d.update(extra)
    return d


def person(**over):
    p = {str(i): 0 for i in range(0, 230)}
    p.update({"2": 400, "3": 450, "5": 700, "6": 600, "7": 100, "9": 1000, "10": 850, "11": 0, "12": 300, "15": 0,
              "17": 0, "18": 210, "31": 24, "63": 65516, "82": 100, "91": 20, "156": 28, "161": 850, "228": 0})
    p.update({str(k): v for k, v in over.items()})
    return {k: v for k, v in p.items() if int(k) in {2, 3, 5, 6, 7, 9, 10, 11, 12, 15, 17, 18, 31, 46, 58, 63, 82, 91,
                                                       156, 160, 161, 162, 178, 216, 217, 228, 80, 166, 155} | set(range(124, 142)) | set(range(204, 214))}


HOOD = {
    "sims": [{"guid": "aaaa0001", "instance": 24, "first": "Don", "performance": 10, "fitness": 90, "age_days_left": 20,
              "hobbies": {}},
             {"guid": "aaaa0002", "instance": 1, "first": "Mortimer", "performance": None, "fitness": 90, "age_days_left": 9},
             {"guid": "aaaa0003", "instance": 99, "first": "Bella"}],
    "families": [{"id": 1, "name": "Goth", "household": True}],
    "lots": [{"id": 11, "name": "165 Sim Lane", "area": ""}],
    "rels": [["aaaa0001", "aaaa0003", 30, 60, 1, 0], ["aaaa0003", "aaaa0002", 10, 10, 0, 0], ["aaaa0003", "aaaa0001", 5, 5, 0, 0]],
}


class LiveTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, "TS2Tracker"))
        self.p = os.path.join(self.tmp, "TS2Tracker", "live.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, text):
        with open(self.p, "w", encoding="utf-8") as f:
            f.write(text if isinstance(text, str) else json.dumps(text))

    def test_index_matches_the_save_offsets(self):
        self.assertEqual(live.index(0x8A), 63)          # job performance, the game's own label
        self.assertEqual(live.SKILL_IDX["cleaning"], 9)
        self.assertEqual(live.SKILL_IDX["logic"], 18)
        self.assertEqual(live.PERSONALITY_IDX["nice"], 2)
        self.assertEqual(live.I_INFLUENCE, 178)
        self.assertEqual(live.I_REPUTATION, 228)
        self.assertEqual(live.I_HOBBY, 204)
        self.assertEqual(live.I_INTERESTS, 124)

    def test_reads_a_good_snapshot(self):
        self.put(snapshot(sims=[{"obj": 49, "nid": 24, "name": "N001_User00011 - Don", "p": person(),
                                 "m": {"3": 47, "5": 93, "7": 44, "9": -3, "13": 60}}],
                          rels=[[24, 1, 47, 49152, 15, 1], [24, 1, None, None, None, None]]))
        s = live.read(self.tmp)
        self.assertTrue(s["fresh"])
        self.assertEqual(s["where"], "lot")
        self.assertEqual(s["sims"][0]["hood"], "N001")
        self.assertEqual(s["sims"][0]["first"], "Don")
        self.assertEqual(s["rels"], [[24, 1, 47, 49152, 15, 1]])   # the empty one is dropped

    def test_a_name_that_isnt_utf8_doesnt_blank_the_view(self):
        """Audit EX5: one byte from another code page (an é given as 0xE9) made every snapshot from that lot unreadable."""
        text = json.dumps(snapshot(sims=[{"obj": 49, "nid": 24, "name": "N001_User00011 - RENE", "p": person(), "m": {}}]))
        with open(self.p, "wb") as f:
            f.write(text.encode("utf-8").replace(b"RENE", bytes([0x52, 0x65, 0x6E, 0xE9])))
        s = live.read(self.tmp)
        self.assertTrue(s and s["sims"], "the Sims are still read")
        self.assertTrue(s["sims"][0]["first"].startswith("Ren"))

    def test_the_bridges_own_pace_is_read(self):
        """Audit EX7: the bridge slows down on a big lot, and the tracker kept setting it back to every 5 s."""
        for every, want in ((15, 15), (90, None), ("x", None)):
            self.put(snapshot(every=every))
            self.assertEqual(live.read(self.tmp)["every"], want, every)

    def test_bad_files_are_ignored(self):
        for text in ("", "{", '{"v":1,"sims":[NaN]}', "[1,2]", '{"v":2}', "x" * 10, '{"v":1}' + " " * live.MAX_BYTES):
            self.put(text)
            self.assertIsNone(live.read(self.tmp), text[:20])
        self.assertIsNone(live.read(os.path.join(self.tmp, "nothing")))

    def test_a_pet_number_that_only_looks_like_digits_is_left_out(self):
        """Audit 20 Dec: "²" passes str.isdigit but int() refuses it, so the whole snapshot was lost."""
        self.put(snapshot(pets={"²": {"3510116837": 5}, "24": {"3510116837": 7}}))
        s = live.read(self.tmp)
        self.assertEqual(s["pets"], {24: {"Come here": 7}})

    def test_a_file_caught_half_written_shows_the_last_good_one_for_a_moment(self):
        """7.33: the page asks every 3 s; a full lot's file is ~40 KB, so a read could land mid-write and blank the view."""
        good = snapshot(sims=[{"nid": 24, "name": "N001_User00011 - Don", "p": {"9": 90}, "m": {"7": 2}}])
        self.put(good)
        first = live.read(self.tmp)
        self.assertTrue(first and first["sims"])
        text = json.dumps(good)
        self.put(text[: len(text) // 2])                       # the game is writing it
        self.assertEqual(live.read(self.tmp)["sims"], first["sims"])
        p, (raw, d, when) = self.p, live._LAST[self.p]
        live._LAST[p] = (raw, d, when - live.HALF_WRITTEN - 1)   # but not for long
        self.assertIsNone(live.read(self.tmp))
        self.put(dict(good, every=7))   # one it hasn't seen
        parses = []
        real = bridge._strict   # (the one reader of the file, bridge.read_live_file, parses it)
        bridge._strict = lambda s: parses.append(1) or real(s)
        self.addCleanup(setattr, bridge, "_strict", real)
        live.read(self.tmp)
        live.read(self.tmp)
        self.assertEqual(len(parses), 1, "an unchanged file is parsed once")
        self.put(dict(good, every=10))
        self.assertEqual(live.read(self.tmp)["every"], 10, "and a changed one again, even within the same clock tick")

    def test_bad_values_are_dropped(self):
        self.put(snapshot(sims=[{"nid": "24", "p": {}}, {"nid": 0}, {"nid": 5, "name": 7, "p": {"x": 1, "2": True, "3": 1e99, "5": 300},
                                                                  "m": {"99": 1, "7": "a", "8": 50}}, "junk"] + [{"nid": 6}] * 100,
                          rels=[[1, 1, 0, 0, 0, 0], [1, 2, 3], "x", [1, 2, 3, 4, 5, 6]], clock="noon"))
        s = live.read(self.tmp)
        self.assertEqual(len(s["sims"]), 37)    # of the first 40 entries, the 3 bad ones dropped
        self.assertEqual(s["sims"][0], {"nid": 5, "hood": None, "first": None, "obj": None, "act": None, "person": {5: 300}, "motives": {8: 50}})
        self.assertEqual(s["rels"], [[1, 2, 3, 4, 5, 6]])
        self.assertEqual(s["clock"], {})

    def test_stale_after_30_seconds(self):
        self.put(snapshot())
        self.assertFalse(live.read(self.tmp, now=time.time() + 31)["fresh"])
        self.assertTrue(live.read(self.tmp, now=time.time() + 5)["fresh"])

    def test_fields_like_the_save_reader(self):
        f = live.sim_fields({int(k): v for k, v in person().items()}, {3: 47, 7: 44, 9: 65533, 13: 60}, HOOD["sims"][0])
        self.assertEqual(f["skills"]["cleaning"], 10.0)
        self.assertEqual(f["skills"]["cooking"], 8.5)
        self.assertEqual(f["personality"], {"neat": 1, "outgoing": 6, "active": 4, "playful": 7, "nice": 4})
        self.assertEqual(f["performance"], -20)          # 65516 is -20 as a signed number
        self.assertEqual(f["fitness"], 90)
        self.assertEqual(f["age_days_left"], 20, "the countdown (person data 91), not the stage length (156)")
        g = live.sim_fields({int(k): v for k, v in person(**{"91": 65535}).items()}, {}, HOOD["sims"][0])
        self.assertEqual(g["age_days_left"], -1, "signed: overdue while asleep")
        g = live.sim_fields({int(k): v for k, v in person(**{"91": 0}).items()}, {}, HOOD["sims"][0])
        self.assertEqual(g["age_days_left"], 0, "0 is the last day, not unknown")
        self.assertEqual(f["asp_points"], 8500)
        self.assertEqual(f["needs"]["hunger"], 44)
        self.assertEqual(f["needs"]["bladder"], -3)
        self.assertEqual(f["mood"], 47)
        self.assertNotIn("energy", f["needs"])           # the game didn't answer that one
        # Mortimer has no job: no performance, even if the game has a number there
        self.assertNotIn("performance", live.sim_fields({63: 5}, {}, HOOD["sims"][1]))

    def test_for_hood_matches_sims_household_and_lot(self):
        self.put(snapshot(sims=[{"nid": 24, "name": "N001_User00011 - Don", "p": person(), "m": {"7": 44}},
                                {"nid": 1, "name": "N001_User00000 - Mortimer", "p": person(), "m": {"7": 24}},
                                {"nid": 500, "name": "N001_User00500 - Ada", "p": {}, "m": {}},
                                {"nid": 7, "name": "G001_User00007 - Elsewhere", "p": {}, "m": {}}],
                          rels=[[24, 1, 47, 15 | 0xC000, 15, 1], [24, 77, 1, 1, 1, 1], [1, 24, 5, None, 6, 0]]))
        asked = []
        v = live.for_hood(live.read(self.tmp), 3, lambda k: asked.append(k) or HOOD)
        self.assertEqual(asked, ["3~N001"])
        self.assertEqual(v["hood"], "3~N001")
        self.assertEqual(set(v["sims"]), {"aaaa0001", "aaaa0002"})
        self.assertEqual(v["new"], ["Ada"])
        self.assertEqual(v["rels"], [["aaaa0001", "aaaa0002", 47, 15, 15], ["aaaa0002", "aaaa0001", 5, 6, None]])
        self.assertEqual(v["household"], {"id": 1, "name": "Goth"})
        self.assertEqual(v["lot"], "165 Sim Lane")
        self.assertEqual(v["clock"]["text"], "5:02 pm")
        self.assertIsNone(live.for_hood(live.read(self.tmp), 3, lambda k: None)["hood"])

    def test_for_hood_says_which_area_the_lot_is_in(self):
        """Lot numbers are shared by a neighbourhood and its areas, so a Downtown lot says the game is Downtown."""
        hood = dict(HOOD, lots=HOOD["lots"] + [{"id": 30, "name": "Club Zap", "area": "downtown"}])
        self.put(snapshot(sims=[{"nid": 24, "name": "N001_User00011 - Don", "p": person(), "m": {}}],
                          clock={"0": 17, "9": 1, "10": 30}))
        v = live.for_hood(live.read(self.tmp), 3, lambda k: hood)
        self.assertEqual((v["lot"], v["lot_id"], v["area"]), ("Club Zap", 30, "downtown"))
        self.put(snapshot(sims=[{"nid": 24, "name": "N001_User00011 - Don", "p": person(), "m": {}}]))
        v = live.for_hood(live.read(self.tmp), 3, lambda k: hood)
        self.assertEqual((v["lot"], v["lot_id"], v["area"]), ("165 Sim Lane", 11, ""))

    def test_ghosts_and_community_lots(self):
        """(17 Dec sitting) Seth Zaidi's ghost was listed as the Repairman (his old job); a restaurant Downtown had its
        value worded like the household's home."""
        hood = dict(HOOD, sims=HOOD["sims"] + [{"guid": "aaaa0009", "instance": 40, "first": "Seth", "dead": True}],
                    lots=HOOD["lots"] + [{"id": 30, "name": "Bernard's", "area": "downtown", "type": 1},
                                         {"id": 31, "name": "Flat 1", "area": "", "type": 9}])
        sims = [{"nid": 24, "name": "N001_User00011 - Don", "p": person(), "m": {}},
                {"nid": 40, "name": "N001_User00012 - Seth", "p": person(**{"155": 16}), "m": {}}]
        self.put(snapshot(sims=sims, clock={"0": 17, "9": 1, "10": 30}))
        v = live.for_hood(live.read(self.tmp), 3, lambda k: hood)
        self.assertTrue(v["sims"]["aaaa0009"]["ghost"])
        self.assertNotIn("role", v["sims"]["aaaa0009"])
        self.assertNotIn("ghost", v["sims"]["aaaa0001"])
        self.assertTrue(v["community"])
        # (Live link 21) a pet's commands on their own fields, a business's takings on the view
        with open(self.p, encoding="utf-8") as f:
            d = json.load(f)
        d["pets"], d["biz"] = {"40": {str(0xF12C5FAC): 450, "999": 5}}, {"t": [10, 30, 20, 2]}
        with open(self.p, "w", encoding="utf-8") as f:
            json.dump(d, f)
        v = live.for_hood(live.read(self.tmp), 3, lambda k: hood)
        self.assertEqual(v["sims"]["aaaa0009"]["commands"], {"Shake": 450})
        self.assertEqual(v["biz"], {"profit": 10, "income": 30, "expenses": 20, "hours": 2})
        for lot in (31, 11):   # an apartment, and a lot record without a type: a home
            self.put(snapshot(sims=sims, clock={"0": 17, "9": 1, "10": lot}))
            self.assertFalse(live.for_hood(live.read(self.tmp), 3, lambda k: hood)["community"], lot)

    def test_household_members_not_found_are_listed(self):
        """7.43 (Smiths, Strangetown): with only some of the household found, the rest show as not seen on the lot,
        and Sims outside the household, townies too, are visitors."""
        hood = dict(HOOD, sims=HOOD["sims"] + [{"guid": "aaaa0004", "instance": 4, "first": "Cassandra"},
                                               {"guid": "aaaa0005", "instance": 5, "first": "Gunther", "dead": True},
                                               {"guid": "aaaa0006", "instance": 6, "first": "Katelyn"}],
                    families=[{"id": 1, "name": "Goth", "household": True, "lot": 11,
                               "members": ["aaaa0002", "aaaa0004", "aaaa0005"]}])
        self.put(snapshot(sims=[{"nid": 1, "name": "N001_User00000 - Mortimer", "p": person(), "m": {}},
                                {"nid": 6, "name": "N001_User00006 - Katelyn", "p": person(), "m": {}}]))
        v = live.for_hood(live.read(self.tmp), 3, lambda k: hood)
        self.assertEqual(v["unseen"], ["aaaa0004"], "not Mortimer (found) or Gunther (dead)")
        self.assertTrue(v["sims"]["aaaa0006"].get("visitor"))
        self.assertFalse(v["sims"]["aaaa0002"].get("visitor"))
        # away from home (a community lot): the rest of the household isn't expected there
        self.put(snapshot(sims=[{"nid": 1, "name": "N001_User00000 - Mortimer", "p": person(), "m": {}}],
                          clock={"0": 17, "9": 1, "10": 30}))
        self.assertEqual(live.for_hood(live.read(self.tmp), 3, lambda k: hood)["unseen"], [])

    def test_an_update_made_while_the_game_runs_waits_for_a_restart(self):
        """Owner, 5 Dec 2026: the Live link was updated with the game open, and the game kept running the old one
        (it reads its Lua files only when it starts), so the fixes didn't show. The tracker now says so."""
        import bridge
        os.makedirs(os.path.join(self.tmp, "Lua"))
        with open(os.path.join(self.tmp, "Lua", "TS2Tracker.lua"), "w", encoding="utf-8") as f:
            f.write(bridge.MARK + " (bridge version 10)" + chr(10) + "local BRIDGE = 10" + chr(10))
        self.assertEqual(bridge.script_version(os.path.join(self.tmp, "Lua", "TS2Tracker.lua")), 10)
        self.assertTrue(bridge.needs_restart(self.tmp, 7))
        self.assertFalse(bridge.needs_restart(self.tmp, 10))
        self.assertFalse(bridge.needs_restart(self.tmp, None), "an old bridge that doesn't say its version")
        self.put(snapshot(bridge=7))
        st = bridge.status(self.tmp)
        self.assertTrue(st["restart"])
        self.put(snapshot(bridge=10))
        self.assertFalse(bridge.status(self.tmp)["restart"])
        self.assertEqual(bridge.script_version(LUA), int(re.search(r"local BRIDGE = (\d+)", __import__("pathlib").Path(LUA).read_text(encoding="utf-8")).group(1)))

    def test_turn_days_aspiration_and_changes_since_the_save(self):
        """7.49: Sim days since the last save (the age bars' drop, as Rotation counts), the aspiration meter, and
        the skills and relationships that changed since the save."""
        saved_skills = dict(live.sim_fields({int(k): v for k, v in person().items()}, {})["skills"], cooking=2.5, logic=5.0)
        hood = dict(HOOD, sims=[dict(HOOD["sims"][0], skills=saved_skills, age_days_left=20, age="Adult"),
                                dict(HOOD["sims"][1], age_days_left=9, age="Adult"), HOOD["sims"][2]],
                    families=[{"id": 1, "name": "Goth", "household": True, "lot": 11, "members": ["aaaa0001", "aaaa0002"]}],
                    rels=[["aaaa0001", "aaaa0002", 30, 60, 1, 0], ["aaaa0002", "aaaa0001", 10, 10, 0, 0]])
        don = person(**{"91": 17, "58": 0x13, str(live.SKILL_IDX["cooking"]): 350, str(live.SKILL_IDX["logic"]): 520,
                        "160": 65531})   # 3 days on; Cooking 3.5, Logic 5.2; meter -5
        mort = person(**{"91": 6, "31": 1, "58": 0x13})
        self.put(snapshot(sims=[{"nid": 24, "name": "N001_User00011 - Don", "p": don, "m": {}},
                                {"nid": 1, "name": "N001_User00000 - Mortimer", "p": mort, "m": {}}],
                          rels=[[24, 1, 45, 0, 60, 0], [1, 24, 12, 0, 10, 0]]))
        v = live.for_hood(live.read(self.tmp), 3, lambda k: hood)
        self.assertEqual(v["days_since_save"], 3)
        self.assertEqual(v["sims"]["aaaa0001"]["asp_meter"], -5)
        c = v["changes"]
        self.assertEqual(c["aaaa0001"]["skills"], {"cooking": 1}, "whole points only: Logic 5.0 to 5.2 isn't one")
        self.assertEqual(c["aaaa0001"]["rels"], [["aaaa0002", 15]])
        self.assertNotIn("rels", c.get("aaaa0002", {}), "a move of 2 isn't worth showing")
        # a Sim who grew up since the save doesn't count; nothing found, nothing said
        self.put(snapshot(sims=[{"nid": 24, "name": "N001_User00011 - Don", "p": person(**{"91": 25, "58": 0x33}), "m": {}}]))
        self.assertIsNone(live.for_hood(live.read(self.tmp), 3, lambda k: hood)["days_since_save"])
        # Live links 16-18 asked for the stage length (156) and not the countdown: no age reading, and Live asks for
        # the update (Part 6 of the 3D plan)
        old = {k: v for k, v in don.items() if k != "91"}
        self.put(snapshot(sims=[{"nid": 24, "name": "N001_User00011 - Don", "p": old, "m": {}}], bridge=18))
        v = live.for_hood(live.read(self.tmp), 3, lambda k: hood)
        self.assertIsNone(v["days_since_save"])
        self.assertNotIn("age_days_left", v["sims"]["aaaa0001"])
        self.assertTrue(v["old_ages"])
        self.put(snapshot(sims=[{"nid": 24, "name": "N001_User00011 - Don", "p": don, "m": {}}], bridge=19))
        self.assertFalse(live.for_hood(live.read(self.tmp), 3, lambda k: hood)["old_ages"])

    def test_turn_days_leave_out_sims_who_grew_up(self):
        """Audit after 7.51: twins saved as babies with 3 days left are toddlers with 2 left after 5 Sim days. Their
        new bar's "drop" of 1 made the median 1; they're left out now, and a bar at 0 counts as 0, not as saved."""
        sims = [{"guid": "p1", "instance": 1, "first": "Mum", "age": "Adult", "age_days_left": 20},
                {"guid": "t1", "instance": 2, "first": "Ann", "age": "Baby", "age_days_left": 3},
                {"guid": "t2", "instance": 3, "first": "Bea", "age": "Baby", "age_days_left": 3},
                {"guid": "y1", "instance": 4, "first": "Uni", "age": "Young Adult", "age_days_left": 5}]
        hood = {"sims": sims, "families": [{"id": 1, "name": "Twin", "household": True, "lot": 11, "members": ["p1", "t1", "t2", "y1"]}],
                "lots": [], "rels": []}
        self.put(snapshot(sims=[{"nid": 1, "name": "N001_User00001 - Mum", "p": person(**{"31": 1, "91": 15, "58": 0x13}), "m": {}},
                                {"nid": 2, "name": "N001_User00002 - Ann", "p": person(**{"31": 2, "91": 2, "58": 0x02}), "m": {}},
                                {"nid": 3, "name": "N001_User00003 - Bea", "p": person(**{"31": 3, "91": 2, "58": 0x02}), "m": {}},
                                {"nid": 4, "name": "N001_User00004 - Uni", "p": person(**{"31": 4, "91": 0, "58": 0x13}), "m": {}}]))
        v = live.for_hood(live.read(self.tmp), 3, lambda k: hood)
        self.assertEqual(v["days_since_save"], 5, "Mum's 5 and the student's 5 (Young Adult saved, Adult code live)")

    def test_selected_sim_and_what_each_is_doing(self):
        """7.50 (bridge 12): the Sim the player has selected (simulator global 3, an object id), and what each Sim is
        busy with: another Sim on the lot, an object by its short name, or an NPC; and whether they chose it."""
        self.put(snapshot(sims=[{"obj": 49, "nid": 24, "name": "N001_User00011 - Don", "p": person(**{"166": 1}), "m": {},
                                 "act": {"obj": 197, "name": "N001_User00000 - Mortimer"}},
                                {"obj": 197, "nid": 1, "name": "N001_User00000 - Mortimer", "p": person(), "m": {},
                                 "act": {"obj": 812, "name": "Bed - Double - Cheap"}},
                                {"obj": 300, "nid": 99, "name": "N001_User00099 - Bella", "p": person(), "m": {},
                                 "act": {"obj": 9, "name": "NPC - Mail Carrier"}}],
                          clock={"0": 17, "3": 197, "9": 1, "10": 11}))
        v = live.for_hood(live.read(self.tmp), 3, lambda k: HOOD)
        self.assertEqual(v["selected"], "aaaa0002")
        self.assertEqual(v["sims"]["aaaa0001"]["doing"], {"auto": True, "with": "aaaa0002"})
        self.assertEqual(v["sims"]["aaaa0002"]["doing"], {"auto": False, "what": "Bed", "full": "Bed - Double - Cheap"})
        self.assertEqual(v["sims"]["aaaa0003"]["doing"]["what"], "Mail Carrier")
        # bad or missing values: nothing made up
        self.put(snapshot(sims=[{"obj": "x", "nid": 24, "name": "N001_User00011 - Don", "p": person(), "m": {}, "act": {"name": 5}}],
                          clock={"0": 17, "3": 49}))
        v = live.for_hood(live.read(self.tmp), 3, lambda k: HOOD)
        self.assertIsNone(v["selected"])
        self.assertNotIn("doing", v["sims"]["aaaa0001"])

    def test_money_and_weather(self):
        """7.51 (bridge 13): the household's money (globals 13 and 14) with the change since the save, and Seasons'
        weather by the game's own names; anything unknown is dropped."""
        hood = dict(HOOD, families=[{"id": 1, "name": "Goth", "household": True, "lot": 11, "funds": 7190,
                                     "members": ["aaaa0001", "aaaa0002"]}])
        self.put(snapshot(sims=[{"nid": 24, "name": "N001_User00011 - Don", "p": person(), "m": {}}],
                          clock={"0": 17, "9": 1, "10": 11, "13": 7225, "14": 0},
                          weather={"season": "Fall", "precip": "Rain", "intensity": "Light", "temp": 2}))
        v = live.for_hood(live.read(self.tmp), 3, lambda k: hood)
        self.assertEqual(v["funds"], {"now": 7225, "saved": 7190})
        self.assertEqual(v["weather"], {"season": "Autumn", "precip": "rain", "intensity": "light"})
        self.put(snapshot(sims=[{"nid": 24, "name": "N001_User00011 - Don", "p": person(), "m": {}}],
                          clock={"0": 17, "9": 1, "13": 1500, "14": 12},
                          weather={"season": "<b>", "precip": "None", "intensity": 3}))
        v = live.for_hood(live.read(self.tmp), 3, lambda k: hood)
        self.assertEqual(v["funds"]["now"], 121500)
        self.assertEqual(v["weather"], {}, "only the game's own names")
        # (bridge 20, phase 3.3) snow on the ground 0-2 and a cloudy sky, as numbers; anything else dropped
        for w, want in (({"season": "Winter", "ground": 2, "sky": 1}, {"season": "Winter", "ground": 2, "cloudy": True}),
                        ({"ground": 0, "sky": 0}, {"ground": 0, "cloudy": False}),
                        ({"ground": 3, "sky": "1"}, {}), ({"ground": True, "sky": 2}, {})):
            self.put(snapshot(sims=[{"nid": 24, "name": "N001_User00011 - Don", "p": person(), "m": {}}], clock={"0": 17, "9": 1}, weather=w))
            self.assertEqual(live.for_hood(live.read(self.tmp), 3, lambda k: hood)["weather"], want, w)

    def test_home_values_and_visitor_jobs(self):
        """7.53 (bridge 15): bills, the lot's and objects' value, free will and ageing; a service Sim's job."""
        self.put(snapshot(sims=[{"nid": 24, "name": "N001_User00011 - Don", "p": person(**{"155": 19}), "m": {}}],
                          clock={"0": 17, "9": 1, "10": 11, "30": 0, "38": 401, "39": 25, "42": 0, "46": 8, "47": 800, "48": 23, "49": 452}))
        v = live.for_hood(live.read(self.tmp), 3, lambda k: HOOD)
        self.assertEqual(v["home"], {"bills": [401, 25], "lot_value": 8800, "objects_value": 23452, "free_will": 0, "ageing": False})
        self.assertEqual(v["sims"]["aaaa0001"]["role"], "Maid")
        self.put(snapshot(sims=[{"nid": 24, "name": "N001_User00011 - Don", "p": person(), "m": {}}],
                          clock={"0": 17, "38": -5, "39": 1, "46": 1, "47": 5000, "42": 7}))
        v = live.for_hood(live.read(self.tmp), 3, lambda k: HOOD)
        self.assertEqual(v["home"], {}, "nothing that doesn't make sense")
        self.assertNotIn("role", v["sims"]["aaaa0001"])

    def test_clock_text(self):
        self.assertEqual(live.clock_text({0: 0, 5: 7})["text"], "12:07 am")
        self.assertEqual(live.clock_text({0: 12, 5: 30})["text"], "12:30 pm")
        self.assertIsNone(live.clock_text({0: 25, 5: 0}))
        self.assertIsNone(live.clock_text({}))

    def test_want_pairs_and_file(self):
        view = {"sims": {"aaaa0001": {}, "aaaa0002": {}}}
        pairs = live.want_pairs(view, HOOD)
        self.assertEqual(pairs, [(24, 99), (99, 1), (99, 24)])   # strongest first; not the ones between lot Sims
        self.assertTrue(live.write_want(self.tmp, pairs))
        self.assertFalse(live.write_want(self.tmp, pairs))     # unchanged: not rewritten
        with open(os.path.join(self.tmp, "TS2Tracker", "want.txt"), encoding="ascii") as f:
            self.assertEqual(f.read(), "every 5\npairs 24 99 99 1 99 24\nextra 1\n")   # (extra: 8.11)
        self.assertFalse(live.write_want(os.path.join(self.tmp, "nothing"), pairs))   # no bridge folder: nothing written

    def test_want_keeps_the_household_being_played(self):
        """want.txt's "keep" line: the played household's neighbour ids, for a lot with more than 40 Sims."""
        h = {"sims": [{"guid": "a", "instance": 24}, {"guid": "b", "instance": 1}, {"guid": "c", "instance": 99},
                      {"guid": "d", "instance": 7, "gone": True}],
             "families": [{"id": 1, "members": ["a", "b", "d"]}, {"id": 2, "members": ["c"]}]}
        self.assertEqual(live.want_keep({"household": {"id": 1, "name": "Goth"}}, h), [1, 24])
        self.assertEqual(live.want_keep({"household": None}, h), [])
        self.assertTrue(live.write_want(self.tmp, [(24, 99)], keep=[1, 24]))
        with open(os.path.join(self.tmp, "TS2Tracker", "want.txt"), encoding="ascii") as f:
            self.assertEqual(f.read(), "every 5\npairs 24 99\nkeep 1 24\nextra 1\n")


class FreshnessTest(unittest.TestCase):
    def test_live_link_18_gets_a_minute(self):
        """7.56: Live link 18 reads at most every 15 s, and a pass over a busy lot can add as much again, so its file
        counts as fresh for a minute (older Live links: 30 s, as before)."""
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        os.makedirs(os.path.join(tmp, "TS2Tracker"))
        p = os.path.join(tmp, "TS2Tracker", "live.json")
        for bridge, fresh in ((18, True), (17, False)):
            with open(p, "w") as f:
                json.dump({"v": 1, "bridge": bridge, "where": "lot", "clock": {}, "sims": [], "rels": []}, f)
            t = time.time() - 45
            os.utime(p, (t, t))
            live._LAST.clear()
            self.assertEqual(live.read(tmp)["fresh"], fresh, f"Live link {bridge}")


class BridgeScriptTest(unittest.TestCase):
    def test_bridge_only_reads(self):
        with open(LUA, encoding="utf-8") as f:
            code = f.read()
        for word in ("Set", "Create", "Remove", "DataWriter", "ExecuteCommand", "RunTree", "os.remove", "os.rename",
                     "os.execute", "io."):
            self.assertNotIn(word, code)
        # it writes only into its own folder
        for m in re.finditer(r"WriteFile, ([^,]+),", code):
            self.assertTrue(m.group(1).startswith(("dir ..", "path")), m.group(0))
        self.assertIn('local path = dir .. "/" .. name', code)
        # Part 9: every mention of the game's write calls, in any form (a direct WriteFile(other, ...) too), is a
        # pcall into dir or path, and neither name is set anywhere else
        writes = list(re.finditer(r"\b(WriteFile|EnsureDirectory)\b", code))
        self.assertGreater(len(writes), 3)
        for m in writes:
            line = code[code.rfind("\n", 0, m.start()) + 1:code.find("\n", m.end())]
            self.assertRegex(code[max(0, m.start() - 6):m.end() + 8], r"^pcall\((WriteFile|EnsureDirectory), (dir\b|path,)",
                             line.strip())
        self.assertEqual(re.findall(r"(?<![\w.])(dir|path)\s*=(?!=)", code), ["dir", "path"])
        self.assertIn('local dir = GetUserDirectory() .. "/TS2Tracker"', code)
        for lib in ("table.", "math."):
            self.assertNotIn(lib, code)   # the game's Lua may not have these

    @unittest.skipIf(lua51 is None, "lupa isn't installed (a dev-only Lua checker)")
    def test_no_function_has_more_upvalues_than_the_games_lua_allows(self):
        """The game runs Lua 5.0: a function using more than 32 outside locals makes it refuse the whole script, with
        no message (bridges 4 and 5, in 7.30 and 7.31, never loaded). The tests' Lua 5.1 allows 60, so count them."""
        import luaups
        L = lua51.LuaRuntime(encoding=None)
        with open(LUA, "rb") as f:
            dump = L.eval("function(s) return string.dump(loadstring(s)) end")(f.read())
        ups = luaups.upvalues(dump)
        self.assertGreater(len(ups), 20, "every function was read")
        over = [(line, n) for line, n in ups if n > luaups.LUA50_MAX_UPVALUES]
        self.assertEqual(over, [], "functions (by the line they start on) past Lua 5.0's 32 upvalues")

    def test_the_upvalue_counter_reads_a_known_case(self):
        if lua51 is None:
            self.skipTest("lupa isn't installed (a dev-only Lua checker)")
        import luaups
        L = lua51.LuaRuntime(encoding=None)
        src = b"local " + b", ".join(b"a%d" % i for i in range(33)) + b"\nlocal function f()\n  return " \
            + b" + ".join(b"a%d" % i for i in range(33)) + b"\nend\nlocal function g() return a1 end\n"
        ups = luaups.upvalues(L.eval("function(s) return string.dump(loadstring(s)) end")(src))
        self.assertEqual(sorted(n for _, n in ups), [0, 1, 33])

    @unittest.skipIf(lua51 is None, "lupa isn't installed (a dev-only Lua checker)")
    def test_bridge_in_a_pretend_game(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        L = lua51.LuaRuntime(unpack_returned_tuples=True)
        g = L.globals()
        cbs, calls = {}, []
        g.TS2Extender = True
        # A fixed clock: on a busy PC a read can pass 8 ms, and the bridge then writes less often (as it should
        # in a real game), which made this test depend on how busy the machine was.
        L.execute("math = nil; table = nil; os.clock = function() return 0 end")
        g.GetUserDirectory = lambda: tmp.replace("\\", "/")
        g.EnsureDirectory = lambda p: os.makedirs(p, exist_ok=True)

        def read(p):
            if not os.path.exists(p):
                return ""
            with open(p, encoding="utf-8") as f:
                return f.read()

        def write(p, s):
            calls.append(("write", p))
            with open(p, "w", encoding="utf-8") as f:
                f.write(s)
        g.ReadFile, g.WriteFile = read, write
        g.GetTS2ExtenderVersion = lambda: "1.0.0-LC"
        L.execute('Delegates = {OnNeighborhoodLoaded = "hood", OnLotLoaded = "lot", OnFrameUpdate = "frame"}')
        g.AddGameCallback = lambda d, f, p: cbs.setdefault(d, []).append(f) or "1"
        g.RegisterCheat = lambda n, desc, f: None
        sims = {49: (24, "N001_User00011 - Don"), 197: (1, "N001_User00000 - Mortimer")}
        here = {"on": True}

        def person(o, i, *_):
            calls.append(("person", o))
            if o not in sims or (o == 197 and not here["on"]):
                raise Exception("Object Error running script!")
            return sims[o][0] if i == 31 else int(i) * 10
        fn = L.eval("function(f) return function(...) return f(...) end end")   # the game's are Lua functions
        g.GetPersonData = fn(person)
        g.GetPersonMotive = fn(lambda o, m, *_: m - 5)
        g.GetObjectName = fn(lambda o, *_: sims[o][1])
        g.GetSimulatorGlobal = fn(lambda i, *_: {0: 17, 5: 2, 9: 1, 10: 11}.get(i, 0))
        g.GetNeighborRelationship = fn(lambda a, b, i, *_: calls.append(("rel", a)) or [47, 49152, 15, 1][i])
        world = L.eval("{}")
        world.GetNumTilesX = fn(lambda *_: 40)
        world.GetNumTilesY = fn(lambda *_: 30)
        def tile(x, y, *_):
            calls.append(("tile", (x, y)))
            return L.table(49, 197, 500) if (x, y) == (38, 4) else L.table()
        world.GetObjectsOnTile = fn(tile)
        g.nWorld = world
        with open(LUA, encoding="utf-8") as f:
            L.execute(f.read())
        os.makedirs(os.path.join(tmp, "TS2Tracker"), exist_ok=True)
        with open(os.path.join(tmp, "TS2Tracker", "want.txt"), "w") as f:
            f.write("every 2\npairs 24 99 1 99\n")

        def fire(name, *a):
            for f in cbs.get(name, []):
                f(*a)
        fire("hood")
        calls.clear()
        fire("lot")
        for _ in range(4):
            fire("frame", 1.0)
        self.assertFalse([c for c in calls if c[0] == "person"], "no game calls in the first 5 seconds")
        per_frame = []
        for _ in range(10):   # bridge 4: the 1,200 tiles are looked at 256 a frame, then the Sims are written
            n = len(calls)
            fire("frame", 1.0)
            per_frame.append(sum(1 for c in calls[n:] if c[0] == "tile"))
        self.assertLessEqual(max(per_frame), 256, per_frame)
        self.assertEqual(sum(per_frame), 1200, "every tile once")
        self.assertGreater(sum(1 for n in per_frame if n), 1, "over several frames")
        with open(os.path.join(tmp, "TS2Tracker", "live.json"), encoding="utf-8") as f:
            raw = json.load(f)   # strict JSON, with how the last pass went (for checking in the game)
        self.assertEqual({k: raw["scan"]["pass"][k] for k in ("slices", "tiles", "seen")}, {"slices": 5, "tiles": 1200, "seen": 3})
        self.assertIn("frame_max", raw)
        s = live.read(tmp)
        self.assertEqual(s["where"], "lot")
        self.assertEqual(sorted(x["nid"] for x in s["sims"]), [1, 24])
        don = next(x for x in s["sims"] if x["nid"] == 24)
        self.assertEqual(don["person"][63], 630)
        self.assertEqual(sorted(don["person"]), [31, 46, 58, 63, 80, 91, 155, 156, 160, 166])   # bridge 16: only what changes (19: and 91)
        self.assertEqual(don["motives"][7], 2)
        self.assertEqual(sorted(don["motives"]), [3, 5, 6, 7, 8, 9, 13, 14, 15])            # mood and the eight needs
        self.assertEqual(s["rels"], [], "relationships come from the save since bridge 16")
        self.assertFalse([c for c in calls if c[0] == "rel"], "and aren't asked at all")
        self.assertEqual(s["clock"][0], 17)
        # Mortimer leaves: he drops out at the next write; files only ever in TS2Tracker
        here["on"] = False
        for _ in range(3):
            fire("frame", 1.0)
        self.assertEqual([x["nid"] for x in live.read(tmp)["sims"]], [24])
        for kind, p in calls:
            if kind == "write":
                self.assertTrue(p.startswith(tmp.replace("\\", "/") + "/TS2Tracker/"), p)
        # back to the neighbourhood: no more game calls
        fire("hood")
        calls.clear()
        for _ in range(70):
            fire("frame", 1.0)
        self.assertFalse([c for c in calls if c[0] == "person"])
        self.assertEqual(live.read(tmp)["where"], "hood")


@unittest.skipIf(lua51 is None, "lupa isn't installed (a dev-only Lua checker)")
class BridgeEventsTest(unittest.TestCase):
    """Bridge 3: events.jsonl (Sim Shrink arrivals, aspiration changes) and the lot_ready line, in a pretend game."""
    SHRINK = 32   # person data 155 of the Sim Shrink (game test 1, 2026-12-02)

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        L = lua51.LuaRuntime(unpack_returned_tuples=True)
        g = L.globals()
        self.cbs, self.calls = {}, []
        g.TS2Extender = True
        L.execute("math = nil; table = nil; os.clock = function() return 0 end")   # fixed clock, as above
        g.GetUserDirectory = lambda: self.tmp.replace("\\", "/")
        g.EnsureDirectory = lambda p: os.makedirs(p, exist_ok=True)

        def read(p):
            if not os.path.exists(p):
                return ""
            with open(p, encoding="utf-8") as f:
                return f.read()

        def write(p, s):
            with open(p, "w", encoding="utf-8") as f:
                f.write(s)
        g.ReadFile, g.WriteFile = read, write
        g.GetTS2ExtenderVersion = lambda: "1.0.0-LC"
        L.execute('Delegates = {OnNeighborhoodLoaded = "hood", OnLotLoaded = "lot", OnFrameUpdate = "frame"}')
        g.AddGameCallback = lambda d, f, p: self.cbs.setdefault(d, []).append(f) or "1"
        g.RegisterCheat = lambda n, desc, f: None
        # object id -> {"name", person data index -> value}; "away" objects don't answer
        self.sims = {49: {"name": "N001_User00011 - Don", 31: 24, 46: 32, 58: 0x13, 155: 0},
                     197: {"name": "N001_User00000 - Mortimer", 31: 1, 46: 4, 58: 0x33, 155: 0},
                     300: {"name": "N001_User00022 - Cassandra", 31: 22, 46: 64, 58: 0x10, 155: 0}}
        self.away = set()

        def person(o, i, *_):
            self.calls.append(("person", o, int(i)))
            if o not in self.sims or o in self.away or self.sims[o].get(int(i), 0) is None:
                raise Exception("Object Error running script!")
            return self.sims[o].get(int(i), 0)
        fn = L.eval("function(f) return function(...) return f(...) end end")
        g.GetPersonData = fn(person)
        g.GetPersonMotive = fn(lambda o, m, *_: 0)
        self.glob = {0: 17, 5: 2, 9: 1, 10: 11}
        g.GetObjectName = fn(lambda o, *_: self.calls.append(("name", o)) or self.sims[o]["name"])
        g.GetSimulatorGlobal = fn(lambda i, *_: self.glob.get(i, 0))
        g.GetNeighborRelationship = fn(lambda *_: 0)
        world = L.eval("{}")
        world.GetNumTilesX = fn(lambda *_: 10)
        world.GetNumTilesY = fn(lambda *_: 10)
        self.world_tiles = None    # {(x, y): [object ids]} instead of everyone on tile (3, 4)

        def tile(x, y, *_):
            self.calls.append(("tile", x, y))
            if self.world_tiles is not None:
                return L.table(*[o for o in self.world_tiles.get((x, y), []) if o not in self.away])
            return L.table(*[o for o in self.sims if o not in self.away], 500) if (x, y) == (3, 4) else L.table()
        world.GetObjectsOnTile = fn(tile)
        g.nWorld = world
        self.L, self.fn, self.world = L, fn, world
        with open(LUA, encoding="utf-8") as f:
            L.execute(f.read())

    def fire(self, name, *a):
        for f in self.cbs.get(name, []):
            f(*a)

    def frames(self, n):
        for _ in range(n):
            self.fire("frame", 1.0)

    def lines(self, name):
        p = os.path.join(self.tmp, "TS2Tracker", name)
        if not os.path.exists(p):
            return []
        with open(p, encoding="utf-8") as f:
            return [json.loads(x) for x in f.read().splitlines() if x.strip()]

    def events(self, kind=None):
        return [e for e in self.lines("events.jsonl") if kind is None or e["event"] == kind]

    def tiles_per_frame(self, n):
        out = []
        for _ in range(n):
            k = len(self.calls)
            self.fire("frame", 1.0)
            out.append([c[1:] for c in self.calls[k:] if c[0] == "tile"])
        return out

    def test_a_big_lot_is_looked_at_a_slice_a_frame(self):
        """Bridge 4: never more than 256 tiles in one frame (it was up to 16,384, 128 x 128, in one go)."""
        self.world.GetNumTilesX = self.fn(lambda *_: 200)   # capped at 128
        self.world.GetNumTilesY = self.fn(lambda *_: 128)
        self.world_tiles = {(127, 127): [49]}               # Don is on the very last tile
        self.fire("hood")
        self.fire("lot")
        per = self.tiles_per_frame(80)
        self.assertLessEqual(max(len(t) for t in per), 256)
        seen = [t for f in per for t in f]
        self.assertEqual(len(seen), 128 * 128, "every tile once in the pass")
        self.assertEqual(len(set(seen)), 128 * 128)
        self.frames(6)
        with open(os.path.join(self.tmp, "TS2Tracker", "live.json"), encoding="utf-8") as f:
            raw = json.load(f)
        self.assertEqual([x["nid"] for x in raw["sims"]], [24], "found on the last tile")
        self.assertEqual(raw["scan"]["pass"]["slices"], 64)

    def test_a_slice_stops_after_about_2_ms(self):
        """A slow game: each tile takes 0.5 ms, so a slice stops at the first clock check past 2 ms (16 tiles)."""
        t = {"now": 0.0}
        self.L.globals().os.clock = self.fn(lambda: t["now"])
        old = self.world.GetObjectsOnTile

        def slow(x, y, *_):
            t["now"] += 0.0005
            return old(x, y)
        self.world.GetObjectsOnTile = self.fn(slow)
        self.fire("hood")
        self.fire("lot")
        per = self.tiles_per_frame(20)
        busy = [len(f) for f in per if f]
        self.assertTrue(busy and max(busy) == 16, busy)
        self.assertEqual(sum(busy), 100, "the 10 x 10 lot still looked at in full")

    def test_a_crowded_lot_goes_on_where_the_last_pass_stopped(self):
        """2,000 objects a pass at most, as before; the next pass starts at the next tile."""
        self.world_tiles = {(x, y): list(range(1000 + 100 * x + 10 * y, 1000 + 100 * x + 10 * y + 30))
                            for x in range(10) for y in range(10)}
        self.fire("hood")
        self.fire("lot")
        first = [t for f in self.tiles_per_frame(10) for t in f]
        self.assertEqual(len(first), 67, "30 objects a tile: past 2,000 on the 67th")
        second = [t for f in self.tiles_per_frame(35) for t in f]
        self.assertEqual(second[0], (6, 7), "goes on from the next tile")

    def crowd(self, keep=None):
        """50 Sims on a 10 x 10 lot, one a tile; the household being played (neighbour ids 147-149) stands last."""
        self.sims = {1000 + k: {"name": f"N001_User{k:05d} - Sim {k}", 31: 100 + k, 46: 4, 58: 0x13, 155: 0} for k in range(50)}
        self.world_tiles = {(k // 10, k % 10): [1000 + k] for k in range(50)}
        if keep:
            os.makedirs(os.path.join(self.tmp, "TS2Tracker"), exist_ok=True)
            with open(os.path.join(self.tmp, "TS2Tracker", "want.txt"), "w", encoding="ascii") as f:
                f.write("every 5\npairs \nkeep " + " ".join(map(str, keep)) + "\n")
        self.fire("hood")
        self.fire("lot")
        self.frames(16)   # (bridge 12 asks 3 more questions a Sim, so a full lot's reading takes a frame or two more)
        with open(os.path.join(self.tmp, "TS2Tracker", "live.json"), encoding="utf-8") as f:
            return {x["nid"] for x in json.load(f)["sims"]}

    def test_a_lot_with_more_than_40_sims_follows_the_first_40(self):
        nids = self.crowd()
        self.assertEqual(len(nids), 40)
        self.assertFalse(nids & {147, 148, 149}, "the last ten found aren't followed")

    def test_a_full_lot_keeps_the_household_being_played(self):
        """Bridge 5: a whole neighbourhood on one lot (Perfectwood, Tinywood): the played household is kept first."""
        nids = self.crowd(keep=[147, 148, 149])
        self.assertEqual(len(nids), 40, "still 40 at most")
        self.assertLessEqual({147, 148, 149}, nids)

    def full_lot_of_strangers(self):
        """50 Sims, one a tile; only one pair in seven knows each other. Counts every question to the game a frame."""
        self.sims = {1000 + k: {"name": f"N001_User{k:05d} - Sim {k}", 31: 100 + k, 46: 4, 58: 0x13, 155: 0} for k in range(50)}
        self.world_tiles = {(k // 10, k % 10): [1000 + k] for k in range(50)}
        self.asked = {"rel": 0, "motive": 0}

        def rel(a, b, i, *_):
            self.asked["rel"] += 1
            if (int(a) + int(b)) % 7:
                raise Exception("no relationship")
            return 0

        def motive(*_):
            self.asked["motive"] += 1
            return 0
        self.L.globals().GetNeighborRelationship = self.fn(rel)
        self.L.globals().GetPersonMotive = self.fn(motive)
        self.fire("hood")
        self.fire("lot")

    def questions_per_frame(self, n):
        out = []
        for _ in range(n):
            k, before = len(self.calls), sum(self.asked.values())
            self.fire("frame", 1.0)
            out.append(len(self.calls) - k + sum(self.asked.values()) - before)
        return out

    def test_a_full_lot_is_read_over_several_frames(self):
        """Bridge 7: a full lot asked up to 8,400 questions in one frame (40 Sims x 73, then 1,560 pairs x 4). Since
        bridge 16 a Sim is about 20 questions, no relationship is asked, and a frame asks about 300 at most."""
        self.full_lot_of_strangers()
        per = self.questions_per_frame(40)
        self.assertLessEqual(max(per), 360, per)
        with open(os.path.join(self.tmp, "TS2Tracker", "live.json"), encoding="utf-8") as f:
            raw = json.load(f)
        self.assertEqual(len(raw["sims"]), 40)
        self.assertEqual(raw["rels"], [])
        self.assertGreater(raw["job"]["slices"], 2)

    def test_pausing_halfway_through_a_full_lot_stops_the_questions(self):
        """Leaving the lot (paused, mode 3) closed the game in a test: a job half done must not go on."""
        self.full_lot_of_strangers()
        self.frames(6)   # the pass, then the job's first frames
        live_json = os.path.join(self.tmp, "TS2Tracker", "live.json")
        self.glob[17] = 1
        k = len(self.calls)
        self.frames(5)
        self.assertFalse([c for c in self.calls[k:] if c[0] in ("person", "name")], "no Sim asked about while paused")
        self.glob[17] = 0
        self.frames(30)
        with open(live_json, encoding="utf-8") as f:
            self.assertEqual(len(json.load(f)["sims"]), 40, "started again once play went on")

    def test_bridge_writes_lot_ready(self):
        self.fire("hood")
        self.fire("lot")
        self.frames(4)
        self.assertFalse([x for x in self.lines("session.jsonl") if x["event"] == "lot_ready"])
        self.frames(10)
        ready = [x for x in self.lines("session.jsonl") if x["event"] == "lot_ready"]
        self.assertEqual(len(ready), 1)
        self.assertEqual((ready[0]["family"], ready[0]["lot"]), (1, 11))
        self.assertTrue(ready[0]["name"].startswith("N001_"), ready[0])
        self.frames(60)
        self.assertEqual(len([x for x in self.lines("session.jsonl") if x["event"] == "lot_ready"]), 1, "once per lot")

    def test_bridge_writes_shrink_arrival_once(self):
        self.fire("lot")
        self.frames(40)
        self.assertEqual(self.events("npc"), [])
        self.sims[400] = {"name": "NPC - Unique - Therapist - AspirationFailure", 31: 70, 155: self.SHRINK}
        self.frames(35)
        e = self.events("npc")
        self.assertEqual(len(e), 1)
        self.assertEqual((e[0]["type"], e[0]["nid"], e[0]["family"], e[0]["lot"]), (self.SHRINK, 70, 1, 11))
        self.assertEqual(e[0]["name"], "NPC - Unique - Therapist - AspirationFailure")
        self.assertTrue(e[0]["near"].startswith("N001_"), e[0])   # a household name, for the neighbourhood
        # the game stops answering for the Shrink for a while, then answers again: the same visit
        self.away.add(400)
        self.frames(35)
        self.away.discard(400)
        self.frames(35)
        self.assertEqual(len(self.events("npc")), 1)
        # a Shrink with no neighbour id still counts
        self.sims[401] = {"name": "NPC - Unique - Therapist - AspirationFailure", 31: 0, 155: self.SHRINK}
        self.fire("lot")
        self.frames(40)
        self.assertEqual(len(self.events("npc")), 3)   # 400 and 401 on the new visit
        self.assertEqual(len(self.events()), 3, "ordinary Sims and visitors aren't events")

    def test_bridge_writes_aspiration_change(self):
        self.fire("lot")
        self.frames(40)
        self.assertEqual(self.events("aspiration"), [], "a Sim seen for the first time isn't a change")
        self.sims[49][46] = 4             # Don: Knowledge -> Fortune (Re-Nu-You)
        self.sims[300][46] = 32           # Cassandra, a teen: Grow Up -> Knowledge (growing up), not counted
        self.frames(10)
        e = self.events("aspiration")
        self.assertEqual(len(e), 1)
        self.assertEqual((e[0]["nid"], e[0]["old"], e[0]["new"], e[0]["age"], e[0]["family"]), (24, 32, 4, 0x13, 1))
        self.assertEqual(e[0]["name"], "N001_User00011 - Don")
        self.frames(30)
        self.assertEqual(len(self.events("aspiration")), 1, "written once")
        self.sims[300][46] = 2            # now Cassandra changes a real aspiration: counted (teens count)
        self.frames(10)
        self.assertEqual([x["nid"] for x in self.events("aspiration")], [24, 22])

    def test_shrink_lost_then_paused_counts_once(self):
        """Review M1: the game stops answering for the Shrink, then the player pauses for over 10 minutes. Time paused
        doesn't end the visit, so the Shrink answering again afterwards is the same visit."""
        self.sims[400] = {"name": "NPC - Unique - Therapist - AspirationFailure", 31: 70, 155: self.SHRINK}
        self.fire("lot")
        self.frames(40)
        self.assertEqual(len(self.events("npc")), 1)
        self.away.add(400)
        self.frames(35)
        self.glob[17] = 1                  # paused for 12 minutes
        self.frames(720)
        self.glob[17] = 0
        self.away.discard(400)
        self.frames(70)
        self.assertEqual(len(self.events("npc")), 1, "counted again after a pause")
        # a real second visit, later in the same lot visit, still counts
        self.away.add(400)
        self.frames(700)
        self.away.discard(400)
        self.frames(70)
        self.assertEqual(len(self.events("npc")), 2)

    def test_shrink_without_a_neighbour_id_is_looked_at_again(self):
        """Review M2: a person with neighbour id 0 whose visitor type isn't the Shrink's yet when first seen (still
        arriving) is asked again at each scan, so the Shrink is noted once it is one."""
        self.sims[402] = {"name": "NPC - Unique - Therapist - AspirationFailure", 31: 0, 155: 0}
        self.fire("lot")
        self.frames(40)
        self.assertEqual(self.events("npc"), [])
        self.sims[402][155] = self.SHRINK
        self.frames(35)
        e = self.events("npc")
        self.assertEqual([x["nid"] for x in e], [0])
        self.frames(100)
        self.assertEqual(len(self.events("npc")), 1, "noted once")

    def test_shrink_found_on_a_crowded_lot(self):
        """Game test 2: a big lot has more than 2,000 objects, and the Shrink stood past them. The scan goes on from
        where it stopped, so the whole lot is covered; a Shrink that gives no neighbour id still counts."""
        crowd = list(range(1000, 4000))          # 3,000 things on the first tiles
        far = {(9, 9): [400]}
        self.sims[400] = {"name": "NPC - Unique - Therapist - AspirationFailure", 31: 0, 155: self.SHRINK}   # id 0
        tiles = self.world_tiles = {}
        for i, o in enumerate(crowd):
            tiles.setdefault((0, i % 10), []).append(o)
        tiles.update(far)
        self.fire("lot")
        self.frames(200)
        e = self.events("npc")
        self.assertEqual(len(e), 1, e)
        self.assertEqual(e[0]["nid"], 0)
        # review I5: things that aren't people (no answer to the neighbour id) are never asked anything else
        self.assertEqual([c for c in self.calls if c[0] == "person" and c[1] in crowd and c[2] != 31], [])

    def test_live_json_says_what_the_scan_saw(self):
        """For finding out in the game why a visitor wasn't noted: scans so far, the row reached, objects seen,
        the visitor types met (person data 155 not 0) and the last scan error."""
        self.sims[400] = {"name": "NPC - Mail Carrier", 31: 90, 155: 7}
        self.fire("lot")
        self.frames(45)
        with open(os.path.join(self.tmp, "TS2Tracker", "live.json"), encoding="utf-8") as f:
            d = json.load(f)
        sc = d["scan"]
        self.assertGreaterEqual(sc["n"], 1)
        self.assertGreaterEqual(sc["seen"], 4)
        self.assertEqual(sc["visitors"], {"400": 7})
        self.assertIsNone(sc["err"])
        self.assertIsNotNone(live.read(self.tmp), "the tracker still reads it")

    def want(self, text):
        with open(os.path.join(self.tmp, "TS2Tracker", "want.txt"), "w") as f:
            f.write(text)

    def live_json(self):
        with open(os.path.join(self.tmp, "TS2Tracker", "live.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_household_sim_that_didnt_answer_at_first_is_found(self):
        """Bridge 8 (Smiths, Strangetown, 5 Dec 2026): a Sim that didn't answer while the lot was settling was never
        asked again that visit. While a household Sim is missing, the next pass asks every object again."""
        self.want("every 5\nkeep 1 24 22\n")
        self.sims[197][31] = None            # Mortimer doesn't answer at first
        self.fire("lot")
        self.frames(12)
        d = self.live_json()
        self.assertEqual(sorted(x["nid"] for x in d["sims"]), [22, 24])
        self.assertEqual(d["scan"]["missing"], [1])
        self.sims[197][31] = 1               # the lot has settled
        self.frames(35)
        d = self.live_json()
        self.assertEqual(sorted(x["nid"] for x in d["sims"]), [1, 22, 24], "found at the next pass")
        self.assertEqual(d["scan"]["missing"], [])

    def test_objects_arent_asked_again_once_the_household_is_found(self):
        self.want("every 5\nkeep 1 24 22\n")
        self.fire("lot")
        self.frames(130)                     # 4 passes or more
        self.assertGreaterEqual(self.live_json()["scan"]["n"], 4)
        self.assertEqual(len([c for c in self.calls if c[0] == "person" and c[1] == 500]), 1, "object 500 asked once")
        self.assertEqual(self.live_json()["scan"]["again"], 0)

    def test_a_household_sim_away_doesnt_mean_asking_everything_every_pass(self):
        """A Sim at work: every object is asked again for the first 10 passes, then only every 10th."""
        self.want("every 5\nkeep 1 24 22 77\n")    # 77 isn't on the lot
        self.fire("lot")
        self.frames(5 + 30 * 10)             # about 30 passes (one every 10 s since bridge 15)
        d = self.live_json()
        self.assertGreaterEqual(d["scan"]["n"], 29)
        self.assertEqual(d["scan"]["missing"], [77])
        self.assertIn(d["scan"]["again"], (11, 12, 13))
        asked = len([c for c in self.calls if c[0] == "person" and c[1] == 500])
        self.assertIn(asked, (d["scan"]["again"], d["scan"]["again"] + 1))   # the last one may not be asked yet

    def test_household_sim_off_the_tiles_stays_through_a_few_missed_answers(self):
        """Bridge 8: a household Sim busy off the tiles that doesn't answer for a job or two isn't dropped (it
        couldn't be found again until it stood on a tile)."""
        self.want("every 5\nkeep 1 24 22\n")
        self.fire("lot")
        self.frames(12)
        self.assertIn(1, [x["nid"] for x in self.live_json()["sims"]])
        self.world_tiles = {(3, 4): [49, 300, 500]}  # Mortimer is busy off the tiles from now on
        self.away.add(197)
        self.frames(9)                       # a few jobs without an answer (fewer than 6)
        self.away.discard(197)
        self.frames(6)
        self.assertIn(1, [x["nid"] for x in self.live_json()["sims"]], "still known")
        self.away.add(197)                   # gone for good: dropped after 6 jobs
        self.frames(30)
        self.assertNotIn(1, [x["nid"] for x in self.live_json()["sims"]])

    def games_list(self, fails=False):
        """GlobalObjManager:getPersonIds(), the game's own list of the people on the lot (bridge 9)."""
        asked = []

        def ids(me, *_):
            asked.append(me)
            if fails:
                raise Exception("Object Error running script!")
            return self.L.table(*[o for o in self.sims if o not in self.away])
        m = self.L.eval("{}")
        m.getPersonIds = self.fn(ids)
        self.L.globals().GlobalObjManager = m
        return asked

    def test_busy_sim_off_the_tiles_is_found_by_the_games_list(self):
        """Bridge 9 (Smiths, 5 Dec 2026): a Sim asleep or at the computer isn't on any tile, so the tiles alone
        didn't find them until they finished. The game's own list of people on the lot does."""
        self.want("every 5" + chr(10) + "keep 1 24 22" + chr(10))
        self.world_tiles = {(3, 4): [49, 300, 500]}   # Mortimer is busy: on no tile
        asked = self.games_list()
        self.fire("lot")
        self.frames(12)
        d = self.live_json()
        self.assertEqual(sorted(x["nid"] for x in d["sims"]), [1, 22, 24])
        self.assertEqual(d["scan"]["listed"], 3)
        self.assertTrue(asked and all(a is not None for a in asked), "called as a method, on GlobalObjManager")

    def test_a_failing_games_list_leaves_the_tiles(self):
        self.want("every 5" + chr(10) + "keep 1 24 22" + chr(10))
        asked = self.games_list(fails=True)
        self.fire("lot")
        self.frames(100)                      # several passes
        d = self.live_json()
        self.assertEqual(sorted(x["nid"] for x in d["sims"]), [1, 22, 24], "the tiles still find everyone")
        self.assertIs(d["scan"]["listed"], False)
        self.assertEqual(len(asked), 1, "not asked again that visit")
        self.fire("lot")
        self.frames(10)
        self.assertEqual(len(asked), 2, "asked again on the next lot")

    def test_no_games_list_is_fine(self):
        self.fire("lot")
        self.frames(12)
        d = self.live_json()
        self.assertIs(d["scan"]["listed"], False)
        self.assertEqual(sorted(x["nid"] for x in d["sims"]), [1, 22, 24])

    def test_bridge_quiet_unless_playing(self):
        """Leaving a lot (the game paused, mode 3) closed the game in test 2: no Sim or object calls then."""
        self.fire("lot")
        self.frames(40)
        self.assertTrue([c for c in self.calls if c[0] == "person"])
        for g, v in ((17, 1), (19, 3)):
            self.glob[g] = v
            self.calls.clear()
            self.frames(70)
            self.assertEqual([c for c in self.calls if c[0] in ("person", "tile", "name")], [], (g, v))
            self.glob[g] = 0
        self.calls.clear()
        self.frames(35)
        self.assertTrue([c for c in self.calls if c[0] == "person"], "back to reading once play goes on")

    def test_the_bridge_writes_the_selected_sim_and_what_each_is_doing(self):
        """Bridge 12: simulator global 3 in the clock, and each Sim's current interaction object, by name."""
        self.glob[3] = 197
        self.sims[49][80] = 197          # Don is with Mortimer, on his own initiative
        self.sims[49][166] = 1
        self.sims[197][80] = 197         # Mortimer's "object" is himself: nothing to say
        self.fire("lot")
        self.frames(12)
        d = self.live_json()
        self.assertEqual(d["clock"]["3"], 197)
        don = next(x for x in d["sims"] if x["nid"] == 24)
        self.assertEqual(don["act"], {"obj": 197, "name": "N001_User00000 - Mortimer"})
        self.assertEqual(don["p"]["166"], 1)
        self.assertNotIn("act", next(x for x in d["sims"] if x["nid"] == 1))

    def test_the_bridge_writes_money_and_weather(self):
        """Bridge 13: money in the clock, and the weather by name. Bridge 18: asked as the game's own scripts ask it
        (ObjectScripts.package): Neighborhood.new():isValidLot(lot), then WeatherInfo.new(lot) and its methods."""
        self.glob[13], self.glob[14] = 7225, 0
        g = self.L.globals()
        self.L.execute('''
          Seasons = {Spring = 0, Summer = 1, Fall = 2, Winter = 3}
          PrecipitationType = {None = 0, Snow = 1, Rain = 2, Hail = 3}
          PrecipitationIntensity = {None = 0, Light = 1, Heavy = 2, Torrential = 3}
          Neighborhood = {}
          function Neighborhood.new() return {isValidLot = function(self, lot) return lot == 11 or lot == 12 end} end
          WeatherInfo = {}
          function WeatherInfo.new(lot)
            if lot ~= 11 then error("bad lot") end
            local w = {lot = lot}
            function w:getSeason() if self.lot == 11 then return 2 end end
            function w:getPrecipitationType() return 2 end
            function w:getPrecipitationIntensity() error("no") end
            function w:getAccumulationLevel() return 1 end
            function w:getSkyClarity() return 1 end
            return w
          end
          function WeatherInfo.getSeason(lot) error("not how the game asks") end
        ''')
        self.fire("lot")
        self.frames(12)
        d = self.live_json()
        self.assertEqual((d["clock"]["13"], d["clock"]["14"]), (7225, 0))
        self.assertEqual(d["weather"], {"season": "Fall", "precip": "Rain", "ground": 1, "sky": 1})   # (bridge 20: numbers)
        self.glob[10] = 99   # a lot the game says isn't valid: WeatherInfo isn't asked
        self.L.execute("WeatherInfo.new = function() asked_bad = true; error('a lot that is not valid') end")
        self.fire("lot")
        self.frames(12)
        self.assertNotIn("weather", self.live_json())
        self.assertIsNone(g.asked_bad, "not asked about a lot the game says isn't valid")
        self.glob[10] = 11
        g.WeatherInfo = None
        self.fire("lot")
        self.frames(12)
        self.assertNotIn("weather", self.live_json(), "no Seasons, no weather")

    def test_the_bridge_reads_takings_and_pet_commands_only(self):
        """Bridge 21 (r64): an Open for Business lot's takings and each pet's learned commands, every 30 s, with only
        the read calls: never a set, add, remove, spend, refund or new table (any of those would change the save)."""
        g = self.L.globals()
        self.L.execute('''
          wrote = {}
          local function bad(name) return function() wrote[name] = true; error("a write") end end
          nBusiness = {LotHasBusiness = function(lot) return lot == 11 end}
          BusinessInfo = {}
          function BusinessInfo.new(lot)
            if lot ~= 11 then error("BusinessInfo does not exist for this lot") end
            local b = {setRank = bad("setRank"), addCustomer = bad("addCustomer"), setBusinessFlags = bad("flags")}
            function b:getTotals() return 1250, 4000, 2750, 36 end
            function b:getRank() return 3 end
            function b:getCurrentPnLData()
              return {getTotalIncome = function() return 300 end, getTotalExpenses = function() return 120 end,
                      getHoursInPeriod = function() return 4 end, spendAmount = bad("spend")}
            end
            return b
          end
          NeighborDataTable = {}
          function NeighborDataTable.new(nid)
            local t = {nid = nid, newTable = bad("newTable"), setTableValue = bad("set"), removeTable = bad("remove")}
            function t:hasTable(id) return self.nid == 24 and id == 3 end
            function t:getTableKeys(id) return {-784850459, 1362464868, 12345} end   -- Come Here (signed), Play Dead, a habit
            function t:getTableValue(id, k)
              if k == -784850459 then return 1000 elseif k == 1362464868 then return -250 end
              return 7
            end
            return t
          end
          GenericNeighborDataTable = {new = bad("generic")}
          asked = 0
          local had = NeighborDataTable.new
          NeighborDataTable.new = function(nid) asked = asked + 1; return had(nid) end
        ''')
        self.fire("lot")
        self.frames(12)
        self.assertNotIn("biz", self.live_json())
        self.assertEqual(g.asked, 0, "switched off: not asked at all")
        self.assertTrue(live.EXTRA_READS_IN_GAME)   # (on in 8.11 after the 18 Dec Legacy copy sitting)
        with mock.patch.object(live, "EXTRA_READS_IN_GAME", False):
            live.write_want(self.tmp, [])
        with open(os.path.join(self.tmp, "TS2Tracker", "want.txt")) as f:
            self.assertNotIn("extra", f.read())
        with mock.patch.object(live, "EXTRA_READS_IN_GAME", True):
            live.write_want(self.tmp, [])
        with open(os.path.join(self.tmp, "TS2Tracker", "want.txt")) as f:
            self.assertIn("extra 1", f.read())
        self.fire("lot")
        self.frames(12)
        d = self.live_json()
        self.assertEqual(d["biz"], {"t": [1250, 4000, 2750, 36], "rank": 3, "now": [300, 120, 4]})
        self.assertEqual(d["pets"], {"24": {"3510116837": 1000, "1362464868": -250}})   # the eight commands only
        self.assertEqual(list(g.wrote.keys()), [], "no write call")
        snap = live.read(self.tmp)
        self.assertEqual(snap["biz"], {"profit": 1250, "income": 4000, "expenses": 2750, "hours": 36, "rank": 3,
                                       "now": {"income": 300, "expenses": 120, "hours": 4}})
        self.assertEqual(snap["pets"], {24: {"Come here": 1000, "Play dead": -250}})
        self.glob[10] = 12   # a lot without a business, and no pets' table: nothing
        self.L.execute("NeighborDataTable = nil")
        self.fire("lot")
        self.frames(12)
        self.assertNotIn("biz", self.live_json())
        self.assertNotIn("pets", self.live_json())

    def test_quicker_readings_and_passes(self):
        """Bridge 15: a reading every 2 s once the game is quick (it speeds back up after slowing), and a pass over the
        lot every 10 s, with the same per-frame limits."""
        self.want("every 5" + chr(10) + "keep 1 24 22 77" + chr(10))   # 77 isn't here: passes every 10 s
        self.fire("lot")
        self.frames(60)
        d = self.live_json()
        self.assertEqual(d["every"], 2, "back to every 2 s: the fixed test clock makes each share cheap")
        self.assertGreaterEqual(d["scan"]["n"], 5, "a pass every 10 s while someone is missing")
        self.want("every 5" + chr(10) + "keep 1 24 22" + chr(10))      # everyone found: every 30 s (bridge 17)
        self.fire("lot")
        self.frames(65)
        self.assertLessEqual(self.live_json()["scan"]["n"], 3)

    def test_written_only_when_something_changed(self):
        """Bridge 16: live.json is written when what it says changes, or every 10 s so the tracker knows the game is
        still on the lot; the write's time is recorded."""
        self.fire("lot")
        self.frames(12)
        first = self.live_json()
        self.assertIn("write_ms", first["job"])
        self.frames(3)                                  # nothing changed: not written again yet
        self.assertEqual(self.live_json()["up"], first["up"])
        self.glob[0] = 18                               # the hour changes: written at the next reading
        self.frames(4)
        self.assertGreater(self.live_json()["up"], first["up"])
        again = self.live_json()["up"]
        self.frames(12)                                 # still nothing new: written once more within 10 s or so
        self.assertGreater(self.live_json()["up"], again)

    def test_settings_and_weather_every_30_seconds(self):
        """Bridge 16: the settings, bills and lot value are read every 30 s, not at every reading."""
        self.glob[38] = 100
        self.fire("lot")
        self.frames(12)
        self.assertEqual(self.live_json()["clock"]["38"], 100)
        self.glob[38] = 250
        self.frames(10)
        self.assertEqual(self.live_json()["clock"]["38"], 100, "not read again yet")
        self.frames(25)
        self.assertEqual(self.live_json()["clock"]["38"], 250)

    def test_why_the_games_list_failed(self):
        """Bridge 16: live.json says why the game's own list of people wasn't used (7.53 in game: listed false)."""
        self.fire("lot")
        self.frames(12)
        self.assertEqual(self.live_json()["scan"]["listed_err"], "no GlobalObjManager (nil)")
        self.L.execute("GlobalObjManager = {getPersonIds = function(self) error('bad call') end}")
        self.fire("lot")
        self.frames(12)
        self.assertIn("bad call", self.live_json()["scan"]["listed_err"])
        self.L.execute("GlobalObjManager = {getPersonIds = function() return {49, 197, 300} end}")   # not a method
        self.fire("lot")
        self.frames(12)
        sc = self.live_json()["scan"]
        self.assertEqual((sc["listed"], sc["listed_err"]), (3, None))

    def test_a_struggling_game_is_read_less_often(self):
        '''Bridge 17: frames of 0.2 s (a lot packed with custom content) slow the readings down.'''
        self.fire("lot")
        for _ in range(150):
            self.fire("frame", 0.2)
        self.assertGreater(self.live_json()["every"], 3)

    def test_events_are_written_between_passes_and_readings(self):
        '''Bridge 17: a Shrink's arrival is written in a frame of its own, not in the middle of a pass.'''
        self.sims[400] = {"name": "NPC - Unique - Therapist - AspirationFailure", 31: 0, 155: self.SHRINK}
        self.fire("lot")
        self.frames(40)
        self.assertEqual(len(self.events("npc")), 1)

    def test_the_list_of_objects_that_arent_sims_stays_small(self):
        '''Bridge 17: past 5,000 objects that aren't Sims, the list starts again (a lot packed with objects).'''
        crowd = list(range(1000, 7000))
        tiles = self.world_tiles = {}
        for i, o in enumerate(crowd):
            tiles.setdefault((i % 10, (i // 10) % 10), []).append(o)
        tiles.setdefault((3, 4), []).extend([49, 197, 300])
        self.fire("lot")
        self.frames(120)
        self.assertEqual(sorted(x["nid"] for x in self.live_json()["sims"]), [1, 22, 24])

    def test_paused_keeps_the_last_reading_fresh(self):
        """Bridge 10 (owner, 5 Dec 2026): while paused nothing was written, so after 30 s the tracker took the lot as
        left and Live emptied. The last reading is written again every 5 s, marked paused, with no game calls."""
        self.fire("lot")
        self.frames(12)
        before = self.live_json()
        self.assertEqual(sorted(x["nid"] for x in before["sims"]), [1, 22, 24])
        self.glob[17] = 1
        self.glob[3], self.glob[13] = 197, 4321   # bridge 14: another Sim picked, money spent, while paused
        self.calls.clear()
        self.frames(40)
        d = self.live_json()
        self.assertGreater(d["up"], before["up"] + 30, "written again while paused")
        self.assertEqual((d["clock"]["3"], d["clock"]["13"]), (197, 4321), "the selected Sim and money follow")
        self.assertEqual(d["sims"], before["sims"])
        self.assertEqual(d["clock"]["17"], 1, "says it's paused")
        self.assertEqual([c for c in self.calls if c[0] in ("person", "tile", "name")], [], "nothing asked of the game")
        s = live.read(self.tmp)
        self.assertTrue(s and s["clock"][17] == 1 and len(s["sims"]) == 3)
        self.glob[17] = 0
        self.frames(10)
        self.assertEqual(self.live_json()["clock"]["17"], 0, "a fresh reading once play goes on")

    def test_leaving_the_lot_isnt_held(self):
        """Leaving the lot (mode 3): live.json goes quiet, so the tracker stops showing a lot that's gone."""
        self.fire("lot")
        self.frames(12)
        before = self.live_json()
        self.glob[17], self.glob[19] = 1, 3
        self.frames(40)
        self.assertEqual(self.live_json()["up"], before["up"], "not written again")

    def test_after_leaving_a_lot_nothing_is_asked_until_the_next_load(self):
        """Bridge 18: once the game shows it's leaving (mode 3), Sims and objects aren't asked about even if paused and
        mode then read 0 (the lot being cleared away), until the next load or 5 seconds of play."""
        self.fire("lot")
        self.frames(12)
        self.glob[17], self.glob[19] = 1, 3
        self.frames(3)
        self.glob[17], self.glob[19] = 0, 0
        self.calls.clear()
        self.frames(4)
        self.assertEqual([c for c in self.calls if c[0] in ("person", "tile", "name")], [], "nothing asked while leaving")
        self.frames(40)   # (bridge 22: 30 seconds of quiet after leaving, then 5 of play)
        self.assertTrue([c for c in self.calls if c[0] == "person"], "play went on (the leave was cancelled): asked again")
        self.glob[17], self.glob[19] = 1, 3
        self.frames(3)
        self.glob[17], self.glob[19] = 0, 0
        self.fire("lot")                      # the next lot loaded: a fresh start
        self.calls.clear()
        self.frames(12)
        self.assertTrue([c for c in self.calls if c[0] == "person"])

    def globals_asked(self):
        asked = []
        self.L.globals().GetSimulatorGlobal = self.fn(lambda i, *_: asked.append(int(i)) or self.glob.get(int(i), 0))
        return asked

    def test_while_paused_paused_and_mode_are_asked_once_a_second(self):
        """Bridge 22 (research r73): the game's GetSimulatorGlobal crashed the quit from a lot (+0x56798E) when asked in
        a frame after the simulator had gone; paused and mode were asked every frame. Held, once a second."""
        self.fire("lot")
        self.frames(12)
        asked = self.globals_asked()
        self.glob[17] = 1                       # paused (the quit goes through the pause dialog)
        for _ in range(100):
            self.fire("frame", 0.1)             # 10 seconds at 10 frames a second
        self.assertLessEqual(asked.count(17), 11, asked)
        self.assertGreater(asked.count(17), 0)
        self.glob[17] = 0
        self.calls.clear()
        for _ in range(60):
            self.fire("frame", 0.1)
        self.assertTrue([c for c in self.calls if c[0] == "person"], "play resumed: read again")

    def test_after_leaving_nothing_at_all_is_asked_until_the_next_load(self):
        """Bridge 22 (r73): once the game shows it's leaving (mode 3), not even paused and mode are asked for 30
        seconds, so the frames while the game shuts down ask it nothing; the next load starts again at once."""
        self.fire("lot")
        self.frames(12)
        asked = self.globals_asked()
        self.glob[17], self.glob[19] = 1, 3
        self.calls.clear()
        for _ in range(250):
            self.fire("frame", 0.1)             # 25 seconds
        self.assertEqual(asked, [17, 19], "the one frame that saw mode 3, then nothing at all")
        self.assertEqual([c for c in self.calls if c[0] in ("person", "tile", "name")], [])
        self.glob[17], self.glob[19] = 0, 0
        self.fire("lot")
        self.calls.clear()
        self.frames(12)
        self.assertGreater(asked.count(17), 1)
        self.assertTrue([c for c in self.calls if c[0] == "person"], "the next lot is read as before")

    def test_after_a_long_frame_nothing_is_asked_for_2_seconds(self):
        """Bridge 23 (research r75): the game saving before a quit stalls it for seconds, and the next frames may be its
        last. After a frame over a second, nothing at all is asked for 2 seconds."""
        self.fire("lot")
        self.frames(12)
        asked = self.globals_asked()
        self.calls.clear()
        self.fire("frame", 4.0)                 # the save
        for _ in range(19):
            self.fire("frame", 0.1)             # 1.9 seconds
        self.assertEqual((asked, [c for c in self.calls if c[0] in ("person", "tile", "name")]), ([], []))
        for _ in range(40):
            self.fire("frame", 0.1)
        self.assertTrue(asked, "asked again once the 2 seconds are over")
        self.fire("frame", 90.0)                # (a frame too long to count still starts the quiet)
        k = len(asked)
        self.fire("frame", 0.1)
        self.assertEqual(len(asked), k)

    def last_txt(self):
        p = os.path.join(self.tmp, "TS2Tracker", "last.txt")
        if not os.path.exists(p):
            return ""
        with open(p, encoding="utf-8") as f:
            return f.read()

    def test_while_held_the_last_second_is_kept_for_the_next_start(self):
        """Bridge 23 (r75): while held, last.txt keeps the time, frame, paused, mode and leaving (no game call of its
        own); the next load or game start writes it into session.jsonl as "last_held". Play going on clears it."""
        self.fire("lot")
        self.frames(12)
        self.glob[17] = 1
        for _ in range(15):
            self.fire("frame", 0.1)
        got = json.loads(self.last_txt())
        self.assertEqual((got["paused"], got["mode"], got["leaving"], got["stall"]), (1, 0, False, False))
        self.assertAlmostEqual(got["delta"], 0.1)
        self.glob[17] = 0
        self.frames(2)
        self.assertEqual(self.last_txt(), "", "play went on: no trace kept")
        self.glob[17], self.glob[19] = 1, 3
        self.frames(2)
        self.assertTrue(json.loads(self.last_txt())["leaving"])
        with open(LUA, encoding="utf-8") as f:
            self.L.execute(f.read())            # the next game start
        lines = self.lines("session.jsonl")
        held = [x for x in lines if x["event"] == "last_held"]
        self.assertEqual(len(held), 1)
        self.assertEqual((held[0]["mode"], held[0]["leaving"]), (3, True))
        self.assertEqual(lines[lines.index(held[0]) + 1]["event"], "game_started")
        self.assertEqual(self.last_txt(), "", "used once")
        self.fire("lot")
        self.assertEqual(len([x for x in self.lines("session.jsonl") if x["event"] == "last_held"]), 1)

    def test_after_leaving_play_going_on_is_checked_every_2_seconds(self):
        """Bridge 23 (r75): once leaving has been seen, nothing for 30 s (again after each check that still reads
        leaving); a leave that was cancelled is then checked every 2 s (was every 1 s) until 5 s of calm."""
        self.fire("lot")
        self.frames(12)
        asked = self.globals_asked()
        self.glob[17], self.glob[19] = 1, 3
        for _ in range(500):
            self.fire("frame", 0.1)             # 50 s still leaving: the first frame, then once after 30 s
        self.assertEqual(asked.count(17), 2, asked)
        self.glob[17], self.glob[19] = 0, 0     # the leave was cancelled
        self.calls.clear()
        at = []
        for n in range(170):
            k = len(asked)
            self.fire("frame", 0.1)             # to 67 s: checks at about 60, 62, 64, then play from 66
            if len(asked) > k:
                at.append(n)
        calm = [b - a for a, b in zip(at, at[1:]) if b - a > 1]
        self.assertTrue(calm and all(19 <= g <= 21 for g in calm), at)   # (2 s apart, 20 frames, while calming)
        self.frames(12)
        self.assertTrue([c for c in self.calls if c[0] == "person"], "play goes on: read again")
        self.assertEqual(self.last_txt(), "", "play went on after the cancelled leave: no trace kept (sitting, 18 Dec)")

    def test_readings_slow_down_to_15_seconds_at_most(self):
        """Bridge 18: a struggling game slowed the readings to 32 s, past the 30 s after which the tracker took the
        lot as left, so Live went blank on busy lots. And want.txt can't ask for slower than 15 s."""
        self.fire("lot")
        for _ in range(900):
            self.fire("frame", 0.2)
        self.assertGreater(self.live_json()["every"], 3)
        self.assertLessEqual(self.live_json()["every"], 15)
        self.want("every 60" + chr(10))
        self.fire("lot")
        self.frames(12)
        self.assertLessEqual(self.live_json()["every"], 15)

    def test_a_short_leaving_moment_between_readings_is_seen(self):
        """Final review before 7.56: paused and mode were read only when a reading or pass was due, so a leaving
        moment (mode 3) between two readings could be missed. They're read every frame now."""
        self.want("every 2" + chr(10))
        self.fire("lot")
        self.frames(12)
        before = self.live_json()["up"]
        for _ in range(20):                   # until a reading has just been written: the next isn't due for 2 s
            self.frames(1)
            if self.live_json()["up"] != before:
                break
        self.glob[17], self.glob[19] = 1, 3   # one frame of leaving, between readings
        self.frames(1)
        self.glob[17], self.glob[19] = 0, 0
        self.calls.clear()
        self.frames(4)
        self.assertEqual([c for c in self.calls if c[0] in ("person", "tile", "name")], [])

    def test_an_event_just_before_leaving_is_written(self):
        """Bridge 18: a Shrink found in the middle of a pass on a big lot, and the lot left before the pass ended:
        the arrival was lost."""
        self.world.GetNumTilesX = self.fn(lambda *_: 128)
        self.world.GetNumTilesY = self.fn(lambda *_: 128)
        self.sims[400] = {"name": "NPC - Unique - Therapist - AspirationFailure", 31: 0, 155: self.SHRINK}
        self.world_tiles = {(0, 1): [400]}
        self.fire("lot")
        self.frames(6)
        self.assertEqual(self.events("npc"), [], "still in the pass")
        self.fire("hood")
        self.assertEqual(len(self.events("npc")), 1)

    def test_the_household_list_is_for_that_household_only(self):
        """Bridge 18: want.txt's keep list, written for another household (the tracker page was hidden), is ignored."""
        self.want("every 5" + chr(10) + "family 7" + chr(10) + "keep 1 24 22 77" + chr(10))
        self.fire("lot")
        self.frames(12)
        self.assertEqual(self.live_json()["scan"]["missing"], [], "family 7 isn't the one being played (1)")
        self.want("every 5" + chr(10) + "family 1" + chr(10) + "keep 1 24 22 77" + chr(10))
        self.fire("lot")
        self.frames(12)
        self.assertEqual(self.live_json()["scan"]["missing"], [77])

    def test_a_listed_person_is_asked_again_even_after_a_failed_answer(self):
        """A visitor asked while the lot was settling, with the household all found: the game's list asks again."""
        self.want("every 5" + chr(10) + "keep 1 24" + chr(10))
        self.sims[300][31] = None             # Cassandra (a visitor here) doesn't answer at first
        self.games_list()
        self.fire("lot")
        self.frames(12)
        self.assertNotIn(22, [x["nid"] for x in self.live_json()["sims"]])
        self.sims[300][31] = 22
        self.frames(35)
        self.assertIn(22, [x["nid"] for x in self.live_json()["sims"]], "found at the next pass")

    def test_nothing_held_before_the_first_reading(self):
        self.glob[17] = 1
        self.fire("lot")
        self.frames(40)
        self.assertNotIn("sims", self.live_json(), "no Sims made up while paused from the start")

    def test_events_file_stays_small(self):
        self.fire("lot")
        self.frames(10)
        p = os.path.join(self.tmp, "TS2Tracker", "events.jsonl")
        sizes = []
        for i in range(1500):   # (Part 9: 3,000 took 19 s; 1,500 is trimmed at least twice, which is checked)
            self.sims[49][46] = 4 if i % 2 else 32
            self.frames(5)
            sizes.append(os.path.getsize(p) if os.path.exists(p) else 0)
        self.assertGreaterEqual(sum(b < a for a, b in zip(sizes, sizes[1:])), 2, "trimmed more than once")
        self.assertLess(max(sizes), 110_000)
        self.assertGreater(os.path.getsize(p), 60_000, "enough changes to be trimmed")
        self.assertLess(os.path.getsize(p), 110_000)   # kept to 100 KB since bridge 17 (Part 9: was 210,000)


if __name__ == "__main__":
    unittest.main()
