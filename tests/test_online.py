"""Phase 4b group 2c: reading Mod The Sims' listings for closer custom content (studio/online.py). The network is never
touched: the fetch, the clock and the waits are stood in for."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)

import pagefiles  # noqa: E402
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


PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 40


def lf_listing(items, last=1):
    out = "".join('<a href="showthread.php?tid=%d" class=" gallerytitle " id="tid_%d">\n<h2>%s</h2></a>'
                  '<a href="showthread.php?tid=%d"><img src="xthreads_attach.php/%d_x/pic.jpg/thumb240x180" class="bigav"/></a>'
                  % (t, t, title, t, t) for t, title in items)
    return out + "".join('<a href="forumdisplay.php?fid=22&amp;page=%d&amp;filtertf_prefix=Sims2" class="pagination_page">%d</a>' % (p, p)
                         for p in range(2, last + 1))


ATS = "https://aroundthesims2.com/clothes/female/"


def ats_page(names, more=()):
    return ("".join('<img src="img/%s.jpg" width="150" height="320" alt="Dress | Robe">' % n.replace(" ", "_") for n in names)
            + "".join("<strong>%s | Robe</strong>" % n for n in names)
            + "".join('<a href="%s">next</a>' % m for m in more))


class Elsewhere(unittest.TestCase):
    """(2c) LeeFish, the Internet Archive and Around the Sims 2: listings read politely, link-only results."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        lf = "https://www.leefish.nl/mybb/forumdisplay.php?fid=%d&page=%d&filtertf_prefix=Sims2&filtertf_pfcat=%s"
        ia = json.dumps({"response": {"docs": [
            {"identifier": "ts2-wavy-dress", "title": "Wavy dress for TS2", "item_size": 2_000_000, "mediatype": "data"},
            {"identifier": "whole-site-archive", "title": "Sims 2 clothes site archive", "item_size": 3_000_000_000, "mediatype": "data"},
            {"identifier": "ts2-nude-skin", "title": "Nude skin", "item_size": 1000, "mediatype": "data"},
            {"identifier": "bad/../id", "title": "Bad", "item_size": 1000, "mediatype": "data"}]}})
        self.net = Net(pages={
            lf % (22, 1, "Bodyshop"): lf_listing([(11, "Steampunk Pigtails"), (12, "Icecream Dress"), (13, "Men's Suit")], last=2),
            lf % (22, 2, "Bodyshop"): lf_listing([(14, "Linen Dresses")], last=2),
            lf % (22, 1, "CAS"): lf_listing([(15, "Plaid skirts")]),
            lf % (7, 1, "Bodyshop"): lf_listing([]),
            online.archive_query("clothes"): ia,
            ATS + "index_adult.html": '<a href="adult_casual/casual_outfit_001.html">o</a><a href="adult_sport/sport_001.html">s</a>',
            ATS + "adult_casual/casual_outfit_001.html": ats_page(["Long dress", "Short dress"], ["casual_outfit_002.html"]),
            ATS + "adult_casual/casual_outfit_002.html": ats_page(["Dotted dress"], ["casual_outfit_001.html"]),
            ATS + "adult_sport/sport_001.html": ats_page(["Track suit"])},
            pics={"xthreads_attach": PNG, "services/img": PNG, "/img/": PNG})
        self.net.robots = ""
        self.fd = online.Finder(self.tmp.name, fetch=self.net.fetch, clock=self.net.clock, sleep=self.net.sleep)

    def tearDown(self):
        self.tmp.cleanup()

    def test_clothes_from_all_three(self):
        job = self.fd.run_places("clothes", "f", "a")
        self.assertEqual(job["state"], "done", job)
        self.assertEqual(job["notes"], [])
        got = self.fd.items("clothes", "f", "a")
        titles = {x["title"]: x["site"] for x in got}
        self.assertEqual(titles, {"Icecream Dress": "LeeFish", "Linen Dresses": "LeeFish", "Plaid skirts": "LeeFish",
                                  "Wavy dress for TS2": "the Internet Archive", "Long dress": "Around the Sims 2",
                                  "Short dress": "Around the Sims 2", "Dotted dress": "Around the Sims 2",
                                  "Track suit": "Around the Sims 2"}, "no hair, men's, adult or whole-site items")
        self.assertTrue(all(self.fd.picture(x["pic"]) for x in got))
        page = {x["title"]: x["page"] for x in got}
        self.assertEqual(page["Wavy dress for TS2"], "https://archive.org/details/ts2-wavy-dress")
        self.assertEqual(page["Dotted dress"], ATS + "adult_casual/casual_outfit_002.html")
        # each site at its own pace
        for host, gap in (("leefish.nl", 5), ("archive.org", 2), ("aroundthesims2.com", 3)):
            times = [t for u, t in self.net.calls if host in u]
            with self.subTest(host=host):
                self.assertTrue(times and all(b - a >= gap for a, b in zip(times, times[1:])), times)
        # kept a week: a second look reads nothing again but robots.txt
        n = len(self.net.calls)
        self.fd.run_places("clothes", "f", "a")
        self.assertTrue(all(u.endswith("/robots.txt") for u, _ in self.net.calls[n:]), self.net.calls[n:])
        n = len(self.net.calls)
        self.fd.run_places("hair", "f", "a")   # (LeeFish's pages kept: only the hair search and its pictures read)
        self.assertFalse([u for u, _ in self.net.calls[n:] if "forumdisplay" in u])
        self.assertEqual([x["title"] for x in self.fd.items("hair", "f", "a")], ["Steampunk Pigtails"])
        self.assertEqual(self.fd.items("clothes", "f", "c"), [i for i in self.fd.items("clothes", "f", "c") if i["site"] != "Around the Sims 2"])

    def test_one_place_refusing_or_down(self):
        base = self.net.fetch
        def fetch(url, limit=None):
            if url == "https://www.leefish.nl/robots.txt":
                return b"User-agent: *\nDisallow: /mybb/\n"
            if "archive.org" in url:
                raise OSError("down")
            return base(url, limit)
        self.fd.fetch = fetch
        job = self.fd.run_places("clothes", "f", "a")
        self.assertEqual(job["state"], "done")
        self.assertEqual(len(job["notes"]), 2, job["notes"])
        self.assertIn("LeeFish's rules", job["notes"][0])
        self.assertIn("The Internet Archive couldn't be reached", job["notes"][1])
        self.assertEqual({x["site"] for x in self.fd.items("clothes", "f", "a")}, {"Around the Sims 2"})
        self.assertFalse(any("leefish.nl/mybb" in u for u, _ in self.net.calls))

    def test_pictures_follow_each_places_rules(self):
        """(audit 20 Dec) a place whose robots.txt refused the tracker still had its kept items' pictures fetched,
        and pictures went at the place's own pace even when its robots.txt asked for a slower one."""
        pics = self.net.pics
        self.net.pics = {k: v for k, v in pics.items() if k != "xthreads_attach"}   # (LeeFish's pictures not had at first)
        self.fd.run_places("clothes", "f", "a")
        self.net.pics = pics
        base = self.net.fetch

        def fetch(url, limit=None):
            if url == "https://www.leefish.nl/robots.txt":
                return rules
            return base(url, limit)
        self.fd.fetch, rules = fetch, b"User-agent: *\nDisallow: /\n"
        n = len(self.net.calls)
        self.fd.run_places("clothes", "f", "a")
        self.assertFalse([u for u, _ in self.net.calls[n:] if "xthreads_attach" in u], "refused: no pictures from there")
        rules = b"User-agent: *\nCrawl-delay: 20\n"
        n = len(self.net.calls)
        self.fd.run_places("clothes", "f", "a")
        times = [t for u, t in self.net.calls[n:] if "xthreads_attach" in u]
        self.assertTrue(len(times) > 1 and all(b - a >= 21 for a, b in zip(times, times[1:])), times)

    def test_a_full_disk_ends_the_search(self):
        """(audit 20 Dec) a picture that couldn't be written left the search "running" for good, so no other could start."""
        from unittest import mock
        with mock.patch.object(online.safefile, "write_bytes", side_effect=OSError(28, "There is not enough space on the disk")), \
                self.assertLogs("tracker", "ERROR"):
            job = self.fd.run_places("clothes", "f", "a")
        self.assertEqual(job["state"], "error")
        self.assertIn("the drive is full", job["error"])

    def test_no_robots_file(self):
        import urllib.error
        base = self.net.fetch
        def fetch(url, limit=None):
            if url.endswith("/robots.txt"):
                raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
            return base(url, limit)
        self.fd.fetch = fetch
        self.assertEqual(self.fd.run_places("clothes", "f", "a")["notes"], [])

    def test_only_those_sites(self):
        for url in ("https://www.leefish.nl/mybb/x", "https://archive.org/services/img/x", "https://ia800.us.archive.org/x",
                    "https://aroundthesims2.com/clothes/x"):
            self.assertTrue(online.other_trusted(url), url)
        for url in ("http://archive.org/x", "https://archive.org.evil.example/x", "https://example.com/", "https://leefish.nl.example/"):
            self.assertFalse(online.other_trusted(url), url)
        with self.assertRaises(ValueError):
            online.other_get("https://example.com/", 100)
        for name in ("../x.png", "a/b.png", "x.gif", ".png"):
            self.assertIsNone(self.fd.picture(name), name)

    def test_refused_start(self):
        for args in (("clothes", "f", None, True, "x"), ("shoes", "f", None, True, "a")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.fd.start(*args)


def zipped(files):
    import io
    import zipfile
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return b.getvalue()


class Trying(unittest.TestCase):
    """(block B) The closest few into a holding folder, checked, and gone again after."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        page = lambda n, title, files: ("<title>Mod The Sims - %s</title>" % title + "".join(
            '<a class="downloadlink" href="https://chii.modthesims.info/getfile.php?file=%d&amp;v=1">%s</a>' % (fid, nm) for fid, nm in files))
        self.net = Net(pages={"https://modthesims.info/d/11": page(11, "Bob Hair", [(501, "bob.zip")]),
                              "https://modthesims.info/d/12": page(12, "Long Hair", [(502, "long.zip"), (503, "readme.zip")])},
                       pics={"file=501": zipped({"bob.package": b"DBPF" + b"\0" * 60}),
                             "file=502": zipped({"long/long.package": b"DBPF" + b"\0" * 60}),
                             "file=503": zipped({"readme.txt": b"hello"})})
        self.fd = online.Finder(self.tmp.name, fetch=self.net.fetch, clock=self.net.clock, sleep=self.net.sleep)

    def tearDown(self):
        self.tmp.cleanup()

    def test_into_the_holding_folder_politely(self):
        job = self.fd.try_run("hair", [11, 12])
        self.assertEqual(job["state"], "ready", job)
        a, b = job["items"]
        self.assertEqual((a["n"], a["title"], len(a["packages"])), (11, "Bob Hair", 1))
        self.assertEqual(len(b["packages"]), 1)
        for p in a["packages"] + b["packages"]:
            self.assertTrue(os.path.commonpath([p, self.fd.holding]) == self.fd.holding, p)
        times = [t for u, t in self.net.calls]
        self.assertTrue(all(y - x >= 31 for x, y in zip(times, times[1:])), "pages and downloads 31 s apart")
        self.assertEqual(self.fd.try_clear(), {"state": "idle"})
        self.assertFalse(os.path.exists(self.fd.holding))

    def test_a_stopped_search_doesnt_stop_a_later_try(self):
        """(audit 20 Dec) a search's Stop was left set, and every later try stopped at its first wait."""
        self.fd.job = {"state": "stopped", "stop": True}
        self.fd._last["modthesims.info"] = self.net.now   # (a request a moment ago: the try has to wait its gap)
        self.assertEqual(self.fd.try_run("hair", [11])["state"], "ready")

    def test_requests_asked_for_at_once_keep_the_gap(self):
        """(audit 20 Dec) a search and a try at once each waited from the same last request, so both asked within
        the 30 seconds Mod The Sims asks for."""
        waits = []
        self.fd._wait = waits.append   # (the clock doesn't move: three threads asking at the same moment)
        for _ in range(3):
            self.fd._get("https://modthesims.info/d/11", 31)
        self.assertEqual(waits, [31, 62])

    def test_a_search_waits_for_a_try_and_a_try_for_the_last_to_stop(self):
        import threading
        self.fd.trial = {"state": "running", "stop": False}
        with self.assertRaises(online.Busy):
            self.fd.start("hair", "f")
        self.fd.trial, gate = None, threading.Event()
        self.fd._try_thread = threading.Thread(target=gate.wait)
        self.fd._try_thread.start()
        try:
            with self.assertRaises(online.Busy):
                self.fd.try_start("hair", [11])
        finally:
            gate.set()
            self.fd._try_thread.join()

    def test_damaged_left_out(self):
        import ccscan
        from unittest import mock
        with mock.patch.object(ccscan, "deep_available", lambda: True), \
                mock.patch("studio.cc_deep.problems", lambda p, limit=1: ["its index is cut short"] if "bob" in p else []):
            job = self.fd.try_run("hair", [11, 12])
        self.assertEqual(job["items"][0]["packages"], [])
        self.assertIn("cut short", job["items"][0]["damaged"][0])
        self.assertEqual(len(job["items"][1]["packages"]), 1)

    def test_refused(self):
        for kind, numbers, who in (("glasses", [1], "af"), ("hair", [], "af"), ("hair", [1, 2, 3, 4], "af"), ("hair", ["1"], "af"),
                                   ("hair", [0], "af"), ("hair", [1], "xx"), ("hair", [1], "af;")):
            with self.subTest(kind=kind, numbers=numbers, who=who), self.assertRaises(ValueError):
                self.fd.try_start(kind, numbers, who)

    def test_their_downloads_first(self):
        files = [{"name": n} for n in ("othercolours.rar", "cfdress.rar", "afdress.rar", "pfdressmesh.rar", "dressmesh.rar",
                                        "afdressmesh.rar", "amsuit.rar", "ufscarf.rar")]
        self.assertEqual([f["name"] for f in online.pick_files(files, "af")],
                         ["afdressmesh.rar", "afdress.rar", "ufscarf.rar", "dressmesh.rar", "othercolours.rar", "cfdress.rar",
                          "pfdressmesh.rar", "amsuit.rar"])
        self.assertEqual(online.pick_files(files, "yf")[1]["name"], "afdress.rar", "young adults wear adults' clothes")

    def test_left_from_before_is_cleared(self):
        os.makedirs(os.path.join(self.fd.holding, "11"))
        online.Finder(self.tmp.name, fetch=self.net.fetch)
        self.assertFalse(os.path.exists(self.fd.holding))


class Overlay(unittest.TestCase):
    """face3d's trial index: the trial packages laid on last, the shared index untouched."""

    def test_overlay_and_planner(self):
        import face3d
        idx = {"version": face3d.INDEX_VERSION, "sig": [["a", 1, 1]], "pkgs": ["game.package", "dl.package"], "cc_from": 1,
               "gzps": {"1:1": ["old hair", 1, "", 8, [], 0, 1, 1, ""]}, "outfits": {}, "idr": {"1:x": [1]}, "tex": {"t": [0, 5]}}
        keep = json.dumps(idx, sort_keys=True)
        found = {"trial.package": {"gzps": {"1:1": ["new hair", 0, "", 8, [], 0, 1, 1, ""], "2:2": ["other", 0, "", 8, [], 0, 1, 1, ""]},
                                   "idr": {"1:x": [0]}, "tex": {"t": [0, 9]}}}
        out = face3d.overlay_index(idx, found, ["trial.package"])
        self.assertEqual(json.dumps(idx, sort_keys=True), keep, "the shared index isn't changed")
        self.assertEqual(out["pkgs"][-1], "trial.package")
        self.assertEqual(out["gzps"]["1:1"][:2], ["new hair", 2], "the trial wins, as later custom content does")
        self.assertIn("2:1:x", out["idr"])
        self.assertEqual(out["tex"]["t"], [2, 9])
        self.assertNotEqual(out["sig"], idx["sig"])
        with tempfile.TemporaryDirectory() as d:
            main = face3d.Planner.__new__(face3d.Planner)
            main.install = face3d.Install(d)
            main.install.idx = idx
            main.model, main._work = face3d.FaceModel(main.install), object()
            tp = face3d.trial_planner(main, out)
            self.assertIs(tp.install.ready(r"C:\elsewhere"), out)
            self.assertIs(main.install.idx, idx)
            self.assertIs(tp.model.ins, tp.install)
            self.assertIs(main.model.ins, main.install)
            self.assertIsNot(tp.model.meshes, main.model.meshes, "a trial mesh is never kept in the main model")
            # a mesh the trial doesn't touch is the main model's; one it adds is read through the trial install
            main.install.idx["gmdc"] = {"afface_tslocator_gmdc": [0, 1, 2, 0]}
            out["gmdc"] = {"afface_tslocator_gmdc": [0, 1, 2, 0], "afbodynew_tslocator_gmdc": [2, 1, 2, 0]}
            main.model.meshes["afface"] = "the game's face"
            self.assertEqual(tp.model.mesh("afface"), "the game's face")
            read = []
            tp.install.get = lambda kind, key, limit=None: read.append(key)
            self.assertIsNone(tp.model.mesh("afbodynew"))
            self.assertEqual(read, ["afbodynew_tslocator_gmdc"])
            self.assertNotIn("afbodynew", main.model.meshes)
            self.assertIsNone(tp.model.mesh("nowhere"))
            self.assertNotIn("nowhere", main.model.meshes, "a name neither has isn't kept as missing in the main model")
            self.assertIs(tp._work, main._work)
            self.assertIsNot(tp.tex, getattr(main, "tex", None))
            self.assertEqual(tp._tid("h", "afhairbob_black"), "t-h-afhairbob_black", "its textures' ids are its own")
            self.assertEqual(face3d.Planner._tid("h", "afhairbob_black"), "h-afhairbob_black")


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

    def test_switched_on_and_listed(self):
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        js = pagefiles.page_text(os.path.join(here, "studio", "web"), "scene.js")   # (8.33: with its parts)
        self.assertIn("const PHOTO_ONLINE = true;", js, "on since models-1 was published (15 Dec 2026)")
        self.assertTrue(self.ss.ONLINE_ON)
        for p in ("/api/studio/online/find", "/api/studio/online/picture", "/api/studio/online/model"):
            self.assertIn(p, self.ss.GET_ROUTES)
        for p in ("/api/studio/online/find", "/api/studio/online/stop"):
            self.assertIn(p, self.ss.POST_ROUTES)
        # outside links open in the browser, never in the page, and tell the site nothing
        panel = js[js.index("function onlinePanel("):js.index("function onlinePanel(") + 9000]
        self.assertEqual(panel.count('target="_blank"'), panel.count('rel="noopener noreferrer"'))
        self.assertNotIn("search.php", js[js.index("const ONLINE_KINDS"):js.index("function onlinePanel(")])

    def test_the_matching_model_is_asked_about_each_time(self):
        """2104: it said to keep it for a week, so another version's could go on being used after an update."""
        from unittest import mock
        import types
        sent = []

        def ask(tag=None):
            h = types.SimpleNamespace(headers={"If-None-Match": tag} if tag else {}, _send=lambda code, body, kind=None, extra=None: sent.append((code, body, extra)))
            self.ss.handle_get(h, "/api/studio/online/model", {})
            return sent.pop()
        with mock.patch.object(self.ss, "model_bytes", return_value=b"the model"):
            code, body, head = ask()
            self.assertEqual((code, body, head["Cache-Control"]), (200, b"the model", "private, no-cache"))
            self.assertEqual([ask(head["ETag"])[:2], ask('"another"')[:2]], [(304, b""), (200, b"the model")])

    def test_start_refused_while_off(self):
        from unittest import mock
        with mock.patch.object(self.ss, "ONLINE_ON", False):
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

    def test_already_installed_says_so(self):
        """Find online's Keep and Add on a Mod The Sims item already in Downloads: it says Installed instead of
        installing it over again (matched by the Custom content page's record of where each file came from)."""
        import ccsources
        user = os.path.join(self.tmp.name, "user")
        hood_dir = os.path.join(user, "Neighborhoods", "N001")
        os.makedirs(os.path.join(user, "Downloads", "Hair"))
        os.makedirs(hood_dir)
        for name in ("bob.package", "long.package"):
            with open(os.path.join(user, "Downloads", "Hair", name), "wb") as f:
                f.write(b"DBPF")
        src = ccsources.Sources(self.tmp.name)
        page = lambda n: {"url": "https://modthesims.info/d/%d" % n, "title": "T", "files": []}
        src.link(3, [os.path.join("Hair", "bob.package")], "https://modthesims.info/d/11", page=page(11))
        src.link(3, [os.path.join("Hair", "long.package")], "https://modthesims.info/d/12", page=page(12))
        src.link(3, [os.path.join("Hair", "gone.package")], "https://modthesims.info/d/13", page=page(13))   # (taken out since)
        src.link(3, [os.path.join("..", "Neighborhoods", "N001", "x")], "https://modthesims.info/d/14", page=page(14))
        src.link(4, [os.path.join("Hair", "bob.package")], "https://modthesims.info/d/15", page=page(15))   # (another game)
        self.h._hood = lambda raw: raw
        self.h.watcher = type("W", (), {"hood_path": staticmethod(lambda hood: hood_dir)})()
        self.h._get_planner = lambda: None
        self.assertEqual(self.ss.installed_pages(self.h, "3~Pleasantview"), [11, 12])
        self.assertEqual(self.ss.online_find(self.h, {"kind": ["hair"], "sex": ["f"], "hood": ["3~Pleasantview"]})["installed"], [11, 12])
        self.assertEqual(self.ss.online_find(self.h, {"kind": ["hair"], "sex": ["f"]})["installed"], [])
        self.assertEqual(self.ss.online_try(self.h, {"hood": ["3~Pleasantview"]})["installed"], [11, 12])
        self.assertEqual(self.ss.installed_pages(self.h, "nothing"), [])
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        js = pagefiles.page_text(os.path.join(here, "studio", "web"), "scene.js")   # (8.33: with its parts)
        panel = js[js.index("function onlinePanel("):js.index("function maker(")]
        self.assertEqual(panel.count('<span class="hint">Installed</span>'), 2, "for Add and for Keep")
        self.assertIn("!st.installed.has(x.n)", panel, "wearing an installed one isn't put back when the try ends")

    def test_hairstyles_numbers_kept(self):
        """(637, 28 Dec 2026) a Downloads hairstyle's numbers from the picture-matching model: kept by file, size and time; only asked for where the
        model is here; and nothing but numbers of the right length under a name of the right kind goes in."""
        import base64
        ss, look = self.ss, base64.b64encode(bytes(self.ss.HAIR_LOOK_BYTES)).decode()
        k = "Adult|f|cc_long_brown|C:/x/Downloads/hair.package|1234-1700000000"
        self.assertEqual((ss.hair_looks(self.h)["model"], ss.hair_looks(self.h)["looks"]), (False, {}))
        self.assertEqual(ss.hair_looks_keep(self.h, {"looks": {k: look}}), {"kept": 1})
        self.assertEqual(ss.hair_looks(self.h)["looks"], {}, "not without the model")
        path = ss.model_path(self.h)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "wb").close()
        got = ss.hair_looks(self.h)
        self.assertEqual((got["model"], got["of"], got["looks"]), (True, ss.MODEL["sha256"][:16], {k: look}))
        for bad in ({}, {"looks": {}}, {"looks": {k: look}, "x": 1}, {"looks": {k: look[:-4]}}, {"looks": {k: "!" + look[1:]}}, {"looks": {"Adult|f|afhairlong_brown": look}},
                    {"looks": {k.replace("Adult", "Baby"): look}}, {"looks": {k.replace("1234-", "../"): look}}, {"looks": {k: 5}}):
            with self.subTest(bad=str(bad)[:60]), self.assertRaises(ss.Bad):
                ss.hair_looks_keep(self.h, bad)
        with mock.patch.dict(ss.MODEL, sha256="f" * 64):   # (another model: its numbers start again)
            self.assertEqual(ss.hair_looks(self.h)["looks"], {})
        with open(ss._hair_looks_path(self.h), "w", encoding="utf-8") as f:
            f.write("{damaged")
        self.assertEqual(ss.hair_looks(self.h)["looks"], {})
        with mock.patch.object(ss, "HAIR_LOOKS_MOST", 2):   # (the oldest go)
            for n in range(3):
                ss.hair_looks_keep(self.h, {"looks": {k.replace("long", "n%d" % n): look}})
            self.assertEqual([x.split("|")[2] for x in ss.hair_looks(self.h)["looks"]], ["cc_n1_brown", "cc_n2_brown"])
        # (P1) clothes the same way, three views each, in a file of their own
        three = base64.b64encode(bytes(ss.CLOTHES_LOOKS[1])).decode()
        self.assertEqual(ss.hair_looks_keep(self.h, {"looks": {k: three}}, *ss.CLOTHES_LOOKS), {"kept": 1})
        self.assertEqual((ss.hair_looks(self.h, *ss.CLOTHES_LOOKS)["looks"], k in ss.hair_looks(self.h)["looks"]), ({k: three}, False))
        with self.assertRaises(ss.Bad):
            ss.hair_looks_keep(self.h, {"looks": {k: look}}, *ss.CLOTHES_LOOKS)
        for route, all_ in (("/api/studio/photo/clotheslooks.json", ss.GET_ROUTES), ("/api/studio/photo/clotheslook/pic.json", ss.GET_ROUTES), ("/api/studio/photo/clotheslooks", ss.POST_ROUTES),
                            ("/api/studio/photo/hairlooks.json", ss.GET_ROUTES), ("/api/studio/photo/hairlooks", ss.POST_ROUTES)):
            self.assertIn(route, all_)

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

