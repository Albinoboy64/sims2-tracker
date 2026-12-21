"""7.67: saves that OneDrive keeps online only are named as such, not treated as damaged or "will keep trying"."""
import os
import time
import types
import unittest
import unittest.mock

from helpers import TempCase, make_hood

import server


def settle(folder, when):
    for root, dirs, files in os.walk(folder):
        for name in files + dirs:
            os.utime(os.path.join(root, name), (when, when))


class OnlineOnlyTests(TempCase):
    def test_the_cloud_marks_are_spotted_on_the_main_file(self):
        folder = make_hood(self.hoods_dir, "N001")
        real = os.stat

        def fake_stat(path, *a, **k):
            st = real(path, *a, **k)
            if path.lower().endswith("_neighborhood.package"):
                return types.SimpleNamespace(st_file_attributes=0x400000, st_mtime=st.st_mtime)   # RECALL_ON_DATA_ACCESS
            return st
        self.assertFalse(server.online_only(folder), "an ordinary file isn't online only")
        with unittest.mock.patch("server.os.stat", fake_stat):
            self.assertTrue(server.online_only(folder))
        self.assertFalse(server.online_only(os.path.join(self.hoods_dir, "nothing here")), "a missing folder is just False")

    @unittest.skipUnless(os.name == "nt", "Windows file attributes")
    def test_a_real_offline_mark_from_windows(self):
        import ctypes
        folder = make_hood(self.hoods_dir, "N002")
        pkg = os.path.join(folder, "N002_Neighborhood.package")
        if not os.path.isfile(pkg):
            with open(pkg, "wb") as f:
                f.write(b"x")
        self.assertTrue(ctypes.windll.kernel32.SetFileAttributesW(pkg, 0x1000))   # FILE_ATTRIBUTE_OFFLINE
        try:
            self.assertTrue(server.online_only(folder))
        finally:
            ctypes.windll.kernel32.SetFileAttributesW(pkg, 0x80)   # back to normal, so the folder can be tidied

    def test_a_neighbourhood_already_read_is_live_while_the_rest_are_read(self):
        """8.43: the first reading said "Not in your game folder" of the ones it had read, until it was all done."""
        for name in ("N001", "N002"):
            settle(make_hood(self.hoods_dir, name), time.time() - 600)
        w = server.Watcher(self.store, self.data, [])
        real, seen = server.sims2data.load_neighborhood, []

        def reading(path, *a, **k):
            seen.append(sorted(w.status.values()))
            return real(path, *a, **k)
        with unittest.mock.patch("server.sims2data.load_neighborhood", reading):
            w._scan()
        self.assertEqual(seen, [["live", "live"]] * 2)

    def test_an_online_only_save_gets_its_own_message_and_isnt_counted_as_damage(self):
        folder = make_hood(self.hoods_dir, "N001")
        w = server.Watcher(self.store, self.data, [])
        with open(os.path.join(folder, "N001_Neighborhood.package"), "wb") as f:
            f.write(b"x")
        settle(folder, time.time() - 600)
        with unittest.mock.patch("server.sims2data.load_neighborhood", side_effect=OSError(22, "Invalid argument")), \
                unittest.mock.patch("server.online_only", return_value=True), \
                self.assertLogs(server.log, "WARNING") as logs:
            w._scan()
        key = next(iter(w.errors))
        self.assertIn("online only", w.errors[key])
        self.assertEqual(w.online_only, {key: "N001"})
        self.assertNotIn(key, w.read_fails, "not a sign of damage")
        self.assertIn("online only", logs.output[0])
        handler = types.SimpleNamespace(watcher=w)
        self.assertEqual(server.Handler._online_only(handler), {key.split("~")[0]: ["N001"]}, "Settings hears which folder")

        # an ordinary failure afterwards goes back to the usual message, and the online-only note goes
        settle(folder, time.time() - 500)
        with unittest.mock.patch("server.sims2data.load_neighborhood", side_effect=ValueError("bad")), \
                unittest.mock.patch("server.online_only", return_value=False), self.assertLogs(server.log, "WARNING"):
            w._scan()
        self.assertIn("keep trying", w.errors[key])
        self.assertEqual(w.online_only, {})
        self.assertEqual(w.read_fails[key], 1)


if __name__ == "__main__":
    unittest.main()
