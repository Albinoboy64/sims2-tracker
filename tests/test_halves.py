"""(phase 4c item 4) Find the troublemaker by halves: the bookkeeping (halves.py) for every position of the problem
file and for none, and the server's loop through the change set: each round's half set aside, everything back at the
end, on Stop, and with Undo. Temporary folders only; the game is never started."""
import http.client
import json
import math
import os
from unittest import mock

import helpers
from helpers import TempCase

import halves
import server


def search(files, culprit, check=None):
    """Run a whole search with a made-up player: the problem happens while `culprit` is in Downloads."""
    state, rounds = halves.start(files), 0
    while not state["result"]:
        state = dict(state, aside=halves.next_half(state))
        if check:
            check(state)
        state = halves.answer(state, culprit is None or culprit not in state["aside"])   # None: not in Downloads at all
        rounds += 1
        assert rounds < 100
    return state, rounds


class Bookkeeping(TempCase):
    def test_every_position_and_none(self):
        for n in range(1, 40):
            files = [f"f{k:02}.package" for k in range(n)]
            most = math.ceil(math.log2(n)) + 1 if n > 1 else 1
            for culprit in files + [None]:
                state, rounds = search(files, culprit, lambda s: self.assertTrue(s["aside"]))
                if culprit is None:
                    self.assertEqual(state["result"], "not_here")
                else:
                    self.assertEqual((state["result"], state["suspects"]), ("found", [culprit]))
                self.assertLessEqual(rounds, most, (n, culprit))

    def test_public_and_refusals(self):
        state = halves.start(["b.package", "A.package", "b.package", 3], left_out=2, scope="new")
        self.assertEqual(state["suspects"], ["A.package", "b.package"])
        got = halves.public(state)
        self.assertEqual((got["suspects"], got["left_out"], got["rounds_left"], got["file"]), (2, 2, 2, None))
        self.assertIsNone(halves.public(None))
        with self.assertRaises(ValueError):
            halves.answer(state, True)


