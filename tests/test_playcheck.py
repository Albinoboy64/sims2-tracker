"""(phase 4c item 5) The check before play and the record of good sessions (playcheck.py). Temporary folders only."""
import os
import shutil
import tempfile
import time
import unittest

import helpers  # noqa: F401
import gamegate
import pkgwrite
import playcheck
from test_texshrink import levels_for, txtr_bytes


class Store:
    def __init__(self):
        self.s = {}

    def setting(self, k, default=None):
        return self.s.get(k, default)

    def set_setting(self, k, v):
        self.s[k] = v


def package(path, side=256, fmt=8, count=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(pkgwrite.package_bytes([(gamegate.T_TXTR, 0x1C050000, 1, 0,
                                         txtr_bytes("t_txtr", side, side, fmt, levels_for(fmt, side, count=count)))]))


class PlayCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.user = os.path.join(self.tmp, "user")
        self.downloads = os.path.join(self.user, "Downloads")
        os.makedirs(os.path.join(self.user, "Logs"))
        os.makedirs(self.downloads)
        self.install = os.path.join(self.tmp, "game")

    def crash_report(self, when):
        t = time.localtime(when)
        name = "Sims2Exception %04d.%02d.%02d %02d.%02d.%02d.txt" % t[:6]
        with open(os.path.join(self.user, "Logs", name), "w") as f:
            f.write("crash")

    def test_a_session_without_a_crash_is_kept(self):
        st = Store()
        start = time.time() - 600
        self.assertTrue(playcheck.note_session_end(st, self.install, [self.user], start, start + 500, temp_dir=self.tmp))
        self.assertEqual(playcheck.last_good(st, self.install)["start"], round(start))

    def test_a_session_with_a_crash_is_not(self):
        st = Store()
        start = time.time() - 600
        self.crash_report(start + 60)
        self.assertFalse(playcheck.note_session_end(st, self.install, [self.user], start, start + 500, temp_dir=self.tmp))
        self.assertIsNone(playcheck.last_good(st, self.install))

    def test_an_older_crash_doesnt_count(self):
        st = Store()
        start = time.time() - 600
        self.crash_report(start - 3600)
        self.assertTrue(playcheck.note_session_end(st, self.install, [self.user], start, start + 500, temp_dir=self.tmp))

    def test_legacy_dump_counts(self):
        dumps = os.path.join(self.tmp, "TS2Legacy", "reports")
        os.makedirs(dumps)
        name = "0123abcd-0000-4000-8000-0123456789ab.dmp"
        with open(os.path.join(dumps, name), "wb") as f:
            f.write(b"MDMP")
        st = Store()
        self.assertFalse(playcheck.note_session_end(st, self.install, [self.user], time.time() - 60, time.time(), legacy=True,
                                                    temp_dir=self.tmp))

    def test_only_whats_new_is_checked(self):
        old, new = os.path.join(self.downloads, "old.package"), os.path.join(self.downloads, "sub", "new.package")
        package(old)
        package(new, side=1000, count=1)
        os.utime(old, (time.time() - 7200, time.time() - 7200))
        got = playcheck.check(self.downloads, time.time() - 3600)
        self.assertEqual(got["files"], [os.path.join("sub", "new.package")])
        self.assertEqual(got["count"], 1)
        self.assertEqual(got["gate"]["fixable"], [os.path.join("sub", "new.package")])
        self.assertFalse(got["risky"])

    def test_risky_when_near_or_refused(self):
        p = os.path.join(self.downloads, "big.package")
        package(p, side=2048)
        near = playcheck.check(self.downloads, time.time() - 60, peak={"mb": 3700, "limit_mb": 4096})
        self.assertTrue(near["risky"])
        with open(os.path.join(self.downloads, "bad.package"), "wb") as f:
            f.write(b"DBPF" + bytes(40))
        bad = playcheck.check(self.downloads, time.time() - 60)
        self.assertTrue(bad["risky"])
        self.assertIn("bad.package couldn't be read as a package", bad["gate"]["problems"])

    def test_nothing_new(self):
        got = playcheck.check(self.downloads, time.time() + 60)
        self.assertEqual((got["count"], got["gate"], got["risky"]), (0, None, False))


if __name__ == "__main__":
    unittest.main()
