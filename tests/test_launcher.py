"""The launcher itself (Sims 2 Tracker.exe), run with a made-up tracker (audit of 8.47, item 57): its 540 lines of C# were
only ever checked by looking for words in them. The kept launcher (tools/launcher) is copied beside a tiny stand-in for
app\\server.py, with no window and no message box (SIMS2TRACKER_NO_WINDOW) and ports well away from the owner's."""
import os
import shutil
import subprocess
import sys
import unittest

import helpers
from helpers import TempCase

import server

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import build_portable  # noqa: E402

# A tracker as the launcher sees it: /api/ping and /api/quit. FIRST_EXIT leaves at once, the first time only.
STAND_IN = r'''VERSION = "@VER@"
import http.server, json, os, sys, threading
a = sys.argv
port, data = int(a[a.index("--port") + 1]), a[a.index("--data") + 1]
with open(os.path.join(data, "starts.txt"), "a") as f:
    f.write(f"{VERSION} {port}\n")
code = @EXIT@
if code and (@ALWAYS@ or len(open(os.path.join(data, "starts.txt")).readlines()) == 1):
    sys.exit(code)
class H(http.server.BaseHTTPRequestHandler):
    def reply(self):
        body = json.dumps({"app": "sims2-tracker", "version": VERSION, "instance": "ab12", "home": "@HOME@"}, separators=(",", ":")).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self): self.reply()
    def do_POST(self):
        self.reply(); threading.Thread(target=srv.shutdown).start()
    def log_message(self, *x): pass
srv = http.server.HTTPServer(("127.0.0.1", port), H)
threading.Timer(60, srv.shutdown).start()
srv.serve_forever()
os._exit(0)
'''


@unittest.skipUnless(os.name == "nt", "Windows only")
class Launcher(TempCase):
    def setUp(self):
        super().setUp()
        self.top = os.path.join(self.tmp, "Sims 2 Tracker")
        self.mine = os.path.join(self.top, "data")
        os.makedirs(self.mine)
        shutil.copyfile(build_portable.LAUNCHER_KEPT, os.path.join(self.top, "Sims 2 Tracker.exe"))
        # this Python by way of a virtual environment's small pythonw.exe
        env = os.path.join(self.tmp, "env")
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", env], check=True, capture_output=True)
        os.makedirs(os.path.join(self.top, "runtime"))
        shutil.copyfile(os.path.join(env, "Scripts", "pythonw.exe"), os.path.join(self.top, "runtime", "pythonw.exe"))
        shutil.copyfile(os.path.join(env, "pyvenv.cfg"), os.path.join(self.top, "runtime", "pyvenv.cfg"))
        self.addCleanup(self.close)

    def app(self, folder="app", ver="9.1", code=0, always=False):
        os.makedirs(os.path.join(self.top, folder))
        with open(os.path.join(self.top, folder, "server.py"), "w", encoding="utf-8") as f:
            f.write(STAND_IN.replace("@VER@", ver).replace("@EXIT@", str(code)).replace("@ALWAYS@", str(always)).replace("@HOME@", server.home_id(self.mine)))

    def read(self, name):
        try:
            with open(os.path.join(self.mine, name), encoding="utf-8-sig") as f:
                return f.read()
        except OSError:
            return ""

    def go(self):
        env = {**os.environ, "SIMS2TRACKER_NO_WINDOW": "1", "SIMS2TRACKER_FIRST_PORT": "18900"}
        return subprocess.run([os.path.join(self.top, "Sims 2 Tracker.exe")], env=env, timeout=90).returncode

    def ping(self):
        import json
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:{int(self.read('port.txt') or 0)}/api/ping", timeout=5) as r:
            return json.load(r)["version"]

    def close(self):
        import urllib.request
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{int(self.read('port.txt') or 0)}/api/quit", data=b"{}", timeout=5).close()
        except (OSError, ValueError):
            return
        helpers.wait_for(lambda: self._stopped(), "the stand-in to close")

    def _stopped(self):
        try:
            self.ping()
            return False
        except OSError:
            return True

    def test_it_starts_the_tracker_and_a_second_click_starts_no_other(self):
        self.app()
        self.assertEqual(self.go(), 0)
        self.assertEqual(self.ping(), "9.1")
        self.assertEqual(self.go(), 0)
        self.assertEqual(len(self.read("starts.txt").splitlines()), 1)

    def test_a_new_version_that_wont_start_is_put_back(self):
        self.app(ver="9.2", code=1, always=True)
        self.app("app.previous", ver="9.1")
        with open(os.path.join(self.mine, "update-pending.txt"), "w") as f:
            f.write("9.2")
        self.assertEqual(self.go(), 0)
        self.assertEqual(self.ping(), "9.1")
        self.assertEqual(self.read("rolled-back.txt"), "9.2")
        self.assertFalse(os.path.exists(os.path.join(self.mine, "update-pending.txt")))
        self.assertTrue(os.path.isdir(os.path.join(self.top, "app.failed")))

    def test_damaged_data_is_never_answered_with_a_rollback(self):
        """(item 18) exit code 4 is dataopen.DAMAGED_EXIT."""
        self.app(ver="9.2", code=4, always=True)
        self.app("app.previous", ver="9.1")
        with open(os.path.join(self.mine, "update-pending.txt"), "w") as f:
            f.write("9.2")
        self.assertEqual(self.go(), 1)
        self.assertTrue(os.path.isdir(os.path.join(self.top, "app.previous")))
        self.assertIn("is damaged and there's no daily copy", self.read("launcher.log"))

    def test_a_tracker_in_a_game_folder_is_told_why(self):
        """(1330) never answered with a rollback either."""
        self.app(ver="9.2", code=server.GAME_FOLDER_EXIT, always=True)
        self.app("app.previous", ver="9.1")
        with open(os.path.join(self.mine, "update-pending.txt"), "w") as f:
            f.write("9.2")
        self.assertEqual(self.go(), 1)
        self.assertTrue(os.path.isdir(os.path.join(self.top, "app.previous")))
        self.assertIn("inside one of the game's own folders", self.read("launcher.log"))

    def test_a_port_another_program_has_means_another_port(self):
        self.app(code=server.PORT_BUSY_EXIT)
        self.assertEqual(self.go(), 0)
        self.assertEqual(self.ping(), "9.1")
        self.assertEqual(len(self.read("starts.txt").splitlines()), 2)
        self.assertNotIn("Rolled back", self.read("launcher.log"))

    def test_an_update_cut_short_is_finished(self):
        self.app("app.new", ver="9.2")
        self.app("app.previous", ver="9.1")
        self.assertEqual(self.go(), 0)
        self.assertEqual(self.ping(), "9.2")
        self.assertIn("Finished the update", self.read("launcher.log"))

    def test_a_copy_without_its_files_says_so(self):
        self.assertEqual(self.go(), 1)
        self.assertIn("files are missing", self.read("launcher.log"))


class KeptLauncher(unittest.TestCase):
    def test_the_kept_launcher_is_from_the_source_as_it_is(self):
        self.assertEqual(build_portable.kept_launcher(), build_portable.LAUNCHER_KEPT)
        self.assertNotIn("AssemblyVersion", build_portable.LAUNCHER_CS)   # (item 59) the same program in every release


if __name__ == "__main__":
    unittest.main()
