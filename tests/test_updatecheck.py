"""7.69: the update check runs a few seconds after every start, on its own, and tries again while GitHub can't be reached."""
import threading
import time
import unittest
import unittest.mock

from helpers import TempCase, wait_for

import server


class FakeUpdater:
    def __init__(self, error=None):
        self.calls, self.error = 0, error

    def check(self):
        self.calls += 1
        return {"error": self.error}


class UpdateCheckTests(TempCase):
    def watcher(self, fake):
        w = server.Watcher(self.store, self.data, [])
        p = unittest.mock.patch("server.UPDATER", fake)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(w.stop_event.set)
        return w

    def test_the_launch_check_doesnt_wait_for_the_first_read_of_the_saves(self):
        fake = FakeUpdater()
        w = self.watcher(fake)
        w.started = time.time() - server.UPDATE_START   # (so the test needn't wait 3 seconds)
        with unittest.mock.patch("server.UPDATE_START", 0.05):
            threading.Thread(target=w._launch_update_check, daemon=True).start()
            wait_for(lambda: fake.calls == 1, "the check at start")
        self.assertTrue(w._update_checked_this_run)
        w._hk_update(time.time())   # the regular jobs then leave it for a day
        time.sleep(0.1)
        self.assertEqual(fake.calls, 1)

    def test_a_failed_check_is_tried_again_in_10_minutes(self):
        fake = FakeUpdater(error="Couldn't reach GitHub to check for updates. Are you online?")
        w = self.watcher(fake)
        now = w.started + 5
        w._hk_update(now)
        wait_for(lambda: w._update_retry_at is not None, "a retry time after the failed check")
        self.assertAlmostEqual(w._update_retry_at - time.time(), server.UPDATE_RETRY, delta=5)
        w._hk_update(time.time() + 60)   # not yet
        time.sleep(0.1)
        self.assertEqual(fake.calls, 1)
        fake.error = None
        w._hk_update(w._update_retry_at + 1)
        wait_for(lambda: fake.calls == 2, "the second try")
        time.sleep(0.1)
        self.assertIsNone(w._update_retry_at, "a check that got through stops the retries")

    def test_no_check_when_the_player_turned_it_off_or_in_the_first_seconds(self):
        fake = FakeUpdater()
        w = self.watcher(fake)
        w._hk_update(w.started + 1)
        self.store.set_setting("update_auto", False)
        w._hk_update(w.started + 100)
        time.sleep(0.1)
        self.assertEqual(fake.calls, 0)


if __name__ == "__main__":
    unittest.main()
