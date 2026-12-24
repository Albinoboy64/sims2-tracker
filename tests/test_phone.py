"""v6.36: the phone view (phone.py). It only shows things, only with its key, only to the home network.
These tests keep it on this PC (127.0.0.1), so Windows never asks about the firewall."""
import http.client
import ipaddress
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from unittest import mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from helpers import TempCase, sim, wait_for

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


class WordsTests(unittest.TestCase):
    """v6.92: phone.change_text says what the PC's describe() says (without its pictures and emoji)."""
    def text(self, field, old="", new="", subject="0000a001"):
        return phone.change_text({"field": field, "old": old, "new": new, "subject": subject}, __import__("db").LABELS.get(field, field),
                                 {"0000a001": "Arthur Roseland", "0000a002": "Bella Goth"})

    def test_the_pc_words(self):
        self.assertEqual(self.text("event", "shrink", "165 Sim Lane"), "Sim Shrink visit at 165 Sim Lane (seen in the game)")
        self.assertEqual(self.text("event", "aspiration", "Knowledge → Fortune"), "Aspiration changed: Knowledge → Fortune (perhaps with Re-Nu-You)")
        # Part 8, 90: leaving a lot without saving reads as on the PC, not "reload: 2 hours"
        self.assertEqual(self.text("event", "reload", "2 hours"), "Left the lot without saving after 2 hours (seen in the game)")
        self.assertEqual(self.text("event", "reload", ""), "Left the lot without saving (seen in the game)")
        # (8.35) the Live link sends minutes: 802 of them read as hours and minutes; a short wait stays as it is
        self.assertEqual(self.text("event", "reload", "802 min"), "Left the lot without saving after 13 h 22 min (seen in the game)")
        self.assertEqual(self.text("event", "reload", "45 min"), "Left the lot without saving after 45 min (seen in the game)")
        self.assertEqual(self.text("age", "Teen", "Adult"), "Grew up: Teen → Adult")
        self.assertEqual(self.text("level", "3", "4"), "Promoted to level 4")
        self.assertEqual(self.text("funds", "1000", "750"), "Family Funds §1,000 → §750 (−§250)")
        self.assertEqual(self.text("home", "15 Main Street", "2 Sim Lane"), "Moved house: 15 Main Street → 2 Sim Lane")
        self.assertEqual(self.text("home", "", "2 Sim Lane"), "Moved into 2 Sim Lane from the Family Bin")
        self.assertEqual(self.text("home", "2 Sim Lane", ""), "Moved into the Family Bin from 2 Sim Lane")
        self.assertEqual(self.text("love", "", "Bella Goth"), "Fell in love with Bella Goth")
        self.assertEqual(self.text("partner", "Bella Goth", ""), "No longer with Bella Goth")
        self.assertEqual(phone.change_text({"field": "new", "old": "", "new": "Ada", "subject": "0000a001", "baby": True}, "New", {}), "New baby")
        self.assertEqual(self.text("aspiration", "Family", "Romance"), "Aspiration: Family → Romance")
        self.assertEqual(self.text("career", "Business", ""), "Career cleared (was Business)")

    def test_memories_use_the_pc_pages_own_words(self):
        words = phone.past_words()
        self.assertGreater(len(words), 50)
        self.assertEqual(words["Love - Affair - Catch Lover"], "Caught {o} cheating")
        self.assertEqual(self.text("memory", "Love - Affair - Catch Lover", "0000a002"), "Caught Bella Goth cheating")
        self.assertEqual(self.text("memory", "Love - In Love", "0000a001"), "Fell in love")   # the Sim themselves isn't "the other Sim"
        self.assertEqual(self.text("memory", "*Love - In Love", "0000a002"), "Fell in love with Bella Goth (the game's own story)")
        self.assertEqual(self.text("memory", "EP3 - Hobby Enthusiasm - Maximum - Fitness", ""), "Became a Fitness fanatic")

    def test_copies_with_one_name_are_told_apart(self):
        hoods = [{"id": "1~N001", "name": "Pleasantview", "instance": 1, "folder": "N001"},
                 {"id": "1~N004", "name": "Pleasantview", "instance": 1, "folder": "N004"},
                 {"id": "2~N001", "name": "Pleasantview", "instance": 2, "folder": "N001"}]
        self.assertEqual(phone.hood_labels(hoods), {"1~N001": "Pleasantview · N001", "1~N004": "Pleasantview · N004", "2~N001": "Pleasantview"})


