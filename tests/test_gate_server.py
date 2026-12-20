"""(phase 4c) The one gate and the breaking-point gauge in the tracker's server: the measured reading's words, the
gauge with what's added, the archive's report, and the check before play from the game starting to closing."""
import http.client
import json
import os
import time
from unittest import mock

import helpers
from helpers import TempCase

import gamegate
import pkgwrite
import playcheck
import server
from test_texshrink import levels_for, txtr_bytes


class ServerCase(TempCase):
    def setUp(self):
        super().setUp()
        self.httpd = self.start_server()
        self.port = self.httpd.server_address[1]
        self.app = self.httpd.app

    def call(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json"})
        r = c.getresponse()
        out = (r.status, json.loads(r.read() or b"null"))
        c.close()
        return out


class GateServer(ServerCase):
    def test_material_detail_advice_corrected(self):
        """r9: only textures with smaller sizes and power-of-two sides shrink at Medium; the old words said all."""
        w = server.memory_warning(3800, 4096)
        self.assertIn("power-of-two sides", w)
        self.assertIn("keep full size", w)
        self.assertNotIn("(textures then take about a quarter", w)

    def test_peak_keeps_the_measured_reading(self):
        root = os.path.join(self.tmp, "install")
        self.store.set_setting(server.memory_peak_key(root), {"mb": 3000, "limit_mb": 4096, "start": 1, "seen": 2})
        p = server.memory_peak(self.store, root)
        self.assertIn("reached 73% of its memory", p["line"])
        self.assertFalse(p["near"])
        self.assertIsNone(p["warn"])

    def test_memorypeak_gauge_with_what_is_added(self):
        root = os.path.join(self.tmp, "install")
        self.store.set_setting(server.memory_peak_key(root), {"mb": 3600, "limit_mb": 4096, "start": 1, "seen": 2})
        with mock.patch.object(server.face3d, "install_for", return_value=root):
            code, got = self.call("GET", f"/api/memorypeak?instance={self.inst}&adds={300 << 20}&medium={100 << 20}")
        self.assertEqual(code, 200)
        self.assertTrue(got["gauge"]["near"])
        self.assertIn("about 95% of its memory", got["gauge"]["line"])
        code, _ = self.call("GET", f"/api/memorypeak?instance={self.inst}&adds=lots")
        self.assertEqual(code, 400)

    def test_gate_route_refusals(self):
        self.assertEqual(self.call("POST", "/api/gate", {})[0], 400)
        self.assertEqual(self.call("POST", "/api/gate", {"instance": self.inst, "route": "archive", "id": "nope"})[0], 404)

    def test_gate_for_counts_only_new_parts(self):
        d = os.path.join(self.tmp, "pk")
        os.makedirs(d)
        tex = (gamegate.T_TXTR, 0x1C050000, 1, 0, txtr_bytes("t_txtr", 1024, 1024, 8, levels_for(8, 1024)))
        for n in ("old.package", "new.package"):
            with open(os.path.join(d, n), "wb") as f:
                f.write(pkgwrite.package_bytes([tex]))
        h = server.Handler.__new__(server.Handler)
        h.server = self.httpd
        fresh = h._gate_for(self.inst, "update", [("new.package", os.path.join(d, "new.package"))])
        same = h._gate_for(self.inst, "update", [("new.package", os.path.join(d, "new.package"))], [os.path.join(d, "old.package")])
        self.assertGreater(fresh["cost"]["textures"], 1 << 20)
        self.assertEqual(same["cost"]["textures"], 0, "an update of the same texture adds nothing")

    def test_check_before_play_from_start_to_close(self):
        root = os.path.join(self.tmp, "install")
        downloads = os.path.join(self.game, "Downloads")
        os.makedirs(downloads, exist_ok=True)
        program = os.path.join(root, "TSBin", "Sims2.exe")
        with mock.patch.object(server.stability, "game_root", return_value=root), \
                mock.patch.object(server.face3d, "install_for", return_value=root), \
                mock.patch.object(server.gamemods, "install_kind", return_value="ultimate"):
            self.app.before_play(program)   # no good session yet: nothing to compare with
            self.assertEqual(self.app.preplay, {})
            start = time.time() - 120
            self.app.after_play(start, program, time.time() - 60)
            self.assertIsNotNone(playcheck.last_good(self.store, root))
            with open(os.path.join(downloads, "new.package"), "wb") as f:
                f.write(b"DBPF" + bytes(40))   # damaged: the game won't open it
            now = round(time.time())   # (Sitting A, 16 Dec) the game just started has replaced the peak: the last one's is used
            self.store.set_setting(server.memory_peak_key(root), {"start": now, "mb": 234, "limit_mb": 4096, "seen": now,
                                                                  "last": {"start": now - 600, "mb": 1020, "limit_mb": 4096, "seen": now - 300}})
            self.app.before_play(program, now)
            warn = self.app.preplay_warnings()
            self.assertEqual(warn[0]["gate"]["gauge"]["mb"], 1020, warn[0]["gate"]["gauge"])
            self.assertEqual(warn[0]["advice"], playcheck.EMPTIED, "the game can empty a package it can't read")
            self.assertEqual(len(warn), 1)
            self.assertEqual(warn[0]["files"], ["new.package"])
            code, got = self.call("GET", "/api/changes")
            self.assertEqual(got["preplay"][0]["instance"], self.inst)
            self.app.after_play(time.time() - 30, program, time.time())   # a good session answers it
            self.assertEqual(self.app.preplay_warnings(), [])

    def test_since_the_last_session(self):
        """The Downloads check and Game stability: what arrived since the measured session, through the gate."""
        root = os.path.join(self.tmp, "install")
        downloads = os.path.join(self.game, "Downloads")
        os.makedirs(downloads, exist_ok=True)
        start = time.time() - 3600
        self.store.set_setting(server.memory_peak_key(root), {"mb": 3000, "limit_mb": 4096, "start": round(start), "seen": round(start) + 60})
        tex = (gamegate.T_TXTR, 0x1C050000, 1, 0, txtr_bytes("t_txtr", 2048, 2048, 8, levels_for(8, 2048)))
        with open(os.path.join(downloads, "new.package"), "wb") as f:
            f.write(pkgwrite.package_bytes([tex]))
        with mock.patch.object(server.face3d, "install_for", return_value=root), \
                mock.patch.object(self.app, "game_open", return_value=False):   # (not the real PC's game, which may be running)
            code, got = self.call("GET", f"/api/memorypeak?instance={self.inst}&since=1")
        self.assertEqual(code, 200)
        self.assertEqual(got["since"]["count"], 1)
        self.assertIn("about 5 MB, which barely moves", got["since"]["gate"]["gauge"]["line"])


class MakeSmaller(ServerCase):
    """(phase 4c item 3) Make smaller in the Downloads check: switched off until a shrunk texture has been tested in
    the game, and then a copy with smaller textures goes in through the change set, the original kept, with Undo."""

    def setUp(self):
        super().setUp()
        self.downloads = os.path.join(self.game, "Downloads")
        os.makedirs(self.downloads, exist_ok=True)
        self.path = os.path.join(self.downloads, "odd.package")
        # 1,000 by 1,000 with no smaller sizes: Material Detail can't shrink it
        raw = pkgwrite.package_bytes([(0x1C4A276C, 0x1C050000, 1, 0, txtr_bytes("odd_txtr", 1000, 1000, 8,
                                                                              levels_for(8, 1000, 1000, count=1)))])
        with open(self.path, "wb") as f:
            f.write(raw)
        self.raw = raw
        p = mock.patch.object(server, "game_start_time", lambda: None)
        p.start()
        self.addCleanup(p.stop)

    def test_switched_on_after_its_game_test(self):
        self.assertTrue(gamegate.SHRINK_IN_GAME, "Sitting A, 16 Dec 2026")

    @mock.patch.object(gamegate, "SHRINK_IN_GAME", False)
    def test_off_plans_only(self):
        code, st = self.call("GET", f"/api/ccscan?instance={self.inst}")
        self.assertEqual(code, 200)
        self.assertNotIn("shrink", st)   # the page shows no Make smaller
        code, got = self.call("POST", "/api/shrink", {"instance": self.inst, "file": "odd.package"})
        self.assertEqual(code, 200)
        self.assertFalse(got["on"])
        t = got["plan"]["textures"][0]
        self.assertEqual((t["new_width"], t["new_height"], t["why"]), (1024, 1024, "odd"))
        code, got = self.call("POST", "/api/shrink", {"instance": self.inst, "file": "odd.package", "go": True})
        self.assertEqual(code, 409)
        self.assertIn("waits for its test in the game", got["error"])
        with open(self.path, "rb") as f:
            self.assertEqual(f.read(), self.raw)
        self.assertIsNone(self.app.changes.status(self.inst))
        for bad in ({}, {"instance": self.inst}, {"instance": self.inst, "file": "../x.package"},
                    {"instance": self.inst, "file": "gone.package"}):
            self.assertEqual(self.call("POST", "/api/shrink", bad)[0], 400)

    def test_a_changed_texture_outside_the_written_rules_goes_nowhere(self):
        """(owner, 20 Dec) What the shrink changed is held to the rules for files the tracker writes: a 32-bit texture
        (as texshrink wrote before 8.28) is refused, and Downloads is as it was."""
        import texshrink

        def old_way(src, dst, **_):
            with open(dst, "wb") as f:
                f.write(pkgwrite.package_bytes([(0x1C4A276C, 0x1C050000, 1, 0, txtr_bytes("odd_txtr", 1024, 1024, 1, levels_for(1, 1024)))]))
            return {"textures": [{"name": "odd_txtr"}], "bytes_before": 0, "bytes_after": 0, "skipped": []}
        with mock.patch.object(gamegate, "SHRINK_IN_GAME", True), mock.patch.object(texshrink, "shrink", old_way):
            code, got = self.call("POST", "/api/shrink", {"instance": self.inst, "file": "odd.package", "go": True})
        self.assertEqual(code, 400, got)
        self.assertIn("isn't in DXT1 or DXT5", got["error"])
        with open(self.path, "rb") as f:
            self.assertEqual(f.read(), self.raw)
        self.assertIsNone(self.app.changes.status(self.inst))

    def test_on_puts_in_a_smaller_copy_with_undo(self):
        with mock.patch.object(gamegate, "SHRINK_IN_GAME", True):
            self.assertTrue(self.call("GET", f"/api/ccscan?instance={self.inst}")[1]["shrink"])
            with mock.patch.object(server, "game_start_time", lambda: time.time() - 60):
                code, _ = self.call("POST", "/api/shrink", {"instance": self.inst, "file": "odd.package", "go": True})
            self.assertEqual(code, 409)   # the game is open: nothing changes
            code, got = self.call("POST", "/api/shrink", {"instance": self.inst, "file": "odd.package", "go": True})
        self.assertEqual(code, 200, got)
        self.assertTrue(got["done"])
        facts = gamegate.inspect_file(self.path)
        self.assertEqual([(t["w"], t["h"], t["levels"]) for t in facts["textures"]], [(1024, 1024, 11)])
        self.assertEqual(gamegate.written_problems(facts), [])
        incoming = os.path.join(self.app.watcher.data_dir, "Custom Content Changes", "_incoming")
        helpers.wait_for(lambda: not os.listdir(incoming), "the working copy removed")
        self.app.changes.undo(self.inst)
        with open(self.path, "rb") as f:
            self.assertEqual(f.read(), self.raw)
