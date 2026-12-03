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