class PhoneTests(TempCase):
    def setUp(self):
        super().setUp()
        t = time.time()
        s = sim(guid="0000a001", first="Arthur", last="Roseland", household="Roseland", age="Teen", age_days_left=2)
        fams = [{"id": 1, "name": "Roseland", "lot": 11, "funds": 900, "household": True, "members": ["0000a001"], "lot_saved": None, "area": ""}]
        self.store.ingest({"id": self.home, "stamp": t, "name": "Test Valley", "families": fams, "sims": [s], "rels": []})
        self.store.ingest({"id": self.home, "stamp": t + 5, "name": "Test Valley", "families": fams, "sims": [dict(s, age="Adult")], "rels": []})
        self.store.add_note(self.home, "0000a001", "A private note")
        self.ph = phone.Phone(self.store, page=server.phone_page, host="127.0.0.1", first_port=8901)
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

    def test_a_phone_kept_connected_is_refused_once_off(self):
        """(audit 20 Dec) a keep-alive connection made while on isn't answered after Off."""
        k = self.ph.key
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(c.close)
        c.request("GET", f"/{k}/", headers={"Host": f"127.0.0.1:{self.port}"})
        r = c.getresponse()
        r.read()
        self.assertEqual(r.status, 200)
        self.ph.stop()
        c.request("GET", f"/{k}/", headers={"Host": f"127.0.0.1:{self.port}"})
        r = c.getresponse()
        body = r.read()
        self.assertEqual(r.status, 403)
        self.assertNotIn(b"Sims 2 Tracker", body)

    def test_the_page_and_data_with_the_key(self):
        k = self.ph.key
        code, body, r = self.get(f"/{k}/")
        self.assertEqual(code, 200)
        self.assertIn(b"Sims 2 Tracker", body)
        self.assertIn("script-src 'self' 'sha256-", r.getheader("Content-Security-Policy"))
        code, body, _ = self.get(f"/{k}/api/hoods")
        self.assertEqual(json.loads(body)["hoods"], [{"id": self.home, "name": "Test Valley", "label": "Test Valley"}])
        code, body, _ = self.get(f"/{k}/api/hood/{self.home.replace('~', '%7E')}")
        d = json.loads(body)
        arthur = d["families"][0]["members"][0]
        self.assertEqual((arthur["first"], arthur["age"]), ("Arthur", "Adult"))
        self.assertNotIn("notes", d)
        self.assertNotIn("A private note", body.decode())
        self.assertIn(("Arthur Roseland", "Life stage"), {(c["who"], c["what"]) for c in d["changes"]})
        self.assertIn("Grew up: Teen → Adult", {c["text"] for c in d["changes"]})
        self.assertFalse(hasattr(self.ph, "contact"), "a phone left open doesn't keep the PC's tracker from closing (audit S9)")

    def test_game_events_in_plain_words_and_up_to_200_changes(self):
        """v6.92: a Shrink visit reads as it does on the PC, and the phone gets the last 200 changes (it shows 50 at a time)."""
        k = self.ph.key
        t = time.time()
        self.store.add_game_events(self.home, [("0000a001", t + 10, "shrink", "165 Sim Lane")])
        d = json.loads(self.get(f"/{k}/api/hood/{self.home.replace('~', '%7E')}")[1])
        shrink = next(c for c in d["changes"] if c["field"] == "event")
        self.assertEqual((shrink["who"], shrink["text"], shrink["source"]), ("Arthur Roseland", "Sim Shrink visit at 165 Sim Lane (seen in the game)", "game"))
        self.assertNotIn("old", shrink)
        self.store.add_game_events(self.home, [("0000a001", t + 20 + i, "aspiration", f"Knowledge → Fortune {i}") for i in range(250)])
        d = json.loads(self.get(f"/{k}/api/hood/{self.home.replace('~', '%7E')}")[1])
        self.assertEqual(len(d["changes"]), phone.HISTORY)
        self.assertEqual(d["changes"][0]["text"], "Aspiration changed: Knowledge → Fortune 249 (perhaps with Re-Nu-You)")

    def test_what_the_pc_knows_beside_the_save_comes_with_it(self):
        """(Phase 5, P11, P12, P17) the last backup, Today's crash card and the Live link's reading come with the
        neighbourhood's answer, only those three; the households still come when working them out fails."""
        k = self.ph.key
        asked = []
        self.ph.extras = lambda hood: asked.append(hood) or {"backup": 5.0, "crash": None, "live": {"sims": []}, "notes": "private"}
        d = json.loads(self.get(f"/{k}/api/hood/{self.home.replace('~', '%7E')}")[1])
        self.assertEqual(asked, [self.home])
        self.assertEqual((d["backup"], d["crash"], d["live"]), (5.0, None, {"sims": []}))
        self.assertNotIn("notes", d)

        def broken(hood):
            raise OSError("no")
        self.ph.extras = broken
        with self.assertLogs("tracker", "ERROR"):
            code, body, _ = self.get(f"/{k}/api/hood/{self.home.replace('~', '%7E')}")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["families"][0]["name"], "Roseland")

    def test_a_hidden_game_folder_isnt_shown(self):
        """v6.48: neighborhoods of a game folder hidden in Settings stay off the phone too, as on the PC."""
        k = self.ph.key
        with self.store.lock, self.store.conn:
            self.store.conn.execute("UPDATE instances SET hidden=1 WHERE id=?", (self.inst,))
        self.assertEqual(json.loads(self.get(f"/{k}/api/hoods")[1])["hoods"], [])
        self.assertEqual(self.get(f"/{k}/api/hood/{self.home.replace('~', '%7E')}")[0], 404)

    def test_a_neighbourhood_removed_while_asked_for_is_not_found(self):
        """Audit PH5: one removed between the check and the read gave a server error instead of "not found"."""
        k = self.ph.key
        real = self.store.hood
        self.store.hood = lambda key: None
        try:
            code, body, _ = self.get(f"/{k}/api/hood/{self.home.replace('~', '%7E')}")
        finally:
            self.store.hood = real
        self.assertEqual((code, json.loads(body)), (404, {"error": "no such neighbourhood"}))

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
        self.assertIn(b"Wait an hour", self.get(f"/{self.ph.key}/")[1])

    def test_icons_a_phone_asks_for_never_lock_it_out(self):
        """Audit PH1: a phone asks for favicon.ico and apple-touch-icon.png by itself; those aren't wrong keys."""
        for _ in range(phone.MAX_BAD + 5):
            self.assertEqual(self.get("/favicon.ico")[0], 404)
            self.get("/apple-touch-icon-precomposed.png")
        self.assertEqual(self.get(f"/{self.ph.key}/")[0], 200)

    def test_the_link_without_its_last_slash_is_sent_on(self):
        code, _, r = self.get(f"/{self.ph.key}")
        self.assertEqual((code, r.getheader("Location")), (301, f"/{self.ph.key}/"))

    def test_test_phones_stay_clear_of_the_owners_ports(self):
        """Audit PH2: the owner's tracker uses 8722-8799, so a test phone must never take one of those."""
        self.assertGreaterEqual(self.port, 8801)
        self.assertEqual(phone.FIRST_PORT, 8780, "the owner's phone bookmark keeps working")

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
        st = self.ph.status()
        self.assertEqual((st["on"], st["state"], st["port"], st["error"], st["links"]), (False, "off", None, None, []))


