"""Stage 10: what the tracker keeps on the disk, its weekly clear-out, and going back to the version before."""
import hashlib
import io
import json
import os
import random
import re
import shutil
import sqlite3
import tempfile
import time
import unittest
from unittest import mock

import helpers  # noqa: F401 (puts the app folder on the import path)
import db
import oldcopies
import server
import updater
import upkeep
from helpers import TempCase

DAY = 86400


def write(path, data=b"x" * 10):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


class Sizes(TempCase):
    def test_every_part_is_counted_once(self):
        for rel in ("Neighborhood Backups/a/b.zip", "pictures/ab/x.jpg", "studio/scenes/1.json", "studio/models/m.onnx", "studio/removed/lot_1.json",
                    "studio/games/g/made/manifest.json", "studio/games/g/made/undone/2026-12-01 10.00.00.abc/s2t.package", "face3d_index.json",
                    "Custom Content Changes/1/x.package", "Game Mods/downloads/x.zip", "Game Mod Backups/x/y.dll", "something new.txt", "tracker.log.1"):
            write(os.path.join(self.data, *rel.split("/")))
        app = os.path.join(self.tmp, "app")
        write(os.path.join(app, "server.py")); write(os.path.join(self.tmp, "app.previous", "server.py")); write(os.path.join(self.tmp, "runtime", "p.exe"))
        got = upkeep.sizes(self.data, app)
        self.assertEqual({k: v for k, v in got.items() if v and k != "db"},
                         {"backups": 10, "pictures": 10, "studio": 20, "models": 10, "removed": 10, "undone": 10, "working": 10, "aside": 10, "mods": 20,
                          "other": 10, "logs": 10, "previous": 10, "program": 20})
        self.assertEqual(sum(v for k, v in got.items() if k not in ("previous", "program")), upkeep.size_of(self.data))

    def test_the_page_gets_them(self):
        write(os.path.join(self.data, "pictures", "ab", "x.jpg"))
        h = object.__new__(server.Handler)
        h.server = mock.Mock(app=mock.Mock(space_cache=(0, None)), store=self.store)
        with mock.patch.object(server.Handler, "app", h.server.app, create=True), mock.patch.object(server.Handler, "store", self.store, create=True), \
                mock.patch.object(server.Handler, "watcher", mock.Mock(data_dir=self.data), create=True), \
                mock.patch.object(server.Handler, "_known_backup_dirs", lambda s: set()):
            got = h._space()
        self.assertEqual(got["pictures"], 10)
        self.assertEqual((got["backups"], got["orphans"]), (0, 0))
        self.assertIn("free", got)


