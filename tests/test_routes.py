"""Audit S1: every route the server answers, in one table. Its own page gets an answer (never a crash); another
website gets "forbidden"; a neighbourhood the tracker doesn't know is "not found"; a body that isn't what the page
sends is refused. A new route added to server.py must be added here too (the last test checks)."""
import http.client
import json
import re

from helpers import TempCase

import server

UNKNOWN = "9~X999"
GET_ROUTES = ["/api/ccarchive", "/api/ccscan", "/api/ccscan/item", "/api/ccsources", "/api/ccsources/pictures", "/api/gamechanges", "/api/games",
              "/api/health", "/api/memorypeak", "/api/hoods", "/api/live", "/api/mods", "/api/mods/pending", "/api/options", "/api/phone",
              "/api/phone/qr.svg", "/api/ping", "/api/changes", "/api/progress", "/api/search?q=Ann", "/api/stability", "/api/status", "/api/uiprefs", "/api/update",
              "/api/versions", "/whats_new.js", "/favicon.ico", "/"]
HOOD_GETS = ["/api/cc/{h}", "/api/challenges/{h}", "/api/export/{h}.xlsx", "/api/face/{h}/0000a001.jpg", "/api/hood/{h}",
             "/api/hood/{h}/stamp", "/api/hood/{h}/history", "/api/hood/{h}/image.png", "/api/hood/{h}/health",
             "/api/hood/{h}/stats", "/api/hood/{h}/backups", "/api/hood/{h}/healthline", "/api/hood/{h}/firstborn", "/api/hood/{h}/lot/1/story",
             "/api/hood/{h}/lot/1.jpg", "/api/hood/{h}/lot/1/above.png", "/api/hood/{h}/map",
             "/api/pic/{h}/snapshot_00000001_00000002.jpg", "/api/face3d/{h}/0000a001.json"]
# POST routes given an empty body. Left out: /api/shortcuts (makes real Desktop shortcuts), /api/rescan (starts a
# search of this PC's folders), /api/quit (closes the server), /api/phone (opens a port to the home network) and
# /api/game/focus (can move focus between windows on this desktop).
POST_ROUTES = ["/api/backup-settings", "/api/ccarchive", "/api/ccscan", "/api/ccsources", "/api/ccupdate", "/api/clientlog",
               "/api/gamemods", "/api/games", "/api/gate", "/api/halves", "/api/report", "/api/shrink", "/api/helpdetails", "/api/mods", "/api/mods/order", "/api/movedsaves", "/api/oldcopies", "/api/stability", "/api/uiprefs", "/api/update", "/api/versions",
               "/api/locations/999999"]
POST_NOT_SENT = {"/api/shortcuts", "/api/rescan", "/api/quit", "/api/phone", "/api/locations/add", "/api/game/focus"}
HOOD_POSTS = ["/api/notes/{h}", "/api/looks/{h}", "/api/goal/{h}", "/api/journal/{h}", "/api/prefs/{h}", "/api/rotation/{h}",
              "/api/backup/{h}", "/api/challenges/{h}", "/api/hood/{h}/firstborn", "/api/roundfind/{h}",
              "/api/import/{h}"]
CROSS_SITE = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "cors", "Sec-Fetch-Dest": "empty"}


