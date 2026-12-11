"""v6.45: history from before the tracker: life stories from the save's memories, old copies of a
neighborhood read as dated snapshots, and album pictures on the timeline."""
import http.client
import json
import os
import time
import unittest
import zipfile

from helpers import TempCase

import db
import oldcopies
import server


def sim(guid, first, age="Adult", **k):
    return {"guid": guid, "first": first, "last": "Fam", "age": age, "dead": False, "gone": False, "playable": True,
            "gender": "Female", "career": "", "job": "", "level": "", "funds": 100, "household": "Fam", "family_id": 1,
            "skills": {}, "personality": {}, "asp_points": 0, "turn_ons": [], "turn_offs": [], "hobbies": {},
            "aspiration": "", "zodiac": "", "ltw": "", "tree": {"parents": [], "spouses": [], "siblings": [], "children": []}, **k}


def hood(sims, funds=100, stamp=None, past=None):
    d = {"stamp": stamp or time.time(), "name": "Test Valley", "rels": [],
         "families": [{"id": 1, "name": "Fam", "lot": 10, "funds": funds, "household": True, "members": [s["guid"] for s in sims],
                       "lot_saved": None, "area": ""}], "sims": sims}
    if past is not None:
        d["past"] = past
    return d


class LifeStoryTests(TempCase):
    def test_told_once_in_order_and_kept_out_of_whats_new(self):
        mum, kid = sim("0000a001", "Ann", dead=True), sim("0000a002", "Bo", tree={"parents": ["0000a001"], "spouses": [], "siblings": [], "children": []})
        past = {"0000a001": [["Love - Very First Kiss", ""], ["*Family - Birth", "0000a002"]]}
        self.store.ingest({"id": self.home, **hood([mum, kid], past=past)})
        hist = self.store.history(self.home, "0000a001", past=True)
        self.assertEqual([h["old"] for h in hist], ["Died", "*Family - Birth", "Love - Very First Kiss"], "newest first, death last of all")
        self.assertEqual([h["old"] for h in self.store.history(self.home, "0000a002", past=True)], ["Born"])
        self.assertEqual(self.store.history(self.home, past=False), [], "What's New leaves the past out")
        self.store.ingest({"id": self.home, **hood([mum, kid], past=past)})   # read again: not told twice
        self.assertEqual(len(self.store.history(self.home, "0000a001", past=True)), 3)

    def test_a_sim_first_seen_later_gets_their_story_then(self):
        """H1: a Sim who moves in after the first reading, with memories, gets their life so far, stamped with the
        reading that first saw them. A baby born since has none, and nobody already told is told again."""
        ann = sim("0000a001", "Ann")
        t0 = time.time() - 100
        self.store.ingest({"id": self.home, **hood([ann], stamp=t0, past={"0000a001": [["Love - Very First Kiss", ""]]})})
        cal = sim("0000a003", "Cal", tree={"parents": ["0000a009"], "spouses": [], "siblings": [], "children": []})
        baby = sim("0000a004", "Dee", age="Baby", tree={"parents": ["0000a001"], "spouses": [], "siblings": [], "children": []})
        past = {"0000a001": [["Love - Very First Kiss", ""], ["Love - Engaged", "0000a003"]],
                "0000a003": [["Skill - Max Cooking", ""], ["Love - Engaged", "0000a001"]]}
        self.store.ingest({"id": self.home, **hood([ann, cal, baby], stamp=t0 + 50, past=past)})
        cal_rows = [h for h in self.store.history(self.home, "0000a003", past=True) if h["source"] == "past"]
        self.assertEqual([(h["old"], h["stamp"], h["source"]) for h in cal_rows],
                         [("Love - Engaged", t0 + 50, "past"), ("Skill - Max Cooking", t0 + 50, "past"), ("Born", t0 + 50, "past")])
        self.assertEqual([h["old"] for h in self.store.history(self.home, "0000a004", past=True) if h["source"] == "past"], [], "the baby")
        self.assertEqual([h["old"] for h in self.store.history(self.home, "0000a001", past=True) if h["source"] == "past"],
                         ["Love - Very First Kiss"], "Ann's engagement happened while the tracker watched")
        self.store.ingest({"id": self.home, **hood([ann, cal, baby], stamp=t0 + 90, past=past)})
        self.assertEqual(len([h for h in self.store.history(self.home, "0000a003", past=True) if h["source"] == "past"]), 3, "told once")

    def test_the_big_moments_for_the_timeline(self):
        """H3: births, deaths, marriages and moves only, each Sim's in the game's order."""
        mum = sim("0000a001", "Ann", dead=True)
        kid = sim("0000a002", "Bo", tree={"parents": ["0000a001"], "spouses": [], "siblings": [], "children": []})
        past = {"0000a001": [["Love - Very First Kiss", ""], ["*Family - Marriage - Success", "0000a009"], ["Reputation - Move In", ""]],
                "0000a002": [["Skill - Max Cooking", ""]]}
        self.store.ingest({"id": self.home, **hood([mum, kid], past=past)})
        got = [(r["subject"], r["old"]) for r in self.store.past_events(self.home)]
        self.assertEqual(got, [("0000a001", "*Family - Marriage - Success"), ("0000a001", "Reputation - Move In"),
                               ("0000a001", "Died"), ("0000a002", "Born")])

    def test_portraits_from_before_the_tracker(self):
        """H4: a Sim who was a teen when the tracker first saw them: their baby, toddler and child portraits are from
        before it; the teen one isn't, nor anything after."""
        t0 = time.time() - 100
        bo = sim("0000a002", "Bo", age="Teen")
        self.store.ingest({"id": self.home, **hood([bo], stamp=t0)})
        self.store.ingest({"id": self.home, **hood([dict(bo, age="Adult")], stamp=t0 + 50)})
        with self.store.lock, self.store.conn:
            self.store.conn.executemany("INSERT INTO face_stages (hood, guid, stage, img, seen) VALUES (?,?,?,?,?)",
                                        [(self.home, "0000a002", st, b"x", t0 + 50) for st in ("Baby", "Child", "Teen", "Adult")])
        self.assertEqual(self.store.hood(self.home)["stages_before"], {"0000a002": ["Baby", "Child"]})



