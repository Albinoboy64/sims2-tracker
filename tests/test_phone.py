"""v6.36: the phone view (phone.py). It only shows things, only with its key, only to the home network.
These tests keep it on this PC (127.0.0.1), so Windows never asks about the firewall."""
import http.client
import json
import time
import unittest

from helpers import TempCase
from test_history import sim

import phone
import server


class AddressTests(unittest.TestCase):
    def test_only_home_networks(self):
        for a in ("192.168.1.20", "10.0.0.5", "172.16.4.1", "169.254.3.3", "127.0.0.1", "fe80::1", "::ffff:192.168.0.2"):
            self.assertTrue(phone.home_network(a), a)
        for a in ("8.8.8.8", "1.1.1.1", "203.0.113.9", "2001:4860::1", "0.0.0.0", "224.0.0.1", "nonsense"):
            self.assertFalse(phone.home_network(a), a)

    def test_keys_are_easy_to_type(self):
        k = phone.new_key()
        self.assertRegex(k, phone.KEY_RE)
        self.assertFalse(set(k) & set("01ilo"))
        self.assertNotEqual(k, phone.new_key())


class PhoneTests(TempCase):
    def setUp(self):
        super().setUp()
        t = time.time()
        s = sim(guid="0000a001", first="Arthur", last="Roseland", household="Roseland", age="Teen", age_days_left=2)
        fams = [{"id": 1, "name": "Roseland", "lot": 11, "funds": 900, "household": True, "members": ["0000a001"], "lot_saved": None, "area": ""}]
        self.store.ingest({"id": self.home, "stamp": t, "name": "Test Valley", "families": fams, "sims": [s], "rels": []})
        self.store.ingest({"id": self.home, "stamp": t + 5, "name": "Test Valley", "families": fams, "sims": [dict(s, age="Adult")], "rels": []})
        self.store.add_note(self.home, "0000a001", "A private note")
        self.contacts = []
        self.ph = phone.Phone(self.store, contact=lambda: self.contacts.append(1), page=server.phone_page, host="127.0.0.1")
        self.assertTrue(self.ph.start())
        self.port = self.ph.server.server_address[1]

    def tearDown(self):
        self.ph.stop()
        super().tearDown()

    def get(self, path, method="GET", host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, headers={"Host": host or f"127.0.0.1:{self.port}"})
        r = c.getresponse()
        body = r.read()
        c.close()
        return r.status, body, r

    def test_the_page_and_data_with_the_key(self):
        k = self.ph.key
        code, body, r = self.get(f"/{k}/")
        self.assertEqual(code, 200)
        self.assertIn(b"Sims 2 Tracker", body)
        self.assertIn("script-src 'self' 'sha256-", r.getheader("Content-Security-Policy"))
        code, body, _ = self.get(f"/{k}/api/hoods")
        self.assertEqual(json.loads(body)["hoods"], [{"id": self.home, "name": "Test Valley"}])
        code, body, _ = self.get(f"/{k}/api/hood/{self.home.replace('~', '%7E')}")
        d = json.loads(body)
        arthur = d["families"][0]["members"][0]
        self.assertEqual((arthur["first"], arthur["age"]), ("Arthur", "Adult"))
        self.assertNotIn("notes", d)
        self.assertNotIn("A private note", body.decode())
        self.assertIn(("Arthur Roseland", "Life stage"), {(c["who"], c["what"]) for c in d["changes"]})
        self.assertTrue(self.contacts, "a phone looking keeps the tracker from closing for lack of a window")

    def test_a_hidden_game_folder_isnt_shown(self):
        """v6.48: neighborhoods of a game folder hidden in Settings stay off the phone too, as on the PC."""
        k = self.ph.key
        with self.store.lock, self.store.conn:
            self.store.conn.execute("UPDATE instances SET hidden=1 WHERE id=?", (self.inst,))
        self.assertEqual(json.loads(self.get(f"/{k}/api/hoods")[1])["hoods"], [])
        self.assertEqual(self.get(f"/{k}/api/hood/{self.home.replace('~', '%7E')}")[0], 404)

    def test_wrong_keys_and_other_requests_are_refused(self):
        k = self.ph.key
        self.assertEqual(self.get("/")[0], 404)
        self.assertEqual(self.get("/abcdefghjkmn/")[0], 404)
        self.assertEqual(self.get(f"/{k}/api/hood/1~N999")[0], 404)
        self.assertEqual(self.get(f"/{k}/face/{self.home}/0000a001.jpg")[0], 404)   # no picture: nothing else is served
        self.assertEqual(self.get(f"/{k}/../tracker.db")[0], 404)
        self.assertEqual(self.get(f"/{k}/api/hoods", method="POST")[0], 405)
        self.assertEqual(self.get(f"/{k}/api/hoods", host="evil.example")[0], 403)    # a website borrowing a name

    def test_too_many_wrong_keys_and_the_device_is_refused(self):
        for _ in range(phone.MAX_BAD):
            self.get("/abcdefghjkmn/")
        self.assertEqual(self.get(f"/{self.ph.key}/")[0], 403)

    def test_a_new_key_stops_the_old_address(self):
        old = self.ph.key
        self.ph.new_key()
        self.assertNotEqual(self.ph.key, old)
        self.assertEqual(self.get(f"/{old}/")[0], 404)
        self.assertEqual(self.get(f"/{self.ph.key}/")[0], 200)

    def test_status_links(self):
        st = self.ph.status()
        self.assertTrue(st["on"])
        self.assertTrue(all(u.endswith(f":{self.port}/{self.ph.key}/") for u in st["links"]))
        self.ph.stop()
        self.assertEqual(self.ph.status(), {"on": False, "port": None, "error": None, "links": []})


class SettingsRouteTests(TempCase):
    def setUp(self):
        super().setUp()
        self.httpd = self.start_server()
        self.port = self.httpd.server_address[1]
        self.phone = self.httpd.app.phone = phone.Phone(self.store, page=server.phone_page, host="127.0.0.1")
        self.addCleanup(self.phone.stop)

    def req(self, method, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"}
        c.request(method, "/api/phone", body=None if body is None else json.dumps(body), headers=h)
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        return r.status, data

    def test_on_off_and_a_new_key(self):
        self.assertFalse(self.req("GET")[1]["on"])
        code, st = self.req("POST", {"on": True})
        self.assertTrue(st["on"])
        self.assertTrue(self.store.setting("phone_on"))
        key = self.phone.key
        self.req("POST", {"new_key": True})
        self.assertNotEqual(self.phone.key, key)
        self.assertFalse(self.req("POST", {"on": False})[1]["on"])
        self.assertEqual(self.req("POST", {"on": "yes"})[0], 400)

    def test_a_qr_code_of_the_link_only_while_on(self):
        """v6.53: the QR code is made here (the link holds the private key), and only while the phone view is on."""
        import qr

        def get():
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            c.request("GET", "/api/phone/qr.svg?i=0", headers={"Host": f"127.0.0.1:{self.port}"})
            r = c.getresponse()
            body = r.read()
            c.close()
            return r.status, r.getheader("Content-Type"), body
        real, phone.pc_addresses = phone.pc_addresses, lambda: ["192.168.1.23"]
        try:
            self.assertEqual(get()[0], 404, "off: no code")
            self.req("POST", {"on": True})
            code, kind, body = get()
            self.assertEqual((code, kind), (200, "image/svg+xml"))
            self.assertEqual(body.decode(), qr.svg(self.phone.status()["links"][0]))
            self.assertIn(self.phone.key, self.phone.status()["links"][0])
        finally:
            phone.pc_addresses = real


if __name__ == "__main__":
    unittest.main()
