"""A game folder that has moved (101): the tracker follows it when it's sure, asks when it isn't, and either can be
undone. Real scans of made-up save folders in temporary places, through the watcher and the page's own requests."""
import json
import os
import shutil
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

from helpers import TempCase, package  # first: it puts the tracker's folder on the path

import ccsources
import firststart
import modchanges
import movedsaves
import savebackup
import server
import sims2data
import test_health
import test_map


class MovedBase(TempCase):
    def setUp(self):
        super().setUp()
        self.a, self.b = os.path.join(self.tmp, "Old", "The Sims 2"), os.path.join(self.tmp, "New", "The Sims 2")
        for p in (mock.patch.object(sims2data, "life_stage", lambda d, ver: "Adult"),
                  mock.patch.object(server, "SETTLE_SECONDS", 0)):
            p.start()
            self.addCleanup(p.stop)
        self.save(self.a, "N011", [0x1001, 0x1002], time.time() - 9000)
        self.save(self.a, "N012", [0x2001], time.time() - 8000)
        self.httpd = self.start_server()
        self.w = self.httpd.app.watcher
        self.old = self.found(self.a)
        self.note(self.old, "N011", "her first note")
        self.backup(f"{self.old}~N011", "first.zip")

    def save(self, game, code, sims, when):
        folder = os.path.join(game, "Neighborhoods", code)
        os.makedirs(os.path.join(folder, "Characters"), exist_ok=True)
        path = os.path.join(folder, f"{code}_Neighborhood.package")
        package(path, [(sims2data.T_FAMI, 0xFFFFFFFF, 5, test_health.fami(sims) + bytes(12), False)]
                + [(sims2data.T_SDSC, 0xFFFFFFFF, k + 1, test_map.sdsc(g), False) for k, g in enumerate(sims)])
        os.utime(path, (when, when))
        os.utime(os.path.join(folder, "Characters"), (when - 50, when - 50))

    def found(self, path):
        inst, _ = self.store.add_instance(path)
        self.w.scan_once()
        return inst

    def note(self, inst, folder, text, field="text"):
        with self.store.lock, self.store.conn as c:
            c.execute("INSERT OR REPLACE INTO notes VALUES (?,?,?,?)", (f"{inst}~{folder}", "sim:1", field, text))

    def notes(self, inst, folder):
        with self.store.lock:
            return sorted(r["value"] for r in self.store.conn.execute("SELECT value FROM notes WHERE hood=?", (f"{inst}~{folder}",)))

    def backup(self, key, name):
        folder = savebackup.folder_for(self.data, key)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, name), "w") as f:
            f.write("zip")

    def backups(self, inst, folder):
        try:
            return sorted(os.listdir(savebackup.folder_for(self.data, f"{inst}~{folder}")))
        except OSError:
            return []

    def move(self, copied=False):
        """As File Explorer: a move on one drive keeps every date, one to another drive gives folders new ones."""
        os.makedirs(os.path.dirname(self.b), exist_ok=True)
        if copied:
            shutil.copytree(self.a, self.b, copy_function=shutil.copy2)
            for code in os.listdir(os.path.join(self.b, "Neighborhoods")):
                os.utime(os.path.join(self.b, "Neighborhoods", code, "Characters"), None)
            shutil.rmtree(self.a)
        else:
            os.rename(self.a, self.b)

    def ask(self, path, body=None):
        r = urllib.request.Request(f"http://127.0.0.1:{self.httpd.server_address[1]}{path}", headers={"Content-Type": "application/json"},
                                   data=None if body is None else json.dumps(body).encode())
        try:
            with urllib.request.urlopen(r, timeout=30) as got:
                return json.load(got)
        except urllib.error.HTTPError as e:
            with e:
                return {"status": e.code, **json.load(e)}

    def paths(self):
        return {i["id"]: i["path"] for i in self.store.instances() if i["path"].startswith((os.path.join(self.tmp, "Old"), os.path.join(self.tmp, "New"), os.path.join(self.tmp, "Third")))}

    def keys(self):
        return sorted(h["id"] for h in self.ask("/api/hoods")["hoods"])