class MemoryDayTests(TempCase):
    """H6-H10: game days of memories, grow-ups counted back, and what changed since a Maxis neighbourhood was new."""

    def test_the_day_a_memory_was_written(self):
        import sims2data
        day = sims2data.memory_day
        self.assertEqual(day([0, 1997, 6, 15, 0]), 1)
        self.assertEqual(day([4, 1997, 7, 1, 0]), 17, "the real calendar: 30 June, then 1 July")
        self.assertEqual(day([0, 1998, 6, 15]), 366)
        self.assertIsNone(day([0, 0, 0, 0, 0]), "the game's own ready-made memories")
        self.assertIsNone(day([0, 1997, 2, 30]), "a damaged date")
        self.assertIsNone(day([0, 1997]))

    def test_the_story_keeps_each_memorys_day_and_an_older_story_gets_them(self):
        past = {"0000a001": [["Love - Very First Kiss", "", 3], ["*Family - Marriage - Success", "0000a009", None]]}
        self.store.ingest({"id": self.home, **hood([sim("0000a001", "Ann")], past=past)})
        got = {h["old"]: h["day"] for h in self.store.history(self.home, "0000a001", past=True) if h["source"] == "past"}
        self.assertEqual(got, {"Love - Very First Kiss": 3, "*Family - Marriage - Success": None})
        # a story told by 7.24 (no days), then read by this one: the days are filled in once, matched in order
        other = self.home.replace("~", "~X")
        with self.store.lock, self.store.conn:
            self.store.conn.executemany("INSERT INTO changes (hood, subject, stamp, field, old, new, source) VALUES (?,?,?,?,?,?,?)",
                                        [(other, "0000a001", 0.0, "past", m, o, "past") for m, o in
                                         (("Born", ""), ("Skill - Max Cooking", ""), ("Love - Very First Kiss", ""), ("Skill - Max Cooking", ""))])
            self.store.conn.execute("INSERT INTO settings VALUES (?,?)", (f"hood:{other}:past_told", "1"))
        past = {"0000a001": [["Skill - Max Cooking", "", 2], ["Love - Very First Kiss", "", 4], ["Skill - Max Cooking", "", 9]]}
        self.store.ingest({"id": other, **hood([sim("0000a001", "Ann")], past=past)})
        rows = [(h["old"], h["day"]) for h in reversed(self.store.history(other, "0000a001", past=True)) if h["source"] == "past"]
        self.assertEqual(rows, [("Born", None), ("Skill - Max Cooking", 2), ("Love - Very First Kiss", 4), ("Skill - Max Cooking", 9)])
        self.assertTrue(self.store.setting(f"hood:{other}:past_dated"), "only once")

    def test_an_older_database_gets_the_day_column(self):
        import sqlite3
        path = os.path.join(self.tmp, "old.db")
        c = sqlite3.connect(path)
        c.execute("CREATE TABLE changes (id INTEGER PRIMARY KEY AUTOINCREMENT, hood TEXT, subject TEXT, stamp REAL, field TEXT, "
                  "old TEXT, new TEXT, source TEXT)")
        c.execute("INSERT INTO changes (hood, subject, stamp, field, old, new, source) VALUES ('h','s',1,'age','Child','Teen','save')")
        c.execute("PRAGMA user_version=1")
        c.commit()
        c.close()
        st = db.Store(path)
        self.assertIn("day", {r["name"] for r in st.conn.execute("PRAGMA table_info(changes)")})
        self.assertEqual(st.conn.execute("SELECT old, new, day FROM changes").fetchone()[:], ("Child", "Teen", None), "kept")
        st.conn.close()

    def test_grow_ups_counted_back(self):
        """H9: only as many grow-ups as the Sim's "grew up" memories show (a ready-made Sim began at their stage)."""
        sims = [sim("0000a001", "Ann", age="Teen", age_days_left=10), sim("0000a002", "Bo", age="Adult", age_days_left=20),
                sim("0000a003", "Cy", age="Elder", age_days_left=5), sim("0000a004", "Di", age="Teen", age_days_left=40),
                sim("0000a005", "Ed", age="Toddler", age_days_left=3), sim("0000a006", "Fay", age="Teen", age_days_left=3)]
        up = ["Grow Up - Good", "", 2]
        past = {"0000a001": [up, ["*Grow Up - Bad", "", None], up], "0000a002": [up], "0000a003": [up], "0000a004": [up], "0000a005": [up]}
        self.store.ingest({"id": self.home, **hood(sims, past=past)})
        self.assertEqual(self.store.hood(self.home)["grew_before"], {}, "not until the game's original copy has been looked for")
        self.store.set_setting(f"hood:{self.home}:template_read", "none")   # one the player made
        # the countdown starts at the stage's length less 1 (teen 14) and runs to -1: Ann's 10 left is 4 days in
        self.assertEqual(self.store.hood(self.home)["grew_before"],
                         {"0000a001": [["Teen", 4], ["Child", 12], ["Toddler", 16]], "0000a002": [["Adult", 8]], "0000a005": [["Toddler", 0]]})
        # a Maxis one: Ann's first grow-up and Bo's were already in the game's original copy
        tpl = {**hood(sims), "past": {"0000a001": [up], "0000a002": [up]}, "rels": None}
        now = self.store.hood(self.home)
        self.store.add_template_diff(self.home, tpl, {"sims": now["sims"], "families": now["families"], "rels": None})
        self.assertEqual(self.store.hood(self.home)["grew_before"], {"0000a001": [["Teen", 4], ["Child", 12]], "0000a005": [["Toddler", 0]]})
        # a first reading from before December 2026 held each stage's full length, not the countdown: nothing is guessed
        with self.store.lock, self.store.conn:
            row = self.store.conn.execute("SELECT stamp, data FROM stats WHERE hood=?", (self.home,)).fetchone()
            d = json.loads(row["data"])
            d.pop("ages_from")
            self.store.conn.execute("UPDATE stats SET data=? WHERE hood=? AND stamp=?", (json.dumps(d), self.home, row["stamp"]))
        self.assertEqual(self.store.hood(self.home)["grew_before"], {})

    def test_what_changed_since_the_neighbourhood_was_new(self):
        t0 = time.time() - 100
        ann, bo = sim("0000a001", "Ann"), sim("0000a002", "Bo")
        self.store.ingest({"id": self.home, **hood([ann], stamp=t0)})
        self.store.ingest({"id": self.home, **hood([ann, bo], stamp=t0 + 50)})   # Bo arrives while the tracker watches
        tpl = hood([dict(ann, dead=False)])
        tpl["sims"].append(sim("0000a003", "Cy", household="", playable=False))
        now = self.store.hood(self.home)
        kid = {"parents": ["0000a001"], "spouses": [], "siblings": [], "children": []}
        cal, townie = sim("0000a004", "Cal", tree=kid), sim("0000a005", "Tow", household="", tree=kid)
        pack = sim("0000a006", "Packie")          # a family an expansion pack adds: no dated memory, parents of its own
        moved = sim("0000a007", "Mo")             # moved in during play: a memory with a game day
        with self.store.lock, self.store.conn:
            self.store.conn.execute("INSERT INTO changes (hood, subject, stamp, field, old, new, source, day) VALUES (?,?,0,'past','Reputation - Move In','','past',4)",
                                    (self.home, "0000a007"))
        now = {"sims": [dict(ann, dead=True), bo, cal, townie, pack, moved], "families": now["families"], "rels": None}
        n = self.store.add_template_diff(self.home, {**tpl, "rels": None}, now)
        rows = {(r["subject"], r["field"]) for r in self.store.past_events(self.home) if r["source"] == "template"}
        self.assertEqual(rows, {("0000a001", "dead"), ("0000a004", "new")},
                         "not Bo (the tracker saw him), not a townie, nor a pack's family or a Sim who moved in (they look the same)")
        self.assertEqual(n, 2)
        self.assertFalse([h for h in self.store.history(self.home, past=True) if h["source"] == "template"], "only in the Timeline's section")
        self.assertTrue(self.store.setting(f"hood:{self.home}:template_read"))


