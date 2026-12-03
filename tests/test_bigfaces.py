"""The 3D index and the map at scale (7.19, audit SC1-SC4): custom content objects stay out of the 3D index, its
findings are saved as they come in, a stuck helper batch is read here instead, similar faces don't start again
when custom content changes and compare a sample of thousands of Sims, at most two lots are drawn at once, and
the versions list adds up a neighbourhood's folder only when it changes. Made-up files only."""
import concurrent.futures
import json
import os
import threading
import time
from unittest import mock

from helpers import T, TempCase, objd, package, txtr

import face3d
import hoodmap
import hoodversions


class ObjectsLeftOut(TempCase):
    """SC1: furniture and object recolours hold nothing a Sim wears."""

    def test_objects_are_skipped_parts_are_not(self):
        chair = package(os.path.join(self.tmp, "chair.package"), [
            (T["OBJD"], 0x7F000001, 0x41A7, objd("Chair", 0x0A000001), False),
            (T["TXTR"], 0x1C0532FA, 1, txtr("chairhair_txtr", 2, 2, b"\x01\x02\x03\xff"), False)])
        recolour = package(os.path.join(self.tmp, "recolour.package"), [
            (T["MMAT"], 0x1C0532FA, 2, b"\x00" * 16, False),
            (T["TXTR"], 0x1C0532FA, 3, txtr("tablehair_txtr", 2, 2, b"\x01\x02\x03\xff"), False)])
        hair = package(os.path.join(self.tmp, "hair.package"), [
            (T["TXTR"], 0x1C0532FA, 4, txtr("myhair_txtr", 2, 2, b"\x01\x02\x03\xff"), False)])
        found = face3d._scan_packages([(chair, True), (recolour, True), (hair, True)])
        self.assertEqual(found[chair]["tex"], {}, "custom content furniture: left out")
        self.assertEqual(found[recolour]["tex"], {}, "an object recolour: left out")
        self.assertIn("myhair_txtr", found[hair]["tex"], "a Sim's part: kept")
        game = face3d._scan_packages([(chair, False)])
        self.assertIn("chairhair_txtr", game[chair]["tex"], "the game's own packages are read as always")


class Batches(TempCase):
    """SC1: a helper batch that fails is read here; what the other helpers read is kept and reported as it comes."""

    def test_a_failed_batch_is_read_here(self):
        files = [(package(os.path.join(self.tmp, f"p{k}.package"), [(T["TXTR"], 0x1C0532FA, k, txtr(f"hair{k}_txtr", 2, 2, b"\x01\x02\x03\xff"), False)]), True)
                 for k in range(30)]
        want = face3d._scan_packages(files)

        class Pool:   # a stand-in for the helper processes: the second batch never finishes
            def __init__(self, *a, **k):
                self.n = 0

            def submit(self, fn, job):
                self.n += 1
                f = concurrent.futures.Future()
                if self.n == 2:
                    f.set_exception(concurrent.futures.TimeoutError())
                else:
                    f.set_result(fn(job))
                return f

            def shutdown(self, wait=True, cancel_futures=False):
                pass
        parts = []
        ins = face3d.Install.__new__(face3d.Install)
        ins.progress = 0.0
        with mock.patch.object(concurrent.futures, "ProcessPoolExecutor", Pool):
            got = ins._scan(files, workers=2, on_part=parts.append)
        self.assertEqual(json.dumps(got, sort_keys=True), json.dumps(want, sort_keys=True))
        self.assertEqual(sum(len(p) for p in parts), 30, "every package reported once")

    def test_findings_are_saved_as_they_come_in(self):
        files = [package(os.path.join(self.tmp, "game", f"g{k}.package"), [(T["TXTR"], 0x1C0532FA, k, txtr(f"face{k}_txtr", 2, 2, b"\x01\x02\x03\xff"), False)])
                 for k in range(450)]
        ins = face3d.Install(self.data)
        seen = []
        real = face3d._scan_packages

        def scan(jobs, owner=None, total=None):
            seen.append(os.path.exists(ins.parts_cache))
            return real(jobs, owner, total)
        with mock.patch.object(face3d.Install, "_packages", lambda self: files), mock.patch.object(face3d, "_scan_packages", scan), \
                mock.patch.object(face3d, "SAVE_EVERY", 0), mock.patch.object(face3d, "helper_count", lambda *a, **k: 1):
            ins.ready()
        self.assertEqual(seen, [False, True, True], "read 200 at a time on one core, each part saved before the next")
        with open(ins.parts_cache, encoding="utf-8") as f:
            self.assertEqual(len(json.load(f)["packages"]), 450)


