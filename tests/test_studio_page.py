"""Sims 2 Tracker Studio (stage 1): its page checks (studio/tests/page_checks_studio.js), its own part of the page
test, in an invisible Edge window with the same made-up neighbourhood as test_page and Studio switched on. Skipped
where the studio folder isn't present (Sims 2 Tracker Classic) or Edge isn't installed."""
import os
import threading
import time
import unittest
from unittest import mock

import helpers  # noqa: F401 - puts the tracker's folder on the path
import pagefiles
import server
import test_page

try:
    from studio import studio_server as studio
except ImportError:
    studio = None


@unittest.skipUnless(studio and test_page.EDGE, "the studio folder or Edge isn't here")
class StudioPage(test_page.PageTests):
    REAL_GAME = "Scene draws Sims from the game's own files"   # (tools/testgroup.py: reads the real game on purpose)
    PARTS = 1
    test_part_1 = test_part_2 = test_part_3 = test_part_4 = None   # (test_page runs those)

    def setUp(self):
        self.addCleanup(self._wait_for_its_threads, set(threading.enumerate()))   # (added first, so done last: its server has stopped)
        super().setUp()
        self._studio = server.STUDIO
        server.STUDIO = studio
        body = pagefiles.page_bytes(server.HERE)   # (8.31: index.html with its parts in page/)
        with open(os.path.join(server.HERE, "studio", "tests", "page_checks_studio.js"), "rb") as f:
            checks = f.read().replace(b"\r\n", b"\n")   # (529: a clone may have Windows line endings)
        if self._testMethodName == "test_studio_page":   # (1051 to 1056: the fixed set the sitting rule has to pass)
            at = os.path.join(server.HERE, "studio", "tests", "sitting_")
            with open(at + "set.js", "rb") as f, open(at + "real.json", "rb") as real, open(at + "known.json", "rb") as known:
                checks = (f.read() + b"window.sittingReal = " + real.read().rstrip() + b";\nwindow.sittingKnown = " + known.read().rstrip() + b";\n").replace(b"\r\n", b"\n") + checks
        if self._testMethodName == "test_studio_page_2":   # (the second file's checks in place of the first's, after its helpers and first check)
            with open(os.path.join(server.HERE, "studio", "tests", "page_checks_studio_2.js"), "rb") as f:
                more = f.read().replace(b"\r\n", b"\n")
            head, tail = checks.index(b"\n    });\n", checks.index(b"  async function run() {")) + len(b"\n    });\n"), checks.rindex(b"    const rest = errors.splice(0);")
            checks = checks[:head] + more + checks[tail:]
        self.assertNotIn(b"</script>", checks)
        at = body.index(b"<script>")
        body = body[:at] + b"<script>" + checks + b"</script>\n" + body[at:]
        self.first_line, self.added = body[:at].count(b"\n") + 1, checks.count(b"\n") + 1
        server.page = lambda: (body, server.csp_for(body))
        # (0.84) a Sim's voices without the real game's files: naming them reads every installed pack (about 20 s)
        lines = mock.patch.object(studio, "voice_lines", lambda h, code: {
            "speaker": code, "name": "Adult woman, voice A", "moods": [["laugh", "Laughing", 1], ["talk", "Chatting", 1]],
            "lines": [["React, laugh, mild, gig", "laugh", [["base-voice3", "ff000001"]]], ["Soc, talk, read", "talk", [["base-voice3", "ff000002"]]]]})
        lines.start()
        self.addCleanup(lines.stop)

    def _wait_for_its_threads(self, before, limit=60):
        """(audit item 1117) Studio reads the game's files on threads of its own. They ran on for up to 3 seconds after
        the test, into the next one and whatever it had swapped, so the test waits until they've finished."""
        end = time.monotonic() + limit
        for t in set(threading.enumerate()) - before:
            t.join(max(0.0, end - time.monotonic()))
        left = [t.name for t in set(threading.enumerate()) - before]
        self.assertEqual(left, [], "still running after the test")

    def tearDown(self):
        server.STUDIO = self._studio
        super().tearDown()

    def test_studio_page(self):
        self.run_part(1)

    def test_studio_page_2(self):
        self.run_part(1)


if __name__ == "__main__":
    unittest.main()