class Weekly(TempCase):
    def setUp(self):
        super().setUp()
        self.gone = []

    def run_it(self, now):
        def recycle(p):
            for folder, _, files in os.walk(p):
                self.gone += [os.path.relpath(os.path.join(folder, f), p).replace("\\", "/") for f in files]
            shutil.rmtree(p)
        return self.weeks(now, recycle)

    def weeks(self, now, *recycle):
        """The clear-out as it runs over time: every ten days from the last one, then at `now`."""
        at = getattr(self, "last", now)
        while now - at > 10 * DAY:
            at += 10 * DAY
            upkeep.weekly(self.store, self.data, at, *recycle)
        self.last = now
        return upkeep.weekly(self.store, self.data, now, *recycle)

    def test_a_wrong_clock_doesnt_make_things_old(self):
        """822: a PC clock a year ahead for a day, or set back again, isn't a month gone by."""
        rel = "studio/removed/lot_0123456789abcdef.json"
        write(os.path.join(self.data, *rel.split("/")))
        now = time.time()
        for day in (0, 365, 366, 1, 8, 15):
            upkeep.weekly(self.store, self.data, now + day * DAY, lambda p: self.gone.append(p) or shutil.rmtree(p))
            self.assertEqual(self.gone, [], day)
        self.run_it(now + 15 * DAY)
        self.run_it(now + 31 * DAY)
        self.assertEqual(len(self.gone), 1, "a month in all")

    def test_deleted_put_back_and_deleted_again_starts_afresh(self):
        """823"""
        from studio.studio_server import Scenes
        sid = "0123456789abcdef"
        write(os.path.join(self.data, "studio", "removed", sid + ".json"))
        now = time.time()
        self.run_it(now)
        self.run_it(now + 25 * DAY)
        sc = Scenes(self.data)
        sc.restore(sid)
        sc.delete(sid)
        self.run_it(now + 32 * DAY)
        self.assertEqual(self.gone, [])
        self.run_it(now + 63 * DAY)
        self.assertEqual(self.gone, [f"studio/removed/{sid}.json"])

    def test_deleted_and_undone_things_go_after_a_month(self):
        old = ["studio/removed/0123456789abcdef.json", "studio/removed/lot_0123456789abcdef.json", "studio/removed/draft_0123456789abcdef.json",
               "studio/removed/edits/0123456789abcdef/project.json", "studio/games/g/made/undone/2026-01-01 10.00.00.abc/s2t.package"]
        stay = ["studio/scenes/0123456789abcdef.json", "studio/games/g/made/manifest.json"]
        for rel in old + stay:
            write(os.path.join(self.data, *rel.split("/")))
            os.utime(os.path.join(self.data, *rel.split("/")), (1, 1))   # (a file's own date says when it was saved, not deleted)
        now = time.time()
        self.run_it(now)
        self.run_it(now + 29 * DAY)
        self.assertEqual(self.gone, [], "not before they've been seen for a month")
        late = "studio/removed/fedcba9876543210.json"
        write(os.path.join(self.data, *late.split("/")))
        self.run_it(now + 29.5 * DAY)
        self.assertEqual(self.run_it(now + 31 * DAY), {"deleted": 4, "undone": 1, "pictures": 0})
        self.assertEqual(sorted(self.gone), sorted(old))
        for rel in [late] + stay:
            self.assertTrue(os.path.exists(os.path.join(self.data, *rel.split("/"))), rel)
        self.assertFalse(os.path.exists(os.path.join(self.data, upkeep.CLEARING)))

    def test_a_picture_any_copy_names_stays(self):
        used, daily, loose = (self.store.pics.put(b"\xff\xd8" + n) for n in (b"1", b"2", b"3"))
        with self.store.conn as c:
            c.execute("INSERT INTO pictures (hood, name, img_ref) VALUES ('h','a',?)", (daily,))
        os.makedirs(os.path.join(self.data, "backups"))
        copy = sqlite3.connect(os.path.join(self.data, "backups", "tracker-2026-12-01.db"))
        self.store.conn.backup(copy)
        copy.close()
        with self.store.conn as c:
            c.execute("UPDATE pictures SET img_ref=NULL, thumb_ref=?", (used,))
        self.assertEqual(upkeep.loose_pictures(self.store, self.data), [loose])
        now = time.time()
        self.run_it(now)
        self.run_it(now + 40 * DAY)
        self.assertEqual(self.gone, [], "stored since the tracker started: it may be about to be named")
        self.store.pics._put.clear()
        self.run_it(now + 41 * DAY)
        self.assertEqual(self.gone, [f"pictures/{loose[:2]}/{loose}"])
        self.assertTrue(self.store.pics.get(used) and self.store.pics.get(daily))

    def test_a_copy_that_cant_be_read_keeps_every_picture(self):
        name = self.store.pics.put(b"\xff\xd8loose")
        self.store.pics._put.clear()
        now = time.time()
        self.run_it(now)
        write(os.path.join(self.data, "backups", "tracker-2026-12-01.db"), b"not a database" * 200)
        self.assertIsNone(upkeep.loose_pictures(self.store, self.data))
        self.run_it(now + 40 * DAY)
        self.assertEqual(self.gone, [])
        os.remove(os.path.join(self.data, "backups", "tracker-2026-12-01.db"))
        write(os.path.join(self.data, "tracker-damaged-2026-12-01-101010.db"), b"not a database" * 200)   # (only kept for a look)
        self.run_it(now + 41 * DAY)
        self.assertEqual(self.gone, [f"pictures/{name[:2]}/{name}"])

    def test_what_the_bin_refuses_goes_back_and_isnt_counted(self):
        """(802) It was counted as cleared, though Undo and Put it back could no longer find it."""
        rels = ["studio/removed/lot_1.json", "studio/removed/edits/0123456789abcdef/project.json",
                "studio/games/g/made/undone/2026-01-01 10.00.00.abc/s2t.package"]
        for rel in rels:
            write(os.path.join(self.data, *rel.split("/")))

        def refuse(p):
            raise ValueError("Windows couldn't move it")

        def all_there():
            return all(os.path.isfile(os.path.join(self.data, *r.split("/"))) for r in rels) and not os.path.exists(os.path.join(self.data, upkeep.CLEARING))
        self.assertEqual(upkeep.clear(self.data, upkeep.removed(self.data) + upkeep.undone(self.data), refuse), (0, 3))
        self.assertTrue(all_there())
        now = time.time()
        self.weeks(now, refuse)
        self.assertEqual(self.weeks(now + 31 * DAY, refuse), {"deleted": 0, "undone": 0, "pictures": 0})
        self.assertTrue(all_there())
        self.assertEqual(self.run_it(now + 32 * DAY), {"deleted": 2, "undone": 1, "pictures": 0}, "tried again the next week")
        self.assertEqual(sorted(self.gone), sorted(rels))

    def test_nothing_is_deleted_for_good_unasked(self):
        """(802) On a drive with no Recycle Bin, or one too small, Windows deletes for good instead."""
        import hoodversions
        lot = os.path.join(self.data, "studio", "removed", "lot_1.json")
        now = time.time()
        upkeep.weekly(self.store, self.data, now)
        write(lot)
        upkeep.weekly(self.store, self.data, now)
        for room in (0, 1):
            hoodversions.bin_room = lambda p, room=room: room
            self.last = now
            self.assertEqual(self.weeks(now + 40 * DAY), {"deleted": 0, "undone": 0, "pictures": 0})
            self.assertEqual(upkeep.clear(self.data, upkeep.removed(self.data)), (0, 1))
            self.assertTrue(os.path.isfile(lot), room)
        self.assertEqual(upkeep.clear(self.data, upkeep.removed(self.data), upkeep.delete), (1, 0), "the Clear button, once they've been told")
        self.assertFalse(os.path.exists(lot))

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_a_drive_with_no_recycle_bin(self):
        room = self._bin_room   # (the real one; it only reads)
        self.assertEqual(room(r"\\no-such-pc\share\tracker"), 0)
        with mock.patch("winreg.QueryValueEx", lambda k, n: (1 if n == "NukeOnDelete" else 0, 4)):
            self.assertEqual(room(self.data), 0, "switched off in the Bin's Properties")
        with mock.patch("winreg.QueryValueEx", lambda k, n: ({"MaxCapacity": 500}.get(n, 0), 4)):
            self.assertIn(room(self.data), (0, 500_000_000))   # (0 where the temporary folder is on a drive of another kind)

    def test_the_buttons_clear_at_once(self):
        httpd = self.start_server()
        write(os.path.join(self.data, "studio", "removed", "lot_0123456789abcdef.json"))
        write(os.path.join(self.data, "studio", "games", "g", "made", "undone", "2026", "a.package"))
        import http.client
        port = httpd.server_address[1]

        def req(body):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            c.request("POST", "/api/versions", body=json.dumps(body), headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json"})
            r = c.getresponse()
            got = json.loads(r.read())
            c.close()
            return r.status, got
        for what in ("removed", "undone"):
            self.assertEqual(req({"action": "tidy", "what": what}), (200, {"ok": True, "moved": 1, "failed": 0}))
            self.assertEqual(getattr(upkeep, what)(self.data), [])
        self.assertEqual(req({"action": "tidy", "what": "pictures"})[0], 400)
        import hoodversions
        lot = os.path.join(self.data, "studio", "removed", "lot_0123456789abcdef.json")
        write(lot)
        hoodversions.bin_room = lambda p: 0
        got = req({"action": "tidy", "what": "removed"})[1]
        self.assertEqual((got["moved"], got["failed"], os.path.exists(lot)), (0, 1, True), got)
        self.assertIn("so it was kept", got["error"])
        self.assertEqual(req({"action": "tidy", "what": "removed", "for_good": True}), (200, {"ok": True, "moved": 1, "failed": 0}))
        self.assertFalse(os.path.exists(lot))

    def test_for_good_only_where_the_bin_cant_take_them(self):
        """(903) "Delete for good" was taken at its word: the drive is looked at again, for every kind."""
        import hoodversions
        import savebackup
        from http.client import HTTPConnection
        port, asked = self.start_server().server_address[1], {"for_good": True}

        def tidy(what):
            c = HTTPConnection("127.0.0.1", port, timeout=10)
            c.request("POST", "/api/versions", body=json.dumps({"action": "tidy", "what": what, **asked}), headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json"})
            got = json.loads(c.getresponse().read())
            c.close()
            return got
        backups = os.path.join(self.data, savebackup.ROOT_NAME)
        lot = os.path.join(self.data, "studio", "removed", "lot_0123456789abcdef.json")
        undone = os.path.join(self.data, "studio", "games", "g", "made", "undone", "2026", "a.package")
        gone = os.path.join(backups, "N999", "2026-01-01 10.00.00.zip")
        kept = [os.path.join(backups, "N998", f"2026-01-0{d} 10.00.00 (kept).zip") for d in (1, 2)]
        for p in (lot, undone, gone, *kept):
            write(p)
        with mock.patch.object(savebackup, "is_kept", lambda n: "(kept)" in n):
            for what in ("removed", "undone", "kept", "orphans"):
                with self.subTest(what=what):
                    got = tidy(what)
                    self.assertEqual((got["ok"], got["moved"]), (False, 0), got)
                    self.assertIn("Nothing was deleted", got["error"])
            self.assertTrue(all(os.path.isfile(p) for p in (lot, undone, gone, *kept)))
            for room in (1, 0):   # (a Bin smaller than what's there, then none: 951, backups too, which go one by one)
                with self.subTest(room=room):
                    for p in (lot, undone, gone, *kept):
                        write(p, b"more than one")
                    hoodversions.bin_room = lambda p, room=room: room
                    self.assertEqual((tidy("removed")["moved"], tidy("undone")["moved"], tidy("kept")["moved"]), (1, 1, 1))
                    self.assertEqual([os.path.isfile(p) for p in kept], [False, True], "the newest kept one stays")
                    self.assertGreaterEqual(tidy("orphans")["moved"], 1)
                    self.assertFalse(os.path.exists(gone))
            # one bigger than the Bin and one it takes: only the big one is deleted, and without the player's word neither is
            small = os.path.join(backups, "N997", "2026-01-01 10.00.00.zip")
            write(gone, b"more than one")
            write(small, b"1")
            hoodversions.bin_room = lambda p: 5
            binned = []
            with mock.patch.object(hoodversions, "recycle", lambda p, warn=True: (binned.append(os.path.basename(p)), shutil.rmtree(p))):
                asked["for_good"] = False
                self.assertGreaterEqual(tidy("orphans")["failed"], 1)
                self.assertTrue(os.path.exists(gone))
                write(small, b"1")
                binned.clear()
                asked["for_good"] = True
                self.assertEqual(tidy("orphans")["failed"], 0)
            self.assertFalse(os.path.exists(gone))
            self.assertNotIn("N999", binned)
            self.assertIn("N997", binned)


class Stats(TempCase):
    def fill(self, seed):
        """A year of saves: some with a household's lot (a play), most without, the first few from old copies."""
        rnd, t = random.Random(seed), 1_700_000_000.0
        ages = {f"{g:08x}": ["Adult", 29] for g in range(6)}
        fams = [(1, ["00000000", "00000001"]), (2, ["00000002", "00000003"]), (3, ["00000004", "00000005"])]
        with self.store.conn as c:
            c.execute("INSERT INTO hoods (id, name, stamp) VALUES (?,?,?)", (self.home, "Test", t))
            for f, members in fams:
                c.execute("INSERT INTO families (hood, fam_id, name, lot, members, household, present) VALUES (?,?,?,?,?,1,1)", (self.home, f, f"F{f}", f, json.dumps(members)))
            for n in range(300):
                t += rnd.choice((40, 600, 9000, 90000))
                if rnd.random() < 0.3:
                    f, members = rnd.choice(fams)
                    for g in members:
                        ages[g] = ["Adult", ages[g][1] - rnd.choice((0, 1, 2))]
                    c.execute("INSERT OR REPLACE INTO plays (hood, fam_id, stamp) VALUES (?,?,?)", (self.home, f, t))
                    if rnd.random() < 0.5:
                        c.execute("INSERT OR IGNORE INTO game_runs (start, seen) VALUES (?,?)", (t - 300, t + 700))
                c.execute("INSERT INTO stats VALUES (?,?,?)", (self.home, t, json.dumps({"pop": {"Adult": 6}, "ages": ages, "ages_from": db.AGES_FROM,
                                                                                          "elder_bars": {"00000009": 12}})))
        return t

    def told(self):
        self.store._ages.clear()
        sims = [{"guid": f"{g:08x}", "dead": False, "gone": False} for g in range(6)]
        return json.dumps([self.store.rotation(self.home, sims, {}), self.store.stats(self.home), self.store.grew_before(self.home)], sort_keys=True, default=str)

    def test_rotation_and_the_charts_say_the_same(self):
        for seed in range(6):
            with self.subTest(seed=seed):
                with self.store.conn as c:
                    for table in ("stats", "plays", "game_runs", "families", "hoods", "settings"):
                        c.execute(f"DELETE FROM {table}")
                end = self.fill(seed)
                before = self.told()
                self.assertIn('"days": ', before)
                self.assertGreater(upkeep.thin_stats(self.store, end + 90 * DAY), 60)
                self.assertEqual(self.told(), before)
                self.assertEqual(upkeep.thin_stats(self.store, end + 90 * DAY), 0, "nothing left to do")

    def test_recent_rows_and_community_time_are_left_whole(self):
        end = self.fill(1)
        self.assertEqual(upkeep.thin_stats(self.store, self.store.tracking_start(self.home) + 30 * DAY), 0)
        with self.store.conn as c:
            c.execute("UPDATE stats SET data=? WHERE hood=? AND stamp=(SELECT MAX(stamp) FROM stats)",
                      (json.dumps({"ages": {}, "ages_from": db.AGES_FROM, "away": ["00000001"]}), self.home))
        self.assertEqual(upkeep.thin_stats(self.store, end + 90 * DAY), 0)


class GoBack(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="s2t-back-")
        self.addCleanup(shutil.rmtree, self.root, True)
        self.data = os.path.join(self.root, "data")
        os.makedirs(self.data)
        self.version("app", "8.63")
        self.version("app.previous", "8.62")
        self.up = updater.Updater("8.63", os.path.join(self.root, "app"), True, self.data)
        self.enterContext(mock.patch.object(updater.Updater, "_get", side_effect=OSError("offline")))

    def version(self, folder, number, schema=2, python="(3, 14)"):
        for name, text in (("server.py", f'VERSION = "{number}"\n'), ("index.html", "<html></html>"), ("db.py", f"SCHEMA_VERSION = {schema}   # x\n"),
                           ("updater.py", f"OLDEST_PYTHON = {python}\n")):
            write(os.path.join(self.root, folder, name), text.encode())

    def now(self, folder="app"):
        with open(os.path.join(self.root, folder, "server.py"), encoding="utf-8") as f:
            return re.search(r'"(.*)"', f.read()).group(1)

    def test_the_two_change_places_and_back(self):
        write(os.path.join(self.root, "app", "careers.json"), b"{}")
        self.assertEqual(self.up.previous(), "8.62")
        self.assertEqual(self.up.go_back(), (True, "Changed to version 8.62."))
        self.assertEqual((self.now(), self.now("app.previous")), ("8.62", "8.63"))
        self.assertTrue(os.path.isfile(os.path.join(self.root, "app", "careers.json")))
        with open(os.path.join(self.data, updater.PENDING), encoding="utf-8") as f:   # the launcher starts it by itself, or puts this one back
            self.assertEqual(f.read(), "8.62")
        self.assertFalse(self.up.go_back()[0], "once: the tracker is closing")
        again = updater.Updater("8.62", os.path.join(self.root, "app"), True, self.data)
        self.assertEqual(again.previous(), "8.63")
        self.assertTrue(again.go_back()[0])
        self.assertEqual(self.now(), "8.63")

    def test_a_damaged_one_isnt_gone_back_to(self):
        """807: a kept copy with a file missing or cut short was put in place without a look."""
        part = os.path.join(self.root, "app.previous", "hoods.py")
        write(part, b"def f(:\n")   # (kept by a version before 8.68: no list, so its program files have to read)
        with self.assertLogs("tracker", "WARNING"):
            ok, why = self.up.go_back()
        self.assertEqual((ok, self.now()), (False, "8.63"))
        self.assertIn("damaged, so nothing was changed", why)
        write(part, b"x = 1\n")
        self.assertTrue(self.up.go_back()[0])
        again = updater.Updater("8.62", os.path.join(self.root, "app"), True, self.data)
        page = os.path.join(self.root, "app.previous", "index.html")
        write(page, b"<ht")   # (now there's a list of what 8.63 held)
        with self.assertLogs("tracker", "WARNING"):
            self.assertFalse(again.go_back()[0])
        write(page, b"<html></html>")
        write(os.path.join(self.root, "app.previous", "careers.json"), b"{}")   # (made on this PC: not looked at)
        self.assertTrue(again.go_back()[0])

    def test_one_kept_without_a_list_is_compared_with_the_release(self):
        """971: 8.67 wrote no list, so going back to it from 8.68 looked at its programs only."""
        prev, rel = os.path.join(self.root, "app.previous"), "https://github.com/%s/releases/download/v8.62/Sims.2.Tracker.files.json" % updater.REPO
        lst = json.dumps({"format": 1, "version": "8.62", "files": [{"path": "Sims 2 Tracker.exe", "sha256": "0" * 64}]
                          + [{"path": "app/" + n, "sha256": s} for n, s in updater._sums(prev).items()]}).encode()
        page = {"assets": [{"name": "Sims.2.Tracker.files.json", "browser_download_url": rel, "digest": "sha256:" + hashlib.sha256(lst).hexdigest()}]}
        asked, whole = [], lst

        def get(url, **kw):
            asked.append(url)
            r = io.BytesIO(json.dumps(page).encode() if url.endswith("/tags/v8.62") else lst)
            r.geturl = lambda: url
            return r
        with mock.patch.object(self.up, "_get", get):
            write(os.path.join(prev, "index.html"), b"<html>other")
            with self.assertLogs("tracker", "WARNING") as said:
                self.assertFalse(self.up.go_back()[0])
            self.assertIn("index.html", said.output[0])
            write(os.path.join(prev, "index.html"), b"<html></html>")
            self.assertTrue(self.up.kept_whole("8.62"))
            page["assets"][0]["digest"] = "sha256:" + "0" * 64   # (not the list GitHub says it is: looked through here instead)
            self.assertIsNone(self.up._published("8.62"))
            self.assertTrue(self.up.go_back()[0])
            for spoil in (lambda d: d.update(version="8.61"),   # (1018: another version's list, and one without the main program)
                          lambda d: d.update(files=[f for f in d["files"] if f["path"] != "app/server.py"])):
                other = json.loads(whole)
                spoil(other)
                lst = json.dumps(other).encode()
                page["assets"][0]["digest"] = "sha256:" + hashlib.sha256(lst).hexdigest()
                self.assertIsNone(self.up._published("8.62"))
            lst = whole
            page["assets"][0]["digest"] = "sha256:" + hashlib.sha256(lst).hexdigest()
            self.assertIn("server.py", self.up._published("8.62"))
        self.assertEqual(asked[:2], ["https://api.github.com/repos/%s/releases/tags/v8.62" % updater.REPO, rel])

    def test_one_with_nothing_to_compare_it_with_is_looked_through(self):
        """971: offline. A file its page or programs ask for, a list or a page cut short, an empty file."""
        prev = os.path.join(self.root, "app.previous")
        write(os.path.join(self.root, "app", "hoods.py"), b"")
        whole = {"index.html": b"<html><!-- include page/a.js --></html>", "page/a.js": b"let a;", "server.py": b'import json, hoods\nimport hoods\nVERSION = "8.62"\n',
                 "hoods.py": b"x = 1\n", "studio/list.json": b"[1]", "studio/m.onnx": b"m"}
        for n, raw in whole.items():
            write(os.path.join(prev, *n.split("/")), raw)
        self.assertTrue(self.up.kept_whole("8.62"))
        for n, raw in (("index.html", b"<html>"), ("page/a.js", None), ("page/a.js", b" "), ("hoods.py", None), ("studio/list.json", b"[1"), ("studio/m.onnx", b"")):
            path = os.path.join(prev, *n.split("/"))
            os.remove(path) if raw is None else write(path, raw)
            with self.assertLogs("tracker", "WARNING") as said:
                self.assertFalse(self.up.kept_whole("8.62"), n)
            self.assertIn(n, said.output[0])
            write(path, whole[n])

    def test_only_one_that_can_be_used_is_offered(self):
        self.version("app.previous", "8.62", schema=1)
        self.assertIsNone(self.up.previous(), "it can't read the data as it's kept now")
        self.version("app.previous", "8.62", python="(9, 1)")
        self.assertIsNone(self.up.previous())
        self.version("app.previous", "8.63")
        self.assertIsNone(self.up.previous(), "the same version")
        self.version("app.previous", "8.62")
        os.remove(os.path.join(self.root, "app.previous", "index.html"))
        self.assertIsNone(self.up.previous(), "not a whole one")
        self.assertFalse(self.up.go_back()[0])
        self.assertIsNone(updater.Updater("8.63", os.path.join(self.root, "app"), False, self.data).previous())

    def test_a_rename_windows_refuses_leaves_everything_as_it_was(self):
        real = os.rename
        for refused in range(3):
            calls = []

            def rename(a, b):
                calls.append(a)
                if len(calls) == refused + 1:
                    raise PermissionError(13, "in use")
                return real(a, b)
            with mock.patch.object(updater.os, "rename", rename), self.assertLogs("tracker", "ERROR"):
                ok, why = self.up.go_back()
            self.assertFalse(ok)
            self.assertIn("nothing was changed", why)
            self.assertEqual((self.now(), self.now("app.previous")), ("8.63", "8.62"), refused)
            self.assertFalse(os.path.exists(os.path.join(self.data, updater.PENDING)))
            self.assertFalse(self.up.state["busy"])


class GoBackAsked(TempCase):
    def test_the_page_can_ask_and_isnt_reminded(self):
        import http.client
        httpd = self.start_server()
        port = httpd.server_address[1]

        def req(method, body=None):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            c.request(method, "/api/update", body=body and json.dumps(body), headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json"})
            r = c.getresponse()
            got = json.loads(r.read())
            c.close()
            return got
        quits = []

        def copies():
            d = os.path.join(self.data, "backups")
            return os.listdir(d) if os.path.isdir(d) else []
        with mock.patch.object(server.UPDATER, "previous", lambda: "8.10"), mock.patch.object(server, "request_quit", lambda *a, **k: quits.append(1)):
            self.assertEqual((req("GET")["previous"], req("GET")["left"]), ("8.10", None))
            with mock.patch.object(server.UPDATER, "go_back", lambda: (False, "Couldn't change versions")):
                self.assertFalse(req("POST", {"action": "back"})["ok"])
            self.assertEqual((quits, req("GET")["left"]), ([], None))
            with mock.patch.object(server, "busy_with", lambda w, *a: "a backup"):
                got = req("POST", {"action": "back"})
                self.assertEqual((got["waiting"], got["message"]), (True, "Wait for a backup to finish, then change versions."))
            went = []   # (807) the notes are copied before anything changes, and nothing changes if they can't be
            with mock.patch.object(server.UPDATER, "go_back", lambda: went.append(len(copies())) or (True, "Changed to version 8.10.")):
                with mock.patch.object(self.store, "backup", lambda *a, **k: None):
                    got = req("POST", {"action": "back"})
                    self.assertEqual((got["ok"], went, quits), (False, [], []))
                    self.assertIn("Couldn't copy your data first", got["message"])
                for n in copies():   # (an earlier press's copy; two in one second share a name)
                    os.remove(os.path.join(self.data, "backups", n))
                self.assertTrue(req("POST", {"action": "back"})["ok"])
            self.assertEqual(went, [1])
            self.assertEqual((quits, req("GET")["left"]), ([1], server.VERSION))


class StopLooking(TempCase):
    """148: looking for old copies on a whole drive had no Stop."""

    def test_the_walk_stops_and_says_how_far(self):
        for n in range(5):
            write(os.path.join(self.tmp, "old", str(n), "N001_Neighborhood.package"))
        told = []
        with mock.patch.object(oldcopies.time, "monotonic", mock.Mock(side_effect=range(100))):
            got = oldcopies.find_copies(os.path.join(self.tmp, "old"), "N001", looked=lambda n, k: told.append((n, k)))
        self.assertEqual((len(got), told[0], told[-1]), (5, (1, 0), (6, 4)))
        with self.assertRaises(oldcopies.Stopped):
            oldcopies.find_copies(os.path.join(self.tmp, "old"), "N001", stop=lambda: len(told) > 0)

    def test_stop_while_comparing(self):
        """826: Stop was ignored in the last part, while the copies are compared."""
        self.store.ingest({"id": self.home, "stamp": time.time(), "name": "Test", "families": [], "sims": [], "rels": []})
        was, calls = self.store.history(self.home), []

        def going():
            calls.append(1)
            if len(calls) == 2:
                raise oldcopies.Stopped
        snap = {"name": "Test", "families": [], "sims": [], "rels": []}
        with self.assertRaises(oldcopies.Stopped):
            self.store.add_copies(self.home, [(100, "a", snap), (200, "b", snap)], snap, None, going)
        self.assertEqual((self.store.history(self.home), self.store.hood_prefs(self.home).get("old_copies")), (was, None))

    def test_stop_from_the_page_changes_nothing(self):
        import http.client
        import threading
        httpd = self.start_server()
        port = httpd.server_address[1]
        self.store.ingest({"id": self.home, "stamp": time.time(), "name": "Test", "families": [], "sims": [], "rels": []})

        def req(action):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
            c.request("POST", "/api/oldcopies", body=json.dumps({"hood": self.home, "action": action}), headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json"})
            r = c.getresponse()
            got = json.loads(r.read())
            c.close()
            return got
        started = threading.Event()

        def walk(root, code, stop, looked):
            started.set()
            end = time.monotonic() + 10
            while not stop():
                self.assertLess(time.monotonic(), end)
                time.sleep(0.01)
            raise oldcopies.Stopped
        self.assertFalse(req("status")["running"])
        with mock.patch.object(server, "pick_folder", lambda t: self.tmp), mock.patch.object(oldcopies, "find_copies", walk):
            got = []
            t = threading.Thread(target=lambda: got.append(req("folder")))
            t.start()
            started.wait(10)
            self.assertTrue(req("status")["running"])
            self.assertTrue(req("stop")["stopping"])
            t.join(10)
        self.assertEqual(got, [{"stopped": True}])
        self.assertFalse(req("status")["running"])
        self.assertFalse(req("stop")["stopping"])


if __name__ == "__main__":
    unittest.main()