class HomeNetworkTests(TempCase):
    """8.44: it listens only on the network the player chose as home. Two loopback addresses stand in for two networks."""
    HOME, CAFE = "127.0.0.2", "127.0.0.3"

    def setUp(self):
        super().setUp()
        self.nets = []
        self.ph = phone.Phone(self.store, page=server.phone_page, first_port=8941, networks=lambda: self.answer())
        self.addCleanup(self.ph.stop)
        for name, fake in (("pc_addresses", lambda: [n["addresses"][0] for n in self.nets or [] if n["addresses"]]), ("CHECK_EVERY", 0.05), ("FRESH", 0)):
            p = mock.patch.object(phone, name, fake)
            p.start()
            self.addCleanup(p.stop)

    def answer(self):
        if self.nets is None:
            raise OSError("no")
        return self.nets

    def net(self, name, address, private):
        return {"id": "id of " + name, "name": name, "private": private, "addresses": [address] if address else []}

    def ask(self, address, port):
        c = http.client.HTTPConnection(address, port, timeout=5)
        try:
            c.request("GET", f"/{self.ph.key}/api/hoods", headers={"Host": f"{address}:{port}"})
            return c.getresponse().status
        except OSError:
            return None
        finally:
            c.close()

    def test_a_private_network_is_taken_as_home(self):
        self.nets = [self.net("Home", self.HOME, True)]
        self.assertTrue(self.ph.start())
        st = self.ph.status()
        self.assertEqual((st["state"], st["home"], st["network"], st["public"]), ("on", "Home", "Home", False))
        self.assertEqual(st["links"], [f"http://{self.HOME}:{st['port']}/{self.ph.key}/"])
        self.assertEqual(self.ask(self.HOME, st["port"]), 200)
        self.assertIsNone(self.ask("127.0.0.1", st["port"]), "nothing listens on the PC's other addresses")

    def test_a_public_network_is_asked_about_first(self):
        self.nets = [self.net("Home", self.HOME, False)]
        self.assertFalse(self.ph.start())
        st = self.ph.status()
        self.assertEqual((st["on"], st["state"], st["network"], st["links"], st["home"]), (True, "ask", "Home", [], ""))
        self.assertTrue(self.ph.choose_home())
        self.assertTrue(self.ph.start())
        st = self.ph.status()
        self.assertEqual((st["state"], st["public"]), ("on", True))
        self.assertEqual(self.ask(self.HOME, st["port"]), 200)

    def test_it_goes_quiet_away_from_home_and_comes_back(self):
        home, cafe = self.net("Home", self.HOME, True), self.net("Cafe", self.CAFE, True)
        self.nets = [home]
        self.ph.start()
        port = self.ph.status()["port"]
        self.nets = [cafe]   # a private address, and even marked private: still not home
        wait_for(lambda: not self.ph.servers, "the phone view to go quiet")
        st = self.ph.status()
        self.assertEqual((st["on"], st["state"], st["home"], st["network"], st["links"]), (True, "away", "Home", "Cafe", []))
        self.assertIsNone(self.ask(self.HOME, port))
        self.assertIsNone(self.ask(self.CAFE, port))
        self.nets = [self.net("Home", self.CAFE, True), cafe | {"addresses": [self.HOME]}]   # home again, with another address
        wait_for(lambda: self.ph.servers, "the phone view to come back")
        self.assertEqual(list(self.ph.servers), [self.CAFE])
        self.assertEqual(self.ask(self.CAFE, self.ph.status()["port"]), 200)

    def test_a_request_just_after_leaving_is_refused(self):
        """The same address on another network, before the next look: the request itself looks."""
        self.nets = [self.net("Home", self.HOME, True)]
        with mock.patch.object(phone, "CHECK_EVERY", 60):
            self.ph.start()
            port = self.ph.status()["port"]
            self.nets = [self.net("Cafe", self.HOME, True)]
            self.assertEqual(self.ask(self.HOME, port), 403)

    def test_no_network_and_windows_not_saying(self):
        self.assertFalse(self.ph.start())
        self.assertEqual(self.ph.status()["state"], "none")
        self.assertFalse(self.ph.choose_home())
        self.nets = None
        self.assertEqual((self.ph.status()["state"], self.ph.status()["links"]), ("unknown", []))

    def test_windows_answer_has_the_right_shape(self):
        """Windows itself, read only: nothing is opened."""
        import homenet
        for n in homenet.connected():
            self.assertEqual(set(n), {"id", "name", "private", "addresses"})
            self.assertRegex(n["id"], r"^[0-9a-f-]{36}$")
            for a in n["addresses"]:
                ipaddress.ip_address(a)


