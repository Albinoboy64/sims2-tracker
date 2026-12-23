"""Audit of 8.47, items 39 to 51: the page's settings kept with the tracker's data, and a page that can't start says so."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

import helpers
from helpers import TempCase

import pagefiles
import server
import uiprefs
from test_page import EDGE


class UiPrefs(TempCase):
    def test_changes_are_kept_and_counted(self):
        s = self.store
        self.assertEqual(uiprefs.read(s), {"rev": 0, "prefs": {}})
        self.assertEqual(uiprefs.change(s, {"set": {"theme": "dark", "views": [{"n": 1}]}, "whole": True}), 1)
        self.assertEqual(uiprefs.change(s, {"set": {"theme": "light"}}), 2)
        self.assertEqual(uiprefs.change(s, {"set": {"theme": "light"}}), 2)   # the same again changes nothing
        self.assertEqual(uiprefs.read(s), {"rev": 2, "prefs": {"theme": "light", "views": [{"n": 1}]}})
        # a second window sending everything it has never writes over what's kept: 0 says take the tracker's
        self.assertEqual(uiprefs.change(s, {"set": {"theme": "auto"}, "whole": True}), 0)
        self.assertEqual(uiprefs.read(s)["prefs"]["theme"], "light")

    def test_a_used_windows_settings_take_the_place_of_a_new_ones(self):
        """(plan 303) what a new window sent is marked so; only the rev that was read can be written over, and it's kept."""
        s = self.store
        self.assertEqual(uiprefs.change(s, {"set": {"theme": "auto"}, "whole": True, "used": False}), 1)
        self.assertEqual(uiprefs.change(s, {"set": {"rows": 32}}), 2)
        self.assertEqual(uiprefs.read(s), {"rev": 2, "prefs": {"theme": "auto", "rows": 32}, "used": False})
        self.assertEqual(uiprefs.change(s, {"set": {"theme": "dark"}, "whole": True, "used": True, "over": 1}), 0, "changed since it was read")
        self.assertEqual(uiprefs.change(s, {"set": {"theme": "dark"}, "whole": True, "used": True, "over": 2}), 3)
        self.assertEqual(uiprefs.read(s), {"rev": 3, "prefs": {"theme": "dark"}, "used": True})
        self.assertEqual(s.setting(uiprefs.KEY_BEFORE)["prefs"], {"theme": "auto", "rows": 32})

    def test_a_damaged_row_reads_as_none(self):
        with self.store.conn:
            self.store.conn.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (uiprefs.KEY, "{half"))
        self.assertEqual(uiprefs.read(self.store), {"rev": 0, "prefs": {}})
        self.assertEqual(uiprefs.change(self.store, {"set": {"a": 1}, "whole": True}), 1)

    def test_bad_changes_change_nothing(self):
        s = self.store
        uiprefs.change(s, {"set": {"a": 1}})
        for body in ({}, {"set": []}, {"set": {"": 1}}, {"set": {"x" * 121: 1}}, {"set": {"bad\nname": 1}},
                     {"set": {"big": "x" * 1_000_001}}, {"set": {str(i): i for i in range(1001)}}):
            self.assertIsNone(uiprefs.change(s, body))
        self.assertEqual(uiprefs.read(s), {"rev": 1, "prefs": {"a": 1}})
        s.set_setting(uiprefs.KEY, {"rev": "x"})   # a damaged row reads as none
        self.assertEqual(uiprefs.read(s)["rev"], 0)


@unittest.skipUnless(EDGE, "Microsoft Edge isn't installed")
class PageThatCantStart(TempCase):
    def test_a_slip_in_a_part_is_said_and_logged(self):
        """(item 41) the window used to sit on "Starting…" with nothing in tracker.log."""
        body = pagefiles.page_bytes(server.HERE)
        at = body.index(b'"use strict";\n') if b'"use strict";\n' in body else body.index(b'"use strict";')
        body = body[:at] + b"const slip = ;\n" + body[at:]
        was, server.page = server.page, lambda: (body, server.csp_for(body))
        self.addCleanup(setattr, server, "page", was)
        port = self.start_server(server.Handler).server_address[1]
        profile = tempfile.mkdtemp(prefix="s2t-edge-")
        self.addCleanup(shutil.rmtree, profile, True)
        with self.assertLogs(server.log, "WARNING") as logged:
            r = subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions", "--disable-sync",
                                f"--user-data-dir={profile}", "--virtual-time-budget=4000", "--dump-dom", f"http://127.0.0.1:{port}/"],
                               capture_output=True, timeout=60, env={**os.environ, "TEMP": profile, "TMP": profile})
            helpers.wait_for(lambda: any("Page error (start)" in x for x in logged.output), "the error in tracker.log")
        dom = r.stdout.decode("utf-8", "replace")
        self.assertIn("<h2>The page couldn't start</h2>", dom)
        self.assertIn("SyntaxError", json.dumps(logged.output) + dom)


if __name__ == "__main__":
    unittest.main()