class FlagMigrationTests(TempCase):
    def test_old_flags_move_under_their_neighborhood(self):
        """v6.48: flags kept as "past_told:<hood>" / "map_read:<hood>" move to "hood:<hood>:..." once."""
        self.store.set_setting(f"past_told:{self.home}", 123.0)
        self.store.set_setting(f"map_read:{self.home}", ["a.zip"])
        with self.store.lock, self.store.conn:   # as a database from before 6.48 would be (migrations run once: D7)
            self.store.conn.execute("PRAGMA user_version=0")
        store = db.Store(self.store.path)
        self.assertEqual(store.setting(f"hood:{self.home}:past_told"), 123.0)
        self.assertEqual(store.setting(f"hood:{self.home}:map_read"), ["a.zip"])
        self.assertIsNone(store.setting(f"past_told:{self.home}"))
        store.conn.close()


class DiffTests(unittest.TestCase):
    def test_what_changed_between_two_copies(self):
        a = hood([sim("0000a001", "Ann", career="Science", level=2), sim("0000a003", "Cy")], funds=500)
        b = hood([sim("0000a001", "Ann", career="Science", level=3), sim("0000a002", "Bo", age="Baby")], funds=900)
        got = {(s, f, str(y)) for s, f, x, y in db.diff_snapshots(a, b)}
        self.assertIn(("0000a001", "level", "3"), got)
        self.assertIn(("0000a002", "new", "Bo Fam"), got)
        self.assertIn(("0000a003", "gone", "Yes"), got)
        self.assertIn(("family:1", "funds", "900"), got)