class ExtrasTests(TempCase):
    """(Phase 5, P11, P12, P17) server.phone_extras: what the phone shows beside the save, all of it what the PC already
    knows and shows. Nothing is read from the game for it: the Live link's latest reading is the PC's own."""
    def app(self, **kw):
        from types import SimpleNamespace
        sims = [{"guid": "0000a001", "first": "Arthur", "last": "Roseland"}, {"guid": "0000a002", "first": "Bella", "last": "Goth"}]
        base = dict(store=self.store, watcher=SimpleNamespace(data_dir=self.data, game_running=True), stab_last={}, live_seen=None,
                    live_hood=lambda hood: {"sims": sims} if hood == self.home else None)
        return SimpleNamespace(**{**base, **kw})

    def test_the_last_backup(self):
        self.assertIsNone(server.phone_extras(self.app(), self.home)["backup"])
        import savebackup
        folder = savebackup.folder_for(self.data, self.home)
        os.makedirs(folder)
        for name, t in (("older.zip", 1_700_000_000), ("newer.zip", 1_700_100_000)):
            with open(os.path.join(folder, name), "wb") as f:
                f.write(b"PK")
            os.utime(os.path.join(folder, name), (t, t))
        self.assertEqual(server.phone_extras(self.app(), self.home)["backup"], 1_700_100_000)

    def test_a_crash_in_the_last_week_not_yet_looked_at(self):
        now = time.time()
        last = {"t": now - 3600, "file": "crash-1.txt", "where": "on 3 Sim Lane (Test Valley)", "ran": 1200, "memory": 3.9, "inside": "x.dll"}
        self.store.set_setting(f"stability_last:{self.inst}", {"last": last})   # (kept by the PC's own stability check)
        self.assertEqual(server.phone_extras(self.app(), self.home)["crash"], {"t": now - 3600, "where": "on 3 Sim Lane (Test Valley)", "ran": 1200})
        self.assertEqual(server.phone_extras(self.app(stab_last={self.inst: {"last": dict(last, where=None)}}), self.home)["crash"]["where"], None,
                         "the answer in memory first")
        self.store.set_setting(f"stability_seen:{self.inst}", "crash-1.txt")   # looked at on the PC: Today's card went
        self.assertIsNone(server.phone_extras(self.app(), self.home)["crash"])
        self.store.set_setting(f"stability_seen:{self.inst}", None)
        self.store.set_setting(f"stability_last:{self.inst}", {"last": dict(last, t=now - 8 * 86400)})
        self.assertIsNone(server.phone_extras(self.app(), self.home)["crash"], "older than a week, as on Today")
        self.assertIsNone(server.phone_extras(self.app(), "99~N001")["crash"], "another game folder's")

    def test_who_is_on_the_lot_from_the_live_links_latest_reading(self):
        view = {"hood": self.home, "household": {"id": 1, "name": "Roseland"}, "lot": "3 Sim Lane", "clock": {"text": "5:02 pm", "paused": True},
                "sims": {"0000a002": {"visitor": True, "mood": 10, "needs": {"fun": -50}, "skills": {"cooking": 3}},
                         "0000a001": {"mood": -40, "needs": {"hunger": 20, "energy": 90}, "personality": {"nice": 5}}}}
        live = server.phone_extras(self.app(live_seen=(time.time() - 5, view)), self.home)["live"]
        self.assertEqual(live, {"household": "Roseland", "lot": "3 Sim Lane", "clock": "5:02 pm", "paused": True, "sims": [
            {"name": "Arthur Roseland", "visitor": False, "mood": -40, "needs": {"hunger": 20, "energy": 90}},
            {"name": "Bella Goth", "visitor": True, "mood": 10, "needs": {"fun": -50}}]}, "the household first, then visitors; mood and needs only")
        self.assertIsNone(server.phone_extras(self.app(live_seen=(time.time() - 60, view)), self.home)["live"], "an old reading")
        from types import SimpleNamespace
        closed = SimpleNamespace(data_dir=self.data, game_running=False)
        self.assertIsNone(server.phone_extras(self.app(live_seen=(time.time(), view), watcher=closed), self.home)["live"], "the game has closed")
        self.assertIsNone(server.phone_extras(self.app(live_seen=(time.time(), view)), f"{self.inst}~N002")["live"], "another neighbourhood")
        self.assertIsNone(server.phone_extras(self.app(live_seen=(time.time(), None)), self.home)["live"], "not on a lot")

    def test_the_live_links_reading_is_kept_for_the_phone(self):
        app = server.App(self.store, None)
        app._live_view = lambda: {"hood": self.home, "sims": {}}
        app._live_session = lambda view: None
        app.live_view()
        self.assertEqual(app.live_seen[1], {"hood": self.home, "sims": {}})
        self.assertLess(time.time() - app.live_seen[0], 5)


