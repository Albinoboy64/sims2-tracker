"""Phase 4b group 2c: reading Mod The Sims' listings for closer custom content (studio/online.py). The network is never
touched: the fetch, the clock and the waits are stood in for."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from studio import online  # noqa: E402

ROBOTS = """User-agent: Bytespider
Disallow: /

User-agent: *
Disallow: /search.php
Disallow: /private.php
Crawl-delay: 30
"""
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 40


def card(n, title):
    slug = "-".join("".join(c if c.isalnum() else " " for c in title.lower()).split())
    return (f"<li><div class='thumbnailwrapper'><a href='/d/{n}/{slug}.html'>\n"
            f"<img class='featuredimage' loading='lazy' src='//thumbs2.modthesims2.com/img/1/{n}.largethumb.png?cbt=1' height='195' width='360' />"
            f"</a></div><p><a href='/d/{n}/{slug}.html' title='x'>{title}</a></p></li>")


class Net:
    """Mod The Sims as the tests see it: every request kept with the time it was made."""

    def __init__(self, robots=ROBOTS, pages=None, pics=None):
        self.now, self.calls = 1000.0, []
        self.robots, self.pages, self.pics = robots, pages or {}, pics or {}

    def clock(self):
        return self.now

    def sleep(self, s):
        self.now += s

    def fetch(self, url, limit=None):
        self.calls.append((url, self.now))
        if url.endswith("/robots.txt"):
            return self.robots.encode()
        if url in self.pages:
            return self.pages[url].encode()
        for k, v in self.pics.items():
            if k in url:
                if isinstance(v, Exception):
                    raise v
                return v
        raise OSError("not found")


class Rules(unittest.TestCase):
    def test_robots(self):
        self.assertEqual(online.robots_allow(ROBOTS), (True, 30.0))
        self.assertEqual(online.robots_allow(ROBOTS + "Disallow: /downloads/\n")[0], False)
        self.assertEqual(online.robots_allow("User-agent: *\nDisallow: /\n")[0], False)
        self.assertEqual(online.robots_allow("User-agent: Bytespider\nDisallow: /\n"), (True, None), "another reader's rule")
        self.assertEqual(online.robots_allow("User-agent: *\nDisallow:\n"), (True, None), "an empty Disallow allows all")

    def test_listing(self):
        got = online.parse_listing(card(701896, "Bob Hair") + card(701631, "Brick &amp; Cap") + card(701896, "Bob Hair"))
        self.assertEqual([x["number"] for x in got], [701896, 701631])
        self.assertEqual(got[1]["title"], "Brick & Cap")
        self.assertEqual(got[0]["page"], "https://modthesims.info/d/701896/bob-hair.html")
        self.assertTrue(got[0]["img"].startswith("https://thumbs2.modthesims2.com/"))
        self.assertEqual(online.parse_listing("<html>nothing</html>"), [])

    def test_picture_kinds(self):
        self.assertEqual(online.picture_kind(PNG), "png")
        self.assertEqual(online.picture_kind(JPG), "jpg")
        self.assertIsNone(online.picture_kind(b"<html>"))


class Search(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        p1 = "".join(card(n, "Hair %d" % n) for n in (11, 12, 13))
        p2 = "".join(card(n, "Hair %d" % n) for n in (13, 14))
        self.net = Net(pages={"https://modthesims.info/downloads/ts2/374/page/1/": p1, "https://modthesims.info/downloads/ts2/374/page/2/": p2},
                       pics={"/11.": PNG, "/12.": JPG, "/13.": b"<html>not a picture", "/14.": OSError("gone")})
        self.fd = online.Finder(self.root, fetch=self.net.fetch, clock=self.net.clock, sleep=self.net.sleep)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_politely_and_keeps_what_it_read(self):
        job = self.fd.run("hair", "f", pages=2)
        self.assertEqual(job["state"], "done", job)
        site = [t for u, t in self.net.calls if u.startswith("https://modthesims.info/")]
        pics = [t for u, t in self.net.calls if "thumbs2" in u]
        self.assertEqual(len(site), 3, "robots.txt and two listing pages")
        self.assertTrue(all(b - a >= 31 for a, b in zip(site, site[1:])), site)
        self.assertTrue(all(b - a >= 2 for a, b in zip(pics, pics[1:])), pics)
        self.assertFalse(any("search.php" in u for u, _ in self.net.calls))
        items = self.fd.items("hair", "f")
        self.assertEqual([x["n"] for x in items], [11, 12], "a picture that isn't one, or can't be had, is left out")
        self.assertEqual(items[1]["pic"], "12.jpg")
        self.assertEqual(self.fd.picture("11.png")[1], "image/png")
        self.assertIsNone(self.fd.picture("../index.json"))
        self.assertIsNone(self.fd.picture("13.png"))
        # a second search within the week reads only robots.txt again, and only the pictures it lacks
        self.net.calls.clear()
        self.fd.run("hair", "f", pages=2)
        self.assertEqual([u for u, _ in self.net.calls if "listing" in u or "/downloads/" in u], [])
        self.assertEqual(sum(u.endswith("/robots.txt") for u, _ in self.net.calls), 1)
        # after a week the listing is read again
        self.net.now += online.STALE + 1
        self.net.calls.clear()
        self.fd.run("hair", "f", pages=1)
        self.assertEqual(len([u for u, _ in self.net.calls if "/downloads/ts2/374/page/1/" in u]), 1)

    def test_refused_by_robots(self):
        self.net.robots = "User-agent: *\nDisallow: /downloads/\n"
        job = self.fd.run("hair", "f")
        self.assertEqual(job["state"], "error")
        self.assertIn("rules no longer allow", job["error"])
        self.assertEqual(len(self.net.calls), 1, "nothing read after robots.txt")

    def test_unreachable(self):
        def down(url, limit=None):
            raise OSError("[Errno 11001] getaddrinfo failed")
        self.fd.fetch = down
        job = self.fd.run("hair", "f")
        self.assertEqual(job["error"], "Mod The Sims couldn't be reached. Check the internet connection and try again.")

    def test_stopping(self):
        self.fd.job = {"state": "running", "stop": True}
        job = self.fd.run("hair", "f")
        self.assertEqual(job["state"], "stopped")

    def test_glasses_by_title(self):
        page = card(21, "Juno Birch's Stunning Sunglasses") + card(22, "Cute Llama Earrings") + card(23, "Round Specs")
        self.net.pages = {"https://modthesims.info/downloads/ts2/379/page/1/": page}
        self.net.pics = {"/21.": PNG, "/22.": PNG, "/23.": JPG}
        self.fd.run("glasses", "f", pages=1)
        self.assertEqual([x["n"] for x in self.fd.items("glasses", "m")], [21, 23])
        self.assertFalse(any("/22." in u for u, _ in self.net.calls), "pictures not shown aren't fetched")

    def test_bad_kind(self):
        with self.assertRaises(ValueError):
            self.fd.items("shoes", "f")
        with self.assertRaises(ValueError):
            self.fd.start("hair", "x")

    def test_old_pictures_dropped(self):
        old = online.PICTURE_LIMIT
        online.PICTURE_LIMIT = 1
        try:
            self.fd.run("hair", "f", pages=1)
        finally:
            online.PICTURE_LIMIT = old
        with open(os.path.join(self.root, "online", "index.json"), encoding="utf-8") as f:
            kept = [n for n, it in json.load(f)["items"].items() if it.get("pic")]
        self.assertEqual(len(kept), 1)
        self.assertEqual(len(os.listdir(os.path.join(self.root, "online", "pictures"))), 1)


class Model(unittest.TestCase):
    """The picture-matching model from the tracker's own GitHub release: kept only when it matches."""

    def setUp(self):
        import hashlib
        self.tmp = tempfile.TemporaryDirectory()
        self.dest = os.path.join(self.tmp.name, "models", "m.onnx")
        self.data = b"model bytes " * 1000
        self.model = {"name": "m.onnx", "size": len(self.data), "sha256": hashlib.sha256(self.data).hexdigest(),
                      "url": "https://github.com/Albinoboy64/sims2-tracker/releases/download/models-1/m.onnx"}

    def tearDown(self):
        self.tmp.cleanup()

    def opener(self, data, final="https://objects.githubusercontent.com/x"):
        import io

        class R(io.BytesIO):
            def geturl(self):
                return final
        return lambda url: R(data)

    def test_kept_when_it_matches(self):
        seen = []
        online.fetch_model(self.model, self.dest, progress=seen.append, opener=self.opener(self.data))
        with open(self.dest, "rb") as f:
            self.assertEqual(f.read(), self.data)
        self.assertEqual(seen[-1], 1.0)
        self.assertEqual(os.listdir(os.path.dirname(self.dest)), ["m.onnx"])

    def test_refused(self):
        for data, final, why in ((self.data[:-1] + b"x", None, "damaged"), (self.data + b"x", None, "bigger"),
                                 (self.data, "https://example.com/m.onnx", "unexpected place")):
            with self.subTest(why=why), self.assertRaises(ValueError) as e:
                online.fetch_model(self.model, self.dest, opener=self.opener(data, *(final and [final] or [])))
            self.assertIn(why, str(e.exception))
            self.assertEqual(os.listdir(os.path.dirname(self.dest)), [], "nothing kept, not even the part file")
        for url in ("https://github.com/someone/else/releases/download/models-1/m.onnx", "http://github.com/Albinoboy64/sims2-tracker/releases/download/models-1/m.onnx",
                    "https://example.com/Albinoboy64/sims2-tracker/releases/download/models-1/m.onnx"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                online.fetch_model({**self.model, "url": url}, self.dest, opener=self.opener(self.data))

    def test_the_release_address_and_credit(self):
        from studio import studio_server as ss
        self.assertTrue(online.model_trusted(ss.MODEL["url"]))
        self.assertIn("/releases/download/models-1/", ss.MODEL["url"])
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(here, "studio", "vendor", "onnx", "LICENSE-siglip2.txt"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn(ss.MODEL["sha256"], text)
        self.assertIn("Apache License", text)


class Page(unittest.TestCase):
    """The switches, the routes and what the page shows."""

    def setUp(self):
        from studio import studio_server as ss
        self.ss = ss
        self.tmp = tempfile.TemporaryDirectory()
        store = type("St", (), {"path": os.path.join(self.tmp.name, "tracker.json")})()
        self.sent = []
        outer = self

        class H:
            def __init__(self):
                self.store = store

            def _send(self, code, body, kind=None, headers=None):
                outer.sent.append((code, body))
                return code
        self.h = H()

    def tearDown(self):
        self.ss._finders.clear()
        self.tmp.cleanup()

    def test_switched_off_and_listed(self):
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(here, "studio", "web", "scene.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn("const PHOTO_ONLINE = false;", js)
        self.assertFalse(self.ss.ONLINE_ON)
        for p in ("/api/studio/online/find", "/api/studio/online/picture", "/api/studio/online/model"):
            self.assertIn(p, self.ss.GET_ROUTES)
        for p in ("/api/studio/online/find", "/api/studio/online/stop"):
            self.assertIn(p, self.ss.POST_ROUTES)
        # outside links open in the browser, never in the page, and tell the site nothing
        panel = js[js.index("function onlinePanel("):js.index("function onlinePanel(") + 9000]
        self.assertEqual(panel.count('target="_blank"'), panel.count('rel="noopener noreferrer"'))
        self.assertNotIn("search.php", js[js.index("const ONLINE_KINDS"):js.index("function onlinePanel(")])

    def test_start_refused_while_off(self):
        self.assertIn("isn't switched on", self.ss.online_start(self.h, {"kind": "hair", "sex": "f"})["error"])
        self.assertIn("isn't switched on", self.ss.model_get(self.h)["error"])
        self.assertIn("/api/studio/online/model/get", self.ss.POST_ROUTES)

    def test_model_job_when_on(self):
        from unittest import mock
        import time

        def fake(model, dest, progress=None, **k):
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(b"x")
            progress(1.0)
        with mock.patch.object(self.ss, "ONLINE_ON", True), mock.patch.object(online, "fetch_model", fake):
            self.ss._model_job.clear()
            self.ss._model_job["state"] = "idle"
            self.ss.model_get(self.h)
            for _ in range(100):
                if self.ss._model_job["state"] != "running":
                    break
                time.sleep(0.02)
            self.assertEqual(self.ss._model_job["state"], "done")
            self.assertTrue(self.ss.online_find(self.h, {"kind": ["hair"], "sex": ["f"]})["model"])
            self.assertEqual(self.ss.model_get(self.h), {"model_job": {"state": "done"}})
        self.ss._model_job.clear()
        self.ss._model_job["state"] = "idle"

    def test_find_and_model(self):
        got = self.ss.online_find(self.h, {"kind": ["hair"], "sex": ["m"]})
        self.assertEqual((got["items"], got["model"], got["job"]["state"]), ([], False, "idle"))
        with self.assertRaises(self.ss.Bad):
            self.ss.online_find(self.h, {"kind": ["shoes"], "sex": ["m"]})
        self.assertIsNone(self.ss.model_bytes(self.h))
        # a file of the right size that isn't the checked one is never served
        path = self.ss.model_path(self.h)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(b"x" * 10)
        old = dict(self.ss.MODEL)
        try:
            self.ss.MODEL.update(size=10, sha256="0" * 64)
            self.assertIsNone(self.ss.model_bytes(self.h))
            import hashlib
            self.ss.MODEL.update(sha256=hashlib.sha256(b"x" * 10).hexdigest())
            self.assertEqual(self.ss.model_bytes(self.h), b"x" * 10)
        finally:
            self.ss.MODEL.clear()
            self.ss.MODEL.update(old)


if __name__ == "__main__":
    unittest.main()
