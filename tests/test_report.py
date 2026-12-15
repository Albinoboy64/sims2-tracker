"""(phase 4c item 7) Report a problem and Send this crash: the report as docs/report-format.md has it, this install's
id, every answer the relay can give, and the server's preview and send. The network is never touched: report._open
is replaced, and the relay's address is set only inside a test."""
import io
import json
import os
import urllib.error
from unittest import mock

from helpers import TempCase

import report
import server

HERE = os.path.dirname(os.path.abspath(__file__))


class Answer(io.BytesIO):
    def __init__(self, status, body):
        super().__init__(json.dumps(body).encode() if not isinstance(body, bytes) else body)
        self.status = status


class Relay:
    """A made-up relay: answers in turn, and the reports it was sent."""
    def __init__(self, *answers):
        self.answers, self.sent = list(answers), []

    def __call__(self, req, timeout):
        assert req.full_url == "https://relay.example/report" and req.get_method() == "POST" and timeout == 20
        self.sent.append(json.loads(req.data.decode("utf-8")))
        status, body = self.answers.pop(0)
        if isinstance(status, Exception):
            raise status
        if status != 200:
            raise urllib.error.HTTPError(req.full_url, status, "x", {}, io.BytesIO(json.dumps(body).encode()))
        return Answer(status, body)


def good(**over):
    r = report.build("a1b2c3d4e5f6a7b8c9d0", "7.93", "Windows 11", ["Legacy"], True, "It went wrong",
                     log=["one", "two"])
    r.update(over)
    return r


class Building(TempCase):
    def test_client_id_made_once_and_kept(self):
        a = report.client_id(self.store)
        self.assertRegex(a, r"^[A-Za-z0-9_-]{16,64}$")
        self.assertEqual(report.client_id(self.store), a)
        self.store.set_setting(report.CLIENT_KEY, "bad id!")
        self.assertNotEqual(report.client_id(self.store), "bad id!")

    def test_same_fields_as_the_relays_sample(self):
        with open(os.path.join(HERE, "..", "services", "report-relay", "sample-report.json"), encoding="utf-8") as f:
            sample = json.load(f)
        self.assertEqual(set(good()) - {"crash"}, set(sample))
        self.assertEqual(good()["format"], 1)

    def test_limits_and_odd_text(self):
        r = report.build("x" * 20, " 0.73b extra", "W" * 500, ["E" * 99] * 20, 1, "a\nb\x07 c" + "s" * 400,
                         "line one\nline two", "e" * 3000, ["l\nm"] * 300, "c" * 5000,
                         {"save": "ok", "other": "dropped", "stability": ""})
        self.assertEqual(r["version"], "0.73b")
        self.assertEqual((len(r["windows"]), len(r["editions"]), len(r["editions"][0])), (100, 10, 60))
        self.assertTrue(r["summary"].startswith("a b cs") and len(r["summary"]) == 300)
        self.assertEqual(r["details"], "line one\nline two")
        self.assertEqual((len(r["last_error"]), len(r["log"]), r["log"][0], len(r["crash"])), (2000, 200, "l m", 4000))
        self.assertEqual(r["checks"], {"save": "ok"})
        self.assertIs(r["studio"], True)
        self.assertIn("Summary: a b cs", report.as_text(r))

    def test_checked_keeps_this_install_and_version(self):
        r = report.checked(good(client_id="someone-elses-id-000", version="9.99"), "a" * 20, "7.94")
        self.assertEqual((r["client_id"], r["version"]), ("a" * 20, "7.94"))
        for bad in (None, [], good(format=2), good(summary="   "), good(log=[1, 2])):
            self.assertIsNone(report.checked(bad, "a" * 20, "7.94"), bad)


