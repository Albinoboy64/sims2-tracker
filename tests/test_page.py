"""The page's own code (index.html), run in an invisible Microsoft Edge window against a made-up
neighborhood: every button, panel and tab opens without a script error, names from a save can't
run as script, and the page's small helpers give the right answers. The checks themselves are in
page_checks.js, added to the page only here (never in the app).

Skipped when Edge isn't installed. Nothing here touches real saves, the network or other windows:
the server is a test one on a free port, and anything that would open File Explorer, a web page,
a folder picker or close the tracker is refused and noted."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from urllib.parse import urlparse

from helpers import TempCase, T, bhav, make_hood, package, sim

import cc
import pagefiles

import server

HERE = os.path.dirname(os.path.abspath(__file__))
EDGE = next((p for p in (os.path.join(os.environ.get(v, ""), "Microsoft", "Edge", "Application", "msedge.exe")
                         for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")) if os.path.isfile(p)), None)
NOT_IN_TESTS = {"/api/quit", "/api/shortcuts", "/api/locations/add", "/api/update", "/api/rescan", "/api/phone"}


def fixture(stamp, later=False):
    """A small neighborhood with one of everything the page draws: households on lots, a Family
    Bin household, a university student, townies, a pet, a witch, a Sim who died, a couple, a
    baby (in the second save), and a Sim whose name is HTML that would run if it weren't escaped."""
    trap = '<img src=x onerror="window.__pwned=1">'
    arthur = sim(guid="0000a001", first="Arthur", last="Roseland", age="Adult", gender="Male", household="Roseland",
                 family_id=1, career="Science", career_id="11111111", level=4 if later else 3, job="Lab Assistant",
                 aspiration="Knowledge", zodiac="Virgo", ltw="Become Mad Scientist", asp_points=1200,
                 skills={"cooking": 3.0, "mechanical": 5.0, "charisma": 2.0, "body": 1.0, "logic": 7.0, "creativity": 4.0, "cleaning": 2.0},
                 personality={"neat": 6, "outgoing": 4, "active": 3, "playful": 5, "nice": 7},
                 turn_ons=["Glasses", "Logical"], turn_offs=["Stink"], hobbies={"Science": 6.0}, hobby="Science",
                 attracted_to="Women", interests=[5.0] * 18, wants=["Gain a point of Skill"], fears=["Get fired"],
                 genes={"hair": ["Brown", "Black"], "eyes": ["Light Blue", "Dark Brown"], "skin": ["Medium", "Medium"],
                        "raw": {"1": ["00000002-0000-0000-0000-000000000000", "00000001-0000-0000-0000-000000000000"],
                                "3": ["e43f3360-3a08-4755-8b83-a0d37a6c424b", "32dee745-b6ce-419f-9e86-ae93802d2682"],
                                "2": ["00000002-0000-0000-0000-000000000000", "00000004-0000-0000-0000-000000000000"],
                                "6": ["00000002-0000-0000-0000-000000000000", "00000002-0000-0000-0000-000000000000"],
                                "5": ["nose,", ""]}},
                 tree={"parents": ["0000a009"], "spouses": ["0000a002"], "siblings": [], "children": ["0000a003"] + (["0000a005"] if later else [])},
                 partner="Beatrice Roseland (Married)", age_days_left=20, bio="Arthur moved here to study the stars.",
                 born_personality={"neat": 6, "outgoing": 4, "active": 3, "playful": 5, "nice": 3},
                 status={"club": "Science", "carrying": ["Tiki (career reward)"]})
    beatrice = sim(guid="0000a002", first="Beatrice", last="Roseland", age="Adult", gender="Female", household="Roseland",
                   family_id=1, aspiration="Family", zodiac="Cancer", ltw="Raise 6 Children to Adult", life="Witch",
                   turn_ons=["Logical"], turn_offs=["Fatness"], attracted_to="Men",
                   personality={"neat": 5, "outgoing": 6, "active": 4, "playful": 5, "nice": 5},
                   genes={"hair": ["Red", "Blond"], "eyes": ["Green", "Light Blue"], "skin": ["Light", "Light"],
                          "raw": {"1": ["00000004-0000-0000-0000-000000000000", "00000003-0000-0000-0000-000000000000"],
                                  "3": ["51c4a750-c9f4-4cfe-801c-898efc360cb7", "e43f3360-3a08-4755-8b83-a0d37a6c424b"],
                                  "2": ["00000001-0000-0000-0000-000000000000", "00000002-0000-0000-0000-000000000000"],
                                  "6": ["00000001-0000-0000-0000-000000000000", "00000001-0000-0000-0000-000000000000"],
                                  "5": ["", ""]}},
                   tree={"parents": [], "spouses": ["0000a001"], "siblings": [], "children": ["0000a003"] + (["0000a005"] if later else [])},
                   partner="Arthur Roseland (Married)", badges={"Cosmetology": "Gold"}, status={"ill": True})
    clara = sim(guid="0000a003", first="Clara", last="Roseland", age="Child", gender="Female", household="Roseland",
                family_id=1, grade="B", zodiac="Leo", school="Public", tree={"parents": ["0000a001", "0000a002"], "spouses": [], "siblings": [], "children": []},
                age_days_left=1, genes={"hair": ["Black", "Red"], "eyes": ["Dark Brown", "Green"], "skin": ["Light", "Light"],
                                        "raw": {"1": ["00000001-0000-0000-0000-000000000000", "00000004-0000-0000-0000-000000000000"]}})
    dog = sim(guid="0000a004", first="Porthos", last="Roseland", age="Adult", gender="Male", household="Roseland",
              family_id=1, species="Small dog")
    rick = sim(guid="0000b001", first="Rick", last="Contrary", age="Young Adult", household="Contrary", family_id=2,
               major="Biology", semester=3, aspiration="Popularity")
    bin_sim = sim(guid="0000c001", first="Wanda", last="Binns", age="Elder", household="Binns", family_id=3, gender="Female")
    trapper = sim(guid="0000d001", first=trap, last="<b>Bold</b>", age="Teen", household="<b>Bold</b>", family_id=4)
    grandpa = sim(guid="0000a009", first="Old", last="Roseland", age="Elder", household="", family_id=0, playable=False, dead=True,
                  tree={"parents": [], "spouses": [], "siblings": [], "children": ["0000a001"]})
    townie = sim(guid="0000e001", first="Tina", last="Townie", age="Adult", gender="Female", household="", family_id=0,
                 playable=False, group="Townies", attracted_to="Men", turn_ons=["Glasses"])
    reaper = sim(guid="0000e002", first="Grim", last="Reaper", age="Adult", household="", family_id=0, playable=False,
                 group="Grim Reaper")
    goopy = sim(guid="0000e003", first="Goopy", last="GilsCarbo", age="Adult", household="", family_id=0, playable=False, group="Townies")
    sims = [arthur, beatrice, clara, dog, rick, bin_sim, trapper, grandpa, townie, reaper, goopy]
    roseland = ["0000a001", "0000a002", "0000a003", "0000a004"]
    if later:
        sims.append(sim(guid="0000a005", first="Baby", last="Roseland", age="Baby", household="Roseland", family_id=1,
                        tree={"parents": ["0000a001", "0000a002"], "spouses": [], "siblings": ["0000a003"], "children": []}))
        roseland.append("0000a005")
    fams = [{"id": 1, "name": "Roseland", "lot": 11, "funds": 20500 if later else 18000, "household": True, "members": roseland,
             "lot_saved": stamp - 5, "area": "", "friends": 3,
             "about": "The Roselands came for the quiet <script>and stayed</script>."},
            {"id": 2, "name": "Contrary", "lot": 40, "funds": 900, "household": True, "members": ["0000b001"], "lot_saved": None,
             "area": "university"},
            {"id": 3, "name": "Binns", "lot": 0, "funds": 5000, "household": True, "members": ["0000c001"], "lot_saved": None, "area": ""},
            {"id": 4, "name": "<b>Bold</b>", "lot": 12, "funds": 30000, "household": True, "members": ["0000d001"], "lot_saved": None, "area": ""}]
    rels = [["0000a001", "0000a002", 90, 95, 8 | 2 | 16 | 32, 40], ["0000a002", "0000a001", 88, 96, 8 | 2 | 16 | 32, 35],
            ["0000a001", "0000e001", 30, 10, 1, -30], ["0000a003", "0000d001", -60, -40, 128, 0]]
    lots = [{"id": 11, "type": 0, "kind": "House", "name": "1 Rose Lane", "desc": "", "area": ""},
            {"id": 12, "type": 0, "kind": "House", "name": '<i>2</i> "Trap" Street', "desc": "<script>no</script>", "area": ""},
            {"id": 20, "type": 1, "kind": "Community lot", "name": "Town Park", "desc": "Green and quiet.", "area": ""},
            {"id": 40, "type": 0, "kind": "Dorm", "name": "Dorm One", "desc": "", "area": "university"}]
    return {"id": None, "stamp": stamp, "name": "Test Valley", "families": fams, "sims": sims, "rels": rels, "lots": lots,
            "about": "A small valley for testing.", "saved_by": {"game": "The Sims™ 2 Legacy", "version": "1.18.0.187"}}