class Loop(TempCase):
    def setUp(self):
        super().setUp()
        self.httpd = self.start_server()
        self.port = self.httpd.server_address[1]
        self.app = self.httpd.app
        self.downloads = os.path.join(self.game, "Downloads")
        self.files = {}
        for k in range(6):
            rel = os.path.join("sub" if k % 2 else "", f"item{k}.package")
            self.files[rel] = helpers.package(os.path.join(self.downloads, rel),
                                              [(helpers.T["BHAV"], 0x7FD46CD0, 0x1000 + k, helpers.bhav(f"x{k}"), False)])
        p = mock.patch.object(server, "game_start_time", lambda: None)
        p.start()
        self.addCleanup(p.stop)

    def call(self, body):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        c.request("POST", "/api/halves", json.dumps({"instance": self.inst, **body}), {"Content-Type": "application/json"})
        r = c.getresponse()
        out = (r.status, json.loads(r.read() or b"null"))
        c.close()
        return out

    def present(self):
        return {rel for rel, p in self.files.items() if os.path.isfile(p)}

    def test_finds_the_file_and_puts_everything_back(self):
        culprit = os.path.join("sub", "item3.package")
        code, got = self.call({"action": "start"})
        self.assertEqual(code, 200, got)
        self.assertEqual(got["halves"]["suspects"], 6)
        rounds = 0
        while not got["halves"]["result"]:
            self.assertEqual(len(self.present()), 6 - got["halves"]["aside"])
            code, got = self.call({"action": "answer", "still": culprit in self.present()})
            self.assertEqual(code, 200, got)
            rounds += 1
        self.assertEqual((got["halves"]["result"], got["halves"]["file"]), ("found", culprit))
        self.assertLessEqual(rounds, 4)
        self.assertEqual(self.present(), set(self.files))
        self.assertIsNone(self.app.changes.status(self.inst))
        self.assertEqual(self.call({"action": "status"})[1]["halves"]["file"], culprit)
        self.assertIsNone(self.call({"action": "stop"})[1]["halves"])
        self.assertIsNone(self.call({"action": "status"})[1]["halves"])

    def test_stop_puts_everything_back(self):
        self.call({"action": "start"})
        self.assertEqual(len(self.present()), 3)
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        c.request("GET", f"/api/mods?instance={self.inst}")
        st = json.loads(c.getresponse().read())
        self.assertTrue(st["searching"])
        self.assertFalse(st["ask"])   # "Did everything work?" never asks about a round: It works would empty the half
        c.request("POST", "/api/mods", json.dumps({"instance": self.inst, "action": "confirm"}), {"Content-Type": "application/json"})
        r = c.getresponse()
        self.assertEqual(r.status, 409)
        r.read()
        c.close()
        self.assertEqual(len(self.present()), 3)
        code, got = self.call({"action": "stop"})
        self.assertEqual(code, 200)
        self.assertEqual(self.present(), set(self.files))
        self.assertIsNone(self.app.changes.status(self.inst))

    def test_refusals(self):
        self.assertEqual(self.call({"action": "answer", "still": True})[0], 400)   # no search
        self.assertEqual(self.call({"action": "nope"})[0], 400)
        self.assertEqual(self.call({"action": "start", "scope": "new"})[0], 409)   # no good session known yet
        with mock.patch.object(server, "game_start_time", lambda: 1.0):
            self.assertEqual(self.call({"action": "start"})[0], 409)
        self.assertEqual(self.present(), set(self.files))
        self.app.changes.put_aside(self.inst, self.downloads, ["item0.package"], "the player's own")
        code, got = self.call({"action": "start"})
        self.assertEqual(code, 409)
        self.assertIn("other changes", got["error"])

    def test_nothing_else_changes_downloads_during_a_round(self):
        """2373: Set aside and Load last went into the round's own set, and were undone unsaid at the next answer."""
        self.call({"action": "start"})
        left = self.present()
        rel = sorted(left)[0]
        for path, body in (("/api/mods", {"action": "aside", "files": [rel]}), ("/api/mods", {"action": "load_last", "file": rel, "others": [rel]}),
                           ("/api/ccarchive", {"action": "archive_restore", "id": "x"})):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
            c.request("POST", path, json.dumps({"instance": self.inst, **body}), {"Content-Type": "application/json"})
            r = c.getresponse()
            got = json.loads(r.read())
            c.close()
            self.assertEqual(r.status, 409, (body, got))
            self.assertIn("finding the problem file", got["error"])
        self.assertEqual(self.present(), left)
        self.assertEqual(self.call({"action": "stop"})[0], 200)

    def test_undo_elsewhere_ends_the_round(self):
        self.call({"action": "start"})
        self.app.changes.undo(self.inst)
        code, got = self.call({"action": "answer", "still": True})
        self.assertEqual(code, 409)
        self.assertIsNone(got["halves"])
        self.assertEqual(self.present(), set(self.files))

    def test_files_a_neighbourhood_uses_are_left_out(self):
        used = {os.path.join("sub", "item1.package"): {"sims": [("Pleasantview", "Bella")], "lots": []}}
        with mock.patch.object(server.ccdeps, "dependents", return_value=used), \
                mock.patch.object(server.ccdeps, "downloads_index", return_value={"parts": {(1, 1): ["x"]}, "objects": {}}):
            code, got = self.call({"action": "start"})
        self.assertEqual((got["halves"]["suspects"], got["halves"]["left_out"]), (5, 1))
        self.assertIn(os.path.join("sub", "item1.package"), self.present())
        self.call({"action": "stop"})
        self.assertFalse(got["halves"]["used"])

    def test_files_a_neighbourhood_uses_searched_when_asked(self):
        """(4c follow-up) The page's "Also search files your neighbourhoods use": nothing is left out, and the
        round says so, so the page can warn not to save."""
        used = {os.path.join("sub", "item1.package"): {"sims": [("Pleasantview", "Bella")], "lots": []}}
        with mock.patch.object(server.ccdeps, "dependents", return_value=used) as dep:
            code, got = self.call({"action": "start", "include_used": True})
        self.assertEqual(code, 200)
        dep.assert_not_called()
        self.assertEqual((got["halves"]["suspects"], got["halves"]["left_out"], got["halves"]["used"]), (6, 0, True))
        self.call({"action": "stop"})
        self.assertEqual(self.present(), set(self.files))
