"""(phase 4c) The one gate and the breaking-point gauge in the tracker's server: the measured reading's words, the
gauge with what's added, the archive's report, and the check before play from the game starting to closing."""
import http.client
import json
import os
import time
from unittest import mock

from helpers import TempCase

import gamegate
import pkgwrite
import playcheck
import server
from test_texshrink import levels_for, txtr_bytes


class GateServer(TempCase):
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
            self.app.before_play(program)
            warn = self.app.preplay_warnings()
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
        with mock.patch.object(server.face3d, "install_for", return_value=root):
            code, got = self.call("GET", f"/api/memorypeak?instance={self.inst}&since=1")
        self.assertEqual(code, 200)
        self.assertEqual(got["since"]["count"], 1)
        self.assertIn("about 5 MB, which barely moves", got["since"]["gate"]["gauge"]["line"])
