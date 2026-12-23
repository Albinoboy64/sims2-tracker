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


if __name__ == "__main__":
    unittest.main()