class CopiesTests(TempCase):
    def setUp(self):
        super().setUp()
        self.store.ingest({"id": self.home, **hood([sim("0000a001", "Ann", career="Science", level=5), sim("0000a002", "Bo")], funds=2000)})

    def test_copies_fill_history_and_charts_and_come_out_again(self):
        t = time.time()
        snaps = [(t - 300 * 86400, "old.zip", hood([sim("0000a001", "Ann", career="Science", level=1)], funds=100)),
                 (t - 100 * 86400, "newer", hood([sim("0000a001", "Ann", career="Science", level=3), sim("0000a002", "Bo")], funds=900))]
        now = self.store.hood(self.home)
        added = self.store.add_copies(self.home, snaps, {"sims": now["sims"], "families": now["families"], "rels": now["rels"]})
        hist = [h for h in self.store.history(self.home) if h["source"] == "copy"]
        self.assertEqual(added, len(hist))
        levels = sorted((h["stamp"], h["new"]) for h in hist if h["field"] == "level")
        self.assertEqual([v for _, v in levels], ["3", "5"], "level 3 by the newer copy, level 5 just before the tracker")
        self.assertEqual(levels[0][0], snaps[1][0], "dated by the copy")
        self.assertLess(levels[1][0], self.store.tracking_start(self.home))
        self.assertEqual(len(self.store.stats(self.home)["rows"]), 3, "two earlier chart points")
        self.assertEqual(self.store.forget_copies(self.home), 2)
        self.assertEqual([h for h in self.store.history(self.home) if h["source"] == "copy"], [])
        self.assertEqual(len(self.store.stats(self.home)["rows"]), 1)

    def test_a_zip_entry_naming_a_drive_is_never_written(self):
        """v6.48: "C:evil.package" in a zip would land in another drive's folder; it's skipped, and the
        character files read from the work folder aren't remembered afterwards."""
        import sims2data
        zp = os.path.join(self.tmp, "old.zip")
        with zipfile.ZipFile(zp, "w") as z:
            z.writestr("Neighborhoods/N001/N001_Neighborhood.package", b"DBPF")
            z.writestr("Neighborhoods/N001/C:evil.package", b"DBPF")
        copy = oldcopies.find_copies(zp, "N001")[0]
        work = os.path.join(self.tmp, "work")
        try:
            oldcopies.read_copy(copy, work)
        except Exception:  # noqa: BLE001 - the fake neighborhood file can't be read; the point is what got written
            pass
        self.assertFalse(os.path.exists(os.path.join(os.getcwd(), "evil.package")))
        self.assertFalse(any(k.startswith(work) for k in sims2data.CHARACTERS._items))

    def test_only_the_files_read_need_room_and_each_read_has_its_own_folder(self):
        """Audit SR9: a neighbourhood at the top of a big zip was refused for room it didn't need, and every
        read shared one work folder."""
        import savebackup
        zp = os.path.join(self.tmp, "big.zip")
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("N001_Neighborhood.package", b"DBPF" + b"x" * 96)
            z.writestr("Characters/Sim1.package", b"DBPF" + b"y" * 46)
            z.writestr("a big video.avi", b"\0" * 5_000_000)
        asked, folders = [], []
        real_space, real_load = savebackup.check_space, oldcopies.sims2data.load_neighborhood
        savebackup.check_space = lambda folder, size, what: asked.append(size)
        oldcopies.sims2data.load_neighborhood = lambda folder: folders.append(folder) or {}
        work = os.path.join(self.tmp, "work")
        try:
            for _ in range(2):
                oldcopies.read_copy({"kind": "zip", "path": zp, "entry": "N001_Neighborhood.package"}, work)
        finally:
            savebackup.check_space, oldcopies.sims2data.load_neighborhood = real_space, real_load
        self.assertEqual(asked, [150, 150], "only the neighbourhood's own files")
        self.assertNotEqual(folders[0], folders[1])
        self.assertEqual(os.listdir(work), [], "each work folder is cleared after its read")

    def test_finds_folders_and_zips_inside_a_folder(self):
        root = os.path.join(self.tmp, "old")
        os.makedirs(os.path.join(root, "a", "N001"))
        with open(os.path.join(root, "a", "N001", "N001_Neighborhood.package"), "wb") as f:
            f.write(b"DBPF")
        with zipfile.ZipFile(os.path.join(root, "b.zip"), "w") as z:
            z.writestr("Neighborhoods/N001/N001_Neighborhood.package", b"DBPF")
            z.writestr("Neighborhoods/N002/N002_Neighborhood.package", b"DBPF")
        got = oldcopies.find_copies(root, "N001")
        self.assertEqual(sorted(c["kind"] for c in got), ["folder", "zip"])
        self.assertEqual(oldcopies.find_copies(root, "N003"), [])