class SettingsRouteTests(TempCase):
    def setUp(self):
        super().setUp()
        self.httpd = self.start_server()
        self.port = self.httpd.server_address[1]
        self.phone = self.httpd.app.phone = phone.Phone(self.store, page=server.phone_page, host="127.0.0.1", first_port=8921)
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
        self.assertEqual(self.req("POST", {"home": 1})[0], 400)

    def test_choosing_home_when_on_no_network(self):
        self.phone.networks = lambda: []
        self.assertEqual(self.req("POST", {"home": True, "on": True})[0], 409)
        self.assertFalse(self.store.setting("phone_on"))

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


EDGE = next((p for p in (os.path.join(os.environ.get(v, ""), "Microsoft", "Edge", "Application", "msedge.exe")
                         for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")) if os.path.isfile(p)), None)


@unittest.skipUnless(EDGE, "needs Microsoft Edge")
class PageTests(unittest.TestCase):
    """v6.92: phone.html in headless Edge. When the PC stops answering, the phone keeps what it last showed and
    says why, instead of a blank page."""
    def test_keeps_its_data_when_the_pc_cant_be_reached(self):
        body, csp = server.phone_page()
        now = time.time()
        hood = {"id": "1~N001", "name": "Test Valley", "stamp": now, "up_next": 1, "order": [1], "sessions": [[now - 3600, now - 60]],
                "families": [{"id": 1, "name": "Roseland", "funds": 900, "bin": False, "area": "", "last_played": now - 3 * 86400,
                              "members": [{"guid": "0000a001", "first": "Arthur", "last": "Roseland", "gender": "Male", "age": "Teen",
                                           "age_days_left": 0, "face": False}]}],
                "changes": [{"at": now - 120, "who": "Arthur Roseland", "what": "In the game", "field": "event", "source": "game",
                             "text": "Sim Shrink visit at 165 Sim Lane (seen in the game)"}]}
        calls = []

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                calls.append(self.path)
                if self.path.startswith("/api/hood/") and len([c for c in calls if c.startswith("/api/hood/")]) > 1:
                    self.close_connection = True   # the PC has gone: the connection just drops
                    self.connection.shutdown(2)
                    return
                if self.path == "/":
                    out, kind = body, "text/html; charset=utf-8"
                else:
                    out = json.dumps({"hoods": [{"id": "1~N001", "name": "Test Valley", "label": "Test Valley"}]} if self.path == "/api/hoods"
                                     else hood).encode("utf-8")
                    kind = "application/json"
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(out)))
                if self.path == "/":
                    self.send_header("Content-Security-Policy", csp)
                self.end_headers()
                self.wfile.write(out)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        prof = tempfile.mkdtemp()
        try:
            r = subprocess.run([EDGE, "--headless=new", "--no-first-run", "--disable-extensions", "--disable-sync", f"--user-data-dir={prof}",
                                "--virtual-time-budget=40000", "--dump-dom", f"http://127.0.0.1:{srv.server_address[1]}/"],
                               capture_output=True, text=True, encoding="utf-8", timeout=90,
                               env={**os.environ, "TEMP": prof, "TMP": prof})   # Edge's first-run leftovers go with the profile (part 9)
        finally:
            srv.shutdown()
            srv.server_close()
            shutil.rmtree(prof, ignore_errors=True)
        dom = r.stdout
        self.assertGreater(len([c for c in calls if c.startswith("/api/hood/")]), 1, "the page didn't poll again")
        self.assertIn("Roseland", dom, "the household went when the PC stopped answering")
        self.assertIn("Played 3 days ago", dom)
        self.assertIn("Grows up in 1 Sim day<", dom, "a countdown of 0 is the last day: they change at the next 6 pm")
        self.assertIn('aria-hidden="true">AR</span>', dom, "initials when there's no face")
        self.assertIn("The number beside a household is its place in the rotation.", dom, "Part 8, 92: the number explained without a tooltip")
        self.assertRegex(dom, r'id="away"[^>]*>Couldn.t reach the tracker on your PC\. Check it.s open and this phone is on the same Wi-Fi: it tries again by itself\. Showing what it last sent')

    def test_a_neighbourhood_that_goes_is_swapped_for_one_still_there(self):
        """Audit PH3: the phone read the list of neighbourhoods once, so one removed on the PC left a lasting
        "no such neighbourhood" and one added never showed. A "not found" now reads the list again."""
        body, csp = server.phone_page()
        now = time.time()

        def hood(hid, fam):
            return {"id": hid, "name": hid, "stamp": now, "up_next": 1, "order": [1], "sessions": [],
                    "families": [{"id": 1, "name": fam, "funds": 900, "bin": False, "area": "", "last_played": now,
                                  "members": [{"guid": "0000a001", "first": "Ann", "last": fam, "gender": "Female", "age": "Adult",
                                               "age_days_left": None, "face": False}]}], "changes": []}
        calls = []

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                calls.append(self.path)
                first = len([c for c in calls if c == "/api/hoods"]) == 1
                if self.path == "/":
                    code, out, kind = 200, body, "text/html; charset=utf-8"
                elif self.path == "/api/hoods":
                    ids = ["1~N001", "1~N002"] if first else ["1~N002"]
                    code, out, kind = 200, json.dumps({"hoods": [{"id": i, "name": i, "label": i} for i in ids]}).encode(), "application/json"
                elif self.path == "/api/hood/1~N001" and len([c for c in calls if c.startswith("/api/hood/")]) == 1:
                    code, out, kind = 200, json.dumps(hood("1~N001", "Roseland")).encode(), "application/json"
                elif self.path == "/api/hood/1~N002":
                    code, out, kind = 200, json.dumps(hood("1~N002", "Parker")).encode(), "application/json"
                else:
                    code, out, kind = 404, b'{"error": "no such neighbourhood"}', "application/json"
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(out)))
                if self.path == "/":
                    self.send_header("Content-Security-Policy", csp)
                self.end_headers()
                self.wfile.write(out)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        prof = tempfile.mkdtemp()
        try:
            r = subprocess.run([EDGE, "--headless=new", "--no-first-run", "--disable-extensions", "--disable-sync", f"--user-data-dir={prof}",
                                "--virtual-time-budget=40000", "--dump-dom", f"http://127.0.0.1:{srv.server_address[1]}/"],
                               capture_output=True, text=True, encoding="utf-8", timeout=90,
                               env={**os.environ, "TEMP": prof, "TMP": prof})   # Edge's first-run leftovers go with the profile (part 9)
        finally:
            srv.shutdown()
            srv.server_close()
            shutil.rmtree(prof, ignore_errors=True)
        dom = r.stdout
        self.assertIn("/api/hood/1~N002", calls, "the page didn't move on to a neighbourhood still there")
        self.assertIn("Parker", dom)
        self.assertNotIn("no such neighbourhood", dom)

    def phone_dom(self, hood, tab=None):
        """The phone page in headless Edge, given this neighbourhood's answer; tab: the tab this phone showed last."""
        body, csp = server.phone_page()
        if tab:
            body = body.replace(b'"use strict";', b'"use strict";\ntry { localStorage.setItem("s2t.phone.tab", "' + tab.encode() + b'"); } catch {}', 1)
            csp = server.csp_for(body)

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path == "/":
                    out, kind = body, "text/html; charset=utf-8"
                else:
                    out = json.dumps({"hoods": [{"id": hood["id"], "name": hood["name"], "label": hood["name"]}]} if self.path == "/api/hoods"
                                     else hood).encode("utf-8")
                    kind = "application/json"
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(out)))
                if self.path == "/":
                    self.send_header("Content-Security-Policy", csp)
                self.end_headers()
                self.wfile.write(out)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        prof = tempfile.mkdtemp()
        try:
            for _ in range(2):   # (once more when this server's answer came too late: seen once, in a full build's eight groups)
                r = subprocess.run([EDGE, "--headless=new", "--no-first-run", "--disable-extensions", "--disable-sync", f"--user-data-dir={prof}",
                                    "--virtual-time-budget=8000", "--dump-dom", f"http://127.0.0.1:{srv.server_address[1]}/"],
                                   capture_output=True, text=True, encoding="utf-8", timeout=90, env={**os.environ, "TEMP": prof, "TMP": prof})
                if "Couldn't reach the tracker" not in r.stdout[:r.stdout.find("<script>")]:
                    break
        finally:
            srv.shutdown()
            srv.server_close()
            shutil.rmtree(prof, ignore_errors=True)
        return r.stdout[:r.stdout.find("<script>")]   # (the page as drawn, without its script's own words)

    def test_households_start_with_today_and_the_last_backup(self):
        """(Phase 5, P12, P17) the top of Households, as Today on the PC: the crash card, up next, birthdays in the next 2
        days (8.35: as on the PC), and when the neighbourhood was last backed up."""
        now = time.time()
        hood = {"id": "1~N001", "name": "Test Valley", "stamp": now - 30, "up_next": 1, "order": [1, 2], "sessions": [], "changes": [],
                "backup": now - 5, "crash": {"t": now - 5, "where": "on 3 Sim Lane (Test Valley)", "ran": 1200}, "live": None,
                "families": [{"id": 1, "name": "Roseland", "funds": 900, "bin": False, "area": "", "last_played": now - 3 * 86400,
                              "members": [{"guid": "0000a001", "first": "Arthur", "last": "Roseland", "gender": "Male", "age": "Teen", "age_days_left": 1, "face": False}]},
                             {"id": 2, "name": "Goth", "funds": 900, "bin": False, "area": "", "last_played": None,
                              "members": [{"guid": "0000a002", "first": "Cassandra", "last": "Goth", "gender": "Female", "age": "Child", "age_days_left": 6, "face": False}]}]}
        dom = self.phone_dom(hood)
        top = dom[dom.index('id="todayH"'):dom.index("</section>", dom.index('id="todayH"'))]
        self.assertIn("The game crashed recently", top)
        self.assertRegex(top, r"It stopped today at [^<]+, on 3 Sim Lane \(Test Valley\)\. Game stability on your PC says why\.")
        self.assertIn("Up next: the Roseland household</b><span class=\"muted\">Played 3 days ago", top)
        self.assertIn("Birthdays in the next 2 days", top)
        self.assertIn("<b>Arthur Roseland</b> becomes an Adult", top)
        self.assertNotIn("Cassandra", top, "a birthday 7 Sim days away isn't in the next 2")
        self.assertRegex(top, r'id="backup">Last backup: today \d{1,2}:\d\d(?: [ap]m)?</div>', "P17: when it was last backed up")
        self.assertLess(dom.index('id="todayH"'), dom.index(">Roseland<"), "Today isn't at the top")
        self.assertRegex(dom, r'data-tab="lot"[^>]*hidden', "On the lot now shows with the game not on a lot")
        hood.update(backup=now - 600, stamp=now - 30, crash=None)
        top = self.phone_dom(hood)
        self.assertIn("· saved since", top, "a save after the last backup")
        self.assertNotIn("crashed", top)
        hood.update(backup=None)
        self.assertIn('id="backup">Not backed up yet', self.phone_dom(hood))

    def test_portraits_follow_the_save(self):
        """8.35 review: a portrait is kept by the phone for an hour, so a Sim who grew up showed their old face. Its
        address carries the save's time, so a new save asks for the new one."""
        hood = {"id": "1~N001", "name": "Test Valley", "stamp": 1766000000, "up_next": None, "order": [], "sessions": [], "changes": [],
                "backup": None, "crash": None, "live": None,
                "families": [{"id": 1, "name": "Roseland", "funds": 900, "bin": False, "area": "", "last_played": None,
                              "members": [{"guid": "0000a001", "first": "Arthur", "last": "Roseland", "gender": "Male", "age": "Adult", "age_days_left": None, "face": True}]}]}
        self.assertIn('src="face/1~N001/0000a001.jpg?v=1766000000"', self.phone_dom(hood))

    def test_on_the_lot_now_while_the_game_is_played(self):
        """(Phase 5, P11) On the lot now: who's there and their mood and needs, from the PC's Live link reading."""
        now = time.time()
        hood = {"id": "1~N001", "name": "Test Valley", "stamp": now - 30, "up_next": None, "order": [], "sessions": [], "changes": [], "backup": None, "crash": None,
                "live": {"household": "Roseland", "lot": "3 Sim Lane", "clock": "5:02 pm", "paused": True, "sims": [
                    {"name": "Arthur Roseland", "visitor": False, "mood": -40, "needs": {"hunger": -60, "energy": 90}},
                    {"name": "Bella Goth", "visitor": True, "mood": 10, "needs": {}}]},
                "families": [{"id": 1, "name": "Roseland", "funds": 900, "bin": False, "area": "", "last_played": None,
                              "members": [{"guid": "0000a001", "first": "Arthur", "last": "Roseland", "gender": "Male", "age": "Adult", "age_days_left": None, "face": False}]}]}
        dom = self.phone_dom(hood, tab="lot")
        self.assertRegex(dom, r'data-tab="lot" aria-pressed="true">On the lot now<')
        self.assertIn("<span>The Roseland household at 3 Sim Lane</span><small>5:02 pm (paused)</small>", dom)
        self.assertRegex(dom, r"<b>Arthur Roseland</b><div class=\"needs\"><span>Mood</span>.*?<span class=\"val\">Low</span><span>Hunger</span>"
                              r".*?<span class=\"val\">Low</span><span>Energy</span>.*?<span class=\"val\">Full</span></div>")
        self.assertIn('<b>Bella Goth</b> <span class="muted">Visiting</span>', dom)
        self.assertNotIn("Comfort", dom, "a need the game didn't send")
        hood["live"] = None
        dom = self.phone_dom(hood, tab="lot")
        self.assertIn("Nobody is on a lot in the game right now.", dom, "the tab once the game has left the lot")


if __name__ == "__main__":
    unittest.main()
