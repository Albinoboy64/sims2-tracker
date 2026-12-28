"""The tracker's web server: only its own page may use it, and bad requests are refused."""
import http.client
import json
import os
import time
import unittest
import zipfile
from unittest import mock

from helpers import TempCase

import hoodversions
import server


class ServerTests(TempCase):
    def setUp(self):
        super().setUp()
        self.httpd = self.start_server()   # stopped when the test ends
        self.port = self.httpd.server_address[1]

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"127.0.0.1:{self.port}"}
        if body is not None:
            h["Content-Type"] = "application/json"
        h.update(headers or {})
        c.request(method, path, body=None if body is None else json.dumps(body), headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        try:
            return r.status, json.loads(data)
        except ValueError:
            return r.status, data

    def test_the_game_opened_meanwhile_is_said_plainly(self):
        """Review after 7.56: a custom content change stopped because the game was opened read "Windows couldn't do
        it" (InterruptedError is a kind of OSError)."""
        import server
        e = InterruptedError("Couldn't move the files: The Sims 2 was opened. Nothing was moved. Try again once the game is closed.")
        self.assertEqual(server.friendly(e, "put this mod back"), str(e))
        self.assertIn("Windows", server.friendly(PermissionError(13, "denied"), "put this mod back"))

    def test_old_last_visits_arent_kept(self):
        """Review after 7.56: kept last visits were never tidied; a day old, they go (Today shows 12 hours)."""
        import server
        import time as t
        self.store.set_setting("last_visits", {"a": {"until": t.time() - 3 * 86400}, "b": {"until": t.time() - 60}, "c": "junk"})
        self.assertEqual(sorted(server.App(self.store, None).last_visit), ["b"])

    def test_a_live_link_that_didnt_start_is_noticed(self):
        """7.60: the game ran after the Live link was added, but the Live link never wrote its "game_started" line
        (an older TS2 Extender, or one that doesn't load): the page says so."""
        import server
        import bridge
        import time as t
        user = os.path.join(self.tmp, "Docs")
        os.makedirs(os.path.join(user, "Lua"))
        bridge.install(user)
        added = os.path.getmtime(bridge.script_path(user))
        os.utime(bridge.script_path(user), (added - 3600, added - 3600))
        app = server.App(self.store, None)
        h = server.Handler.__new__(server.Handler)
        h.server = type("S", (), {"app": app})()
        self.assertIsNone(h._bridge_silent(user, None), "the game hasn't run since")
        start = t.time() - 1800
        self.store.game_seen(start)
        self.assertEqual(h._bridge_silent(user, None), round(start))
        os.makedirs(os.path.join(user, "TS2Tracker"), exist_ok=True)
        with open(os.path.join(user, "TS2Tracker", "session.jsonl"), "w") as f:
            f.write(json.dumps({"t": start + 20, "up": 0, "event": "game_started"}) + "\n")
        self.assertIsNone(h._bridge_silent(user, None), "it started that time")

    def test_the_family_story_book(self):
        """(Phase 7) The story book: the page sends the words and picture references; the PDF comes back, made only
        from this neighbourhood's own pictures. A path, a file name of its own or a picture of another
        neighbourhood is never read."""
        import http.client
        from test_storybook_pdf import jpeg, sheets, words
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "Test Valley", "families": [], "sims": [], "rels": []})
        pic = os.path.join(self.tmp, "p.jpg")
        with open(pic, "wb") as f:
            f.write(jpeg(64, 48))
        self.store.add_pictures(self.home, {"snapshot_00000001_00000002.jpg": {"family": 1, "album": "", "lot": "", "caption": "Ann's party",
                                                                               "taken": 1, "path": pic}})
        url = f"/api/hood/{self.home.replace('~', '%7E')}/storybook.pdf"

        def post(body, where=url):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
            c.request("POST", where, body=json.dumps(body), headers={"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"})
            r = c.getresponse()
            got = (r.status, r.getheader("Content-Type"), r.getheader("X-Left-Out"), r.read())
            c.close()
            return got

        book = {"title": "The Smiths", "subtitle": "Test Valley", "pages": [
            {"heading": "Ann Smith", "paragraphs": ["Adult"], "row": [{"face": "0000a001", "stage": "Adult", "caption": "Adult"}],
             "lists": [{"heading": "Milestones", "items": [["1 Dec 2026", "Grew up into an adult"]]}],
             "pictures": [{"studio": "0123456789abcdef", "guid": "0000a001", "caption": "In Studio"}]},
            {"heading": "The album", "pictures": [{"album": "snapshot_00000001_00000002.jpg", "caption": "Ann's party"},
                                                  {"album": "snapshot_00000009_00000009.jpg", "caption": "Gone"}]}]}
        code, kind, left, pdf = post(book)
        self.assertEqual((code, kind, left), (200, "application/pdf", "3"), "no portrait, no Studio and one album picture gone")
        said = [w for s in sheets(pdf) for w in words(s)]
        for t in ("The Smiths", "Ann Smith", "1 Dec 2026", "Grew up into an adult", "Ann's party"):
            self.assertIn(t, said)
        self.assertEqual(pdf.count(b"/Subtype /Image"), 1, "only the album picture")
        for bad in ({"pages": [{"pictures": [{"path": pic}]}]},
                    {"pages": [{"pictures": [{"album": "..\\..\\p.jpg"}]}]},
                    {"pages": [{"row": [{"face": "0000a001", "stage": "Ghost"}]}]},
                    {"pages": [{"pictures": [{"album": "snapshot_00000001_00000002.jpg"}] * 401}]},
                    {"pages": [{"lists": [{"items": [["a", "b", "c"]]}]}]},
                    {"title": 5}, {"pages": "x"}):
            self.assertEqual(post(bad)[0], 400, bad)
        self.assertEqual(post(book, "/api/hood/9~X999/storybook.pdf")[0], 404)

    def test_ping(self):
        code, body = self.req("GET", "/api/ping")
        self.assertEqual((code, body["app"]), (200, "sims2-tracker"))
        import server
        old, server.HOME = server.HOME, server.home_id(self.data)
        try:
            self.assertEqual(self.req("GET", "/api/ping")[1]["home"], server.home_id(self.data))   # whose tracker
        finally:
            server.HOME = old

    def test_the_pages_refresh_says_where_the_game_is(self):
        """6.74 to 7.34: the page read "playing" from this reply, which never had it, so a real window never knew
        you were on a lot: no "Playing now" and no live needs. (The page checks set it by hand, so they passed.)"""
        from helpers import sim
        fams = [{"id": 1, "name": "Contrary", "lot": 11, "funds": 100, "household": True, "members": ["00000abc"],
                 "lot_saved": None, "area": ""}]
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "T", "families": fams, "sims": [sim()], "rels": []})
        stamp = f"/api/hood/{self.home}/stamp"
        self.assertIsNone(self.req("GET", stamp)[1].get("playing"), "game closed")
        os.makedirs(os.path.join(self.game, "TS2Tracker"), exist_ok=True)
        with open(os.path.join(self.game, "TS2Tracker", "live.json"), "w", encoding="utf-8") as f:
            json.dump({"v": 1, "bridge": 7, "where": "lot", "ext": "1.0.0-LC", "t": time.time()}, f)
        self.httpd.app.watcher.game_running = True
        got = self.req("GET", stamp)[1]
        self.assertEqual((got["game"], got["playing"]["where"]), (True, "lot"))
        self.httpd.app.watcher.game_running = False
        self.assertIsNone(self.req("GET", stamp)[1].get("playing"))

    def test_quit_needs_this_runs_token(self):
        """v6.78: after an update an old launcher's quit hit the new tracker. Only the token from /api/ping (or
        /api/status, for the page) closes it: a wrong or missing one is ignored."""
        import server
        code, body = self.req("GET", "/api/ping")
        self.assertEqual((body["instance"], body["pid"]), (server.INSTANCE, __import__("os").getpid()))
        self.assertEqual(self.req("GET", "/api/status")[1]["instance"], server.INSTANCE)
        quits, real = [], server.request_quit
        server.request_quit = lambda app, must=False: quits.append(app)
        try:
            for bad in ({}, {"instance": "0123456789abcdef"}, {"instance": 5}):
                code, body = self.req("POST", "/api/quit", bad)
                self.assertEqual((code, body.get("ignored")), (409, True), bad)
            self.assertEqual(quits, [])
            self.assertEqual(self.req("POST", "/api/quit", {"instance": server.INSTANCE})[0], 200)
            for _ in range(100):   # the answer goes out just before the quit is passed on, so give it a moment
                if quits:
                    break
                __import__("time").sleep(0.02)
            self.assertEqual(len(quits), 1)
        finally:
            server.request_quit = real

    def test_the_update_mark_stays_until_the_page_is_served(self):
        import os
        import server
        import updater
        mark = os.path.join(self.data, updater.PENDING)
        with open(mark, "w") as f:
            f.write("9.9")
        old_dir, server.UPDATER.data_dir, server._served["page"] = server.UPDATER.data_dir, self.data, False
        try:
            self.req("GET", "/api/ping")
            self.assertTrue(os.path.exists(mark), "an answering server isn't enough: the page must load")
            self.httpd.app.watcher.last_contact = 5.0
            self.assertEqual(self.req("GET", "/", headers={"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate",
                                                           "Sec-Fetch-Dest": "document"})[0], 200)
            self.assertTrue(os.path.exists(mark), "audit S3: any website can open the page, so that alone proves nothing")
            self.assertEqual(self.httpd.app.watcher.last_contact, 5.0, "nor does it count as the window being open")
            self.assertEqual(self.req("GET", "/")[0], 200)
            self.assertEqual(self.req("GET", "/api/status")[0], 200)
            self.assertFalse(os.path.exists(mark), "the page asking for data does")
        finally:
            server.UPDATER.data_dir = old_dir

    def test_after_an_update_installs_the_old_page_is_served_and_nothing_new_starts(self):
        """Audit LN1: the app folder already holds the new version while this one closes."""
        import os
        import tempfile
        import server
        old_page = self.req("GET", "/")[1]
        new_here = tempfile.mkdtemp(dir=self.tmp)
        with open(os.path.join(new_here, "index.html"), "wb") as f:
            f.write(b"<html>the new version</html>")
        here, server.HERE = server.HERE, new_here
        server.UPDATER.state["installed"] = "9.9"
        try:
            self.assertEqual(self.req("GET", "/")[1], old_page)
            code, body = self.req("POST", "/api/prefs", {"hood": self.home, "key": "x", "value": 1})
            self.assertEqual((code, body["error"]), (409, server.RESTARTING))
            self.assertEqual(self.req("GET", f"/api/cc/{self.home}")[0], 409)
            self.assertEqual(self.req("GET", "/api/ping")[0], 200, "the launcher can still tell it's there")
        finally:
            server.HERE = here
            server.UPDATER.state["installed"] = None

    def test_a_second_ask_during_a_cc_check_gets_the_same_result(self):
        """Audit S2: a page reloaded during the custom content check was turned away until it ended."""
        import threading
        from unittest import mock
        import server
        app = self.httpd.app
        app.watcher.hood_path = lambda hood: os.path.join(self.hoods_dir, "N001")
        app.parts = mock.Mock(ready=lambda prog: {})
        self.store.stamp = lambda hood: 1   # a neighbourhood the tracker knows
        inside, go, calls, got = threading.Event(), threading.Event(), [], []
        waiting, real_lock = threading.Event(), threading.Lock()

        class Lock:   # (7.69) says when the second ask starts waiting, instead of guessing with a sleep
            def acquire(self, blocking=True, timeout=-1):
                if blocking:
                    waiting.set()
                return real_lock.acquire(blocking, timeout)

            def release(self):
                real_lock.release()
        app.cc_lock = Lock()

        def slow_check(*a):
            calls.append(1)
            inside.set()
            go.wait(5)
            return {"sims": [], "ok": len(calls)}
        with mock.patch.object(server.cc, "check", slow_check):
            first = threading.Thread(target=lambda: got.append(self.req("GET", f"/api/cc/{self.home}")))
            first.start()
            self.assertTrue(inside.wait(5), got)
            second = threading.Thread(target=lambda: got.append(self.req("GET", f"/api/cc/{self.home}")))
            second.start()
            self.assertTrue(waiting.wait(5), "the second ask waits on the first")
            go.set()
            first.join(5)
            second.join(5)
        self.assertEqual(len(calls), 1, "the check ran once")
        self.assertEqual([g[0] for g in got], [200, 200])
        self.assertEqual([g[1]["ok"] for g in got], [1, 1])

    def test_mod_the_sims_pictures_are_fetched_together(self):
        """Audit S2: the six pictures of a page were fetched one after another inside the request."""
        import threading
        from unittest import mock
        import server
        png = bytes([0x89]) + b"PNG" + bytes([13, 10, 26, 10]) + b"0" * 20
        at_once, lock, peak = [0], threading.Lock(), [0]

        def get(url, limit):
            with lock:
                at_once[0] += 1
                peak[0] = max(peak[0], at_once[0])
            time.sleep(0.1)
            with lock:
                at_once[0] -= 1
            return png
        with mock.patch.object(server.ccsources, "read_page", lambda n: {"images": [f"https://x/{i}.png" for i in range(8)]}),                 mock.patch.object(server.ccsources, "_get", get):
            code, body = self.req("GET", "/api/ccsources/pictures?page=5")
        self.assertEqual((code, len(body["pictures"])), (200, 6))
        self.assertGreater(peak[0], 1)
        self.assertTrue(body["pictures"][0].startswith("data:image/png;base64,"))

    def test_errors_read_in_plain_words(self):
        """Audit SV7: raw Python or Windows text ("[WinError 32] ...", "'with_files'") reached the page."""
        import zipfile
        import server
        e = PermissionError(13, "Access is denied")
        self.assertEqual(server.friendly(e, "put this mod back"), "Couldn't put this mod back: Windows refused access to a file. Try again.")
        busy = OSError(13, "in use")
        busy.winerror = 32
        self.assertEqual(server.friendly(busy, "make the backup"), "Couldn't make the backup: another program is using one of the files. Try again.")
        self.assertEqual(server.friendly(KeyError("with_files"), "do it"),
                         "Couldn't do it: something unexpected went wrong (the details are in the tracker's log). Try again.")
        self.assertIn("damaged", server.friendly(zipfile.BadZipFile("x"), "read it"))
        self.assertEqual(server.friendly(ValueError("That backup is gone."), "x"), "That backup is gone.", "the tracker's own words stay")
        code, body = self.req("POST", f"/api/notes/{self.home}", {"action": "delete", "id": 999999})
        self.assertNotEqual(body.get("error"), "note not found")

    def test_a_failure_that_keeps_happening_is_logged_now_and_then(self):
        """Audit SV5: a lasting fault wrote a traceback every 2-10 s and pushed the rest of tracker.log out."""
        import server
        server._log_seen.pop("test fault", None)
        with self.assertLogs("tracker", level="ERROR") as cm:
            for _ in range(50):
                try:
                    raise OSError("the disk went away")
                except OSError:
                    server.log_once("test fault", "Couldn't read something")
        self.assertEqual(len(cm.records), 1)
        server._log_seen["test fault"] = (0.0, 49)
        with self.assertLogs("tracker", level="ERROR") as cm:
            try:
                raise OSError("again")
            except OSError:
                server.log_once("test fault", "Couldn't read something")
        self.assertIn("49 more times", cm.output[0])

    def test_one_failing_regular_job_doesnt_stop_the_others(self):
        """Audit S4: one error in the watcher's regular jobs skipped the backups and the idle check after it."""
        w = self.httpd.app.watcher
        ran = []
        w._hk_update = lambda now: (_ for _ in ()).throw(RuntimeError("broken"))
        w._hk_game = lambda now: ran.append("game")
        w._hk_planner = lambda now: ran.append("planner")
        w._hk_save_backup = lambda now: ran.append("backup")
        w._hk_data_copy = lambda now: ran.append("copy")
        w._hk_idle = lambda now: ran.append("idle")
        w._housekeeping()
        self.assertEqual(ran, ["game", "planner", "backup", "copy", "idle"])

    def test_nan_and_infinity_are_refused(self):
        for raw in (b'{"keep": NaN}', b'{"keep": Infinity}', b'{"keep": -Infinity}'):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            c.request("POST", "/api/backup-settings", body=raw,
                      headers={"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"})
            self.assertEqual(c.getresponse().status, 400, raw)
            c.close()

    def test_an_unknown_neighbourhood_is_not_found(self):
        self.assertEqual(self.req("POST", "/api/challenges/9~X999", {"action": "create", "fam": 1, "preset": "core"})[0], 404)
        self.assertEqual(self.req("GET", "/api/hood/9~X999")[0], 404)
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "Test Valley", "families": [], "sims": []})
        self.assertEqual(self.req("GET", f"/api/hood/{self.home}/history?pics=1&subject=family:x")[0], 200)

    def test_two_challenge_creates_at_once_make_one(self):
        import threading
        self.challenge_hood()
        url = f"/api/challenges/{self.home}"
        codes = []
        go = threading.Barrier(4)

        def create():
            go.wait()
            codes.append(self.req("POST", url, {"action": "create", "fam": 1, "preset": "core", "founder": None})[0])
        ts = [threading.Thread(target=create) for _ in range(4)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(sorted(codes), [200, 409, 409, 409])
        self.assertEqual(len(self.store.challenges(self.home)), 1)

    def test_other_websites_are_refused(self):
        self.assertEqual(self.req("GET", "/api/hoods", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.req("POST", "/api/versions", {"action": "open"}, headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.req("POST", "/api/versions", None, headers={"Content-Type": "text/plain"})[0], 403)

    def test_bad_version_requests_are_refused(self):
        for body in [{"action": "zap"}, {"action": "rename", "key": "../x", "name": "a"}, {"action": "switch", "id": "nope"},
                     {"action": "maxis", "home": "C:\\x"}, {"action": "delete", "id": "../../x", "confirm": "x"},
                     {"action": "delete_backup", "key": "1~N001/../x", "backup": "a.zip"}, {"action": "open", "what": "zap"},
                     {"action": "open", "what": "version", "key": "../x"}]:
            code, _ = self.req("POST", "/api/versions", body)
            self.assertEqual(code, 400, body)

    def test_delete_needs_the_exact_name(self):
        vid = hoodversions.new_id()
        self.store.add_version(vid, self.home, "Legacy run", "test")
        code, body = self.req("POST", "/api/versions", {"action": "delete", "id": vid, "confirm": "Legacy"})
        self.assertEqual(code, 400)
        self.assertIn("doesn't match", body["error"])
        self.assertIsNotNone(self.store.version(vid))

    def test_looks_ratings(self):
        """v6.43: pretty / ugly, one Sim or several; a rating given along with a similar face never
        replaces one you gave that Sim yourself."""
        import time
        self.store.ingest({"id": self.home, "stamp": time.time(), "name": "Test Valley", "families": [], "sims": [], "rels": []})
        hood = self.home.replace("~", "%7E")
        self.assertEqual(self.req("POST", f"/api/notes/{hood}", {"key": "0000a001", "field": "looks", "value": "pretty"})[0], 200)
        code, body = self.req("POST", f"/api/looks/{hood}", {"keys": ["0000a001", "0000a002"], "value": "ugly-like"})
        self.assertEqual((code, body["set"]), (200, 1))
        notes = self.store.notes(self.home)
        self.assertEqual((notes["0000a001"]["looks"], notes["0000a002"]["looks"]), ("pretty", "ugly-like"))
        self.assertEqual(self.req("POST", f"/api/looks/{hood}", {"keys": ["0000a002"], "value": ""})[0], 200)
        self.assertNotIn("looks", self.store.notes(self.home).get("0000a002", {}))
        # (1436) a new heir takes the old one's place in one save
        heirs = lambda: {k for k, v in self.store.notes(self.home).items() if v.get("heir")}   # noqa: E731
        self.assertEqual(self.req("POST", f"/api/notes/{hood}", {"key": "0000a001", "field": "heir", "value": "Yes"})[0], 200)
        self.assertEqual(self.req("POST", f"/api/notes/{hood}", {"key": "0000a002", "field": "heir", "value": "Yes", "off": ["0000a001"]})[0], 200)
        self.assertEqual(heirs(), {"0000a002"})
        real, done = self.store._set_note, []

        def second_fails(*a):   # (1605: the first write is a real one, so it's the saving together that puts it back)
            if done:
                raise OSError("disk full")
            done.append(real(*a))
            self.assertEqual(self.store.conn.execute("SELECT COUNT(*) FROM notes WHERE field='heir' AND hood=?", (self.home,)).fetchone()[0], 0)
        with mock.patch.object(self.store, "_set_note", second_fails), self.assertRaises(OSError):
            self.store.set_note(self.home, "0000a001", "heir", "Yes", ["0000a002"])
        self.assertEqual(heirs(), {"0000a002"})
        for path, body in [(f"/api/notes/{hood}", {"key": "0000a001", "field": "heir", "value": "Yes", "off": ["../x"]}),
                           (f"/api/notes/{hood}", {"key": "0000a001", "field": "looks", "value": "pretty", "off": ["0000a002"]}),
                           (f"/api/notes/{hood}", {"key": "0000a001", "field": "looks", "value": "gorgeous"}),
                           (f"/api/looks/{hood}", {"keys": ["../x"], "value": "ugly"}),
                           (f"/api/looks/{hood}", {"keys": "0000a001", "value": "ugly"}),
                           (f"/api/looks/{hood}", {"keys": ["0000a001"], "value": "meh"})]:
            self.assertEqual(self.req("POST", path, body)[0], 400, body)

    def test_deleting_a_backup_that_isnt_there(self):
        code, _ = self.req("POST", "/api/versions", {"action": "delete_backup", "key": self.home, "backup": "nope.zip"})
        self.assertEqual(code, 404)

    def test_a_backup_the_recycle_bin_wont_take(self):
        """920: the page asks first, then it's deleted for good; the drive is looked at again (903)."""
        import savebackup
        folder = savebackup.folder_for(self.data, self.home)
        os.makedirs(folder, exist_ok=True)
        for room, gone in ((0, True), (10**12, False)):
            name = "2026-12-01 10.00.00.zip"
            with zipfile.ZipFile(os.path.join(folder, name), "w") as z:
                z.writestr("a", "b")
            with mock.patch.object(server.hoodversions, "bin_room", lambda p: room), mock.patch.object(server.hoodversions, "recycle", os.remove):
                self.assertEqual(self.req("POST", "/api/versions", {"action": "delete_backup", "key": self.home, "backup": name, "for_good": True}),
                                 (200, {"ok": True, "gone": gone}))
            self.assertFalse(os.path.exists(os.path.join(folder, name)))

    def test_stored_only_neighborhoods_are_listed(self):
        vid = hoodversions.new_id()
        self.store.add_version(vid, self.home, "My old Pleasantview", "test")
        code, body = self.req("GET", "/api/hoods")
        self.assertEqual(code, 200)
        self.assertEqual([x["home"] for x in body["stored_only"]], [self.home])
        self.assertEqual(body["stored_only"][0]["versions"], 1)

    def test_versions_screen_reports_space(self):
        code, body = self.req("GET", f"/api/versions?inst={self.inst}")
        self.assertEqual(code, 200)
        self.assertTrue({"backups", "versions", "free", "kept", "db", "window"} <= set(body["space"]))

    def test_tidy_clears_older_kept_backups_and_lost_neighborhoods(self):
        import os
        import zipfile
        import savebackup
        from helpers import make_hood
        make_hood(self.hoods_dir, self.CODE)   # the neighborhood is in the game, so its backups aren't "gone"
        dest = savebackup.folder_for(self.data, self.home)
        os.makedirs(dest)
        for day in (1, 2):
            with zipfile.ZipFile(os.path.join(dest, f"T 2026-01-0{day} 10.00 (kept).zip"), "w") as z:
                z.writestr("x", "y")
        lost = os.path.join(self.data, savebackup.ROOT_NAME, "9-N009")
        os.makedirs(lost)
        open(os.path.join(lost, "old.zip"), "w").close()
        self.assertEqual(self.req("POST", "/api/versions", {"action": "tidy", "what": "everything"})[0], 400)
        code, body = self.req("POST", "/api/versions", {"action": "tidy", "what": "kept"})
        self.assertEqual((code, body["moved"]), (200, 1))
        self.assertEqual(os.listdir(dest), ["T 2026-01-02 10.00 (kept).zip"])
        code, body = self.req("POST", "/api/versions", {"action": "tidy", "what": "orphans"})
        self.assertEqual((code, body["moved"], os.path.exists(lost), os.path.exists(dest)), (200, 1, False, True))

    def test_a_backup_folder_two_neighbourhoods_shared_is_kept_by_tidy(self):
        """Audit WC1 (7.15): at start the old shared folder is marked, not moved; Tidy's "neighbourhoods that are
        gone" leaves it alone, and each neighbourhood's backups list shows it."""
        import os
        import server
        import savebackup
        from helpers import make_hood
        for code in ("Ä001", "Ö001"):
            make_hood(self.hoods_dir, code)
        inst = self.home.split("~")[0]
        shared = os.path.join(self.data, savebackup.ROOT_NAME, f"{inst}--001")
        os.makedirs(shared)
        open(os.path.join(shared, "Ä 2026-12-01 10.00.zip"), "wb").close()
        watcher = self.httpd.app.watcher
        self.assertEqual(sorted(k.split("~")[1] for k, _, _ in watcher._hood_dirs() if k.split("~")[1] != self.CODE), ["Ä001", "Ö001"])
        server.migrate_backup_names(self.store, watcher)
        self.assertTrue(savebackup.is_shared(shared))
        code, body = self.req("POST", "/api/versions", {"action": "tidy", "what": "orphans"})
        self.assertEqual((code, body["moved"], os.path.isfile(os.path.join(shared, "Ä 2026-12-01 10.00.zip"))), (200, 0, True))

    def test_tidy_goes_on_past_a_file_it_cant_move(self):
        """Audit SV12: the first file that couldn't go to the Recycle Bin stopped Tidy with a server error."""
        import os
        import zipfile
        import hoodversions
        import savebackup
        from helpers import make_hood
        make_hood(self.hoods_dir, self.CODE)
        dest = savebackup.folder_for(self.data, self.home)
        os.makedirs(dest)
        for day in (1, 2, 3):
            with zipfile.ZipFile(os.path.join(dest, f"T 2026-01-0{day} 10.00 (kept).zip"), "w") as z:
                z.writestr("x", "y")
        calls = []

        def recycle(p, warn=True):
            calls.append(p)
            if len(calls) == 1:
                raise PermissionError(32, "in use")
            if len(calls) == 2:   # what hoodversions.recycle raises on Windows when the Bin refuses (audit Part 9)
                raise ValueError("Windows couldn't move it to the Recycle Bin, so it was kept.")
            os.remove(p)
        with zipfile.ZipFile(os.path.join(dest, "T 2026-01-04 10.00 (kept).zip"), "w") as z:
            z.writestr("x", "y")
        real, hoodversions.recycle = hoodversions.recycle, recycle
        try:
            code, body = self.req("POST", "/api/versions", {"action": "tidy", "what": "kept"})
        finally:
            hoodversions.recycle = real
        self.assertEqual((code, body["moved"], body["failed"], len(calls)), (200, 1, 2, 3))
        self.assertIn("couldn't be moved", body["error"])

    def test_an_empty_folder_name_puts_the_folders_own_back(self):
        """Audit SV11: an empty name was dropped without a word, so a folder could never go back to its own name."""
        self.assertEqual(self.req("POST", f"/api/locations/{self.inst}", {"label": "My game"})[0], 200)
        self.assertEqual(next(i for i in self.store.instances() if i["id"] == self.inst)["label"], "My game")
        self.assertEqual(self.req("POST", f"/api/locations/{self.inst}", {"label": ""})[0], 200)
        self.assertIsNone(next(i for i in self.store.instances() if i["id"] == self.inst)["label"])

    def test_the_second_backup_folder_is_never_a_game_install_or_the_trackers_own(self):
        """Audit SV9: a folder inside the game's install was accepted, and a folder beside the tracker's data
        folder whose name started the same ("data2") was refused."""
        import os
        import discovery
        import server
        install = os.path.join(self.tmp, "Program Files", "The Sims 2")
        os.makedirs(os.path.join(install, "Backups"))
        beside = self.data.rstrip("\\/") + "2"
        os.makedirs(beside)
        real_pick, real_inst = server.pick_folder, discovery.cached_installs
        discovery.cached_installs = lambda: [install]
        try:
            for chosen, want in ((os.path.join(install, "Backups"), 400), (os.path.join(self.data, "x"), 400), (beside, 200)):
                os.makedirs(chosen, exist_ok=True)
                server.pick_folder = lambda *a, c=chosen, **k: c
                self.assertEqual(self.req("POST", "/api/backup-settings", {"copy_dir": "pick"})[0], want, chosen)
        finally:
            server.pick_folder, discovery.cached_installs = real_pick, real_inst

    def test_pictures_are_sent_as_what_they_are(self):
        """Audit SV10: every Mod The Sims picture was called a JPEG."""
        import server
        self.assertEqual([server.picture_type(b) for b in (b"\x89PNG\r\n", b"GIF89a", b"RIFF1234WEBP", b"\xff\xd8\xff")],
                         ["image/png", "image/gif", "image/webp", "image/jpeg"])

    # ---- v6.12 safety fixes ----
    def raw(self, data, wait=5):
        import socket
        s = socket.create_connection(("127.0.0.1", self.port), timeout=wait)
        s.sendall(data)
        out = b""
        try:
            while b"\r\n\r\n" not in out:
                chunk = s.recv(65536)
                if not chunk:
                    break
                out += chunk
        finally:
            s.close()
        return out

    def test_negative_body_length_is_refused_at_once(self):
        host = f"127.0.0.1:{self.port}".encode()
        r = self.raw(b"POST /api/rescan HTTP/1.1\r\nHost: " + host + b"\r\nContent-Type: application/json\r\nContent-Length: -1\r\n\r\n{}")
        self.assertTrue(r.startswith(b"HTTP/1.1 400"), r[:40])

    def test_other_sites_cant_trigger_work(self):
        self.assertEqual(self.req("GET", "/api/face3d/status", headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.req("GET", "/api/ping", headers={"Sec-Fetch-Site": "same-site"})[0], 403)
        self.assertEqual(self.req("GET", "/api/ping", headers={"Sec-Fetch-Site": "same-origin"})[0], 200)
        # a typed address or a link from another app opens the page, but can't reach /api/ (readiness review)
        self.assertEqual(self.req("GET", "/", headers={"Sec-Fetch-Site": "none"})[0], 200)
        for path in ("/api/ping", "/api/hoods", "/api/face3d/status"):
            self.assertEqual(self.req("GET", path, headers={"Sec-Fetch-Site": "none"})[0], 403, path)

    def test_a_refused_post_cant_hide_a_second_request_in_its_body(self):
        """Readiness review: a website's text/plain form was refused with 403 before its body was read, and the body was
        then read as the next request on the same connection, with no Origin or Sec-Fetch headers to refuse it."""
        host = f"127.0.0.1:{self.port}".encode()
        inner = b"GET /api/hoods HTTP/1.1\r\nHost: " + host + b"\r\n\r\n"
        outer = (b"POST /api/rescan HTTP/1.1\r\nHost: " + host + b"\r\nOrigin: https://evil.example\r\n"
                 b"Content-Type: text/plain\r\nContent-Length: " + str(len(inner)).encode() + b"\r\n\r\n" + inner)
        import socket
        s = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        try:
            s.sendall(outer)
            out = b""
            while True:
                chunk = s.recv(65536)
                if not chunk:
                    break
                out += chunk
        finally:
            s.close()
        self.assertTrue(out.startswith(b"HTTP/1.1 403"), out[:40])
        self.assertEqual(out.count(b"HTTP/1.1 "), 1, out[:400])   # the hidden request got no answer of its own

    def test_the_window_can_open_the_page_from_the_starting_page(self):
        """6.90: the "Starting..." page is a file on disk, so Edge sends its move to the tracker as cross-site. Opening
        the page as a whole window is allowed (no data in it); anything else from there is still refused."""
        nav = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}
        code, body = self.req("GET", "/", headers=nav)
        self.assertEqual(code, 200)
        self.assertIn(b"<html", body[:2000].lower())
        self.assertEqual(self.req("GET", "/index.html", headers=nav)[0], 200)
        for path, h in (("/", {**nav, "Sec-Fetch-Dest": "iframe"}), ("/", {**nav, "Sec-Fetch-Mode": "no-cors"}),
                        ("/", {"Sec-Fetch-Site": "cross-site"}), ("/api/ping", nav), ("/api/hoods", nav),
                        ("/", {**nav, "Host": "evil.example:80"})):
            self.assertEqual(self.req("GET", path, headers=h)[0], 403, (path, h))
        self.assertEqual(self.req("POST", "/api/rescan", body={}, headers=nav)[0], 403)

    def test_an_unknown_neighbourhood_doesnt_colour_the_next_request(self):
        """(audit 20 Dec) on one kept-alive connection, a request naming an unknown neighbourhood made every later
        refusal on it read "no such neighbourhood"."""
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(c.close)
        h = {"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"}
        c.request("GET", "/api/face3d/nowhere/0000a001/0000a002.json", headers=h)
        r = c.getresponse()
        self.assertEqual((r.status, json.loads(r.read())), (404, {"error": "no such neighbourhood"}))
        c.request("POST", "/api/games", body=json.dumps({"action": "nonsense"}), headers=h)
        r = c.getresponse()
        self.assertEqual((r.status, json.loads(r.read())), (400, {"error": "bad request"}))

    def test_error_pages_have_the_safety_headers(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("OPTIONS", "/api/quit", headers={"Host": f"127.0.0.1:{self.port}"})
        r = c.getresponse()
        r.read()
        c.close()
        self.assertEqual(r.status, 501)
        self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff")
        self.assertNotIn("Python", r.getheader("Server") or "")

    def test_page_scripts_are_pinned_by_hash(self):
        import base64
        import hashlib
        import re
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", "/", headers={"Host": f"127.0.0.1:{self.port}"})
        r = c.getresponse()
        page = r.read()
        c.close()
        csp = r.getheader("Content-Security-Policy")
        self.assertNotIn("'unsafe-inline'", csp.split("script-src", 1)[1].split(";")[0])
        scripts = re.findall(rb"<script>(.*?)</script>", page, re.S)
        # the main script, the small one in <head> that applies the chosen colours before the page is drawn, and page/boot.js,
        # which says so when the main one can't start
        self.assertEqual(len(scripts), 3, "three script blocks, each with its own hash")
        for s in scripts:
            text = s.replace(b"\r\n", b"\n").replace(b"\r", b"\n")   # what the browser hashes
            digest = base64.b64encode(hashlib.sha256(text).digest()).decode()
            self.assertIn(f"'sha256-{digest}'", csp)
        self.assertIsNone(re.search(rb"\son[a-z]+=", page), "inline event handlers would be blocked by the policy")

    def test_typed_folder_paths_are_ignored(self):
        code, body = self.req("POST", "/api/locations/add", {"path": "\\\\example\\share"})
        self.assertEqual((code, body.get("cancelled")), (200, True))

    def test_deeply_nested_json_is_a_bad_request(self):
        host = f"127.0.0.1:{self.port}".encode()
        body = b"[" * 20000 + b"]" * 20000
        r = self.raw(b"POST /api/rescan HTTP/1.1\r\nHost: " + host + b"\r\nContent-Type: application/json\r\nContent-Length: "
                     + str(len(body)).encode() + b"\r\n\r\n" + body)
        self.assertTrue(r.startswith(b"HTTP/1.1 400"), r[:40])

    def test_two_quick_rescans_start_one_search(self):
        import discovery
        import server
        real = discovery.deep_scan
        discovery.deep_scan = lambda *a, **k: __import__("time").sleep(0.5) or ([], True)
        try:
            first = self.req("POST", "/api/rescan", {})[1]["started"]
            second = self.req("POST", "/api/rescan", {})[1]["started"]
        finally:
            __import__("time").sleep(0.7)
            discovery.deep_scan = real
        self.assertEqual((first, second), (True, False))


    def test_first_born_fix_check(self):
        """v6.70: the First-Born Syndrome fix check reads the game's program folder only; the owner's own tick is
        kept per install."""
        import os
        import face3d
        import gamemods
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "Test Valley", "families": [], "sims": [], "rels": []})
        install = os.path.join(self.tmp, "steamapps", "common", "The Sims 2 Legacy Collection")   # TS2 Extender: Steam only
        os.makedirs(os.path.join(install, "EP9", "TSBin"))
        with open(os.path.join(install, "EP9", "TSBin", "Sims2EP9.exe"), "wb") as f:
            f.write(b"MZ")
        real = face3d.install_for
        face3d.install_for = lambda location: install
        self.addCleanup(setattr, face3d, "install_for", real)
        self.addCleanup(gamemods._cache.clear)
        code, body = self.req("GET", f"/api/hood/{self.home}/firstborn")
        self.assertEqual((code, body["fix"], body["kind"]), (200, None, "legacy-steam"))
        self.assertEqual(self.req("POST", f"/api/hood/{self.home}/firstborn", {"confirmed": "yes"})[0], 400)
        self.assertEqual(self.req("POST", "/api/hood/9~X999/firstborn", {"confirmed": True})[0], 404)   # unknown: not found
        code, body = self.req("POST", f"/api/hood/{self.home}/firstborn", {"confirmed": True})
        self.assertEqual((code, body["fix"]), (200, "manual"))
        self.assertEqual(self.req("GET", f"/api/hood/{self.home}/firstborn")[1]["fix"], "manual")
        self.assertEqual(self.req("POST", f"/api/hood/{self.home}/firstborn", {"confirmed": False})[1]["fix"], None)
        # First-Born mode only for a child of both Sims
        self.assertEqual(self.req("GET", f"/api/face3d/{self.home}/0000a001/0000a002.json?firstborn=zz")[0], 400)
        self.assertEqual(self.req("GET", f"/api/face3d/{self.home}/0000a001/0000a002.json?body=feet")[0], 400)
        self.assertEqual(self.req("GET", f"/api/face3d/{self.home}/0000a001/0000a002.json?body=whole&anim=cheer")[0], 400)   # which face?
        self.assertEqual(self.req("GET", f"/api/face3d/{self.home}/0000a001/0000a002.json?body=whole&anim=cheer&only=z1")[0], 400)

    def test_ts2_extender_on_the_ultimate_collection_needs_a_yes_to_the_warning(self):
        """7.13: offered on the EA app's Ultimate Collection (it stopped the game starting there once, so the warning
        says so). No main-screen note; the UC download; nothing changes until the owner says yes to the warning."""
        import os
        import face3d
        import gamemods
        import modinstall
        import server
        from helpers import LC_FILES, Fake, make_zip
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "Test Valley", "families": [], "sims": [], "rels": []})
        os.makedirs(os.path.join(self.hoods_dir, "N001"))
        open(os.path.join(self.hoods_dir, "N001", "N001_Neighborhood.package"), "wb").close()
        install = os.path.join(self.tmp, "EA Games", "The Sims 2 Ultimate Collection")
        tsbin = os.path.join(install, "Fun with Pets", "SP9", "TSBin")
        os.makedirs(tsbin)
        with open(os.path.join(tsbin, "Sims2EP9.exe"), "wb") as f:
            f.write(b"MZ")
        uc = {k.replace("TS2Extender.asi", "TS2ExtenderUC.asi").replace("wininet.dll", "dsound.dll"): v for k, v in LC_FILES.items()}
        fake = Fake({"LC": make_zip(LC_FILES), "UC": make_zip(uc)})
        for mod, name, new in ((face3d, "install_for", lambda location: install), (modinstall, "_get", fake),
                               (server, "game_start_time", lambda: None)):
            self.addCleanup(setattr, mod, name, getattr(mod, name))
            setattr(mod, name, new)
        self.addCleanup(gamemods._cache.clear)
        st = self.req("GET", f"/api/hood/{self.home}/firstborn")[1]
        self.assertEqual((st["note"]["kind"], st["blocked"], st["zip"]), (None, None, "UC"), "offered, never pushed")
        self.assertEqual(st["warn"], gamemods.TRIED["ultimate-ea"])
        code, plan = self.req("POST", "/api/gamemods", {"hood": self.home, "action": "prepare"})
        self.assertEqual((code, plan["edition"]), (200, "UC"))
        self.assertTrue(any(c["path"].endswith("TS2ExtenderUC.asi") for c in plan["changes"]))
        code, res = self.req("POST", "/api/gamemods", {"hood": self.home, "action": "apply", "plan": plan["id"]})
        self.assertEqual(code, 409)
        self.assertIn("hasn't been tried", res["error"])
        self.assertFalse(os.path.exists(os.path.join(tsbin, "TS2ExtenderUC.asi")), "nothing changed without a yes")
        code, res = self.req("POST", "/api/gamemods", {"hood": self.home, "action": "apply", "plan": plan["id"], "risk_ok": True})
        self.assertEqual((code, res["ok"]), (200, True))
        self.assertTrue(os.path.isfile(os.path.join(tsbin, "TS2ExtenderUC.asi")))
        self.assertEqual(res["state"]["warn"], gamemods.TRIED["ultimate-ea"], "the warning stays, with Undo below it")
        code, res = self.req("POST", "/api/gamemods", {"hood": self.home, "action": "undo", "backup": plan["id"]})
        self.assertEqual((code, res["ok"]), (200, True))
        self.assertFalse(os.path.exists(os.path.join(tsbin, "TS2ExtenderUC.asi")), "Undo takes it out")

    def test_ts2_extender_note_install_undo_and_bridge(self):
        """v6.74: the main-screen note, "Do it for me" (download stubbed, fake game folder), Undo, the bridge, Not now."""
        import os
        import face3d
        import gamemods
        import modinstall
        import server
        from helpers import LC_FILES, Fake, make_zip
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "Test Valley", "families": [], "sims": [], "rels": []})
        os.makedirs(os.path.join(self.hoods_dir, "N001"))
        open(os.path.join(self.hoods_dir, "N001", "N001_Neighborhood.package"), "wb").close()
        install = os.path.join(self.tmp, "steamapps", "common", "The Sims 2 Legacy Collection")   # TS2 Extender: Steam only
        os.makedirs(os.path.join(install, "EP9", "TSBin"))
        with open(os.path.join(install, "EP9", "TSBin", "Sims2EP9.exe"), "wb") as f:
            f.write(b"MZ")
        for mod, name, new in ((face3d, "install_for", lambda location: install), (modinstall, "_get", Fake({"LC": make_zip(LC_FILES)})),
                               (server, "game_start_time", lambda: None)):
            self.addCleanup(setattr, mod, name, getattr(mod, name))
            setattr(mod, name, new)
        self.addCleanup(gamemods._cache.clear)
        st = self.req("GET", f"/api/hood/{self.home}/firstborn")[1]
        self.assertEqual((st["note"]["kind"], st["bridge"]["installed"], st["location"]), ("install", False, self.game))
        self.assertEqual(self.req("POST", "/api/gamemods", {"hood": self.home, "action": "format-c"})[0], 400)
        code, st = self.req("POST", "/api/gamemods", {"hood": self.home, "action": "latest"})
        self.assertEqual((code, st["latest"]["version"]), (200, "1.0.0"))
        server.game_start_time = lambda: 1.0
        self.assertEqual(self.req("POST", "/api/gamemods", {"hood": self.home, "action": "prepare"})[0], 409)   # game open
        server.game_start_time = lambda: None
        code, plan = self.req("POST", "/api/gamemods", {"hood": self.home, "action": "prepare"})
        self.assertEqual(code, 200, plan)
        self.assertNotIn("src", plan["changes"][0])
        code, res = self.req("POST", "/api/gamemods", {"hood": self.home, "action": "apply", "plan": plan["id"], "bridge": True})
        self.assertTrue(res["ok"], res)
        st = res["state"]
        self.assertEqual((st["fix"], st["note"]["installed"], st["note"]["version_from"], st["note"]["kind"]), ("extender", "1.0.0", "tracker", None))
        self.assertTrue(st["bridge"]["installed"])
        self.assertTrue(os.path.isfile(os.path.join(self.game, "Lua", "TS2Tracker.lua")))
        code, res = self.req("POST", "/api/gamemods", {"hood": self.home, "action": "undo", "backup": st["backups"][0]["name"]})
        self.assertTrue(res["ok"], res)
        self.assertEqual((res["state"]["fix"], res["state"]["record"], res["state"]["bridge"]["installed"]), (None, None, False))
        self.assertFalse(os.path.exists(os.path.join(install, "EP9", "TSBin", "TS2Extender.asi")))
        server.game_start_time = lambda: 1.0   # the Live link waits for the game to close, both ways (owner, 20 Dec)
        code, res = self.req("POST", "/api/gamemods", {"hood": self.home, "action": "bridge", "on": True})
        self.assertEqual(code, 409, res)
        self.assertRegex(res["error"], r"^Close The Sims 2.* first")
        self.assertFalse(os.path.exists(os.path.join(self.game, "Lua", "TS2Tracker.lua")), "nothing put in")
        server.game_start_time = lambda: None
        self.assertTrue(self.req("POST", "/api/gamemods", {"hood": self.home, "action": "bridge", "on": True})[1]["bridge"]["installed"])
        server.game_start_time = lambda: 1.0
        self.assertEqual(self.req("POST", "/api/gamemods", {"hood": self.home, "action": "bridge", "on": False})[0], 409)
        self.assertTrue(os.path.exists(os.path.join(self.game, "Lua", "TS2Tracker.lua")), "nothing taken out")
        server.game_start_time = lambda: None
        self.assertFalse(self.req("POST", "/api/gamemods", {"hood": self.home, "action": "bridge", "on": False})[1]["bridge"]["installed"])
        self.req("POST", "/api/gamemods", {"action": "snooze"})
        self.assertTrue(self.req("GET", f"/api/hood/{self.home}/firstborn")[1]["snoozed"])

    def test_one_sims_3d_face(self):
        """v6.94 3D Faces: one adult's or elder's saved face; younger Sims, strangers and odd requests are turned away
        (the face itself is built by the Baby Planner's own code, tested in test_face3d)."""
        sim = lambda g, n, first, age: {"guid": g, "instance": n, "first": first, "last": "Goth", "age": age, "skills": {},
                                        "personality": {}, "family_id": 1, "playable": True, "dead": False, "household": "Goth",
                                        "gender": "Male", "funds": 5}
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "Test Valley",
                           "families": [{"id": 1, "name": "Goth", "lot": 11, "funds": 5, "household": True, "members": ["0000a001", "0000a002"]}],
                           "sims": [sim("0000a001", 1, "Mortimer", "Adult"), sim("0000a002", 2, "Alexander", "Child")], "rels": []})
        url = f"/api/face3d/{self.home}/%s.json"
        self.assertEqual(self.req("GET", url % "0000a001" + "?outfit=ballgown")[0], 400)
        self.assertEqual(self.req("GET", url % "0000a001" + "?pose=upside")[0], 400)
        self.assertEqual(self.req("GET", url % "0000a001" + "?oseed=x")[0], 400)
        self.assertEqual(self.req("GET", url % "0000a001" + "?body=legs")[0], 400)   # only "whole" (7.68)
        self.assertEqual(self.req("GET", url % "0000a001" + "?body=whole&stance=dance")[0], 400)   # only face3d.STANCES (7.70)
        self.assertEqual(self.req("GET", url % "0000a001" + "?anim=cheer")[0], 400)   # an animation is for Whole body (7.71)
        self.assertEqual(self.req("GET", url % "0000a001" + "?body=whole&anim=moonwalk")[0], 400)
        self.assertEqual(self.req("GET", url % "0000a001" + "?studio=1")[0], 400)   # the photo studio is head to toe (7.73)
        self.assertEqual(self.req("GET", url % "0000a001" + "?body=whole&studio=2")[0], 400)
        self.assertEqual(self.req("GET", "/api/face3d/9~X999/0000a001.json")[0], 404)
        self.assertEqual(self.req("GET", url % "0000ffff")[0], 404)
        # 7.74: every life stage (Alexander is a child): no longer turned away, just no character file in this test
        self.assertIn("hasn't saved a 3D face", self.req("GET", url % "0000a002")[1]["error"])
        self.assertIn("hasn't saved a 3D face", self.req("GET", url % "0000a001")[1]["error"])   # no character file here
        # 7.74: the game's face animations, by name only
        self.assertEqual(self.req("GET", "/api/face3d/faceanim/moonwalk.json")[0], 404)
        self.assertEqual(self.req("GET", "/api/face3d/faceanim/../x.json")[0], 404)
        # 7.75: a pet's poses and animations are for pets only
        self.assertEqual(self.req("GET", url % "0000a001" + "?body=whole&stance=sit")[0], 400)
        self.assertEqual(self.req("GET", url % "0000a001" + "?body=whole&anim=growl")[0], 400)
        # 7.77: the game's furniture, by name only
        self.assertEqual(self.req("GET", "/api/face3d/object/spaceship.json")[0], 404)
        # 7.78: two Sims' animations together: only the pairs face3d knows, and only Sims' ids
        self.assertEqual(self.req("GET", "/api/face3d/1~N001/pair.json?pair=moonwalk&a=0000a001&b=0000a002")[0], 400)
        self.assertEqual(self.req("GET", "/api/face3d/1~N001/pair.json?pair=hug&a=nope&b=0000a002")[0], 400)

    def test_live_data_from_the_bridge(self):
        """v6.75: /api/live matches the bridge's live.json to the stored Sims, and tells it which ties to follow."""
        import os
        sim = lambda g, n, first: {"guid": g, "instance": n, "first": first, "last": "Goth", "age": "Adult", "skills": {},
                                   "personality": {}, "family_id": 1, "playable": True, "fitness": 90, "dead": False,
                                   "household": "Goth", "gender": "Male", "funds": 5}
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "Test Valley",
                           "families": [{"id": 1, "name": "Goth", "lot": 11, "funds": 5, "household": True, "members": ["0000a001", "0000a002"]}],
                           "sims": [sim("0000a001", 1, "Mortimer"), sim("0000a002", 15, "Cassandra"), sim("0000a003", 40, "Bella")],
                           "rels": [["0000a001", "0000a003", 50, 80, 8, 0]], "lots": [{"id": 11, "name": "165 Sim Lane", "area": ""}]})
        self.assertEqual(self.req("GET", "/api/live")[1], {"live": None, "last": {}})   # no bridge
        folder = os.path.join(self.game, "TS2Tracker")
        os.makedirs(folder)
        with open(os.path.join(folder, "live.json"), "w") as f:
            json.dump({"v": 1, "bridge": 2, "where": "lot", "clock": {"0": 13, "5": 5, "9": 1, "10": 11},
                       "sims": [{"nid": 1, "name": f"{self.CODE}_User00000 - Mortimer", "p": {"9": 700}, "m": {"7": 30, "3": 10}},
                                {"nid": 15, "name": f"{self.CODE}_User00002 - Cassandra", "p": {}, "m": {}}],
                       "rels": [[1, 15, 47, 0, 15, 1]]}, f)
        code, body = self.req("GET", "/api/live")
        v = body["live"]
        self.assertEqual((code, v["hood"], v["household"]["name"], v["lot"], v["clock"]["text"]), (200, self.home, "Goth", "165 Sim Lane", "1:05 pm"))
        self.assertEqual(v["sims"]["0000a001"]["needs"], {"hunger": 30})
        self.assertEqual(v["sims"]["0000a001"]["mood"], 10)
        self.assertEqual(v["rels"], [["0000a001", "0000a002", 47, 15, 0]])
        with open(os.path.join(folder, "want.txt"), encoding="ascii") as f:
            # 7.31: Goths first on a full lot; 7.54: no pairs, every 3 s; 7.56: which household the list is for; 8.11: the
            # business and pet reads (Live link 21) asked for
            self.assertEqual(f.read(), "every 3\npairs \nkeep 1 15\nfamily 1\nextra 1\n")
        self.assertEqual(self.req("GET", "/api/live", headers={"Host": "evil.example"})[0], 403)
        os.utime(os.path.join(folder, "live.json"), (1, 1))   # an old file: the game has left the lot
        body = self.req("GET", "/api/live")[1]
        self.assertIsNone(body["live"])
        last = body["last"][self.home]   # 7.53: the last time on the lot stays, for Today
        self.assertEqual((last["household"]["name"], last["lot"]), ("Goth", "165 Sim Lane"))
        import server
        again = server.App(self.store, None).last_visit[self.home]   # 7.56: still there after the tracker restarts
        self.assertEqual((again["household"]["name"], again["lot"]), ("Goth", "165 Sim Lane"))


    def challenge_hood(self):
        sim = lambda g, n, first, **x: dict({"guid": g, "instance": n, "first": first, "last": "Goth", "age": "Adult", "skills": {},
                                             "personality": {}, "family_id": 1, "playable": True, "dead": False, "household": "Goth",
                                             "gender": "Male", "funds": 5, "family_friends": 7, "memories": [],
                                             "tree": {"parents": [], "children": [], "spouses": [], "siblings": []}}, **x)
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "Test Valley",
                           "families": [{"id": 1, "name": "Goth", "lot": 11, "funds": 150_000, "household": True,
                                         "members": ["0000a001", "0000a002"]}],
                           "sims": [sim("0000a001", 1, "Mortimer"), sim("0000a002", 2, "Cassandra", family_friends=9)]})

    def test_challenges_create_score_edit_end(self):
        """v6.76: a challenge for a household: made from a preset, scored from the saves, edited, ended."""
        self.challenge_hood()
        url = f"/api/challenges/{self.home}"
        code, body = self.req("GET", url)
        self.assertEqual((code, body["challenges"]), (200, []))
        self.assertIn("core", body["presets"])
        self.assertIn("manual_count", body["kinds"])
        code, body = self.req("POST", url, {"action": "create", "fam": 1, "preset": "core", "founder": "0000a001"})
        self.assertEqual(code, 200, body)
        [c] = body["challenges"]
        self.assertEqual((c["fam_id"], c["family"], c["ended"]), (1, "Goth", None))
        self.assertEqual(c["score"]["total"], 1 + 2 + 3)     # generation 1, $150,000 -> 2, 9 friends -> 3
        self.assertEqual(self.req("POST", url, {"action": "create", "fam": 1, "preset": "custom", "founder": None})[0], 409)
        data = c["data"]
        shrink = [i for i in data["items"] if "Shrink" in i["label"]][0]
        data["manual"][shrink["id"]] = 2
        code, body = self.req("POST", url, {"action": "save", "id": c["id"], "data": data})
        self.assertEqual((code, body["challenges"][0]["score"]["total"]), (200, 4))
        code, body = self.req("POST", url, {"action": "end", "id": c["id"]})
        self.assertIsNotNone(body["challenges"][0]["ended"])
        self.assertIsNotNone(json.loads(self.store.challenges(self.home)[0]["data"])["frozen"], "audit FE2: kept as it was")
        self.store.ingest({"id": self.home, "stamp": 2.0, "name": "Test Valley",     # played on: richer
                           "families": [{"id": 1, "name": "Goth", "lot": 11, "funds": 900_000, "household": True,
                                         "members": ["0000a001", "0000a002"]}], "sims": self.store.hood(self.home)["sims"]})
        got = self.req("GET", url)[1]["challenges"][0]
        self.assertEqual(got["score"]["total"], 4)
        code, body = self.req("POST", url, {"action": "create", "fam": 1, "preset": "advanced", "founder": "0000a001"})
        self.assertEqual((code, len(body["challenges"])), (200, 2))
        code, body = self.req("POST", url, {"action": "delete", "id": c["id"]})
        self.assertEqual([x["data"]["preset"] for x in body["challenges"]], ["advanced"])

    def test_challenges_follow_game_events_and_upgrade(self):
        """v6.77: a v6.76 challenge's hand-kept Shrink count is kept as the item becomes "seen in the game"; what
        the bridge sees (a Shrink visit, a lot left without saving) counts without waiting for a save."""
        import os
        import time
        import bridge
        self.challenge_hood()
        url = f"/api/challenges/{self.home}"
        c = self.req("POST", url, {"action": "create", "fam": 1, "preset": "core", "founder": "0000a001"})[1]["challenges"][0]
        data = c["data"]
        shrink = [i for i in data["items"] if i["label"] == "Sim Shrink visits"][0]
        shrink["kind"], shrink["opts"] = "manual_count", {}         # as v6.76 made it
        data["manual"][shrink["id"]] = 1
        self.store.save_challenge(self.home, c["id"], 1, json.dumps(data))
        c = self.req("GET", url)[1]["challenges"][0]
        it = [i for i in c["data"]["items"] if i["id"] == shrink["id"]][0]
        self.assertEqual((it["kind"], it["opts"]), ("game_event", {"event": "shrink"}))
        self.assertEqual(c["score"]["total"], 6 - 1)
        stored = json.loads(self.store.challenges(self.home)[0]["data"])
        self.assertEqual(stored["items"][[i["id"] for i in stored["items"]].index(shrink["id"])]["kind"], "game_event")
        t = time.time() - 900
        self.store.add_game_events(self.home, [("family:1", t, "shrink", "")])
        self.assertEqual(self.req("GET", url)[1]["challenges"][0]["score"]["total"], 6 - 2)   # same save, new event
        folder = os.path.join(self.store.instances()[0]["path"], bridge.FOLDER)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "session.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"t": t, "event": "lot_loaded"}) + "\n"
                    + json.dumps({"t": t + 5, "event": "lot_ready", "family": 1, "lot": 11, "name": f"{self.CODE}_User00001 - Mortimer"}) + "\n"
                    + json.dumps({"t": t + 400, "event": "hood_loaded"}) + "\n")
        c = self.req("GET", url)[1]["challenges"][0]
        reload = [i for i in c["score"]["items"] if i["label"] == "Sim Shrink visits"]
        self.assertEqual(c["score"]["total"], 6 - 2, "Core has no reload item")
        data = c["data"]
        data["items"].append({"id": "000000ff", "kind": "game_event", "label": "Reloads", "mode": "points", "points": -1,
                              "cap": None, "round": None, "category": None, "on": True, "opts": {"event": "reload"}})
        c = self.req("POST", url, {"action": "save", "id": c["id"], "data": data})[1]["challenges"][0]
        self.assertEqual(c["score"]["total"], 6 - 3, reload)
        self.store.ingest(dict(self.store.hood(self.home), id=self.home, stamp=time.time()))   # a save read after the visit
        self.req("GET", url)
        rows = [r for r in self.store.challenge_rows(self.home) if r["old"] == "reload"]
        self.assertEqual([(r["subject"], r["stamp"], r["new"]) for r in rows], [("family:1", t + 5, "7 min")], "audit FE1: kept")
        os.remove(os.path.join(folder, "session.jsonl"))                                    # the bridge trimmed it
        self.assertEqual(self.req("GET", url)[1]["challenges"][0]["score"]["total"], 6 - 3)

    def test_challenges_keep_the_most_family_friends(self):
        """v6.76: Advanced counts the most family friends held at once; the tracker remembers the highest."""
        self.challenge_hood()
        url = f"/api/challenges/{self.home}"
        c = self.req("POST", url, {"action": "create", "fam": 1, "preset": "advanced", "founder": "0000a001"})[1]["challenges"][0]
        self.assertEqual(c["data"]["friends_max"]["n"], 9)
        self.store.ingest({"id": self.home, "stamp": 2.0, "name": "Test Valley",
                           "families": [{"id": 1, "name": "Goth", "lot": 11, "funds": 150_000, "household": True,
                                         "members": ["0000a001", "0000a002"]}],
                           "sims": [dict(s, family_friends=4) for s in self.store.hood(self.home)["sims"]]})
        c = self.req("GET", url)[1]["challenges"][0]
        self.assertEqual(c["data"]["friends_max"]["n"], 9)
        ff = [i for i in c["score"]["items"] if i["kind"] == "family_friends"][0]
        self.assertEqual(ff["score"], 9 * 0.25)
        stale = dict(c["data"], friends_max={"n": 3, "since": 1.0})   # a page that hadn't seen the higher count yet
        c = self.req("POST", url, {"action": "save", "id": c["id"], "data": stale})[1]["challenges"][0]
        self.assertEqual(c["data"]["friends_max"]["n"], 9)

    def test_a_challenge_edit_keeps_goals_met_since_the_page_loaded(self):
        """Part 9: the page posts the whole challenge it last loaded; a goal a save met since then stays met."""
        self.challenge_hood()
        url = f"/api/challenges/{self.home}"
        self.req("POST", url, {"action": "create", "fam": 1, "preset": "custom", "founder": None})
        self.assertIsNone(self.store.set_goal(self.home, "0000a001", "Get rich", {"kind": "manual"}))
        c = self.req("GET", url)[1]["challenges"][0]
        [goal] = [i for i in c["data"]["items"] if i["kind"] == "sim_goal"]
        self.assertEqual(c["data"]["met"], {})
        self.store.update_challenge(self.home, c["id"], lambda cur, _e: dict(cur, met={goal["id"]: 5.0}))   # a save met it
        stale = dict(c["data"], items=[dict(i, label="Get very rich") if i is goal else i for i in c["data"]["items"]])
        code, body = self.req("POST", url, {"action": "save", "id": c["id"], "data": stale})
        self.assertEqual(code, 200, body)
        self.assertEqual(body["challenges"][0]["data"]["met"], {goal["id"]: 5.0})
        stored = json.loads(self.store.challenges(self.home)[0]["data"])
        self.assertEqual((stored["met"], [i["label"] for i in stored["items"] if i["id"] == goal["id"]]), ({goal["id"]: 5.0}, ["Get very rich"]))
        without = dict(stale, items=[i for i in stale["items"] if i["id"] != goal["id"]])
        self.req("POST", url, {"action": "save", "id": c["id"], "data": without})
        self.assertEqual(json.loads(self.store.challenges(self.home)[0]["data"])["met"], {}, "a removed goal's time goes with it")

    def test_a_households_goals_arent_a_challenge(self):
        """8.37 (interface item 16): goals with no challenge sit in a holder the page can't save, finish or delete,
        and starting a challenge takes them in."""
        self.challenge_hood()
        url = f"/api/challenges/{self.home}"
        self.assertIsNone(self.store.set_goal(self.home, "0000a001", "Get rich", {"kind": "manual"}))
        [h] = self.req("GET", url)[1]["challenges"]
        self.assertEqual(h["data"]["preset"], "goals")
        for action in ("save", "end", "delete"):
            code, body = self.req("POST", url, {"action": action, "id": h["id"], "data": h["data"]})
            self.assertEqual((code, body.get("error")), (400, "Goals are changed on each Sim's page."), action)
        code, body = self.req("POST", url, {"action": "create", "fam": 1, "preset": "core", "founder": "0000a001"})
        self.assertEqual(code, 200, body)
        [c] = body["challenges"]
        self.assertEqual((c["data"]["preset"], [i["label"] for i in c["data"]["items"] if i["kind"] == "sim_goal"]), ("core", ["Get rich"]))
        code, body = self.req("POST", url, {"action": "create", "fam": 1, "preset": "goals", "founder": None})
        self.assertEqual(code, 400)

    def test_challenges_refuse_bad_input(self):
        self.challenge_hood()
        url = f"/api/challenges/{self.home}"
        cid = self.req("POST", url, {"action": "create", "fam": 1, "preset": "custom", "founder": None})[1]["challenges"][0]["id"]
        good = self.req("GET", url)[1]["challenges"][0]["data"]
        many = dict(good, items=[{"id": "%08x" % i, "kind": "manual_count", "label": "x", "mode": "points", "points": 1,
                                  "cap": None, "round": None, "category": None, "on": True, "opts": {}} for i in range(200)])
        for body in [{"action": "zap"}, {"action": "create", "fam": 99, "preset": "core", "founder": None},
                     {"action": "create", "fam": 1, "preset": "pinstar", "founder": None},
                     {"action": "save", "id": cid, "data": "lots"}, {"action": "save", "id": cid, "data": many},
                     {"action": "save", "id": cid, "data": dict(good, fam=2)},
                     {"action": "save", "id": "nope", "data": good}, {"action": "end", "id": 5}]:
            code, _ = self.req("POST", url, body)
            self.assertIn(code, (400, 404), body)
        self.assertEqual(self.req("GET", "/api/challenges/nowhere")[0], 404)
        self.assertEqual(self.req("POST", url, {"action": "delete", "id": cid}, headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.req("GET", url, headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(len(self.req("GET", url)[1]["challenges"]), 1)


if __name__ == "__main__":
    unittest.main()
