"""The heavy run lock shared by the PC's projects (tools/heavylock.py). The tests use a mutex name of their own, as a
build running these tests already holds the real one."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)
import heavylock  # noqa: E402

PROBE = r"""
import ctypes, sys
k = ctypes.windll.kernel32
k.CreateMutexW.restype = ctypes.c_void_p
k.WaitForSingleObject.argtypes = (ctypes.c_void_p, ctypes.c_ulong)
h = k.CreateMutexW(None, False, sys.argv[1])
print(hex(k.WaitForSingleObject(h, 0)))
"""


@unittest.skipUnless(os.name == "nt", "Windows only")
class HeavyLockTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="s2t-test-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.status = os.path.join(self.dir, "heavy-run.json")
        self.name = "Local\\S2T-Test-" + uuid.uuid4().hex
        p = mock.patch.object(heavylock, "NAME", self.name)
        p.start()
        self.addCleanup(p.stop)
        e = mock.patch.dict(os.environ)
        e.start()
        self.addCleanup(e.stop)
        os.environ.pop(heavylock.HELD, None)

    def probe(self):
        return subprocess.run([sys.executable, "-c", PROBE, self.name], capture_output=True, text=True,
                              env=dict(os.environ, **{heavylock.HELD: ""})).stdout.strip()

    def test_held_while_running_and_let_go_after(self):
        with heavylock.heavy_run("a test", "BUILD", status=self.status):
            self.assertEqual(self.probe(), hex(heavylock.WAIT_TIMEOUT), "another process must wait")
            with open(self.status, encoding="utf-8") as f:
                info = json.load(f)
            self.assertEqual((info["project"], info["what"], info["kind"], info["pid"]),
                             ("Sims 2 Tracker", "a test", "BUILD", os.getpid()))
            self.assertEqual(os.environ.get(heavylock.HELD), "1", "children are told the lock is held")
        self.assertEqual(self.probe(), hex(heavylock.WAIT_OBJECT_0), "free again afterwards")
        self.assertFalse(os.path.exists(self.status))
        self.assertNotIn(heavylock.HELD, os.environ)

    def test_let_go_when_the_run_fails(self):
        with self.assertRaises(RuntimeError):
            with heavylock.heavy_run("a test", status=self.status):
                raise RuntimeError("tests failed")
        self.assertEqual(self.probe(), hex(heavylock.WAIT_OBJECT_0))

    def test_a_child_of_the_holder_doesnt_take_it_again(self):
        os.environ[heavylock.HELD] = "1"
        with heavylock.heavy_run("nested", status=self.status):
            self.assertFalse(os.path.exists(self.status), "a nested run writes nothing")
        self.assertEqual(self.probe(), hex(heavylock.WAIT_OBJECT_0))

    def test_a_stale_status_file_is_ignored(self):
        with open(self.status, "w", encoding="utf-8") as f:
            json.dump({"project": "Old", "what": "x", "pid": 999999999}, f)
        self.assertIsNone(heavylock.holder(self.status))
        with open(self.status, "w", encoding="utf-8") as f:
            f.write("not json")
        self.assertIsNone(heavylock.holder(self.status))


if __name__ == "__main__":
    unittest.main()
