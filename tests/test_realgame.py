"""tools/realgame.py, the guard that keeps the PC's real game read-only to tests (1117, 1136): the less usual ways, and what
it can't see. Each is tried in a Python of its own, against a made-up "real" game. (test_release has the usual ways.)"""
import os
import re
import subprocess
import sys
import threading
import time
import unittest

from helpers import ROOT, TempCase

START = """import os, sqlite3, subprocess, sys, threading, unittest
sys.path[:0] = [{tools!r}, {tests!r}, {root!r}]
import realgame
realgame.guard([{real!r}])
real, tmp = {real!r}, {tmp!r}
pkg = os.path.join(real, "TSData", "Objects07.package")
"""


@unittest.skipUnless(os.name == "nt", "Windows' ways")
class GuardTests(TempCase):
    def setUp(self):
        super().setUp()
        self.real = os.path.join(self.tmp, "EA Games", "The Sims 2")
        self.pkg = os.path.join(self.real, "TSData", "Objects07.package")
        os.makedirs(os.path.dirname(self.pkg))
        with open(self.pkg, "wb") as f:
            f.write(b"DBPF")

    def python(self, body, real=None, args=()):
        path = os.path.join(self.tmp, "a_try.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(START.format(tools=os.path.join(ROOT, "tools"), tests=os.path.join(ROOT, "tests"), root=ROOT, real=real or self.real, tmp=self.tmp) + body)
        env = dict(os.environ, S2T_REAL_FOLDERS=real or self.real, PYTHONIOENCODING="utf-8")
        r = subprocess.run([sys.executable, "-B", path, *args], cwd=self.tmp, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        with open(self.pkg, "rb") as f:
            self.assertEqual(f.read(), b"DBPF", r.stdout + r.stderr)
        self.assertEqual(os.listdir(self.real), ["TSData"])
        return r.returncode, r.stdout + r.stderr

    def test_the_less_usual_ways(self):
        code, out = self.python(r"""import _winapi, ctypes, shutil
k32, unc = ctypes.windll.kernel32, "\\\\localhost\\" + real[0] + "$" + real[2:]
rem = os.environ["COMSPEC"]
ways = {
    "delete, by Windows": lambda: k32.DeleteFileW(pkg), "the same again": lambda: k32.DeleteFileW(pkg),
    "move, by Windows": lambda: ctypes.WinDLL("kernel32").MoveFileExW(pkg, pkg + "x", 0), "mark, by Windows": lambda: k32.SetFileAttributesW(pkg, 1),
    "a shell line": lambda: os.system('rem "%s"' % pkg), "a program in it": lambda: subprocess.run([rem, "/c", "rem"], cwd=real),
    "a program just above it": lambda: subprocess.run([rem, "/c", "rem"], cwd=os.path.dirname(real)),
    "a program told of it": lambda: subprocess.run([rem, "/c", "rem"], env={**os.environ, "GAME": real}),
    "a program, by Windows": lambda: _winapi.CreateProcess(None, rem + " /c rem " + pkg, None, None, False, 0, None, None, None),
    "spawned": lambda: os.spawnl(os.P_WAIT, rem, "cmd", "/c", "rem " + pkg),
    "opened to be deleted": lambda: os.open(pkg, os.O_RDONLY | os.O_TEMPORARY), "opened by Windows": lambda: _winapi.CreateFile(pkg, 0x40000000, 0, 0, 3, 0, 0),
    "by the network": lambda: os.remove(os.path.join(unc, "TSData", "Objects07.package")), "made by the network": lambda: open(os.path.join(unc, "new"), "w"),
    "the folder above": lambda: os.rename(os.path.dirname(real), os.path.join(tmp, "moved")),
}
for name, way in ways.items():
    n = len(realgame.CHANGES)
    try:
        way()
        print("NOT REFUSED", name)
    except PermissionError:
        print("refused" if len(realgame.CHANGES) == n + 1 else "NOT KEPT", name)
subprocess.run([rem, "/c", "rem"], cwd=tmp, check=True)   # (and an ordinary one goes on as ever)
with open(pkg, "rb") as f, open(os.path.join(tmp, "copy"), "wb") as g:
    g.write(f.read())
print("tried", len(ways))
""")
        self.assertNotRegex(out, "NOT (REFUSED|KEPT)")
        self.assertIn("tried ", out)
        self.assertEqual(len(re.findall("(?m)^refused ", out)), int(re.search(r"tried (\d+)", out)[1]), out)
        self.assertEqual(code, 1, out)

    def test_a_folder_found_through_a_link(self):
        link = os.path.join(self.tmp, "Documents")
        subprocess.run(["cmd", "/c", "mklink", "/J", link, os.path.dirname(self.real)], check=True, capture_output=True)
        self.addCleanup(os.rmdir, link)
        code, out = self.python(f"os.remove({self.pkg!r})", real=os.path.join(link, "The Sims 2"))
        self.assertIn("refused: os.remove", out)
        self.assertEqual(code, 1, out)

    def test_a_refusal_the_code_carries_on_past_still_fails(self):
        """In a TempCase the test itself; in any other, the run (by hand, it used to say OK)."""
        body = """from helpers import TempCase

class T({base}):
    def test_it(self):
        try:
            os.remove(pkg)
        except OSError:
            pass

unittest.main()
"""
        code, out = self.python(body.replace("{base}", "TempCase"))
        self.assertEqual(code, 1, out)
        self.assertIn("something tried to change the PC's real game", out)
        code, out = self.python(body.replace("{base}", "unittest.TestCase"))
        self.assertIn("FAILED: 1 change(s) to the PC's real game refused", out)
        self.assertEqual(code, 1, out)

    def test_a_look_up_that_fails_is_not_hidden(self):
        code, out = self.python("""import discovery
def broken():
    raise RuntimeError("no registry")
discovery.quick_scan = broken
realgame.real_game_folders()
""")
        self.assertIn("RuntimeError: no registry", out)
        self.assertNotEqual(code, 0)

    def test_the_install_named_for_the_tests_is_kept_too(self):
        os.environ["S2T_TEST_GAME"] = self.real
        self.addCleanup(os.environ.pop, "S2T_TEST_GAME")
        code, out = self.python(f"realgame._folders.clear()\nos.environ['S2T_REAL_FOLDERS'] = {os.path.join(self.tmp, 'elsewhere')!r}\nrealgame.guard()\nos.remove(pkg)")
        self.assertIn("refused: os.remove", out)


class WhatTheGuardCannotSee(unittest.TestCase):
    def test_only_known_files_go_straight_to_windows(self):
        """A file opened by CreateFileW, or a Recycle Bin call, isn't announced; nor is what SQLite does after ATTACH. One more
        of these needs a look at what it's given: opened to read only, or a sys.audit line as hoodversions.recycle has."""
        known = {"CreateFileW": {"notices.py", "safefile.py", "stability.py", "tests/test_stability.py"}, "SHFileOperation": {"hoodversions.py"},
                 r"(?i:\battach\s+(database|\?|'|:)|\bvacuum\s+into)": set()}
        me = {"tests/test_realgame.py", "tools/realgame.py"}
        found = {k: set() for k in known}
        for top, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in ("dist", ".git", "__pycache__", "node_modules")]
            for n in files:
                rel = os.path.relpath(os.path.join(top, n), ROOT).replace(os.sep, "/")
                if n.endswith(".py") and rel not in me:
                    with open(os.path.join(top, n), encoding="utf-8", errors="replace") as f:
                        text = f.read()
                    for k in known:
                        if re.search(k, text):
                            found[k].add(rel)
        self.assertEqual(found, known)

    def test_studios_page_tests_wait_for_their_threads(self):
        import test_studio_page
        case = test_studio_page.StudioPage("test_studio_page")
        before, go = set(threading.enumerate()), threading.Event()
        threading.Thread(target=time.sleep, args=(0.2,), daemon=True).start()
        case._wait_for_its_threads(before)
        self.assertEqual(set(threading.enumerate()) - before, set())
        t = threading.Thread(target=go.wait, daemon=True, name="stuck")
        t.start()
        self.addCleanup(t.join)
        self.addCleanup(go.set)
        with self.assertRaisesRegex(AssertionError, "stuck"):
            case._wait_for_its_threads(before, limit=0.1)


if __name__ == "__main__":
    unittest.main()
