"""Wrong figures and wrong answers (master plan, stage 4): what the server works out. The page's half is in
page_checks_figures.js."""
import json
import time
import unittest
import urllib.error
import urllib.request

from helpers import TempCase, sim as _sim

import db

T0 = 1_797_000_000.0


def sim(guid, first, **more):
    return _sim(guid=guid, first=first, **more)


class Figures(TempCase):
    def ingest(self, t, fams, sims, **more):
        self.store.ingest({"id": self.home, "stamp": t, "name": "Test Valley", "families": fams, "sims": sims, "rels": [], **more})

    def fam(self, fid, name, *members, lot=None, saved=None, **more):
        return {"id": fid, "name": name, "lot": fid + 10 if lot is None else lot, "funds": 100, "household": True, "members": list(members),
                "lot_saved": saved, "area": "", **more}

    def rows(self, *rows):
        """History rows, as (subject, stamp, field, old, new)."""
        with self.store.lock, self.store.conn:
            self.store.conn.executemany("INSERT INTO changes (hood, subject, stamp, field, old, new, source) VALUES (?,?,?,?,?,?,'save')",
                                        [(self.home, *r) for r in rows])

    def get(self, path, code=200):
        if not hasattr(self, "port"):
            self.port = self.start_server().server_address[1]
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}") as r:
                self.assertEqual(r.status, code)
                return json.load(r)
        except urllib.error.HTTPError as e:
            with e:
                self.assertEqual(e.code, code, path)
            return None


class LastTurn(Figures):
    """105: a household's last turn and what happened since, in a neighbourhood with thousands of later changes."""

    def test_a_household_played_long_ago_still_has_its_last_turn(self):
        self.ingest(T0, [self.fam(1, "Alto", "0000a001"), self.fam(2, "Burb", "0000b001")],
                    [sim("0000a001", "Ada"), sim("0000b001", "Bob", last="Burb", household="Burb", family_id=2)])
        self.add_play(self.home, 2, T0 + 100)
        self.add_play(self.home, 1, T0 + 200)
        for k in range(70):   # seventy sessions since, each a run of the game
            self.add_play(self.home, 2, T0 + 90_000 + 4000 * k)
            self.add_play(self.home, 3, T0 + 92_000 + 4000 * k)
        self.rows(("0000a001", T0 + 200, "level", "2", "3"), *[("0000b001", T0 + 90_000 + k, "funds", "1", "2") for k in range(2100)])
        h = self.get(f"/api/hood/{self.home}")
        turn = h["rotation"]["fams"]["1"]["turn"]
        self.assertEqual((turn["end"], turn["after"]), (T0 + 200, T0 + 100))
        got = self.get(f"/api/hood/{self.home}/history?limit=2000&fam=1&since={turn['after']}")["changes"]
        self.assertEqual([(r["subject"], r["new"]) for r in got], [("0000a001", "3")])

    def test_only_that_household_and_only_since(self):
        self.ingest(T0, [self.fam(1, "Alto", "0000a001")], [sim("0000a001", "Ada")])
        self.rows(("0000a001", T0 + 1, "level", "1", "2"), ("0000a001", T0 + 5, "level", "2", "3"), ("family:1", T0 + 6, "funds", "1", "2"),
                  ("0000b001", T0 + 7, "level", "5", "6"), ("0000b001", T0 + 8, "dead", "", "Yes"))
        got = self.get(f"/api/hood/{self.home}/history?fam=1&since={T0 + 1}")["changes"]
        self.assertEqual([(r["subject"], r["stamp"]) for r in got], [("family:1", T0 + 6), ("0000a001", T0 + 5)])
        self.assertEqual([r["subject"] for r in self.get(f"/api/hood/{self.home}/history?field=dead")["changes"]], ["0000b001"])
        for bad in ("fam=x", "since=soon", "before=1", "before=1,x", "fam=-1", "fam=99999999999999999999"):
            self.get(f"/api/hood/{self.home}/history?{bad}", 400)


