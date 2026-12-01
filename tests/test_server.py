"""The tracker's web server: only its own page may use it, and bad requests are refused."""
import http.client
import json
import threading
import unittest

from helpers import TempCase

import hoodversions
import server


class ServerTests(TempCase):
    def setUp(self):
        super().setUp()
        watcher = server.Watcher(self.store, self.data, [])   # not started: no scanning
        watcher.versions = hoodversions.Manager(self.store, self.data, watcher, lambda: False)
        server.Handler.store, server.Handler.watcher = self.store, watcher
        self.httpd = server.Server(("127.0.0.1", 0), server.Handler)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        super().tearDown()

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

    def test_ping(self):
        code, body = self.req("GET", "/api/ping")
        self.assertEqual((code, body["app"]), (200, "sims2-tracker"))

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

    def test_deleting_a_backup_that_isnt_there(self):
        code, _ = self.req("POST", "/api/versions", {"action": "delete_backup", "key": self.home, "backup": "nope.zip"})
        self.assertEqual(code, 404)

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
        self.assertEqual(set(body["space"]), {"backups", "versions", "free"})


if __name__ == "__main__":
    unittest.main()
