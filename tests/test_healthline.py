"""Phase 5 step 7: neighbourhood health on Today. The server keeps the four checks' raw facts for each save; the page
turns them into "3 of 4 clear"."""
import json
import os
import time

from helpers import TempCase

import healthline
import playcheck


class HealthLineTests(TempCase):
    def setUp(self):
        super().setUp()
        # Downloads notices other tests sent (one with no folder counts for every folder) are kept in healthline's
        # memory: each test starts with none, as a tracker does when it starts
        healthline._changed.clear()
        self.addCleanup(healthline._changed.clear)
        import discovery
        import stability
        # never this PC's own game or its crash dumps (a test that needs them sets its own)
        for mod, name, fake in ((discovery, "install_for", lambda location, installs=None: None),
                                (stability, "dump_reports", lambda temp_dir=None: [])):
            self.addCleanup(setattr, mod, name, getattr(mod, name))
            setattr(mod, name, fake)

    def kept_check(self, findings, finished):
        os.makedirs(os.path.join(self.data, "cc-checks"), exist_ok=True)
        with open(healthline.cc_saved_path(self.data, self.inst), "w", encoding="utf-8") as f:
            json.dump({"report": {"exists": True, "findings": findings}, "finished": finished}, f)

    def test_nothing_checked_yet_is_none_for_each_part(self):
        snap = healthline.gather(self.store, self.data, self.home)
        self.assertEqual(snap, {"save": None, "downloads": None, "crash": None, "memory": None})

    def test_the_save_checks_findings_by_title(self):
        findings = [{"level": "warn", "title": "A Sim has two records"}, {"level": "info", "title": "Spare character files"},
                    {"level": "info", "title": "A very big neighbourhood"}]
        snap = healthline.gather(self.store, self.data, self.home, findings=findings)
        self.assertEqual(snap["save"], {"warn": ["A Sim has two records"], "info": 2})

    def test_the_downloads_checks_last_result_and_a_change_since(self):
        t = time.time() - 100
        self.kept_check([{"kind": "duplicate", "level": "problem"}, {"kind": "damaged_inside", "level": "problem"},
                         {"kind": "no_game", "level": "note"}], t)
        snap = healthline.gather(self.store, self.data, self.home)
        self.assertEqual({k: snap["downloads"][k] for k in ("problems", "damaged", "changed")}, {"problems": 1, "damaged": 1, "changed": False})
        healthline._downloads_changed({"folder": os.path.join(self.game, "Downloads"), "why": "watching", "at": time.time()})
        self.assertFalse(healthline.gather(self.store, self.data, self.home)["downloads"]["changed"],
                         "the watch starting as the tracker starts isn't a change")
        healthline._downloads_changed({"folder": os.path.join(self.game, "Downloads"), "why": "changed", "at": time.time()})
        self.assertTrue(healthline.gather(self.store, self.data, self.home)["downloads"]["changed"])

    def test_a_change_counts_from_when_the_check_started(self):
        """(2234) A check lists the folder as it starts: files that came just before it are in it, however late the notice; ones that came
        while it ran aren't."""
        dl, t = os.path.join(self.game, "Downloads"), time.time() + 1000
        kept = {"report": {"exists": True, "findings": []}, "started": t, "finished": t + 60}
        for at, changed in ((t - 1, False), (t + 30, True), (t + 90, True)):
            self.assertEqual(healthline.snapshot(None, kept, at, None, None, None)["downloads"]["changed"], changed, at - t)
        self.addCleanup(healthline._changed.clear)
        healthline._downloads_changed({"folder": dl, "why": "changed", "at": t - 1})
        self.assertEqual(healthline.downloads_changed_at(dl), t - 1)

    def test_a_crash_after_the_last_good_session(self):
        logs = os.path.join(self.game, "Logs")
        os.makedirs(logs)
        with open(os.path.join(logs, "Sims2Exception 2026.12.14 18.30.00.txt"), "w") as f:   # how the game names its reports
            f.write("crash")
        install = os.path.join(self.tmp, "install")
        import discovery
        was = discovery.install_for
        discovery.install_for = lambda location, installs=None: install
        self.addCleanup(setattr, discovery, "install_for", was)
        self.store.set_setting(playcheck._key(install), {"start": 1, "end": 2})
        snap = healthline.gather(self.store, self.data, self.home, peak_for=lambda i: {"mb": 3000, "limit_mb": 4096})
        self.assertEqual(snap["crash"]["good_end"], 2)
        self.assertIsNotNone(snap["crash"]["last"], "the newest crash report's time")
        self.assertGreater(snap["crash"]["last"], snap["crash"]["good_end"])
        self.assertEqual(snap["memory"], {"mb": 3000, "limit_mb": 4096})

    def test_a_legacy_crash_dump_counts_as_a_crash(self):
        install = os.path.join(self.tmp, "install")
        import discovery
        import gamemods
        import stability
        for mod, name, fake in ((discovery, "install_for", lambda location, installs=None: install),
                                (gamemods, "install_kind", lambda path: "legacy-ea"),
                                (stability, "dump_reports", lambda temp_dir=None: [("x.dmp", 5000.0)])):
            self.addCleanup(setattr, mod, name, getattr(mod, name))
            setattr(mod, name, fake)
        self.assertEqual(healthline.gather(self.store, self.data, self.home)["crash"]["last"], 5000.0)
        gamemods.install_kind = lambda path: "ultimate"   # (other editions keep no dumps of their own)
        self.assertIsNone(healthline.gather(self.store, self.data, self.home)["crash"])

    def test_each_save_is_kept_and_the_oldest_go(self):
        for i in range(5):
            healthline.record(self.store, self.home, 100.0 + i, {"save": {"warn": [], "info": i}})
        self.store.add_health_line(self.home, 200.0, {"save": None}, keep=3)
        got = self.store.health_lines(self.home, 14)
        self.assertEqual([r["stamp"] for r in got], [103.0, 104.0, 200.0], "oldest first, at most keep")
        self.assertEqual(len(self.store.health_lines(self.home, 2)), 2)

    def test_the_answer_has_now_and_the_saves(self):
        healthline.record(self.store, self.home, 1.0, {"save": None, "downloads": None, "crash": None, "memory": None})
        got = healthline.answer(self.store, self.data, self.home)
        self.assertEqual(set(got), {"now", "saves"})
        self.assertEqual(len(got["saves"]), 1)

    def test_a_new_version_takes_its_health_with_it(self):
        healthline.record(self.store, self.home, 5.0, {"save": None})
        self.store.copy_hood_data(self.home, self.home + "x")
        self.assertEqual(len(self.store.health_lines(self.home + "x")), 1)