def _follows(handler, to, start="https://example.org/x"):
    """Whether a redirect handler follows a redirect to `to` (True), or refuses it (False)."""
    import urllib.request
    try:
        return handler.redirect_request(urllib.request.Request(start), None, 302, "Found", {}, to) is not None
    except ValueError:
        return False


class Redirects(unittest.TestCase):
    def test_redirects_are_checked_before_they_are_followed(self):
        """Readiness review: other_get and the model download followed a redirect anywhere (an address on the player's
        own network included) and only checked where it ended."""
        for bad in ('http://192.168.1.1/admin', 'https://192.168.1.1/admin', 'https://127.0.0.1:8722/api/quit', 'https://localhost/x', 'http://archive.org/x'):
            self.assertFalse(_follows(online.OTHER_HOPS, bad), bad)
            self.assertFalse(_follows(online.MODEL_HOPS, bad), bad)
        self.assertTrue(_follows(online.OTHER_HOPS, "https://ia800.us.archive.org/x.jpg"))
        self.assertFalse(_follows(online.OTHER_HOPS, "https://github.com/x"))
        self.assertTrue(_follows(online.MODEL_HOPS, "https://objects.githubusercontent.com/x"))
        self.assertFalse(_follows(online.MODEL_HOPS, "https://archive.org/x"))

    def test_other_get_uses_the_checked_way(self):
        import io

        class Answer(io.BytesIO):
            def geturl(self):
                return "https://archive.org/x"

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        seen, real = [], online._open_other
        online._open_other = lambda req: seen.append(req.full_url) or Answer(b"page")
        try:
            self.assertEqual(online.other_get("https://archive.org/x", 100), b"page")
        finally:
            online._open_other = real
        self.assertEqual(seen, ["https://archive.org/x"])


if __name__ == "__main__":
    unittest.main()