class Sure(MovedBase):
    def test_the_notes_and_backups_come_along(self):
        self.move()
        self.found(self.b)
        self.assertEqual(self.paths(), {self.old: self.b})
        self.assertEqual(self.keys(), [f"{self.old}~N011", f"{self.old}~N012"])
        self.assertEqual(self.notes(self.old, "N011"), ["her first note"])
        self.assertEqual(self.backups(self.old, "N011"), ["first.zip"])
        m = self.ask("/api/hoods")["moved"]
        self.assertIsNone(m["ask"])
        self.assertEqual([(j["to"], j["by_itself"], j["told"]) for j in m["joined"]], [(self.b, True, False)])

    def test_a_move_to_another_drive_too(self):
        self.move(copied=True)
        self.found(self.b)
        self.assertEqual(self.paths(), {self.old: self.b})
        self.assertEqual(self.notes(self.old, "N011"), ["her first note"])

    def test_another_drive_when_a_folder_was_the_newest(self):
        """The Characters folder can be newer than every file (two of the owner's six are); a copy gives it a new date."""
        for code in ("N011", "N012"):
            os.utime(os.path.join(self.a, "Neighborhoods", code, "Characters"), (time.time() - 3000,) * 2)
        self.w.scan_once()
        self.move(copied=True)
        self.found(self.b)
        self.assertEqual(self.paths(), {self.old: self.b})

    def test_a_missing_folder_is_looked_for_once_each_time_it_goes(self):
        looked, searched = [], []
        self.w.find_locations, self.w.start_deep_scan = lambda: looked.append(1), lambda: searched.append(1)
        away = self.a + " away"
        with mock.patch.object(movedsaves.threading, "current_thread", lambda: self.w):
            for n in (1, 2):
                self.w.moved.look()
                os.rename(self.a, away)
                self.w.moved.look()
                self.w.moved.look()
                self.assertEqual((len(looked), len(searched)), (n, n))
                os.rename(away, self.a)

    def test_saves_read_before_this_version_are_noted(self):
        with self.store.lock, self.store.conn as c:
            c.execute("DELETE FROM settings WHERE key LIKE 'hood:%:package_time'")
        self.w.moved._pruned = 0
        self.w.scan_once()
        self.assertTrue(self.store.setting(f"hood:{self.old}~N011:package_time"))

    def test_already_read_as_new_by_an_older_tracker(self):
        self.move()
        with mock.patch.object(movedsaves.MovedSaves, "look"):
            new = self.found(self.b)
        self.assertEqual(len(self.keys()), 4)
        self.w.scan_once()
        self.assertEqual(self.paths(), {self.old: self.b})
        self.assertNotIn(f"{new}~N011", self.keys())

    def test_undo_puts_them_apart_for_good(self):
        self.move(copied=True)
        new = self.found(self.b)
        [j] = self.ask("/api/hoods")["moved"]["joined"]
        self.w.scan_once()
        got = self.ask("/api/movedsaves", {"action": "undo", "id": j["id"]})
        self.assertTrue(got.get("ok"), got)
        self.w.scan_once()
        self.assertEqual(self.paths(), {self.old: self.a, new: self.b})
        self.assertEqual(self.notes(self.old, "N011"), ["her first note"])
        self.assertEqual(self.notes(new, "N011"), [])
        self.assertEqual(self.backups(self.old, "N011"), ["first.zip"])
        self.assertEqual(self.keys(), sorted(f"{i}~{f}" for i in (self.old, new) for f in ("N011", "N012")))
        self.assertIsNone(self.ask("/api/hoods")["moved"]["ask"], "it isn't asked again")

    def test_undo_keeps_what_came_since_with_the_new_folder(self):
        self.move()
        new = self.found(self.b)
        self.note(self.old, "N011", "typed since", "more")
        self.backup(f"{self.old}~N011", "since.zip")
        self.save(self.b, "N012", [0x2001, 0x2002], time.time() - 100)
        self.w.scan_once()
        [j] = self.ask("/api/hoods")["moved"]["joined"]
        self.ask("/api/movedsaves", {"action": "undo", "id": j["id"]})
        self.assertEqual(self.notes(self.old, "N011"), ["her first note"])
        self.assertEqual(self.notes(new, "N011"), ["her first note", "typed since"])
        self.assertEqual((self.backups(self.old, "N011"), self.backups(new, "N011")), (["first.zip"], ["since.zip"]))
        sims = lambda i: len(self.store.hood(f"{i}~N012")["sims"])   # noqa: E731
        self.assertEqual((sims(self.old), sims(new)), (1, 2))

    def test_custom_content_put_aside_goes_back_to_the_new_downloads(self):
        os.makedirs(os.path.join(self.a, "Downloads"))
        with open(os.path.join(self.a, "Downloads", "hair.package"), "w") as f:
            f.write("hair")
        ch = modchanges.Changes(self.data)
        ch.put_aside(self.old, os.path.join(self.a, "Downloads"), ["hair.package"])
        self.move()
        self.found(self.b)
        self.assertEqual(self.paths(), {self.old: self.b})
        ch.undo(self.old)
        self.assertTrue(os.path.isfile(os.path.join(self.b, "Downloads", "hair.package")))

    def test_a_turn_isnt_counted_twice_while_undo_is_kept(self):
        with self.store.lock, self.store.conn as c:
            c.execute("INSERT INTO plays (hood, fam_id, stamp) VALUES (?,?,?)", (f"{self.old}~N011", 5, time.time() - 9000))
        self.move()
        self.found(self.b)
        self.assertEqual([x["hood"] for x in self.store.sessions()], [f"{self.old}~N011"])

    def test_undo_puts_back_where_the_game_notes_and_links_had_got_to(self):
        """(419) Else a note typed in the game before the move came in a second time, or the old folder kept the new one's links."""
        links = os.path.join(self.data, ccsources.FILE_NAME)
        with open(links, "w", encoding="utf-8") as f:
            json.dump({f"game-{self.old}": {"a.package": {"page": "1"}}}, f)
        self.store.set_setting(f"events_seen:{self.old}", 100)
        self.store.set_setting(f"bridge_notes:{self.old}", {"t": 90, "texts": ["hi"]})
        self.move(copied=True)
        new = self.found(self.b)
        [j] = self.ask("/api/hoods")["moved"]["joined"]
        self.store.set_setting(f"events_seen:{self.old}", 200)
        with open(links, "w", encoding="utf-8") as f:
            json.dump({f"game-{self.old}": {"a.package": {"page": "1"}, "b.package": {"page": "2"}}}, f)
        self.assertTrue(self.ask("/api/movedsaves", {"action": "undo", "id": j["id"]})["ok"])
        self.assertEqual([self.store.setting(f"events_seen:{i}") for i in (self.old, new)], [100, 200])
        self.assertEqual([self.store.setting(f"bridge_notes:{i}") for i in (self.old, new)], [{"t": 90, "texts": ["hi"]}] * 2)
        with open(links, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {f"game-{self.old}": {"a.package": {"page": "1"}}, f"game-{new}": {"b.package": {"page": "2"}}})

    def test_undo_when_the_old_folder_is_back_keeps_its_backups_and_one_of_each(self):
        self.move(copied=True)
        new = self.found(self.b)
        [j] = self.ask("/api/hoods")["moved"]["joined"]
        shutil.copytree(self.b, self.a, copy_function=shutil.copy2)
        back = self.found(self.a)
        self.assertNotIn(back, (self.old, new))
        self.backup(f"{back}~N011", "back.zip")
        self.assertTrue(self.ask("/api/movedsaves", {"action": "undo", "id": j["id"]})["ok"])
        self.assertEqual(self.backups(self.old, "N011"), ["back.zip", "first.zip"])
        self.assertEqual(self.backups(back, "N011"), [])

    def test_a_folder_name_in_other_capitals_is_one_neighbourhood_after_undo(self):
        self.move()
        os.rename(os.path.join(self.b, "Neighborhoods", "N011"), os.path.join(self.b, "Neighborhoods", "x"))
        os.rename(os.path.join(self.b, "Neighborhoods", "x"), os.path.join(self.b, "Neighborhoods", "n011"))
        new = self.found(self.b)
        self.note(self.old, "n011", "typed since", "more")
        [j] = self.ask("/api/hoods")["moved"]["joined"]
        self.assertTrue(self.ask("/api/movedsaves", {"action": "undo", "id": j["id"]})["ok"])
        self.w.scan_once()
        self.assertEqual([k.split("~")[1] for k in self.keys() if k.startswith(f"{new}~")], ["N012", "n011"])
        self.assertEqual(self.notes(new, "n011"), ["her first note", "typed since"])

    def test_the_entry_is_called_what_its_folder_is(self):
        self.b = os.path.join(self.tmp, "New", "My Sims 2")
        self.move()
        self.found(self.b)
        label = lambda: next(i["label"] for i in self.store.instances() if i["id"] == self.old)   # noqa: E731
        self.assertEqual(label(), "My Sims 2")
        [j] = self.ask("/api/hoods")["moved"]["joined"]
        self.ask("/api/movedsaves", {"action": "undo", "id": j["id"]})
        self.assertEqual(label(), "The Sims 2")

    def test_a_name_the_player_gave_stays(self):
        with self.store.lock, self.store.conn as c:
            c.execute("UPDATE instances SET label='Main game' WHERE id=?", (self.old,))
        self.b = os.path.join(self.tmp, "New", "My Sims 2")
        self.move()
        self.found(self.b)
        self.assertEqual([i["label"] for i in self.store.instances() if i["id"] == self.old], ["Main game"])

    def test_an_unplugged_drive_doesnt_start_a_search_of_every_drive(self):
        looked, searched = [], []
        self.w.find_locations, self.w.start_deep_scan = lambda: looked.append(1), lambda: searched.append(1)
        with mock.patch.object(movedsaves, "_drive_there", lambda p: False):
            self.w.moved._search([{"id": self.old, "path": self.a}], [])
        self.assertEqual((len(looked), len(searched)), (1, 0))

    def test_moved_twice_undoes_the_last(self):
        self.move()
        self.found(self.b)
        c = os.path.join(self.tmp, "Third", "The Sims 2")
        os.makedirs(os.path.dirname(c))
        os.rename(self.b, c)
        new = self.found(c)
        [j] = self.ask("/api/hoods")["moved"]["joined"]
        self.assertEqual((j["from"], j["to"]), (self.b, c))
        with self.store.lock:
            kept = [r["id"] for r in self.store.conn.execute("SELECT id FROM hoods WHERE id LIKE 'was~%'")]
        self.assertEqual(len(kept), 2, "the first move's copies are gone")
        self.assertTrue(self.ask("/api/movedsaves", {"action": "undo", "id": j["id"]})["ok"])
        self.assertEqual(self.paths(), {self.old: self.b, new: c})
        self.assertEqual(self.notes(self.old, "N011"), ["her first note"])

    def test_the_kept_copies_go_in_the_end(self):
        self.move()
        self.found(self.b)
        self.w.moved._prune(time.time() + 15 * 86400)
        self.assertEqual(self.ask("/api/hoods")["moved"]["joined"], [])
        with self.store.lock:
            self.assertEqual([r["id"] for r in self.store.conn.execute("SELECT id FROM hoods ORDER BY id")],
                             [f"{self.old}~N011", f"{self.old}~N012"])