class RouteTests(TempCase):
    def setUp(self):
        super().setUp()
        self.store.ingest({"id": self.home, **hood([sim("0000a001", "Ann")])})
        self.httpd = self.start_server()
        self.port = self.httpd.server_address[1]

    def req(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, body=None if body is None else json.dumps(body), headers={"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"})
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        return r.status, data

    def test_only_windows_own_picker_chooses_and_cancelling_is_fine(self):
        self.assertEqual(self.req("POST", "/api/oldcopies", {"hood": self.home, "action": "folder", "path": "C:\\\\"})[1], {"cancelled": True})
        self.assertEqual(self.opened, ["pick_folder"], "a typed path is ignored: only the picker chooses")
        self.opened.clear()
        self.assertEqual(self.req("POST", "/api/oldcopies", {"hood": self.home, "action": "zap"})[0], 400)
        self.assertEqual(self.req("POST", "/api/oldcopies", {"hood": "1~X999", "action": "status"})[0], 404)   # unknown: not found
        code, st = self.req("POST", "/api/oldcopies", {"hood": self.home, "action": "status"})
        self.assertEqual((code, st["copies"]), (200, []))

    def test_a_picked_folder_with_nothing_old_in_it(self):
        old, server.pick_folder = server.pick_folder, lambda *a, **k: self.tmp
        try:
            code, r = self.req("POST", "/api/oldcopies", {"hood": self.home, "action": "folder"})
        finally:
            server.pick_folder = old
        self.assertEqual((code, r["copies"]), (200, 0))
        self.assertIn("No copies", r["message"])

    def test_the_games_own_backups_are_offered_and_read_when_ticked(self):
        """H2: save folders the game backed up (hidden as copies) are listed newest first, dated by their name; the
        ticked ones are read, and copies read before are read again with them rather than dropped."""
        def folder(name, with_hood=True):
            root = os.path.join(self.tmp, name)
            nb = os.path.join(root, "Neighborhoods", self.CODE)
            os.makedirs(nb)
            if with_hood:
                open(os.path.join(nb, f"{self.CODE}_Neighborhood.package"), "wb").close()
            return root
        old, new = folder("TS2UC_backup_20240101_101010"), folder("TS2UC_backup_20240301_090000")
        folder("TS2UC_backup_20240401_090000", with_hood=False)
        mine = folder("My Sims 2 saves")
        ids = {r: self.store.add_instance(r, "auto")[0] for r in (old, new, mine)}
        self.store.add_instance(os.path.join(self.tmp, "TS2UC_backup_20240401_090000"), "auto")
        st = self.req("POST", "/api/oldcopies", {"hood": self.home, "action": "status"})[1]
        self.assertEqual([(b["id"], b["label"]) for b in st["backups"]],
                         [(ids[new], "TS2UC_backup_20240301_090000"), (ids[old], "TS2UC_backup_20240101_101010")])
        self.assertEqual(time.localtime(st["backups"][1]["date"])[:6], (2024, 1, 1, 10, 10, 10))
        level = {os.path.normcase(old): 1, os.path.normcase(new): 3}
        reads = []

        def read(copy, work):
            root = os.path.normcase(os.path.dirname(os.path.dirname(copy["path"])))
            reads.append(root)
            return {**hood([sim("0000a001", "Ann", career="Science", level=level[root])]), "name": "Test Valley"}
        real, oldcopies.read_copy = oldcopies.read_copy, read
        try:
            r = self.req("POST", "/api/oldcopies", {"hood": self.home, "action": "backups", "ids": [ids[old]]})[1]
            self.assertEqual(r["copies"], 1)
            r = self.req("POST", "/api/oldcopies", {"hood": self.home, "action": "backups", "ids": [ids[new], ids[mine]]})[1]
            self.assertEqual(r["copies"], 2, "the one read before is read again with it")
        finally:
            oldcopies.read_copy = real
        self.assertNotIn(os.path.normcase(mine), reads, "only the game's backups")
        st = self.req("POST", "/api/oldcopies", {"hood": self.home, "action": "status"})[1]
        self.assertEqual([c["label"] for c in st["copies"]], ["TS2UC_backup_20240101_101010", "TS2UC_backup_20240301_090000"])
        self.assertFalse(any("src" in c for c in st["copies"]), "where they are stays on this PC's side")
        levels = [h["new"] for h in self.store.history(self.home, "0000a001") if h["source"] == "copy" and h["field"] == "level"]
        self.assertIn("3", levels, "level 3 by the newer backup")
        for bad in ([], ["1"], [True], None):
            with self.subTest(ids=bad):
                self.assertEqual(self.req("POST", "/api/oldcopies", {"hood": self.home, "action": "backups", "ids": bad})[0], 400)

    def test_two_imports_at_once_dont_share_the_work_folder(self):
        """Audit SV6: a second import emptied the first one's work folder while it was reading."""
        self.httpd.app.old_copies_lock.acquire()
        try:
            code, r = self.req("POST", "/api/oldcopies", {"hood": self.home, "action": "folder"})
        finally:
            self.httpd.app.old_copies_lock.release()
        self.assertEqual((code, r["error"]), (409, "Old copies are already being read. Try again when that's finished."))
        self.assertEqual(self.opened, [], "refused before the picker opens")

    def test_pictures_on_the_timeline(self):
        jpg = os.path.join(self.tmp, "p.jpg")
        with open(jpg, "wb") as f:
            f.write(b"\xff\xd8\xff\xe0 not a real picture")
        self.store.add_pictures(self.home, {"snapshot_00000001_00000002.jpg": {"family": 1, "album": "", "lot": "", "caption": "Ann's party",
                                                                               "taken": time.time() - 3600, "path": jpg}})
        hist = self.req("GET", f"/api/hood/{self.home.replace('~', '%7E')}/history?pics=1")[1]["changes"]
        self.assertTrue(any(h["field"] == "picture" and h["new"] == "Ann's party" for h in hist))
        fam = self.req("GET", f"/api/hood/{self.home.replace('~', '%7E')}/history?subject=family:1&pics=1")[1]["changes"]
        self.assertTrue(any(h["field"] == "picture" for h in fam))
        self.assertFalse(any(h["field"] == "picture" for h in self.req("GET", f"/api/hood/{self.home.replace('~', '%7E')}/history")[1]["changes"]))


if __name__ == "__main__":
    unittest.main()