class RouteTable(TempCase):
    def setUp(self):
        super().setUp()
        self.httpd = self.start_server()
        self.port = self.httpd.server_address[1]

    def req(self, method, path, body=None, headers=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": f"127.0.0.1:{self.port}"}
        if body is not None or raw is not None:
            h["Content-Type"] = "application/json"
        h.update(headers or {})
        c.request(method, path, body=raw if raw is not None else (None if body is None else json.dumps(body)), headers=h)
        r = c.getresponse()
        r.read()
        c.close()
        return r.status

    def test_its_own_page_always_gets_an_answer(self):
        for path in GET_ROUTES:
            with self.subTest(path=path):
                self.assertNotIn(self.req("GET", path), (403, 500))
        for path in POST_ROUTES:
            with self.subTest(path=path):
                self.assertIn(self.req("POST", path, {}), (200, 400, 404, 409))
        self.opened.clear()   # the pickers the routes above may have asked for are this test's own

    def test_a_page_error_in_the_log_names_its_own_file(self):
        """(8.34) tracker.log said where a page error happened as a line of the put-together page (":4268:13"); since
        the page is in parts (8.32) that line is in page/table.js, and the log now says so."""
        import pagefiles
        page = pagefiles.page_text(server.HERE)
        line = page[:page.index("function clientLog(")].count("\n") + 1
        part = pagefiles.where(server.HERE, line).rsplit(" line ", 1)
        stack = f"Error: x\n    at clientLog (http://127.0.0.1:{self.port}/:{line}:12)"
        with self.assertLogs("tracker", "WARNING") as got:
            self.assertEqual(self.req("POST", "/api/clientlog", {"where": "page", "message": "x", "stack": stack}), 200)
        self.assertEqual(part[0], "page/table.js")
        self.assertIn(f"at clientLog (page/table.js:{part[1]}:12)", "\n".join(got.output))

    def test_another_website_is_refused_everywhere(self):
        for path in GET_ROUTES[:-2] + [p.format(h=self.home) for p in HOOD_GETS]:   # the page itself and its icon are public
            with self.subTest(path=path):
                self.assertEqual(self.req("GET", path, headers=CROSS_SITE), 403)
        for path in POST_ROUTES + sorted(POST_NOT_SENT) + [p.format(h=self.home) for p in HOOD_POSTS]:
            with self.subTest(path=path):
                self.assertEqual(self.req("POST", path, {}, headers=CROSS_SITE), 403)

    def test_a_refusal_is_read_before_the_connection_closes(self):
        """(Phase 7, 20 Dec 2026) A request refused before its body was read had the connection closed with the body
        still unread, and Windows then resets it: the refusal could be lost before it was read (the shuffled run
        failed on it). The body is read and thrown away first (up to a limit); the connection still closes."""
        body = json.dumps({"pad": "x" * 200_000})
        for _ in range(5):
            self.assertEqual(self.req("POST", "/api/versions", raw=body, headers=CROSS_SITE), 403)
        import io
        from unittest import mock
        h = server.Handler.__new__(server.Handler)
        for headers, data, left in (({"Content-Length": "5"}, b"hello", b""), ({"Content-Length": "5"}, b"hello, more", b", more"),
                                    ({"Content-Length": str(server.Handler.DRAIN_MAX + 1)}, b"big", b"big"),
                                    ({"Content-Length": "5", "Transfer-Encoding": "chunked"}, b"hello", b"hello"),
                                    ({"Content-Length": "x"}, b"hello", b"hello")):
            h.headers, h.rfile, h.connection, h._reading_body = headers, io.BytesIO(data), mock.Mock(), True
            h._drain_body()
            self.assertEqual((h.rfile.read(), h._reading_body), (left, False), headers)

    def test_an_unknown_neighbourhood_is_not_found(self):
        for path in HOOD_GETS:
            with self.subTest(path=path):
                self.assertEqual(self.req("GET", path.format(h=UNKNOWN)), 404)
        for path in HOOD_POSTS:
            with self.subTest(path=path):
                self.assertEqual(self.req("POST", path.format(h=UNKNOWN), {"text": "x", "action": "create"}), 404)

    def test_a_body_that_isnt_what_the_page_sends_is_refused(self):
        for path in POST_ROUTES + [p.format(h=self.home) for p in HOOD_POSTS]:
            for raw in (b"[1, 2]", b"not json", b'"text"'):
                with self.subTest(path=path, raw=raw):
                    self.assertEqual(self.req("POST", path, raw=raw), 400)

    def test_a_note_put_back_keeps_its_date(self):
        """I-PG5: Undo after deleting a note sends its own date; a date to come, or one that isn't a number, is refused."""
        import time
        from helpers import sim
        fams = [{"id": 1, "name": "Roseland", "lot": 11, "funds": 900, "household": True, "members": ["0000a001"], "lot_saved": None, "area": ""}]
        self.store.ingest({"id": self.home, "stamp": time.time(), "name": "Test Valley", "families": fams, "sims": [sim(guid="0000a001")], "rels": []})
        path = f"/api/journal/{self.home}"
        for bad in (time.time() + 3600, True, "yesterday", -5, float("inf")):
            with self.subTest(created=bad):
                raw = json.dumps({"subject": "0000a001", "text": "x", "created": bad}).replace("Infinity", "1e999")
                self.assertEqual(self.req("POST", path, raw=raw.encode()), 400)
        self.assertEqual(self.req("POST", path, {"subject": "0000a001", "text": "put back", "created": 1700000000.5}), 200)
        self.assertEqual([n["created"] for n in self.store.journal(self.home)["0000a001"] if n["text"] == "put back"], [1700000000.5])

    def test_a_note_changed_elsewhere_meanwhile_isnt_written_over(self):
        """2385: an edit begun before the note was changed on the phone took its place without a word."""
        import time
        from helpers import sim
        fams = [{"id": 1, "name": "Roseland", "lot": 11, "funds": 900, "household": True, "members": ["0000a001"], "lot_saved": None, "area": ""}]
        self.store.ingest({"id": self.home, "stamp": time.time(), "name": "Test Valley", "families": fams, "sims": [sim(guid="0000a001")], "rels": []})
        path = f"/api/journal/{self.home}"
        note = lambda: self.store.journal(self.home)["0000a001"][0]   # noqa: E731
        self.assertEqual(self.req("POST", path, {"subject": "0000a001", "text": "first"}), 200)
        began = note()["updated"]
        self.assertEqual(self.req("POST", path, {"subject": "0000a001", "id": note()["id"], "text": "from the phone"}), 200)
        self.assertEqual(self.req("POST", path, {"subject": "0000a001", "id": note()["id"], "text": "mine", "since": began}), 409)
        self.assertEqual(note()["text"], "from the phone")
        self.assertEqual(self.req("POST", path, {"subject": "0000a001", "id": note()["id"], "text": "mine", "since": note()["updated"]}), 200)
        self.assertEqual(note()["text"], "mine")
        for bad in ("now", True, [1]):
            self.assertEqual(self.req("POST", path, {"subject": "0000a001", "id": note()["id"], "text": "x", "since": bad}), 400)

    def test_every_route_in_the_server_is_in_this_table(self):
        with open(server.__file__, encoding="utf-8") as f:
            src = f.read()
        get_src = src[src.index("    def do_GET(self):"):src.index("    def do_POST(self):")]
        post_src = src[src.index("    def do_POST(self):"):]
        listed_get = {p.split("?")[0] for p in GET_ROUTES}
        for path in re.findall(r'path == "(/[^"]*)"', get_src):
            self.assertIn(path, listed_get, f"GET {path} isn't in the route table")
        for path in re.findall(r'path == "(/[^"]*)"', post_src[:post_src.find("\n    def ", 10)]):
            self.assertIn(path, set(POST_ROUTES) | POST_NOT_SENT, f"POST {path} isn't in the route table")