class Unsure(MovedBase):
    def played_since(self):
        self.move()
        self.save(self.b, "N011", [0x1001, 0x1002, 0x1003], time.time() - 60)
        new = self.found(self.b)
        self.w.moved._sig = None
        self.w.scan_once()
        return new

    def test_played_since_is_a_question(self):
        new = self.played_since()
        self.assertEqual(self.paths(), {self.old: self.a, new: self.b})
        q = self.ask("/api/hoods")["moved"]["ask"]
        self.assertEqual((q["old"], q["new"], q["from"], q["to"]), (self.old, new, self.a, self.b))

    def test_yes_joins_what_was_typed_in_both(self):
        new = self.played_since()
        self.note(new, "N011", "typed in the new place", "more")
        self.backup(f"{new}~N011", "later.zip")
        got = self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new})
        self.assertTrue(got.get("ok"), got)
        self.w.scan_once()
        self.assertEqual(self.paths(), {self.old: self.b})
        self.assertEqual(self.notes(self.old, "N011"), ["her first note", "typed in the new place"])
        self.assertEqual(self.backups(self.old, "N011"), ["first.zip", "later.zip"])
        self.assertEqual(len(self.store.hood(f"{self.old}~N011")["sims"]), 3)
        [j] = got["moved"]["joined"]
        got = self.ask("/api/movedsaves", {"action": "undo", "id": j["id"]})   # and a wrong Yes undone
        self.assertTrue(got.get("ok"), got)
        self.assertEqual((self.notes(self.old, "N011"), self.notes(new, "N011")), (["her first note"], ["typed in the new place"]))
        self.assertEqual((self.backups(self.old, "N011"), self.backups(new, "N011")), (["first.zip"], ["later.zip"]))
        self.assertEqual(self.paths(), {self.old: self.a, new: self.b})

    def changes(self, inst, folder, *fields):
        with self.store.lock:
            return [(r["subject"], r["field"], r["old"], r["new"]) for r in self.store.conn.execute(
                "SELECT * FROM changes WHERE hood=? ORDER BY stamp, id", (f"{inst}~{folder}",)) if r["field"] in fields]

    def test_the_new_places_timeline_comes_along_once(self):
        """404: moved before the tracker followed moves, and played on for weeks as a new entry."""
        self.save(self.a, "N011", [0x1001, 0x1002, 0x1003, 0x1004], time.time() - 7000)
        self.w.scan_once()
        self.move()
        with mock.patch.object(movedsaves.MovedSaves, "look"):
            new = self.found(self.b)
            for k, sims in enumerate(([0x1001, 0x1002, 0x1003], [0x1001, 0x1002])):
                self.save(self.b, "N011", sims, time.time() - 600 + 200 * k)
                self.w.scan_once()
        was = self.changes(new, "N011", "gone")
        self.assertEqual(len(was), 2)
        self.store.set_note(f"{new}~N011", "00001001", "looks", "pretty")
        self.w.moved._sig = None
        self.w.scan_once()
        self.assertTrue(self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new}).get("ok"))
        self.w.scan_once()
        self.assertEqual(self.changes(self.old, "N011", "gone"), was, "there, and not again from reading the save after the join")
        self.assertEqual(len(self.changes(self.old, "N011", "looks")), 1)
        self.save(self.b, "N011", [0x1001], time.time() - 20)
        self.w.scan_once()
        self.assertEqual(len(self.changes(self.old, "N011", "gone")), 3, "and the next save is read as ever")

    def test_a_neighbourhood_only_the_new_place_has_keeps_its_timeline(self):
        """404: when it joined by itself, it was read afresh and its Timeline went."""
        self.move()
        self.save(self.b, "N013", [0x4001, 0x4002], time.time() - 700)
        with mock.patch.object(movedsaves.MovedSaves, "look"):
            new = self.found(self.b)
            self.save(self.b, "N013", [0x4001], time.time() - 300)
            self.w.scan_once()
        was = self.changes(new, "N013", "gone")
        self.assertEqual(len(was), 1)
        self.w.moved._sig = None
        self.w.scan_once()
        self.assertEqual(self.paths(), {self.old: self.b})
        self.w.scan_once()
        self.assertEqual(self.changes(self.old, "N013", "gone"), was)

    def test_written_notes_from_both_places_are_kept(self):
        """406: and a rating given in both is the new place's."""
        new = self.played_since()
        self.store.add_note(f"{self.old}~N011", "00001001", "wants to be a chef")
        self.store.add_note(f"{new}~N011", "00001001", "wants to be a mayor")
        self.store.set_note(f"{self.old}~N011", "00001001", "looks", "ugly")
        self.store.set_note(f"{new}~N011", "00001001", "looks", "pretty")
        self.assertTrue(self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new}).get("ok"))
        key = f"{self.old}~N011"
        self.assertEqual(sorted(n["text"] for n in self.store.journal(key)["00001001"]), ["wants to be a chef", "wants to be a mayor"])
        self.assertEqual(self.store.notes(key)["00001001"]["looks"], "pretty")

    def test_where_both_have_an_answer_the_new_places_is_kept(self):
        """603: two heirs in one generation, a goal twice, and the old place's left-out households winning."""
        new = self.played_since()
        o, n = f"{self.old}~N011", f"{new}~N011"
        family = {"00001001": ("00001002", "00001003"), "00001003": ("00001004",)}   # (the founder's two children, and a grandchild)
        with self.store.lock, self.store.conn as c:
            for hood in (o, n):
                for g in ("00001001", "00001002", "00001003", "00001004"):
                    tree = {"parents": [p for p, kids in family.items() if g in kids], "children": list(family.get(g, ())), "spouses": [], "siblings": []}
                    c.execute("INSERT OR REPLACE INTO sims (hood, guid, data, first_seen, last_seen) VALUES (?,?,?,1,1)", (hood, g, json.dumps({"tree": tree, "family_id": 5})))
                c.execute("INSERT OR REPLACE INTO families (hood, fam_id, household, present, members) VALUES (?,5,1,1,'[]')", (hood,))
        rule = lambda v: {"kind": "funds", "value": v}   # noqa: E731
        for hood, heirs, goals, out in ((o, ("00001002", "00001004"), ("Save up", "Learn piano"), [7, 8]), (n, ("00001003",), ("save up ", "See the world"), [9])):
            for g in heirs:
                self.store.set_note(hood, g, "heir", "Yes")
            for t in goals:
                self.assertIsNone(self.store.set_goal(hood, "00001001", t, {"kind": "manual", "done": hood == n and t == "save up "}))
            self.store.set_hood_pref(hood, "rotation_out", out)
        self.store.set_hood_pref(o, "legacy_founder", "00001001")
        self.store.set_hood_pref(o, "turn_days_fam", {"5": 3, "6": 4})
        self.store.set_hood_pref(n, "turn_days_fam", {"5": 7})
        self.store.set_hood_pref(o, "round_breaks", [100, 200])
        self.store.set_hood_pref(n, "round_breaks", [300])
        self.w.moved._sig = None
        self.w.moved.look()
        self.assertTrue(self.ask("/api/hoods")["moved"]["ask"]["typed"], "the question says whose answers are kept")
        before = [json.dumps([self.store.notes(h), self.store.goals(h), {k: v for k, v in self.store.hood_prefs(h).items() if k in self.store.HOOD_PREFS}], sort_keys=True) for h in (o, n)]
        got = self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new})
        self.assertTrue(got["moved"]["joined"][0]["clash"], got)
        self.assertEqual({g for g, v in self.store.notes(o).items() if v.get("heir")}, {"00001003", "00001004"}, "one heir a generation: the new place's, and the one only the old had")
        self.assertEqual(sorted(g["title"] for g in self.store.goals(o)["00001001"]), ["Learn piano", "See the world", "save up "])
        with self.store.lock:
            self.assertEqual(self.store.conn.execute("SELECT COUNT(*) AS n FROM challenges WHERE hood=? AND ended IS NULL", (o,)).fetchone()["n"], 1, "one set of goals for the household")
        prefs = self.store.hood_prefs(o)
        self.assertEqual([prefs[k] for k in ("rotation_out", "legacy_founder", "turn_days_fam", "round_breaks")], [[9], "00001001", {"5": 7, "6": 4}, [100, 200, 300]])
        self.assertTrue(self.ask("/api/movedsaves", {"action": "undo", "id": got["moved"]["joined"][0]["id"]}).get("ok"))
        self.assertEqual([json.dumps([self.store.notes(h), self.store.goals(h), {k: v for k, v in self.store.hood_prefs(h).items() if k in self.store.HOOD_PREFS}], sort_keys=True)
                          for h in (o, n)], before, "Undo gives each its own back")

    def test_two_running_challenges_leave_the_new_places_running(self):
        """603: the old one is finished, not lost, and its goals go with the household; a goals list goes into a challenge."""
        import challenges
        new = self.played_since()
        o, n = f"{self.old}~N011", f"{new}~N011"
        goal = challenges.sim_goal_item("abcdef01", "00001001", "Learn piano", {"kind": "manual"})
        mine, was = (challenges.new_challenge(5, challenges.PRESET_KEYS[1], "00001001", t) for t in (200, 100))
        was = challenges.validate(dict(was, items=was["items"] + [goal]))
        holder = challenges.validate(dict(challenges.new_goals(6, 100), items=[goal]))
        with self.store.lock, self.store.conn as c:
            for hood, cid, fam, d in ((o, "aa", 5, was), (n, "bb", 5, mine), (o, "cc", 6, dict(was, fam=6)), (n, "dd", 6, holder)):
                c.execute("INSERT INTO challenges VALUES (?,?,?,?,?,?)", (hood, cid, fam, 100, None, json.dumps(d)))
        self.assertTrue(self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new}).get("ok"))
        with self.store.lock:
            rows = {r["id"]: (r["ended"] is None, sum(i["kind"] == "sim_goal" for i in json.loads(r["data"])["items"])) for r in self.store.conn.execute("SELECT * FROM challenges WHERE hood=?", (o,))}
        self.assertEqual(rows, {"aa": (False, 0), "bb": (True, 1), "cc": (True, 1)})
        self.assertEqual(self.ask("/api/hoods")["moved"]["joined"][0]["ended"], 1, "(707) and the player is told")

    def test_the_question_says_whose_answers_are_kept_for_settings_too(self):
        """709: it was said only when the new place had notes or goals, not with an heir's founder or households left out."""
        new = self.played_since()
        for expected in (False, True):
            self.w.moved._sig = None
            self.w.moved.look()
            self.assertEqual(self.ask("/api/hoods")["moved"]["ask"]["typed"], expected)
            self.store.set_hood_pref(f"{new}~N011", "rotation_out", [9])

    def test_looking_at_a_challenge_isnt_something_typed(self):
        """701: the page writes a finished challenge's result as it's looked at, and Undo then left the old place's data with the new."""
        import challenges
        for ticked in (False, True):
            with self.subTest(ticked=ticked):
                if ticked:
                    self.tearDown(); self.doCleanups(); self.setUp()
                new = self.played_since()
                o, n = f"{self.old}~N011", f"{new}~N011"
                was, mine = (challenges.validate(challenges.new_challenge(5, challenges.PRESET_KEYS[1], "00001001", t)) for t in (100, 200))
                with self.store.lock, self.store.conn as c:
                    for hood, cid, d in ((o, "aa", was), (n, "bb", mine)):
                        c.execute("INSERT INTO challenges VALUES (?,?,?,?,?,?)", (hood, cid, 5, 100, None, json.dumps(d)))
                self.assertTrue(self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new}).get("ok"))
                kept = lambda h: {r["id"]: json.loads(r["data"]) for r in self.store.challenges(h)}   # noqa: E731
                before = kept(o)
                self.ask(f"/api/challenges/{o}")
                self.assertNotEqual(kept(o), before, "looking at them wrote something: what this test is for")
                if ticked:   # (a real change is still one)
                    self.store.update_challenge(o, "bb", lambda cur, ended: dict(cur, packs=7))
                [j] = self.ask("/api/hoods")["moved"]["joined"]
                self.assertTrue(self.ask("/api/movedsaves", {"action": "undo", "id": j["id"]}).get("ok"))
                self.assertEqual((sorted(kept(o)), sorted(kept(n))), (["aa"], ["aa", "bb"] if ticked else ["bb"]))
                self.assertEqual("her first note" in self.notes(new, "N011"), ticked)

    def test_a_join_costs_no_backups(self):
        """602: the new place's save had its backup, yet each neighbourhood got another, and three of the old place's went to the Recycle Bin."""
        new = self.played_since()
        o, n = f"{self.old}~N011", f"{new}~N011"
        for k in range(4):
            name = f"old {k}.zip"
            self.backup(o, name)
            os.utime(os.path.join(savebackup.folder_for(self.data, o), name), (time.time() - 3000 - k, time.time() - 3000 - k))
        self.assertTrue(self.w.backup_hood(n)[0])
        had, theirs = self.backups(self.old, "N011"), self.backups(new, "N011")
        self.assertEqual((len(had), len(theirs)), (5, 1))
        got = self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new})
        self.w.scan_once()
        self.assertNotIn(o, [k for k, *_ in firststart.due(self.w)], "that save has its backup")
        with mock.patch("hoodversions.recycle", lambda p, warn=True: os.remove(p)):
            for k in range(5):   # (played on: the usual tidying goes on round them)
                self.save(self.b, "N011", [0x1001, 0x1002, 0x1003], time.time() - 50 + k)
                self.w.scan_once()
                with mock.patch.object(savebackup.time, "strftime", lambda *a, k=k, real=time.strftime: real(*a) + f" {k}"):
                    self.assertTrue(self.w.backup_hood(o)[0])
            now = self.backups(self.old, "N011")
            self.assertLessEqual({*had, *theirs}, set(now))
            self.assertTrue(self.ask("/api/movedsaves", {"action": "undo", "id": got["moved"]["joined"][0]["id"]}).get("ok"))
            self.assertEqual(self.backups(self.old, "N011"), had, "Undo gives back every one")
            self.assertLessEqual(set(theirs), set(self.backups(new, "N011")))
        self.assertEqual(self.w.moved.spared(o), set(), "and nothing is held back after it")

    PHOTO = "a" * 24 + ".png"

    def photos(self, inst):
        return {n["text"]: n["pics"] for ns in self.store.journal(f"{inst}~N011").values() for n in ns}

    def test_a_notes_photos_come_along_and_back(self):
        """530: 8.60 dropped them, from the new place's notes as it joined and from the old one's at Undo."""
        new = self.played_since()
        self.store.add_note(f"{self.old}~N011", "00001001", "from before", [self.PHOTO])
        self.store.add_note(f"{new}~N011", "00001001", "from since", ["b" + self.PHOTO[1:]])
        self.assertTrue(self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new}).get("ok"))
        both = {"from before": [self.PHOTO], "from since": ["b" + self.PHOTO[1:]]}
        self.assertEqual(self.photos(self.old), both)
        self.assertTrue(self.ask("/api/movedsaves", {"action": "undo", "id": self.ask("/api/hoods")["moved"]["joined"][0]["id"]}).get("ok"))
        self.assertEqual((self.photos(self.old), self.photos(new)), ({"from before": both["from before"]}, {"from since": both["from since"]}))

    def test_photos_8_60_left_off_are_put_back_once(self):
        """530: what a join by 8.60 left: the new place's notes and the kept copies without photos."""
        new = self.played_since()
        for text in ("from before", "changed since"):
            self.store.add_note(f"{self.old}~N011", "00001001", text, [self.PHOTO])
        self.store.add_note(f"{new}~N011", "00001001", "from since", [self.PHOTO])
        self.assertTrue(self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new}).get("ok"))
        moved = self.w.moved
        kept = moved._kept()
        rec = kept["joined"][0]
        del rec["photos"]
        with self.store.lock, self.store.conn as c:
            c.execute("UPDATE journal SET pics=NULL WHERE hood=? OR hood=? AND text='from since'", (f"was~{rec['id']}~N011", f"{self.old}~N011"))
        rec["hoods"]["N011"] = moved._print(f"{self.old}~N011")
        moved._keep(kept)
        moved._photos_back()
        rec = moved._kept()["joined"][0]
        self.assertEqual(self.photos(self.old), {t: [self.PHOTO] for t in ("from before", "changed since", "from since")})
        self.assertEqual((rec["photos"], rec["hoods"]["N011"]), (movedsaves.PHOTOS_BACK, moved._print(f"{self.old}~N011")), "not taken for something typed since")
        note = next(n for n in self.store.journal(f"{self.old}~N011")["00001001"] if n["text"] == "from since")
        self.store.edit_note(f"{self.old}~N011", note["id"], "from since", [])
        moved._photos_back()
        self.assertEqual(self.photos(self.old)["from since"], [], "one taken off by the player stays off")
        self.assertEqual(sorted(p for p, in self.store.conn.execute("SELECT pics FROM journal WHERE hood=?", (f"was~{rec['id']}~N011",))), [f'["{self.PHOTO}"]'] * 2)

    def test_photos_put_back_on_an_edited_note_and_on_two_alike(self):
        """710, 711: the kept copy of a note edited since got none, and two notes alike in every way both got the first one's."""
        new = self.played_since()
        other = "b" + self.PHOTO[1:]
        for text, pic in (("edited", self.PHOTO), ("alike", self.PHOTO), ("alike", other)):
            self.store.add_note(f"{self.old}~N011", "00001001", text, [pic])
        live = f"{self.old}~N011"
        with self.store.lock, self.store.conn as c:
            c.execute("UPDATE journal SET created=5, updated=5 WHERE hood=? AND text='alike'", (live,))
        self.assertTrue(self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new}).get("ok"))
        moved = self.w.moved
        kept = moved._kept()
        rec = kept["joined"][0]
        rec["photos"] = True   # (981: 8.61 to 8.67 marked theirs so, having missed these)
        was = f"was~{rec['id']}~N011"
        with self.store.lock, self.store.conn as c:
            c.execute("UPDATE journal SET pics=NULL WHERE hood=?", (was,))
            c.execute("UPDATE journal SET text='edited since', updated=updated+60 WHERE hood=? AND text='edited'", (live,))
        moved._keep(kept)
        moved._photos_back()
        got = [tuple(r) for r in self.store.conn.execute("SELECT text, pics FROM journal WHERE hood=? ORDER BY id", (was,))]
        self.assertEqual(got, [(t, f'["{p}"]') for t, p in (("edited", self.PHOTO), ("alike", self.PHOTO), ("alike", other))])

    def test_a_photo_taken_since_stays_out_of_the_kept_copy(self):
        """1009: a note edited since the join, with a photo taken since put on it: the copy Undo goes back to gets the old one only."""
        new = self.played_since()
        live, since = f"{self.old}~N011", "c" + self.PHOTO[1:]
        self.store.add_note(live, "00001001", "edited", [self.PHOTO])
        self.assertTrue(self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new}).get("ok"))
        moved = self.w.moved
        kept = moved._kept()
        rec = kept["joined"][0]
        rec["photos"] = True
        was = f"was~{rec['id']}~N011"
        with self.store.lock, self.store.conn as c:
            for name, day in ((self.PHOTO, -86400), (since, 60)):
                c.execute("INSERT INTO pictures (hood, name, taken) VALUES (?,?,?)", (live, name, rec["at"] + day))
            c.execute("UPDATE journal SET pics=NULL WHERE hood=?", (was,))
        note = next(n for n in self.store.journal(live)["00001001"] if n["text"] == "edited")
        self.store.edit_note(live, note["id"], "edited since", [self.PHOTO, since])
        moved._keep(kept)
        moved._photos_back()
        self.assertEqual([r[0] for r in self.store.conn.execute("SELECT pics FROM journal WHERE hood=? AND text='edited'", (was,))], [f'["{self.PHOTO}"]'])
        self.assertEqual(self.photos(self.old)["edited since"], [self.PHOTO, since], "the player's own keeps both")

    def test_photos_put_back_where_two_alike_became_one(self):
        """711: two notes alike in every way, with the same photos, had become one since: both kept ones get them."""
        new = self.played_since()
        live = f"{self.old}~N011"
        for _ in range(2):
            self.store.add_note(live, "00001001", "alike", [self.PHOTO])
        with self.store.lock, self.store.conn as c:
            c.execute("UPDATE journal SET created=5, updated=5 WHERE hood=? AND text='alike'", (live,))
        self.assertTrue(self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new}).get("ok"))
        moved = self.w.moved
        kept = moved._kept()
        rec = kept["joined"][0]
        del rec["photos"]
        was = f"was~{rec['id']}~N011"
        with self.store.lock, self.store.conn as c:
            c.execute("UPDATE journal SET pics=NULL WHERE hood=?", (was,))
            c.execute("DELETE FROM journal WHERE id=(SELECT MAX(id) FROM journal WHERE hood=? AND text='alike')", (live,))
        moved._keep(kept)
        moved._photos_back()
        got = [tuple(r) for r in self.store.conn.execute("SELECT text, pics FROM journal WHERE hood=? AND text='alike'", (was,))]
        self.assertEqual(got, [("alike", f'["{self.PHOTO}"]')] * 2)

    def test_two_copies_side_by_side_are_a_question_when_one_goes(self):
        """405: the same saves in two game folders for months, nothing typed in the second."""
        shutil.copytree(self.a, self.b, copy_function=shutil.copy2)
        new = self.found(self.b)
        with self.store.lock, self.store.conn as c:
            c.execute("UPDATE instances SET found=? WHERE id=?", (time.time() - 90 * 86400, new))
        shutil.rmtree(self.a)
        self.w.moved._sig = None
        self.w.scan_once()
        self.assertEqual(self.paths(), {self.old: self.a, new: self.b}, "joined by itself")
        self.assertEqual(self.ask("/api/hoods")["moved"]["ask"]["new"], new)

    def test_no_is_remembered_and_can_be_changed_in_settings(self):
        new = self.played_since()
        self.assertTrue(self.ask("/api/movedsaves", {"action": "no", "old": self.old, "new": new})["ok"])
        self.w.moved._sig = None
        self.w.scan_once()
        m = self.ask("/api/hoods")["moved"]
        self.assertIsNone(m["ask"])
        self.assertEqual([(q["old"], q["new"]) for q in m["apart"]], [(self.old, new)])
        self.assertTrue(self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new})["ok"])
        self.assertEqual(self.paths(), {self.old: self.b})

    def test_a_drive_thats_unplugged_is_a_question(self):
        self.move()
        with mock.patch.object(movedsaves, "_drive_there", lambda p: False):
            new = self.found(self.b)
            self.w.moved._sig = None
            self.w.scan_once()
        self.assertEqual(self.paths(), {self.old: self.a, new: self.b})
        self.assertEqual(self.ask("/api/hoods")["moved"]["ask"]["new"], new)

    def test_two_places_are_a_question(self):
        self.move()
        c = os.path.join(self.tmp, "Third", "The Sims 2")
        shutil.copytree(self.b, c, copy_function=shutil.copy2)
        self.store.add_instance(c)
        self.found(self.b)
        self.w.moved._sig = None
        self.w.scan_once()
        self.assertEqual(len(self.paths()), 3)
        self.assertIsNotNone(self.ask("/api/hoods")["moved"]["ask"])

    def test_the_place_with_the_most_of_them_is_asked_about_first(self):
        """503: another game folder with one of the two neighbourhoods was named, as it came first in the list."""
        self.move()
        c = os.path.join(self.tmp, "Third", "The Sims 2")
        shutil.copytree(os.path.join(self.b, "Neighborhoods", "N011"), os.path.join(c, "Neighborhoods", "N011"), copy_function=shutil.copy2)
        part = self.found(c)
        self.w.moved._sig = None
        with mock.patch.object(self.w.moved, "_read", lambda n: n["id"] == part):   # the whole one is still being read
            self.store.add_instance(self.b)
            self.w.moved._look()
            self.assertIsNone(self.w.moved.asking, "asked before the likeliest place was read")
        full = self.found(self.b)
        self.w.moved._sig = None
        self.w.scan_once()
        q = self.ask("/api/hoods")["moved"]["ask"]
        self.assertEqual((q["new"], q["here"], q["of"]), (full, 2, 2))
        self.ask("/api/movedsaves", {"action": "no", "old": self.old, "new": full})
        q = self.ask("/api/hoods")["moved"]["ask"]
        self.assertEqual((q["new"], q["here"], q["of"]), (part, 1, 2))

    def test_the_sims_decide_not_the_folder_names(self):
        """604: a new game folder with every folder name beat the real place, played on since with fewer of them."""
        for d in ("N011", "N012"):
            shutil.rmtree(os.path.join(self.a, "Neighborhoods", d))
            self.store.delete_hood_data(f"{self.old}~{d}")
        made = {"N001": [0x1001, 0x1002, 0x1003, 0x1004], "N002": [0x2001], "N003": [0x3001]}
        for k, (code, sims) in enumerate(made.items()):
            self.save(self.a, code, sims, time.time() - 7000 - k)
        with mock.patch.object(self.w.versions, "maxis_originals", lambda inst: {}):   # (N001 and the rest came with the game)
            self.w.scan_once()
            with self.store.lock, self.store.conn as c:
                c.execute("INSERT INTO plays (hood, fam_id, stamp) VALUES (?,5,?)", (f"{self.old}~N001", time.time() - 7000))
            shutil.rmtree(self.a)
            third = os.path.join(self.tmp, "Third", "The Sims 2")
            for code, sims in (("N001", [0x1001]), ("N002", [0x2001]), ("N003", [0x3001])):   # as it came with the game
                self.save(third, code, sims, time.time() - 500)
            self.save(self.b, "N001", made["N001"] + [0x1005], time.time() - 400)
            with mock.patch.object(movedsaves.MovedSaves, "look"):
                fresh, new = self.found(third), self.found(self.b)
            self.w.moved._sig = None
            self.w.scan_once()
            q = self.ask("/api/hoods")["moved"]["ask"]
            self.assertEqual((q["new"], q["here"], q["of"], q["sims"]), (new, 1, 3, [4, 4]))
            self.ask("/api/movedsaves", {"action": "no", "old": self.old, "new": new})
            q = self.ask("/api/hoods")["moved"]["ask"]
            self.assertEqual((q["new"], q["here"], q["of"], q["sims"]), (fresh, 2, 3, [3, 6]), "the others are asked about after, with what's there")

    def test_other_sims_under_the_same_folder_name_arent_asked_about(self):
        """604: whatever the neighbourhood is called."""
        shutil.rmtree(self.a)
        self.save(self.b, "N011", [0x7001, 0x7002], time.time() - 60)
        self.found(self.b)
        self.w.moved._sig = None
        self.w.scan_once()
        self.assertIsNone(self.ask("/api/hoods")["moved"]["ask"])

    def test_too_different_to_ask_about_can_still_be_joined_in_settings(self):
        """706: with fewer than half the household Sims there, the two could never be joined."""
        shutil.rmtree(os.path.join(self.a, "Neighborhoods", "N012"))
        self.store.delete_hood_data(f"{self.old}~N012")
        self.save(self.a, "N011", [0x1001, 0x1002, 0x1003], time.time() - 7000)
        self.w.scan_once()
        shutil.rmtree(self.a)
        self.save(self.b, "N011", [0x1001, 0x7002, 0x7003], time.time() - 60)
        new = self.found(self.b)
        self.w.moved._sig = None
        self.w.scan_once()
        m = self.ask("/api/hoods")["moved"]
        self.assertEqual((m["ask"], [(q["new"], q["sims"], q["maybe"]) for q in m["apart"]]), (None, [(new, [1, 3], True)]))
        self.assertTrue(self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new})["ok"])
        self.assertEqual((self.paths(), self.notes(self.old, "N011")), ({self.old: self.b}, ["her first note"]))

    def test_a_half_moved_neighbourhood_doesnt_stop_the_question(self):
        """607: the tracker's own half-done folder is never read, so nothing waits for it."""
        shutil.copytree(os.path.join(self.a, "Neighborhoods", "N012"), os.path.join(self.a, "Neighborhoods", "N013.moving"))
        new = self.played_since()
        self.assertEqual((self.ask("/api/hoods")["moved"]["ask"] or {}).get("new"), new)

    def test_one_that_cant_be_read_there_doesnt_stop_the_question(self):
        """627: with a neighbourhood damaged in the new place, or stored online only, nothing was ever asked."""
        self.move()
        self.save(self.b, "N011", [0x1001, 0x1002, 0x1003], time.time() - 60)
        with open(os.path.join(self.b, "Neighborhoods", "N012", "N012_Neighborhood.package"), "wb") as f:
            f.write(b"DBPF damaged")
        new = self.found(self.b)
        self.w.moved._sig = None
        self.w.scan_once()
        self.assertIn(f"{new}~N012", self.w._read_failed)
        self.assertEqual((self.ask("/api/hoods")["moved"]["ask"] or {}).get("new"), new)

    def test_nothing_is_asked_when_none_of_whats_read_is_theirs(self):
        """627: a folder that can't be read is no sign by itself that it's the same neighbourhood."""
        shutil.rmtree(self.a)
        self.save(self.b, "N011", [0x7001, 0x7002], time.time() - 60)
        os.makedirs(os.path.join(self.b, "Neighborhoods", "N012"))
        with open(os.path.join(self.b, "Neighborhoods", "N012", "N012_Neighborhood.package"), "wb") as f:
            f.write(b"DBPF damaged")
        self.found(self.b)
        self.w.moved._sig = None
        self.w.scan_once()
        self.assertIsNone(self.ask("/api/hoods")["moved"]["ask"])

    def test_a_note_edited_after_a_join_comes_once(self):
        """606: edited, undone and joined again, it was there twice."""
        new, key = self.played_since(), f"{self.old}~N011"
        first = self.store.add_note(key, "00001001", "from before")
        self.store.add_note(key, "00001001", "another")
        ask = {"action": "yes", "old": self.old, "new": new}
        [j] = self.ask("/api/movedsaves", ask)["moved"]["joined"]
        self.store.edit_note(key, next(n["id"] for n in self.store.journal(key)["00001001"] if n["text"] == "from before"), "put right")
        self.assertTrue(first and self.ask("/api/movedsaves", {"action": "undo", "id": j["id"]}).get("ok"))
        self.assertTrue(self.ask("/api/movedsaves", ask).get("ok"))
        self.assertEqual(sorted(n["text"] for n in self.store.journal(key)["00001001"]), ["another", "put right"])

    def test_the_old_places_backups_are_counted_after_undo(self):
        """605: "0 backups", with one there."""
        new = self.played_since()
        [j] = self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new})["moved"]["joined"]
        self.assertNotIn("links", movedsaves.json.dumps(self.store.setting("moved_saves")))   # (611)
        self.assertTrue(self.store.setting(f"moved_links:{j['id']}"))
        self.assertTrue(self.ask("/api/movedsaves", {"action": "undo", "id": j["id"]}).get("ok"))
        self.assertIsNone(self.store.setting(f"moved_links:{j['id']}"))
        got = {h["home"]: h for h in self.ask(f"/api/versions?inst={self.old}")["hoods"]}
        self.assertEqual([b["name"] for b in got[f"{self.old}~N011"]["kept"]["backups"]], ["first.zip"])
        self.assertIsNone(got[f"{self.old}~N012"]["kept"])

    def test_two_arranged_orders_become_one(self):
        """508: numbers joined household by household gave two households the same one."""
        new = self.played_since()
        self.store.set_rotation_order(f"{self.old}~N011", [1, 2, 3])
        self.store.set_rotation_order(f"{new}~N011", [3, 1])
        self.assertTrue(self.ask("/api/movedsaves", {"action": "yes", "old": self.old, "new": new}).get("ok"))
        got = {k: v["rotation"] for k, v in self.store.notes(f"{self.old}~N011").items() if "rotation" in v}
        self.assertEqual(got, {"family:3": "1", "family:1": "2", "family:2": "3"})

    def test_joining_again_after_undo_doubles_nothing(self):
        """509."""
        new, key = self.played_since(), f"{self.old}~N011"
        self.store.add_note(key, "00001001", "from before")
        ask = {"action": "yes", "old": self.old, "new": new}
        [j] = self.ask("/api/movedsaves", ask)["moved"]["joined"]
        self.store.add_note(key, "00001001", "after the join")
        self.assertTrue(self.ask("/api/movedsaves", {"action": "undo", "id": j["id"]}).get("ok"))
        self.assertTrue(self.ask("/api/movedsaves", ask).get("ok"))
        self.assertEqual(sorted(n["text"] for n in self.store.journal(key)["00001001"]), ["after the join", "from before"])
        rows = [tuple(r) for r in self.store.conn.execute("SELECT subject, stamp, field, old, new FROM changes WHERE hood=?", (key,))]
        self.assertEqual(len(rows), len(set(rows)))

    def test_two_games_side_by_side_arent_a_move(self):
        new = self.store.add_instance(self.b)[0]
        self.save(self.b, "N011", [0x3001], time.time() - 5000)
        with self.store.lock, self.store.conn as c:
            c.execute("UPDATE instances SET found=? WHERE id=?", (time.time() - 9 * 86400, new))
        self.w.scan_once()
        shutil.rmtree(self.a)
        self.w.scan_once()
        m = self.ask("/api/hoods")["moved"]
        self.assertEqual((m["ask"], m["apart"], m["joined"]), (None, [], []))

    def test_an_untouched_pleasantview_says_nothing(self):
        for d in ("N011", "N012"):
            shutil.rmtree(os.path.join(self.a, "Neighborhoods", d))
            self.store.delete_hood_data(f"{self.old}~{d}")
        self.save(self.a, "N001", [0x1001], time.time() - 9000)
        self.w.scan_once()
        self.move()
        new = self.found(self.b)
        self.assertEqual(self.paths(), {self.old: self.a, new: self.b})

    def test_a_wrong_request_changes_nothing(self):
        new = self.played_since()
        for body in ({"action": "yes", "old": self.old, "new": 999}, {"action": "undo", "id": 5}, {"action": "yes", "old": [1], "new": new}, {"action": "x"}):
            self.assertIn(self.ask("/api/movedsaves", body)["status"], (400, 409))
        self.assertEqual(self.paths(), {self.old: self.a, new: self.b})


if __name__ == "__main__":
    unittest.main()