class OlderChanges(Figures):
    """106: the Timeline can go back past the newest changes."""

    def test_every_change_is_reached_once(self):
        self.ingest(T0, [self.fam(1, "Alto", "0000a001")], [sim("0000a001", "Ada")])
        # many changes share a save's time, so a page can end in the middle of one
        self.rows(*[("0000a001", T0 + 10 * (k // 7), "job", str(k), str(k + 1)) for k in range(100)])
        seen, before = [], ""
        for _ in range(20):
            r = self.get(f"/api/hood/{self.home}/history?limit=30&pics=1{before}")
            seen += [c["new"] for c in r["changes"]]
            if not r["older"]:
                break
            before = "&before=%r,%d" % tuple(r["older"])
        self.assertEqual(seen, [str(k) for k in range(100, 0, -1)])

    def test_the_last_page_says_so(self):
        self.ingest(T0, [self.fam(1, "Alto", "0000a001")], [sim("0000a001", "Ada")])
        self.rows(*[("0000a001", T0 + k, "job", "", str(k)) for k in range(30)])
        self.assertIsNone(self.get(f"/api/hood/{self.home}/history?limit=30")["older"])


class TurnDays(Figures):
    """107: a one-Sim household whose Sim became an elder in the turn."""

    def test_becoming_an_elder_counts_its_days(self):
        days = db.Store._days_between
        self.assertEqual(days({"g": ["Adult", 1]}, {"g": ["Elder", 17, 19]}, ["g"]), 4, "two days to the birthday, two since")
        self.assertEqual(days({"g": ["Adult", 1]}, {"g": ["Elder", 17]}, ["g"]), 2, "no bar kept: up to the birthday")

    def test_the_turn_finishes(self):
        s = dict(age="Adult", age_days_left=2, age_bar=28)
        self.ingest(T0, [self.fam(1, "Alto", "0000a001")], [sim("0000a001", "Ada", **s)])
        self.store.set_hood_pref(self.home, "turn_days", 4)
        self.ingest(T0 + 1000, [self.fam(1, "Alto", "0000a001", saved=T0 + 1000)], [sim("0000a001", "Ada", age="Elder", age_days_left=12, age_bar=14)])
        f = self.get(f"/api/hood/{self.home}")["rotation"]["fams"]["1"]
        self.assertEqual((f["round_days"], f["turn_done"]), (5, True))


class RaisedGoal(Figures):
    """108: a goal changed to something not yet reached."""

    def goal(self, level, item=None, title="Top scientist"):
        self.assertIsNone(self.store.set_goal(self.home, "0000a001", title, {"kind": "career_level", "career": "Science", "level": level}, item))
        [g] = self.store.goals(self.home)["0000a001"]
        return g

    def test_raised_past_where_they_are_its_to_go_again(self):
        self.ingest(T0, [self.fam(1, "Alto", "0000a001")], [sim("0000a001", "Ada", career="Science", level=5, job="Tester")])
        g = self.goal(5)
        came = g["achieved_at"]
        self.assertIsNotNone(came)
        self.assertEqual(self.goal(4, g["item"])["achieved_at"], came, "lowered: still the day it came true")
        self.assertEqual(self.goal(4, g["item"], "A new name")["achieved_at"], came, "only renamed")
        self.assertIsNone(self.goal(10, g["item"])["achieved_at"])
        self.ingest(T0 + 100, [self.fam(1, "Alto", "0000a001")], [sim("0000a001", "Ada", career="Science", level=10, job="Mad Scientist")])
        self.assertEqual(self.store.goals(self.home)["0000a001"][0]["achieved_at"], T0 + 100)


class Challenges(Figures):
    """110, 111, 228: a challenge's founder and pack count can be changed, and a finished one is locked until it's carried on."""

    def post(self, body, code=200):
        self.get(f"/api/challenges/{self.home}")
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/challenges/{self.home}", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "X-Sims-Tracker": "1"})
        try:
            with urllib.request.urlopen(req) as r:
                self.assertEqual(r.status, code)
                return json.load(r)
        except urllib.error.HTTPError as e:
            with e:
                self.assertEqual(e.code, code, body)
                return json.load(e)

    def start(self, preset="advanced", founder="0000a002"):
        kin = lambda parents=(), children=(): {"parents": list(parents), "children": list(children), "spouses": [], "siblings": []}
        self.ingest(T0, [self.fam(1, "Alto", "0000a001", "0000a002", "0000a003")],
                    [sim("0000a001", "Ada", tree=kin(["0000a009"], ["0000a003"])), sim("0000a002", "Cy", tree=kin([], ["0000a003"])),
                     sim("0000a003", "Dee", tree=kin(["0000a001", "0000a002"])), sim("0000a009", "Old", dead=True, tree=kin([], ["0000a001"]))])
        [c] = self.post({"action": "create", "fam": 1, "preset": preset, "founder": founder})["challenges"]
        return c

    def generations(self, c):
        return sum(len(i["awards"]) for i in c["score"]["items"] if i["kind"] == "generations")

    def test_the_founder_can_be_changed(self):
        c = self.start()
        self.assertEqual(self.generations(c), 2, "counted from the spouse")
        [c] = self.post({"action": "save", "id": c["id"], "data": dict(c["data"], founder="0000a009")})["challenges"]
        self.assertEqual((c["data"]["founder"], self.generations(c)), ("0000a009", 3))
        self.post({"action": "save", "id": c["id"], "data": dict(c["data"], founder="deadbeef")}, 400)

    def test_the_pack_count_is_shown_and_can_be_set(self):
        c = self.start()
        self.assertEqual(self.get(f"/api/challenges/{self.home}")["packs_found"], 0, "no game here")
        [c] = self.post({"action": "save", "id": c["id"], "data": dict(c["data"], packs=4)})["challenges"]
        [money] = [i for i in c["score"]["items"] if i["kind"] == "funds_per"]
        self.assertIn("$300,000 a point", money["awards"][0]["text"])
        self.assertEqual(self.get(f"/api/challenges/{self.home}")["packs_found"], 0, "still said beside the player's own number")

    def test_a_finished_one_is_locked_until_carried_on(self):
        c = self.start("core")
        self.store.set_goal(self.home, "0000a001", "Paint", {"kind": "manual"})
        self.post({"action": "end", "id": c["id"]})
        [c] = [x for x in self.get(f"/api/challenges/{self.home}")["challenges"] if x["data"]["preset"] == "core"]
        d = json.loads(json.dumps(c["data"]))
        d["items"][0]["points"], d["founder"], d["off"] = 50, "0000a009", ["00000001:g1"]
        self.assertIn("Carry on with it", self.post({"action": "save", "id": c["id"], "data": d}, 409)["error"], "(410) locked")
        [got] = [x for x in self.get(f"/api/challenges/{self.home}")["challenges"] if x["id"] == c["id"]]
        self.assertEqual((got["data"], got["score"]), (c["data"], c["score"]), "nothing of it changed")
        left = self.post({"action": "resume", "id": c["id"]})["challenges"]
        [got] = left
        self.assertEqual((got["ended"], got["data"]["ended"], got["data"]["frozen"]), (None, None, None))
        self.assertIn("Paint", [i["label"] for i in got["data"]["items"]], "the household's goals are in it again")
        self.assertEqual(self.store.goals(self.home)["0000a001"][0]["title"], "Paint")

    def test_not_while_another_runs(self):
        c = self.start("core")
        self.post({"action": "end", "id": c["id"]})
        self.post({"action": "create", "fam": 1, "preset": "custom", "founder": None})
        got = self.post({"action": "resume", "id": c["id"]}, 409)
        self.assertEqual(("another challenge" in got["error"], got["final"]), (True, True), "(994) no Try again after it")

    def test_a_goal_in_a_finished_one_is_locked_with_it(self):
        """(982) a challenge finished before 8.37 kept the household's goals in it, and they could still be changed there."""
        c = self.start("core")
        self.store.set_goal(self.home, "0000a001", "Paint", {"kind": "manual"})
        with self.store.lock, self.store.conn as conn:
            conn.execute("UPDATE challenges SET ended=5 WHERE id=?", (c["id"],))
        kept = lambda: self.store.conn.execute("SELECT data FROM challenges WHERE id=?", (c["id"],)).fetchone()[0]   # noqa: E731
        was = kept()
        [goal] = [i for i in json.loads(was)["items"] if i["label"] == "Paint"]
        self.assertEqual(self.store.set_goal(self.home, "0000a001", "Paint and sell", {"kind": "manual"}, item=goal["id"]), "That goal isn't there any more.")
        self.assertEqual(kept(), was)


class RoundNumber(Figures):
    """102: a finished round stays finished, whoever moves in, moves out or is left out later (the owner's rule, 23 Dec)."""

    def setUp(self):
        super().setUp()
        self.day, self.people = 0, {k: sim(f"0000a00{k}", f"S{k}", last=f"F{k}", household=f"F{k}", family_id=k) for k in range(1, 8)}

    def save(self, *fams, bin=()):
        """A save with these households on lots (each on its own) and those in the Family Bin, as the Watcher reads it."""
        self.day += 1
        self.store.note_rounds(self.home)
        self.ingest(T0 + self.day * 10_000, [dict(self.fam(k, f"F{k}", f"0000a00{k}"), lot=0 if k in bin else k) for k in (*fams, *bin)],
                    [self.people[k] for k in (*fams, *bin)], lots=[{"id": k, "name": f"Lot {k}", "type": 0} for k in range(1, 8)])
        self.store.note_rounds(self.home)

    def play(self, *fams):
        for k in fams:
            self.day += 1
            self.add_play(self.home, k, T0 + self.day * 10_000)
            self.store.note_rounds(self.home)

    def round(self):
        r = self.get(f"/api/hood/{self.home}")["rotation"]
        self.assertNotIn("round_marks", self.get(f"/api/hood/{self.home}")["prefs"])
        return r["round"]["n"], r["round"]["complete"], r["joining"]

    def three_rounds(self):
        self.save(1, 2, 3)
        self.play(1, 2, 3, 1, 2, 3, 1, 2, 3)
        self.assertEqual(self.round(), (3, True, []))

    def test_moving_in_during_a_round_joins_it(self):
        self.three_rounds()
        self.play(1)
        self.save(1, 2, 3, 4)
        self.assertEqual(self.round(), (4, False, []), "it went back to round 1")
        self.play(2, 3)
        self.assertEqual(self.round(), (4, False, []), "round 4 waits for the new household")
        self.play(4)
        self.assertEqual(self.round(), (4, True, []))
        self.play(2)
        self.assertEqual(self.round(), (5, False, []))

    def test_moving_in_after_a_round_joins_the_next(self):
        self.three_rounds()
        self.save(1, 2, 3, 4)
        self.assertEqual(self.round(), (3, True, [4]))
        self.play(4)
        self.assertEqual(self.round(), (4, False, []), "their own first turn starts it")
        self.play(1, 2, 3)
        self.assertEqual(self.round(), (4, True, []))

    def test_moving_out_or_left_out_changes_no_finished_round(self):
        self.three_rounds()
        self.play(3)
        self.save(1, 2, bin=(3,))
        self.assertEqual(self.round()[0], 4, "to the Family Bin")
        self.save(1, 2)
        self.assertEqual(self.round(), (4, False, []), "gone, though round 4 had only their turn")
        self.save(1, 2, 3)
        self.store.set_hood_pref(self.home, "rotation_out", [3])
        self.assertEqual(self.round()[0], 4, "left out")
        self.store.set_hood_pref(self.home, "rotation_out", None)
        self.assertEqual(self.round()[0], 4, "and back")

    def test_leaving_someone_out_by_mistake_doesnt_end_the_round(self):
        """407: Leave out, then Undo; and a trip through the Family Bin."""
        self.save(1, 2, 3)
        self.play(1, 2)
        self.assertEqual(self.round(), (1, False, []))
        self.store.set_hood_pref(self.home, "rotation_out", [3])
        self.assertEqual(self.round(), (1, True, []))
        self.store.set_hood_pref(self.home, "rotation_out", None)
        self.assertEqual(self.round(), (1, False, []), "Undo")
        self.save(1, 2, bin=(3,))
        self.assertEqual(self.round(), (1, True, []))
        self.save(1, 2, 3)
        self.assertEqual(self.round(), (1, False, []), "back from the Family Bin")
        self.play(3)
        self.assertEqual(self.round(), (1, True, []))

    def test_add_back_leaves_the_round_finished(self):
        """932, the owner's choice: a round finished by Leave out stays finished; whoever's added back joins the next."""
        self.save(1, 2, 3, 4)
        self.play(1, 2)
        self.assertEqual(self.round(), (1, False, []))
        for out in ([3], [3, 4]):
            self.store.set_hood_pref(self.home, "rotation_out", out)
            self.assertEqual(self.round(), (1, out == [3, 4], []))
        back = lambda k: self.store.rotation_add_back(self.home, k)
        back(4)
        self.assertEqual(self.round(), (1, True, [4]))
        back(3)
        self.assertEqual(self.round(), (1, True, [3, 4]))
        self.play(3)
        self.assertEqual(self.round(), (2, False, []))
        self.play(1, 2)
        self.assertEqual(self.round(), (2, False, []))
        self.play(4)
        self.assertEqual(self.round(), (2, True, []))

    def test_add_back_during_a_round_joins_it(self):
        self.save(1, 2, 3)
        self.play(1)
        self.store.set_hood_pref(self.home, "rotation_out", [3])
        self.assertEqual(self.round(), (1, False, []))
        self.store.rotation_add_back(self.home, 3)
        self.play(2)
        self.assertEqual(self.round(), (1, False, []))
        self.play(3)
        self.assertEqual(self.round(), (1, True, []))

    def test_two_left_out_and_one_put_back(self):
        """407: and one left out long before doesn't open a finished round."""
        self.save(1, 2, 3, 4, 5)
        self.store.set_hood_pref(self.home, "rotation_out", [5])
        self.play(1, 2)
        self.assertEqual(self.round(), (1, False, []))
        self.store.set_hood_pref(self.home, "rotation_out", [5, 3])
        self.assertEqual(self.round(), (1, False, []))
        self.store.set_hood_pref(self.home, "rotation_out", [5, 3, 4])
        self.assertEqual(self.round(), (1, True, []))
        self.store.set_hood_pref(self.home, "rotation_out", [3, 4])
        self.assertEqual(self.round(), (1, True, [5]), "left out before the round's last turn")
        self.store.set_hood_pref(self.home, "rotation_out", [5, 4])
        self.assertEqual(self.round(), (1, False, []))

    def test_a_round_opened_again_still_needs_the_others_who_had_left(self):
        """515: 3 left out and 4 to the bin, 3 back, 3 out again, 4 back: 4 was told to join the next round."""
        self.save(1, 2, 3, 4)
        self.play(1, 2)
        self.assertEqual(self.round(), (1, False, []))
        self.store.set_hood_pref(self.home, "rotation_out", [3])
        self.save(1, 2, 3, bin=(4,))
        self.assertEqual(self.round(), (1, True, []))
        self.store.set_hood_pref(self.home, "rotation_out", None)
        self.assertEqual(self.round(), (1, False, []))
        self.store.set_hood_pref(self.home, "rotation_out", [3])
        self.assertEqual(self.round(), (1, True, []))
        self.save(1, 2, 3, 4)
        self.assertEqual(self.round(), (1, False, []))

    def test_moving_in_is_first_seen_in_the_save_that_ends_the_round(self):
        """408: the game writes the lot a moment before the neighbourhood, so the move-in looked later than the turn."""
        self.save(1, 2)
        self.play(1)
        self.day += 1
        t = T0 + self.day * 10_000
        self.add_play(self.home, 2, t - 2)
        self.ingest(t, [dict(self.fam(k, f"F{k}", f"0000a00{k}"), lot=k) for k in (1, 2, 3)], [self.people[k] for k in (1, 2, 3)],
                    lots=[{"id": k, "name": f"Lot {k}", "type": 0} for k in range(1, 8)])
        self.store.note_rounds(self.home)
        self.assertEqual(self.round(), (1, False, []))

    def test_undoing_a_skip_opens_the_round_again(self):
        self.save(1, 2, 3)
        self.play(1, 2)
        skip = [{"fam": 3, "kind": "skip", "at": T0 + self.day * 10_000 + 5}]
        self.store.set_hood_pref(self.home, "round_skips", skip)
        self.assertEqual(self.round(), (1, True, []))
        self.store.set_hood_pref(self.home, "round_skips", None)
        self.assertEqual(self.round(), (1, False, []))
        self.play(3, 1)
        self.assertEqual(self.round(), (2, False, []))

    def test_a_count_that_had_already_dropped_comes_back(self):
        """Someone who moved in before this version: the map's states say when they came."""
        self.three_rounds()
        self.play(1)
        self.save(1, 2, 3, 4)
        self.store.set_setting(f"hood:{self.home}:round_marks", None)
        self.assertEqual(self.round()[0], 4)

    def test_damaged_marks_are_worked_out_again(self):
        self.three_rounds()
        for bad in ("x", {"main": [1, {"at": "x", "fams": []}, {"at": 5}]}, {"main": "x"}, [3]):
            self.store.set_setting(f"hood:{self.home}:round_marks", bad)
            self.assertEqual(self.round(), (3, True, []), bad)


if __name__ == "__main__":
    unittest.main()
