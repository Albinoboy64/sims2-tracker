"""Hair made from a photo (29 Dec 2026): the hair maker's download and its program (studio/hairkit.py), what it leaves (studio/madehair.py), the server's
part (server_parts/photo_hair.py) and the page's list. No network, no game and no hair maker: a made-up download and a stand-in program. The package itself
is held against the game's own files in test_gamebytes. Skipped where the studio folder isn't present."""
import ast
import base64
import hashlib
import io
import json
import math
import os
import re
import struct
import subprocess
import unittest
import zipfile
import zlib
from unittest import mock

import helpers

try:
    from studio import hairkit, madehair, online
    from studio import recolour as rc
    from studio import studio_server as ss
except ImportError:
    ss = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAKER = os.environ.get("S2T_HAIR_MAKER") or os.path.join(os.path.dirname(ROOT), "downloads", "hair-maker-29dec")   # (its py and lib folders)


def png(side=1024, h=None):
    raw = zlib.compress(b"".join(b"\0" + bytes(side) for _ in range(h or side)))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))   # noqa: E731
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", side, h or side, 8, 0, 0, 0, 0)) + chunk(b"IDAT", raw) + chunk(b"IEND", b"")


def zipped(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, d in files.items():
            z.writestr(n, d)
    return b.getvalue()


PARTS = {"python.zip": ("py", zipped({"python.exe": b"not a program", "python312._pth": b"old", "python312.zip": b""})), "libs.zip": ("lib", zipped({"cv2/__init__.py": b""})),
         "dit0.onnx": ("onnx", b"a" * 5000), "ask.onnx": ("onnx", b"b" * 3000)}
URL = "https://github.com/Albinoboy64/sims2-tracker/releases/download/models-9/"


def small_kit(parts=PARTS):
    return {"url": URL, "unpacked": 9000, "files": [{"name": n, "size": len(d), "sha256": hashlib.sha256(d).hexdigest(), "to": to, **({"zip": True} if n.endswith(".zip") else {})} for n, (to, d) in parts.items()]}


class Answer(io.BytesIO):
    status, headers = 200, {}

    def geturl(self):
        return URL

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def from_shelf(parts, asked=None):
    """An opener that hands out the made-up release's files."""
    def opened(req, *a, **k):
        name = getattr(req, "full_url", req).rsplit("/", 1)[1]
        if asked is not None:
            asked.append(name)
        return Answer(parts[name][1])
    return opened


@unittest.skipUnless(ss, "Sims 2 Tracker Studio isn't here")
class TheDownload(helpers.TempCase):
    def setUp(self):
        super().setUp()
        self.kit = small_kit()
        p = mock.patch.object(hairkit, "kit", lambda: self.kit)
        p.start()
        self.addCleanup(p.stop)
        self.k = hairkit.Kit(self.tmp)

    def got(self, state="done"):
        helpers.wait_for(lambda: self.k.state()["getting"]["state"] not in ("running",), "the download to end")
        self.assertEqual(self.k.state()["getting"]["state"], state, self.k.state())

    def test_fetched_checked_and_unpacked(self):
        asked = []
        self.assertFalse(self.k.here())
        self.k.get(from_shelf(PARTS, asked))
        self.got()
        self.assertEqual(asked, list(PARTS))
        self.assertTrue(self.k.here())
        with open(os.path.join(self.k.root, "py", "python312._pth"), encoding="ascii") as f:
            self.assertEqual(f.read().split(), ["python312.zip", ".", "../lib"])   # (its own folder and the kit's libraries, nowhere else)
        self.assertEqual(sorted(os.listdir(self.k.root)), ["lib", "onnx", "py"])
        self.k.remove()
        self.assertFalse(self.k.here() or os.path.exists(self.k.root))

    def test_a_changed_file_isnt_kept_and_what_came_stays(self):
        bad = dict(PARTS, **{"ask.onnx": ("onnx", b"c" * 3000)})
        self.k.get(from_shelf(bad))
        self.got("error")
        self.assertFalse(self.k.here())
        self.assertFalse(os.path.exists(os.path.join(self.k.root, "onnx", "ask.onnx")))
        asked = []
        self.k.get(from_shelf(PARTS, asked))
        self.got()
        self.assertEqual(asked, ["ask.onnx"])

    def test_a_zip_that_climbs_out_is_refused(self):
        for name in ("../out.txt", "/out.txt", "c:/out.txt", "a/../../out.txt"):
            parts = dict(PARTS, **{"libs.zip": ("lib", zipped({name: b"x"}))})
            self.kit = small_kit(parts)
            self.k.get(from_shelf(parts))
            self.got("error")
            self.assertFalse(os.path.exists(os.path.join(self.k.root, "lib")), name)
        self.assertNotIn("out.txt", [n for _, _, fs in os.walk(self.tmp) for n in fs])

    def test_not_offered_without_an_address(self):
        self.kit = dict(self.kit, url="")
        self.assertFalse(self.k.state()["offered"])
        self.assertRaises(hairkit.KitError, self.k.get)

    def test_the_real_list(self):
        with open(os.path.join(ROOT, "studio", "hair_kit.json"), encoding="utf-8") as f:
            real = json.load(f)
        self.assertGreaterEqual(len(real["files"]), 20)
        self.assertTrue(real["url"] == "" or online.model_trusted(real["url"] + "x"))
        for m in real["files"]:
            self.assertRegex(m["sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(m["name"], r"^[\w.-]+$")
            self.assertIn(m["to"], ("py", "lib", "onnx"))
            self.assertTrue(0 < m["size"] < 2**31)   # (the most GitHub takes in one file)


class Program:
    """A stand-in for the hair maker's program."""
    def __init__(self, lines, code=0, leave=True):
        self.lines, self.code, self.leave, self.cmd = lines, code, leave, None
        self.returncode, self.pid = None, 0

    def __call__(self, cmd, cwd=None, env=None, **k):
        self.cmd, self.env = cmd, env
        if self.leave:
            with open(os.path.join(cwd, "hair.json"), "w") as f:
                f.write("{}")
        self.stdout = iter(x + "\n" for x in self.lines)
        return self

    def wait(self, *a):
        self.returncode = self.code

    def poll(self):
        return self.returncode


@unittest.skipUnless(ss, "Sims 2 Tracker Studio isn't here")
class OneHair(helpers.TempCase):
    def setUp(self):
        super().setUp()
        self.k = hairkit.Kit(self.tmp)
        self.k.here = lambda: True
        self.game = os.path.join(self.tmp, "game.json")
        with open(self.game, "w") as f:
            f.write("{}")

    def make(self, prog, again=None, processor=False):
        with mock.patch.object(hairkit.subprocess, "Popen", prog):
            job = self.k.start({"sex": 1}, {"photo.png": b"p"}, self.game, again, processor)["job"]
            helpers.wait_for(lambda: self.k.status()["state"] != "running", "the hair")
        return job, self.k.status()

    def test_done_and_made_again_from_the_same_shape(self):
        prog = Program(["progress 4 load", "note the graphics card couldn't do it (x)", "progress 100 done"])
        job, s = self.make(prog)
        self.assertEqual((s["state"], s["job"], s["notes"]), ("done", job, ["processor"]))
        self.assertNotIn("--processor", prog.cmd)
        self.assertFalse([k for k in prog.env if k.upper().startswith("PYTHON")])
        with open(os.path.join(self.k.folder(job), "shape.npz"), "wb") as f:
            f.write(b"the shape")
        two, _ = self.make(Program(["progress 100 done"]), again=job, processor=True)
        with open(os.path.join(self.k.folder(two), "shape.npz"), "rb") as f:
            self.assertEqual(f.read(), b"the shape")

    def test_the_photo_isnt_kept(self):
        """2325: not once its hair is done, nor when the tracker closed part way through one."""
        job, s = self.make(Program(["progress 100 done"]))
        self.assertEqual(sorted(os.listdir(self.k.folder(job))), ["hair.json", "job.json", "log.txt"])
        cut = os.path.join(self.k.work, "0" * 16)
        os.makedirs(cut)
        with open(os.path.join(cut, "photo.png"), "wb") as f:
            f.write(b"p")
        again = hairkit.Kit(self.tmp)
        self.assertFalse(os.path.exists(cut))
        self.assertTrue(again.folder(job))

    def test_one_done_while_nobody_looked(self):
        """2324: said until the page has shown it."""
        job, s = self.make(Program(["progress 100 done"]))
        self.assertTrue(s["unseen"])
        with open(os.path.join(self.k.folder(job), "view.png"), "wb") as f:
            f.write(b"png")
        with mock.patch.object(ss, "_hair_kit", lambda sc: self.k):
            self.assertIn("error", ss.photo_hair_view(None, None, {"job": ["0" * 16]}))
            self.assertTrue(self.k.status()["unseen"])
            self.assertIn("png", ss.photo_hair_view(None, None, {"job": [job]}))
        self.assertFalse(self.k.status()["unseen"])

    def test_one_that_failed_while_nobody_looked(self):
        """2328: said to the first page that asks, and not again."""
        self.make(Program(["error no_hair"], 1, False))
        with mock.patch.object(ss, "_hair_kit", lambda sc: self.k):
            self.assertEqual([ss.photo_hair_info(None, None, {})["job"]["unseen"] for _ in range(2)], [True, False])

    def test_why_it_couldnt(self):
        for code, words in hairkit.WORDS.items():
            _, s = self.make(Program(["error " + code], 1, False))
            self.assertEqual((s["state"], s["error"]), ("error", words))
        _, s = self.make(Program([], 1, False))
        self.assertEqual(s["state"], "error")
        self.assertTrue(s["error"])

    def test_only_the_last_few_stay(self):
        jobs = [self.make(Program(["progress 100 done"]))[0] for _ in range(hairkit.KEPT + 2)]
        self.assertLessEqual(len([n for n in os.listdir(self.k.work) if hairkit.JOB.fullmatch(n)]), hairkit.KEPT)
        self.assertTrue(self.k.folder(jobs[-1]))
        for odd in ("..", "../" + jobs[-1], "", None, "0" * 16):
            self.assertRaises(hairkit.KitError, self.k.folder, odd)

    def test_the_programs_files_are_read_by_its_python(self):
        """The hair maker's own Python is 3.12: nothing newer in its files, and nothing of the tracker's asked for."""
        folder = os.path.join(ROOT, "studio", "hair_helper")
        mine = {n[:-3] for n in os.listdir(folder) if n.endswith(".py")}
        ok = mine | {"cv2", "numpy", "onnxruntime", "scipy", "skimage", "fast_simplification", "xatlas", "json", "os", "sys", "time", "math"}
        for n in sorted(mine):
            with open(os.path.join(folder, n + ".py"), encoding="utf-8") as f:
                tree = ast.parse(f.read(), n, feature_version=(3, 12))
            for x in ast.walk(tree):
                for name in ([a.name for a in x.names] if isinstance(x, ast.Import) else [x.module or ""] if isinstance(x, ast.ImportFrom) else []):
                    self.assertIn(name.split(".")[0], ok, "%s.py" % n)


class ItsSums(unittest.TestCase):
    @unittest.skipUnless(os.path.isfile(os.path.join(MAKER, "py", "python.exe")), "set S2T_HAIR_MAKER to the hair maker's folder")
    def test_no_loose_hair_and_what_the_photo_doesnt_show(self):
        """tests/hair_checks.py in the hair maker's own Python: the photo's way round, the picture of it, loose pieces cleared, hair cut off by the photo gone on with, the hidden side filled in,
        no layer through the next, nothing left plain, ears covered, the nape closed, and all of it seen from outside only, as in the game."""
        r = subprocess.run([os.path.join(MAKER, "py", "python.exe"), "-B", os.path.join(ROOT, "tests", "hair_checks.py"), os.path.join(ROOT, "studio", "hair_helper"), os.path.join(MAKER, "lib")],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual((r.returncode, r.stdout.count("ok ")), (0, 18), r.stderr[-2000:])


def made(change=None):
    """What a finished hair leaves: a solid cap and two see-through layers, every age the same four points. (hair.json, its pictures)."""
    groups = [{"name": n, "tex": 0, "solid": n == "hair", "uv": [[0, 0], [1, 0], [0, 1], [1, 1]], "f": [0, 1, 2, 1, 3, 2], "bones": [[[7, 1.0]]] * 4} for n in ("hair", "hairalpha3", "hairalpha5")]
    at = {"v": [[0, 0, 1.8], [.1, 0, 1.8], [0, .1, 1.8], [.1, .1, 1.85]], "n": [[0, 0, 1]] * 4}
    d = {"v": 1, "groups": groups, "ages": {a: [dict(at) for _ in groups] for a in ("af", "ef", "tf", "cu", "pu")}, "pictures": [{"file": "picture0.rgba", "w": 128, "h": 128}]}
    if change:
        change(d)
    return d


@unittest.skipUnless(ss, "Sims 2 Tracker Studio isn't here")
class WhatItLeaves(helpers.TempCase):
    def left(self, d, picture=bytes(4 * 128 * 128)):
        with open(os.path.join(self.tmp, "hair.json"), "w", encoding="utf-8") as f:
            json.dump(d, f)
        with open(os.path.join(self.tmp, "picture0.rgba"), "wb") as f:
            f.write(picture)
        return madehair.read_made(self.tmp)

    def test_read_back(self):
        got = self.left(made())
        self.assertEqual([p[:2] for p in got["pictures"]], [(128, 128)])

    def test_anything_odd_is_refused(self):
        def nan(d):
            d["ages"]["af"][0]["v"][0][0] = float("nan")
        odd = [lambda d: d.update(v=2), lambda d: d.update(ages={}), lambda d: d["groups"].pop(0), lambda d: d["groups"][1].update(name="hairalpha33"), lambda d: d["groups"][2].update(name="hairalpha3"),
               lambda d: d["groups"][0].update(f=[0, 1, 4]), lambda d: d["groups"][0].update(f=[0, 1]), lambda d: d["groups"][0].update(f=[0, 1, True]), lambda d: d["groups"][0].update(tex=1),
               lambda d: d["groups"][0].update(bones=[[[65, 1.0]]] * 4), lambda d: d["groups"][0].update(bones=[[[7, .5]]] * 4), lambda d: d["groups"][0].update(bones=[[]] * 4),
               lambda d: d["ages"]["cu"].pop(), lambda d: d["ages"]["cu"][0].update(v=[[0, 0, 1]]), lambda d: d["ages"]["cu"][0]["v"][0].append(1), nan, lambda d: d["ages"]["af"][0]["v"].__setitem__(0, [0, 0, 99]),
               lambda d: d["pictures"][0].update(file="../picture0.rgba"), lambda d: d["pictures"][0].update(w=100), lambda d: d["pictures"][0].update(w=256),
               lambda d: d["groups"][0].update(f=[0, 1, 2] * (madehair.NEAR_TRIANGLES + 1))]
        for n, change in enumerate(odd):
            with self.assertRaises(madehair.HairError, msg="change %d" % n):
                self.left(made(change))
        for n in (0, 4 * 128 * 128 - 1, 4 * 128 * 128 + 1):
            self.assertRaises(madehair.HairError, self.left, made(), bytes(n))
        with open(os.path.join(self.tmp, "hair.json"), "w") as f:
            f.write("[1")
        self.assertRaises(madehair.HairError, madehair.read_made, self.tmp)

    def test_an_elders_grey_is_soft_whatever_the_colour(self):
        """As the game's own elders' hair: light, with gentle shading and no colour. (It came out hard black and white, or blue from red hair.)"""
        def shades(lab, by):
            px = [bytes(rc.rgb((max(0, lab[0] + d), lab[1], lab[2]))) + b"\xff" for d in (-2 * by, -by, 0, by, 2 * by, 4 * by)]
            return 64, 64, b"".join(px[k % 6] for k in range(64 * 64))
        for lab, by in (((8, 3, 3), 3), ((12, 2, 3), 8), ((38, 34, 42), 9), ((60, 6, 28), 7)):
            got = madehair.gone_grey([shades(lab, by), (64, 64, bytes(4 * 64 * 64))])
            seen = [rc.lab(got[0][2][k:k + 3]) for k in range(0, 4 * 60, 4)]
            light = [q[0] for q in seen]
            self.assertTrue(58 < sum(light) / len(light) < 68, (lab, light[:6]))
            self.assertTrue(12 < max(light) - min(light) < 45 and min(light) > 38, (lab, light[:6]))
            self.assertTrue(all(math.hypot(*q[1:]) < 4 for q in seen), (lab, seen[:6]))
            self.assertEqual(got[1][2][3::4], bytes(64 * 64))
        white = [shades((78, 1, 6), 3)]
        self.assertIs(madehair.gone_grey(white), white)

    def test_a_name_never_says_its_the_far_mesh(self):
        self.assertNotRegex(madehair.base_name("Lod15 hair", "0123456789abcdef"), r"lod\d")


ASKED = {"sex": 1, "kind": "wavy", "up": False, "share": [.3, .4, .1, .1, .05, .05], "marks": [[400, 450], [500, 450], [450, 500], [410, 550], [490, 550]], "processor": False}


@unittest.skipUnless(ss, "Sims 2 Tracker Studio isn't here")
class TheServersPart(helpers.TempCase):
    def test_what_the_page_asks(self):
        spec = ss._photo_hair_asked(ASKED)
        self.assertEqual(spec["ages"], ["af", "ef", "tf", "cu", "pu"])
        self.assertEqual(ss._photo_hair_asked(dict(ASKED, sex=2, share=None))["ages"], ["am", "em", "tm", "cu", "pu"])
        nan = float("nan")
        for bad in ({"sex": 3}, {"sex": True}, {"sex": "1"}, {"kind": "bald"}, {"kind": None}, {"kind": ["wavy"]}, {"up": 1}, {"processor": 1}, {"share": [1]}, {"share": [2, 0, 0, 0, 0, 0]}, {"share": [nan] * 6},
                    {"marks": None}, {"marks": ASKED["marks"][:4]}, {"marks": ASKED["marks"][:4] + [[1, nan]]}, {"marks": ASKED["marks"][:4] + [[1, 1025]]}, {"marks": ASKED["marks"][:4] + [[1, True]]}):
            with self.assertRaises(ss.Bad, msg=str(bad)):
                ss._photo_hair_asked(dict(ASKED, **bad))

    def test_its_pictures(self):
        good = base64.b64encode(png()).decode()
        self.assertEqual(ss._photo_hair_picture("data:image/png;base64," + good, "hair"), png())
        for bad in (None, "", "???", good[:40], base64.b64encode(png(512)).decode(), base64.b64encode(png(1024, 512)).decode(), "data:image/jpeg;base64," + good, "A" * 800_000):
            with self.assertRaises(ss.Bad, msg=str(bad)[:40]):
                ss._photo_hair_picture(bad, "what")

    def test_not_in_the_game_until_its_been_tried_there(self):
        with mock.patch.object(ss, "PHOTO_HAIR_IN_GAME", False), mock.patch.object(ss, "_photo_hair_made", side_effect=AssertionError("made")):
            self.assertIn("waits for its test", ss.photo_hair_put(None, None, {"job": "0" * 16})["error"])
        with mock.patch.object(ss, "PHOTO_HAIR_IN_GAME", True), mock.patch.object(ss, "_game_running", lambda: True), mock.patch.object(ss, "_photo_hair_made", side_effect=AssertionError("made")):
            self.assertIn("Close the game", ss.photo_hair_put(None, None, {"job": "0" * 16})["error"])

    def test_the_note_put_it_back_goes_by(self):
        sha, keys = "ab" * 32, ["1c0532fa:ff000001"]
        self.assertIsNone(ss._photo_hair_note(self.tmp, sha))
        ss._photo_hair_note(self.tmp, sha, keys)
        self.assertEqual(ss._photo_hair_note(self.tmp, sha), keys)
        path = os.path.join(self.tmp, "made", "photohair", sha + ".json")
        for bad in ("[]", "{", '{"keys": []}', '{"keys": ["x"]}', '{"keys": [1]}', '{"keys": %s}' % json.dumps(keys * 9)):
            with open(path, "w") as f:
                f.write(bad)
            self.assertIsNone(ss._photo_hair_note(self.tmp, sha), bad)

    def test_a_kinds_switch_is_asked_before_put_it_back(self):
        rec = {"kind": "hairstyle", "uses": ["PHOTO_HAIR_IN_GAME"]}
        for on in (False, True):
            with mock.patch.object(ss, "PHOTO_HAIR_IN_GAME", on):
                self.assertEqual(bool(ss._made_switched_on(rec)), on)

    def test_the_page_and_the_server_know_the_same_kinds(self):
        with open(os.path.join(ROOT, "studio", "web", "makerhair.js"), encoding="utf-8") as f:
            page = f.read()
        kinds = re.search(r"const KINDS = \[(.*?)\];", page, re.S).group(1)
        self.assertEqual(tuple(re.findall(r'\["(\w+)", "', kinds)), ss.PHOTO_HAIR_KINDS)
        self.assertIn("SIDE = %d" % ss.PHOTO_HAIR_SIDE, page)
        self.assertLessEqual(set(ss.PHOTO_HAIR_ROUTES), set(ss.POST_ROUTES))
        for path in re.findall(r'photohair/(\w+)[`"]', page):
            self.assertIn("/api/studio/photohair/" + path, ss.PHOTO_HAIR_ROUTES)
        with open(os.path.join(ROOT, "studio", "web", "hair_words.json"), encoding="utf-8") as f:
            words = json.load(f)
        self.assertTrue(set(ss.PHOTO_HAIR_KINDS) < set(words["words"]))
        self.assertEqual({len(v) for v in words["words"].values()}, {768})


if __name__ == "__main__":
    unittest.main()