class SimilarFaces(TempCase):
    """SC2."""

    def test_custom_content_doesnt_start_them_again(self):
        def looks(idx):
            model = type("M", (), {"ins": type("I", (), {"idx": idx})()})()
            return face3d.Lookalikes(model, self.data)._sig()
        game = {"pkgs": ["a.package", "b.package"], "cc_from": 2, "sig": [["a.package", 1, 1], ["b.package", 2, 2], ["", 0, 0]],
                "gmdc": {"afface_tslocator_gmdc": [0, 10, 5, 0]}}
        with_hair = {**game, "pkgs": game["pkgs"] + ["hair.package"], "sig": game["sig"][:2] + [["hair.package", 3, 3], ["dl", 0, 0]],
                     "gmdc": {**game["gmdc"], "myhair": [2, 1, 1, 0]}}
        self.assertEqual(looks(game), looks(with_hair), "new hair: the shapes stand")
        new_head = {**with_hair, "gmdc": {"afface_tslocator_gmdc": [2, 9, 9, 0]}}
        self.assertNotEqual(looks(game), looks(new_head), "custom content replacing a head mesh does count")

    def test_7_18_shapes_are_kept(self):
        idx = {"pkgs": ["a.package"], "cc_from": 1, "sig": [["a.package", 1, 1]], "gmdc": {}}
        model = type("M", (), {"ins": type("I", (), {"idx": idx})()})()
        old = face3d.Lookalikes(model, self.data)
        with open(old.path, "w", encoding="utf-8") as f:
            json.dump({"sig": [old.VERSION, face3d.BASES_VERSION, face3d.INDEX_VERSION, idx["sig"]], "files": {"x|1|1": [1.0]}}, f)
        old._load()
        self.assertEqual(old._cache, {"x|1|1": [1.0]})

    def test_thousands_of_sims_compare_against_a_sample(self):
        import random
        rnd = random.Random(7)
        few = {"%08x" % k: [rnd.random(), rnd.random()] for k in range(300)}
        near, levels = face3d.nearest(few, "00000001")
        vals = list(few.values())
        pairs = sorted(__import__("math").dist(vals[i], vals[j]) for i in range(300) for j in range(i + 1, 300))
        self.assertEqual(levels["very"], round(pairs[int(0.02 * len(pairs))], 4), "up to 1,500 Sims: every pair, as before")
        many = {"%08x" % k: [rnd.random(), rnd.random()] for k in range(4000)}
        t = time.perf_counter()
        near, levels = face3d.nearest(many, "00000001")
        self.assertLess(time.perf_counter() - t, 10)
        self.assertEqual(len(near), 60)
        self.assertTrue(0 < levels["very"] < levels["alike"] < levels["bit"])


class LotsFromAbove(TempCase):
    """SC3: a map of many lots draws at most two at a time."""

    def test_two_at_a_time(self):
        now = [0]
        most = [0]
        lock = threading.Lock()

        def draw(path, lot):
            with lock:
                now[0] += 1
                most[0] = max(most[0], now[0])
            time.sleep(0.05)
            with lock:
                now[0] -= 1
            return b"png"
        paths = []
        for k in range(6):
            p = os.path.join(self.tmp, f"N001_Lot{k}.package")
            with open(p, "wb") as f:
                f.write(b"x")
            paths.append(p)
        lot = {"x": 0, "y": 0, "w": 1, "h": 1}
        with mock.patch.object(hoodmap, "lot_from_above", draw):
            threads = [threading.Thread(target=hoodmap.cached_lot_from_above, args=(p, lot)) for p in paths]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(most[0], 2)


class VersionSizes(TempCase):
    """SC4: a neighbourhood's folder is added up again only when its save changes."""

    def test_size_by_save(self):
        folder = os.path.join(self.hoods_dir, "N001")
        package(os.path.join(folder, "N001_Neighborhood.package"), [(T["BHAV"], 1, 1, b"x" * 50, False)])
        counted = []
        real = hoodversions.folder_size

        def size(path):
            counted.append(path)
            return real(path)
        with mock.patch.object(hoodversions, "folder_size", size):
            first = hoodversions.live_size(folder, 100)
            self.assertEqual(hoodversions.live_size(folder, 100), first)
            self.assertEqual(len(counted), 1, "the same save: not added up again")
            self.assertEqual(hoodversions.live_size(folder, 101), first)
            self.assertEqual(len(counted), 2, "a new save: added up again")
        self.assertEqual(first, real(folder)[0])