class Sending(TempCase):
    URL = "https://relay.example"

    def send(self, relay, r=None):
        with mock.patch.object(report, "_open", relay):
            return report.send(r or good(), self.URL)

    def test_no_relay_yet(self):
        got = report.send(good(), "")
        self.assertEqual((got["ok"], got["no_relay"]), (False, True))
        self.assertFalse(report.send(good(), "http://plain.example")["ok"])

    def test_filed(self):
        relay = Relay((200, {"ok": True, "id": "3f9a1c07be"}))
        self.assertEqual(self.send(relay), {"ok": True, "id": "3f9a1c07be"})
        self.assertEqual(relay.sent[0]["summary"], "It went wrong")

    def test_each_refusal(self):
        self.assertEqual(self.send(Relay((429, {"ok": False, "reason": "x"})))["status"], 429)
        got = self.send(Relay((400, {"ok": False, "reason": "The report's summary is empty."})))
        self.assertEqual((got["why"], got["fault"], got["later"]), ("The report's summary is empty.", True, False))
        for status in (500, 502, 503):
            got = self.send(Relay((status, {"ok": False, "reason": "GitHub said no"})))
            self.assertEqual((got["later"], got["why"]), (True, "The report service couldn't file it just now."))
        got = self.send(Relay((OSError("no network"), None)))
        self.assertEqual((got["later"], got["why"]), (True, "The report service couldn't be reached."))
        got = self.send(Relay((200, {"ok": True, "id": "<script>"})))
        self.assertFalse(got["ok"])

    def test_too_big_sent_again_with_fewer_lines(self):
        relay = Relay((413, {"ok": False, "reason": "too big"}), (200, {"ok": True, "id": "abcdef1234"}))
        got = self.send(relay, good(log=["x" * 300] * 200))
        self.assertTrue(got["ok"])
        self.assertEqual([len(s["log"]) for s in relay.sent], [200, report.FEWER_LINES])


class FromTheServer(TempCase):
    def setUp(self):
        super().setUp()
        self.httpd = self.start_server()

    def call(self, body):
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.httpd.server_address[1], timeout=30)
        c.request("POST", "/api/report", json.dumps(body), {"Content-Type": "application/json"})
        r = c.getresponse()
        out = r.status, json.loads(r.read() or b"null")
        c.close()
        return out

    def test_preview_then_send(self):
        home = os.path.expanduser("~")
        with open(os.path.join(self.data, "tracker.log"), "a", encoding="utf-8") as f:
            f.write(f"2026-12-15 10:00:00,000 INFO Reading {home}\\Documents\\EA Games\\The Sims 2\\Neighborhoods\\N001\n")
        code, got = self.call({"action": "preview", "summary": "The page froze", "details": "After a birthday.",
                               "error": "Couldn't save: disk full"})
        self.assertEqual(code, 200)
        r = got["report"]
        self.assertEqual((r["summary"], r["details"], r["version"]), ("The page froze", "After a birthday.", server.VERSION))
        self.assertIn("Error shown: Couldn't save: disk full", r["last_error"])
        joined = "\n".join(r["log"])
        self.assertNotIn(home, joined)
        self.assertIn("<user folder>", joined)
        self.assertFalse(got["relay"])
        self.assertEqual(got["text"], report.as_text(r))
        self.assertEqual(self.call({"action": "send", "report": r})[1]["no_relay"], True)   # nothing sent yet
        relay = Relay((200, {"ok": True, "id": "3f9a1c07be"}))
        with mock.patch.object(report, "RELAY_URL", "https://relay.example"), mock.patch.object(report, "_open", relay):
            code, sent = self.call({"action": "send", "report": r})
        self.assertEqual((code, sent), (200, {"ok": True, "id": "3f9a1c07be"}))
        self.assertEqual(relay.sent, [r], "what was sent is what the player read")
        self.assertEqual(self.call({"action": "send", "report": {"format": 1}})[0], 400)
        self.assertEqual(self.call({"action": "nope"})[0], 400)
        code, got = self.call({"action": "preview", "summary": "x", "log": False})
        self.assertEqual(got["report"]["log"], [])
