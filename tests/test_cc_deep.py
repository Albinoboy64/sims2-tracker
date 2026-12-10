"""Studio 0.78: the deep check (studio/cc_deep.py) and its place in the Downloads check (ccscan.deep).
In memory and temporary folders only. Skipped where the studio folder isn't present (Sims 2 Tracker Classic)."""
import os
import random
import shutil
import struct
import tempfile
import unittest

import helpers  # noqa: F401  (puts the tracker on the path)
import ccscan

try:
    from studio import cc_check as cc
    from studio import cc_deep as deep
    from studio import dbpf_write as w
    from test_ccwriter import a_mesh, an_anim, dxt1_levels
except ImportError:
    deep = None


def good():
    """A texture, a mesh and an animation as the tracker writes them."""
    return [w.texture("s2t_deep_tex", 8, 8, 4, dxt1_levels(8)), a_mesh(), an_anim()]


def raw_of(r):
    return r[4]


@unittest.skipIf(deep is None, "Studio isn't part of this copy")
class ReaderTests(unittest.TestCase):
    def test_good_files_pass(self):
        for r in good():
            deep.READERS[r[0]](raw_of(r))
        self.assertEqual(deep.problems(w.package_bytes(good())), [])

    def test_cut_short_is_found(self):
        for r in good():
            d = raw_of(r)
            with self.assertRaises(cc.Bad):
                deep.READERS[r[0]](d[:len(d) - 9])

    def test_wrong_picture_size_is_found(self):
        tex = w.texture("s2t_deep_tex", 8, 8, 4, dxt1_levels(4) + [bytes(40)])   # the 8 by 8 level needs 32 bytes
        with self.assertRaisesRegex(cc.Bad, "needs 32"):
            deep.texture(raw_of(tex))

    def test_triangle_past_its_corners_is_found(self):
        d = bytearray(raw_of(a_mesh()))
        at = bytes(d).index(struct.pack("<6H", 0, 1, 2, 1, 3, 2))
        struct.pack_into("<H", d, at + 2, 9)
        with self.assertRaisesRegex(cc.Bad, "corner"):
            deep.mesh(bytes(d))

    def test_problems_in_plain_words(self):
        d = raw_of(an_anim())
        bad = list(an_anim())
        bad[4] = d[:-6]
        got = deep.problems(w.package_bytes([tuple(bad)]))
        self.assertEqual(len(got), 1)
        self.assertNotIn("Traceback", got[0])
        self.assertTrue(got[0][0].isupper() and got[0].endswith("."), got[0])

    def test_not_a_package_gives_nothing(self):
        self.assertEqual(deep.problems(b"not a package"), [])

    def test_fuzz_never_raises_anything_else(self):
        rnd = random.Random(78)
        for r in good():
            d = raw_of(r)
            for _ in range(1500):
                b = bytearray(d)
                for _ in range(rnd.randint(1, 6)):
                    b[rnd.randrange(len(b))] = rnd.randrange(256)
                if rnd.random() < 0.3:
                    b = b[:rnd.randrange(len(b))]
                try:
                    deep.READERS[r[0]](bytes(b))
                except cc.Bad:
                    pass

    def test_fuzz_whole_packages(self):
        rnd = random.Random(7)
        raw = w.package_bytes(good())
        for _ in range(300):
            b = bytearray(raw)
            for _ in range(rnd.randint(1, 8)):
                b[rnd.randrange(len(b))] = rnd.randrange(256)
            out = deep.problems(bytes(b))
            self.assertIsInstance(out, list)
            self.assertTrue(all(isinstance(x, str) and x for x in out))


@unittest.skipIf(deep is None, "Studio isn't part of this copy")
class DownloadsTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="ccdeep-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def put(self, name, resources):
        with open(os.path.join(self.dir, name), "wb") as f:
            f.write(w.package_bytes(resources))

    def run_deep(self, cache=None, workers=1):
        planned = ccscan.plan(self.dir)
        rep = {"findings": []}
        kept = ccscan.deep(rep, planned, cache=cache, workers=workers)
        return rep, kept

    def test_report_and_cache(self):
        self.put("fine.package", good())
        bad = list(an_anim())
        bad[4] = bad[4][:-6]
        self.put("zed broken.package", [tuple(bad)])
        rep, kept = self.run_deep()
        self.assertEqual(rep["deep"], {"files": 2, "found": 1})
        [f] = rep["findings"]
        self.assertEqual((f["kind"], f["level"], f["files"]), ("damaged_inside", "problem", ["zed broken.package"]))
        self.assertEqual(rep["counts"]["problem"], 1)
        self.assertEqual(kept["fine.package"]["found"], [])
        # the second time, the kept answers are used (nothing read): a changed record proves it
        kept["fine.package"]["found"] = ["Kept answer."]
        rep2, _ = self.run_deep(cache=kept)
        self.assertEqual(sorted(x["detail"] for x in rep2["findings"])[0], "Kept answer.")

    def test_skips_what_the_normal_check_found(self):
        self.put("odd.package", [tuple(list(an_anim())[:4] + [b"x"])])
        planned = ccscan.plan(self.dir)
        rep = {"findings": [{"kind": "broken", "level": "problem", "files": ["odd.package"], "detail": "", "what": ""}]}
        ccscan.deep(rep, planned, workers=1)
        self.assertEqual([x["kind"] for x in rep["findings"]], ["broken"])
        self.assertEqual(rep["deep"]["files"], 0)

    def test_helper_processes_give_the_same(self):
        for k in range(6):
            self.put(f"f{k}.package", good())
        bad = list(an_anim())
        bad[4] = bad[4][:-6]
        self.put("g.package", [tuple(bad)])
        one, _ = self.run_deep(workers=1)
        many, _ = self.run_deep(workers=2)
        self.assertEqual(one["findings"], many["findings"])
        self.assertEqual(many["deep"], {"files": 7, "found": 1})


if __name__ == "__main__":
    unittest.main()