@unittest.skipUnless(EDGE, "Microsoft Edge isn't installed")
class PageTests(TempCase):
    def setUp(self):
        super().setUp()
        make_hood(self.hoods_dir, self.CODE)
        for name, value in ((os.path.join("Hacks", "school tuning.package"), b"\x48"), (os.path.join("zz_mine", "school tuning.package"), b"\x24")):   # two mods that clash
            package(os.path.join(self.game, "Downloads", name), [(T["BCON"], 0x7F17E3A4, 0x2002, bhav("Tuning", value), False)])
        self._packages = cc.GameParts._packages
        cc.GameParts._packages = staticmethod(lambda: [])          # never read the real install in tests
        import face3d
        install = os.path.join(self.tmp, "steamapps", "common", "The Sims 2 Legacy Collection")   # a game with no First-Born fix
        os.makedirs(os.path.join(install, "EP9", "TSBin"))
        with open(os.path.join(install, "EP9", "TSBin", "Sims2EP9.exe"), "wb") as f:
            f.write(b"MZ")
        self._install_for = face3d.install_for
        face3d.install_for = lambda location: install
        t = time.time() - 3600
        for i, later in enumerate((False, True)):
            d = fixture(t + i * 600, later)
            d["id"] = self.home
            self.store.ingest(d)
        second = fixture(t - 7200, False)   # an older second neighbourhood, so switching is checked (audit TS3)
        second.update(id=f"{self.inst}~N002", name="Second Valley")
        self.store.ingest(second)
        self.store.add_note(self.home, "0000a001", "Wants a <b>lab</b> & a garden.")
        self.blocked, self.results, self.got = [], {}, threading.Event()
        case = self

        class Handler(server.Handler):
            def do_POST(self):
                path = urlparse(self.path).path
                if path == "/__page_checks":
                    n = int(self.headers.get("Content-Length") or 0)
                    case.results = json.loads(self.rfile.read(n) or b"{}")
                    case.got.set()
                    return self._send(200, {"ok": True})
                if path in NOT_IN_TESTS:
                    case.blocked.append(path)
                    return self._send(403, {"error": "not in tests"})
                return super().do_POST()

        body = pagefiles.page_bytes(server.HERE)   # (8.31: index.html with its parts in page/)
        checks, self.starts = b"", []
        for name in ("page_checks_figures.js", "page_checks_messages.js", "page_checks_finding.js", "page_checks.js"):   # (page_checks.js runs the others' checks among its own)
            with open(os.path.join(HERE, name), "rb") as f:
                checks += f.read()
                if name != "page_checks.js":
                    self.starts.append((name, checks.count(b"\n")))   # (its last line, for the line numbers below)
        self.assertNotIn(b"</script>", checks)
        at = body.index(b"<script>")
        body = body[:at] + b"<script>" + checks + b"</script>\n" + body[at:]
        # Line numbers in errors are the test page's; these turn them back into index.html's.
        self.first_line, self.added = body[:at].count(b"\n") + 1, checks.count(b"\n") + 1
        self._page, self._startfile, self._webopen = server.page, getattr(server.os, "startfile", None), server.webbrowser.open
        self._explorer, self.shown = server.show_in_explorer, []
        server.show_in_explorer = self.shown.append
        server.page = lambda: (body, server.csp_for(body))
        server.os.startfile = lambda p, *a: self.blocked.append("startfile " + str(p))
        server.webbrowser.open = lambda u, *a, **k: self.blocked.append("browser " + str(u))
        # The page sees the game as closed whatever runs on this PC: a real The Sims 2 left open (another chat's test,
        # or the owner playing) hid the after-play question and failed audit PG5/PG6 (12 Dec 2026).
        self._running_game, server.running_game = server.running_game, lambda: None
        self.httpd = self.start_server(Handler)   # its watcher isn't started: no scanning, no update check
        self.port = self.httpd.server_address[1]
        self.profile = tempfile.mkdtemp(prefix="s2t-edge-")

    def tearDown(self):
        server.page, server.webbrowser.open, server.show_in_explorer = self._page, self._webopen, self._explorer
        server.running_game = self._running_game
        cc.GameParts._packages = self._packages
        import face3d
        face3d.install_for = self._install_for
        if self._startfile:
            server.os.startfile = self._startfile
        for _ in range(20):   # Edge lets go of its profile a moment after it closes
            shutil.rmtree(self.profile, ignore_errors=True)
            if not os.path.exists(self.profile):
                break
            time.sleep(0.25)
        super().tearDown()

    # The checks come in PARTS parts, each its own Edge window and test, so the build can run them at the same time
    # (in separate processes); run one after another, they still cover everything.
    PARTS = 4

    def test_part_1(self):
        self.run_part(1)

    def test_part_2(self):
        self.run_part(2)

    def test_part_3(self):
        self.run_part(3)

    def test_part_4(self):
        self.run_part(4)

    def run_part(self, part):
        # Edge's first run imports from Internet Explorer into %TEMP% (Importer_0_4 folders, cv_debug.log) and leaves
        # them there: its temp folder is one inside the profile folder, which tearDown removes (part 9).
        tmp = os.path.join(self.profile, "temp")
        os.makedirs(tmp, exist_ok=True)
        edge = subprocess.Popen([EDGE, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                                 "--disable-extensions", "--disable-sync", "--window-size=1400,900", "--lang=en-GB",
                                 f"--user-data-dir={self.profile}", f"http://127.0.0.1:{self.port}/#part={part}/{self.PARTS}"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "TEMP": tmp, "TMP": tmp})
        try:
            finished = self.got.wait(240)   # (Studio's page takes 80 s alone: 120 was too close on a busy PC)
        finally:
            edge.terminate()
            try:
                edge.wait(15)
            except subprocess.TimeoutExpired:
                edge.kill()
        self.assertTrue(finished, "the page checks didn't finish within 4 minutes")
        r = self.results
        self.assertGreater(len(r.get("checks", [])), 10, "too few page checks ran")
        def plain(t):   # with index.html's (or page_checks.js's) line numbers, in text any console can show
            def fix(m):
                n = int(m.group(1) or m.group(2))
                if n > self.first_line + self.added:
                    return pagefiles.where(server.HERE, n - self.added)
                if n < self.first_line:
                    return pagefiles.where(server.HERE, n)
                n -= self.first_line - 1
                before = 0
                for name, last in self.starts:
                    if n <= last:
                        return f"{name} line {n - before}"
                    before = last
                return f"page_checks.js line {n - before}"
            t = re.sub(r"(?:http://)?127\.0\.0\.1:\d+/:(\d+)(?::\d+)?|\bline (\d+)", fix, str(t))
            return t.encode("ascii", "backslashreplace").decode()
        for c in r["checks"]:
            with self.subTest(plain(c["name"])):
                self.assertTrue(c["ok"], plain(c.get("why", "")))
        self.assertEqual([plain(e) for e in r.get("errors", [])], [], "script errors on the page")
        self.assertEqual(self.blocked, [], "the page asked for something the tests don't allow")
        cc_check = any(c["name"].startswith("the custom content check") for c in r["checks"])
        self.assertEqual(self.shown, [os.path.realpath(os.path.join(self.game, "Downloads", "zz_mine", "school tuning.package"))] if cc_check else [])


if __name__ == "__main__":
    unittest.main()
