"""Sims 2 Tracker Studio (stage 1): its server part, studio/studio_server.py. Studio is switched on only when its folder
is here and the tracker is asked for it; scenes are kept in the tracker's data folder, checked against a fixed layout;
its routes refuse other websites and anything that isn't what its page sends. Skipped where the studio folder isn't
present (Sims 2 Tracker Classic)."""
import base64
import contextlib
import ctypes
import hashlib
import http.client
import io
import json
import math
import os
import random
import re
import struct
import sys
import shutil
import tempfile
import threading
import time
import types
import unittest
from unittest import mock
import urllib.error
import zipfile

from helpers import TempCase, package

import pagefiles
import server

try:
    from studio import studio_server as studio
except ImportError:
    studio = None
try:
    from studio import sound
    from studio import video
except ImportError:
    sound = video = None

CROSS_SITE = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "cors", "Sec-Fetch-Dest": "empty"}


def a_scene(**over):
    pose = {"q": [[0, 0, 0, 1]] * 3, "t": [[0, 0, 0], [0, 0.1, 0], [0, 0.2, 0]]}
    sc = {"v": 1, "name": "Roselands at home", "hood": "1~N001",
          "sims": [{"guid": "0000a001", "name": "Arthur Roseland", "stance": "", "with": "", "expr": "smile", "hands": "",
                    "seat": None, "place": {"x": 0, "y": 0, "turn": 0.5}, "pose": pose, "hidden": False, "locked": False},
                   {"guid": "0000a002", "name": "Beatrice Roseland", "stance": "c-hug-b", "with": "0000a001", "expr": "",
                    "hands": "fist", "seat": {"item": 0, "slot": 1}, "place": {"x": -0.7, "y": 0, "turn": 0}, "pose": None}],
          "items": [{"key": "sofa", "label": "Sofa", "place": {"x": 0, "y": -1, "turn": 0}}],
          "camera": {"yaw": 0.2, "pitch": 10, "zoom": 1.5, "lift": 0, "pan": [0, 0]}, "backdrop": "dark", "pair": "", "couple": "hug"}
    sc.update(over)
    return sc



def paint_png(w, h):
    """A small see-through PNG (a page's layer), red on its left half."""
    import struct
    import zlib
    rows = b"".join(b"\0" + b"".join(bytes((255, 0, 0, 255)) if x < w // 2 else bytes(4) for x in range(w)) for _ in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


@unittest.skipUnless(studio, "the studio folder isn't here")
class StudioSources(unittest.TestCase):
    def test_no_two_functions_share_a_name(self):
        """(0.24) a second function of the same name silently replaces the first (Photo once opened A Sim from a photo)."""
        import collections
        web = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "web")
        for name in ("scene.js", "shell.js", "s3math.js", "s3view.js", "musicvideo.js", "gamedance.js", "dances.js", "mp4write.js", "videoedit.js", "videomake.js", "maker.js"):
            src = pagefiles.page_text(web, name)   # (8.33: scene.js with its parts in web/scene/)
            names = re.findall(r"^\s{2}(?:async\s+)?function\s+(\w+)\s*\(", src, re.M) + re.findall(r"^\s{2}(?:const|let)\s+(\w+)\s*=", src, re.M)
            with self.subTest(file=name):
                self.assertEqual([k for k, c in collections.Counter(names).items() if c > 1], [])


    def test_maker_badges_follow_the_switches(self):
        """(Short sitting, 16 Dec) Make for the game's cards said "Needs a game test" for walls and floors after they were
        switched on in 8.04: the badge was written in the page by hand. Each card's badge must match its switch."""
        web = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "web")
        with open(os.path.join(web, "maker.js"), encoding="utf-8") as f:
            js = f.read()
        badges = dict(re.findall(r'\{key: "([a-z]+)", title: "[^"]*", text: "[^"]*", status: "([a-z]+)"', js))
        switches = {"furniture": studio.FURNITURE_IN_GAME, "paintings": studio.FURNITURE_IN_GAME, "makeup": studio.MAKEUP_IN_GAME,
                    "eyes": studio.EYES_IN_GAME, "accessories": studio.ACCESSORIES_IN_GAME,
                    "walls": studio.COVERINGS_IN_GAME, "skins": studio.SKINS_IN_GAME,
                    "hairstyles": studio.HAIRSTYLES_IN_GAME, "tables": studio.MEASURED_IN_GAME,
                    "decor": studio.DECOR_IN_GAME, "photohair": studio.PHOTO_HAIR_IN_GAME}
        self.assertEqual(set(switches) - set(badges), set(), badges)
        for key, on in switches.items():
            self.assertEqual(badges[key], "ready" if on else "test", key)

    def test_page_knows_the_scene_movement_limit(self):
        """(0.28) the page checks copied movement against the same limit the tracker checks when a scene saves."""
        web = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "web")
        got = re.search(r"const MAX_SCENE_MOTION = (\d+);", pagefiles.page_text(web, "scene.js"))   # (8.33: with its parts)
        self.assertIsNotNone(got)
        self.assertEqual(int(got.group(1)), studio.MAX_SCENE_MOTION)


class GameDances(unittest.TestCase):
    """(1.05, plan A) Dance as the game does: the tracker gives only the game's own dance clips, by name."""

    def test_only_dance_clips_by_name(self):
        for name in ("a-solodance-rave-beg-posaheadbob", "a-dance-shy-loopstep", "a-slapdance-turnleft", "a-firedance-teach-ee-fail",
                     "a2a-poplocking-dancer-failure-loop2", "a-signatureidle-hobby-dance-practiceposes-start", "a2a-couplesdance-rave-join-sima-start"):
            self.assertTrue(studio.GAME_DANCE_SOLO.fullmatch(name), name)
        for name in ("a-walk", "a-solodance-rave-../x", "c-solodance-rave-beg-posaheadbob", "a-solodance-rave-beg-posaheadbob ", "a-sit-dining"):
            self.assertFalse(studio.GAME_DANCE_SOLO.fullmatch(name), name)
        for name in ("a2a-slowdance-sima-loop1", "a2a-slowdance-dipkiss-loop-dippee", "a2a-closedance-simsb-endgood", "a2a-couplesdance-rave-dif-simb-posabackbend"):
            self.assertTrue(studio.GAME_DANCE_PAIR.fullmatch(name), name)
        self.assertFalse(studio.GAME_DANCE_PAIR.fullmatch("a-solodance-rave-beg-posaheadbob"))

    def test_every_clip_the_page_asks_for_is_allowed(self):
        """Each clip name written in gamedance.js is one the tracker gives (a clip it refused would stop the dance)."""
        web = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "web")
        with open(os.path.join(web, "gamedance.js"), encoding="utf-8") as f:
            src = f.read()
        whole = [n for n in re.findall(r'"(a2?a?-[a-z0-9-]+)"', src) if not n.endswith("-")]
        self.assertGreater(len(whole), 10)
        for n in whole:
            self.assertTrue(studio.GAME_DANCE_SOLO.fullmatch(n) or studio.GAME_DANCE_PAIR.fullmatch(n), n)

    def test_mirroring_twice_gives_the_clip_back(self):
        q0 = (0.0, 0.0, 0.0, 1.0)
        tilt = (0.0, 0.0, math.sin(0.2), math.cos(0.2))
        sk = {"root": {"bone": 0, "parent": None, "q": q0, "t": (0, 0, 0)},
              "l_arm": {"bone": 1, "parent": "root", "q": tilt, "t": (-0.2, 0, 1.4)},
              "r_arm": {"bone": 2, "parent": "root", "q": (0.0, 0.0, -math.sin(0.2), math.cos(0.2)), "t": (0.2, 0, 1.4)}}
        lift = (math.sin(0.4), 0.0, 0.0, math.cos(0.4))
        frame = [*q0, 0.0, 0.0, 0.0, *lift, -0.2, 0.1, 1.4, *sk["r_arm"]["q"], 0.2, 0.0, 1.4]
        fr = {"bones": [0, 1, 2], "frames": 1, "data": base64.b64encode(struct.pack("<21f", *frame)).decode(), "morph": None}
        once = studio._mirrored_frames(sk, fr)
        got = struct.unpack("<21f", base64.b64decode(once["data"]))
        self.assertAlmostEqual(got[14 + 4], 0.2, places=5)     # (the left arm's place is now the right's, mirrored)
        self.assertAlmostEqual(got[14 + 5], 0.1, places=5)
        back = struct.unpack("<21f", base64.b64decode(studio._mirrored_frames(sk, once)["data"]))
        for a, b in zip(back, struct.unpack("<21f", struct.pack("<21f", *frame))):
            self.assertAlmostEqual(a, b, places=5)


class CaptureHelper(TempCase):
    """(0.32) The capture helper: an optional program on this PC only. The tests never start it: they check a video
    sent in pieces, a helper that isn't there, and that only the helper's own kind of answer is taken."""

    def setUp(self):
        super().setUp()
        from studio import helper
        self.helper = helper
        self.old = os.environ.get(helper.HELPER_ENV)
        os.environ[helper.HELPER_ENV] = os.path.join(self.tmp, "no-helper")   # (never the real one)
        self.folder = os.path.join(self.tmp, "videos")

    def tearDown(self):
        for tok in list(self.helper._uploads):   # (uploads the tests left half-way: their temporary files go)
            self.helper._drop(tok)
        if self.old is None:
            os.environ.pop(self.helper.HELPER_ENV, None)
        else:
            os.environ[self.helper.HELPER_ENV] = self.old
        super().tearDown()

    def test_helper_files_tidied(self):
        """(Part 9) the tracker closing takes a half-sent video's and a job's files out of %TEMP%, and ones a tracker
        that stopped without closing left a day or more ago go when the next upload starts (a temporary folder stands
        in for %TEMP%)."""
        h = self.helper
        tmpdir = os.path.join(self.tmp, "temp")
        os.makedirs(tmpdir)
        with mock.patch.object(tempfile, "tempdir", tmpdir):
            old, new, other = (os.path.join(tmpdir, n) for n in ("studio-up-abc_1.part", "studio-helper-xyz.json", "studio-up-keep.txt"))
            for p in (old, new, other):
                open(p, "wb").close()
            os.utime(old, (time.time() - 2 * 86400,) * 2)
            gone, kept = (os.path.join(tmpdir, n) for n in ("studio-gvhmr-abc_12", "studio-gvhmr-new"))   # (2239: the helper's working folder, with the part cut out)
            for p in (gone, kept):
                os.makedirs(os.path.join(p, "out"))
            os.utime(gone, (time.time() - 2 * 86400,) * 2)
            a = h.upload_part(self.folder, {"index": 0, "data": base64.b64encode(b"x" * 10).decode()})
            self.assertEqual((os.path.exists(old), os.path.exists(new), os.path.exists(other)), (False, True, True))
            self.assertEqual((os.path.exists(gone), os.path.exists(kept)), (False, True))
            part = h._uploads[a["token"]]["path"]
            self.assertEqual(os.path.dirname(part), tmpdir)
            out = os.path.join(tmpdir, "studio-helper-job.json")
            open(out, "wb").close()
            with mock.patch.dict(h._job, {"out": out, "work": kept}), mock.patch.dict(h._proc, {"p": None}):
                h._at_exit()
            self.assertEqual((os.path.exists(part), os.path.exists(out), os.path.exists(kept), h._uploads), (False, False, False, {}))

    def test_video_in_pieces(self):
        mp4 = b"\x00\x00\x00\x18ftypmp42" + bytes(range(256)) * 20
        h = self.helper
        a = h.upload_part(self.folder, {"index": 0, "data": base64.b64encode(mp4[:3000]).decode()})
        got = h.upload_part(self.folder, {"token": a["token"], "index": 1, "data": base64.b64encode(mp4[3000:]).decode(), "last": True})
        self.assertEqual(got["ext"], "mp4")
        self.assertEqual(got["size"], len(mp4))
        with open(os.path.join(self.folder, got["id"] + ".mp4"), "rb") as f:
            self.assertEqual(f.read(), mp4)
        b = h.upload_part(self.folder, {"index": 0, "data": base64.b64encode(mp4[:10]).decode()})
        for bad in ({"token": b["token"], "index": 5, "data": ""}, {"index": 3, "data": ""}, {"index": 0, "data": "not base64!"}, {"index": True, "data": ""}):
            with self.subTest(bad=bad), self.assertRaises(h.HelperError):
                h.upload_part(self.folder, bad)
        c = h.upload_part(self.folder, {"index": 0, "data": base64.b64encode(b"not a video at all").decode()})
        from studio import video
        with self.assertRaises(video.VideoError):
            h.upload_part(self.folder, {"token": c["token"], "index": 1, "data": "", "last": True})

    def test_no_helper_here(self):
        self.assertIsNone(self.helper.find())
        with self.assertRaises(self.helper.HelperError):
            self.helper.start(self.folder, {"id": "0123456789abcdef", "from": 0, "length": 4, "still": True})
        with self.assertRaises(self.helper.HelperError):
            self.helper.status("nonsense")

    def test_helper_found_and_given_studios_script(self):
        root = os.path.join(self.tmp, "fake-helper")
        for rel in (("venv", "Scripts", "python.exe"), ("GVHMR", "tools", "demo", "demo.py")):
            os.makedirs(os.path.join(root, *rel[:-1]), exist_ok=True)
            open(os.path.join(root, *rel), "wb").close()
        os.environ[self.helper.HELPER_ENV] = root
        self.assertEqual(self.helper.find(), root)
        dst = self.helper._export_script(root)
        self.assertEqual(os.path.basename(dst), "studio_export.py")
        for src in (self.helper.EXPORT, self.helper.HANDS, self.helper.BODY, self.helper.WHO):   # (670: the hands' script goes over with it, the body's and who's who)
            with self.subTest(src=os.path.basename(src)), open(os.path.join(os.path.dirname(dst), os.path.basename(src)), "rb") as a, open(src, "rb") as b:
                self.assertEqual(a.read(), b.read())

    def test_the_helpers_hands(self):
        """(670) which find is which hand: its own side, nearest the end of the forearm, none from across the picture; and a helper without
        WiLoR, or with one that stops, hands the body over as it was."""
        import importlib.util
        def load(path):
            spec = importlib.util.spec_from_file_location(os.path.basename(path)[:-3] + "_t", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
        ha = load(self.helper.HANDS)
        pts = [(100.0, 100.0)] * 33
        pts[11], pts[13], pts[15], pts[12], pts[14], pts[16] = (140, 60), (170, 100), (200, 130), (60, 60), (30, 100), (0, 130)
        arm = ha.arm_length(pts)
        self.assertAlmostEqual(arm, 50)
        box = lambda x, y: [x - 8, y - 8, x + 8, y + 8]
        self.assertEqual(ha.hands_of(pts, [box(-8, 139), box(208, 139), box(205, 135)], [1, 0, 1], arm), {"l": (1, mock.ANY), "r": (0, mock.ANY)})   # (a right hand by the left wrist isn't the left's)
        self.assertEqual(ha.hands_of(pts, [box(300, 139)], [0], arm), {})
        self.assertEqual(ha.box_round(pts, 0.8 * arm, 220, 150), (0, 20, 220, 150))
        # a hand found for two people is the nearer one's; hands apart stay whose they are
        self.assertEqual(ha.one_each([{"l": (box(50, 50), 0.3), "r": (box(90, 50), 0.1)}, {"l": (box(51, 50), 0.1)}]), [{"r": box(90, 50)}, {"l": box(51, 50)}])
        ex, frames = load(self.helper.EXPORT), [{"img": [[0.5, 0.5]] * 33}, {"img": [[0.5, 0.5]] * 33}]
        other = [{"img": [[0.2, 0.5]] * 33}, None]   # (a second person, gone by the second frame)
        ex.WILOR = os.path.join(self.tmp, "no-wilor")
        self.assertFalse(ex.add_hands("x.mp4", [frames], self.tmp))
        for rel in (("pretrained_models", "wilor_final.ckpt"), ("pretrained_models", "detector.pt"), ("mano_data", "MANO_RIGHT.pkl")):
            os.makedirs(os.path.join(ex.WILOR, rel[0]), exist_ok=True)
            open(os.path.join(ex.WILOR, *rel), "wb").close()
        ex.ROOT = os.path.join(self.tmp, "no-python")
        with mock.patch("builtins.print"):
            self.assertFalse(ex.add_hands("x.mp4", [frames], self.tmp))
            hand = [[0.01, 0.02, 0.03]] * 21
            def reads(cmd, **k):
                with open(cmd[-1], "w", encoding="utf-8") as fh:
                    fh.write(json.dumps([[{"l": hand}, {}], [{"r": hand}, {}]]))
            with mock.patch.object(ex.subprocess, "run", side_effect=reads):
                self.assertTrue(ex.add_hands("x.mp4", [frames, other], self.tmp))
        self.assertEqual([f.get("hands") for f in frames], [{"l": hand}, None])
        self.assertEqual((other[0]["hands"], other[1]), ({"r": hand}, None))

    def test_helper_follows_the_person_picked(self):
        """(0.53) who to follow, given to the helper: clicks and cuts checked; shot by shot, the track under the click
        (before and after it, to the next click or the shot's end), the nearest one in a shot without a click, gaps
        filled inside a shot, never across a cut."""
        root = os.path.join(self.tmp, "fake-helper2")
        for rel in (("venv", "Scripts", "python.exe"), ("GVHMR", "tools", "demo", "demo.py")):
            os.makedirs(os.path.join(root, *rel[:-1]), exist_ok=True)
            open(os.path.join(root, *rel), "wb").close()
        os.environ[self.helper.HELPER_ENV] = root
        os.makedirs(self.folder, exist_ok=True)
        with open(os.path.join(self.folder, "0123456789abcdef.mp4"), "wb") as f:
            f.write(b"x")
        for bad in ({"picks": [{"t": 1, "x": 2, "y": 0.5}]}, {"picks": [{"t": 1, "x": 0.5}]}, {"picks": "all"}, {"cuts": [99]}, {"picks": [{"t": 1, "x": 0.5, "y": 0.5, "z": 1}]},
                    {"picks": [{"t": 1, "x": 0.5, "y": 0.5, "who": 6}]}, {"picks": [{"t": 1, "x": 0.5, "y": 0.5, "who": True}]}, {"most": 0}, {"most": 7}, {"most": "2"}):
            with self.subTest(bad=bad), self.assertRaises(self.helper.HelperError):
                self.helper.start(self.folder, dict({"id": "0123456789abcdef", "from": 0, "length": 4, "still": True}, **bad))
        import importlib.util
        spec = importlib.util.spec_from_file_location("studio_export_t", self.helper.EXPORT)
        ex = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ex)
        # (985) "Their hands" unticked: the helper is told, and doesn't read them
        for hands, told in ((None, False), (True, False), (False, True)):
            with mock.patch.object(self.helper.threading, "Thread") as t:
                self.helper.start(self.folder, {"id": "0123456789abcdef", "from": 0, "length": 4, "still": True, "hands": hands})
            self.helper._job.clear()
            cmd = t.call_args.kwargs["args"][1]
            self.assertEqual("--no-hands" in cmd, told)
            for more, fit in (([], True), (["--no-fit"], False)):   # (the extra fitting step is always taken from the tracker)
                with mock.patch.object(ex.sys, "argv", [cmd[1], os.path.join(self.folder, "0123456789abcdef.mp4"), *cmd[3:], *more]), mock.patch.object(ex, "run", return_value=0) as run:
                    self.assertEqual(ex.main(), 0)
                self.assertEqual(run.call_args.args[7:], (not told, False, fit, 1))   # (hands, GVHMR's own demo, the extra fitting step, how many people)
        with mock.patch.object(self.helper.threading, "Thread") as t:
            self.helper.start(self.folder, {"id": "0123456789abcdef", "from": 0, "length": 4, "still": True, "most": 3, "cuts": [1.5]})
        cmd = t.call_args.kwargs["args"][1]
        self.helper._forget_out()
        self.helper._job.clear()
        self.assertEqual((cmd[-1], os.path.basename(cmd[-2])[:12]), ("--most=3", "studio-picks"))
        # 12 frames at 1 a second, a cut at 6 s: two people (A at x 10-20, B at 30-40); in shot 1 the click is on B
        # at 2 s, and the finder loses B at 4 s; in shot 2 (new numbers) there's no click: the nearest to B's last place
        T = [{1: [10, 0, 20, 50], 2: [30, 0, 40, 50]} if f < 6 and f != 4 else {1: [10, 0, 20, 50]} if f == 4 else {7: [12, 0, 22, 50], 8: [31, 0, 41, 50]} for f in range(12)]
        got = ex.choose_boxes(T, 100, 100, [{"t": 2, "x": 0.35, "y": 0.2}], [6], fps=1)
        self.assertEqual([b[0] for b in got], [30, 30, 30, 30, 30, 30, 31, 31, 31, 31, 31, 31])
        self.assertIsNone(ex.choose_boxes(T, 100, 100, [{"t": 2, "x": 0.9, "y": 0.9}], [6], fps=1))   # (a click on no one)
        got2 = ex.choose_boxes(T, 100, 100, [{"t": 1, "x": 0.35, "y": 0.2}, {"t": 3, "x": 0.15, "y": 0.2}], [6], fps=1)
        self.assertEqual([b[0] for b in got2][:6], [30, 30, 30, 10, 10, 10])   # (a second click in the shot switches from there)
        got3 = ex.choose_boxes(T, 100, 100, [{"t": 5.6, "x": 0.35, "y": 0.2}], [5.7], fps=1)   # (a click just before a cut rounding to after it: still its own shot)
        self.assertEqual(got3[5][0], 30)
        # someone hidden for a while and found again under a new number is followed on
        T2 = [{1: [30, 0, 40, 50], 2: [70, 0, 80, 50]} if f < 3 else {2: [70, 0, 80, 50]} if f < 9 else {5: [32, 0, 42, 50], 2: [70, 0, 80, 50]} for f in range(12)]
        self.assertEqual([b[0] for b in ex.choose_boxes(T2, 100, 100, [{"t": 0, "x": 0.35, "y": 0.2}], [], fps=1)][9:], [32, 32, 32])
        # (0.60) a dark video stops GVHMR's camera step: that, and only that, is tried again as a still camera
        dark = ["  File \"hmr4d/utils/preproc/relpose/model/cv2_matcher.py\", line 26, in match_np", "    matches = flann.knnMatch(des0, des1, k=2)",
                "cv2.error: OpenCV(4.11.0) miniflann.cpp:336: error: (-210:Unsupported format or combination of formats) in function 'cv::flann::buildIndex_'"]
        self.assertTrue(ex.camera_step_failed(dark))
        self.assertFalse(ex.camera_step_failed(["torch.OutOfMemoryError: CUDA out of memory", "in vitpose"]))
        # (1091) nobody in the video: said so, not in the program's words
        nobody = ["  File \"hmr4d/utils/preproc/tracker.py\", line 81, in get_one_track", "    track_id = id_sorted[0]", "IndexError: list index out of range"]
        for last, told in ((nobody, "error no one was found\n"), (["torch.OutOfMemoryError: CUDA out of memory"], "error GVHMR stopped: torch.OutOfMemoryError: CUDA out of memory\n")):
            out = io.StringIO()
            with mock.patch.object(ex, "demo", return_value=last), mock.patch.object(ex, "quick_fit", return_value=(None, 1)), mock.patch.object(ex, "say"), mock.patch.object(ex.subprocess, "run", return_value=mock.Mock(returncode=0)), \
                    mock.patch.object(ex.os.path, "isfile", lambda p: p.endswith("part.mp4")), contextlib.redirect_stdout(out):
                self.assertTrue(ex.run("v.mp4", 0, 4, True, "out.json", self.tmp))
            self.assertEqual(out.getvalue(), told)

    def test_who_is_who_by_their_looks(self):
        """(29 Dec 2026) a number that changes hands is split, people are matched across a cut by how they look, someone who isn't in a shot isn't taken for someone
        who is, and where it isn't plain it's said; without looks it all goes by place, as before."""
        with mock.patch.object(sys, "path", [os.path.dirname(self.helper.EXPORT), *sys.path]):
            import studio_export as ex
            import studio_who as sw
        A, B, C = [1.0, 0.0, 0.0, 0.0], [0.3, 1.0, 0.0, 0.0], [0.3, 0.0, 1.0, 0.0]
        self.assertIsNone(sw.alike([], [(0, A)]))
        self.assertAlmostEqual(sw.alike([(0, A), (9, [0.0, 1.0, 0.0, 0.0])], [(0, [2.0, 0.0, 0.0, 0.0])]), 0.5 ** 0.5)
        left, right = [10, 0, 30, 60], [60, 0, 80, 60]
        seen = lambda T, who: {t: [(f, who(t, f)) for f in range(0, len(T), 9) if t in T[f]] for t in {t for x in T for t in x}}   # noqa: E731
        # one number from one person to another at frame 60: two numbers from there, and one that stays the same stays one
        T = [{1: left, 2: right}] * 120
        tracks, looks = sw.parted(T, seen(T, lambda t, f: B if t == 2 or f >= 60 else A))
        self.assertEqual([sorted(tracks[f]) for f in (0, 58, 60, 119)], [[1, 2], [1, 2], [2, 3], [2, 3]])
        self.assertEqual(([f for f, _ in looks[1]][-1], [f for f, _ in looks[3]][0]), (54, 63))
        # they change places at the cut
        T = [{1: left, 2: right}] * 60 + [{3: left, 4: right}] * 60
        look, picks = seen(T, lambda t, f: A if t in (1, 4) else B), [[{"t": 1, "x": 0.2, "y": 0.2}], [{"t": 1, "x": 0.7, "y": 0.2}]]
        said = []
        a, b = ex.choose_people(T, 100, 100, picks, [2], looks=look, doubts=said)
        self.assertEqual((a[59], a[60], b[59], b[60], said), (left, right, right, left, []))
        self.assertEqual(ex.choose_people(T, 100, 100, picks, [2])[0][60], left)   # (by place)
        self.assertEqual(ex.choose_people(T, 100, 100, picks, [2], looks={})[0][60], left)
        # the first isn't in the next shot; someone new stands where they were
        out = ex.choose_people(T, 100, 100, picks[:1], [2], looks=seen(T, lambda t, f: {1: A, 2: B, 3: C, 4: B}[t]), doubts=said)[0]
        self.assertEqual((out[59], said), (left, [(0, 60, "lost")]))   # (their boxes there only fill in: studio_body gives those frames no one)
        both = ex.choose_people(T, 100, 100, picks, [2], looks=seen(T, lambda t, f: {1: A, 2: B, 3: C, 4: B}[t]))
        self.assertEqual(both[1][60], right)
        # one other person there and nothing against it: the nearest, as before, and said not to be plain
        alone, said = [{1: left}] * 60 + [{3: left}] * 60, []
        out = ex.choose_people(alone, 100, 100, picks[:1], [2], looks=seen(alone, lambda t, f: A if t == 1 else C), doubts=said)[0]
        self.assertEqual((out[60], said), (left, [(0, 60, "check")]))
        # nobody clicked: not found going on (seen from behind), found coming back from the shot after: no doubt is left (the fix chat's A)
        F, S, K, O = [1.0, 0.0, 0.0], [0.8, 0.6, 0.0], [0.7, 0.4833, 0.5257], [0.1, 0.1, -1.0]
        T = [{1: left, 2: right}] * 60 + [{3: [14, 0, 36, 60], 4: [55, 0, 85, 60]}] * 60 + [{5: left, 6: right}] * 60
        look, said = seen(T, lambda t, f: {1: F, 3: K, 5: S}.get(t, O)), []
        out = ex.choose_people(T, 100, 100, [[{"t": 1, "x": 0.2, "y": 0.2}]], [2, 4], back=1, looks=look, doubts=said)[0]
        self.assertEqual((out[90], out[150], said), ([14, 0, 36, 60], left, []))
        # who's told of doesn't go by the order they were picked in
        P, Q, near_q, neither = [1.0, 0, 0, 0], [0, 1.0, 0, 0], [0.05, 0.75, 0.6595, 0], [0.05, 0.2, 0, 1.0]
        T = [{1: left, 2: right}] * 60 + [{3: left, 4: right}] * 60
        look, sorts = seen(T, lambda t, f: {1: P, 2: Q, 3: neither, 4: near_q}[t]), []
        for order in (picks, picks[::-1]):
            said = []
            ex.choose_people(T, 100, 100, order, [2], looks=look, doubts=said)
            sorts.append({order[k][0]["x"]: sort for k, _, sort in said})
        self.assertEqual(sorts[0], sorts[1])
        # two dancers, a cut to one larger stranger, and back: both dancers are followed, not the stranger (the fix chat's B)
        with mock.patch.object(sys, "path", [os.path.dirname(self.helper.EXPORT), *sys.path]):
            import studio_body as bo
        T = [{1: left, 2: right, 7: [36, 0, 54, 60]}] * 60 + [{3: [30, 0, 60, 60]}] * 60 + [{4: right, 5: left}] * 60
        look, unsure = seen(T, lambda t, f: {1: A, 5: A, 2: B, 4: B, 3: C, 7: [0.3, 0.0, 0.0, 1.0]}[t]), {}

        def choose(clicks, plainly=False, back=2):
            unsure[len(clicks)] = []
            return ex.choose_people(T, 100, 100, [[{"t": f / 30, "x": x / 100, "y": y / 100}] for f, x, y in clicks], [2, 4], back=back, looks=look, doubts=unsure[len(clicks)], plainly=plainly)
        got = bo.several(T, 2, choose, [60, 120], unsure)
        self.assertEqual(sorted((g[30], g[150]) for g in got), [(left, left), (right, right)])
        got = bo.several(T, 1, lambda *a: choose(*a, back=1), [60, 120], unsure)[0]
        self.assertIn((got[30], got[150]), [(left, left), (right, right)], "for one Sim, a dancer, though the stranger's one number is larger than either of theirs")
        # the page goes by the same rule and bars
        with open(os.path.join(studio.WEB, "scene", "looks.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn("same: %s, clear: %s, hidden: %s, swap: %s," % (sw.SAME, sw.CLEAR, sw.HIDDEN, sw.SWAP), js)
        for name in sw.MODELS:
            self.assertIn(name, js)
            self.assertTrue(os.path.isfile(os.path.join(self.helper.LOOKS, name)), name)
        # and where it wasn't plain comes through the helper's answer, checked
        one = {"w": [[0.1, 0.2, 0.3, 1.0]] * 33, "img": [[0.5, 0.5]] * 33, "root": [0.0, 2.5]}
        res = {"v": 2, "fps": 30, "people": [{"who": 0, "frames": [one, None, one]}], "doubts": [[0, 0.033, "lost"]]}
        got = self.helper._check(res)
        self.assertEqual((got["doubts"], got["people"][0]["frames"][1]), ([{"k": 0, "t": 0.033, "lost": True}], None))
        self.assertEqual(self.helper._check(dict(res, doubts=None))["doubts"], [])
        for bad in ("x", [[1, 0, "lost"]], [[0, -1, "lost"]], [[0, 0, "maybe"]], [[True, 0, "lost"]], [[0, float("nan"), "check"]], [[0, 1]]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.helper._check(dict(res, doubts=bad))

    def test_the_helpers_quicker_way(self):
        """(28 Dec 2026) the body fitted by Studio's own script: several people told apart from the tracks, a dark video brightened, the
        camera's turn taken back out, and GVHMR's own demo when it stops both ways."""
        import importlib.util
        def load(path):
            spec = importlib.util.spec_from_file_location(os.path.basename(path)[:-3] + "_t2", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
        bo, ex = load(self.helper.BODY), load(self.helper.EXPORT)
        self.assertEqual([bo.brighten_by(x) for x in (200, 60, 48, 2)], [1.0, 1.0, 2.0, 6.0])
        self.assertEqual(bo.seen_at([1, 0, 0, 1, 0, 0, 0], gap=3), [1, True, True, 1, 0, 0, 0])
        # three people: 1 the largest throughout, 2 lost and found again as 5, 3 there for a moment only
        T = [{1: [0, 0, 50, 90], **({2: [60, 0, 80, 50]} if f < 20 else {5: [61, 0, 81, 50]} if f >= 26 else {}), **({3: [90, 0, 99, 20]} if f < 5 else {})} for f in range(50)]
        self.assertEqual(bo.biggest(T), [1, 5, 2, 3])

        def several(T, most, starts=()):
            return bo.several(T, most, lambda clicks: ex.choose_people(T, 100, 100, [[{"t": f / 30, "x": x / 100, "y": y / 100}] for f, x, y in clicks], [s / 30 for s in starts], back=most), starts)
        got = several(T, 6)
        self.assertEqual([g[45] for g in got][0], [0, 0, 50, 90])
        self.assertIn([61, 0, 81, 50], [g[45] for g in got])
        self.assertEqual(len(got), 2, "3 isn't followed")
        # (2204) nobody picked, two people, a cut: both followed through every shot, not only the one they're largest in
        left, right = [10, 0, 30, 60], [60, 0, 80, 60]
        two = [{1: left, 2: right}] * 60 + [{3: [12, 0, 36, 70], 4: [58, 0, 82, 70]}] * 120
        got = several(two, 2, [60])
        self.assertEqual(sorted((g[0], g[59], g[60], g[179]) for g in got), [(left, left, [12, 0, 36, 70], [12, 0, 36, 70]), (right, right, [58, 0, 82, 70], [58, 0, 82, 70])])
        many = [{10 * s + 1: left, 10 * s + 2: right} for s in range(5) for _ in range(30)]   # (five shots: nobody's own number is there for a quarter of the part)
        self.assertEqual(sorted(map(tuple, (map(tuple, g) for g in several(many, 2, [30, 60, 90, 120])))), [(tuple(left),) * 150, (tuple(right),) * 150])
        # (2205) two people clicked in the first shot, one gone from the second: the other isn't given to both
        gone = [{1: left, 2: right}] * 60 + [{3: [30, 0, 50, 60]}] * 60
        a, b = ex.choose_people(gone, 100, 100, [[{"t": 1, "x": 0.2, "y": 0.2}], [{"t": 1, "x": 0.7, "y": 0.2}]], [2])
        self.assertEqual((a[0], b[0], [30, 0, 50, 60] in a, [30, 0, 50, 60] in b), (left, right, True, False))
        self.assertIsNone(ex.choose_people(gone, 100, 100, [[{"t": 1, "x": 0.2, "y": 0.2}], [{"t": 1, "x": 0.95, "y": 0.9}]], [2])[1], "a click on no one")
        chair = [{1: left, 2: right}] * 60 + [{3: left, 4: right, **({5: [55, 40, 65, 60]} if f < 20 else {})} for f in range(90)]   # (something taken for a person for a moment)
        near = [{"t": 1, "x": 0.65, "y": 0.2}]
        self.assertEqual(ex.choose_people(chair, 100, 100, [near], [2])[0][140], right)
        # and someone found again under a new number isn't taken by the one who's left the picture
        again = [{1: left, 2: right}] * 30 + [{3: left}] * 30 + [{}] * 6 + [{5: left}] * 30
        a, b = ex.choose_people(again, 100, 100, [[{"t": 0.5, "x": 0.2, "y": 0.2}], [{"t": 0.5, "x": 0.7, "y": 0.2}]], [1])
        self.assertEqual((a[90], b[90]), (left, right))
        # (2241) their number changes early in a shot while someone else stays: still them, found again after a gap, or at once
        for gone_at, found_at in ((12, 18), (40, 40), (70, 76)):
            early = [{1: left, 2: right}] * 60 + [{4: right, **({3: left} if f < gone_at else {5: left} if f >= found_at else {})} for f in range(240)]
            a = ex.choose_people(early, 100, 100, [[{"t": 1, "x": 0.2, "y": 0.2}]], [2])[0]
            self.assertEqual([[round(x) for x in g] for g in a], [left] * 300, (gone_at, found_at))
        beside = [{1: left, 2: right}] * 60 + [{4: right, 3: [20, 0, 40, 60], **({6: left} if f < 7 else {})} for f in range(90)]
        self.assertEqual(ex.choose_people(beside, 100, 100, [[{"t": 1, "x": 0.2, "y": 0.2}]], [2])[0][60], [20, 0, 40, 60], "not something there for a moment")
        # two Sims, nobody clicked, the numbers changing: nobody swaps at a cut; and one Sim goes through the cuts too (2242)
        broken = [{1 if f < 20 else 2: left, 3: right} for f in range(60)] + [{4 if f < 30 else 5: left, 6: right} for f in range(60)] + [{7: left, 8: right}] * 60
        self.assertEqual(sorted(several(broken, 2, [60, 120])), [[left] * 180, [right] * 180])
        self.assertEqual(several([{1: right}] * 60 + [{2: left}] * 90, 1, [60]), [[right] * 60 + [left] * 90])
        shots = [{2 * (f // 60) + 1: left, 2 * (f // 60) + 2: right} for f in range(720)]   # (2243: twelve shots alike)
        self.assertEqual(sorted(several(shots, 2, list(range(60, 720, 60)))), [[left] * 720, [right] * 720])
        # (2254) more people than Sims, whoever's a little larger changing from shot to shot: still the same person
        grown = lambda b, by: [b[0], b[1], b[2], b[3] + by]   # noqa: E731
        turns = [{2 * (f // 90) + 1: grown(left, 6 * (f // 90 % 2 == 0)), 2 * (f // 90) + 2: grown(right, 6 * (f // 90 % 2))} for f in range(270)]
        self.assertEqual({g[0] for g in several(turns, 1, [90, 180])[0]}, {left[0]})
        # (2261) a chair taken for a person for a moment in each shot isn't the second Sim's
        moment = [{2 * (f // 90) + 1: left, **({2 * (f // 90) + 2: right} if f % 90 < 28 else {})} for f in range(270)]
        self.assertEqual(several(moment, 2, [90, 180]), [[left] * 270])
        # (2263) and with no cut, someone's numbers count together: found at all, and followed through them
        renum = [{100 + f // 40: left, 200 + (f + 20) // 40: right} for f in range(400)]
        self.assertEqual(sorted(several(renum, 2)), [[left] * 400, [right] * 400])
        self.assertEqual([bo.carried_on(several(t, 1)[0], t) for t in (renum, [{1: left, 2: [60, 0, 70, 30]}] * 60)], [True, False])
        # (2262) lost while someone passes, and back within a second under their own number: not whoever passed
        passed = [{**({1: left} if f < 40 or f >= 62 else {}), **({9: [20 + f - 45, 0, 40 + f - 45, 60]} if 42 <= f < 90 else {})} for f in range(150)]
        self.assertEqual([[round(x) for x in g] for g in ex.choose_people(passed, 100, 100, [[{"t": 0.5, "x": 0.2, "y": 0.2}]], [])[0]], [left] * 150)
        # (2244) a click on a new shot's first frame, its cut a little after that frame's own time
        crossed = [{1: left, 2: right}] * 40 + [{3: right, 4: left}] * 60
        a = ex.choose_people(crossed, 100, 100, [[{"t": 1.33, "x": 0.7, "y": 0.2}]], [1.33], starts=[40])[0]
        self.assertEqual((a[39], a[40]), (right, right))
        self.assertEqual([k for k in (0, 1) if ex.choose_people(crossed, 100, 100, [[{"t": 1.33, "x": 0.7, "y": 0.2}], [{"t": 1.2, "x": 0.2, "y": 0.2}]], [1.33], starts=[40])[k][40] == right], [0])
        # (2206) a cut is on the frame ffmpeg puts it on: the nearest, a half upwards; and the pictures say which where they can
        self.assertEqual([ex.cut_frames([c], 900) for c in (1 / 25, 2 / 25, 3 / 25, 1 / 60, 3 / 60, 5 / 24, 0, 40)], [[1], [2], [4], [1], [2], [6], [], []])
        import types
        np = types.SimpleNamespace(int16=int, abs=lambda x: types.SimpleNamespace(mean=lambda: abs(x)))
        shade = [types.SimpleNamespace(astype=lambda t, v=v: v) for v in (10, 11, 10, 200, 201, 200, 200)]
        self.assertEqual([bo.sharpest(shade, [s], np) for s in (2, 3, 4)], [[3], [3], [3]])
        self.assertEqual(bo.sharpest(shade, [], np), [])
        two = [types.SimpleNamespace(astype=lambda t, v=v: v) for v in (0, 0, 0, 200, 0, 0, 0, 0)]   # (it changes at 3 and at 4)
        self.assertEqual([bo.sharpest(two, c, np) for c in ([3, 5], [2, 5], [2, 4])], [[3, 5], [2, 4], [2, 4]])   # (2318)
        self.assertEqual([bo.sharpest([types.SimpleNamespace(astype=lambda t, v=v: v) for v in vs], [2, 4], np) for vs in ((0, 0, 3, 7, 10, 10, 10), (0, 0, 3, 90, 93, 93, 93))], [[2, 4], [3]])
        rnd = random.Random(7)   # (however many there are, close together, on any pictures)
        for _ in range(3000):
            cuts = [rnd.randint(2, 4)]
            for _ in range(rnd.randint(2, 4)):
                cuts.append(cuts[-1] + rnd.randint(2, 4))
            got = bo.sharpest([types.SimpleNamespace(astype=lambda t, v=rnd.randrange(200): v) for _ in range(26)], cuts, np)
            self.assertFalse([1 for a, b in zip(got, got[1:]) if b - a < 2], (cuts, got))
        turned = lambda d: [[math.cos(math.radians(d)), 0.0, -math.sin(math.radians(d))], [0.0, 1.0, 0.0], [math.sin(math.radians(d)), 0.0, math.cos(math.radians(d))]]
        pan = lambda end, n: [turned(end * k / (n - 1)) for k in range(n)]
        with open(self.helper.BODY, encoding="utf-8") as f:   # (1596: the fitting step's own errors are only noted, so a name gone from there would switch it off unseen)
            taken = [n for line in re.findall(r"from studio_export import ([\w, ]+)", f.read()) for n in line.split(", ")]
        self.assertIn("camera_back", taken)
        self.assertEqual([n for n in taken if not hasattr(ex, n)], [])
        self.assertIn("turned_frames", taken)
        self.assertIsNone(ex.camera_back(None, []))
        self.assertIsNone(ex.camera_back(pan(2, 40), []))        # (a still camera, followed)
        self.assertIsNone(ex.camera_back(pan(400, 40), []))      # (followed wrongly)
        back = ex.camera_back(pan(1, 20) + pan(30, 40), [20])    # (the second shot pans)
        self.assertEqual(back[:20], [turned(0)] * 20)
        for a, b in zip([v for row in back[59] for v in row], [v for row in turned(-30) for v in row]):
            self.assertAlmostEqual(a, b)
        # feet are held to the ground beside them only in the shots whose turn wasn't found
        self.assertEqual((ex.turned_frames(None), ex.turned_frames(back)), (set(), set(range(21, 60))))
        # half precision stopping: tried again in ordinary precision; then neither, and a click on no one
        def runs(*codes):
            said, left = [], list(codes)
            def popen(cmd, **k):
                said.append(cmd[-1] == "--plain")
                return mock.Mock(stdout=["error something\n"], returncode=left.pop(0), wait=lambda: None)
            with mock.patch.object(ex.subprocess, "Popen", side_effect=popen), mock.patch("builtins.print"):
                return ex.quick_fit("c.mp4", self.tmp, self.tmp, {}), said
        self.assertEqual(runs(1, 1), ((None, 1), [False, True]))
        self.assertEqual(runs(5), ((None, 5), [False]))
        self.assertEqual(runs(1, 6), ((None, 6), [False, True]))

    def test_copied_lighting_in_a_scene(self):
        """(0.32) lighting copied from a video: nine numbers a frame, directions -1..1, colours 0..3."""
        ok = {"at": 1, "fps": 15, "v": [0.3, 0.6, 0.7, 1.2, 1.1, 1.0, 0.4, 0.4, 0.5] * 2}
        self.assertEqual(studio._lighttrack(ok)["v"], ok["v"])
        self.assertIsNone(studio._lighttrack(None))
        for bad in ({"at": 0, "fps": 15, "v": [0.1] * 8}, {"at": 0, "fps": 7, "v": [0.1] * 9}, {"at": 0, "fps": 15, "v": [5] + [0.1] * 8}, [1]):
            with self.subTest(bad=str(bad)[:40]), self.assertRaises(studio.Bad):
                studio._lighttrack(bad)

    def test_only_the_helpers_answer(self):
        frame = {"w": [[0.1, 0.2, 0.3, 1.0]] * 33, "img": [[0.5, 0.5]] * 33, "root": [0.0, 2.5]}
        self.assertEqual(self.helper._check({"fps": 30, "still": True, "frames": [frame]}), {"fps": 30.0, "still": True, "alone": False, "back": None, "people": [{"who": None, "frames": [frame]}], "doubts": []})
        level = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]   # (2207: what took the camera's turn out, a frame each)
        self.assertEqual([self.helper._check({"fps": 30, "frames": [frame], "alone": True, "back": [level]})[k] for k in ("back", "alone")], [[level], True])
        for bad in ([level, level], [level[:2]], [[[1, 0, 0], [0, 1, 0], [0, 0, 9]]], "no"):
            with self.assertRaises(ValueError):
                self.helper._check({"fps": 30, "frames": [frame], "back": bad})
        two = {"v": 2, "fps": 30, "people": [{"who": 0, "frames": [frame, None]}, {"who": 3, "frames": [None, frame]}]}   # (several people, each gone for a while)
        self.assertEqual(self.helper._check(two)["people"], two["people"])
        self.assertEqual(self.helper._check(dict(two, people=two["people"][:1]))["people"], two["people"][:1])   # (29 Dec: or one, who isn't in every shot)
        for bad in ({"people": []}, {"people": two["people"] * 4}, {"people": [{"who": 9, "frames": [frame]}]}, {"people": [{"who": 0, "frames": [None, None]}, two["people"][1]]},
                    {"people": [{"who": 0, "frames": [frame]}, two["people"][1]]}):
            with self.subTest(two=str(bad)[:60]), self.assertRaises(ValueError):
                self.helper._check({"v": 2, "fps": 30, **bad})
        held = dict(frame, hands={"r": [[0.1, 0.0, -0.1]] * 21})   # (670)
        self.assertEqual(self.helper._check({"fps": 30, "frames": [held]})["people"][0]["frames"][0], held)
        for bad in ({"fps": 30, "frames": [dict(frame, hands={"r": [[0, 0, 0]] * 20})]}, {"fps": 30, "frames": [dict(frame, hands={"both": [[0, 0, 0]] * 21})]}, {"fps": 30, "frames": [dict(frame, hands={"l": [[0, 0, 9]] * 21})]},
                    {"fps": 30, "frames": []}, {"fps": True, "frames": [frame]}, {"fps": 30, "frames": [dict(frame, w=[[0, 0, 0, 1]] * 32)]},
                    {"fps": 30, "frames": [dict(frame, root=[0, 1e9])]}, {"fps": 30, "frames": [dict(frame, img=[[0, 0]] * 33 + [[1, 1]])]}, [1]):
            with self.subTest(bad=str(bad)[:60]), self.assertRaises(ValueError):
                self.helper._check(bad)


class ReaderFuzz(unittest.TestCase):
    """(0.33, the quality bar) Studio's readers given damaged or random data: each either reads it or says plainly
    that it can't (its own error), never a crash of another kind, a hang or a huge sound. Seeded, so a failure repeats."""

    def cases(self, heads, n=400):
        import random
        rnd = random.Random(20261207)
        for k in range(n):
            head = heads[k % len(heads)]
            body = bytes(rnd.getrandbits(8) for _ in range(rnd.choice((0, 3, 17, 64, 300, 2000))))
            data = head + body
            if k % 3 == 0 and len(data) > 4:   # (and cut short anywhere)
                data = data[:rnd.randrange(1, len(data))]
            yield data

    def test_sounds(self):
        import time
        from studio import sound
        xa = b"XA\x00\x00" + struct.pack("<IHHI", 4000, 1, 1, 22050)
        spx = b"SPX1" + b"\x00" + struct.pack("<IiH", 100, 0, 160)
        for data in self.cases([b"", b"XA", xa, spx, b"SPX1", b"ID3", bytes([0xFF, 0xFB])]):
            t = time.monotonic()
            try:
                ctype, out = sound.to_wav(data)
                self.assertIn(ctype, ("audio/mpeg", "audio/wav"))
                self.assertLess(len(out), 200_000_000)
            except sound.SoundError:
                pass
            self.assertLess(time.monotonic() - t, 2.0, "a damaged sound took too long")

    def test_animations_and_meshes(self):
        import time
        import face3d
        for data in self.cases([b"cAnimResourceConst", b"cAnimResourceConst" + b"\x00" * 40, b"", b"junk"]):
            t = time.monotonic()
            with self.assertRaises(ValueError):
                face3d.read_anim(data)
            self.assertLess(time.monotonic() - t, 2.0)
        for data in self.cases([struct.pack("<II", 0xFFFF0001, 0), struct.pack("<I", 0), b"", struct.pack("<II", 0xFFFF0001, 3)], n=200):
            t = time.monotonic()
            try:
                face3d.parse_gmdc(data)
            except (ValueError, struct.error, IndexError, KeyError, UnicodeDecodeError, OverflowError):
                pass   # (each caller catches these and leaves the piece out)
            self.assertLess(time.monotonic() - t, 2.0)


class PhoneView(unittest.TestCase):
    def test_the_phone_view_has_no_studio(self):
        """(0.25) the phone shows the tracker's pages only: no Studio script or route in its page or its server."""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for name in ("phone.html", "phone.py"):
            with open(os.path.join(root, name), encoding="utf-8") as f:
                self.assertNotIn("studio", f.read().lower(), name)


class SceneLayout(unittest.TestCase):
    def test_a_good_scene_comes_back_as_it_went_in(self):
        sc = studio.check_scene(a_scene())
        self.assertEqual(sc["sims"][1]["seat"], {"item": 0, "slot": 1})
        self.assertEqual(sc["sims"][0]["pose"]["t"][2], [0, 0.2, 0])
        self.assertEqual(sc["camera"]["pan"], [0.0, 0.0])
        self.assertEqual(sc["sims"][1]["hidden"], False)   # (missing on/off settings are off)

    def test_create_a_sims_camera_kept(self):   # (B: the view and its distance, kept with the scene; none when it's off)
        sc = studio.check_scene(a_scene(camera={"yaw": 0.2, "pitch": 0, "zoom": 1, "lift": 0, "pan": [0, 0], "cas": {"age": "Toddler", "d": 0.462}}))
        self.assertEqual(sc["camera"]["cas"], {"age": "Toddler", "d": 0.462})
        self.assertNotIn("cas", studio.check_scene(a_scene())["camera"])
        self.assertNotIn("cas", studio.check_scene(a_scene(camera={"pan": [0, 0], "cas": None}))["camera"])
        for bad in ({"age": "Adult", "d": 9}, {"age": "Baby", "d": 0.5}, {"age": "Adult"}, {"age": "Adult", "d": 0.5, "x": 1}, "Adult"):
            with self.subTest(cas=bad), self.assertRaises(studio.Bad):
                studio.check_scene(a_scene(camera={"pan": [0, 0], "cas": bad}))

    def test_anything_unexpected_is_refused(self):
        bad = [a_scene(v=2), a_scene(extra=1), a_scene(sims="x"), a_scene(name="x" * 81),
               a_scene(sims=[{"guid": "<script>"}]), a_scene(sims=[{"guid": "0000a001", "evil": 1}]),
               a_scene(sims=[{"guid": "0000a001", "place": {"x": float("inf")}}]),
               a_scene(sims=[{"guid": "0000a001", "place": {"x": 1e9}}]),
               a_scene(sims=[{"guid": "0000a001", "place": {"x": True}}]),
               a_scene(sims=[{"guid": "0000a001", "seat": {"item": 5, "slot": 0}}]),   # no fifth piece
               a_scene(sims=[{"guid": "0000a001", "pose": {"q": [[0, 0, 0]], "t": [[0, 0, 0]]}}]),
               a_scene(sims=[{"guid": "0000a001", "pose": {"q": [[0, 0, 0, 1]] * 300, "t": [[0, 0, 0]] * 300}}]),
               a_scene(sims=[{"guid": "0000a001", "stance": "a b"}]), a_scene(items=[{"key": "../x"}]),
               a_scene(sims=[{"guid": "0000a001"}] * 65), a_scene(camera={"pan": [0]}), a_scene(hidden="yes"),
               a_scene(sims=[{"guid": "0000a001", "hidden": "yes"}]), a_scene(camera={"zoom": 10 ** 400}),
               a_scene(v=None), a_scene(v=True), [], "scene", None]
        for sc in bad:
            with self.subTest(sc=str(sc)[:120]):
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc)

    def test_the_page_knows_its_own_version(self):
        # (0.19) the page tells a test build left running across an update to be started again: its version must match
        import re as _re
        with open(os.path.join(studio.WEB, "shell.js"), encoding="utf-8") as f:
            self.assertEqual(_re.search(r'const PAGE_VERSION = "([0-9.]+[a-z]?)"', f.read()).group(1), studio.VERSION)

    def test_switched_on_only_when_asked(self):
        self.assertFalse(studio.enabled([], {}))
        self.assertTrue(studio.enabled(["--studio"], {}))
        self.assertTrue(studio.enabled([], {"S2T_STUDIO": "1"}))

    def test_switched_on_in_a_released_copy(self):
        """(7.83) the release build writes ON_FILE beside the studio code: Studio is on with no flag."""
        import tempfile
        was = studio.ON_FILE
        with tempfile.TemporaryDirectory() as d:
            studio.ON_FILE = os.path.join(d, "switched-on.txt")
            try:
                self.assertFalse(studio.enabled([], {}))
                open(studio.ON_FILE, "w").close()
                self.assertTrue(studio.enabled([], {}))
            finally:
                studio.ON_FILE = was
        self.assertFalse(os.path.exists(os.path.join(studio.HERE, "switched-on.txt")), "never in the source folder")


def a_tone(n, rate, hz=440, amp=8000):
    return [round(amp * math.sin(2 * math.pi * hz * k / rate)) for k in range(n)]


def a_wav(seconds=0.2, rate=8000):
    return sound._wav(struct.pack("<%dh" % int(rate * seconds), *a_tone(int(rate * seconds), rate)), rate)


def spx_clip(frames=10, per_frame=None):
    """A real SPX1 clip: a 440 Hz tone, encoded with the Speex library itself (ultra-wideband, as the game's voices)."""
    lib = sound._lib()
    lib.speex_encoder_init.restype = ctypes.c_void_p
    lib.speex_encoder_init.argtypes = [ctypes.c_void_p]
    lib.speex_encode_int.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int16), ctypes.c_void_p]
    lib.speex_bits_write.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
    lib.speex_bits_reset.argtypes = [ctypes.c_void_p]
    lib.speex_encoder_destroy.argtypes = [ctypes.c_void_p]
    enc = lib.speex_encoder_init(lib.speex_lib_get_mode(2))
    bits = sound._Bits()
    lib.speex_bits_init(ctypes.byref(bits))
    tone, out = a_tone(640 * frames, 32000), bytearray()
    try:
        for f in range(frames):
            pcm = (ctypes.c_int16 * 640)(*tone[f * 640:(f + 1) * 640])
            lib.speex_bits_reset(ctypes.byref(bits))
            lib.speex_encode_int(enc, pcm, ctypes.byref(bits))
            buf = ctypes.create_string_buffer(255)
            n = lib.speex_bits_write(ctypes.byref(bits), buf, 255)
            out += bytes([n]) + buf.raw[:n]
    finally:
        lib.speex_bits_destroy(ctypes.byref(bits))
        lib.speex_encoder_destroy(enc)
    return b"SPX1" + bytes([1]) + struct.pack("<IiH", 640 * frames * 2, 2, per_frame or 640) + bytes(out)


@unittest.skipUnless(sound, "the studio folder isn't here")
class GameSounds(TempCase):
    """Step 9: the game's three sound formats, read only, decoded for the page."""

    def setUp(self):
        super().setUp()
        sound._sets.update(sig=None, sets=None)

    def test_formats_told_apart_by_their_first_bytes(self):
        for data, want in ((b"SPX1\x01" + bytes(20), "spx"), (b"XA" + bytes(30), "xa"), (b"ID3\x03" + bytes(20), "mp3"),
                           (bytes((0xFF, 0xFB)) + bytes(20), "mp3"), (b"XA" + bytes(5), None), (b"RIFF" + bytes(20), None), (b"", None)):
            with self.subTest(data=data[:6]):
                self.assertEqual(sound.kind(data), want)

    def test_sound_effects_ea_adpcm(self):
        # one mono block: predictor pair 1 (240, 0), shift 12 + 8; first sample 7, then held by the predictor
        head = b"XAI\x00" + struct.pack("<IHHIIHH", 50, 1, 1, 22050, 44100, 2, 16)
        block = bytes((0x1C, 0x70)) + bytes(13)
        pcm, rate, ch = sound.decode_xa(head + block)
        self.assertEqual((rate, ch), (22050, 1))
        self.assertEqual(list(struct.unpack("<25h", pcm)), [7] * 25)   # (cut to the 50 bytes the header gives)
        self.assertEqual(struct.unpack("<h", sound.decode_xa(b"XAI\x00" + struct.pack("<IHHIIHH", 0, 1, 1, 22050, 44100, 2, 16) + bytes((0x0C, 0x80)) + bytes(13))[0][:2])[0], -8)
        for bad in (b"XAI\x00" + struct.pack("<IHHIIHH", 0, 1, 3, 22050, 0, 0, 16) + bytes(30), b"XAI\x00" + struct.pack("<IHHIIHH", 0, 1, 1, 10, 0, 0, 16) + bytes(30), b"SPX1" + bytes(30)):
            with self.subTest(bad=bad[:14]):
                with self.assertRaises(sound.SoundError):
                    sound.decode_xa(bad)
        ctype, wav = sound.to_wav(head + block)
        self.assertEqual((ctype, wav[:4], wav[8:12]), ("audio/wav", b"RIFF", b"WAVE"))

    @unittest.skipUnless(os.name == "nt", "the Speex library in Studio's folder is the Windows one")
    def test_voices_speex_round_trip(self):
        self.assertTrue(sound._lib(), sound._speex["why"])
        pcm, rate, ch = sound.decode_spx(spx_clip(10))
        self.assertEqual((rate, ch, len(pcm)), (32000, 1, 640 * 10 * 2))
        s = struct.unpack("<%dh" % (len(pcm) // 2), pcm)[1280:]   # (after the decoder settles)
        rms = math.sqrt(sum(x * x for x in s) / len(s))
        crossings = sum(1 for a, b in zip(s, s[1:]) if (a < 0) != (b < 0)) / len(s) * 32000 / 2
        self.assertGreater(rms, 2000)
        self.assertAlmostEqual(crossings, 440, delta=60)
        # a clip whose header claims a smaller frame than the decoder writes is refused (the buffer is never too small)
        with self.assertRaises(sound.SoundError):
            sound.decode_spx(spx_clip(2, per_frame=160))
        for bad in (b"SPX1\x01" + struct.pack("<IiH", 10, 7, 640), b"SPX1\x01" + struct.pack("<IiH", 10, 2, 0), b"SPX1"):
            with self.subTest(bad=bad):
                with self.assertRaises(sound.SoundError):
                    sound.decode_spx(bad)
        self.assertEqual(sound.decode_spx(spx_clip(2) + b"\x40ab")[0][:4], sound.decode_spx(spx_clip(2))[0][:4])   # (a cut-off last frame is left out)
        short = bytearray(spx_clip(10))
        struct.pack_into("<I", short, 5, 100)   # (a header that says 100 bytes: decoding stops there, not after every frame)
        self.assertEqual(len(sound.decode_spx(bytes(short))[0]), 100)

    def test_a_changed_speex_library_isnt_loaded(self):
        was, sha = dict(sound._speex), sound.SPEEX_SHA256
        try:
            sound._speex.update(lib=None, why="")
            sound.SPEEX_SHA256 = "0" * 64
            self.assertIsNone(sound._lib())
            with self.assertRaisesRegex(sound.SoundError, "isn't the one it came with"):
                sound.decode_spx(b"SPX1\x01" + struct.pack("<IiH", 10, 2, 640) + bytes(4))
        finally:
            sound.SPEEX_SHA256 = sha
            sound._speex.clear()
            sound._speex.update(was)

    def made_up_game(self):
        root = os.path.join(self.tmp, "Game")
        snd = os.path.join(root, "EP6", "TSData", "Res", "Sound")
        voice = spx_clip(3) if os.name == "nt" else b"SPX1\x01" + bytes(20)
        # (five blocks, so it really is stored smaller: the game reads a part stored at or above its listed size raw)
        xa = b"XAI\x00" + struct.pack("<IHHIIHH", 0, 1, 1, 22050, 44100, 2, 16) + (bytes((0x1C, 0x70)) + bytes(13)) * 5
        package(os.path.join(snd, "Voice1.package"), [(sound.T_SOUND, 1, 0x10, voice, False), (sound.T_SOUND, 1, 0x11, voice, True),
                                                     (0x53424F4F, 1, 0x12, b"not a sound", False)])
        package(os.path.join(root, "Base", "TSData", "Res", "Sound", "CollegeRock.package"), [(sound.T_SOUND, 1, 0x20, b"ID3\x03" + bytes(40), False)])
        package(os.path.join(root, "Base", "TSData", "Res", "Sound", "Sfx1.package"), [(sound.T_SOUND, 1, 0x30, xa, True)])
        package(os.path.join(root, "Base", "TSData", "Res", "Sound", "Empty.package"), [(0x53424F4F, 1, 0x40, b"nothing", False)])
        return root

    def test_sound_sets_from_the_game_folders(self):
        root = self.made_up_game()
        pkgs = [os.path.join(dp, f) for dp, _, fn in os.walk(root) for f in fn]
        sets = {x["key"]: x for x in sound.sound_sets(pkgs)}
        self.assertEqual(set(sets), {"ep6-voice1", "base-collegerock", "base-sfx1"})   # (a package without sounds isn't a set)
        self.assertEqual((sets["ep6-voice1"]["label"], sets["ep6-voice1"]["group"], sets["ep6-voice1"]["count"]), ("Voices 1 (Bon Voyage)", "voice", 2))
        self.assertEqual((sets["base-collegerock"]["label"], sets["base-collegerock"]["group"]), ("Radio: college rock", "music"))
        self.assertEqual((sets["base-sfx1"]["label"], sets["base-sfx1"]["group"], sets["base-sfx1"]["clips"]), ("Sound effects 1", "sfx", [["00000030", "xa"]]))
        self.assertIs(sound.sound_sets(pkgs), sound.sound_sets(pkgs))   # (kept until a package changes)
        listed = list(sets.values())
        self.assertEqual(sound.game_sound(listed, "base-collegerock", "00000020")[0], "audio/mpeg")
        self.assertEqual(sound.game_sound(listed, "base-sfx1", "00000030")[0], "audio/wav")
        if os.name == "nt":
            self.assertEqual(sound.game_sound(listed, "ep6-voice1", "00000011")[0], "audio/wav")
        for key, inst in (("ep6-voice1", "00000012"), ("base-nothing", "00000020"), ("base-sfx1", "00000020")):
            with self.subTest(key=key, inst=inst):
                with self.assertRaises(sound.SoundError):
                    sound.game_sound(listed, key, inst)


def package_with_inst2(path, resources):
    """A package with second instance numbers (index version 7.2), as the game's Sound packages: [(type, group,
    instance, instance2, bytes)], uncompressed."""
    body, index = bytearray(), []
    for t, g, i, i2, data in resources:
        index.append((t, g, i, i2, 96 + len(body), len(data)))
        body += data
    head = bytearray(96)
    head[:4] = b"DBPF"
    struct.pack_into("<II", head, 4, 1, 1)
    struct.pack_into("<2I", head, 0x24, len(index), 96 + len(body))
    struct.pack_into("<I", head, 0x3C, 2)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(bytes(head) + bytes(body) + b"".join(struct.pack("<6I", *e) for e in index))
    return path


@unittest.skipUnless(sound, "the studio folder isn't here")
class GameVoices(TempCase):
    """(0.84) The game's voices named by speaker and mood (studio/voices.py)."""

    def made_up_game(self):
        from studio import voices
        root = os.path.join(self.tmp, "Game")
        clip = spx_clip(3) if os.name == "nt" else b"SPX1\x01" + bytes(20)
        hits = lambda *clips: struct.pack("<II", 0x38, len(clips)) + b"".join(struct.pack("<II", c, 0x1234) for c in clips)
        laugh, wave = voices.line_key("vox_react_laugh_mild_gigA_afa"), voices.line_key("vox_soc_waveA_tma")
        package_with_inst2(os.path.join(root, "EP6", "TSData", "Res", "Sound", "Voice1.package"), [
            (sound.T_SOUND, 1, 0x10, 0x1234, clip), (sound.T_SOUND, 1, 0x11, 0x1234, clip), (sound.T_SOUND, 1, 0x12, 0x1234, clip),
            (voices.T_TRACK, 1, *laugh, b"<track/>"), (voices.T_HITS, 1, *laugh, hits(0x10, 0x11)),
            (voices.T_HITS, 1, *wave, hits(0x12, 0x99)),        # (a clip that isn't there is left out)
            (voices.T_HITS, 1, *voices.line_key("vox_nobody_hereA_afa"), hits(0x10))])   # (no animation names it)
        package_with_inst2(os.path.join(root, "EP6", "TSData", "Res", "Sims3D", "Anims.package"), [
            (voices.T_ANIM, 1, 0x50, 0, b"\x00\x10vox_react_laugh_mild_gigA\x00stuff vox_soc_waveA\x00"),
            (voices.T_ANIM, 1, 0x51, 0, b"no voice here")])
        pkgs = [os.path.join(dp, f) for dp, _, fn in os.walk(root) for f in fn]
        return [x for x in sound.sound_sets(pkgs) if x["group"] == "voice"]

    def test_the_names_are_the_games_checksums(self):
        import ccscan
        from studio import voices
        for name in ("vox_soc_wavea_tfa", "splash", "vox_react_laugh_mild_giga_afa"):
            self.assertEqual(voices.line_key(name), (0xFF000000 | ccscan.crc24(name.encode()), ccscan.crc32_mpeg2(name.encode())))
        self.assertEqual(voices.line_key("VOX_Soc_WaveA_TFA"), voices.line_key("vox_soc_wavea_tfa"))   # (lower case first)
        # the research note's examples, checked against the base game's packages
        self.assertEqual(voices.line_key("vox_react_laugh_mild_giga_afa"), (0xFF9DA5DE, 0x1869E182))
        self.assertEqual(voices.line_key("vox_soc_wavea_tfa"), (0xFFEAE9B7, 0x70FD39A6))

    def test_lines_by_speaker_and_mood(self):
        from studio import voices
        sets = self.made_up_game()
        idx = voices.build(sets)
        self.assertEqual(idx["lines"]["afa"], [["vox_react_laugh_mild_gigA", "laugh", [["ep6-voice1", "00000010"], ["ep6-voice1", "00000011"]]]])
        self.assertEqual(idx["lines"]["tma"], [["vox_soc_waveA", "greet", [["ep6-voice1", "00000012"]]]])
        self.assertEqual(sum(len(v) for v in idx["lines"].values()), 2)
        self.assertEqual(voices.lines_for(idx, "afa", "laugh"), idx["lines"]["afa"])
        self.assertEqual(voices.lines_for(idx, "afa", "cry"), [])
        self.assertEqual(voices.lines_for(idx, "afa", "any"), idx["lines"]["afa"])

    def test_the_index_is_kept_until_a_pack_changes(self):
        from studio import voices
        sets = self.made_up_game()
        folder = os.path.join(self.tmp, "data")
        voices._kept.update(path=None, index=None)
        with mock.patch.object(voices, "build", wraps=voices.build) as b:
            first = voices.index(sets, folder)
            self.assertTrue(os.path.isfile(os.path.join(folder, "voices.json")))
            voices._kept.update(path=None, index=None)   # (read back from the data folder, not made again)
            self.assertEqual(voices.index(sets, folder)["lines"], first["lines"])
            self.assertEqual(b.call_count, 1)
            anim = os.path.join(self.tmp, "Game", "EP6", "TSData", "Res", "Sims3D", "Anims.package")
            os.utime(anim, (time.time() + 10, time.time() + 10))
            voices.index(sets, folder)
            self.assertEqual(b.call_count, 2)

    def test_moods_names_and_speakers(self):
        from studio import voices
        for event, mood in (("vox_react_laugh_mild_gigA", "laugh"), ("vox_react_cry_sobA", "cry"), ("vox_soc_waveA", "greet"),
                            ("vox_soc_talk_readA", "talk"), ("vox_react_shock_stndA", "surprised"), ("vox_recept_retchA", "disgusted"),
                            ("vox_maj_stretchA", "tired"), ("vox_soc_hslaper_hifiveA", "happy"), ("vox_ctable_poker_anteA", "other"),
                            ("vox_openmic_sing_aA", "sing"), ("vox_taichi_low_lpbA", "other"), ("vox_attract_thumbsdownA", "angry")):
            with self.subTest(event=event):
                self.assertEqual(voices.mood(event), mood)
        self.assertEqual(voices.label("vox_react_laugh_mild_gigA"), "React, laugh, mild, gig")
        self.assertEqual(set(voices.MOOD_NAMES), {k for k, _, _ in voices.MOODS} | {"other"})
        # (the game's own rule, read from the running Legacy program: even Voice Type is voice A, odd is B)
        self.assertEqual(voices.speaker("Adult", "f", 43967), "afb")
        self.assertEqual(voices.speaker("Adult", "m", 28572), "ama")
        self.assertEqual(voices.speaker("Adult", "m"), "ama")   # (no Voice Type: voice A)
        self.assertEqual([voices.speaker(a, "f", 1) for a in ("Baby", "Toddler", "Child", "Teen", "Young Adult", "Elder")], ["b", "p", "ca", "tfa", "tfa", "efa"])
        self.assertEqual([voices.speaker(a, "m", 1, ghost=True) for a in ("Baby", "Child", "Teen", "Adult", "Elder")], ["b", "cg", "tmg", "amg", "emg"])
        self.assertEqual([voices.speaker("Adult", "f", species=s) for s in ("Large dog", "Small dog", "Cat")], ["nda", "nla", "nka"])
        self.assertEqual(voices.speaker("Adult", "f", species="Cat", ghost=True), "nkg")
        self.assertTrue(all(voices.speaker(a, x, v, ghost=g) in voices.CODES for a in ("Baby", "Toddler", "Child", "Teen", "Young Adult", "Adult", "Elder")
                            for x in "fm" for v in (0, 1) for g in (False, True)))

    @unittest.skipUnless(os.name == "nt", "the Speex library is for Windows")
    def test_a_sim_talking_for_a_while(self):
        from studio import voices
        import wave
        sets = self.made_up_game()
        idx = voices.build(sets)
        got = wave.open(io.BytesIO(voices.run(sets, idx, "afa", "laugh", 2, 7)))
        self.assertEqual((got.getframerate(), got.getnchannels(), got.getnframes()), (32000, 1, 64000))
        self.assertEqual(voices.run(sets, idx, "afa", "any", 2, 7), voices.run(sets, idx, "afa", "any", 2, 7))   # (the same seed, the same run)
        for code, mood, secs in (("afa", "cry", 2), ("zzz", "laugh", 2), ("afa", "sulky", 2), ("afa", "laugh", 0), ("afa", "laugh", 61)):
            with self.subTest(code=code, mood=mood, secs=secs):
                with self.assertRaises(sound.SoundError):
                    voices.run(sets, idx, code, mood, secs, 1)

    @unittest.skipUnless(studio, "the studio folder isn't here")
    def test_a_voice_in_a_scene(self):
        sc = a_scene()
        sc["sims"][0]["sound"] = {"src": "voice:afa:laugh:8:123456", "at": 0, "lips": True, "name": "Adult woman, voice A, laughing, 8 seconds"}
        self.assertEqual(studio.check_scene(sc)["sims"][0]["sound"]["src"], "voice:afa:laugh:8:123456")
        for bad in ("voice:afa:laugh:100:1", "voice:AFA:laugh:8:1", "voice:afa:laugh:8:-1", "voice:afa::8:1"):
            with self.subTest(bad=bad):
                sc2 = a_scene()
                sc2["sims"][0]["sound"] = {"src": bad}
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)


@unittest.skipUnless(studio, "the studio folder isn't here")
class SceneFiles(TempCase):
    def setUp(self):
        super().setUp()
        self.sc = studio.Scenes(self.data)

    def test_a_list_file_that_cant_be_read_is_never_written_over(self):
        # (0.74) a damaged photosims.json, kept.json or sounds.json: shown as empty, and saving refuses rather than
        # writing the one new entry over every old one
        os.makedirs(self.sc.root, exist_ok=True)
        sim = {"name": "Dolma", "sex": "f", "fit": {}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black"}
        jpg = base64.b64encode(bytes((0xFF, 0xD8, 0xFF, 0xE0)) + b"w" * 100 + bytes((0xFF, 0xD9))).decode()
        wav = base64.b64encode(b"RIFF" + (36).to_bytes(4, "little") + b"WAVEfmt " + bytes(28)).decode()
        for name, save in (("photosims.json", lambda: self.sc.save_photo_sim(sim)),
                           ("kept.json", lambda: self.sc.keep(jpg, ["0000a001"], "N001")),
                           ("sounds.json", lambda: self.sc.save_sound(wav, "a sound"))):
            with self.subTest(name=name):
                path = os.path.join(self.sc.root, name)
                with open(path, "w", encoding="utf-8") as f:
                    f.write('[{"id": "0123456789abcdef"}, {"id": ')   # (cut short)
                with self.assertRaisesRegex(studio.Bad, "couldn't be read"):
                    save()
                with open(path, encoding="utf-8") as f:
                    self.assertTrue(f.read().endswith('{"id": '))   # (kept as it was)
        self.assertFalse(os.path.isdir(os.path.join(self.sc.root, "sounds")) and os.listdir(os.path.join(self.sc.root, "sounds")),
                         "no sound file left behind when its list can't be read (audit 20 Dec)")
        self.assertEqual(self.sc.photo_sims(), {"sims": []})
        with self.assertRaisesRegex(studio.Bad, "couldn't be read"):
            self.sc.unkeep("0123456789abcdef", "0000a001")
        os.remove(os.path.join(self.sc.root, "photosims.json"))   # (no file yet: an empty list, and saving works)
        self.assertRegex(self.sc.save_photo_sim(sim)["id"], r"^[0-9a-f]{16}$")

    def test_a_video_kept_again_counts_as_the_newest(self):
        # (0.74) choosing a kept video again marks it as recently used, so the next one kept doesn't push it out
        from studio import video
        folder = os.path.join(self.data, "videos")
        vids = [b"\0\0\0\x18ftypmp42" + bytes([k]) * 64 for k in range(video.KEEP + 1)]
        first = video.keep(vids[0], folder)["id"]
        for k, v in enumerate(vids[1:video.KEEP], 1):
            os.utime(os.path.join(folder, first + ".mp4"), (1000, 1000))   # (the first is the oldest)
            video.keep(v, folder)
        video.keep(vids[0], folder)   # (chosen again)
        video.keep(vids[video.KEEP], folder)   # (one more: the oldest other one goes, not the one just chosen)
        self.assertTrue(os.path.isfile(os.path.join(folder, first + ".mp4")))
        self.assertEqual(len(os.listdir(folder)), video.KEEP)

    def test_save_list_open_delete_and_put_back(self):
        r = self.sc.save(a_scene())
        self.assertRegex(r["id"], r"^[0-9a-f]{16}$")
        rows = self.sc.list()
        self.assertEqual([(x["name"], x["sims"], x["items"], x["who"]) for x in rows],
                         [("Roselands at home", 2, 1, ["Arthur Roseland", "Beatrice Roseland"])])
        self.assertEqual(self.sc.get(r["id"])["scene"]["sims"][0]["expr"], "smile")
        self.sc.save(a_scene(name="Renamed"), r["id"])   # saved again under the same id
        self.assertEqual([x["name"] for x in self.sc.list()], ["Renamed"])
        self.sc.delete(r["id"])
        self.assertEqual(self.sc.list(), [])
        self.assertTrue(os.path.isfile(os.path.join(self.data, "studio", "removed", r["id"] + ".json")))   # kept for Undo
        self.sc.restore(r["id"])
        self.assertEqual(len(self.sc.list()), 1)
        with self.assertRaises(studio.Bad):
            self.sc.save(a_scene(name="  "))   # a scene needs a name
        with self.assertRaises(studio.Bad):
            self.sc.save(a_scene(), "0123456789abcdef")   # saving again: only under the id of a scene that's there

    def test_ids_that_arent_its_own_are_refused(self):
        for sid in ("../../tracker", "0000", "ZZZZZZZZZZZZZZZZ", None, 5, "0123456789abcdef/.."):
            with self.subTest(sid=sid):
                with self.assertRaises(studio.Bad):
                    self.sc.get(sid)
                with self.assertRaises(studio.Bad):
                    self.sc.delete(sid)

    def test_a_damaged_file_is_listed_as_such_and_the_rest_carry_on(self):
        self.sc.save(a_scene())
        with open(os.path.join(self.sc.dir, "0123456789abcdef.json"), "w") as f:
            f.write('{"scene": {"v": 1, "sims": [{"guid": "<b>"}]}}')
        with open(os.path.join(self.sc.dir, "fedcba9876543210.json"), "w") as f:
            f.write("not json")
        with open(os.path.join(self.sc.dir, "00000000000000aa.json"), "w") as f:
            f.write('{"scene": {"v": 1, "camera": {"zoom": 1' + "0" * 400 + '}}}')   # a number too big for a float
        rows = self.sc.list()
        self.assertEqual(sorted(bool(x.get("error")) for x in rows), [False, True, True, True])
        with self.assertRaises(studio.Bad):
            self.sc.get("fedcba9876543210")

    def test_a_pose_held_asleep_keeps_its_shut_eyes(self):   # (2383)
        pose = {"q": [[0, 0, 0, 1]] * 2, "t": [[0, 0, 0]] * 2}
        for shut, kept in ((True, {"shut": True}), (False, {})):
            r = self.sc.save(a_scene(sims=[{"guid": "0000a001", "pose": {**pose, "shut": shut}}]))
            self.assertEqual(self.sc.get(r["id"])["scene"]["sims"][0]["pose"], {**pose, **kept})
        with self.assertRaises(studio.Bad):
            self.sc.save(a_scene(sims=[{"guid": "0000a001", "pose": {**pose, "shut": 1}}]))

    def test_saved_poses(self):
        pose = {"name": "Wave", "bones": ["root", "l_hand"], "pose": {"q": [[0, 0, 0, 1], [0.1, 0, 0, 0.99]], "t": [[0, 0, 0], [0, 0.3, 0]]}}
        r = self.sc.save_pose(pose)
        self.assertEqual([(p["name"], p["bones"]) for p in self.sc.poses()["poses"]], [("Wave", ["root", "l_hand"])])
        for bad in ({**pose, "name": " "}, {**pose, "bones": ["root"]}, {**pose, "bones": ["root", "<b>"]}, {**pose, "extra": 1}, None, []):
            with self.subTest(bad=str(bad)[:60]):
                with self.assertRaises(studio.Bad):
                    self.sc.save_pose(bad)
        self.assertEqual(self.sc.delete_pose(r["id"])["pose"]["name"], "Wave")
        path = os.path.join(self.sc.root, "poses.json")   # a damaged file is never written over
        with open(path, "w") as f:
            f.write("{damaged")
        with self.assertRaises(studio.Bad):
            self.sc.save_pose(pose)
        with open(path) as f:
            self.assertEqual(f.read(), "{damaged")
        os.remove(path)
        self.assertEqual(self.sc.poses()["poses"], [])
        with self.assertRaises(studio.Bad):
            self.sc.delete_pose(r["id"])

    def test_step_3_settings_in_a_scene(self):
        sc = a_scene(light="sunset", free=True)
        sc["sims"][0].update(outfit="formal", oseed=12345, face={"r_brow": 0.5, "l_brow": -0.25}, look="camera")
        sc["sims"][1].update(look="0000a001")
        got = studio.check_scene(sc)
        self.assertEqual((got["light"], got["free"], got["sims"][0]["face"], got["sims"][1]["look"]), ("sunset", True, {"r_brow": 0.5, "l_brow": -0.25}, "0000a001"))
        for bad in ({"face": {"r_brow": 2.1}}, {"face": {"a b": 0}}, {"face": [1]}, {"oseed": -1}, {"oseed": True}, {"look": "the camera"}):
            with self.subTest(bad=bad):
                sc2 = a_scene()
                sc2["sims"][0].update(bad)
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)

    def test_ghosts_in_a_scene(self):
        sc = a_scene()
        sc["sims"][0]["ghost"] = "drowning"
        self.assertEqual(studio.check_scene(sc)["sims"][0]["ghost"], "drowning")
        self.assertEqual(studio.check_scene(a_scene())["sims"][0]["ghost"], "")   # (an older scene: as in life)
        for bad in ("Drowning", "drown", "a b", 1, True):
            with self.subTest(bad=bad):
                sc["sims"][0]["ghost"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc)

    def test_rooms_and_styles_in_a_scene(self):
        sc = a_scene(room={"floor": "floor_clubredwood", "wall": "wall_bluefloral"})
        sc["items"] = [{"key": "sofa", "model": "sofaektorp", "place": {"x": 0, "y": 0, "turn": 0}}]
        got = studio.check_scene(sc)
        self.assertEqual((got["room"], got["items"][0]["model"]), ({"floor": "floor_clubredwood", "wall": "wall_bluefloral"}, "sofaektorp"))
        self.assertIsNone(studio.check_scene(a_scene())["room"])
        for bad in ({"room": {"floor": "wall_x", "wall": "wall_y"}}, {"room": {"floor": "floor_x"}}, {"room": {"floor": "floor_x", "wall": "wall_y", "z": 1}},
                    {"room": "floor_x"}, {"items": [{"key": "sofa", "model": "../x"}]}):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    studio.check_scene(a_scene(**bad))

    def test_a_raised_place(self):   # (8.37, item 45: Page Up raises a Sim or piece; kept only when it isn't 0)
        sc = a_scene()
        sc["items"] = [{"key": "sofa", "place": {"x": 0, "y": 0, "turn": 0, "z": 0.75}}]
        sc["sims"][0]["place"] = {"x": 0, "y": 0, "turn": 0, "z": 0}
        got = studio.check_scene(sc)
        self.assertEqual(got["items"][0]["place"], {"x": 0, "y": 0, "turn": 0, "z": 0.75})
        self.assertEqual(got["sims"][0]["place"], {"x": 0, "y": 0, "turn": 0})
        for bad in (11, "1", True, float("nan")):
            with self.subTest(bad=bad):
                sc["items"][0]["place"]["z"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc)

    def test_finishes_have_the_catalogues_names(self):
        """726: a finish was listed by its file's name, "Deckred wood 2 b"."""
        names = {"floor_deck": '"KwikGro" Deck Flooring', "floor_deck2": '"KwikGro" Deck Flooring', "wall_paint": "Paint"}
        self.assertEqual(studio._catalogue_named([["floor_odd", "Odd"], ["floor_deck2", "Deck 2"], ["floor_deck", "Deck"], ["wall_paint_base", "Paint base"]], names),
                         [["floor_deck", '"KwikGro" Deck Flooring'], ["floor_deck2", '"KwikGro" Deck Flooring 2'], ["floor_odd", "Odd"], ["wall_paint_base", "Paint"]])

    def test_a_things_picture_is_drawn_from_its_mesh_and_texture(self):
        """723: the route's test puts its own mesh in place of this."""
        import struct as st
        square = ([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)])
        planner = mock.Mock(spec=["tex", "texture"])
        planner.tex._load = lambda name, size, get: (1, 1, bytes([30, 200, 40, 255])) if name == "small" else None
        planner.texture = {"ob-big": b"S2TX" + st.pack("<3I", 1, 1, 0) + bytes([200, 40, 40, 255])}.get
        pieces = lambda planner, model, mats: [(t, False, False, *square, []) for t in ("ob-small", "ob-big", "ob-none")]
        with mock.patch.object(studio, "_object_pieces", pieces):
            got = studio._thing_pieces(planner, "m")
        self.assertEqual([p[3] for p in got], [(1, 1, bytes([30, 200, 40, 255])), (1, 1, bytes([200, 40, 40, 255]))], "its small texture, else the big one; none without")
        pic = studio.thing_picture(got[:1], 40, 0.0)
        self.assertGreater(pic[4 * (40 * 20 + 20) + 1], 3 * pic[4 * (40 * 20 + 20)], "green in the middle")

    def test_the_games_names_in_plain_words(self):
        for name, want in [("expensivecamelback", "Expensive camelback"), ("sectionalluxuryendleft", "Sectional luxury end left"),
                           ("colonial2worn", "Colonial 2 worn"), ("artnouveaubrowndk01", "Art nouveau brown dark 01"), ("", ""),
                           ("zqxv", "Zqxv")]:
            with self.subTest(name=name):
                self.assertEqual(studio._words(name), want)

    def test_furniture_uses_table(self):
        import face3d
        keys = [u[0] for u in studio.USES]
        self.assertEqual(len(keys), len(set(keys)))
        uses = {o[3] for o in face3d.OBJECTS}
        for k, label, use, pats, holds in studio.USES:
            with self.subTest(k=k):
                self.assertRegex(k, r"^u-[a-z]+$")   # (a body pose the scene layout and the face3d route tell apart)
                self.assertTrue(use == "" or use in uses or use in studio.STATIONS, use)
                self.assertTrue(label[:1].isupper() and len(label.split()) <= 6, label)
                self.assertEqual(len(holds), 2)
                self.assertTrue(set(holds) <= ({""} if use == "crib" or use in studio.STATIONS and use != "hammock" else {"lap", "together", "head", "belly"}), holds)   # (a baby's crib loops hold nothing)
                self.assertTrue(all("{a}" in p for p in pats))
        self.assertTrue(set(studio.USE_BASE) <= uses)

    def test_doing_one_thing_with_another(self):
        # (E8) the tables agree with each other: every row on the Do list, everything held and every piece to add is one there's a use for
        keys = {u[0]: u for u in studio.USES}
        self.assertEqual(len({t for _, t in studio.DOES}), len(studio.DOES))
        self.assertLessEqual({k for k, _ in studio.DOES}, set(keys))
        self.assertLessEqual(set(studio.USE_HELD), set(keys))
        self.assertEqual(set(studio.USE_HELD), set(studio.HELD_LABELS))
        self.assertEqual({u[2] for u in studio.USES if u[2] in studio.STATIONS}, set(studio.STATIONS), "every piece is used for something")
        self.assertEqual([a[2] for a in studio.STATION_ADDS], [studio.station_use(a[0]) for a in studio.STATION_ADDS], "what's added is what it's used as")
        self.assertEqual({a[2] for a in studio.STATION_ADDS}, set(studio.STATIONS))
        for item, way, words in studio.HOLD_PLAYS:
            with self.subTest(item=item):
                self.assertIn(way, [w[0] for w in studio.HOLD_WAYS[item]])
                self.assertTrue(words[:1].isupper())
        self.assertEqual([studio.station_use(m) for m in ("easel", "easelpaintbrush", "pianograndstage", "sofaclub", "djboothlod30", "telescopecheap")],
                         ["easel", "", "piano", "", "", "telescope"])
        self.assertLessEqual({"o2a-newspaper-read-loopbreathe_anim", "o-easel-paintingpose_anim"}, studio.doing_clips())
        self.assertEqual(studio.doings(None, 5, "f"), {"does": [], "plays": [], "adds": []})   # (nothing for a baby)

    def test_a_piece_to_stand_at_has_its_place(self):
        # (E8) the place comes from the piece's own points; the drums' is the piece's middle; a piece without the point is only a piece
        import face3d
        half = math.sqrt(0.5)
        points = {"easel": {"route_easel_0_n": {"at": (0.1, -0.9, 0.3), "turn": (0.0, 0.0, half, half)}}, "musicdrumkit": {"seat": {"at": (1.0, 1.0, 0.0), "turn": (0.0, 0.0, 0.0, 1.0)}},
                  "punchingbag": {"else": {"at": (1.0, 1.0, 0.0), "turn": (0.0, 0.0, 0.0, 1.0)}}, "sofaclub": {}}
        stage = {"body": {"parts": [{"mesh": {}, "tex": "t"}]}, "hair": None, "slots": []}
        with mock.patch.object(face3d.Planner, "object_nodes", lambda planner, model: points[model]), \
                mock.patch.object(studio, "station_things", lambda planner, model: None):
            self.assertEqual(studio.station_spots(None, "easel"), [[0.1, -0.9, 0.0, 1.5708]])
            self.assertEqual(studio.station_spots(None, "musicdrumkit"), [[0.0, 0.0, 0.0, 0.0]])
            self.assertEqual([studio.station_spots(None, m) for m in ("punchingbag", "sofaclub")], [[], []])
            got = studio.as_station(None, "easel", stage, 2.5)
            self.assertEqual((got["use"], got["slots"], got["body"]["parts"]), ("easel", [[0.1, -0.9, 2.5, 1.5708]], stage["body"]["parts"]))   # (upstairs)
            self.assertIs(studio.as_station(None, "punchingbag", stage), stage)
            self.assertIsNone(studio.as_station(None, "easel", None))
            self.assertNotIn("use", stage, "the kept piece isn't changed")

    def test_an_animations_events(self):
        # (E8) a table of rows (a pad, the moment, the kind, the text's length, a pad), then the texts, each ended by a nought its length leaves out
        pad = b"\xf0\x05\xba\x11"

        def clip(events, cut=0):
            d = b"??\x12cAnimResourceConst" + struct.pack("<II", 0, 0) + b"\x01a" + struct.pack("<II", 0, 0) + b"\x01b" + struct.pack("<I", 0) + struct.pack("<HHH", 900, 2, len(events))
            d += b"bones and " + pad + b" the like" + b"".join(pad + struct.pack("<HHH", ms, kind, len(t)) + pad for ms, kind, t in events)
            d += b"".join(t.encode("latin1") + b"\0" for _, _, t in events)
            return d[:len(d) - cut]
        text = "snapObjectRoot=newspaperreading\nsnapTargetSlot=r_hand_grip"
        self.assertEqual(studio.clip_events(clip([(0, 1005, text), (433, 1014, "sound_name=page_turn"), (900, 8, "")])),
                         [(0, 1005, {"snapObjectRoot": "newspaperreading", "snapTargetSlot": "r_hand_grip"}), (433, 1014, {"sound_name": "page_turn"}), (900, 8, {})])
        self.assertEqual(studio.clip_events(clip([])), [])
        for d in (clip([(0, 1005, text)], cut=3), b"not one"):
            with self.subTest(d=d[:8]), self.assertRaises(ValueError):
                studio.clip_events(d)

    def test_lamps_lit_on_a_lot(self):
        # (1.05) an unlit part takes its lit twin where the piece has one; nothing else changes
        class P:
            have = {"lamp_shade_pink_lit_txmt", "lamp_bulb_unlit_txmt", "lamp_base_txmt"}

            def _obj_res(self, kind, name):
                return b"x" if name in self.have else None
        self.assertEqual(studio._lit_material(P(), "lamp_shade_pink_unlit"), "lamp_shade_pink_lit")
        self.assertEqual(studio._lit_material(P(), "lamp_bulb_unlit"), "lamp_bulb_unlit")   # (no lit twin: kept)
        self.assertEqual(studio._lit_material(P(), "lamp_base"), "lamp_base")
        self.assertEqual(studio._lit_material(P(), "lamp_shade_pink_lit"), "lamp_shade_pink_lit")
        self.assertEqual(studio._lit_material(P(), "lamp_unlitshade"), "lamp_unlitshade")   # (only the whole word)
        page = pagefiles.page_text(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "web"), "scene.js")   # (8.33: with its parts)
        self.assertIn('l.things && litNow() ? "&lit=1"', page)
        self.assertIn('LOT_LIT.includes(S.scene.light) || (S.scene.light === "game" && GS.to === "night")', page)   # (phase 3.3: and at the game's night)

    def test_seat_lift_for_hot_tubs(self):
        # (1.05) a hot tub's soaks play from its corner seat slots, all at one height: the Sim lifted to it; any other
        # piece's clips play from the floor, and an unreadable or uneven tub lifts nobody
        class P:
            def __init__(self, got):
                self.got = got

            def object_stage(self, key, model=None):
                if isinstance(self.got, Exception):
                    raise self.got
                return self.got if key == "hottub" else None
        tub = {"slots": [[1.2643, 1.263, 0.9111, 2.3562], [1.2643, 0.263, 0.9111, 0.7854], [0.2643, 0.263, 0.9111, -0.7854]]}
        self.assertAlmostEqual(studio._seat_lift(P(tub), "tub"), 0.911)
        self.assertEqual(studio._seat_lift(P(tub), "dine"), 0.0)
        self.assertEqual(studio._seat_lift(P(tub), ""), 0.0)
        self.assertEqual(studio._seat_lift(P(None), "tub"), 0.0)
        self.assertEqual(studio._seat_lift(P({"slots": [[0, 0, 0.9, 0], [0, 0, 0.5, 0]]}), "tub"), 0.0)
        self.assertEqual(studio._seat_lift(P(ValueError("damaged")), "tub"), 0.0)
        tubs = [u for u in studio.USES if u[2] == "tub"]
        self.assertEqual(len(tubs), 4)
        self.assertTrue(all(p.startswith("{a}2o-hottub-soak-") for u in tubs for p in u[3]))
        self.assertIn("u-floorsit", {u[0] for u in studio.USES if u[2] == ""})

    def test_a_sunken_hot_tub(self):
        # the sunken tub's seats are at the water, on the ground: the Sims in it go lower by the raised tub's height, which the soaks are
        # made at, and the floor under it is left out; any other piece is as it was
        raised = {"slots": [[1.2643, 1.263, 0.9111, 2.3562], [0.2643, 0.263, 0.9111, -0.7854]], "use": "tub"}
        sunken = {"slots": [[1.5, 1.5, 0.0, 2.3562], [0.5, 0.5, 0.0, -0.7854]], "use": "tub"}

        class P:
            def object_stage(self, key, model=None):
                return raised if key == "hottub" and model in (None, "hottubraisedvalue") else sunken if model == "hottubsunken" else None
        got = studio.sunken_tub(P(), "hottubsunken", sunken)
        self.assertEqual((got["sink"], got["holes"], got["slots"]), (-0.911, [[0, 0, 0.0, 0, *studio.SUNKEN_HOLE]], sunken["slots"]))
        self.assertNotIn("sink", sunken)   # (the planner's own copy is left alone)
        # (2265) its deck's sides carried on down, in the colour of their lowest edge, for a slope
        import face3d
        deck = face3d.mesh_json([(-0.5, -0.5, 0.2), (2.5, -0.5, 0.2), (-0.5, -0.5, 0.0), (-0.5, 2.5, 0.0)], [(0, 0), (1, 0), (0.25, 0.75), (0.5, 1)], [(0, 1, 2), (0, 2, 3)])
        water = {"mesh": face3d.mesh_json([(0, 0, 0), (1, 0, 0), (1, 1, 0)], [(0, 0)] * 3, [(0, 1, 2)]), "tex": "water"}
        whole = studio.sunken_tub(P(), "hottubsunken", {**sunken, "body": {"parts": [water, {"mesh": deck, "tex": "deck"}]}})["body"]["parts"]
        self.assertEqual((len(whole), whole[2]["tex"], whole[2]["mesh"]["n"]), (3, "deck", 16))
        pos, uv = (struct.unpack("<%df" % (len(b) // 4), b) for b in (base64.b64decode(whole[2]["mesh"][k]) for k in ("pos", "uv")))
        self.assertEqual((min(pos[2::3]), max(pos[::3]), set(zip(uv[::2], uv[1::2]))), (-1.0, 2.5, {(0.25, 0.75)}))
        self.assertEqual(studio.sunken_tub(P(), "hottubsunken", sunken, 0.75)["holes"][0][2], 0.75)   # (taken from a terrace)
        self.assertIs(studio.sunken_tub(P(), "hottubraisedvalue", raised), raised)
        self.assertIsNone(studio.sunken_tub(P(), "hottubsunken", None))
        self.assertNotIn("sink", studio.sunken_tub(P(), "hottubsunken", {"slots": [[0, 0, 0, 0], [0, 0, 0.5, 0]]}))   # (seats at two heights: nobody's moved)
        things = [[4, "hottubsunken", "hottub", "Hot tub sunken", -9, -11.5, 0.75, 4.7], [5, "hottubraisedvalue", "hottub", "Hot tub raised", 1, 2, 0, 0]]
        self.assertEqual(studio.lot_holes(things), [[-9, -11.5, 0.75, 4.7, *studio.SUNKEN_HOLE]])
        self.assertEqual((studio.lot_holes(None), studio.lot_holes([])), ([], []))
        # a lot's own tubs are a kind of furniture with seats, both styles by a plain name and the tub's water by itself left out
        self.assertEqual([studio.lot_thing_key(m) for m in ("hottubsunken", "hottubraisedvalue")], ["hottub", "hottub"])

        class Q(P):
            def status(self):
                return "ready"

            def _objects(self):
                return {"shpe": dict.fromkeys(("hottubopaque_hottubopaque_shpe", "hottubraisedvalue_hottubraised_shpe", "hottubraisedvaluelod90_hottubraised_shpe",
                                               "hottubsunken_accessdoor_shpe", "hottubsunken_hottubsunken_shpe", "hottubsunkenlod90_hottubsunken_shpe"), 1)}
        q = Q()
        self.assertEqual(studio.object_models(q, "hottub"), [["hottubraisedvalue", "Raised"], ["hottubsunken", "Sunken"]])
        self.assertEqual(studio.scene_piece(q, "hottub", "hottubsunken")["sink"], -0.911)

    def test_use_pieces_table(self):
        # (0.91) knitting and eating name uses that exist, hand targets the game's, bones a Sim has
        keys = {u[0]: u for u in studio.USES}
        for k, (model, clip, points, bone, label) in studio.USE_PROPS.items():
            with self.subTest(k=k):
                self.assertIn(k, keys)
                self.assertTrue(clip.startswith("o-") and model and label[:1].isupper())
                self.assertEqual(set(points), {"l_handcontrol1", "r_handcontrol1"})
                self.assertIn(bone, ("l_hand", "r_hand"))
        for k, (spoon, clip, grip, hand, bowl, bowl_bone, label) in studio.USE_EATING.items():
            with self.subTest(k=k):
                self.assertIn(k, keys)
                self.assertEqual(keys[k][2], "dine")   # (the bowl goes at the game's table height)
                self.assertTrue(clip.startswith("o2a-") and grip.endswith("_grip") and grip.startswith(hand))
                self.assertTrue(bowl and bowl_bone and label[:1].isupper())
        self.assertFalse(set(studio.USE_PROPS) & set(studio.USE_EATING))

    def test_hand_binds(self):
        # (0.93) the hand targets' points read from a clip's IK chains as the game stores them: the point's hash,
        # its mirror's, then the target's channels, five bytes apart; a point on the piece (not the Sim's) left out
        import ccscan
        for n in ("l_handcontrol1", "bellytarget_surface", "head_grip"):
            self.assertEqual(studio._crc32_mpeg2(n.encode()), ccscan.crc32_mpeg2(n.encode()))
        h = lambda n: struct.pack("<I", studio._crc32_mpeg2(n.encode()))
        chain = lambda a, b, goal: h(a) + b"\x00" + h(b) + b"\x00" + h(goal) + b"\x00" + h(goal + "rot")
        sk = {"l_thighfronttarget_surface": {}, "r_thighfronttarget_surface": {}, "bellytarget_surface": {}, "head_grip": {}}
        d = (b"\x07" * 13 + chain("l_thighfronttarget_surface", "r_thighfronttarget_surface", "l_handcontrol1")
             + chain("bellytarget_surface", "bellytarget_surface", "r_handcontrol1") + b"\x01" * 9)
        self.assertEqual(studio._hand_binds(d, sk), {"l_handcontrol1": "l_thighfronttarget_surface", "r_handcontrol1": "bellytarget_surface"})
        # a point that isn't the Sim's, a pair that aren't mirror images, and no chain at all
        self.assertEqual(studio._hand_binds(chain("bowl_slot", "bowl_slot", "l_handcontrol1"), sk), {})
        self.assertEqual(studio._hand_binds(chain("head_grip", "bellytarget_surface", "r_handcontrol1"), sk), {})
        self.assertEqual(studio._hand_binds(b"\x00" * 40, sk), {})

    def test_pet_expressions(self):
        # (0.94) a pet clip's face: brows and mouth at their strongest moment, the lids as they mostly are (a blink
        # left out), tiny weights dropped; then each kind's list from the first clip of each expression it has
        from unittest import mock
        import face3d
        an = {"ticks": 40, "petmorphs": {"snarl": [(0, 0.0), (20, 1.0), (40, 0.0)], "sniff": [(0, 0.01), (40, 0.01)],
                                         "l_blideye": [(0, 0.0), (9, 0.0), (10, 1.0), (11, 0.0), (40, 0.0)],
                                         "r_tlideye": [(0, 0.6), (40, 0.6)]}}
        self.assertEqual(studio._pet_face_of(an), {"snarl": 1.0, "r_tlideye": 0.6})
        self.assertIsNone(studio._pet_face_of({"ticks": 10, "petmorphs": {}}))
        faces = {"d-idle-stand-growl-loop": {"ticks": 4, "petmorphs": {"growl": [(0, 0.8)], "l_angrybrow": [(0, 1.0)]}},
                 "d-idle-stand-breathe": {"ticks": 4, "petmorphs": {"smile": [(0, 0.36)]}},
                 "d-idle-stand-whine-loop": {"ticks": 4, "petmorphs": {"smile": [(0, 0.2)]}},   # (too faint: left out)
                 "f-cap-agressive-hiss": {"ticks": 4, "petmorphs": {"snarl": [(0, 0.9)]}},
                 "f-idle-stand-growl-loop": {"ticks": 4, "petmorphs": {}}}   # (a clip that moves no face)
        files = {n + "_anim": (n, 0, 1, False) for n in faces}
        planner = type("P", (), {})()
        with mock.patch.object(studio, "_anim_index", return_value=files), mock.patch.object(face3d, "read_res", side_effect=lambda n, *_: n),                 mock.patch.object(face3d, "read_anim", side_effect=lambda n: faces[n]):
            got = studio.pet_expressions(planner)
            self.assertIs(studio.pet_expressions(planner), got)   # (worked out once)
        self.assertEqual(set(got), set(studio.PET_LETTERS))
        self.assertEqual(got["d"], [["calm", "Calm", {"smile": 0.36}], ["growl", "Growling", {"growl": 0.8, "l_angrybrow": 1.0}]])
        self.assertEqual(got["f"], [["hiss", "Hissing", {"snarl": 0.9}]])
        self.assertEqual(got["k"], [])
        for key, label, pats in studio.PET_EXPRESSIONS:
            self.assertTrue(key.isalpha() and label[:1].isupper() and label[1:].islower() and pats and all(p.startswith("{l}-") for p in pats))

    @staticmethod
    def _cres(nodes):
        """A scene graph of transform nodes only: [(name, [child block numbers], t, q, bone)]."""
        out = struct.pack("<II", 0, len(nodes)) + struct.pack("<%dI" % len(nodes), *[0x65246462] * len(nodes))
        for name, kids, t, q, bone in nodes:
            out += bytes([14]) + b"cTransformNode" + struct.pack("<II", 0x65246462, 7)
            out += bytes([20]) + b"cCompositionTreeNode" + struct.pack("<II", 0, 11)
            out += bytes([16]) + b"cObjectGraphNode" + struct.pack("<II", 0, 4) + struct.pack("<I", 0)
            out += bytes([len(name)]) + name.encode() + struct.pack("<I", len(kids))
            out += b"".join(struct.pack("<HI", 1, c) for c in kids)
            out += struct.pack("<3f4fI", *t, *q, bone)
        return out

    def test_object_skeleton(self):
        one = (0.0, 0.0, 0.0, 1.0)
        d = self._cres([("piece", [1], (0, 0, 0), one, 0), ("root_trans", [2], (0, 0.5, 0.25), one, 1),
                        ("slot_left_ik", [], (0.125, 0, 0), one, 0xFFFFFFFF)])
        sk = studio.object_skeleton(d)
        self.assertEqual({n: b["parent"] for n, b in sk.items()}, {"piece": None, "root_trans": "piece", "slot_left_ik": "root_trans"})
        self.assertEqual(sk["root_trans"]["t"], (0.0, 0.5, 0.25))
        self.assertEqual((sk["piece"]["bone"], sk["root_trans"]["bone"], sk["slot_left_ik"]["bone"]), (0, 1, None))
        self.assertFalse(any(b["shape"] for b in sk.values()))
        W = studio._rest_world(sk, [1.0, 0.0, 0.0])
        self.assertEqual([round(c, 6) for c in W["slot_left_ik"][1]], [1.125, 0.5, 0.25])
        for bad in (b"", b"\0" * 12, d[:-10], self._cres([("a", [], (0, 0, 0), one, 0), ("b", [], (0, 0, 0), one, 1)]),
                    self._cres([("a", [], (0, 0, 0), one, 0), ("a", [], (0, 0, 0), one, 1)]),
                    self._cres([("a", [], (float("nan"), 0, 0), one, 0)])):
            with self.subTest(bad=bad[:20]):
                with self.assertRaises(ValueError):
                    studio.object_skeleton(bad)

    def test_posed_piece(self):
        # (0.91) each point skinned by its bone as posed, then in the Sim bone's space; no weights: its one shape's node
        import face3d

        class Mesh:
            v = [(0.0, 0.0, 0.0), (0.1, 0.0, 0.0), (0.0, 0.1, 0.0)]
            n = [(0.0, 0.0, 1.0)] * 3
            uv = [(0.0, 0.0)] * 3
        mesh = Mesh()
        mesh._g = {"joints": [((0.0, 0.0, 0.0, 1.0), (0.0, 0.0, -0.5))]}
        osk = {"piece": {"parent": None, "bone": None, "shape": False}, "grip": {"parent": "piece", "bone": 0, "shape": True}}
        W = {"piece": ((0.0, 0.0, 0.0, 1.0), [0.0, 0.0, 0.0]), "grip": ((0.0, 0.0, 0.0, 1.0), [1.0, 2.0, 3.0])}
        hand = ((0.0, 0.0, 0.0, 1.0), [1.0, 0.0, 0.0])
        with mock.patch.object(studio, "_object_meshes", lambda *a: iter([("t1", False, 0, mesh, [0, 1, 2], [(0, 1, 2)])])),                 mock.patch.object(face3d, "skin", lambda m: ([[(0, 1.0)]] * 3, None)),                 mock.patch.object(face3d, "mesh_json", lambda V, uv, T, N: {"V": V, "T": T}):
            got = studio._posed_prop(None, "piece", osk, W, hand)
            self.assertEqual([[round(c, 6) for c in v] for v in got["parts"][0]["mesh"]["V"]], [[0, 2, 2.5], [0.1, 2, 2.5], [0, 2.1, 2.5]])
            self.assertIsNone(got["more"])
        with mock.patch.object(studio, "_object_meshes", lambda *a: iter([("t1", False, 0, mesh, [0, 1, 2], [(0, 1, 2)])])),                 mock.patch.object(face3d, "skin", lambda m: None),                 mock.patch.object(face3d, "mesh_json", lambda V, uv, T, N: {"V": V, "T": T}):
            got = studio._posed_prop(None, "piece", osk, W, hand)   # (a rigid piece: hung on "grip", its one shape)
            self.assertEqual([[round(c, 6) for c in v] for v in got["parts"][0]["mesh"]["V"]], [[0, 2, 3], [0.1, 2, 3], [0, 2.1, 3]])
        with mock.patch.object(studio, "_object_meshes", lambda *a: iter([])):
            self.assertIsNone(studio._posed_prop(None, "piece", osk, W, hand))

    def test_possible_children_in_a_scene(self):
        kid = {"a": "0000a001", "b": "0000a002", "seed": 12345, "sex": "f", "style": "", "outfit": "", "oseed": 0, "pin": "1-2---",
               "carrier": "", "twins": True, "firstborn": "", "k": "t2"}
        sc = a_scene()
        sc["sims"][0]["kid"] = kid
        self.assertEqual(studio.check_scene(sc)["sims"][0]["kid"], kid)
        self.assertIsNone(studio.check_scene(a_scene())["sims"][0]["kid"])
        for bad in ({"k": "x1"}, {"k": ""}, {"a": "nothex!!"}, {"seed": -1}, {"sex": "x"}, {"pin": "123"}, {"twins": "yes"}, {"extra": 1}):
            with self.subTest(bad=bad):
                sc["sims"][0]["kid"] = dict(kid, **bad)
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc)

    def test_sims_from_other_neighbourhoods(self):
        """(0.22) a Sim and a child's parents can come from another neighbourhood than the scene's."""
        sc = a_scene()
        sc["sims"][0]["hood"] = "N002"
        self.assertEqual(studio.check_scene(sc)["sims"][0]["hood"], "N002")
        self.assertEqual(studio.check_scene(a_scene())["sims"][0]["hood"], "")
        kid = {"a": "0000a001", "b": "0000a002", "seed": 7, "sex": "", "style": "", "outfit": "", "oseed": 0, "pin": "",
               "carrier": "", "twins": False, "firstborn": "", "k": "k1", "hb": "N002"}
        sc["sims"][0]["kid"] = kid
        self.assertEqual(studio.check_scene(sc)["sims"][0]["kid"], kid)   # (ha left out: the scene's own)
        for bad in ({"hb": "a\x01b"}, {"hb": 5}):
            with self.subTest(bad=bad):
                sc["sims"][0]["kid"] = dict(kid, **bad)
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc)

    def test_timeline_in_a_scene(self):
        pose = {"q": [[0, 0, 0, 1]] * 3, "t": [[0, 0, 0]] * 3}
        sc = a_scene(timeline={"len": 6, "loop": False, "alive": True})
        sc["sims"][0]["keys"] = [dict(pose, at=2.5, place={"x": 1, "y": 0, "turn": 0}), dict(pose, at=0, place={"x": 0, "y": 0, "turn": 0})]
        got = studio.check_scene(sc)
        self.assertEqual([k["at"] for k in got["sims"][0]["keys"]], [0, 2.5])   # (in time order)
        self.assertEqual(got["timeline"], {"len": 6, "loop": False, "alive": True})
        self.assertEqual(studio.check_scene(a_scene())["timeline"], {"len": 4, "loop": True, "alive": True})
        kept = studio._keys([dict(pose, at=1, place={}, flow=True), dict(pose, at=2, place={}, flow=False)])   # (8.47: a pose a dance passes through)
        self.assertEqual([k.get("flow") for k in kept], [True, None])
        for bad in ([dict(pose, at=1, place={}, flow=1)], [dict(pose, at=61, place={})], [{"at": 1, "q": [], "t": [], "place": {}}],
                    [dict(pose, at=1, place={}, extra=1)], [dict(pose, at=1, place={})] * 31, "keys"):
            with self.subTest(bad=str(bad)[:60]):
                sc2 = a_scene()
                sc2["sims"][0]["keys"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)
        many = a_scene()
        many["sims"] = [dict(many["sims"][0], guid="0000a%03x" % n, keys=[dict(pose, at=k, place={}) for k in range(30)]) for n in range(7)]
        with self.assertRaises(studio.Bad):   # (more than 200 poses in the whole scene)
            studio.check_scene(many)
        for bad in ({"len": 0}, {"len": 61}, {"loop": "yes"}, {"speed": 2}):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    studio.check_scene(a_scene(timeline=bad))

    def test_poses_dances_and_moves_named_plainly(self):
        for rest, group, want in [("goofy-01", "Photo booth", "Goofy 1"), ("crazyarms-loopbreathe", "Camera poses", "Crazy arms"),
                                  ("dif-posabodyroll", "Rave", "Hard: body roll (A)"), ("confusedloopa", "Slap dance", "Getting it wrong, A"),
                                  ("loopb-mid", "Hula", "Part B, fairly well"), ("loopgiddyup-low", "Smustle", "Giddy up, learning"), ("breathe", "Tai chi", "Ready to start"),
                                  ("posawigglehips", "Children's dances", "Wiggle hips (A)"), ("sidetosidewobble", "Toddlers' dances", "Side to side"),
                                  ("03", "Create-a-Sim", "Pose 3"), ("loop2", "Fire dance", "Part 2"), ("", "Cheering", "Cheering"),
                                  ("inplace-hipshift-armsup", "On the spot", "Hip shift arms up")]:
            with self.subTest(rest=rest):
                self.assertEqual(studio._move_label(rest, group), want)
        clips = ["a-dance-shy-transatob", "a-react-cheer-start-standing", "a-camerapose-peace-stop", "a-firedance-learningsim-fail"]
        self.assertTrue(all(studio._SKIP_CLIP.search(c) for c in clips), "a start, stop or teaching clip offered")
        self.assertFalse(studio._SKIP_CLIP.search("a-dance-shy-loopstep"))
        for menu, group, rx in studio.MOVE_FAMILIES:
            with self.subTest(group=group):
                self.assertIn(menu, ("poses", "dances", "moves"))
                self.assertTrue(rx.startswith(("a-", "c-solodance-", "p-solodance-")), "families are named by the adults' animations, but for the younger ones' own dances")

    def test_effects_captions_and_camera_points_in_a_scene(self):
        sc = a_scene(fx={"look": "old", "bloom": True, "vignette": False, "grain": True, "letterbox": False},
                     captions=[{"id": "ab12", "kind": "speech", "text": "Hello!\nHow are you?", "x": 0.4, "y": 0.2, "who": "0000a001"}],
                     camkeys=[{"at": 3, "camera": {"yaw": 1, "pitch": 10, "zoom": 2, "lift": 0, "pan": [0, 0]}}, {"at": 0, "camera": {}}])
        got = studio.check_scene(sc)
        self.assertEqual(got["fx"]["look"], "old")
        self.assertEqual(got["captions"][0]["text"], "Hello!\nHow are you?")
        self.assertEqual([k["at"] for k in got["camkeys"]], [0, 3])
        gone = studio.check_scene(a_scene(captions=[{"id": "1", "kind": "speech", "text": "a\tb", "who": "0000ffff"}]))["captions"][0]
        self.assertEqual((gone["who"], gone["text"]), ("", "a\tb"))   # (a Sim no longer in the scene: no one; a tab is fine)
        for bad in ({"fx": {"look": "neon"}}, {"captions": [{"id": "1", "kind": "shout"}]}, {"captions": [{"id": "1", "text": "x" * 201}]}, {"captions": [{"id": str(n)} for n in range(11)]}, {"camkeys": [{"at": 0, "camera": {}}] * 6}):
            with self.subTest(bad=str(bad)[:50]):
                with self.assertRaises(studio.Bad):
                    studio.check_scene(a_scene(**bad))

    def test_a_sims_sound_in_a_scene(self):
        sc = a_scene()
        sc["sims"][0]["sound"] = {"src": "game:ep6-voice1:ff12ab34", "at": 1.25, "lips": True, "name": "Voices 1, number 3"}
        sc["sims"][1]["sound"] = {"src": "own:0123456789abcdef", "at": 0}
        got = studio.check_scene(sc)
        self.assertEqual(got["sims"][0]["sound"], {"src": "game:ep6-voice1:ff12ab34", "at": 1.25, "lips": True, "name": "Voices 1, number 3"})
        self.assertEqual(got["sims"][1]["sound"], {"src": "own:0123456789abcdef", "at": 0, "lips": True, "name": ""})
        self.assertIsNone(studio.check_scene(a_scene())["sims"][0]["sound"])
        for bad in ({"src": "http://example.com/a.mp3"}, {"src": "own:../../x"}, {"src": "game:base voice:00000001"}, {"src": "own:0123456789abcdef", "at": 61},
                    {"src": "own:0123456789abcdef", "volume": 1}, "own:0123456789abcdef", {"at": 1}):
            with self.subTest(bad=bad):
                sc2 = a_scene()
                sc2["sims"][0]["sound"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)

    def test_things_switched_on_and_what_lights_a_room(self):
        """(8.47) a lot's lamps give light from their glowing parts, and televisions, computers and fires can be switched on."""
        class Planner:
            def __init__(self):
                self._glowing = {"t-lit"}
            def _obj_res(self, kind, name):
                return b"x" if name != "tvcheap_none_txmt" and "missing" not in name else None
        on = lambda m: studio._on_material(Planner(), m)
        self.assertEqual([on(m) for m in ("tvwall_screen_off", "televisionexpensive_screen_off", "tvatomicage_screenoff")], ["tvscreenanimations_screen_simscommercial"] * 3)
        self.assertEqual([on(m) for m in ("computercheap_screen_off", "fireplacemountain_logs_logs", "fireplaceatomicage_logs_off", "fridge_door", "computermissing_screen_off")],
                         ["computercheap_screen_desktop", "fireplacemountain_logs_logsred", "fireplaceatomicage_logs_on", "fridge_door", "computermissing_screen_off"])
        pieces = [("t-base", False, 0, [(0, 0, 0)], [], [], []), ("t-lit", False, 0, [(0, 0, 1.5), (0.2, 0, 1.7)], [], [], [])]
        self.assertEqual([round(c, 3) for c in studio._lamp_at(Planner(), "lightingfloorquaint", pieces)], [0.1, 0.0, 1.6])
        self.assertIsNone(studio._lamp_at(Planner(), "stovecheap", pieces), "an oven's glow doesn't light the room")
        self.assertIsNone(studio._lamp_at(Planner(), "lightingfloorquaint", pieces[:1]))
        self.assertEqual(studio.check_scene(a_scene(lot={"id": 7, "name": "", "things": True, "on": True}))["lot"]["on"], True)

    def test_a_lot_things_chosen_colours_are_kept(self):
        item = {"key": "sofa", "label": "Sofa", "place": {"x": 0, "y": 0, "turn": 0}, "model": "lot_7_4_p0"}
        sc = a_scene(); sc["items"] = [dict(item, dress={"fabric": "sofaclub_fabric_blue"}), item]
        for r in sc["sims"]:
            r["seat"] = None
        got = studio.check_scene(sc)["items"]
        self.assertEqual((got[0]["dress"], "dress" in got[1]), ({"fabric": "sofaclub_fabric_blue"}, False))
        for bad in ({"fabric": "../x"}, ["a"], {"fabric": 5}, {str(k): "a" for k in range(13)}):
            sc["items"] = [dict(item, dress=bad)]
            with self.assertRaises(studio.Bad, msg=str(bad)[:30]):
                studio.check_scene(sc)

    def test_a_lots_leftover_and_repeated_records_drawn_once(self):
        """(8.47) one thing's records on several tiles are one thing, its lead's record kept; what's left of removed things isn't drawn."""
        recs = {10: ("sofaclub", (1.0, 1.0, 0.0)), 11: ("sofaclub", (1.0, 1.0, 0.0)), 12: ("tvwall", (5.0, 5.0, 0.0)), 13: ("doorvalue", (7.0, 7.0, 0.0)), 14: ("vase", (2.0, 2.0, 0.0))}
        class Pkg:
            entries = [(0xFA1C39F7, 0, i, 0) for i in recs]
            def of_type(self, t):
                return [e for e in self.entries if e[0] == t]
            def data(self, e):
                return e[2]
        with mock.patch.object(studio, "lot_object_record", lambda d: (recs[d][0], {}, recs[d][1], (0, 0, 0, 1))), \
                mock.patch.object(studio, "lot_leftovers", lambda pkg, ids: {12, 13}):
            self.assertEqual(studio._unseen_records(Pkg(), set(), {}), {1, 2}, "a door's record is kept, as the lot checks keep it")
            self.assertEqual(studio._unseen_records(Pkg(), {0}, {}), {0, 1, 2}, "taking the sofa away takes both its records")

    def test_who_a_game_part_is_for_reads_as_a_player_says_it(self):
        """(8.35) Make for the game's lists said "toddler everyone" and "teen women"."""
        self.assertEqual([studio.who_for(a, s) for a, s in (("p", "u"), ("t", "f"), ("c", "m"), ("e", "f"), ("a", "m"), ("y", None))],
                         ["toddlers", "teen girls", "boys", "elder women", "men", "everyone"])

    def test_music_for_the_whole_scene(self):
        """(0.47) one sound under everyone's, kept with the scene; an older scene has none."""
        sc = a_scene()
        sc["music"] = {"src": "game:music1:0000beef", "at": 2, "vol": 0.5, "name": "Music 1, number 4"}
        self.assertEqual(studio.check_scene(sc)["music"], {"src": "game:music1:0000beef", "at": 2, "vol": 0.5, "name": "Music 1, number 4"})
        sc["music"] = {"src": "own:0123456789abcdef"}
        self.assertEqual(studio.check_scene(sc)["music"], {"src": "own:0123456789abcdef", "at": 0, "vol": 0.8, "name": ""})
        self.assertIsNone(studio.check_scene(a_scene())["music"])
        for bad in ({"src": "http://example.com/a.mp3"}, {"src": "own:0123456789abcdef", "vol": 2}, {"src": "own:0123456789abcdef", "lips": True},
                    {"src": "own:0123456789abcdef", "at": -1}, "own:0123456789abcdef", {"vol": 1}):
            with self.subTest(bad=bad):
                sc2 = a_scene()
                sc2["music"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)

    def test_the_video_kept_with_a_scene(self):
        """(0.47) the video a movement came from, by the tracker's id; one not sent yet isn't kept, and Sims no longer
        in the scene are left out of who it was copied to."""
        sc = a_scene()
        guids = [x["guid"] for x in sc["sims"]]
        sc["refvideo"] = {"id": "0123456789abcdef", "from": 3.5, "at": 1, "speed": 0.5, "who": [guids[0], "00000bad"]}
        self.assertEqual(studio.check_scene(sc)["refvideo"], {"id": "0123456789abcdef", "from": 3.5, "at": 1, "speed": 0.5, "who": [guids[0]]})
        sc["refvideo"] = {"id": "", "from": 0, "at": 0, "speed": 1, "who": []}
        self.assertIsNone(studio.check_scene(sc)["refvideo"])
        self.assertIsNone(studio.check_scene(a_scene())["refvideo"])
        for bad in ({"id": "../x"}, {"id": "0123456789abcdef", "speed": 9}, {"id": "0123456789abcdef", "who": "all"},
                    {"id": "0123456789abcdef", "who": ["a b"]}, {"id": "0123456789abcdef", "url": "blob:x"}, "0123456789abcdef"):
            with self.subTest(bad=bad):
                sc2 = a_scene()
                sc2["refvideo"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)

    def test_movement_copied_from_a_video_in_a_scene(self):
        m = {"at": 1.5, "fps": 15, "bones": ["pelvis", "l_upperarm"], "q": [0, 0, 0, 10000] * 2 * 3, "lift": [0, -20, -40], "turn": [0, 100, 200],
             "name": "Dance, person 1", "src": ""}
        sc = a_scene()
        sc["sims"][0]["motion"] = m
        self.assertEqual(studio.check_scene(sc)["sims"][0]["motion"], m)
        self.assertIsNone(studio.check_scene(a_scene())["sims"][0]["motion"])
        for bad in (dict(m, fps=7), dict(m, bones=["pelvis", "pelvis"]), dict(m, bones=["Pelvis!", "x"]), dict(m, q=m["q"][:-1]),
                    dict(m, lift=[0, 0]), dict(m, turn=[0, 0, 0, 0]), dict(m, q=[0.5] * 24), dict(m, q=[20000] + m["q"][1:]),
                    dict(m, lift=[True, 0, 0]), dict(m, q=[0, 0, 0, 0] + m["q"][4:]), dict(m, q=[0, 0, 0, 5000] + m["q"][4:]), dict(m, extra=1), dict(m, lift=[0], turn=[0], q=[0, 0, 0, 10000] * 2),
                    dict(m, lift=[0] * 451, turn=[0] * 451, q=[0, 0, 0, 10000] * 2 * 451), dict(m, at=61), "motion"):
            with self.subTest(bad=str(bad)[:70]):
                sc2 = a_scene()
                sc2["sims"][0]["motion"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)
        # (0.27) travel across the floor, both lists or neither, each frame's mm within 30 m
        moving = dict(m, x=[0, 150, 300], y=[0, 0, -40])
        sc["sims"][0]["motion"] = moving
        self.assertEqual(studio.check_scene(sc)["sims"][0]["motion"], moving)
        for bad in (dict(m, x=[0, 1, 2]), dict(m, x=[0, 1], y=[0, 1]), dict(moving, x=[0, 140000, 0]), dict(moving, y=[0, 0.5, 0])):
            with self.subTest(bad=str(bad)[-60:]):
                sc2 = a_scene()
                sc2["sims"][0]["motion"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)
        # (1.05) a movement copied in the Sims' style says so, so its join with the next is the game's fade
        styled = dict(m, style="game")
        sc["sims"][0]["motion"] = styled
        self.assertEqual(studio.check_scene(sc)["sims"][0]["motion"], styled)
        for bad in (dict(m, style="real"), dict(m, style=1), dict(m, style="")):
            with self.subTest(bad=str(bad)[-30:]):
                sc2 = a_scene()
                sc2["sims"][0]["motion"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)
        # (0.55) where the shots change: frames inside the movement, rising
        cut = dict(m, cuts=[1])
        sc["sims"][0]["motion"] = cut
        self.assertEqual(studio.check_scene(sc)["sims"][0]["motion"], cut)
        sc["sims"][0]["motion"] = dict(m, cuts=[])
        self.assertNotIn("cuts", studio.check_scene(sc)["sims"][0]["motion"])
        for bad in (dict(m, cuts=[0]), dict(m, cuts=[3]), dict(m, cuts=[2, 1]), dict(m, cuts=[1, 1]), dict(m, cuts=[True]), dict(m, cuts=[1.0]), dict(m, cuts=1), dict(m, cuts=[1] * 401)):
            with self.subTest(bad=str(bad)[-40:]):
                sc2 = a_scene()
                sc2["sims"][0]["motion"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)
        # (0.28) the face copied too: named face shapes, each frame's values within -1000..1000
        faced = dict(m, face={"names": ["zb_mouth", "l_brow"], "v": [0, 0, 500, -200, 1000, 0]})
        sc["sims"][0]["motion"] = faced
        self.assertEqual(studio.check_scene(sc)["sims"][0]["motion"], faced)
        for bad in (dict(m, face={"names": ["zb_mouth"], "v": [0, 0]}), dict(m, face={"names": ["a b"], "v": [0, 0, 0]}),
                    dict(m, face={"names": ["x"], "v": [0, 0, 3001]}), dict(m, face={"names": ["x", "x"], "v": [0] * 6}), dict(m, face=[1]),
                    dict(m, face={"names": ["c%d" % i for i in range(33)], "v": [0] * 99})):
            with self.subTest(bad=str(bad)[-60:]):
                sc2 = a_scene()
                sc2["sims"][0]["motion"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)
        # (0.71) "Move like a Sims 2 animation" copies a face as the game's own expressions: up to 32 shapes, values to 3
        game = dict(m, face={"names": ["c%d" % i for i in range(32)], "v": [3000, -3000] * 48})
        sc["sims"][0]["motion"] = game
        self.assertEqual(studio.check_scene(sc)["sims"][0]["motion"], game)
        # (0.34) movements one after another: up to 7 after the first, each checked as the first is, only with a first
        seq = a_scene()
        seq["sims"][0]["motion"] = m
        seq["sims"][0]["more"] = [dict(m, at=3), dict(m, at=6)]
        self.assertEqual(len(studio.check_scene(seq)["sims"][0]["more"]), 2)
        for bad_motion, bad_more in ((None, [m]), (m, [m] * 8), (m, [dict(m, q=[1])]), (m, {"a": 1})):
            with self.subTest(more=str(bad_more)[:30]):
                sc3 = a_scene()
                sc3["sims"][0]["motion"] = bad_motion
                sc3["sims"][0]["more"] = bad_more
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc3)
        many = a_scene()   # (too much copied movement in one scene)
        big = dict(m, bones=["b%d" % k for k in range(32)], lift=[0] * 450, turn=[0] * 450, q=[0, 0, 0, 10000] * 32 * 450)
        many["sims"] = [dict(many["sims"][0], guid="0000a%03x" % n, motion=big) for n in range(8)]
        with self.assertRaises(studio.Bad):
            studio.check_scene(many)

    def test_photo_sims(self):
        good = {"name": "  Dolma\x07 ", "sex": "f", "fit": {"uumodnosesmallbig": 0.4, "uumodjawnarrwide": -1}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black"}
        pid = self.sc.save_photo_sim(good)["id"]
        got = self.sc.photo_sim(pid)
        self.assertEqual((got["name"], got["fit"], got["tone"]), ("Dolma", {"uumodnosesmallbig": 0.4, "uumodjawnarrwide": -1.0}, 3))
        self.assertEqual(self.sc.save_photo_sim(dict(good, name="Dolma 2"), pid)["id"], pid)   # (changed in place)
        self.assertEqual([x["name"] for x in self.sc.photo_sims()["sims"]], ["Dolma 2"])
        for bad in (dict(good, sex="x"), dict(good, tone=5), dict(good, tone=2.0), dict(good, tone=True), dict(good, eye="alien"), dict(good, hair="pink"), dict(good, brow="none"),
                    dict(good, fit={"uumodnose": 2.1}), dict(good, fit={"../x": 0.1}), dict(good, fit={"nose": 0.1}), dict(good, extra=1), dict(good, fit=[1])):
            with self.subTest(bad=str(bad)[:60]):
                with self.assertRaises(studio.Bad):
                    self.sc.save_photo_sim(bad)
        for bad in ("../x", "0" * 15, 7):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    self.sc.save_photo_sim(good, bad)
        was = self.sc.delete_photo_sim(pid)["was"]
        self.assertEqual(self.sc.photo_sims()["sims"], [])
        with self.assertRaises(studio.Bad):
            self.sc.photo_sim(pid)
        self.sc.save_photo_sim(was, was["id"])   # (Undo puts them back, the same id)
        self.assertEqual(self.sc.photo_sim(pid)["name"], "Dolma 2")
        with open(os.path.join(self.sc.root, "photosims.json"), "w", encoding="utf-8") as f:   # (a damaged entry is left out, the rest listed)
            json.dump([{"id": pid, "sex": "q"}, dict(good, id="0123456789abcdef")], f)
        self.assertEqual([x["id"] for x in self.sc.photo_sims()["sims"]], ["0123456789abcdef"])
        sc = a_scene()
        sc["sims"][0]["photo"] = "0123456789abcdef"
        self.assertEqual(studio.check_scene(sc)["sims"][0]["photo"], "0123456789abcdef")
        sc["sims"][0]["photo"] = "../x"
        with self.assertRaises(studio.Bad):
            studio.check_scene(sc)

    def test_photos_not_kept_leave_the_disk(self):
        """(1580) Saved again without their photos, or without one of them, the picture files go too, unless something else names them."""
        good = {"name": "Dolma", "sex": "f", "fit": {}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black"}
        ids = [self.sc.save_picture(base64.b64encode(bytes((0xFF, 0xD8, 0xFF, n)) + bytes(40) + bytes((0xFF, 0xD9))).decode())["id"] for n in range(4)]
        there = lambda: [os.path.isfile(os.path.join(self.sc.root, "pictures", i + ".jpg")) for i in ids]
        other = lambda *ns: [{"photo": ids[n], "kind": "side", "yaw": 0.9} for n in ns]
        pid = self.sc.save_photo_sim(dict(good, photo=ids[0], photos=other(1, 2)))["id"]
        self.sc.save_photo_sim(dict(good, name="Other", photo=ids[2]))
        self.sc.save_photo_sim(dict(good, photo=ids[0], photos=other(2)), pid)
        self.assertEqual(there(), [True, False, True, True], "the removed angle's went, and nothing else")
        self.sc.save_photo_sim(dict(good, photo=""), pid)
        self.assertEqual(there(), [False, False, True, True], "theirs went; the other Sim's, and one that was never theirs, stay")
        # (1652) one just removed can be brought back by Undo, so a picture they shared stays when the other lets go of it
        self.sc.save_photo_sim(dict(good, photo=ids[2]), pid)
        gone = self.sc.delete_photo_sim(next(x["id"] for x in self.sc.photo_sims()["sims"] if x["name"] == "Other"))
        self.sc.save_photo_sim(dict(good, photo=""), pid)
        self.assertEqual([there()[2], gone["was"]["photo"]], [True, ids[2]])
        # (1703) hours later, or after a restart: still kept; a day later it goes with the next that lets go of it
        note = os.path.join(self.sc.root, "letgo.json")
        later = studio.Scenes(os.path.dirname(self.sc.root))
        for hours, kept in ((20, True), (25, False)):
            with open(note, "w", encoding="utf-8") as f:
                json.dump({ids[2]: time.time() - hours * 3600}, f)
            later.save_photo_sim(dict(good, photo=ids[2]), pid)
            later.save_photo_sim(dict(good, photo=""), pid)
            self.assertEqual(there()[2], kept, hours)
        self.assertFalse(os.path.isfile(note), "nothing left to keep")
        # (1764) removed, put back by Undo, then saved without the photo: it goes, but not while another one removed has it too
        for shared in (False, True):
            ids[0] = self.sc.save_picture(base64.b64encode(bytes((0xFF, 0xD8, 0xFF, 9)) + bytes(40) + bytes((0xFF, 0xD9))).decode())["id"]
            two = [self.sc.save_photo_sim(dict(good, photo=ids[0]))["id"] for _ in range(1 + shared)]
            was = [self.sc.delete_photo_sim(p)["was"] for p in two]
            later = studio.Scenes(os.path.dirname(self.sc.root))
            later.save_photo_sim(was[0], two[0])
            later.save_photo_sim(dict(good, photo=""), two[0])
            self.assertEqual(there()[0], shared)
        # (1763) the clock put back since: still kept, and for a day from now; (1762) the tidying forgets a day-old one itself
        with open(note, "w", encoding="utf-8") as f:
            json.dump({two[1]: [time.time() + 9e6, ids[0]]}, f)
        folder = os.path.join(self.sc.root, "pictures")
        self.assertIn(ids[0], later._pictures_named(folder))
        with open(note, encoding="utf-8") as f:
            self.assertLessEqual(json.load(f)[two[1]][0], time.time())
        with open(note, "w", encoding="utf-8") as f:
            json.dump({two[1]: [time.time() - 25 * 3600, ids[0]]}, f)
        self.assertNotIn(ids[0], later._pictures_named(folder))
        # (1811) damaged: what it names is still kept that day, the tidying goes on, and it's let go of after
        with open(note, "wb") as f:
            f.write(b'\xff\xfe{"' + ids[0].encode() + b'": \x80')
        self.assertIn(ids[0], later._pictures_named(folder))
        os.utime(note, (time.time() - 25 * 3600,) * 2)
        self.assertNotIn(ids[0], later._pictures_named(folder))
        self.assertFalse(os.path.isfile(note))
        # (1657) a file is read again only once it's changed, and one that's gone names nothing
        scene = os.path.join(self.sc.root, "s1657.json")
        with open(scene, "w", encoding="utf-8") as f:
            json.dump({"backdrop": ids[0]}, f)
        self.assertIn(ids[0], later._pictures_named(folder))
        with mock.patch("builtins.open", side_effect=AssertionError("read again")):
            self.assertIn(ids[0], later._pictures_named(folder))
        with open(scene, "w", encoding="utf-8") as f:
            json.dump({"backdrop": "none"}, f)
        self.assertNotIn(ids[0], later._pictures_named(folder))
        os.remove(scene)
        later._pictures_named(folder)
        self.assertNotIn(scene, later._named)

    def test_photo_sims_move_to_the_games_face_model(self):
        """(0.64) photo Sims saved before 0.64 are re-fitted onto the game's face model once, the file kept first; one
        that can't be matched within 0.5 mm stays as it was (still drawn the old way) and isn't tried again."""
        base = {"sex": "f", "tone": 2, "eye": "dkbrown", "brow": "combed", "hair": "brown"}
        os.makedirs(self.sc.root, exist_ok=True)
        with open(os.path.join(self.sc.root, "photosims.json"), "w", encoding="utf-8") as f:
            json.dump([dict(base, id="0" * 16, name="Near", fit={"uumodnosesmallbig": 0.5}),
                       dict(base, id="1" * 16, name="Far", fit={"uumodearsbigsmall": 1.0}),
                       dict(base, id="2" * 16, name="New", fit={"uumodnosesmallbig": 0.2}, v=2)], f)
        calls = []
        def fake(planner, spec):
            calls.append(spec["name"])
            return ({"uumodnosesmallbig": -0.5}, 0.2) if spec["name"] == "Near" else ({"uumodearsbigsmall": -1.5}, 9.0)
        class Planner:
            def __init__(self, state="ready"): self.state = state
            def status(self): return self.state
            def game_faces(self): return object()
        was = studio.migrate_photo_fit
        studio.migrate_photo_fit = fake
        try:
            self.assertEqual(self.sc.migrate_photo_sims(Planner("building")), 0, "(0.72c) not before the game's files are read")
            self.assertFalse(os.path.exists(os.path.join(self.sc.root, "photosims-before-0.64.json")), "and no copy made")
            def broken(planner, spec):
                raise RuntimeError("the rig couldn't be read")
            studio.migrate_photo_fit = broken
            self.assertEqual(self.sc.migrate_photo_sims(Planner()), 0)
            self.assertFalse(any(x.get("tried") for x in self.sc.photo_sims()["sims"]), "(0.72c) the game's files failing marks nobody")
            self.assertFalse(os.path.exists(os.path.join(self.sc.root, "photosims-before-0.64.json")), "nothing changed, no copy")
            studio.migrate_photo_fit = fake
            self.assertEqual(self.sc.migrate_photo_sims(Planner()), 1)
            self.assertEqual(self.sc.migrate_photo_sims(Planner()), 0, "nothing tried twice")
        finally:
            studio.migrate_photo_fit = was
        self.assertEqual(calls, ["Near", "Far"])
        got = {x["name"]: x for x in self.sc.photo_sims()["sims"]}
        self.assertEqual((got["Near"]["v"], got["Near"]["fit"]), (2, {"uumodnosesmallbig": -0.5}))
        self.assertEqual((got["Far"]["v"], got["Far"]["fit"]), (1, {"uumodearsbigsmall": 1.0}))
        self.assertEqual(got["New"]["v"], 2)
        with open(os.path.join(self.sc.root, "photosims-before-0.64.json"), encoding="utf-8") as f:
            self.assertEqual([x["name"] for x in json.load(f)], ["Near", "Far", "New"])
        self.sc.save_photo_sim(dict(base, name="Other", fit={}))   # (saving another keeps the mark: Far isn't tried again)
        self.assertEqual({x["name"]: x.get("tried") for x in self.sc.photo_sims()["sims"]}["Far"], 2)
        self.sc.save_photo_sim(dict(base, name="Far", fit={"uumodearsbigsmall": 1.0}), "1" * 16)   # (0.72c: nor when the page saves it again without the mark)
        self.assertEqual({x["name"]: x.get("tried") for x in self.sc.photo_sims()["sims"]}["Far"], 2)
        with open(os.path.join(self.sc.root, "photosims.json"), encoding="utf-8") as f:
            got = json.load(f)
        got.append(dict(base, id="3" * 16, name="Later", fit={"uumodnosesmallbig": 0.1}))
        got.append({"id": "4" * 16, "sex": "q"})   # (a damaged entry: left as it is, the others still moved)
        with open(os.path.join(self.sc.root, "photosims.json"), "w", encoding="utf-8") as f:
            json.dump(got, f)
        studio.migrate_photo_fit = fake
        try:
            self.assertEqual(self.sc.migrate_photo_sims(Planner()), 0)
        finally:
            studio.migrate_photo_fit = was
        self.assertTrue(os.path.exists(os.path.join(self.sc.root, "photosims-before-0.64-2.json")), "a new copy, the first kept")
        self.assertEqual({x["name"]: x.get("tried") for x in self.sc.photo_sims()["sims"]}["Later"], 2)

    def test_photo_sims_kept_when_an_extra_no_longer_passes(self):
        """(0.72c) a photo Sim whose make-up the game's tables no longer know is listed without it, and saving or
        removing another photo Sim keeps every entry of the file, even one that can't be listed at all."""
        base = {"sex": "f", "tone": 2, "eye": "dkbrown", "brow": "combed", "hair": "brown", "fit": {}, "v": 2}
        os.makedirs(self.sc.root, exist_ok=True)
        with open(os.path.join(self.sc.root, "photosims.json"), "w", encoding="utf-8") as f:
            json.dump([dict(base, id="0" * 16, name="Painted", makeup={"lipstick": "no-such-item"}),
                       {"id": "1" * 16, "sex": "q", "name": "Damaged"}], f)
        got = self.sc.photo_sims()["sims"]
        self.assertEqual([(x["name"], "makeup" in x) for x in got], [("Painted", False)])
        pid = self.sc.save_photo_sim(dict(base, name="Other"))["id"]
        self.sc.delete_photo_sim(pid)
        with open(os.path.join(self.sc.root, "photosims.json"), encoding="utf-8") as f:
            kept = json.load(f)
        self.assertEqual([x["name"] for x in kept], ["Painted", "Damaged"])
        self.assertEqual(kept[0]["makeup"], {"lipstick": "no-such-item"}, "left in the file as it was")

    def test_photo_sim_makeup(self):
        """(0.70, B7) a photo Sim's make-up is kept, one of the game's items per kind, painted in the game's layer order
        (blush, eyeshadow and eyeliner under facial hair, lipstick over it), children to elders only."""
        good = {"name": "Mae", "sex": "f", "fit": {}, "tone": 2, "eye": "dkbrown", "brow": "combed", "hair": "brown",
                "makeup": {"lipstick": "uuface-lip-classicred", "blush": "uuface-makeup", "eyeliner": "uuface-eyeliner"}}
        got = self.sc.photo_sim(self.sc.save_photo_sim(good)["id"])
        self.assertEqual(got["makeup"], good["makeup"])
        self.assertEqual(studio._photo_names(got, 3), ["afface-s2", "uuface-eye-dkbrown", "uuface-makeup", "uuface-eyeliner", "uuface-lip-classicred", "uuface-browcombed-brown"])
        man = dict(got, sex="m", beard="uuface-stubble2")
        self.assertEqual(studio._photo_names(man, 3)[2:6], ["uuface-makeup", "uuface-eyeliner", "uuface-stubble2-brown", "uuface-lip-classicred"])
        for age in (0, 5):   # (toddlers and babies: none)
            self.assertFalse(any("lip" in n or "makeup" in n for n in studio._photo_names(got, age)), age)
        self.assertIn("uuface-lip-classicred", studio._photo_names(got, 1))   # (children: the game offers it)
        self.assertNotIn("makeup", self.sc.photo_sim(self.sc.save_photo_sim(dict(good, makeup={}))["id"]))
        for bad in ({"lipstick": "uuface-makeup"}, {"lipstick": "../x"}, {"mascara": "uuface-eyeliner"}, ["uuface-lip-black"], "uuface-lip-black"):
            with self.assertRaises(studio.Bad, msg=bad):
                self.sc.save_photo_sim(dict(good, makeup=bad))
        kinds = studio.photo_makeup()
        self.assertEqual({k: len(v) for k, v in kinds.items()}, {"blush": 5, "eyeshadow": 20, "eyeliner": 2, "lipstick": 26})

    def test_photo_sim_glasses_and_jewellery(self):
        """(0.70c, B8) a photo Sim's glasses and jewellery are kept, one of the table's looks per menu; the table names the
        game's own items for each life stage and sex (both earrings of a pair), each with its mesh and materials."""
        good = {"name": "Ida", "sex": "f", "fit": {}, "tone": 2, "eye": "dkbrown", "brow": "combed", "hair": "brown",
                "acc": {"glasses": "eyeglassesthinrims", "earrings": "earringhoopsmall_gold"}}
        got = self.sc.photo_sim(self.sc.save_photo_sim(good)["id"])
        self.assertEqual(got["acc"], good["acc"])
        self.assertNotIn("acc", self.sc.photo_sim(self.sc.save_photo_sim(dict(good, acc={}))["id"]))
        fam = "f0214530-46fe-5d3b-a81e-23991fbf68d7"   # (P3: glasses in a colour made in Make for the game, beside the game's look)
        self.assertEqual(self.sc.photo_sim(self.sc.save_photo_sim(dict(good, macc={"glasses": fam}))["id"])["macc"], {"glasses": fam})
        self.assertNotIn("macc", self.sc.photo_sim(self.sc.save_photo_sim(dict(good, acc={}, macc={"glasses": fam}))["id"]), "never without the look")
        for bad in ({"glasses": "nope"}, {"hat": fam}, {"glasses": 3}, {"glasses": fam.upper()}, [fam], fam):
            with self.assertRaises(studio.Bad, msg=bad):
                self.sc.save_photo_sim(dict(good, macc=bad))
        self.assertIs(self.sc.photo_sim(self.sc.save_photo_sim(dict(good, sims=True))["id"])["sims"], True)   # (0.71: the Sims-style face)
        self.assertNotIn("sims", self.sc.photo_sim(self.sc.save_photo_sim(dict(good, sims="yes"))["id"]))
        self.assertEqual(self.sc.photo_sim(self.sc.save_photo_sim(dict(good, body="fat"))["id"])["body"], "fat")   # (0.72, B6: the body shape)
        self.assertNotIn("body", self.sc.photo_sim(self.sc.save_photo_sim(dict(good, body="huge"))["id"]))
        self.assertEqual(studio.PHOTO_BODIES, {"fit": 0x10, "fat": 0x1})
        for bad in ({"glasses": "nope"}, {"hat": "eyeglassesthinrims"}, {"glasses": 3}, ["eyeglassesthinrims"], "eyeglassesthinrims"):
            with self.assertRaises(studio.Bad, msg=bad):
                self.sc.save_photo_sim(dict(good, acc=bad))
        t = studio.photo_accessories()
        self.assertEqual(set(t["looks"]), {"glasses", "earrings", "nose", "necklace", "beard"})
        self.assertTrue(all(t["looks"][m] for m in t["looks"]))
        for menu, looks in t["looks"].items():
            for key, look in looks.items():
                self.assertTrue(look["name"] and look["at"], key)
                for at, names in look["at"].items():
                    self.assertRegex(at, r"^[1-4][fm]$")
                    self.assertEqual(len(names), 2 if menu == "earrings" else 1, (key, at))
                    for n in names:
                        item = t["items"][n]
                        self.assertTrue(item["mesh"] and item["mats"], n)
                        self.assertTrue(all((len(m) == 4 or m[4:] == [127] and m[0]) and m[1] in (0, 1) and 0 < m[2] <= 1 for m in item["mats"].values()), n)
        self.assertEqual(sorted(t["looks"]["glasses"]["eyeglassesthinrims"]["at"]), ["1f", "1m", "2f", "2m", "3f", "3m", "4f", "4m"])

    def test_accessory_binding(self):
        """(0.70c, B8) glasses follow the face as the game binds them (STUDIO_DATA section 23): a held point on a face
        corner goes where it goes, another moves as its 3 nearest corners do, the rest as their up to 5 nearest held
        points; no anchors hold every point; no mask leaves the piece as it is."""
        rest = [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [5.0, 5.0, 5.0]]
        now = [[0.0, 0.0, 0.1], [1.0, 0.0, 0.1], [0.0, 1.0, 0.4], [5.0, 5.0, 5.0]]
        pts = [[1.0, 0.0, 0.0], [0.3, 0.3, 0.0], [9.0, 9.0, 9.0]]
        got = studio.acc_bind(pts, [[1.0, 0.0, 0.0], [0.30005, 0.3, 0.0]], rest, now)
        self.assertEqual(got[0], [1.0, 0.0, 0.1])   # (on a corner: snaps to it)
        self.assertAlmostEqual(got[1][2], 0.2)   # (held, off the corners: the 3 nearest corners' mean, 0.1, 0.1, 0.4)
        self.assertAlmostEqual(got[2][2], 9.0 + (0.1 + 0.2) / 2)   # (not held: its nearest held points' mean)
        self.assertEqual(studio.acc_bind(pts, None, rest, now), pts)
        every = studio.acc_bind(pts, [], rest, now)
        self.assertAlmostEqual(every[2][2], 9.0 + (0.0 + 0.1 + 0.4) / 3)   # (every point held: the far one moves as corners 3, 1 and 2 do)

    def test_makeup_table_suggestion_figures(self):
        """(0.70, B7, B9) the make-up table's suggestion figures: every lipstick has its drawn change at all four skin tones,
        the bare-lips line comes from real photos, and every facial hair choice has 12 figures per tone and hair colour;
        the tool's line fit and bare reference are the plain maths."""
        import importlib.util
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        spec = importlib.util.spec_from_file_location("make_makeup_table", os.path.join(root, "tools", "make_makeup_table.py"))
        mt = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mt)
        with open(os.path.join(root, "studio", "web", "makeup.json"), encoding="utf-8") as f:
            t = json.load(f)
        lips = t["kinds"]["lipstick"]
        self.assertTrue(all(set(i["seen"]) == {"1", "2", "3", "4"} and all(len(v) == 3 for v in i["seen"].values()) for i in lips["items"]))
        self.assertEqual((len(lips["bare"]["line"]), lips["bare"]["photos"]), (3, 37))
        self.assertTrue(all(sd > 0 for _, _, sd in lips["bare"]["line"]))
        bd = t["beards"]
        self.assertEqual(set(bd["seen"]), set(studio.PHOTO_BEARDS) - {""})
        self.assertTrue(all(len(tab) == 20 and all(len(v) == 12 for v in tab.values()) for tab in bd["seen"].values()))
        self.assertEqual(len(bd["bare"]), 12)
        rows = [{"skin": [x, 0, 0], "lips": [2 + 0.5 * x, -x, 3]} for x in (40, 50, 60, 70)]
        line = mt.fit_line(rows)
        self.assertEqual([round(v, 6) for v in line[0]], [2, 0.5, 0])
        self.assertEqual([round(v, 6) for v in line[1][:2]], [0, -1])
        self.assertEqual([round(v, 6) for v in line[2][:2]], [3, 0])
        area = lambda v: {"upper": [v] * 4, "chin": [v] * 4, "jaw": [v] * 4}
        seen = {"items": [{"tone": 1, "hair": "brown", "beard": "", "seen": area(1)}, {"tone": 1, "hair": "brown", "beard": "uuface-beard", "seen": area(-9)}]}
        real = {"items": {"x": area(2), "y": area(4), "z": area(9), "w": None}}
        got = mt.add_beards({}, seen, real, {"x": "none", "y": "none", "z": "beard", "w": "none"})["beards"]
        self.assertEqual((got["bare"], got["photos"], got["seen"]), ([3.0] * 12, 2, {"uuface-beard": {"1|brown": [-10.0] * 12}}))

    def test_photo_sim_facial_hair_and_templates(self):
        """(0.63) a painted beard is kept, drawn on men as adults and elders only (grey on elders), and only the game's face-layer
        beards are accepted; face templates may join the fit, each within 0..1, sliders within -1.5..1.5."""
        good = {"name": "Arto", "sex": "m", "fit": {"Heart": 0.7, "uumodnosesmallbig": 1.4}, "tone": 2, "eye": "dkbrown", "brow": "combed", "hair": "brown", "beard": "uuface-stubble2"}
        got = self.sc.photo_sim(self.sc.save_photo_sim(good)["id"])
        self.assertEqual((got["beard"], got["fit"]), ("uuface-stubble2", {"Heart": 0.7, "uumodnosesmallbig": 1.4}))
        self.assertEqual(studio._photo_names(got, 3)[2], "uuface-stubble2-brown")
        self.assertEqual(studio._photo_names(got, 4)[2], "uuface-stubble2-grey")
        for age in (0, 1, 2, 5):
            self.assertFalse(any("stubble" in n for n in studio._photo_names(got, age)), age)
        self.assertFalse(any("stubble" in n for n in studio._photo_names(dict(got, sex="f"), 3)))   # (men only)
        old = dict(good); del old["beard"]
        self.assertEqual(self.sc.photo_sim(self.sc.save_photo_sim(old)["id"])["beard"], "")   # (saved before 0.63: none)
        for bad in ("umfacebeardwispy", "uuface-stubble9", "../x", 3):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    self.sc.save_photo_sim(dict(good, beard=bad))
        for fit in ({"Alien": 0.5}, {"Heart": 1.2}, {"Heart": -0.1}, {"uumodnosesmallbig": 2.1}):   # (not the alien template; nothing out of range)
            with self.subTest(fit=fit):
                with self.assertRaises(studio.Bad):
                    self.sc.save_photo_sim(dict(good, fit=fit))

    def test_a_release_has_every_studio_model_file(self):
        """(0.48) every MediaPipe file the Studio serves is in the download (one was missed once)."""
        sys.path.insert(0, os.path.join(server.HERE, "tools"))
        self.addCleanup(sys.path.remove, os.path.join(server.HERE, "tools"))
        import build_portable
        files = build_portable.studio_files()
        for name in studio.MP_FILES:
            with self.subTest(name=name):
                folder = os.path.basename(studio.MP_HOME.get(name, studio.MP))
                self.assertIn("studio/vendor/%s/%s" % (folder, name), files)

    def test_a_photo_sims_hairstyle(self):
        """(0.48) a photo Sim keeps a hairstyle by its key (older ones have none); hairstyles' outlines are cells a
        mesh covers front on, asked for with a checked box and range."""
        good = {"name": "Dolma", "sex": "f", "fit": {}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black"}
        self.assertEqual(self.sc.photo_sim(self.sc.save_photo_sim(good)["id"])["style"], "")
        got = self.sc.photo_sim(self.sc.save_photo_sim(dict(good, style="2c17b74a:0d1af19e", sname="afhairlong_black"))["id"])
        self.assertEqual((got["style"], got["sname"]), ("2c17b74a:0d1af19e", "afhairlong_black"))
        for bad in (dict(good, style="../x"), dict(good, style="2c17b74a"), dict(good, sname=7)):
            with self.subTest(bad=str(bad)[-40:]):
                with self.assertRaises(studio.Bad):
                    self.sc.save_photo_sim(bad)
        # one triangle over the grid's top-left quarter (x across, z up: the top row is the highest z)
        bits = studio.hair_outline([(0, 0, 1), (0.5, 0, 1), (0, 0, 0.5)], [(0, 1, 2)], (0, 1, 0, 1), grid=8)
        cells = [(i // 8, i % 8) for i in range(64) if bits[i >> 3] >> (i & 7) & 1]
        self.assertIn((0, 0), cells)
        self.assertTrue(all(r < 4 and c < 4 for r, c in cells), cells)
        self.assertEqual(len(studio.hair_outline([], [], (0, 1, 0, 1))), studio.HAIR_GRID ** 2 // 8)
        self.assertEqual(studio.hair_outline([(0, 0, 0)] * 3, [(0, 1, 2)], (1, 1, 0, 1), grid=8), bytes(8))   # (an empty box)
        # 0.67, D1: hair behind the head (smaller y, the head's forward axis) is hidden; hair in front of it, or where
        # the head doesn't reach, still counts
        square = lambda y: ([(0, y, 0), (1, y, 0), (1, y, 1), (0, y, 1)], [(0, 1, 2), (0, 2, 3)])
        hv, ht = square(-0.1)   # (hair behind)
        face = ([(0, 0, 0), (0.5, 0, 0), (0.5, 0, 1), (0, 0, 1)], [(0, 1, 2), (0, 2, 3)])   # (the head over the left half)
        cells = lambda b: sum(bin(c).count("1") for c in b)
        self.assertEqual(cells(studio.hair_outline(hv, ht, (0, 1, 0, 1), grid=8)), 64)
        self.assertEqual(cells(studio.hair_outline(hv, ht, (0, 1, 0, 1), grid=8, head=[face])), 32, "only the half the head doesn't cover")
        fv, ft = square(0.05)   # (hair in front of the head)
        self.assertEqual(cells(studio.hair_outline(fv, ft, (0, 1, 0, 1), grid=8, head=[face])), 64)

    def test_colour_exam_scores(self):
        """(0.69, B10) tools/studio_colours.py scores the colour exam and the labelled portraits."""
        import contextlib, importlib.util
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        spec = importlib.util.spec_from_file_location("studio_colours", os.path.join(root, "tools", "studio_colours.py"))
        sc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sc)
        item = lambda t, h, pt, ph: {"spec": {"tone": t, "hair": h, "eye": "green"}, "pick": {"tone": pt, "hair": ph, "eye": "green"}}
        with open(os.path.join(self.tmp, "ex.json"), "w", encoding="utf-8") as fh:
            json.dump({"items": [item(1, "red", 1, "red"), item(2, "red", 1, "brown"), {"spec": {}, "pick": None}]}, fh)
        with open(os.path.join(self.tmp, "real.json"), "w", encoding="utf-8") as fh:
            json.dump({"items": {"a1": {"pick": {"tone": 2, "hair": "black", "eye": "grey"}}, "a2": {"pick": {"tone": 1, "hair": "red", "eye": "grey"}}}}, fh)
        with open(os.path.join(self.tmp, "labels.json"), "w", encoding="utf-8") as fh:
            json.dump({"a1": {"tone": [2, 3], "hair": ["brown"]}, "a2": {"tone": [1]}}, fh)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            sc.exam(self.tmp, ["ex"])
            sc.real(self.tmp, os.path.join(self.tmp, "labels.json"), ["real"])
        text = out.getvalue()
        self.assertIn("ex: 2 read", text)
        self.assertRegex(text, r"tone\s+0\.50\s+1: 1/1\s+2: 0/1")
        self.assertRegex(text, r"hair\s+0\.50\s+red: 1/2")
        self.assertRegex(text, r"real:\n\s+tone\s+2/2\n\s+hair\s+0/1\n\s+eye\s+0/0")

    def test_a_photo_sims_children(self):
        """(0.68, E1) a photo Sim as a parent: a parent record with no stored faces (the game's formula makes them,
        GameFaces) and genes from their colours, as Create-a-Sim gives a new Sim, with their dominant face parts drawn
        once by the game's dice and table from their id; a scene keeps a child with a photo Sim parent."""
        from ts2gen import reference as R
        from ts2gen.genetics import GAME_CATALOG
        good = {"name": "Dolma", "sex": "f", "v": studio.PHOTO_SPEC, "fit": {"uumodnosesmallbig": 0.4}, "tone": 3, "eye": "green", "brow": "combed", "hair": "red"}
        P = studio.photo_parent(good)
        self.assertEqual((P["sex"], P["shapes"], P["fit"], P["game"]), ("f", None, None, {"uumodnosesmallbig": 0.4}))
        self.assertEqual(sorted(P["faces"]), [0, 1, 2, 3, 4, 5])
        self.assertNotEqual(studio.photo_parent(good, 4)["tex"], P["tex"], "an elder wears their elder skin")
        self.assertEqual(studio.photo_parent(dict(good, v=None))["fit"], {"uumodnosesmallbig": 0.4}, "an older photo Sim keeps the tracker's units")
        g = studio.photo_genes(good, "00c0ffee12345678")
        name = lambda kind, gid: next(it["name"] for it in GAME_CATALOG[kind] if it["id"] == gid)
        self.assertEqual({k: [name(kind, x) for x in g["raw"][k]] for k, kind in (("1", "hair"), ("2", "skin"), ("3", "eye"), ("6", "skin"))},
                         {"1": ["Red", "Red"], "2": ["Medium-Dark"] * 2, "3": ["Green", "Green"], "6": ["Medium-Dark"] * 2})
        parts = g["raw"]["5"][0]
        self.assertTrue(set(filter(None, parts.split(","))) <= set(R.REGION_TABLE_8), parts)
        self.assertEqual(g["raw"]["5"][1], "")
        self.assertEqual(studio.photo_genes(good, "00c0ffee12345678"), g, "the same every time")
        self.assertGreater(len({studio.photo_genes(good, "%08x00000000" % i)["raw"]["5"][0] for i in range(40)}), 5, "each photo Sim their own")
        self.assertEqual(g["no_genes"], 0)
        # face3d takes a parent record in place of a character file
        import face3d
        self.assertIs(face3d.Planner._load_parent(None, P, {}, None), P)
        # a scene keeps a child with a photo Sim parent; other ids are refused
        kid = {"a": "p00c0ffee12345678", "b": "0000a002", "seed": 5, "k": "k1", "carrier": "p00c0ffee12345678"}
        self.assertEqual(studio._kid(kid)["a"], "p00c0ffee12345678")
        for bad in ("p00c0ffee1234567", "p00C0FFEE12345678", "00c0ffee12345678"):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    studio._kid(dict(kid, a=bad))

    def test_a_photo_sims_hair_made_to_the_photo(self):
        """(0.67, D3) a photo Sim's hairstyle can be made to their photo: a short list (Make for
        the game's Hairstyles since 8.89; one left in a photo Sim from before is passed over); hair outside the head's outline moves in or out from the head, everything inside stays, and the fit
        grows a style towards bigger hair in the photo."""
        good = {"name": "Dolma", "sex": "f", "fit": {}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black", "style": "2c17b74a:0d1af19e"}
        n = 1 + 2 * studio.HAIR_SHAPE_K
        shape = [0.1] + [0.0] * (n - 1)
        old = self.sc.photo_sim(self.sc.save_photo_sim(dict(good, hshape=shape, xs="AAAA"))["id"])
        self.assertEqual((old["style"], "hshape" in old, "xs" in old), (good["style"], False, False))
        # a square head 0.2 across (x across, z up), its outline's centre a little above the middle
        sq = lambda r, y: ([(-r, y, -r), (r, y, -r), (r, y, r), (-r, y, r)], [(0, 1, 2), (0, 2, 3)])
        head = [sq(0.1, 0.0)]
        cx, cz, R = studio.head_profile(head)
        self.assertAlmostEqual(cx, 0.0)
        self.assertAlmostEqual(cz, 0.02)
        self.assertAlmostEqual(R[len(R) // 2], 0.1, places=2, msg="to the right edge")
        self.assertIsNone(studio.hair_reshape([0.0] * n, (cx, cz, R)))
        move = studio.hair_reshape([math.log(1.2)] + [0.0] * (n - 1), (cx, cz, R))
        inside, outside = move([(0.05, 0.3, 0.02), (0.3, 0.5, 0.02)])
        self.assertEqual(inside, (0.05, 0.3, 0.02), "inside the head's outline: left alone")
        self.assertAlmostEqual(outside[0], 0.1 + 1.2 * 0.2, places=2)
        self.assertEqual(outside[1:], (0.5, 0.02), "depth and height kept")
        far = studio.hair_reshape([3.0] + [0.0] * (n - 1), (cx, cz, R))([(0.3, 0, 0.02)])[0]
        self.assertAlmostEqual(far[0], 0.1 + studio.HAIR_SHAPE_RANGE[1] * 0.2, places=2, msg="held to the range")

        class Mesh:
            def __init__(self, vt):
                self.v, self.t = vt

        class Install:
            idx = {"gzps": {"h:1": ("hair",), "h:2": ("big",)}}

            def ready(self, _d):
                pass

        class Planner:
            install = Install()

            def rig(self):
                return {"heads": {(3, "f"): Mesh(head[0])}}, None

            def _hair_materials(self, key):
                return ("small_tslocator_gmdc" if key == "h:1" else "big_tslocator_gmdc", "", {})

            def _mesh(self, name):
                return {"small": Mesh(sq(0.15, -0.05)), "big": Mesh(sq(0.2, -0.05))}.get(name)

        box = (-0.3, 0.3, -0.28, 0.32)
        photo = studio.hair_outline(*sq(0.2, -0.05), box, head=head)
        everywhere = bytes([255]) * (studio.HAIR_GRID ** 2 // 8)
        got = studio.hair_shape_fit(Planner(), 3, "f", "h:1", box, photo, everywhere, truth="h:2")
        self.assertGreater(got["after"], got["before"])
        self.assertGreater(got["shape"][0], 0, "grown")
        self.assertGreater(got["truth"][1], got["truth"][0])
        same = studio.hair_shape_fit(Planner(), 3, "f", "h:2", box, photo, everywhere)
        self.assertEqual(same["shape"], [], "already as big as the photo's: no change")
        with self.assertRaises(studio.Bad):
            studio.hair_shape_fit(Planner(), 3, "f", "h:9", box, photo, everywhere)

    def test_a_photo_sims_kept_photo(self):
        """(0.49) a photo Sim can keep their photo (a picture by its id); Clear and tidying leave it while they name it."""
        jpeg = base64.b64encode(bytes((0xFF, 0xD8, 0xFF, 0xE0)) + b"z" * 100 + bytes((0xFF, 0xD9))).decode()
        pic = self.sc.save_picture(jpeg)["id"]
        good = {"name": "Dolma", "sex": "f", "fit": {}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black"}
        self.assertEqual(self.sc.photo_sim(self.sc.save_photo_sim(good)["id"])["photo"], "")   # (older ones, and not kept: none)
        pid = self.sc.save_photo_sim(dict(good, photo=pic))["id"]
        self.assertEqual(self.sc.photo_sim(pid)["photo"], pic)
        path = os.path.join(self.sc.root, "pictures", pic + ".jpg")
        os.utime(path, (1, 1))
        self.sc.clear("pictures")
        self.assertTrue(os.path.isfile(path), "a photo Sim's kept photo was cleared")
        for bad in ("../x", "0123", 7):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    self.sc.save_photo_sim(dict(good, photo=bad))

    def test_clothes_labels_spell_grey_the_uk_way(self):
        self.assertIn("grey", studio._split_words("bathrobedarkgray"))   # (the game's names say gray)
        self.assertNotIn("gray", studio._split_words("bathrobedarkgray"))
        self.assertEqual(studio._clothes_label("afbodypajamasclassic_aquasatin"), "Pyjamas classic, aqua satin")

    def test_clothes_labels_leave_out_the_pack_a_part_came_with(self):
        for name, said in (("ambodysportyep8_navy", "Sporty, navy"), ("afbodysporty_ep8_greygreen", "Sporty, grey green"),
                           ("tftophalterep8_yellow", "Halter, yellow"), ("yfbottomhipsweats_greenep1", "Hip sweats, green"),
                           ("aftopvnecklongsleeve_orange", "Vneck long sleeve, orange"),
                           ("afbodydresssummer_pinkflowers", "Dress summer, pink flowers"), ("afbodytrenchcoat_body_darkgrey", "Trench coat, dark grey"),   # (962)
                           ("cfbodydressspring_sixtiesgreen", "Dress spring, sixties green")):
            with self.subTest(name=name):
                self.assertEqual(studio._clothes_label(name), said)

    def test_a_photo_sims_clothes(self):
        """(0.50) a photo Sim keeps their everyday clothes by key; an outfit's look comes from its own points, each with
        its strongest bone (the arm bones as face3d's own), cloth where the texture isn't see-through over skin."""
        import face3d
        good = {"name": "Dolma", "sex": "f", "fit": {}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black"}
        got = self.sc.photo_sim(self.sc.save_photo_sim(dict(good, outfit="2c17b74a:acbbfbbb", oname="afbodypajamas"))["id"])
        self.assertEqual((got["outfit"], got["oname"]), ("2c17b74a:acbbfbbb", "afbodypajamas"))
        with self.assertRaises(studio.Bad):
            self.sc.save_photo_sim(dict(good, outfit="pyjamas"))
        arms = set().union(*(face3d.ARM_BONES[s][0] | face3d.ARM_BONES[s][1] for s in "lr"))
        self.assertTrue((studio.LOOK_PARTS["up"] | studio.LOOK_PARTS["fore"]) <= arms)
        parts = list(studio.LOOK_PARTS.values())
        self.assertEqual(sum(len(p) for p in parts), len(set().union(*parts)))   # (no bone in two parts)

        def b64f(xs):
            return base64.b64encode(struct.pack("<%df" % len(xs), *xs)).decode()

        class Tex:
            def _load(self, name, want):   # (2 x 1: left half cloth (red), right half see-through)
                return (2, 1, bytes((200, 0, 0, 255, 0, 0, 0, 0)))

        class Game:
            tex = Tex()
            install = type("I", (), {"idx": {"outfits": {"k": ["afbodytest"]}}})()

            def _body_mesh(self, v, key, cut, turns, head):
                assert getattr(turns, "skin", False) and not turns
                mesh = {"n": 3, "uv": b64f([0.1, 0.5, 0.9, 0.5, 0.1, 0.5]),
                        "rig": {"idx": base64.b64encode(bytes((3, 0, 0, 0, 10, 0, 0, 0, 12, 0, 0, 0))).decode()}}
                return [(mesh, "cloth", True)]
        look = studio.outfit_look(Game(), "k", None)
        self.assertEqual(look["top"], [200, 0, 0])
        self.assertEqual(look["cover"], [0.0, 1.0, -1, -1])   # (upper arm see-through, forearm cloth, no legs)
        self.assertIsNone(look["low"])
        self.assertIsNone(studio.outfit_look(Game(), "missing", None))

    def test_photo_fit_finds_the_sliders(self):
        # a made-up face model: three sliders' point moves and a template; the fit gets back the amounts that made a
        # face's moves, each held within -1..1; sliders that aren't fitted (fat) are left out. 0.64: the game's model,
        # where a slider's move is scaled by its adult scale on that side (the nose's plus side here at 0.5)
        import random
        rnd = random.Random(5)
        V = 40
        sliders = ["uumodjawnarrwide", "uumodnosesmallbig", "uumodfat"]
        cols = {n: [rnd.uniform(-0.01, 0.01) for _ in range(3 * V)] for n in sliders + ["Cara"]}
        scales = {"uumodnosesmallbig": (0.5, 1.0)}
        class GF:
            names_sliders = sliders
            def columns(self, age, sex):
                return ["Cara"], [cols["Cara"]], [cols[n] for n in sliders]
            def scale(self, n, age, v):
                pos, neg = scales.get(n, (1.0, 1.0))
                return pos if v >= 0 else neg
        class Planner:
            def game_faces(self):
                return GF()
        def moves(w):
            return [[sum(w.get(n, 0) * GF().scale(n, 3, w.get(n, 0)) * cols[n][3 * v + i] for n in sliders) for i in range(3)] for v in range(V)]
        rows = list(range(V))
        got = studio.photo_fit(Planner(), "f", rows, moves({"uumodnosesmallbig": 0.6, "uumodjawnarrwide": -0.4}), wz=1.0)
        # (the ridge holds back the Create-a-Sim value, so a half-size side, which needs twice the value, is held a little more)
        self.assertAlmostEqual(got["uumodnosesmallbig"], 0.6, delta=0.07, msg="in Create-a-Sim's units, its half-size plus side undone")
        self.assertAlmostEqual(got["uumodjawnarrwide"], -0.4, delta=0.05)
        self.assertNotIn("uumodfat", got)
        self.assertNotIn("Cara", got)
        neg = studio.photo_fit(Planner(), "f", rows, moves({"uumodnosesmallbig": -0.6}), wz=1.0)
        self.assertAlmostEqual(neg["uumodnosesmallbig"], -0.6, delta=0.05, msg="the minus side's own scale")
        big = studio.photo_fit(Planner(), "f", rows, moves({"uumodnosesmallbig": 3.0}), wz=1.0)
        self.assertEqual(big["uumodnosesmallbig"], 1.0)   # (never past the slider's end)
        self.assertEqual(studio.photo_fit(Planner(), "f", rows, moves({}), wz=1.0), {})   # (a plain face: nothing moved)
        # 0.67, B11: a child's photo is fitted on the child's head with the child's scales (here the nose at 0.4 on
        # both sides; the hold is on the value, so a small scale is held back a little more), so the same face comes back as the same values instead of an adult's pushed further
        asked = []
        scales_by_age = {1: {"uumodnosesmallbig": (0.4, 0.4)}, 3: scales}
        GF.columns = lambda self, age, sex: asked.append(age) or (["Cara"], [cols["Cara"]], [cols[n] for n in sliders])
        GF.scale = lambda self, n, age, v: scales_by_age[age].get(n, (1.0, 1.0))[0 if v >= 0 else 1]
        child = [[0.4 * 0.6 * cols["uumodnosesmallbig"][3 * v + i] for i in range(3)] for v in range(V)]
        self.assertAlmostEqual(studio.photo_fit(Planner(), "f", rows, child, wz=1.0, age=1)["uumodnosesmallbig"], 0.6, delta=0.12)
        self.assertEqual(asked[-1], 1, "the child's own columns")
        self.assertLess(studio.photo_fit(Planner(), "f", rows, child, wz=1.0)["uumodnosesmallbig"], 0.5, "read with the adult scale it looks smaller")
        studio.photo_fit(Planner(), "f", rows, child, wz=1.0, age=9)
        self.assertEqual(asked[-1], 3, "an age that isn't offered falls back to the adult head")
        scales_by_age[4] = scales
        studio.photo_fit(Planner(), "m", rows, child, wz=1.0, age=4)
        self.assertEqual(asked[-1], 4, "an elder man's own head")
        studio.photo_fit(Planner(), "f", rows, child, wz=1.0, age=4)
        self.assertEqual(asked[-1], 3, "an elder woman is drawn on the adult woman's head, so her points use its columns")
        GF.columns = lambda self, age, sex: (["Cara"], [cols["Cara"]], [cols[n] for n in sliders])
        GF.scale = lambda self, n, age, v: scales.get(n, (1.0, 1.0))[0 if v >= 0 else 1]
        for bad_rows, bad_d in (([V], [[0, 0, 0]]), (["x"], [[0, 0, 0]]), ([0], [[0, 0]]), ([0], [[5, 0, 0]])):
            with self.subTest(rows=bad_rows, d=bad_d):
                with self.assertRaises(studio.Bad):
                    studio.photo_fit(Planner(), "f", bad_rows, bad_d)

    def test_photo_fit_prior_and_point_weights(self):
        # 0.67: the prior (B3) holds a slider towards real Sims' average for it, harder the less real Sims use it; the
        # point weights (B1) let some points count for less (a smiling mouth)
        import random
        rnd = random.Random(7)
        V = 30
        names = ["uumodjawnarrwide", "uumodnosesmallbig"]
        cols = {n: [rnd.uniform(-0.01, 0.01) for _ in range(3 * V)] for n in names}
        cols["uumodnosesmallbig"] = [0.0] * (3 * V // 2) + cols["uumodnosesmallbig"][3 * V // 2:]   # (the nose moves only the second half)
        class GF:
            names_sliders = names
            sliders = {"uumodjawnarrwide": {"name": "Jaw Width"}, "uumodnosesmallbig": {"name": "Nose Size"}}
            def columns(self, age, sex):
                return [], [], [cols[n] for n in self.names_sliders]
            def scale(self, n, age, v):
                return 1.0
        class Planner:
            def game_faces(self):
                return GF()
        def moves(w):
            return [[sum(w.get(n, 0) * cols[n][3 * v + i] for n in names) for i in range(3)] for v in range(V)]
        rows = list(range(V))
        real = {"f": {"Jaw Width": [0.0, 0.3], "Nose Size": [0.5, 0.05]}}
        with mock.patch.object(studio, "_face_prior", return_value=real):
            plain = studio.photo_fit(Planner(), "f", rows, moves({}), wz=1.0, prior=0)
            held = studio.photo_fit(Planner(), "f", rows, moves({}), wz=1.0, prior=1)
            # (a plain face: off, nothing moves; on, the little-used nose is held near real Sims' 0.5 even though the points
            # say 0, while the jaw, held towards 0, stays there)
            self.assertEqual(plain, {})
            self.assertGreater(held.get("uumodnosesmallbig", 0), 0.05)
            self.assertLess(abs(held.get("uumodjawnarrwide", 0)), 0.05)   # (only what it takes to offset the nose)
            same = studio.photo_fit(Planner(), "f", rows, moves({"uumodjawnarrwide": 0.5}), wz=1.0, prior=1)
            self.assertAlmostEqual(same["uumodjawnarrwide"], 0.5, delta=0.1, msg="what the points show still wins")
        nose = moves({"uumodnosesmallbig": 0.8})
        w = [1.0] * (V // 2) + [0.0] * (V - V // 2)   # (the nose's points count for nothing)
        self.assertAlmostEqual(studio.photo_fit(Planner(), "f", rows, nose, wz=1.0, prior=0)["uumodnosesmallbig"], 0.8, delta=0.1)
        self.assertNotIn("uumodnosesmallbig", studio.photo_fit(Planner(), "f", rows, nose, wz=1.0, prior=0, weights=w))
        # (0.67a) held towards a guess: where the points say nothing (the nose's count for nothing) the guess decides;
        # where they show something, they still win
        aimed = studio.photo_fit(Planner(), "f", rows, nose, wz=1.0, prior=0, weights=w, aim={"uumodnosesmallbig": 0.4, "uumodjawnarrwide": 0.0}, aim_hold=1.0)
        self.assertAlmostEqual(aimed["uumodnosesmallbig"], 0.4, delta=0.02)
        aimed = studio.photo_fit(Planner(), "f", rows, moves({"uumodjawnarrwide": 0.5}), wz=1.0, prior=0, aim={"uumodjawnarrwide": -0.3})
        self.assertAlmostEqual(aimed["uumodjawnarrwide"], 0.5, delta=0.1)

    def test_photo_fit_on_the_trackers_model(self):
        # (the fit before 0.64b, kept for measuring with S2T_STUDIO_GAME_FACES=0)
        # a made-up face basis: three sliders' point moves; the fit gets back the amounts that made a face's moves,
        # each held within -1..1; sliders that aren't fitted (fat) are left out
        import random
        rnd = random.Random(5)
        V = 40
        names = ["uumodnosesmallbig", "uumodjawnarrwide", "uumodfat", "Cara"]
        cols = [[rnd.uniform(-0.01, 0.01) for _ in range(3 * V)] for _ in names]
        class Model:
            def basis(self, age, sex):
                return names, cols, None
        class Planner:
            model = Model()
        def moves(w):
            return [[sum(w.get(n, 0) * cols[k][3 * v + i] for k, n in enumerate(names)) for i in range(3)] for v in range(V)]
        rows = list(range(V))
        got = studio.photo_fit_tracker(Planner(), "f", rows, moves({"uumodnosesmallbig": 0.6, "uumodjawnarrwide": -0.4}), wz=1.0)
        self.assertAlmostEqual(got["uumodnosesmallbig"], 0.6, delta=0.05)
        self.assertAlmostEqual(got["uumodjawnarrwide"], -0.4, delta=0.05)
        self.assertNotIn("uumodfat", got)
        self.assertNotIn("Cara", got)
        big = studio.photo_fit_tracker(Planner(), "f", rows, moves({"uumodnosesmallbig": 3.0}), wz=1.0)
        self.assertEqual(big["uumodnosesmallbig"], 1.0)   # (never past the slider's end)
        self.assertEqual(studio.photo_fit_tracker(Planner(), "f", rows, moves({}), wz=1.0), {})   # (a plain face: nothing moved)
        for bad_rows, bad_d in (([V], [[0, 0, 0]]), (["x"], [[0, 0, 0]]), ([0], [[0, 0]]), ([0], [[5, 0, 0]])):
            with self.subTest(rows=bad_rows, d=bad_d):
                with self.assertRaises(studio.Bad):
                    studio.photo_fit_tracker(Planner(), "f", bad_rows, bad_d)

    def test_your_mod_collection(self):
        # what an age and sex can wear, the game's and custom content (first, with its file from Downloads on)
        dl = os.path.join("C:" + os.sep, "Users", "x", "Documents", "EA Games", "The Sims 2", "Downloads")
        class Install:
            idx = {"pkgs": [os.path.join("C:" + os.sep, "Game", "Skins.package"), os.path.join(dl, "Tops", "MyTop.package")], "cc_from": 1,
                   "outfits": {"00000001:00000001": ["afbodyjeans_blue", 0, 8, 1, 1, 8, 0], "00000002:00000002": ["afbodymytop_red", 1, 8, 1, 1, 8, 0],
                               "00000003:00000003": ["cubodytee_red", 0, 2, 3, 1, 8, 0]},
                   "gzps": {"00000004:00000004": ["afhairbob_brown", 0], "00000005:00000005": ["afhairmine_red", 1]}}
        class Planner:
            install = Install()
            def outfit_choices(self, age, sex, cat):
                return ["00000001:00000001", "00000002:00000002"] if (age, sex, cat) == (3, "f", "everyday") else []
            def _hair_db(self):
                parts = [{"key": "00000004:00000004", "name": "afhairbob_brown", "sex": "f", "ages": 8 | 64},
                         {"key": "00000005:00000005", "name": "afhairmine_red", "sex": "f", "ages": 8 | 64}]
                return {"parts": parts, "by_key": {p["key"]: p for p in parts}}
        got = studio.wardrobe(Planner(), 3, "f", "outfit", dl)
        self.assertEqual(got, [["00000002:00000002", "afbodymytop_red", "Tops\\MyTop.package", 8, 1], ["00000001:00000001", "afbodyjeans_blue", "", 8, 1]])
        self.assertEqual([x[0] for x in studio.wardrobe(Planner(), 3, "f", "hair")], ["00000005:00000005", "00000004:00000004"])
        self.assertEqual(studio.wardrobe(Planner(), 3, "f", "outfit")[0][2], "MyTop.package")   # (no Downloads folder given: its name alone)
        self.assertEqual(studio.wardrobe(Planner(), 1, "f", "hair"), [])   # (adult hair isn't for children)
        # (B) a chosen hairstyle in another colour: the same style's colours in the same file, its own first
        Planner.install.idx["gzps"].update({"00000006:00000006": ["afhairbob_black", 0], "00000007:00000007": ["afhairbob_red", 1]})
        db = Planner._hair_db
        def more(self):
            d = db(self)
            d["parts"] += [{"key": "00000006:00000006", "name": "afhairbob_black", "sex": "f", "ages": 8 | 64},
                           {"key": "00000007:00000007", "name": "afhairbob_red", "sex": "f", "ages": 8 | 64}]   # (a Downloads recolour: another file)
            d["by_key"] = {p["key"]: p for p in d["parts"]}
            return d
        Planner._hair_db = more
        self.assertEqual([x[0] for x in studio.hair_colours(Planner(), 3, "f", "00000004:00000004")], ["00000004:00000004", "00000006:00000006"])
        self.assertEqual([x[0] for x in studio.hair_colours(Planner(), 3, "f", "00000005:00000005")], ["00000005:00000005"])
        self.assertEqual(studio.hair_colours(Planner(), 3, "f", "ffffffff:ffffffff"), [])
        # (2202) a recolour from Downloads is the same style, in whichever file; its name ends in its real colour (2203), its own one by its own name
        fam, wine, black = "0000000f-0000-0000-0000-000000000000", "00000009-1111-2222-3333-444444444444", "00000001-0000-0000-0000-000000000000"
        Planner.install.idx = dict(Planner.install.idx, gzps={"%08x:%08x" % (n, n): [name, cc, fam, 8, None, 0, 1, 1, tone] for n, (name, cc, tone) in enumerate(
            (("afhairbob_brown", 0, black.replace("1", "2", 1)), ("afhairbob_black", 1, black.replace("1", "3", 1)), ("afhairbob_black", 1, wine)), 1)})
        with mock.patch.object(studio, "photo_custom_items", lambda planner, sex, age: {"hair": [{"id": wine, "name": "Wine", "hair": "red"}]}):
            self.assertEqual([x[1:] for x in studio.hair_colours(Planner(), 3, "f", "00000001:00000001")],
                             [["afhairbob_brown", "", "brown", ""], ["afhairbob_blond", "MyTop.package", "blond", ""], ["afhairbob_wine", "MyTop.package", "red", wine]])
        alike = [{"name": "Brown", "rgb": c} for c in ((120, 40, 160), (40, 60, 190), (45, 65, 200), (110, 70, 30), (201, 194, 185), (150, 146, 140))] + [{"name": "Wine", "rgb": (90, 20, 30)}]
        studio._told_apart(alike)
        self.assertEqual([x["name"] for x in alike], ["Purple", "Blue", "Blue 2", "Brown", "White", "Grey", "Wine"], "(2218, 2251, 2271)")
        alike = [{"name": n, "rgb": c} for n, c in (("Brown", (84, 74, 65)), ("Black", (22, 15, 11)), ("Blond", (227, 194, 159)), ("Red", (133, 82, 55)), ("Mine", (120, 40, 160)), ("Mine", (90, 60, 30)))]
        studio._told_apart(alike)
        self.assertEqual([x["name"] for x in alike], ["Grey", "Black", "Blond", "Red", "Mine, purple", "Mine, brown"], "(2271: silvered, and those that are what they say)")
        alike = [{"name": n, "rgb": c} for n, c in (("Black", (42, 38, 35)), ("Brown", (60, 55, 50)), ("Black", (150, 146, 140)), ("Red", (140, 30, 60)), ("Brown", (80, 45, 55)), ("Brown", (63, 5, 53)), ("Red", (197, 8, 128)))]
        studio._told_apart(alike)
        self.assertEqual([x["name"] for x in alike], ["Black", "Brown", "Grey", "Red", "Brown, red", "Purple", "Pink"], "(2285: the game's own black hair is as light as the first)")
        alike = [{"name": n, "rgb": (69, 60, 54)} for n in ("Brown", "Black")]
        studio._told_apart(alike)
        self.assertEqual([x["name"] for x in alike], ["Brown", "Grey"], "the game's own child's formal brown keeps its name")
        # what they wear can't be something they can't (a child's top on an adult, a hairstyle of the other sex)
        for outfit, hair in (("00000003:00000003", None), ("ffffffff:ffffffff", None), (None, "ffffffff:ffffffff")):
            with self.subTest(outfit=outfit, hair=hair):
                with self.assertRaises(studio.Bad):
                    studio.wear_on(Planner(), "", {"face": {"tex": ["t-afface-s2"]}}, 3, "f", "", outfit, hair)
        sc = a_scene()
        sc["sims"][0]["wear"] = {"outfit": "2c17b74a:52aeb41a", "oname": "afbodydressformallong_whitewedding_clone"}
        self.assertEqual(studio.check_scene(sc)["sims"][0]["wear"]["outfit"], "2c17b74a:52aeb41a")
        sc["sims"][0]["wear"] = {}
        self.assertIsNone(studio.check_scene(sc)["sims"][0]["wear"])
        # (O1) a chosen bottom goes with an outfit, and a scene without one is written as before
        sc["sims"][0]["wear"] = {"outfit": "2c17b74a:52aeb41a", "bottom": "2c17b74a:00000009", "bname": "afbottomskirt_red"}
        got = studio.check_scene(sc)["sims"][0]["wear"]
        self.assertEqual((got["bottom"], got["bname"]), ("2c17b74a:00000009", "afbottomskirt_red"))
        sc["sims"][0]["wear"] = {"hair": "2c17b74a:52aeb41a", "bottom": "2c17b74a:00000009"}
        self.assertNotIn("bottom", studio.check_scene(sc)["sims"][0]["wear"])
        for bad in ({"outfit": "../x"}, {"hair": "2c17b74a"}, {"outfit": "2c17b74a:52aeb41a", "bottom": "../x"}, {"outfit": "2c17b74a:52aeb41a", "colour": "red"}, "2c17b74a:52aeb41a"):
            with self.subTest(bad=bad):
                sc2 = a_scene()
                sc2["sims"][0]["wear"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)

    def test_a_new_hairstyle_takes_the_old_ones_base_off(self):
        """(941) the old hairstyle's own pieces go with it; a beard, glasses and jewellery stay."""
        class Planner:
            install = mock.Mock(idx={"gzps": {"a:9": ["amhairthin_red", 0]}})
            rig = lambda s, g: ({"heads": {(3, "m"): "head"}}, None)
            _pose_turns = lambda s, *a: None
            _hair_db = lambda s: {"by_key": {}}
            _hair_entry = lambda s, k, name, **q: {"mesh": {}, "tex": "h-thin", "style": name, "more": [{"tex": "h-thin-base"}]}
        old = {"tex": "h-long", "more": [{"tex": ["skin", "h-long"]}, {"tex": "h-beard", "beard": True}, {"tex": "h-specs", "acc": True}]}
        part = {"sex": "m", "ages": 8, "name": "amhairthin_red"}
        with mock.patch.object(studio, "photo_hair_db", lambda p: {"by_key": {"a:9": part}}):
            got = studio.wear_on(Planner(), "", {"face": {"tex": ["t-amface-s2"], "hair": old}}, 3, "m", "", None, "a:9")
        self.assertEqual([m["tex"] for m in got["face"]["hair"]["more"]], ["h-thin-base", "h-beard", "h-specs"])

    def test_a_photo_sim_at_another_age_keeps_their_style(self):
        """(1092) Drawn at another age they had one of the game's other styles, though in the game they'd wear their own."""
        part = lambda key, age, fam="f1", colour="brown", sex="f", name="x": {"key": key, "ages": age, "fam": fam, "group": fam, "colour": colour, "sex": sex, "name": name, "clone": False}
        db = {"parts": [part("a", 72), part("t", 4), part("g", 16, colour="grey"), part("other", 2, "f2"), part("bald", 72, "f3")]}
        db["by_key"] = {p["key"]: p for p in db["parts"]}
        planner = mock.Mock(install=mock.Mock(idx={}), _hair_db=lambda: db, hair_plan=lambda *a: {})
        spec = {"style": "a", "sex": "f", "hair": "brown"}
        with mock.patch.object(studio, "photo_hair_db", lambda p: db):
            self.assertEqual([studio.own_style_at(planner, spec, a) for a in (None, 3, 2, 4)], ["a", "a", "t", "g"])
            self.assertEqual(studio.own_style_at(planner, spec, 1), "a", "not made for a child: theirs, which isn't put on, so the game's is drawn as before")
            self.assertEqual(studio.own_style_at(planner, {**spec, "style": "gone"}, 2), "gone")

    def test_a_photo_sim_keeps_the_bottom_they_went_in_with(self):
        """(1217) Which bottom is picked for a top can change with what's in Downloads; the record of their last file says which they have."""
        G = 0xEBCF3E27
        idx = {"cc_from": 5, "outfits": {"00000001:00000001": ["gown top", 6, 8, 1, 32, 4], "00000001:00000002": ["low", 6, 8, 1, 32, 16], "00000001:00000003": ["low 2", 6, 8, 1, 32, 16],
                                        "00000002:00000001": ["game top", 1, 8, 1, 32, 4], "00000001:00000004": ["day top", 6, 8, 1, 7, 4]}}
        planner = mock.Mock(install=mock.Mock(idx=idx))
        rec = lambda *lows, tag="p1", place="savedsims": {"place": place, "tag": tag, "needs_downloads": [[G, 1, 1, "a.package"]] + [[G, 1, n, "b.package"] for n in lows]}
        have = lambda recs, **spec: studio._bottom_they_have(planner, mock.Mock(manifest=lambda: {"made": recs}), "p1", {"outfit": "00000001:00000001", **spec})
        self.assertEqual(have([rec(2)]), "00000001:00000002")
        self.assertEqual(have([rec(2), rec(3)]), "00000001:00000003", "the latest")
        self.assertEqual(have([rec(2), {**rec(3), "undone": {"when": 1, "kept": "x"}}]), "00000001:00000002", "(1254) one taken out again isn't what they have")
        self.assertIsNone(have([{**rec(2), "undone": {"when": 1, "kept": "x"}}]))
        self.assertIsNone(have([rec(2)], bottom="00000001:00000003"), "one they chose is theirs already")
        self.assertIsNone(have([rec(2)], outfit="00000002:00000001"), "a top of the game's")
        self.assertIsNone(have([{**rec(2), "needs_downloads": [[G, 1, 4, "a"], [G, 1, 2, "b"]]}], outfit="00000001:00000004"), "for every day the pick never changes")
        self.assertIsNone(have([rec(2, tag="p2"), rec(2, place="downloads"), rec()]), "somebody else's, or none recorded")

    def test_bottoms_listed_and_worn(self):
        """(O1) the bottoms a Sim can wear: the game's by its own rules, custom content whatever its name, none of the
        hidden or costume ones; one asked for goes with a top, and must be a bottom made for them."""
        outfits = {"a:1": ["aftopshirt_blue", 0, 8, 1, 7, 4, 0], "a:2": ["afbottomjeans_blue", 0, 8, 1, 7, 16, 0], "a:3": ["afbottomgown_black", 0, 8, 1, 32, 16, 0],
                   "a:4": ["afbottomnpcthing_red", 0, 8, 1, 7, 16, 1], "a:5": ["ambottomjeans_blue", 0, 8, 2, 7, 16, 0], "a:6": ["cubottomjeans_blue", 0, 2, 0, 7, 16, 0],
                   "a:7": ["afbottommaidx_black", 0, 8, 1, 7, 16, 0], "m:8": ["My new skirt", 1, 8, 1, 7, 16, 0], "a:9": ["cfbottomodd_blue", 0, 8, 1, 7, 16, 0]}

        class Planner:
            install = mock.Mock(idx={"pkgs": ["Skins.package", "Skirt.package"], "cc_from": 1, "outfits": outfits, "gzps": {}})

            def outfit_choices(self, age, sex, cat):
                return ["a:1"] if (age, sex, cat) == (3, "f", "everyday") else []
        p = Planner()
        self.assertEqual(studio.studio_bottoms(p, 3, "f"), ["m:8", "a:3", "a:2"])
        self.assertEqual(studio.studio_bottoms(p, 3, "m"), ["a:5"])
        self.assertEqual(studio.studio_bottoms(p, 1, "m"), ["a:6"])
        self.assertEqual(studio.wardrobe(p, 3, "f", "bottom")[0], ["m:8", "My new skirt", "Skirt.package", 16, 7], "custom content first")
        self.assertEqual(studio.wardrobe(p, 3, "f", "outfit"), [["a:1", "aftopshirt_blue", "", 4, 7]])
        for outfit, low in ((None, "a:2"), ("a:1", "a:5"), ("a:1", "a:1"), ("a:1", "z:9")):
            with self.subTest(outfit=outfit, low=low), self.assertRaises(studio.Bad):
                studio.wear_on(p, "", {"face": {"tex": ["t-afface-s2"]}}, 3, "f", "", outfit, None, bottom=low)
        k = "2c17b74a:0000000%d"
        self.assertEqual(studio._wear_args({"wear": [k % 1], "wbottom": [k % 2]}), (k % 1, None, k % 2))
        self.assertEqual(studio._wear_args({}), (None, None, None))
        for bad in ({"wbottom": [k % 2]}, {"wear": [k % 1], "wbottom": ["../x"]}):
            with self.subTest(bad=bad), self.assertRaises(studio.Bad):
                studio._wear_args(bad)

    def test_a_sim_whose_chosen_bottom_has_gone_is_still_drawn(self):
        """(809) They weren't drawn at all. Their top with a bottom picked for it, or their own clothes where that top is only known
        with its bottom; without a chosen bottom, clothes that can't be worn are still said to be."""
        import face3d
        k = "2c17b74a:0000000%d"
        h = mock.Mock()
        h._planner_ready.return_value = True
        h._hood.return_value = "hood"
        h.store.hood.return_value = {"sims": [{"guid": "00000001", "age": "Adult", "gender": "Female", "genes": {"skin": ["Medium"]}}]}
        planner = h._get_planner.return_value
        planner.sim_face.side_effect = lambda *a, **q: {"face": {"tex": ["t-afface-s2"], "body": "their own"}}

        def drawn(can, **qs):
            def wear_on(p, game, out, age, sex, stance, outfit=None, hair=None, bottom=None, **q):
                if (outfit, bottom) not in can:
                    raise studio.Bad("it isn't made for their age and sex")
                return {"face": dict(out["face"], body=(outfit, bottom))} if outfit else out
            with mock.patch.object(studio, "wear_on", wear_on), mock.patch.object(face3d, "character_file", return_value="f"), \
                    mock.patch.object(face3d, "character_info", return_value={}), mock.patch.object(face3d, "body_flags", return_value=0), \
                    mock.patch.object(face3d, "body_shape", return_value=None), mock.patch.object(studio.discovery, "user_dir_of", return_value="game"):
                studio.sim_at_age(h, "hood", "00000001", {"age": ["Adult"], **{q: [v] for q, v in qs.items()}})
            return h._send.call_args[0]
        top, low = k % 1, k % 2
        ask = {"wear": top, "wbottom": low}
        self.assertEqual(drawn({(top, low)}, **ask), (200, {"face": {"tex": ["t-afface-s2"], "body": (top, low)}}))
        self.assertEqual(drawn({(top, None)}, **ask), (200, {"face": {"tex": ["t-afface-s2"], "body": (top, None)}, "lost": "bottom"}))
        planner.install.idx = {"outfits": {low: ["b", 0, 8, 1, 7, 16]}}
        self.assertEqual(drawn({(None, None)}, **ask), (200, {"face": {"tex": ["t-afface-s2"], "body": "their own"}, "lost": "top"}), "(912) the top has gone, not the bottom")
        planner.install.idx = {"outfits": {top: ["t", 0, 8, 1, 7, 4]}}
        self.assertEqual(drawn({(None, None)}, **ask)[1]["lost"], "bottom", "the top's still here, but only worn with its bottom (O1)")
        self.assertIn("isn't made for", drawn({(None, None)}, wear=top)[1]["error"])

    def test_a_photo_sims_bottom_is_kept_and_a_newer_versions_extras_do_not_hide_them(self):
        """(O2) the chosen bottom is saved only with an outfit; and a photo Sim saved by a newer version with something
        this one doesn't know is listed without it (the file keeps it)."""
        base = {"name": "Pema", "sex": "f", "fit": {}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black"}
        top, low = "1a2b3c4d:00000002", "1a2b3c4d:00000003"
        self.assertEqual(studio._photo_spec(dict(base, outfit=top, bottom=low, bname="Skirt"))["bottom"], low)
        self.assertNotIn("bottom", studio._photo_spec(dict(base, outfit=top)))
        self.assertNotIn("bottom", studio._photo_spec(dict(base, bottom=low)))
        with self.assertRaises(studio.Bad):
            studio._photo_spec(dict(base, outfit=top, bottom="../x"))
        sc = studio.Scenes(self.data)
        sc.save_photo_sim(dict(base, outfit=top, bottom=low), "0123456789abcdef")
        path = os.path.join(sc.root, "photosims.json")
        with open(path, encoding="utf-8") as f:
            have = json.load(f)
        have[0]["shoes"] = "from a newer version"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(have, f)
        self.assertEqual([(x["name"], x["outfit"], x["bottom"]) for x in sc.photo_sims()["sims"]], [("Pema", top, low)])

    def test_lot_check(self):
        """(Phase 6 extra) Lot check: a neighbourhood's lots with the things they need that the game hasn't got, the
        busy ones (three times the middle lot's count and at least LOT_BUSY), and the game's crashes on each, judged as the
        stability check judges them; the game's helpers and leftover records (research r60) aren't counted; an
        unreadable lot says so."""
        import stability
        import test_stability as tst
        from studio import dbpf_write

        def s7(t):
            return bytes([len(t)]) + t.encode()

        def placed(model):
            if model == "windowtechc":   # (a variant in the game's own materials)
                return bytes(64) + struct.pack("<II", 0xFA1C39F7, 17) + s7("cObject") + s7(model) + struct.pack("<I", 1) + s7(model) + struct.pack("<II", 12, 1) \
                    + s7("windowtecha_glass_clear") + s7("glass") + struct.pack("<7f", 5.5, 5.5, 0, 0, 0, 0, 1) + bytes(40)
            return bytes(64) + struct.pack("<II", 0xFA1C39F7, 16) + s7("cObject") + s7(model) + struct.pack("<I", 0) + struct.pack("<7f", 5.5, 5.5, 0, 0, 0, 0, 1)
        hood = os.path.join(self.data, "game", "Neighborhoods", "N009")
        os.makedirs(os.path.join(hood, "Lots"))
        lots = {1: ["chairdiningvalue"] * 3 + ["sofamissingcc", "sofamissingcc", "lampgone"] + ["cameramarker", "lampleftover"],
                2: ["chairdiningvalue"] * (studio.LOT_BUSY + 5),
                3: ["chairdiningvalue"] * 6 + ["windowtechc", "staircasemodularbalustradewithrailings", "amaccessoryweddingring", "accessoryscythe"]}
        import test_lotthings as tlt
        for n, models in lots.items():
            with open(os.path.join(hood, "Lots", "N009_Lot%d.package" % n), "wb") as f:
                # (Lot 1 has an object list, without its last thing: a leftover record, not counted or said missing)
                listed = [(0x4F626A4D, 0xFFFFFFFF, 1, 0, tlt.objm(173, [(i, 0) for i in range(1, len(models))]))] if n == 1 else []
                f.write(dbpf_write.package_bytes([(0xFA1C39F7, 0xFFFFFFFF, i, 0, placed(m)) for i, m in enumerate(models, 1)] + listed))
        with open(os.path.join(hood, "Lots", "N009_Lot4.package"), "wb") as f:
            f.write(b"not a package")
        crashes = []
        for i, (lot, prefix, mem) in enumerate((("Lot 1", "N009", 1_990_000), ("Lot 1", "N009", 150_000), ("Lot 3", "N001", 150_000), ("Lot 2", "N009", 150_000))):
            path = os.path.join(self.data, "crash%d.txt" % i)
            with open(path, "w", encoding="utf-8") as f:
                f.write(tst.crash_text(hood="Test", prefix=prefix, lot=lot, mem=mem))
            crashes.append(path)
        near = stability.crash_words(stability.read_crash(crashes[0]), None, None)["near_limit"]

        class Planner:
            install = None

            def _objects(self):
                return {"shpe": {"chairdiningvalue_chair": 1}, "txmt": {"windowtecha_glass_clear_txmt": 1}}
        got = studio.lot_health(Planner(), hood, crashes)
        rows = {r["name"]: r for r in got["lots"]}
        self.assertEqual(sorted(rows), ["Lot 1", "Lot 2", "Lot 3", "Lot 4"])
        self.assertEqual((rows["Lot 1"]["things"], rows["Lot 1"]["missing"], rows["Lot 1"]["missing_kinds"]), (6, [["Sofa missingcc", 2], ["Lamp gone", 1]], 2))
        self.assertEqual((rows["Lot 1"]["crashes"], rows["Lot 1"]["near_limit"]), (2, int(near)))
        self.assertEqual((rows["Lot 2"]["busy"], rows["Lot 2"]["crashes"], rows["Lot 3"]["crashes"]), (True, 1, 0), "a crash in another neighbourhood's Lot 3 isn't this one's")
        self.assertEqual((rows["Lot 1"]["busy"], rows["Lot 3"]["busy"], rows["Lot 3"]["missing"]), (False, False, []))
        self.assertIn("Couldn't read this lot's file", rows["Lot 4"]["error"])
        self.assertEqual(rows["Lot 1"]["reach"], {"judged": False, "why": "its room map doesn't read"}, "rooms asked of every lot read")

    def test_straight_object_stairs_reach_only_their_own_room(self):
        """(Research r66) A straight object stair joins the room under its Lo Pad, a tile behind its lead ("Lo 0,4"),
        to the room under its Hi Pad, four tiles on and a storey up. The old rule joined every room upstairs within
        5 tiles, so a shut room over the kitchen was taken as reached."""
        from dbpf import Package
        from studio import dbpf_write
        W, H, DEP = 10, 6, 3

        def arr(inst, w, h, fmt, vals):
            return (0x2A51171B, 0xFFFFFFFF, inst, 0, b"\x08c3DArray" + struct.pack("<3I", w, h, DEP) + struct.pack("<%d%s" % (len(vals), fmt), *vals))
        room = {}
        for x in range(1, 7):
            for y in (1, 2):
                room[(1, x, y)] = 1   # (the ground floor's one room)
                room[(2, x, y)] = 3   # (the bedroom upstairs)
        for x in (7, 8):
            for y in (1, 2):
                room[(2, x, y)] = 6   # (a room over the garden, walled off from the bedroom)
        rooms = [room.get((lv, x, y), 0) for lv in range(DEP) for x in range(W) for y in range(H) for _ in range(4)]
        heights = [(-3.0, 0.0, 3.0)[lv] for lv in range(DEP) for x in range(W + 1) for y in range(H + 1)]
        lot = Package("", dbpf_write.package_bytes([arr(0, W, H, "H", [1 if r else 0 for r in rooms]),
                                                    arr(1, W + 1, H + 1, "f", heights), arr(9, W, H, "H", rooms)]))
        up, east = (0, 0, 0, 1), (0, 0, 0.7071068, 0.7071068)   # (yaw 90: up the stairs is -x)
        recs = [("doorvalue", "", (2.5, 1.5, 0.0), up), ("nullmodel", "Portal - Pedestrian", (2.5, 0.5, 0.0), up),
                ("bedsinglevalue", "Bed", (2.5, 2.5, 3.0), up), ("deskcheap", "Desk", (7.5, 1.5, 3.0), up),
                ("staircasestraightvalue", "Stairs - Straight - Value - Lo 0,4", (5.5, 1.5, 0.0), east)]
        self.assertEqual(studio.lot_reach(lot, recs), {"judged": True, "shut": [["on the first floor", ["Desk cheap"], 1]]})
        # (turned the other way, its Hi Pad lands past the walls, x = 9, so the bed is shut too)
        back = recs[:-1] + [("staircasestraightvalue", "Stairs - Straight - Value - Lo 0,4", (5.5, 1.5, 0.0), (0, 0, -0.7071068, 0.7071068))]
        self.assertEqual(studio.lot_reach(lot, back)["shut"], [["on the first floor", ["Bed single value", "Desk cheap"], 2]])

    def test_rooms_sims_cant_reach(self):
        """(Phase 6 extra, research r21) Lot check's rooms out of reach: a 10 by 6 lot whose garden climbs modular
        stairs (End, 14 steps, Portal A) to an upstairs bedroom, with a front room by a door and a kitchen with no
        way in: only the kitchen's fridge is said. A pool ladder (not followed) leaves it unjudged; with nothing shut
        it's still judged; a door into the kitchen opens it; a lot without its maps isn't judged."""
        from dbpf import Package
        from studio import dbpf_write
        W, H, DEP = 10, 6, 3   # (levels from -1: the basement, the ground, upstairs)

        def arr(inst, w, h, fmt, vals):
            return (0x2A51171B, 0xFFFFFFFF, inst, 0, b"\x08c3DArray" + struct.pack("<3I", w, h, DEP) + struct.pack("<%d%s" % (len(vals), fmt), *vals))
        room = {}
        for x in range(1, 7):
            for y in (1, 2):
                room[(1, x, y)] = 1 if x < 4 else 4   # (front room and hall on the ground)
                room[(2, x, y)] = 3                   # (the bedroom upstairs)
        for x in (7, 8):
            for y in (1, 2):
                room[(1, x, y)] = 2                   # (the kitchen, no door)
        rooms = [room.get((lv, x, y), 0) for lv in range(DEP) for x in range(W) for y in range(H) for _ in range(4)]
        floors = [1 if r else 0 for r in rooms]
        heights = [(-3.0, 0.0, 3.0)[lv] for lv in range(DEP) for x in range(W + 1) for y in range(H + 1)]

        def lot(extra=()):
            raw = dbpf_write.package_bytes([arr(0, W, H, "H", floors), arr(1, W + 1, H + 1, "f", heights), arr(9, W, H, "H", rooms)])
            return Package("", raw)
        up = (0, 0, 0, 1)
        recs = [("staircasemodulardecknorailingend", "Stair Modular - Deck - End", (1.0, 0.5, 0.0), up)]
        recs += [("staircasemodulardecknorailing", "Stair Modular - Deck - Bridge", (1.0 + 0.25 * k, 0.5, 0.1875 * k), up) for k in range(1, 15)]
        recs += [("staircasemodulardecknorailingtop", "Stair Modular - Deck - Portal - A", (4.75, 0.5, 2.8125), up)]
        recs = [(m, o, (x, 1.5, z), q) for m, o, (x, _, z), q in recs]   # (along the row y = 1)
        recs += [("doorvalue", "", (2.5, 1.5, 0.0), up),   # (yaw 0 faces -y: the garden)
                 ("bedsinglevalue", "Bed", (2.5, 2.5, 3.0), up), ("chairdiningvalue", "", (2.5, 2.5, 0.0), up),
                 ("fridgecheap", "Fridge", (7.5, 1.5, 0.0), up), ("plantfigtree", "", (8.5, 2.5, 0.0), up),
                 ("nullmodel", "Portal - Pedestrian", (5.5, 0.5, 0.0), up)]
        # (the hall, room 4, joined to the front room through an arch marker)
        recs += [("circularsocialdistancemarker", "Connected Arch - 1 Tile Marker", (3.5, 1.5, 0.0), up), ("deskcheap", "", (4.5, 2.5, 0.0), up)]
        self.assertEqual(studio.lot_reach(lot(), recs), {"judged": True, "shut": [["on the ground floor", ["Fridge cheap"], 1]]})
        ladder = [("elevatormodern", "", (0.5, 4.5, 0.0), up)]
        self.assertEqual(studio.lot_reach(lot(), recs + ladder), {"judged": False, "why": "it has a lift the check doesn't follow yet"})
        no_fridge = [r for r in recs if r[0] != "fridgecheap"]
        self.assertEqual(studio.lot_reach(lot(), no_fridge + ladder), {"judged": True, "shut": []}, "nothing shut: judged even with a lift")
        # (r65: a pool needn't be followed, as its water, level -1, isn't said; a leftover stair top with no steps isn't
        # stairs; a lot file with no records is an empty lot)
        pool = [("poolladder", "", (7.5, 1.5, -3.0), up), ("pooldivingboard", "", (8.5, 1.5, -3.0), up), ("floatietoy", "", (7.5, 2.5, -3.0), up)]
        water = [5 if lv == 0 and x in (7, 8) and y in (1, 2) else r for (lv, x, y), r in
                 zip(((lv, x, y) for lv in range(DEP) for x in range(W) for y in range(H) for _ in range(4)), rooms)]
        pooled = Package("", dbpf_write.package_bytes([arr(0, W, H, "H", [1 if r else 0 for r in water]), arr(1, W + 1, H + 1, "f", heights),
                                                       arr(9, W, H, "H", water)]))
        self.assertEqual(studio.lot_reach(pooled, no_fridge + pool), {"judged": True, "shut": []}, "a pool's water, with its own room, isn't said")
        top = ("staircasemodulardecknorailingtop", "Stair Modular - Deck - Portal - A", (8.75, 4.5, 2.8125), up)
        self.assertEqual(studio.lot_reach(lot(), recs + [top], recs)["shut"], [["on the ground floor", ["Fridge cheap"], 1]], "a leftover top")
        self.assertEqual(studio.lot_reach(lot(), recs + [top])["why"], "it has stairs the check doesn't follow yet", "a live one")
        empty = bytearray(dbpf_write.package_bytes([arr(9, W, H, "H", rooms)]))
        struct.pack_into("<I", empty, 36, 0)   # (no records, as the game's empty lot templates: index count 0)
        self.assertEqual(Package("", bytes(empty)).entries, [])
        self.assertEqual(studio.lot_reach(Package("", bytes(empty)), recs), {"judged": True, "shut": []}, "an empty lot")
        # (a door in the kitchen's tile facing 270, -x: the hall; the hall faces back through it as well)
        self.assertEqual(studio.lot_reach(lot(), recs + [("doorvalue", "", (7.5, 1.5, 0.0), (0, 0, -0.7071068, 0.7071068))]),
                         {"judged": True, "shut": []}, "a door from the kitchen")
        no_stairs = [r for r in recs if not r[0].startswith("staircase")]
        self.assertEqual(studio.lot_reach(lot(), no_stairs)["shut"], [["on the ground floor", ["Fridge cheap"], 1], ["on the first floor", ["Bed single value"], 1]])
        self.assertEqual(studio.lot_reach(lot(), recs, [r for r in recs if r[0] != "fridgecheap"]), {"judged": True, "shut": []},
                         "only the things named leave a leftover out")
        self.assertEqual(studio.lot_reach(lot(), recs, [r for r in recs if r[0] != "doorvalue"])["shut"], [["on the ground floor", ["Fridge cheap"], 1]],
                         "the crossings come from every record: the front door still opens the front room")
        # (17 Dec, Lot 42's sandpit: a fence piece Sims step over, between the hall and the kitchen on the line x = 7,
        # joins them; a fence they can't cross doesn't)
        bamboo, steel = 0x8D0B3C31, 0x4CDF8C41
        graph = (bytes(64) + struct.pack("<II", 0x0A284D0B, 2) + b"\x0acWallGraph" + struct.pack("<9i", 0, 0, -1, 0, 0, 0, 0, 0, 2) + struct.pack("<iffi", 1, 7.0, 1.0, 0)
                 + struct.pack("<iffi", 2, 7.0, 2.0, 0) + struct.pack("<i", 0) + struct.pack("<i", 1) + struct.pack("<5i", 9, 1, 0, 2, 0))

        def fenced(guid):
            layer = bytes(64) + struct.pack("<II", 0x8A84D7B0, 2) + b"\x0acWallLayer" + struct.pack("<i", 1) + struct.pack("<iIHH", 9, guid, 0xFFFF, 0xFFFF)
            raw = dbpf_write.package_bytes([arr(0, W, H, "H", floors), arr(1, W + 1, H + 1, "f", heights), arr(9, W, H, "H", rooms),
                                            (0x0A284D0B, 0xFFFFFFFF, 5, 0, graph), (0x8A84D7B0, 0xFFFFFFFF, 4, 0, layer)])
            return Package("", raw)
        self.assertEqual(studio.lot_reach(fenced(bamboo), recs, walk_over={bamboo}), {"judged": True, "shut": []}, "stepped over")
        self.assertEqual(studio.lot_reach(fenced(steel), recs, walk_over={bamboo})["shut"], [["on the ground floor", ["Fridge cheap"], 1]], "a fence Sims can't cross")
        self.assertEqual(studio.lot_reach(fenced(bamboo), recs)["shut"], [["on the ground floor", ["Fridge cheap"], 1]], "no walk-over fences given")

        class Game:   # (r63: Downloads' fences count as the game's do, and a GUID in both goes by Downloads' entry)
            install = object()

        class View:
            cc_cat = {"walkover": {0x1234: True, 0x5678: False, bamboo: False}}
        with mock.patch.object(studio, "walk_over_fences", return_value={bamboo, steel}):
            self.assertEqual(studio._walk_over_with_downloads(Game(), View()), {0x1234, steel})
            self.assertEqual(studio._walk_over_with_downloads(Game(), Game()), {bamboo, steel}, "no Downloads entries")
        self.assertEqual(studio._walk_over_with_downloads(View(), View()), {0x1234}, "no game: Downloads' only")
        self.assertEqual(studio.lot_reach(Package("", dbpf_write.package_bytes([arr(1, W + 1, H + 1, "f", heights)])), recs),
                         {"judged": False, "why": "its room map doesn't read"})

    def test_lot_leftovers(self):
        """(17 Dec sitting, S14) an object record the game doesn't use: an id missing from the object list, or one the
        list gives to a part of a set led by another model (Desprit Deals' fridge, its id now a breakdance mat's
        part). A part of the same model, a lead, and a lot without an object list keep theirs."""
        import test_lotthings as tlt
        from dbpf import Package
        from studio import dbpf_write, lotthings as lt
        G = 0xFFFFFFFF
        states = [(1, 1), (2, 1), (3, 3), (5, 1)]   # (id, its lead)
        parts = [(lt.T_OBJM, G, 1, 0, tlt.objm(173, [(i, 0) for i, _ in states]))]
        parts += [(lt.T_XMTO, G, i, 0, tlt.state(i, lead, 1.5, 1.5, 0, xmto=True)) for i, lead in states]
        ids = {1: "matbreakdance", 2: "fridgecheap", 3: "countervalue", 4: "tvmoderate", 5: "matbreakdance"}
        self.assertEqual(studio.lot_leftovers(Package("", dbpf_write.package_bytes(parts)), ids), {2, 4})
        self.assertEqual(studio.lot_leftovers(Package("", dbpf_write.package_bytes(parts[1:])), ids), set(), "no object list: none left out")
        self.assertEqual([studio._floor_word(z) for z in (-3, 0, 0.75, 3, 9, 21)],
                         ["in the basement", "on the ground floor", "on the ground floor", "on the first floor", "on the third floor", "7 floors up"])

    def test_lot_history(self):
        """(Phase 6 extra) Lot history: the lot now and in each backup that has it, newest first, with the things added
        and taken away since the one before; a backup's lot copied out (with its neighbourhood file and their own
        times) for the 3D view, only the last few kept; nothing written to the backups or the game."""
        import savebackup
        import zipfile
        from studio import dbpf_write

        def s7(t):
            return bytes([len(t)]) + t.encode()

        def lot(models):
            placed = lambda m: bytes(64) + struct.pack("<II", 0xFA1C39F7, 16) + s7("cObject") + s7(m) + struct.pack("<I", 0) + struct.pack("<7f", 5.5, 5.5, 0, 0, 0, 0, 1)
            return dbpf_write.package_bytes([(0xFA1C39F7, 0xFFFFFFFF, i, 0, placed(m)) for i, m in enumerate(models)])
        hood = os.path.join(self.data, "game", "Neighborhoods", "N009")
        os.makedirs(os.path.join(hood, "Lots"))
        with open(os.path.join(hood, "Lots", "N009_Lot3.package"), "wb") as f:
            f.write(lot(["sofavalue", "sofavalue", "tvcheap", "bedsingle"]))
        key = "1~N009"
        folder = savebackup.folder_for(self.data, key)
        os.makedirs(folder)
        backups = {"N009 2026-12-10 10.00.zip": ["sofavalue", "chairdiningvalue", "chairdiningvalue"],
                   "N009 2026-12-12 10.00.zip": ["sofavalue", "sofavalue", "tvcheap", "chairdiningvalue"],
                   "N009 2026-12-11 10.00.zip": None}   # (a backup from before the lot was built)
        for name, models in backups.items():
            with zipfile.ZipFile(os.path.join(folder, name), "w") as z:
                z.writestr("N009/N009_Neighborhood.package", b"hood " + name.encode())
                if models is not None:
                    z.writestr(zipfile.ZipInfo("N009/Lots/N009_Lot3.package", (2026, 12, 12, 9, 30, 0)), lot(models))
        got = studio.lot_history(self.data, key, hood, 3)["versions"]
        self.assertEqual([(v["from"], v["things"]) for v in got], [("now", 4), ("N009 2026-12-12 10.00.zip", 4), ("N009 2026-12-10 10.00.zip", 3)])
        self.assertEqual((got[0]["added"], got[0]["removed"]), ([["Bed single", 1]], [["Chair dining value", 1]]))
        self.assertEqual((got[1]["added"], got[1]["removed"]), ([["Sofa value", 1], ["Tv cheap", 1]], [["Chair dining value", 1]]))
        self.assertEqual((got[2]["added"], got[2]["removed"]), ([], []), "the oldest has nothing to compare with")
        root = os.path.join(self.data, "studio")
        dest = studio.lot_from_backup(self.data, root, key, hood, 3, "N009 2026-12-10 10.00.zip")
        self.assertEqual(sorted(os.listdir(dest)), ["Lots", "N009_Neighborhood.package"])
        with open(os.path.join(dest, "Lots", "N009_Lot3.package"), "rb") as f:
            self.assertEqual(studio._lot_things(f.read()), {"sofavalue": 1, "chairdiningvalue": 2})
        self.assertEqual(time.localtime(os.path.getmtime(os.path.join(dest, "Lots", "N009_Lot3.package")))[:5], (2026, 12, 12, 9, 30))
        self.assertEqual(studio.lot_from_backup(self.data, root, key, hood, 3, "N009 2026-12-10 10.00.zip"), dest, "read once")
        for name, why in (("N009 2026-12-11 10.00.zip", "isn't in that backup"), ("gone.zip", "isn't there any more"), ("../x.zip", "isn't there any more")):
            with self.assertRaisesRegex(studio.Bad, why):
                studio.lot_from_backup(self.data, root, key, hood, 3, name)
        with mock.patch.object(studio, "LOT_HISTORY_KEEP", 1):
            other = studio.lot_from_backup(self.data, root, key, hood, 3, "N009 2026-12-12 10.00.zip")
        self.assertEqual((os.path.isdir(other), os.path.isdir(dest)), (True, False), "only the last few kept")
        self.assertEqual(sorted(os.listdir(folder)), sorted(backups))
        # (audit 20 Dec) a lot drawn again counts as just used, so it isn't the next to go; and two requests for one lot
        # at once (each sharing its ".part" folder) don't trip over each other
        os.utime(os.path.dirname(other), (1000, 1000))
        studio.lot_from_backup(self.data, root, key, hood, 3, "N009 2026-12-12 10.00.zip")
        self.assertGreater(os.path.getmtime(os.path.dirname(other)), 1000)
        real_read, errors = zipfile.ZipFile.read, []
        def slow_read(z, n, *a):
            time.sleep(0.05)
            return real_read(z, n, *a)
        def ask():
            try:
                studio.lot_from_backup(self.data, root, key, hood, 3, "N009 2026-12-10 10.00.zip")
            except Exception as e:   # noqa: BLE001 - what the test is looking for
                errors.append(e)
        shutil.rmtree(os.path.join(root, "lothistory"), ignore_errors=True)
        with mock.patch.object(zipfile.ZipFile, "read", slow_read):
            threads = [threading.Thread(target=ask) for _ in range(4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(errors, [])

    def test_the_things_on_a_lot(self):
        # (0.83) a placed object's record, in both of the game's layouts (with a cAnimatable block before it or not)
        def s7(t):
            return bytes([len(t)]) + t.encode()
        def rec(model, mats, pos, q, animatable=True):
            head = bytes(64) + (struct.pack("<II", 0x7D4F2BB8, 16) + s7("cAnimatable") if animatable else b"")
            body = struct.pack("<II", 0xFA1C39F7, 17) + s7("cObject") + s7(model) + struct.pack("<I", 1) + s7(model)
            body += struct.pack("<II", 12, len(mats)) + b"".join(s7(m) + s7(g) for m, g in mats)
            return head + body + struct.pack("<7f", *pos, *q) + bytes(40)
        got = studio.lot_object_record(rec("chairLivingSocialite", [("chairlivingsocialite_chair_blue", "Chair")], (18.5, 32.5, 4.5), (0, 0, 0.7071, 0.7071)))
        self.assertEqual(got[:3], ("chairlivingsocialite", {"chair": "chairlivingsocialite_chair_blue"}, (18.5, 32.5, 4.5)))
        self.assertAlmostEqual(got[3][2], 0.70710678, 5)
        self.assertEqual(studio.lot_object_record(rec("chimney", [], (13.5, 28.5, 9.5), (0, 0, 0, 1), animatable=False))[0], "chimney")
        self.assertIsNone(studio.lot_object_record(rec("x", [], (float("nan"), 0, 0), (0, 0, 0, 1))))   # (damaged: not drawn)
        self.assertIsNone(studio.lot_object_record(rec("x", [], (0, 0, 0), (0, 0, 0, 0))))
        self.assertIsNone(studio.lot_object_record(rec("x", [], (0, 0, 0), (0, 0, 0, 1))[:120]))   # (cut short)
        self.assertIsNone(studio.lot_object_record(b"nothing here"))
        # (1.05) blocks of version 15 and 16 (the base game's lots): each mesh name followed by its own list
        def rec16(model, names, pos, q, ver=16):
            body = struct.pack("<II", 0xFA1C39F7, ver) + s7("cObject") + s7(model) + struct.pack("<I", len(names))
            for name, mats in names:
                body += s7(name) + struct.pack("<I", len(mats)) + b"".join(s7(m) + s7(g) for m, g in mats)
            return bytes(64) + body + struct.pack("<7f", *pos, *q) + bytes(40)
        got = studio.lot_object_record(rec16("chairDiningOriental", [("chairDiningOriental", [("chairdiningoriental_wood_darkwood", "wood")])], (3.5, 15.5, 0.0), (0, 0, 0, 1)))
        self.assertEqual(got[:3], ("chairdiningoriental", {"wood": "chairdiningoriental_wood_darkwood"}, (3.5, 15.5, 0.0)))
        self.assertEqual(studio.lot_object_record(rec16("windowtwotilewideloft", [], (15.5, 10.5, 3.0), (0, 0, 0, 1), ver=15))[2], (15.5, 10.5, 3.0))
        self.assertTrue(studio.LOT_OBJ_SKIP.match("") and studio.LOT_OBJ_SKIP.match("null"), "nameless records are helpers, not custom things")
        x, y, z = studio._qturn((0, 0, math.sin(math.pi / 4), math.cos(math.pi / 4)), (1, 0, 0))   # (a quarter turn about up)
        self.assertAlmostEqual(x, 0, 6); self.assertAlmostEqual(y, 1, 6); self.assertAlmostEqual(z, 0, 6)
        self.assertEqual(studio._lot_ref({"id": 3, "where": "front", "things": True})["things"], True)
        self.assertNotIn("things", studio._lot_ref({"id": 3, "where": "front"}))

    def test_things_in_another_things_slot(self):
        # (Phase 3.5, research E5) a lamp on an end table is saved at (0, 0, 0); its state record names the table
        # (field 2) and the slot (field 3), found by its own id at field 11 with its lead tile's id at field 19
        def s7(t):
            return bytes([len(t)]) + t.encode()
        def rec(model, pos, q):
            body = struct.pack("<II", 0xFA1C39F7, 17) + s7("cObject") + s7(model) + struct.pack("<I", 1) + s7(model)
            return bytes(64) + body + struct.pack("<II", 12, 0) + struct.pack("<7f", *pos, *q) + bytes(8)
        def state(iid, cont, slot, pad=146):
            f = [0] * 48
            f[2], f[3], f[11], f[19] = cont, slot, iid, iid
            return bytes(pad) + struct.pack("<48h", *f)
        class Pkg:
            def __init__(self, parts):
                self.entries = [(t, 0, i, 0, n, 0) for n, (t, i, _) in enumerate(parts)]
                self._d = [d for _, _, d in parts]
            def of_type(self, t):
                return [e for e in self.entries if e[0] == t]
            def data(self, e):
                return self._d[e[4]]
        class Planner:
            def object_nodes(self, model):
                return {"slot_table_std_0": {"at": (0.1, 0.0, 0.8), "turn": (0, 0, 0, 1)}, "route_table_std_0_n": {"at": (0, 1, 0), "turn": (0, 0, 0, 1)}} if model == "tableend" else {}
        turn = (0, 0, math.sin(math.pi / 4), math.cos(math.pi / 4))   # (the table turned a quarter about up)
        self.assertEqual(studio.lot_state_slot(state(7, 3, 0), 7), (3, 0))
        self.assertEqual(studio.lot_state_slot(state(7, 0, -1, pad=140), 7), (0, -1))
        self.assertIsNone(studio.lot_state_slot(bytes(200), 7))
        pkg = Pkg([(0xFA1C39F7, 3, rec("tableEnd", (5.5, 6.5, 0.0), turn)), (0xFA1C39F7, 7, rec("lightingTable", (0, 0, 0), (0, 0, 0, 1))),
                   (0xFA1C39F7, 9, rec("lightingTable", (0, 0, 0), (0, 0, 0, 1))), (0xFA1C39F7, 11, rec("tableEnd", (1.5, 1.5, 0.0), (0, 0, 0, 1))),
                   (0x584F424A, 3, state(3, 0, -1)), (0x584F424A, 7, state(7, 3, 0)), (0x584F424A, 9, state(9, 3, 4)), (0x584D544F, 11, state(11, 0, -1))])
        got = studio.lot_slotted(Planner(), pkg)
        (x, y, z), q = got[1]
        self.assertAlmostEqual(x, 5.5, 5); self.assertAlmostEqual(y, 6.6, 5); self.assertAlmostEqual(z, 0.8, 5)   # (its slot node, turned with the table)
        self.assertAlmostEqual(q[2], turn[2], 5)
        self.assertIsNone(got[2], "a slot with no node and no lot-space place is left out, not drawn at the lot's corner")
        self.assertEqual(set(got), {1, 2}, "things on the floor keep their own place")
        self.assertEqual(studio.lot_slotted(Planner(), Pkg([(0xFA1C39F7, 7, rec("x", (0, 0, 0), (0, 0, 0, 1))), (0x584F424A, 7, state(7, 7, 0))])), {}, "its own container: damaged")
        self.assertEqual(studio._slot_node(Planner(), "countervaluenodrawer", 4)["at"], (0.0, 0.0, 0.0))   # (under the counter)
        self.assertIsNone(studio._lot_record_tail(rec("x", (0, 0, 0), (0, 0, 0, 1))))
        # (13d-13f) the spot, floor, walls, floors shown and things taken off, kept with the scene
        ref = studio._lot_ref({"id": 3, "at": [12.5, 4], "level": 2, "walls": "cut", "top": 2, "gone": [9, 4, 9]})
        self.assertEqual((ref["at"], ref["level"], ref["walls"], ref["top"], ref["gone"]), ([12.5, 4.0], 2, "cut", 2, [4, 9]))
        self.assertEqual(set(studio._lot_ref({"id": 3, "level": 0, "top": 0, "walls": "", "gone": []})), {"id", "name", "where", "turn"})
        for bad in ({"at": [1]}, {"at": "1,2"}, {"at": [1, float("nan")]}, {"level": 99}, {"level": True}, {"walls": "glass"},
                    {"gone": [-1]}, {"gone": ["1"]}, {"gone": list(range(studio.LOT_GONE_MAX + 1))}, {"top": 1.5}):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    studio._lot_ref(dict({"id": 3}, **bad))
        q = lambda **kw: {k: [v] for k, v in kw.items()}
        self.assertEqual(studio._lot_query(q(at="3.5,-2", level="2", gone="4,7")), ((3.5, -2.0), 2, (4, 7)))
        self.assertEqual(studio._lot_query({}), (None, None, ()))
        for bad in (q(at="3"), q(at="x,1"), q(at="inf,1"), q(level="0"), q(level="2.5"), q(gone="1,-2"), q(gone="a")):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    studio._lot_query(bad)
        # (13e) which pieces Sims can use, and a turn about up
        self.assertEqual([studio.lot_thing_key(m) for m in ("sofaclub", "chairdiningdiner", "chairlivingsocialite", "beddoublecountry", "fridgecheap")],
                         ["sofa", "diningchair", "armchair", "doublebed", ""])
        self.assertAlmostEqual(studio._yaw((0, 0, math.sin(0.3), math.cos(0.3))), 0.6, 6)

    def test_custom_content_on_lots(self):
        """(1.05) a lot's custom things and coverings: Downloads' object parts over the game's, and its floors, walls,
        fences and roofs by GUID; a package of clothes only is never read past its index, and with nothing for lots
        in Downloads the planner itself draws the lot, as before."""
        import face3d
        from helpers import package

        def named(name, body=b""):   # (a scene-graph resource as _sgname reads its name)
            return b"\x0bcSGResource" + bytes(8) + bytes([len(name)]) + name.encode() + body

        def xml(**kv):
            return ("<cGZPropertySetString>" + "".join('<AnyString key="%s" type="0x0b8bea18">%s</AnyString>' % kv_ for kv_ in kv.items())
                    + "</cGZPropertySetString>").encode()

        def binary_set(*items):   # (magic, u16 version, u32 count, then each: type, key, value)
            out = b"\xe0\x50\xe7\xcb" + struct.pack("<HI", 2, len(items))
            for key, typ, v in items:
                out += struct.pack("<2I", typ, len(key)) + key.encode() + (bytes([v]) if typ == 0xCBA908E1 else struct.pack("<I", v))
            return out
        dl = os.path.join(self.tmp, "game", "Downloads")
        game = package(os.path.join(self.tmp, "game", "objects01.package"), [(face3d.T_SHPE, 1, 1, named("sofaclub_shpe"), False)])
        obj = package(os.path.join(dl, "lamp.package"), [
            (face3d.T_OBJD, 0x1C050000, 1, b"objd", False),
            (face3d.T_SHPE, 0x1C050000, 2, named("##0x1c050000!mylamp_shpe"), False),
            (face3d.T_TXMT, 0x1C050000, 3, named("mylamp_shade_txmt"), False),
            (face3d.T_TXTR, 0x1C050000, 4, named("mylamp_shade_txtr"), False),
            (face3d.T_SHPE, 0x1C050000, 5, named("sofaclub_shpe", b"replaced"), False)])
        cover = package(os.path.join(dl, "floors.package"), [
            (0xCCA8E925, 0x1C050000, 1, xml(guid="305419896", material="##0x1c050000!floor_mymarble", type="floor"), False),
            (0xCCA8E925, 0x1C050000, 2, xml(guid="12", material="wall_mystripes", type="wall"), False),
            (0xACA8EA06, 0x1C050000, 3, xml(guid="77", type="roof", texturetop="##0x1c050000!roof-myslate"), False),
            (0x2CB230B8, 0x1C050000, 4, xml(guid="78", post="mypost", rail="##0x1c050000!myrail", diagrail="mydiag", maywalkover="1"), False),
            (0x2CB230B8, 0x1C050000, 7, binary_set(("guid", 0xEB61E4F7, 80), ("maywalkover", 0xCBA908E1, 1)), False),   # (r63: binary,
            (0x2CB230B8, 0x1C050000, 8, binary_set(("guid", 0xEB61E4F7, 81)), False),   # as SimPE clones are; no key: blocks)
            (0xCCA8E925, 0x1C050000, 5, xml(guid="not a number", material="floor_x"), False),
            (0xCCA8E925, 0x1C050000, 6, xml(guid="79", material="bad name!"), False)])
        clothes = package(os.path.join(dl, "dress.package"), [(face3d.T_TXTR, 0x1C050000, 1, named("dress_txtr"), False)])

        class Install:
            def __init__(self, pkgs, cc_from):
                self.idx, self.asked = {"pkgs": pkgs, "cc_from": cc_from}, []

            def ready(self, folder):
                self.asked.append(folder)

        class Planner:
            def __init__(self, pkgs, cc_from):
                self.install = Install(pkgs, cc_from)

            def _objects(self):
                return {"shpe": {"sofaclub_shpe": (game, 0, 0, 0)}, "txtr": {"sofaclub_txtr": (game, 0, 0, 0)}}

            def _obj_res(self, kind, name):
                return b"game:" + name.encode()

            @staticmethod
            def _tid(kind, name, *a):
                return "%s-%s" % (kind, name)
        pl = Planner([game, obj, cover, clothes], 1)
        reads = []
        real = face3d._read_from
        with mock.patch.object(face3d, "_read_from", side_effect=lambda f, off, *a, **k: reads.append(os.fstat(f.fileno()).st_size) or real(f, off, *a, **k)):
            view = studio.lot_planner(pl, dl)
        self.assertEqual(pl.install.asked, [dl])
        self.assertIsInstance(view, studio._LotView)
        self.assertTrue(reads and os.path.getsize(clothes) not in reads, "clothes are left unread")
        objs = view._objects()
        self.assertEqual(objs["shpe"]["mylamp_shpe"][0], obj)
        self.assertEqual(objs["shpe"]["sofaclub_shpe"][0], obj)   # (Downloads' over the game's, as the game loads them)
        self.assertEqual(objs["txtr"]["sofaclub_txtr"][0], game)
        self.assertIn(b"cSGResource", view._obj_res("txmt", "##0x1c050000!mylamp_shade_txmt"))   # (looked up bare)
        self.assertEqual(view._obj_res("gmdc", "other_gmdc"), b"game:other_gmdc")
        self.assertEqual((view._tid("ob", "mylamp_shade"), view._tid("ob", "sofaclub")), ("cob-mylamp_shade", "ob-sofaclub"))
        self.assertEqual(view.cc_cat, {"floormats": {"12345678": "floor_mymarble", "c": "wall_mystripes"}, "roofs": {77: "roof-myslate"},
                                       "fences": {78: ("mypost", "myrail", "mydiag")}, "walkover": {78: True, 80: True, 81: False}})
        self.assertIs(studio._cache(view), studio._cache(pl))   # (the Studio's lists are the planner's own)
        self.assertIs(studio.lot_planner(pl), view)   # (once per reading of the install)
        with mock.patch.object(studio, "_lot_catalogue", return_value={"_roofs": {1: "roof-manor", 77: "x"}, "_fences": {2: ("p", "r", "d")}}):
            self.assertEqual(studio.roof_patterns(view), {1: "roof-manor", 77: "roof-myslate"})
            self.assertEqual(studio.fence_models(view), {2: ("p", "r", "d"), 78: ("mypost", "myrail", "mydiag")})
            self.assertEqual(studio.roof_patterns(pl), {1: "roof-manor", 77: "x"})
        # (nothing for lots in Downloads, or no index yet: the planner itself)
        only_clothes = Planner([game, clothes], 1)
        self.assertIs(studio.lot_planner(only_clothes, dl), only_clothes)
        none = Planner([game], 1)
        none.install.idx = None
        self.assertIs(studio.lot_planner(none, dl), none)
        self.assertEqual(studio._hood_downloads(os.path.join(self.tmp, "game", "Neighborhoods", "N001")), dl)

    def test_walking_round_a_lot(self):
        # (13d) each floor's height from the lot's c3DArray (instance 1): level 0 a basement, 1 the ground, 3 m a floor
        import struct as st
        from helpers import package
        w, h, dep = 3, 4, 4
        vals = [(L - 1) * 3.0 + 4.5 + 0.1 * x for L in range(dep) for x in range(w) for y in range(h)]
        arr = bytes(64) + st.pack("<II", 0x2A51171B, 1) + b"\x08c3DArray" + st.pack("<3I", w, h, dep) + st.pack("<%df" % len(vals), *vals)
        path = os.path.join(self.tmp, "lv.package")
        package(path, [(0x2A51171B, 0xFFFFFFFF, 1, arr, False), (0x2A51171B, 0xFFFFFFFF, 0, b"other", False)])
        from dbpf import Package
        lv = studio.lot_levels(Package(path))
        self.assertEqual(lv[:3], (3, 4, 4))
        self.assertAlmostEqual(studio._level_at(lv, 1, 0, 0), 4.5, 5)
        self.assertAlmostEqual(studio._level_at(lv, 2, 1.5, 2), 7.65, 5)   # (between corners, in proportion)
        self.assertAlmostEqual(studio._level_at(lv, 1, 99, -5), 4.7, 5)   # (past the edge: the edge's)
        self.assertIsNone(studio._level_at(lv, 4, 0, 0))
        for bad in (st.pack("<3I", 1, 4, 4), st.pack("<3I", 3, 4, 99), st.pack("<3I", 3, 4, 4) + bytes(8)):
            package(path, [(0x2A51171B, 0xFFFFFFFF, 1, bytes(64) + b"\x08c3DArray" + bad, False)])
            self.assertIsNone(studio.lot_levels(Package(path)))
        package(path, [(0x2A51171B, 0xFFFFFFFF, 1, arr.replace(st.pack("<f", 4.5), st.pack("<f", float("nan")), 1), False)])
        self.assertIsNone(studio.lot_levels(Package(path)))
        # a lot with two floors built: the first floor offered, and the scene stood on it
        import hoodmap
        from helpers import txtr
        from test_lots_above import gmdc, quad
        hood = os.path.join(self.tmp, "N001")
        ground = lambda x, y: (x / 64, 1 - y / 64)
        wall = [[((5, 10, 4.5), (0, 1)), ((15, 10, 4.5), (1, 1)), ((15, 10, 10.5), (1, 0))], [((5, 10, 4.5), (0, 1)), ((15, 10, 10.5), (1, 0)), ((5, 10, 10.5), (0, 0))]]
        flat = [4.5 + 3.0 * (L - 1) for L in range(5) for x in range(21) for y in range(21)]
        levels = bytes(64) + st.pack("<II", 0x2A51171B, 1) + b"\x08c3DArray" + st.pack("<3I", 21, 21, 5) + st.pack("<%df" % len(flat), *flat)
        package(os.path.join(hood, "Lots", "N001_Lot7.package"), [
            (hoodmap.T_GMDC, 0xFFFFFFFF, 1, gmdc([("terrain", quad(0, 0, 20, 20, 4.5, ground)), ("walls_0", wall)]), True),
            (hoodmap.T_TXTR, 0xFFFFFFFF, 2, txtr("n001_lot7!terrain_txtr", 8, 8, (0, 0, 0, 0)), False),
            (hoodmap.T_TXTR, 0xFFFFFFFF, 3, txtr("n001_lot7!walls_0_txtr", 8, 8, (0, 0, 200, 255)), False),
            (0x2A51171B, 0xFFFFFFFF, 1, levels, False)])
        class Planner:
            pngs = {}
            def _png(self, key, maker):
                self.pngs.setdefault(key, maker())
                return self.pngs[key]
        got = studio.lot_stage(Planner(), hood, 7, "inside")
        self.assertEqual(got["lot"]["floors"], [[1, 0.0], [2, 3.0]])   # (the third floor's above every wall: not offered)
        up = studio.lot_stage(Planner(), hood, 7, "inside", level=2)
        self.assertEqual((up["lot"]["level"], up["lot"]["floors"]), (2, [[1, -3.0], [2, 0.0]]))
        def pts(part):
            return st.unpack("<%df" % (part["mesh"]["n"] * 3), base64.b64decode(part["mesh"]["pos"]))
        self.assertEqual(min(pts(up["body"]["parts"][0])[2::3]), -3.0)   # (the ground 3 m below the first floor)
        # a house on a foundation (0.75 m up): among its buildings, the scene stands on its floor unless asked
        found = [4.5 + (0.75 if L == 2 else 3.0 * (L - 1) if L < 2 else 0.75 + 3.0 * (L - 2)) for L in range(5) for x in range(21) for y in range(21)]
        package(os.path.join(hood, "Lots", "N001_Lot7.package"), [
            (hoodmap.T_GMDC, 0xFFFFFFFF, 1, gmdc([("terrain", quad(0, 0, 20, 20, 4.5, ground)), ("walls_0", wall)]), True),
            (hoodmap.T_TXTR, 0xFFFFFFFF, 2, txtr("n001_lot7!terrain_txtr", 8, 8, (0, 0, 0, 0)), False),
            (hoodmap.T_TXTR, 0xFFFFFFFF, 3, txtr("n001_lot7!walls_0_txtr", 8, 8, (0, 0, 200, 255)), False),
            (0x2A51171B, 0xFFFFFFFF, 1, bytes(64) + st.pack("<II", 0x2A51171B, 1) + b"\x08c3DArray" + st.pack("<3I", 21, 21, 5) + st.pack("<%df" % len(found), *found), False)])
        on = studio.lot_stage(Planner(), hood, 7, "inside")
        self.assertEqual((on["lot"]["level"], on["lot"]["floors"], on["lot"]["found"]), (2, [[1, -0.75], [2, 0.0], [3, 3.0]], 1))
        self.assertNotIn("found", got["lot"])   # (no foundation: floors named from the ground)
        self.assertEqual(studio.lot_stage(Planner(), hood, 7, "inside", level=1)["lot"]["level"], 1)
        # (1089) the drawn ground lower than the lot's own under the house, as at 1 Tesla Court: stood on the floor, not so much above that ground
        with mock.patch.object(studio, "_height_at", lambda _t, _x, _y: 3.0):
            low, out = (studio.lot_stage(Planner(), hood, 7, "inside", level=k) for k in (None, 1))
        self.assertEqual((low["lot"]["floors"], out["lot"]["floors"]), ([[1, -2.25], [2, 0.0], [3, 3.0]], [[1, 0.0], [2, 2.25], [3, 5.25]]))
        self.assertAlmostEqual(min(pts(low["body"]["parts"][1])[2::3]), -0.75, 5)   # (its walls start at the ground, 0.75 m under the floor)
        # its floor tiles (instance 0: four numbers a tile) and their names (cStringMap 14): the first floor only over
        # x 8-11, y 2-5; the scene's spot (10, 7) has none there, so asked for it: the ground, or with near its nearest tile
        tiles = [0] * (20 * 20 * 5 * 4)
        for x in range(8, 12):
            for y in range(2, 6):
                k = ((3 * 20 + x) * 20 + y) * 4
                tiles[k:k + 4] = [2, 2, 2, 0]
        for x in range(0, 20):
            for y in range(0, 20):
                k = ((2 * 20 + x) * 20 + y) * 4
                tiles[k:k + 4] = [1, 1, 1, 1]
        smap = bytes(64) + b"\x0acStringMap" + st.pack("<I", 2) + b"\x08" + b"8cc25f32" + st.pack("<HI", 1, 400) + b"\x0bfloor_wood1" + st.pack("<HI", 2, 16)
        package(os.path.join(hood, "Lots", "N001_Lot7.package"), [
            (hoodmap.T_GMDC, 0xFFFFFFFF, 1, gmdc([("terrain", quad(0, 0, 20, 20, 4.5, ground)), ("walls_0", wall)]), True),
            (hoodmap.T_TXTR, 0xFFFFFFFF, 2, txtr("n001_lot7!terrain_txtr", 8, 8, (0, 0, 0, 0)), False),
            (hoodmap.T_TXTR, 0xFFFFFFFF, 3, txtr("n001_lot7!walls_0_txtr", 8, 8, (0, 0, 200, 255)), False),
            (0x2A51171B, 0xFFFFFFFF, 0, bytes(64) + b"\x08c3DArray" + st.pack("<3I", 20, 20, 5) + st.pack("<%dH" % len(tiles), *tiles), False),
            (0x2A51171B, 0xFFFFFFFF, 1, bytes(64) + st.pack("<II", 0x2A51171B, 1) + b"\x08c3DArray" + st.pack("<3I", 21, 21, 5) + st.pack("<%df" % len(found), *found), False),
            (0xCAC4FC40, 0xFFFFFFFF, 0xE, smap, False), (0xCAC4FC40, 0xFFFFFFFF, 0xD, bytes(64) + b"\x0acStringMap" + st.pack("<I", 0), False)])
        p7 = Package(os.path.join(hood, "Lots", "N001_Lot7.package"))
        self.assertEqual(studio.lot_tiles(p7)[:3], (20, 20, 5))
        self.assertEqual(studio._string_map(p7.data(next(e for e in p7.of_type(0xCAC4FC40) if e[2] == 0xE))), {1: "8cc25f32", 2: "floor_wood1"})
        self.assertEqual(studio._string_map(b"cStringMap" + st.pack("<I", 3) + b"\x05ab"), {})   # (cut short: none)
        self.assertEqual(studio.lot_stage(Planner(), hood, 7, "inside", level=3)["lot"]["level"], 2)   # (no tile there: the house's own floor)
        near = studio.lot_stage(Planner(), hood, 7, "inside", level=3, near=True)["lot"]
        self.assertEqual((near["level"], near["spot"]), (3, [10.5, 5.5]))   # (the nearest tile's middle)
        self.assertNotIn("bare", near)
        # (1179: 13 Dead End Lane: walls up past the last floor laid, so that floor has no nearest tile. It said the lot has no model)
        lid = studio.lot_tiles(p7)
        with mock.patch.object(studio, "lot_tiles", lambda _p: (*lid[:3], bytes(3 * 20 * 20 * 4) + bytes(2 * 20 * 20 * 4))):
            none = studio.lot_stage(Planner(), hood, 7, "inside", level=3, near=True)["lot"]
        self.assertEqual((none["level"], none["bare"]), (2, [3]))
        # (1210) a foundation under x 8 to 12, y 2 to 6 alone and no floor laid on it: its Ground floor is still offered, and gone to from outside
        part = [v if L != 2 or 8 <= x <= 12 and 2 <= y <= 6 else 4.5 for v, (L, x, y) in zip(found, ((L, x, y) for L in range(5) for x in range(21) for y in range(21)))]
        lv7 = studio.lot_levels(p7)
        with mock.patch.object(studio, "lot_tiles", lambda _p: (*lid[:3], bytes(5 * 20 * 20 * 4))), mock.patch.object(studio, "lot_levels", lambda _p: (*lv7[:3], tuple(part))):
            out = studio.lot_stage(Planner(), hood, 7, "inside", at=(15.5, 15.5), level=1)["lot"]
            onto = studio.lot_stage(Planner(), hood, 7, "inside", at=(15.5, 15.5), level=2, near=True)["lot"]
        self.assertNotIn(2, out.get("bare", []), "the Ground floor stays in Stand on")
        self.assertEqual((onto["level"], onto["spot"]), (2, [11.5, 5.5]))
        # laid with the game's materials: a GUID through the catalogue, a name as it is; one with no picture left out
        with mock.patch.object(studio, "floor_materials", return_value={"8cc25f32": "floor_slate01"}),                 mock.patch.object(studio, "_material_tex", side_effect=lambda pl, n: {"floor_slate01": "t-slate", "floor_wood1": "t-wood"}.get(n)):
            parts = studio.lot_floor_parts(Planner(), p7, studio.lot_levels(p7), (0, 20, 0, 20), lambda X, Y, Z: (X, Y, Z))
            # (1.05: the wood tiles' fourth quarter, the y-1 one, has no covering: three triangles a tile, 9 corners)
            self.assertEqual(sorted((pt["tex"], pt["mesh"]["n"], pt["mesh"]["floor"]) for pt in parts), [("t-slate", 1600, 1), ("t-wood", 144, 1)])
            wood = next(pt for pt in parts if pt["tex"] == "t-wood")
            self.assertEqual(sorted(set(pts(wood)[2::3])), [4.5 + 0.75 + 3.0])   # (on the first floor's corners)
            P = pts(wood)
            for t in range(0, len(P) // 3, 3):   # (each quarter: two corners of the tile, then its middle)
                (ax, ay), (bx, by), (mx, my) = [(P[3 * (t + i)], P[3 * (t + i) + 1]) for i in range(3)]
                self.assertEqual((mx % 1, my % 1), (0.5, 0.5))
                self.assertFalse(ay == by == my - 0.5, "the y-1 quarter is left bare")
            self.assertEqual(sorted(set(pts(next(pt for pt in parts if pt["tex"] == "t-slate"))[2::3])), [4.5 + 0.75])
            self.assertEqual(studio.lot_floor_parts(Planner(), p7, studio.lot_levels(p7), (9, 10, 0, 20), lambda X, Y, Z: (X, Y, Z))[0]["mesh"]["n"], 80)   # (only the lot's own ground)
        with mock.patch.object(studio, "floor_materials", return_value={}), mock.patch.object(studio, "_material_tex", return_value=None):
            self.assertEqual(studio.lot_floor_parts(Planner(), p7, studio.lot_levels(p7), (0, 20, 0, 20), lambda X, Y, Z: (X, Y, Z)), [])

    def test_things_taken_off_a_lot(self):
        # (13e, 13f) the things on a lot listed where they stand, those taken off left out, and one as a scene piece
        def s7(t):
            return bytes([len(t)]) + t.encode()
        def rec(model, pos, q):
            body = struct.pack("<II", 0xFA1C39F7, 17) + s7("cObject") + s7(model) + struct.pack("<I", 0) + struct.pack("<II", 12, 0)
            return bytes(64) + body + struct.pack("<7f", *pos, *q) + bytes(40)
        import hoodmap
        from helpers import package, txtr
        from test_lots_above import gmdc, quad
        hood = os.path.join(self.tmp, "N001")
        ground = lambda x, y: (x / 64, 1 - y / 64)
        yaw = (0, 0, math.sin(math.pi / 4), math.cos(math.pi / 4))   # (a quarter turn)
        package(os.path.join(hood, "Lots", "N001_Lot7.package"), [
            (hoodmap.T_GMDC, 0xFFFFFFFF, 1, gmdc([("terrain", quad(0, 0, 20, 20, 4.5, ground))]), True),
            (hoodmap.T_TXTR, 0xFFFFFFFF, 2, txtr("n001_lot7!terrain_txtr", 8, 8, (0, 0, 0, 0)), False),
            (0xFA1C39F7, 0xFFFFFFFF, 10, rec("sofaclub", (12.0, 8.0, 4.5), yaw), False),
            (0xFA1C39F7, 0xFFFFFFFF, 11, rec("lightingcontroller", (1.0, 1.0, 4.5), (0, 0, 0, 1)), False),
            (0xFA1C39F7, 0xFFFFFFFF, 12, rec("vaseglass", (10.0, 10.0, 5.5), (0, 0, 0, 1)), False)])
        piece = ("t1", False, 0, [(1.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0)], [(0, 0)] * 3, [(0, 1, 2)], [(0.0, 0.0, 1.0)] * 3)
        class Planner:
            pngs = {}
            def _png(self, key, maker):
                self.pngs.setdefault(key, maker())
                return self.pngs[key]
            def _objects(self):
                return {"shpe": {"sofaclub_x_shpe": 1, "vaseglass_x_shpe": 1, "lightingcontroller_x_shpe": 1}}
            def status(self):
                return "ready"
            def object_stage(self, key, model):
                return {"slots": [[0.5, 0.2, 0.4, 0.0]], "use": "sit"} if (key, model) == ("sofa", "sofaclub") else None
        with mock.patch.object(studio, "_object_pieces", lambda planner, model, mats, lit=False: [piece]), \
                mock.patch.object(studio, "object_models", lambda planner, key: [["sofaclub", "Club"]] if key == "sofa" else []):
            got = studio.lot_stage(Planner(), hood, 7, "middle", objects=True)
            things = got["things"]
            self.assertEqual([t[:3] for t in things], [[0, "sofaclub", "sofa"], [2, "vaseglass", ""]])   # (record numbers; the controller is a hidden helper)
            self.assertEqual(things[0][4:7], [-2.0, 2.0, 0.0])   # (half turned about the spot at 10, 10)
            self.assertAlmostEqual(things[0][7], math.pi / 2 + math.pi, 4)
            self.assertEqual(things[1][6], 1.0)   # (a metre above the floor)
            self.assertEqual(got["lot"]["things"]["drawn"], 2)
            less = studio.lot_stage(Planner(), hood, 7, "middle", objects=True, gone=(0,))
            self.assertEqual([t[0] for t in less["things"]], [2])
            self.assertEqual((less["lot"]["off"], "off" in got["lot"]), ({0: 0.0}, False))   # (1112: how high it stood, for a scene that has it wrong)
            # the sofa as a scene piece: its own space (its turn taken off, the page's place turns it), its seats
            sofa = studio.lot_thing(Planner(), hood, 7, 0, 0.25)
            self.assertEqual((sofa["item"], sofa["use"], sofa["slots"]), ("sofa", "sit", [[0.5, 0.2, 0.65, 0.0]]))
            p = struct.unpack("<9f", base64.b64decode(sofa["body"]["parts"][0]["mesh"]["pos"]))
            for a, b in zip(p, (1, 0, 0.25, 0, 0, 0.25, 0, 0, 1.25)):
                self.assertAlmostEqual(a, b, 5)
            vase = studio.lot_thing(Planner(), hood, 7, 2)
            self.assertEqual((vase["item"], vase["slots"], vase["use"]), ("thing", [], ""))
            for n in (1, 3, -1):   # (a hidden helper, past the end)
                self.assertIsNone(studio.lot_thing(Planner(), hood, 7, n))
            # (2312) a finish that runs on past its picture is laid again, on the lot and as a scene piece, unless its material says not
            for clamped, want in ((set(), 1), ({"t1"}, None)):
                pl = Planner()
                pl._clamped = clamped
                with mock.patch.object(studio, "_object_pieces", lambda planner, model, mats, lit=False: [(*piece[:4], [(0, 0), (2.6, 0), (0, 1)], *piece[5:])]):
                    for stage in (studio.lot_thing(pl, hood, 7, 0), studio.lot_stage(pl, hood, 7, "middle", objects=True)):
                        self.assertEqual([p["mesh"].get("repeat") for p in stage["body"]["parts"] if p["tex"] == "t1"], [want])
            self.assertEqual([p["mesh"].get("repeat") for p in sofa["body"]["parts"]], [None])
            self.assertIsNone(studio.lot_thing(Planner(), hood, 99, 0))

    def test_doors_and_fans_moving_on_a_lot(self):
        # (1.05, C) a lot's door and fan moving with the game's clips: their moving meshes bound to bones, each move's
        # frames in the scene, a door's side and swing, and the second record of a doorway left out
        def s7(t):
            return bytes([len(t)]) + t.encode()
        def rec(model, pos, q):
            body = struct.pack("<II", 0xFA1C39F7, 17) + s7("cObject") + s7(model) + struct.pack("<I", 0) + struct.pack("<II", 12, 0)
            return bytes(64) + body + struct.pack("<7f", *pos, *q) + bytes(40)
        import face3d
        import hoodmap
        from helpers import txtr
        from test_lots_above import gmdc, quad
        hood = os.path.join(self.tmp, "N001")
        half = (0, 0, 1.0, 0.0)   # (a half turn about up)
        package(os.path.join(hood, "Lots", "N001_Lot7.package"), [
            (hoodmap.T_GMDC, 0xFFFFFFFF, 1, gmdc([("terrain", quad(0, 0, 20, 20, 4.5, lambda x, y: (x / 64, 1 - y / 64)))]), True),
            (hoodmap.T_TXTR, 0xFFFFFFFF, 2, txtr("n001_lot7!terrain_txtr", 8, 8, (0, 0, 0, 0)), False),
            (0xFA1C39F7, 0xFFFFFFFF, 10, rec("doorvalue", (12.0, 8.0, 4.5), (0, 0, 0, 1)), False),
            (0xFA1C39F7, 0xFFFFFFFF, 11, rec("doorvalue", (12.0, 9.0, 4.5), half), False),   # (the doorway's other record)
            (0xFA1C39F7, 0xFFFFFFFF, 12, rec("ceilingfan", (8.0, 8.0, 7.0), (0, 0, 0, 1)), False)])
        tri = [(0, 1, 2)]
        leaf = ("t-leaf", False, 0, [(-0.4, 0.5, 0.0), (0.4, 0.5, 0.0), (0.4, 0.5, 2.0)], [(0, 0)] * 3, tri, [(0.0, 1.0, 0.0)] * 3)
        frame = ("t-frame", False, 0, [(-0.5, 0.5, 0.0), (0.5, 0.5, 0.0), (0.5, 0.5, 2.0)], [(0, 0)] * 3, tri, [(0.0, 1.0, 0.0)] * 3)
        blades = ("t-fan", False, 0, [(0.0, 0.0, 0.0), (0.5, 0.0, 0.0), (0.0, 0.5, 0.0)], [(0, 0)] * 3, tri, [(0.0, 0.0, 1.0)] * 3)
        door_nodes = {"slot_door_0": {"at": (0.0, 0.5, 0.0)}, "route_door_0_n": {"at": (0.0, 1.0, 0.0)},
                      "route_door_0_s": {"at": (0.0, 0.0, 0.0)}, "r_door_rot": {"at": (-0.4, 0.5, 0.0)}, "r_door_n": {"at": (-0.4, 0.5, 0.0)}}
        nodes = {"doorvalue": door_nodes, "ceilingfan": {"fan_rot": {"at": (0.0, 0.0, 0.0)}}}
        qturn = lambda deg: (0.0, 0.0, math.sin(math.radians(deg) / 2), math.cos(math.radians(deg) / 2))
        def track(planner, model, clip):   # (the leaf turned about its hinge at x -0.4: +90 one way, -90 the other)
            if model == "ceilingfan":
                return 4, {"fan_rot": [(qturn(90 * f), (0.0, 0.0, 0.0)) for f in range(4)]}
            sign = 1 if clip.endswith("-cw") else -1
            out = []
            for f in range(3):
                q = qturn(sign * 45 * f)
                r = face3d._qrot(q, (-0.4, 0.5, 0.0))
                out.append((q, (-0.4 - r[0], 0.5 - r[1], 0.0 - r[2])))
            return 3, {"r_door_n": out}
        def node_pieces(planner, model, mats, lit=False):
            return {"r_door_n": [leaf], None: [frame]} if model == "doorvalue" else {"fan_rot": [blades]}
        class Planner:
            pngs = {}
            def _png(self, key, maker):
                self.pngs.setdefault(key, maker())
                return self.pngs[key]
            def _objects(self):
                return {"shpe": {"doorvalue_x_shpe": 1, "ceilingfan_x_shpe": 1}}
            def status(self):
                return "ready"
            def object_nodes(self, model):
                return nodes.get(model, {})
        with mock.patch.object(studio, "_object_pieces", lambda planner, model, mats, lit=False: [leaf, frame] if model == "doorvalue" else [blades]), \
                mock.patch.object(studio, "_node_track", track), mock.patch.object(studio, "_object_node_pieces", node_pieces):
            got = studio.lot_stage(Planner(), hood, 7, "middle", objects=True)
        self.assertEqual([t[:2] for t in got["things"]], [[0, "doorvalue"], [2, "ceilingfan"]])   # (one door for the doorway)
        moves = got["moves"]
        self.assertEqual([(m["n"], m["kind"], m["bones"], [c["frames"] for c in m["clips"]]) for m in moves],
                         [(0, "door", [0], [3, 3]), (2, "loop", [1], [4])])
        door = moves[0]
        self.assertEqual(door["at"], [-2.0, 1.5, 0.0])   # (its slot, half turned about the spot at 10, 10)
        self.assertEqual(door["north"], [-0.0, -1.0, 0.0])   # (its north route spot, turned as the lot is)
        self.assertEqual(door["swing"], [1, -1])   # (cw opens to its north side, ccw to its south)
        # each frame is P D P^-1: the leaf's far corner, placed at rest, lands where the clip puts it, placed
        D = struct.unpack("<%df" % (7 * 3), base64.b64decode(door["clips"][0]["data"]))
        q, t = D[14:18], D[18:21]
        place = lambda x, y, z: (10 - x, 10 - y, z - 4.5)
        rest = place(12.4, 8.5, 4.5)
        w = face3d._qrot(q, rest)
        moved = face3d._qrot(qturn(90), (0.8, 0.0, 0.0))
        for a, b in zip([w[i] + t[i] for i in range(3)], place(12.0 - 0.4 + moved[0], 8.5 + moved[1], 4.5)):
            self.assertAlmostEqual(a, b, 4)
        # the moving meshes carry a rig to their bone; the frame stays with the still parts
        rigged = [pt for pt in got["body"]["parts"] if "rig" in pt["mesh"]]
        self.assertEqual(sorted(pt["tex"] for pt in rigged), ["t-fan", "t-leaf"])
        leafpart = next(pt for pt in rigged if pt["tex"] == "t-leaf")
        self.assertEqual(list(base64.b64decode(leafpart["mesh"]["rig"]["idx"])), [0, 0, 0, 0] * 3)
        self.assertEqual(len(base64.b64decode(next(pt for pt in rigged if pt["tex"] == "t-fan")["mesh"]["rig"]["joints"])), 4 * 7 * 2)
        self.assertNotIn("rig", next(pt for pt in got["body"]["parts"] if pt["tex"] == "t-frame")["mesh"])
        # a two-leaf door, a piece no clip moves, and a lot out of bone numbers keep still
        self.assertEqual(studio.lot_move_kind("door2tilewidemedieval", {"r_door_rot": {}, "l_door_rot": {}}), ("door", list(studio.LOT_DOORS)))
        self.assertEqual(studio.lot_move_kind("doorsliding2tilefusumadiagonal", {"r_door_rot": {}, "l_door_rot": {}}), ("door", ["o-slidingdoordiagonalopen"]))
        # (8.47) the left leaf: the right one's movement mirrored halfway between the hinges, its own hinge staying put
        nodes = {"r_door_rot": {"at": (-0.3, -0.5, 0.0)}, "l_door_rot": {"at": (1.3, -0.5, 0.0)}, "l_door_n": {"at": (1.3, -0.4, 0.0)}}
        h = math.sqrt(0.5)   # (a quarter turn about the right hinge: u -> R u + (h - R h))
        frames, kept = studio._left_track(nodes, (1, {"r_door_rot": [((0.0, 0.0, h, h), (-0.8, -0.2, 0.0))], "r_door_n": [((0.0, 0.0, 0.0, 1.0), (0.1, 0.0, 0.0))]}))
        import face3d
        q, t = kept["l_door_rot"][0]
        self.assertAlmostEqual(q[2], -h)
        for a, b, c in zip(face3d._qrot(q, (1.3, -0.5, 0.0)), t, (1.3, -0.5, 0.0)):
            self.assertAlmostEqual(a + b, c, places=5, msg="the hinge")
        self.assertAlmostEqual(kept["l_door_n"][0][1][0], -0.1, places=6, msg="slid the other way")
        self.assertIsNone(studio.lot_move_kind("sofaclub", {}))
        self.assertEqual(studio.lot_move_kind("ceilingfanmoroccan", {}), ("loop", ["o-ceilingfan-spinlow-loop"]))
        with mock.patch.object(studio, "_node_track", track), mock.patch.object(studio, "_object_node_pieces", node_pieces):
            self.assertIsNone(studio._lot_moving(Planner(), "ceilingfan", {}, False, (0, 0, 0), (0, 0, 0, 1), place, 0, studio.LOT_MOVE_BONES))

    def test_moving_textures(self):
        # (1.05, C) a material's moving texture as the game's says it: a strip of pictures, or slid along
        def props(**kw):
            return {"stdMatTextureCoordAnimMode": kw.pop("mode"), **{"stdMatTextureCoord" + k: v for k, v in kw.items()}}
        cases = [(props(mode="tile", AnimNumTiles="4.000000,1.000000", TileAnimSpeed="10.000000"), {"tile": [4, 1, 10.0]}),
                 (props(mode="transform", TfAnimTransStart="0.000000,0.000000", TfAnimTransEnd="1.000000,0.000000",
                        TfAnimTransSpeed="0.300000", TfAnimTransWaveform="sawtooth"), {"move": [0.0, 0.0, 1.0, 0.0, 0.3, "sawtooth"]}),
                 (props(mode="transform", TfAnimTransSpeed="0.100000"), None),   # (from nowhere to nowhere: still)
                 (props(mode="tile", AnimNumTiles="1.000000,1.000000", TileAnimSpeed="5.000000"), None),
                 (props(mode="tile", AnimNumTiles="x,1", TileAnimSpeed="5"), None),
                 (props(mode="none"), None)]
        for pr, want in cases:
            with mock.patch("face3d._txmt_props", return_value=pr):
                self.assertEqual(studio._uv_anim(b"...stdMatTextureCoordAnimMode..."), want, pr)
        self.assertIsNone(studio._uv_anim(b"no moving texture"))
        self.assertIsNone(studio._uv_anim(None))

    def test_a_lot_at_full_size(self):
        # (0.87) a lot's ground paints, walls, roofs and fences from its own records with the game's textures
        from dbpf import Package
        st = struct
        s1 = lambda x: bytes([len(x)]) + x.encode()
        path = os.path.join(self.tmp, "lot.package")
        guid = 0xAD0F207E   # (a fence's catalogue GUID, kept signed in the wall layer)
        paints = bytes(64) + st.pack("<4I", studio.LOT_PAINTS, 7, 2, 2) + s1("Lottexture-test-01") + st.pack("<I", 2) + s1("terrain-grass-b-paint") + s1("terrain-cover-a-paint")
        blend = lambda w, h, body: bytes(64) + b"\x08c2DArray" + st.pack("<2I", w, h) + bytes(body)
        layer = bytes(64) + b"\x0acWallLayer" + st.pack("<i", 4) + st.pack("<iiHH", 1, 1, 1, studio.NO_PATTERN) + st.pack("<iiHH", 2, 1, 2, studio.NO_PATTERN) \
            + st.pack("<iiHH", 3, guid - (1 << 32), studio.NO_PATTERN, studio.NO_PATTERN) + st.pack("<iiHH", 4, guid - (1 << 32), studio.NO_PATTERN, studio.NO_PATTERN)
        nodes = [(1, 1.0, 1.0, 0), (2, 3.0, 1.0, 0), (3, 3.0, 3.0, 0), (4, 1.0, 2.0, 0), (5, 2.0, 3.0, 0)]
        graph = bytes(64) + b"\x0acWallGraph" + st.pack("<9i", 0, 0, 0, 0, 0, 0, 0, 0, len(nodes)) + b"".join(st.pack("<iffi", *n) for n in nodes) \
            + st.pack("<i", 1) + st.pack("<i", 0) + st.pack("<i", 4) + st.pack("<5i", 1, 1, 0, 2, 0) + st.pack("<5i", 2, 2, 0, 3, 0) \
            + st.pack("<5i", 3, 1, 0, 4, 0) + st.pack("<5i", 4, 4, 0, 5, 0)
        smap = bytes(64) + b"\x0acStringMap" + st.pack("<I", 2) + s1("wall_paint1") + st.pack("<HI", 1, 4) + s1("wall_brick9") + st.pack("<HI", 2, 4)
        roofs = bytes(64) + st.pack("<3I", studio.LOT_ROOFS, 3, 1) + st.pack("<iffiffiiI", 0, 0.0, 0.0, 1, 4.0, 3.0, 0, 0, 77) + bytes(8)
        package(path, [(studio.LOT_PAINTS, 0xFFFFFFFF, 1, paints, False),
                       (studio.LOT_PAINT_MAP, 0xFFFFFFFF, studio.LOT_PAINT_FIRST, blend(3, 2, [1, 2, 3, 4, 5, 6]), False),
                       (studio.LOT_PAINT_MAP, 0xFFFFFFFF, studio.LOT_PAINT_FIRST + 1, blend(3, 2, [0] * 6), False),
                       (studio.LOT_WALL_LAYER, 0xFFFFFFFF, 4, layer, False), (studio.LOT_WALL_LAYER, 0xFFFFFFFF, 5, bytes(64) + b"\x0acWallLayer" + st.pack("<i", 0), False),
                       (studio.LOT_WALL_GRAPH, 0xFFFFFFFF, 5, graph, False), (0xCAC4FC40, 0xFFFFFFFF, studio.LOT_WALL_MAP, smap, False),
                       (studio.LOT_ROOFS, 0xFFFFFFFF, 1, roofs, False)])
        pk = Package(path)
        self.assertEqual(studio.lot_paints(pk), ("lottexture-test-01", ["terrain-grass-b-paint", "terrain-cover-a-paint"]))
        self.assertEqual(studio.lot_paint_map(pk, 0), (3, 2, bytes([1, 2, 3, 4, 5, 6])))
        self.assertIsNone(studio.lot_paint_map(pk, 5))
        self.assertEqual(studio.lot_roofs(pk), [(0.0, 4.0, 0.0, 3.0, 77)])
        lay = studio._wall_layer(pk)
        self.assertEqual(lay[3], (guid - (1 << 32), studio.NO_PATTERN, studio.NO_PATTERN))   # (the biggest layer, not the empty one)
        self.assertEqual(studio._wall_graph(pk, lay), [(1, (1.0, 1.0), (3.0, 1.0), 0), (2, (3.0, 1.0), (3.0, 3.0), 0), (3, (1.0, 1.0), (1.0, 2.0), 0), (4, (1.0, 2.0), (2.0, 3.0), 0)])
        self.assertEqual(studio._wall_graph(pk, {1}), [(1, (1.0, 1.0), (3.0, 1.0), 0)])
        package(path, [(studio.LOT_PAINTS, 0xFFFFFFFF, 1, paints[:-8], False), (studio.LOT_WALL_GRAPH, 0xFFFFFFFF, 5, graph[:120], False)])
        self.assertIsNone(studio.lot_paints(Package(path)))   # (cut short)
        self.assertEqual(studio._wall_graph(Package(path), lay), [])

        class Planner:
            pngs = {}
            def _png(self, key, maker):
                self.pngs.setdefault(key, maker())
                return self.pngs[key]
            def _tid(self, kind, name):
                return "%s-%s" % (kind, name)
        # the ground: the base and the painted layer with its blend as a picture (a row a y); an empty layer left out
        have = {"lottexture-test-01", "lottexture-test-01_detail", "terrain-grass-b-paint", "terrain-cover-a-paint"}
        with mock.patch.object(studio, "_ground_tex", lambda pl, n: "g-" + n if n in have else None):
            base, g = studio.lot_ground(Planner(), pk, "sig")
        self.assertEqual((base, g["detail"], g["paints"], g["map"], g["rep"]), ("g-lottexture-test-01", "g-lottexture-test-01_detail",
                         [["g-terrain-grass-b-paint", None, "sig-p0"]], [3, 2], [1 / 20, 1 / 4]))
        w, h, fmt, px = Planner.pngs["sig-p0"]
        self.assertEqual((w, h, fmt, px[3::4], px[0::4]), (3, 2, 0, bytes([1, 3, 5, 2, 4, 6]), b"\xff" * 6))
        # the walls: 6 m of storey heights; wall 1 (2 m, its first side papered, a door through its first metre) cut
        # round the door; wall 2's left names a pattern with no texture (a foundation's brick): the stand-in's kept
        W = H = 5
        hv = [{0: 0.0, 1: 4.5, 2: 7.5}[L] for L in range(3) for x in range(W) for y in range(H)]
        lv = (W, H, 3, hv)
        door = [(x, y, z) for x in (1.2, 1.8) for y in (0.9, 1.1) for z in (4.5, 6.5)]
        with mock.patch.object(studio, "floor_materials", return_value={}), \
                mock.patch.object(studio, "_material_tex", side_effect=lambda pl, n: {"wall_paint1": "t-paint"}.get(n)):
            parts, drawn = studio.lot_wall_parts(Planner(), pk, lv, lambda X, Y, Z: (X, Y, Z), lambda *n: n, [door])
        self.assertEqual(drawn, [(1.0, 1.0, 3.0, 1.0, 4.5, 7.5)])
        self.assertEqual([(pt["tex"], pt["mesh"]["wall"], pt["mesh"]["repeat"]) for pt in parts], [("t-paint", 1, 1)])
        P = st.unpack("<%df" % (parts[0]["mesh"]["n"] * 3), base64.b64decode(parts[0]["mesh"]["pos"]))
        tri = st.unpack("<%dH" % (len(base64.b64decode(parts[0]["mesh"]["tri"])) // 2), base64.b64decode(parts[0]["mesh"]["tri"]))
        def covers(x, z):   # (a triangle of the papered face over this point: wall 1 runs +x, so its first side is -y)
            for a, b, c in zip(tri[0::3], tri[1::3], tri[2::3]):
                q = [(P[3 * i], P[3 * i + 1], P[3 * i + 2]) for i in (a, b, c)]
                if any(abs(v[1] - (1.0 - studio.LOT_WALL_HALF)) > 1e-4 for v in q):
                    continue
                (x0, _, z0), (x1, _, z1), (x2, _, z2) = q
                d = (x1 - x0) * (z2 - z0) - (x2 - x0) * (z1 - z0)
                if abs(d) < 1e-9:
                    continue
                l1 = ((x - x0) * (z2 - z0) - (x2 - x0) * (z - z0)) / d
                l2 = ((x1 - x0) * (z - z0) - (x - x0) * (z1 - z0)) / d
                if l1 >= -1e-6 and l2 >= -1e-6 and l1 + l2 <= 1 + 1e-6:
                    return True
            return False
        self.assertFalse(covers(1.5, 5.0))   # (the doorway)
        self.assertTrue(covers(1.5, 7.0))    # (above the door)
        self.assertTrue(covers(2.5, 5.0))    # (beside it)
        on = [((1.5, 1.0, 5.0), None), ((2.5, 1.0, 5.0), None), ((2.5, 1.0, 7.0), None)]
        self.assertTrue(studio._on_drawn_wall(drawn, on))
        self.assertFalse(studio._on_drawn_wall(drawn, [((1.5, 1.5, 5.0), None)] + on[1:]))   # (off the wall's line)
        # the fences: the rail along each edge (the diagonal one across a tile), sloped where its ends differ, a post
        # at each corner; a see-through piece apart
        rail = ("t-rail", False, 0, [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 0.0, 1.0)], [(0, 0)] * 3, [(0, 1, 2)], [(0.0, -1.0, 0.0)] * 3)
        post = ("t-post", True, 128, [(0.0, 0.0, 0.0), (0.1, 0.0, 0.0), (0.0, 0.0, 1.2)], [(0, 0)] * 3, [(0, 1, 2)], [(0.0, -1.0, 0.0)] * 3)
        hv2 = [4.5 + (0.5 if (L == 1 and (x, y) == (1, 2)) else 0.0) + 3.0 * (L - 1) if L else 0.0 for L in range(3) for x in range(W) for y in range(H)]
        got = []
        with mock.patch.object(studio, "fence_models", return_value={guid: ("fpost", "frail", "fdiag")}), \
                mock.patch.object(studio, "_object_pieces", lambda pl, model, mats: got.append(model) or ([post] if model == "fpost" else [rail])):
            parts, more, drawn = studio.lot_fence_parts(Planner(), pk, (W, H, 3, hv2), lambda X, Y, Z: (X, Y, Z), lambda *n: n)
        self.assertEqual(sorted(set(got)), ["fdiag", "fpost", "frail"])
        self.assertEqual(len(drawn), 2)
        self.assertEqual(drawn[0][:5], (1.0, 1.0, 1.0, 2.0, 4.5))
        self.assertAlmostEqual(drawn[0][5], 5.0 + 1.0 + 0.05, 5)   # (to the rail's top at its higher end)
        self.assertEqual([pt["tex"] for pt in parts], ["t-rail"])
        R = st.unpack("<%df" % (parts[0]["mesh"]["n"] * 3), base64.b64decode(parts[0]["mesh"]["pos"]))
        self.assertEqual([round(v, 4) for v in R[:9]], [1.0, 1.0, 4.5, 1.0, 2.0, 5.0, 1.0, 2.0, 6.0])   # (along +y, rising 0.5)
        self.assertEqual([round(v, 4) for v in R[9:15]], [1.0, 2.0, 5.0, round(1.0 + 1 / math.sqrt(2), 4), round(2.0 + 1 / math.sqrt(2), 4), round(5.0 - 0.5 / math.sqrt(2), 4)])   # (the diagonal, made 1.41 long: a metre of it goes 0.71 of the way down)
        self.assertEqual(len(more), 1)
        self.assertEqual((more[0]["tex"], more[0]["mesh"]["n"], more[0]["mesh"]["tested"]), ("t-post", 9, [[0, 9, 128]]))   # (three corners)
        with mock.patch.object(studio, "fence_models", return_value={}):
            self.assertEqual(studio.lot_fence_parts(Planner(), pk, (W, H, 3, hv2), lambda *p: p, lambda *n: n), ([], [], []))
        # a roof's plain tiles: row 3, column 0 of its 5 x 5 atlas
        class Tex:
            def _load(self, name, want, decode=True, get=None):
                return 10, 10, bytes(v for y in range(10) for x in range(10) for v in (x, y, 0, 255))
        rp = Planner()
        rp.tex = Tex()
        rp._objects = lambda: {"txtr": {"roof-redtile_txtr": 1}}
        rp._obj_res = lambda kind, name: None
        self.assertEqual(studio._roof_tex(rp, "roof-redtile"), "ob-roof-redtile-plain")
        w, h, fmt, px = rp.pngs["ob-roof-redtile-plain"]
        self.assertEqual((w, h, fmt, sorted(set(px[0::4])), sorted(set(px[1::4]))), (2, 2, 0, [0, 1], [6, 7]))
        self.assertIsNone(studio._roof_tex(rp, "roof-none"))

    def test_roof_caps_valleys_and_levels(self):
        # (0.88) roof caps and valleys, walls cut to the roof over them, the catalogue's own scripts and property sets,
        # older roof records, and the level tables read from level -1 whichever level a lot starts from
        from dbpf import Package
        from helpers import package
        st = struct
        # property sets: binary (the base game's catpatterns bundle; cut short, nothing) and XML
        item = lambda typ, key, val: st.pack("<2I", typ, len(key)) + key.encode() + val
        cpf = b"\xe0\x50\xe7\xcb" + st.pack("<HI", 2, 4) + item(0x0B8BEA18, "Post", st.pack("<I", 5) + b"fpost") \
            + item(0xEB61E4F7, "guid", st.pack("<I", 77)) + item(0xCBA908E1, "notInCatalog", b"\x01") + item(0xABC78708, "cost", st.pack("<f", 2.5))
        self.assertEqual(studio._prop_set(cpf), {"post": "fpost", "guid": "77", "notincatalog": "1", "cost": "2.5"})
        self.assertEqual(studio._prop_set(cpf[:20]), {})
        xml = b'<cGZPropertySetString><AnyString key="Post" type="0x0b8bea18">fpost</AnyString><AnyUint32 key="guid">77</AnyUint32>'
        self.assertEqual(studio._prop_set(xml), {"post": "fpost", "guid": "77"})
        # the catalogue scripts: wall patterns' materials and roof pattern 0's top
        scripts = os.path.join(self.tmp, "Game", "Base", "TSData", "Res", "Catalog", "Scripts")
        os.makedirs(scripts)
        with open(os.path.join(scripts, "wallPatterns.txt"), "w") as f:
            f.write('version 1\n\nwallPattern "foundationBrick"\nmaterial "wall_brick_base"\n\nwallPattern "blank"\n   material "wall_wallBoard"\n')
        with open(os.path.join(scripts, "roofPatterns.txt"), "w") as f:
            f.write('roofPattern 0\nrooftop "roof-manor"\n')
        class Bare:
            pass
        with mock.patch("discovery.game_installs", return_value=[]), mock.patch("discovery.game_folders", return_value=[os.path.join(self.tmp, "Game")]):
            self.assertEqual(studio._catalog_scripts(Bare()), {"walls": {"foundationbrick": "wall_brick_base", "blank": "wall_wallboard"}, "roofs": {0: "roof-manor"}})
        # older roof records: 36 bytes (version 1) and 40 (2, with its pitch); the pattern at byte 32 in each
        path = os.path.join(self.tmp, "roofs.package")
        rec = lambda x, g: st.pack("<iffiffiiI", 0, x, 0.0, 1, x + 2.0, 3.0, 0, 0, g)
        for ver, extra in ((1, b""), (2, st.pack("<f", 0.5))):
            package(path, [(studio.LOT_ROOFS, 0xFFFFFFFF, 1, bytes(64) + st.pack("<3I", studio.LOT_ROOFS, ver, 2) + rec(0.0, 5) + extra + rec(4.0, 6) + extra, False)])
            self.assertEqual(studio.lot_roofs(Package(path)), [(0.0, 2.0, 0.0, 3.0, 5), (4.0, 6.0, 0.0, 3.0, 6)])
        # where two triangles cross
        cut = studio._tri_cut([(0, 0, 0), (2, 0, 0), (0, 2, 0)], (0, 0, 1), [(0.5, -1, -1), (0.5, 3, -1), (0.5, 1, 2)], (1, 0, 0))
        self.assertEqual(sorted(tuple(round(v, 6) for v in p) for p in cut), [(0.5, 0.0, 0.0), (0.5, 1.5, 0.0)])
        self.assertIsNone(studio._tri_cut([(0, 0, 0), (2, 0, 0), (0, 2, 0)], (0, 0, 1), [(5, -1, -1), (5, 3, -1), (5, 1, 2)], (1, 0, 0)))
        # caps and valleys: a gable along x (its ridge at y 2), one along y (ridge at x 2) over the same square
        def faces(part, tris):
            out = []
            for P in tris:
                u, v = [P[1][k] - P[0][k] for k in range(3)], [P[2][k] - P[0][k] for k in range(3)]
                n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
                ln = math.sqrt(sum(c * c for c in n))
                n = tuple(c / ln for c in n)
                out.append((part, P, n if n[2] >= 0 else tuple(-c for c in n)))
            return out
        def gable_x(part, lift=0.0, rise=1.0):
            a, b = (lambda x, y: (x, y, 1.0 + lift)), (lambda x, y: (x, y, 1.0 + rise + lift))
            return faces(part, [[a(0, 0), a(4, 0), b(4, 2)], [a(0, 0), b(4, 2), b(0, 2)], [b(0, 2), b(4, 2), a(4, 4)], [b(0, 2), a(4, 4), a(0, 4)]])
        gable_y = faces("rooves_1", [[(0, 0, 1.0), (2, 0, 2.0), (2, 4, 2.0)], [(0, 0, 1.0), (2, 4, 2.0), (0, 4, 1.0)],
                                     [(2, 0, 2.0), (4, 4, 1.0), (2, 4, 2.0)], [(2, 0, 2.0), (4, 0, 1.0), (4, 4, 1.0)]])
        one = studio._roof_lines(gable_x("rooves_0"))
        self.assertEqual([(k, f, a, b) for k, f, (a, b), w in one], [("cap", 1, (0.0, 2.0, 2.0), (4.0, 2.0, 2.0)), ("cap", 2, (0.0, 2.0, 2.0), (4.0, 2.0, 2.0))])
        self.assertLess(one[0][3][1], 0)   # (each strip down its own side)
        self.assertGreater(one[1][3][1], 0)
        self.assertEqual(studio._roof_lines(gable_x("rooves_0", rise=8.0)), [])   # (too steep for a cap: a wall's slope)
        both = gable_x("rooves_0") + gable_y
        lines = studio._roof_lines(both)
        valleys = [(a, b) for k, f, (a, b), w in lines if k == "valley"]
        self.assertTrue(valleys)
        for a, b in valleys:   # (along the diagonals where the two meet, lower than both ridges)
            for p in (a, b):
                self.assertAlmostEqual(abs(p[0] - 2), abs(p[1] - 2), 4)
                self.assertAlmostEqual(p[2], 2 - abs(p[0] - 2) / 2, 4)
        self.assertEqual({both[f][0] for k, f, l, w in lines if k == "cap"}, {"rooves_0", "rooves_1"})
        # a roof just under another (one piece over another, as the game builds them) shows none of its own lines;
        # one well under it, as under a higher roof's eaves, still does
        for lift, kept in ((0.1, {"rooves_9"}), (3.0, {"rooves_0", "rooves_9"})):
            pair = gable_x("rooves_0") + gable_x("rooves_9", lift)
            self.assertEqual({pair[f][0] for k, f, l, w in studio._roof_lines(pair)}, kept)
        # the cap and valley strips cut from the atlas: the cap's top of cell (3, 3), the valley's band along cell (1, 1)
        class Tex:
            def _load(self, name, want, decode=True, get=None):
                return 10, 10, bytes(v for y in range(10) for x in range(10) for v in (x, y, 0, 255))
        class Planner:
            def __init__(self):
                self.pngs = {}
            def _png(self, key, maker):
                self.pngs.setdefault(key, maker())
                return self.pngs[key]
            def _tid(self, kind, name):
                return "%s-%s" % (kind, name)
        rp = Planner()
        rp.tex = Tex()
        rp._objects = lambda: {"txtr": {"roof-redtile_txtr": 1}}
        rp._obj_res = lambda kind, name: None
        self.assertEqual(studio._roof_tex(rp, "roof-redtile", "cap"), "ob-roof-redtile-cap")
        w, h, fmt, px = rp.pngs["ob-roof-redtile-cap"]
        self.assertEqual((w, h, sorted(set(px[0::4])), sorted(set(px[1::4]))), (2, 2, [6, 7], [6, 7]))
        self.assertEqual(studio._roof_tex(rp, "roof-redtile", "valley"), "ob-roof-redtile-valley")
        w, h, fmt, px = rp.pngs["ob-roof-redtile-valley"]
        self.assertEqual((w, h, sorted(set(px[0::4])), sorted(set(px[1::4]))), (8, 2, [2, 3], [2, 3]))
        # walls cut to the roof over them: one wall (1, 1)-(3, 1), a storey from 4.5 to 7.5, its left side papered
        def lot(kind, low=0):
            layer = bytes(64) + b"\x0acWallLayer" + st.pack("<i", 1) + st.pack("<iiHH", 1, kind, 1, studio.NO_PATTERN)
            nodes = [(1, 1.0, 1.0, 0), (2, 3.0, 1.0, 0)]
            graph = bytes(64) + b"\x0acWallGraph" + st.pack("<9i", 0, 0, low, 5, 5, 3, 0, 0, len(nodes)) + b"".join(st.pack("<iffi", *n) for n in nodes) \
                + st.pack("<i", 1) + st.pack("<i", 0) + st.pack("<i", 1) + st.pack("<5i", 1, 1, 0, 2, 0)
            smap = bytes(64) + b"\x0acStringMap" + st.pack("<I", 1) + bytes([11]) + b"wall_paint1" + st.pack("<HI", 1, 4)
            package(path, [(studio.LOT_WALL_LAYER, 0xFFFFFFFF, 4, layer, False), (studio.LOT_WALL_GRAPH, 0xFFFFFFFF, 5, graph, False),
                           (0xCAC4FC40, 0xFFFFFFFF, studio.LOT_WALL_MAP, smap, False)])
            return Package(path)
        lv = (5, 5, 3, [{0: 0.0, 1: 4.5, 2: 7.5}[L] for L in range(3) for x in range(5) for y in range(5)])
        slope = lambda z0: [((0.0, 0.0, z0), (4.0, 0.0, z0 + 2.0), (4.0, 2.0, z0 + 2.0)), ((0.0, 0.0, z0), (4.0, 2.0, z0 + 2.0), (0.0, 2.0, z0))]
        def tops(kind, roofs):   # (the wall's top at each end, or None if it isn't drawn)
            with mock.patch.object(studio, "floor_materials", return_value={}), \
                    mock.patch.object(studio, "_material_tex", side_effect=lambda pl, n: {"wall_paint1": "t-paint"}.get(n)):
                parts, drawn = studio.lot_wall_parts(Planner(), lot(kind), lv, lambda X, Y, Z: (X, Y, Z), lambda *n: n, (), roofs)
            if not parts:
                return None
            P = st.unpack("<%df" % (parts[0]["mesh"]["n"] * 3), base64.b64decode(parts[0]["mesh"]["pos"]))
            return [round(max(P[k + 2] for k in range(0, len(P), 3) if abs(P[k] - x) < 1e-6), 4) for x in (1.0, 3.0)]
        self.assertEqual(tops(1, ()), [7.5, 7.5])
        self.assertEqual(tops(1, slope(5.5)), [round(6.0 - studio.LOT_ROOF_GAP, 4), round(7.0 - studio.LOT_ROOF_GAP, 4)])   # (under the slope)
        self.assertEqual(tops(1, slope(7.5)), [7.5, 7.5])   # (a roof above it: its own height)
        self.assertEqual(tops(studio.LOT_ATTIC, slope(7.5)), [round(8.0 - studio.LOT_ROOF_GAP, 4), round(9.0 - studio.LOT_ROOF_GAP, 4)])   # (a gable: up to the roof)
        self.assertIsNone(tops(1, [((0.0, 0.0, 4.5), (4.0, 0.0, 4.5), (4.0, 2.0, 4.5)), ((0.0, 0.0, 4.5), (4.0, 2.0, 4.5), (0.0, 2.0, 4.5))]))   # (wholly under)
        # the level tables: a lot starting from level 0 gets level -1 added under it (level 0's heights; no floor tiles)
        hv = [float(L) for L in range(2) for x in range(2) for y in range(2)]
        tiles = [L + 1 for L in range(2) for x in range(2) for y in range(2) for k in range(4)]
        for low, want_lv, want_tiles in ((-1, (2, 2, 2, tuple(hv)), (2, 2, 2, tuple(tiles))),
                                         (0, (2, 2, 3, (0.0,) * 4 + tuple(hv)), (2, 2, 3, (0,) * 16 + tuple(tiles)))):
            graph = bytes(64) + b"\x0acWallGraph" + st.pack("<9i", 0, 0, low, 2, 2, 2, 0, 0, 0) + st.pack("<3i", 0, 0, 0)
            package(path, [(studio.LOT_WALL_GRAPH, 0xFFFFFFFF, 5, graph, False),
                           (0x2A51171B, 0xFFFFFFFF, 1, bytes(64) + b"\x08c3DArray" + st.pack("<3I", 2, 2, 2) + st.pack("<8f", *hv), False),
                           (0x2A51171B, 0xFFFFFFFF, 0, bytes(64) + b"\x08c3DArray" + st.pack("<3I", 2, 2, 2) + st.pack("<32H", *tiles), False)])
            pk = Package(path)
            self.assertEqual((studio._lowest_level(pk), studio.lot_levels(pk), studio.lot_tiles(pk)), (low, want_lv, want_tiles))

    def test_a_lot_as_the_backdrop(self):
        # a lot file's own model (ground 20 x 20 tiles at height 4.5, one wall from x 5-15 at y 10, 3 high), drawn
        # around the spot asked for, half turned so the buildings stand behind the Sims, the ground there at 0
        import discovery
        import hoodmap
        # (16 Dec) no real game: each fresh Planner below read this PC's whole install for its roofs (55 of 56 s)
        no_game = mock.patch.object(discovery, "game_installs", lambda *a, **k: [])
        no_game.start()
        self.addCleanup(no_game.stop)
        from helpers import package, txtr
        from test_lots_above import gmdc, quad
        hood = os.path.join(self.tmp, "N001")
        ground = lambda x, y: (x / 64, 1 - y / 64)
        wall = [[((5, 10, 4.5), (0, 1)), ((15, 10, 4.5), (1, 1)), ((15, 10, 7.5), (1, 0))], [((5, 10, 4.5), (0, 1)), ((15, 10, 7.5), (1, 0)), ((5, 10, 7.5), (0, 0))]]
        package(os.path.join(hood, "Lots", "N001_Lot7.package"), [
            (hoodmap.T_GMDC, 0xFFFFFFFF, 1, gmdc([("terrain", quad(0, 0, 20, 20, 4.5, ground)), ("walls_0", wall)]), True),
            (hoodmap.T_TXTR, 0xFFFFFFFF, 2, txtr("n001_lot7!terrain_txtr", 8, 8, (0, 0, 0, 0)), False),   # (all see-through: the grass shows)
            (hoodmap.T_TXTR, 0xFFFFFFFF, 3, txtr("n001_lot7!walls_0_txtr", 8, 8, (0, 0, 200, 255)), False)])
        with open(os.path.join(hood, "Lots", "N001_Lot8.package"), "wb") as f:
            f.write(b"DBPF" + bytes(92))   # (a lot file with no model)
        self.assertEqual(studio.lot_list(hood), [{"id": 7, "name": "Lot 7", "kind": "Lot", "size": ""}, {"id": 8, "name": "Lot 8", "kind": "Lot", "size": ""}])
        class Planner:
            pngs = {}
            def _png(self, key, maker):
                self.pngs.setdefault(key, maker())
                return self.pngs[key]
        pl = Planner()
        got = studio.lot_stage(pl, hood, 7, "front")
        self.assertTrue(got["room"])
        self.assertEqual(got["lot"], {"w": 20, "d": 20, "spot": [10.0, 7.0], "level": 1, "floors": [[1, 0.0]]})
        self.assertEqual([[k for k in ("ground", "wall", "roof") if p["mesh"].get(k)] for p in got["body"]["parts"]], [["ground"], ["wall"]])   # (13d: each part's kind)
        def pts(part):
            return struct.unpack("<%df" % (part["mesh"]["n"] * 3), base64.b64decode(part["mesh"]["pos"]))
        terrain, wall_part = got["body"]["parts"][0], got["body"]["parts"][1]
        tz = pts(terrain)[2::3]
        self.assertEqual(set(tz), {0.0})   # (the ground at the spot is the floor)
        wy = set(pts(wall_part)[1::3])
        self.assertEqual(wy, {-3.0})   # (the spot 3 tiles before the wall on the lot's front; half turned: the wall behind, at -y)
        w, h, fmt, px = pl.pngs[terrain["tex"]]
        self.assertEqual((fmt, px[:4]), (0, bytes(studio.LOT_GRASS) + bytes((255,))))   # (see-through ground laid on the lawn green)
        self.assertEqual(set(pts(studio.lot_stage(pl, hood, 7, "inside")["body"]["parts"][1])[1::3]), {0.0})   # (among the buildings)
        # (13d) a spot of the player's own: kept on the lot, the wall then 4 m behind; a floor that isn't there: the ground's
        at = studio.lot_stage(pl, hood, 7, "front", at=(12.0, 6.0), level=3)
        self.assertEqual((at["lot"]["spot"], at["lot"]["level"]), ([12.0, 6.0], 1))
        self.assertEqual(set(pts(at["body"]["parts"][1])[1::3]), {-4.0})
        self.assertEqual(studio.lot_stage(pl, hood, 7, "front", at=(-50.0, 99.0))["lot"]["spot"], [0.0, 20.0])
        self.assertIsNone(studio.lot_stage(pl, hood, 8))
        self.assertIsNone(studio.lot_stage(pl, hood, 99))
        # (0.83) with the things on it asked for: a lot without them (or a planner that can't draw them) is the shell
        self.assertEqual(studio.lot_stage(pl, hood, 7, "front", objects=True), got)
        # (0.74) damaged lot files: each one either draws with every number a real number, or gives None, or raises
        # (the route catches anything and says the lot has no model); none hangs
        import random
        import time
        path = os.path.join(hood, "Lots", "N001_Lot7.package")
        with open(path, "rb") as f:
            good = f.read()
        rnd, drawn = random.Random(74), 0
        for n in range(400):
            bad = bytearray(good)
            for _ in range(rnd.choice((1, 2, 4, 8))):
                bad[rnd.randrange(len(bad))] ^= rnd.randrange(1, 256)
            if n % 10 == 0:
                bad = bad[:rnd.randrange(len(bad))]
            with open(path, "wb") as f:
                f.write(bad)
            # its own processor time, so other programs on a busy PC can't fail it (once 2.13 s by the clock against
            # 0.8-1.0 s at most when quiet); the clock still catches a file that hangs
            t, c = time.monotonic(), time.process_time()
            try:
                got = studio.lot_stage(Planner(), hood, 7, studio.LOT_WHERE[n % 3])
            except Exception:  # noqa: BLE001 - as the route
                got = None
            self.assertLess(time.process_time() - c, 2.0, "a damaged lot file took too long")
            self.assertLess(time.monotonic() - t, 10.0, "a damaged lot file hung")
            if got:
                drawn += 1
                for part in got["body"]["parts"]:
                    self.assertTrue(all(math.isfinite(v) and abs(v) <= 2 * studio.LOT_REACH for v in pts(part)))
        self.assertGreater(drawn, 50)
        for odd in (float("nan"), float("inf"), 5000.0):   # a corner that isn't a number, or far off the lot
            terr = quad(0, 0, 20, 20, 4.5, ground)
            terr[0][0] = ((odd, 0, 4.5), terr[0][0][1])
            package(path, [(hoodmap.T_GMDC, 0xFFFFFFFF, 1, gmdc([("terrain", terr)]), True),
                           (hoodmap.T_TXTR, 0xFFFFFFFF, 2, txtr("n001_lot7!terrain_txtr", 8, 8, (0, 0, 0, 0)), False)])
            self.assertIsNone(studio.lot_stage(Planner(), hood, 7), odd)
        with open(path, "wb") as f:
            f.write(good)
        sc = a_scene(lot={"id": 7, "name": "Lot 7", "where": "inside", "turn": 1.5708})
        self.assertEqual(studio.check_scene(sc)["lot"]["where"], "inside")
        self.assertIsNone(studio.check_scene(a_scene())["lot"])
        # (Phase 6) a lot from the Lot maker, kept whole in the scene
        made = {"kind": "home", "width": 30, "depth": 30, "name": "Mine", "description": "", "key": "m1abc",
                "plan": {"walls": [[12, 12, 13, 12, "2cd905d3", "2cd905d3"]], "floors": [], "roofs": [], "roof": ""}}
        got = studio.check_scene(a_scene(lot={"made": made, "name": "Mine", "where": "inside", "turn": 0, "walls": "cut"}))["lot"]
        self.assertEqual((got["made"], got["where"], got["walls"]), (made, "inside", "cut"))
        for bad in ({"made": dict(made, key="NO!")}, {"made": dict(made, plan={"walls": [[1, 2]], "floors": []})}, {"made": dict(made, extra=1)},
                    {"made": made, "id": 7}, {"made": made, "where": "roof"}, {"made": dict(made, kind="castle")}):
            with self.subTest(bad=str(bad)[:60]):
                with self.assertRaises(studio.Bad):
                    studio.check_scene(a_scene(lot=bad))
        for bad in ({"id": -1}, {"id": "7"}, {"id": 7, "where": "roof"}, {"id": 7, "extra": 1}, {"id": True}):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    studio.check_scene(a_scene(lot=bad))

    def test_a_camera_copied_from_a_video(self):
        T = {"at": 1, "fps": 15, "pitch": 10, "yaw": [0, 0.1, 0.2], "zoom": [1, 1.1, 1.2], "px": [0, 0.01, 0.02], "py": [0, 0, 0], "lift": [0, 0.05, 0.1], "name": "Dance"}
        self.assertEqual(studio.check_scene(a_scene(camtrack=T))["camtrack"]["zoom"], [1.0, 1.1, 1.2])
        self.assertIsNone(studio.check_scene(a_scene())["camtrack"])
        for bad in (dict(T, fps=7), dict(T, zoom=[1, 1]), dict(T, zoom=[0, 1, 1]), dict(T, yaw="x"), dict(T, extra=1), dict(T, lift=[0] * 3, zoom=[1] * 3, yaw=[0] * 3, px=[0] * 3, py=[0] * 2),
                    dict(T, **{k: [0.5] * 451 for k in ("yaw", "zoom", "px", "py", "lift")})):
            with self.subTest(bad=str(bad)[:60]):
                with self.assertRaises(studio.Bad):
                    studio.check_scene(a_scene(camtrack=bad))

    def test_own_sounds(self):
        wav = a_wav()
        got = self.sc.save_sound(base64.b64encode(wav).decode(), "  My voice  ")
        self.assertEqual(got["name"], "My voice")
        self.assertEqual(self.sc.save_sound(base64.b64encode(wav).decode(), "Again")["id"], got["id"])   # (the same sound is kept once)
        self.assertEqual([x["name"] for x in self.sc.sounds()["sounds"]], ["Again"])
        self.assertEqual(self.sc.own_sound(got["id"]), ("audio/wav", wav))
        for data, name in ((b"OggS" + bytes(40), "ogg"), (bytes(4) + b"ftypM4A " + bytes(40), "m4a"), (bytes((0x1A, 0x45, 0xDF, 0xA3)) + bytes(40), "webm")):
            with self.subTest(name=name):
                self.assertEqual(self.sc.own_sound(self.sc.save_sound(base64.b64encode(data).decode(), name)["id"])[1], data)
        for bad in ("not base64!", base64.b64encode(b"MZ" + bytes(100)).decode(), base64.b64encode(b"RIFF").decode(), 7,
                    base64.b64encode(b"OggS" + bytes(sound.MAX_OWN)).decode()):
            with self.subTest(bad=str(bad)[:20]):
                with self.assertRaises(studio.Bad):
                    self.sc.save_sound(bad, "x")
        for bad in ("../sounds", "0" * 15, "f" * 16, None):
            with self.subTest(bad=bad):
                with self.assertRaises(studio.Bad):
                    self.sc.own_sound(bad)
        os.remove(os.path.join(self.sc.root, "sounds", got["id"] + ".wav"))
        with self.assertRaisesRegex(studio.Bad, "isn't there any more"):
            self.sc.own_sound(got["id"])

    def test_disk_use_and_clear(self):
        """(0.25) Help lists what Studio keeps, by part, and clears only what's safe to let go."""
        jpeg = base64.b64encode(bytes((0xFF, 0xD8, 0xFF, 0xE0)) + b"y" * 100 + bytes((0xFF, 0xD9))).decode()
        sid = self.sc.save(a_scene())["id"]
        self.sc.delete(sid)
        pid = self.sc.save_picture(jpeg)["id"]   # (a picture nothing names)
        os.makedirs(os.path.join(self.sc.root, "videos"), exist_ok=True)
        with open(os.path.join(self.sc.root, "videos", "0123456789abcdef.mp4"), "wb") as f:
            f.write(bytes(500))
        u = self.sc.usage()
        parts = {k: n for k, _, n in u["parts"]}
        self.assertGreater(parts["removed"], 0); self.assertGreater(parts["pictures"], 0); self.assertEqual(parts["videos"], 500)
        self.assertEqual(u["total"], sum(parts.values()))
        self.assertEqual(self.sc.clear("removed")["gone"], 1)
        self.assertEqual(self.sc.clear("pictures")["gone"], 0)   # (made in the last hour: kept)
        old = os.path.join(self.sc.root, "pictures", pid + ".jpg"); os.utime(old, (1, 1))
        self.assertEqual(self.sc.clear("pictures", [pid])["gone"], 0)   # (named by the open scene or its Undo: kept)
        self.assertEqual(self.sc.clear("pictures")["gone"], 1)
        self.assertFalse(os.path.exists(os.path.join(self.sc.root, "pictures", pid + ".jpg")))
        # (plan 130) deleted videos on their own: how much they take, and cleared without the deleted scenes
        self.sc.delete(self.sc.save(a_scene())["id"])
        for sub in ("musicvideos", "edits"):
            d = os.path.join(self.sc.root, "removed", sub, "0123456789abcdef")
            os.makedirs(d)
            with open(os.path.join(d, "made.mp4"), "wb") as f:
                f.write(bytes(300))
        self.assertEqual(self.sc.removed_videos(), 600)
        self.assertEqual(self.sc.clear("removedvideos")["gone"], 2)
        self.assertEqual(self.sc.removed_videos(), 0)
        self.assertEqual(self.sc.clear("removed")["gone"], 1)   # (the deleted scene was left alone)
        self.assertEqual(self.sc.clear("videos")["gone"], 1)
        with self.assertRaises(studio.Bad):
            self.sc.clear("../scenes")

    def test_pictures_kept_with_sims(self):
        jpeg = base64.b64encode(bytes((0xFF, 0xD8, 0xFF, 0xE0)) + b"x" * 100 + bytes((0xFF, 0xD9))).decode()
        pid = self.sc.keep(jpeg, ["0000a001", "0000a002"], "N001")["id"]
        self.assertEqual([k["id"] for k in self.sc.kept("N001", "0000a001")["kept"]], [pid])
        self.assertEqual(self.sc.kept("N002", "0000a001")["kept"], [])   # (by neighbourhood)
        was = self.sc.unkeep(pid, "0000a001")["was"]
        self.assertEqual(self.sc.kept("N001", "0000a001")["kept"], [])
        self.assertEqual(len(self.sc.kept("N001", "0000a002")["kept"]), 1)   # (still on the other Sim's page)
        self.sc.rekeep(was)
        self.assertEqual(len(self.sc.kept("N001", "0000a001")["kept"]), 1)
        for bad in ((jpeg, [], "N001"), (jpeg, ["<b>"], "N001"), ("notapicture", ["0000a001"], "N001")):
            with self.subTest(bad=bad[1:]):
                with self.assertRaises(studio.Bad):
                    self.sc.keep(*bad)
        with self.assertRaises(studio.Bad):
            self.sc.unkeep("0" * 16, "0000a001")
        # (0.22) one picture of Sims from two neighbourhoods shows on each one's page; taking it off one leaves the other
        self.sc.keep(jpeg, ["0000b001"], "N002")
        self.assertEqual(len(self.sc.kept("N001", "0000a002")["kept"]), 1)
        self.assertEqual(len(self.sc.kept("N002", "0000b001")["kept"]), 1)
        self.sc.keep(jpeg, ["0000a002"], "N002")   # (the same ID in another neighbourhood)
        self.sc.unkeep(pid, "0000a002", "N002")
        self.assertEqual(len(self.sc.kept("N001", "0000a002")["kept"]), 1)
        # (0.34) a picture from a saved scene remembers it (and keeps it when kept again without one)
        self.sc.keep(jpeg, ["0000c001"], "N003", "0123456789abcdef")
        self.assertEqual(self.sc.kept("N003", "0000c001")["kept"][0]["scene"], "0123456789abcdef")
        self.sc.keep(jpeg, ["0000c002"], "N003")
        self.assertEqual(self.sc.kept("N003", "0000c002")["kept"][0].get("scene"), "0123456789abcdef")
        with self.assertRaises(studio.Bad):
            self.sc.keep(jpeg, ["0000c001"], "N003", "../scene")

    def test_autosave(self):
        self.assertEqual(self.sc.last_autosave(), {"scene": None})
        self.sc.autosave(a_scene())
        self.assertEqual(self.sc.last_autosave()["scene"]["name"], "Roselands at home")
        with open(os.path.join(self.sc.root, "autosave.json"), "w") as f:
            f.write("{")
        self.assertIn("Couldn't read your last scene", self.sc.last_autosave()["error"])   # (8.35: and where the saved ones are)
        self.assertTrue(self.sc.last_autosave()["error"].endswith(". Open a scene still has your saved ones."))
        self.sc.clear_autosave()
        self.assertEqual(self.sc.last_autosave(), {"scene": None})
        self.assertGreaterEqual(self.sc.usage()["total"], 0)


@unittest.skipUnless(studio, "the studio folder isn't here")
def lotwalls_room(x0, y0, x1, y1):
    from studio import lotwalls
    return lotwalls.room_walls(x0, y0, x1, y1)


class StudioRoutes(TempCase):
    def setUp(self):
        super().setUp()
        self._was = server.STUDIO
        server.STUDIO = studio
        # (7.88: Studio's routes now start reading the game's 3D files and wait for them, so these tests use no game
        # install, rather than this PC's: the reading fails at once and they're refused as before. Tests that want
        # an install still set their own.)
        import discovery
        p = mock.patch.object(discovery, "game_installs", lambda *a, **k: [])
        p.start()
        self.addCleanup(p.stop)
        self.httpd = self.start_server()
        self.port = self.httpd.server_address[1]

    def tearDown(self):
        server.STUDIO = self._was
        super().tearDown()

    def req(self, method, path, body=None, headers=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": f"127.0.0.1:{self.port}"}
        if body is not None or raw is not None:
            h["Content-Type"] = "application/json"
        h.update(headers or {})
        c.request(method, path, body=raw if raw is not None else (None if body is None else json.dumps(body)), headers=h)
        r = c.getresponse()
        got = r.read()
        c.close()
        try:
            return r.status, json.loads(got)
        except ValueError:
            return r.status, got

    def test_the_bench_route_is_only_on_a_bench_scratch_tracker(self):
        """(0.57) the golden run's results route answers only when the tracker was started with S2T_STUDIO_BENCH=1."""
        os.environ.pop("S2T_STUDIO_BENCH", None)
        self.assertEqual(self.req("POST", "/api/studio/bench", {"name": "run", "data": "{}"})[0], 404)
        os.environ["S2T_STUDIO_BENCH"] = "1"
        try:
            self.assertEqual(self.req("POST", "/api/studio/bench", {"name": "vroom-a8", "data": '{"ok": 1}'}), (200, {"ok": True}))
            with open(os.path.join(self.data, "studio", "bench", "vroom-a8.json"), encoding="utf-8") as fh:
                self.assertEqual(json.load(fh), {"ok": 1})
            for bad in ({"name": "../x", "data": "{}"}, {"name": "A", "data": "{}"}, {"name": "run", "data": "not json"}, {"name": "run", "data": 5}, {"name": "x" * 70, "data": "{}"}):
                with self.subTest(bad=str(bad)[:40]):
                    self.assertEqual(self.req("POST", "/api/studio/bench", bad)[0], 400)
            self.assertEqual(sorted(os.listdir(os.path.join(self.data, "studio", "bench"))), ["vroom-a8.json"])
        finally:
            os.environ.pop("S2T_STUDIO_BENCH", None)

    def test_status_says_studio_is_here(self):
        self.assertEqual(self.req("GET", "/api/status")[1]["studio"], studio.VERSION)

    def test_its_page_files_and_nothing_else(self):
        for name in studio.FILES:
            if name == "face_points_model.json" and not os.path.exists(os.path.join(studio.WEB, name)):
                continue   # (0.67a: the measuring-only model, made locally by tools\make_face_points_model.py, not kept in the repo)
            with self.subTest(name=name):
                code, body = self.req("GET", "/studio/" + name)
                self.assertEqual(code, 200)
                if name == "photo_average_moves.json":   # (0.67 B14: the average person's moves and the carry table)
                    self.assertLessEqual({"m", "f"}, set(body))
                    self.assertEqual(set(body["carry"]), {"m", "f"})
                    self.assertTrue(all(len(v) == 4 and 0 < v[1] <= 1 for s in "mf" for v in body["carry"][s].values()))
                elif name == "makeup.json":   # (0.70: the game's make-up and the suggestions' figures)
                    self.assertEqual(set(body["kinds"]), {"lipstick", "eyeshadow", "eyeliner", "blush"})
                    self.assertIn("seen", body["beards"])
                elif name == "accessories.json":   # (0.70c: the game's glasses and jewellery)
                    self.assertEqual(set(body["looks"]), {"glasses", "earrings", "nose", "necklace"})
                    self.assertTrue(body["items"])
                elif name == "beard_looks.json":   # (P2: where the face points lie on the head's texture, and the rules)
                    self.assertEqual((set(body["rules"]), 0 < body["least"] < 1), ({"any", "m1", "m2", "h1", "h2", "j1", "j2"}, True))
                    self.assertTrue(all(0 <= v <= 1 for p in body["points"].values() for v in p))
                elif name == "earring_looks.json":   # (P5: is there an earring, which kind and which metal, by the same model)
                    self.assertEqual((body["model"], body["least"], set(body["kind"]), set(body["metal"])),
                                     (studio.MODEL["sha256"][:16], 2.0, {"stud", "drop", "small", "large"}, {"gold", "silver", "colour"}))
                    self.assertTrue(all(len(base64.b64decode(p)) == 768 for s in [body["earring"], *body["kind"].values(), *body["metal"].values()] for p, _ in s[:2]))
                elif name == "glasses_looks.json":   # (P3: the kinds of frame, and the game's sunglasses, by the same model)
                    self.assertEqual((body["model"], set(body["glasses"]["looks"])), (studio.MODEL["sha256"][:16], {"noframe", "thickrims", "thinframe", "thinrims"}))
                    shapes = {k.split("_")[0].replace("sunglasses", "") for k in studio.photo_accessories()["looks"]["glasses"] if k.startswith("sun")}
                    self.assertEqual({k[2:] for k in body["sun"]["looks"]}, shapes, "every shape of the game's sunglasses")
                    self.assertTrue(all(len(base64.b64decode(v[0])) == 768 for s in ("glasses", "sun") for v in [body[s]["mean"], *body[s]["looks"].values()]))
                elif name == "online_means.json":   # (Phase 4b, 2c: the averages Find online centres by)
                    self.assertEqual((len(body["photo"]), len(body["preview"])), (768, 768))
                elif name == "photo_young.json":   # (646: how a child's face differs from a grown-up's)
                    self.assertEqual([len(body[s]) for s in "mf"], [468, 468])
                    self.assertTrue(all(len(d) == 2 and max(map(abs, d)) < 0.05 for s in "mf" for d in body[s]), "small shifts, across and down")
                elif name == "hair_looks.json":   # (637: the game's own hairstyles, two views each, by the model Find online fetches)
                    self.assertEqual(body["model"], studio.MODEL["sha256"][:16])
                    self.assertTrue(all(re.fullmatch(r"(Adult|Teen|Child|Elder)\|[fm]\|[a-z0-9_]+", k) and len(base64.b64decode(v)) == studio.HAIR_LOOK_BYTES for k, v in body["looks"].items()))
                    self.assertEqual(len({k.rsplit("|", 1)[0] for k in body["looks"]}), 8)   # (every age and both sexes)
                elif name == "clothes_looks.json":   # (P1: the game's own everyday clothes, the top half, the legs and all of each)
                    self.assertEqual((body["model"], set(body["photo"]), set(body["photo"]["size"])), (studio.MODEL["sha256"][:16], {"up", "low", "whole", "size"}, {"up", "low", "whole"}))
                    self.assertTrue(all(re.fullmatch(r"(Adult|Teen|Child|Elder)\|[fm]\|[a-z0-9]+", k) and len(base64.b64decode(v)) == studio.CLOTHES_LOOKS[1] for k, v in body["looks"].items()))
                    self.assertEqual(len({k.rsplit("|", 1)[0] for k in body["looks"]}), 8)   # (every age and both sexes)
                elif name == "hair_words.json":   # (29 Dec 2026: the phrases a photo's hair is judged by, by the same model)
                    self.assertEqual(body["model"], studio.MODEL["sha256"][:16])
                    self.assertTrue(all(len(v) == 768 for v in body["words"].values()))
                elif name == "photo_look.json":   # (1221: skin tone and hair colour from the whole face)
                    self.assertLessEqual({"skin", "hair", "drawn"}, set(body))
                elif name.endswith(".json"):   # (0.67a: the face points model, read as JSON)
                    self.assertEqual(set(body["sexes"]), {"m", "f"})
                else:
                    self.assertGreater(len(body), 100)
        for path in ("/studio/studio_server.py", "/studio/../server.py", "/studio/web/shell.js", "/studio/", "/studio/%2e%2e/server.py"):
            with self.subTest(path=path):
                self.assertEqual(self.req("GET", path)[0], 404)

    def test_scenes_through_the_routes(self):
        code, r = self.req("POST", "/api/studio/scene", {"scene": a_scene()})
        self.assertEqual(code, 200)
        self.assertEqual(self.req("GET", "/api/studio/scenes")[1]["scenes"][0]["id"], r["id"])
        self.assertEqual(self.req("GET", f"/api/studio/scene?id={r['id']}")[1]["scene"]["name"], "Roselands at home")
        self.assertEqual(self.req("POST", "/api/studio/scene/delete", {"id": r["id"]})[0], 200)
        self.assertEqual(self.req("POST", "/api/studio/scene/restore", {"id": r["id"]})[0], 200)
        self.assertEqual(self.req("POST", "/api/studio/autosave", {"scene": a_scene()})[0], 200)
        self.assertEqual(self.req("GET", "/api/studio/autosave")[1]["scene"]["couple"], "hug")
        self.assertEqual(self.req("POST", "/api/studio/autosave", {"clear": True})[0], 200)
        # a big scene (64 posed Sims) fits, though it's bigger than the tracker's own limit for forms
        pose = {"q": [[0.1, 0.2, 0.3, 0.9]] * 120, "t": [[0.12345, 0.23456, 0.34567]] * 120}
        sims = [{"guid": f"{i:08x}", "name": f"Sim {i}", "place": {"x": i, "y": 0, "turn": 0}, "pose": pose} for i in range(64)]
        raw = json.dumps({"scene": a_scene(sims=sims, items=[])}).encode()
        self.assertGreater(len(raw), server.MAX_BODY)
        self.assertEqual(self.req("POST", "/api/studio/scene", raw=raw)[0], 200)

    def test_a_whole_session_leaves_the_game_alone(self):
        """(0.33, the quality bar) every Studio route that writes, used in turn as a session would, and every file in the
        game folder (saves and all) is byte for byte as it was: Studio writes only to its own data folder."""
        import hashlib
        def snapshot():
            out = {}
            for d, _, files in os.walk(self.game):
                for f in files:
                    p = os.path.join(d, f)
                    with open(p, "rb") as fh:
                        out[os.path.relpath(p, self.game)] = hashlib.sha256(fh.read()).hexdigest()
            return out
        for rel, data in ((("Neighborhoods", "N001", "N001_Neighborhood.package"), b"DBPF" + bytes(200)),
                          (("Neighborhoods", "N001", "Characters", "N001_User00001.package"), b"DBPF" + bytes(100)),
                          (("Downloads", "hair.package"), b"DBPF" + bytes(50))):
            os.makedirs(os.path.join(self.game, *rel[:-1]), exist_ok=True)
            with open(os.path.join(self.game, *rel), "wb") as fh:
                fh.write(data)
        before = snapshot()
        self.assertEqual(len(before), 3, "the made-up game folder has its files to watch")
        soi, eoi = bytes((0xFF, 0xD8, 0xFF, 0xE0)), bytes((0xFF, 0xD9))
        jpeg = base64.b64encode(soi + bytes(200) + eoi).decode()
        code, r = self.req("POST", "/api/studio/scene", {"scene": a_scene()})
        self.assertEqual(code, 200)
        for path, body in (("/api/studio/autosave", {"scene": a_scene()}), ("/api/studio/picture", {"data": jpeg}),
                           ("/api/studio/scene/delete", {"id": r["id"]}), ("/api/studio/scene/restore", {"id": r["id"]}),
                           ("/api/studio/video/part", {"index": 0, "data": base64.b64encode(bytes(4) + b"ftypisom" + bytes(500)).decode(), "last": True}),
                           ("/api/studio/clear", {"what": "autosave"}), ("/api/studio/autosave", {"clear": True})):
            with self.subTest(path=path):
                self.assertIn(self.req("POST", path, body)[0], (200, 400))   # (400: a route that refuses this made-up input is fine too)
        self.assertEqual(snapshot(), before, "a game file changed during a Studio session")

    def test_children_and_interactions_across_neighbourhoods(self):
        """(0.22) Studio's routes for parents or partners from two neighbourhoods refuse what they can't use."""
        for path in ("/api/studio/kids/0000a001/0000a002.json?ha=nowhere&hb=nowhere&seed=1",
                     "/api/studio/pair.json?pair=hug&a=0000a001&ha=nowhere&b=0000a002&hb=nowhere"):
            with self.subTest(path=path):
                code, r = self.req("GET", path)
                self.assertIn(code, (400, 404))
                self.assertIn("error", r)
        self.assertEqual(self.req("GET", "/api/studio/pair.json?pair=notakey&a=0000a001&ha=x&b=0000a002&hb=x")[0], 400)
        # (1571) a photo Sim is in no neighbourhood: only the two ages and sexes
        for bad in ("aa=3&sa=f&ab=3", "aa=9&sa=f&ab=3&sb=m", "aa=3&sa=x&ab=3&sb=m"):
            with self.subTest(bad=bad):
                self.assertEqual(self.req("GET", "/api/studio/pair.json?pair=hug&" + bad)[0], 400)
        code, r = self.req("GET", "/api/studio/pair.json?pair=hug&aa=3&sa=f&ab=3&sb=m")
        self.assertEqual((code, r["error"]), (200, "The game's 3D files aren't read yet."))   # (as far as the made-up game goes)
        with mock.patch.object(server.Handler, "_planner_ready", lambda h, p: True), mock.patch.object(server.face3d.Planner, "pair", lambda p, *a: {"asked": list(a)}):
            self.assertEqual(self.req("GET", "/api/studio/pair.json?pair=hug&aa=3&sa=f&ab=2&sb=m"), (200, {"asked": [3, "f", 2, "m", "hug"]}))
            self.assertIn("teens and older", self.req("GET", "/api/studio/pair.json?pair=hug&aa=3&sa=f&ab=1&sb=m")[1]["error"])
        self.assertEqual(self.req("GET", "/api/studio/kids/0000a001/zz.json")[0], 404)
        # (0.68) a photo Sim parent, "p<id>": one that isn't in My photo Sims is refused; a short or odd id isn't a route
        code, r = self.req("GET", "/api/studio/kids/p0000000000000000/0000a002.json?ha=nowhere&hb=nowhere&seed=1")
        self.assertIn(code, (400, 404))
        self.assertIn("error", r)
        for bad in ("p00000000", "p000000000000000g", "q0000000000000000"):
            with self.subTest(bad=bad):
                self.assertEqual(self.req("GET", "/api/studio/kids/%s/0000a002.json" % bad)[0], 404)

    def test_childrens_interactions(self):
        """(0.36) the interactions with children and toddlers: the table is the game's own halves for each pair of
        ages, the list goes to the page, and the route takes only ages, sexes and a key it has for those ages."""
        kinds = {"a2a": ("a2a-", "a2a-"), "a2c": ("a2c-", "c2a-"), "c2c": ("c2c-", "c2c-"), "a2p": ("a2p-", "p2a-"), "c2p": ("c2p-", "p2c-"), "p2p": ("p2p-", "p2p-"),
                 "a2b": (("a2b-", "a-idle-carrybaby"), ("b2a-", "b-idle-carrybaby", "b2o-crib-"))}   # (0.95: the carry is the game's carrying idle; 1.05: the tuck-in's baby sleeps in the crib)
        seen = set()
        for key, label, kind, dist, a, b in studio.KID_PAIRS:
            with self.subTest(key=key, kind=kind):
                self.assertNotIn((key, kind), seen)
                seen.add((key, kind))
                self.assertTrue(a.startswith(kinds[kind][0]) and b.startswith(kinds[kind][1]), (a, b))
                self.assertTrue(dist in ("shared", "carried", "bed", "sofa", "tub", "seat", "baby", "crib") or (isinstance(dist, (int, float)) and 0 < dist < 1.5), dist)
                self.assertEqual(dist in ("baby", "seat"), (key in studio.BABY_PLACE) != (key in studio.BABY_HUNG))   # (a baby in arms: hung from the carrier, 1.04, or placed, 0.95)
                self.assertTrue(label[:1].isupper() and len(label.split()) <= 5 and "!" not in label, label)
        self.assertEqual(studio.kid_kind(3, 1), "a2c")
        self.assertEqual(studio.kid_kind(1, 3), None)   # (the older one leads: the page swaps them)
        self.assertEqual(studio.kid_kind(0, 0), "p2p")
        self.assertEqual(studio.kid_kind(3, 3), "a2a")   # (0.38: two teens or older: Studio's few beside face3d's own)
        self.assertEqual([studio.kid_kind(a, 5) for a in (2, 3, 4)], ["a2b"] * 3)   # (0.95: a teen or older with a baby)
        self.assertEqual([studio.kid_kind(1, 5), studio.kid_kind(5, 3), studio.kid_kind(5, 5)], [None] * 3)
        self.assertTrue(all(0 <= f < 0.5 and 0.5 < up < 2.0 for f, up in studio.BABY_PLACE.values()))
        self.assertEqual(set(studio.BABY_HUNG.values()), {"root_grip", "l_shouldertarget_surface"})   # (1.04, R5: the game's own slot bones)
        self.assertTrue(set(studio.KID_BASES) <= {p[0] for p in studio.KID_PAIRS})
        code, r = self.req("GET", "/api/studio/kidpairs.json")
        self.assertEqual(code, 200)
        self.assertEqual(len(r["pairs"]), len(studio.KID_PAIRS))
        self.assertNotIn("baby", [p[3] for p in r["pairs"]])   # (the page plays a baby in arms on the carrier's spot)
        self.assertIn(["bbounce", "Hold and bounce", "a2b", "shared"], r["pairs"])
        for q in ("pair=hug&aa=3&sa=f&ab=3&sb=m", "pair=hug&aa=1&sa=f&ab=3&sb=m", "pair=hug&aa=x&sa=f&ab=1&sb=m",
                  "pair=hug&aa=3&sa=q&ab=1&sb=m", "pair=notakey&aa=3&sa=f&ab=1&sb=m", "pair=marymack&aa=3&sa=f&ab=1&sb=m"):
            with self.subTest(q=q):
                self.assertEqual(self.req("GET", "/api/studio/kidpair.json?" + q)[0], 400)
        code, r = self.req("GET", "/api/studio/kidpair.json?pair=hug&aa=3&sa=f&ab=1&sb=m")
        self.assertEqual(code, 200)
        self.assertIn("error", r)   # (no game files here: refused plainly)
        # (0.37) carrying: each carried pair says where its held hands may hang, on the game's target bones
        for key, label, kind, dist, a, b in studio.KID_PAIRS:
            if dist == "carried":
                self.assertIn(key, studio.KID_ATTACH)
                self.assertTrue(all("target_surface" in bone for who in studio.KID_ATTACH[key].values() for bones in who.values() for bone in bones))
        self.assertTrue(set(studio.KID_ATTACH) <= {p[0] for p in studio.KID_PAIRS})
        # (8.47) two in a hot tub: the second seat is the corner a quarter turn to the first's left, wherever the first is
        tub = [[1.0, 1.0, 0.9, 3 * math.pi / 4], [1.0, 0.0, 0.9, math.pi / 4], [0.0, 0.0, 0.9, -math.pi / 4], [0.0, 1.0, 0.9, -3 * math.pi / 4]]
        turn, x, y = studio._tub_seats(mock.Mock(object_stage=lambda k: {"slots": tub}))
        self.assertEqual([round(v, 4) for v in (turn, x, y)], [1.5708, 0.7071, 0.7071])
        self.assertIsNone(studio._tub_seats(mock.Mock(object_stage=lambda k: {"slots": tub[:2]})))
        self.assertIsNone(studio._tub_seats(mock.Mock(object_stage=lambda k: None)))
        seated = {p[0] for p in studio.KID_PAIRS if p[3] == "seat"}
        self.assertTrue(len(seated) == 6 and seated <= set(studio.KID_BASES) and seated <= set(studio.KID_ATTACH))
        k3 = lambda *v: [[(0, x)] for x in v]   # noqa: E731
        moved = studio._shifted({"bones": {"root_trans": {"pos": k3(0.0, 0.0, 1.0)}, "l_handcontrol1": {"pos": k3(0.1, 0.2, 0.3)},
                                           "l_foot_ikctr": {"pos": k3(0.1, 0.0, 0.0)}}}, 0.0, -0.25, 0.0, {"root_trans": {"t": [0, 0, 1]}})
        self.assertEqual(moved["bones"]["root_trans"]["pos"], k3(0.0, -0.25, 1.0))
        self.assertEqual(moved["bones"]["l_foot_ikctr"]["pos"], k3(0.1, -0.25, 0.0))
        self.assertEqual(moved["bones"]["l_handcontrol1"]["pos"], k3(0.1, 0.2, 0.3))   # (on the other Sim: left alone)
        a2a = {p[0] for p in studio.KID_PAIRS if p[2] == "a2a"}   # (0.41: the fight's loops, for two teens or older)
        self.assertTrue(set(studio.KID_FLOORED) <= a2a and set(studio.KID_SHIFT) <= a2a)
        # (0.37) a teen or older with a pet: the halves for each pet letter, and the route takes only a letter it has
        seen = set()
        for key, label, pets, dist, a, b in studio.PET_PAIRS:
            with self.subTest(pet=key):
                # (one entry per key for each pet letter: a cat's Play dead is its own, 1.05)
                self.assertFalse({(key, l) for l in pets} & seen, key)
                seen |= {(key, l) for l in pets}
                self.assertTrue(pets and set(pets) <= set(studio.PET_LETTERS), pets)
                for l in pets:   # (the same social, each side, for every pet it's offered for)
                    aa, bb = a.format(p=l), b.format(p=l)
                    self.assertTrue(aa == "a2" + l + aa[3:] and bb in (l + "2a" + aa[3:], l + "2a" + aa[3:] + "-onfloor", l + "2a" + aa[3:] + "-loopbreathe"), (aa, bb))   # (0.98: picking up; 1.05: the carry, a still pose with a breathing pet)
                self.assertTrue(dist in ("shared", "held") or isinstance(dist, (int, float)), dist)
                if dist == "held":   # (0.97: a puppy or kitten in the palm; a cat, and a pet being picked up, face the Sim)
                    self.assertTrue(key in studio.PET_HOLDS and "f" not in pets, key)
        self.assertTrue(studio.PET_HOLDS <= {k for k, _ in seen})
        self.assertEqual(len(r := self.req("GET", "/api/studio/kidpairs.json")[1]["pets"]), len(studio.PET_PAIRS))
        self.assertIn(["hold", "Hold them", "wk", "shared"], r)   # (a pet in the palm plays on the Sim's own spot)
        for q in ("pair=praise&aa=3&sa=f&pet=z", "pair=praise&aa=1&sa=f&pet=d", "pair=rubbelly&aa=3&sa=f&pet=f", "pair=praise&aa=3&sa=x&pet=d", "pair=praise&aa=3&sa=f&pet=dd"):
            with self.subTest(q=q):
                self.assertEqual(self.req("GET", "/api/studio/kidpair.json?" + q)[0], 400)
        self.assertIn("error", self.req("GET", "/api/studio/kidpair.json?pair=praise&aa=3&sa=f&pet=d")[1])

    def test_pet_held_in_the_palm(self):
        """(0.97) a puppy's or kitten's half, made on the floor, is carried in the Sim's left palm: its root keyed in the
        frame of the left hand's first target with that target's turn; a half made lifted, or a Sim half with no such
        target, is left alone; the angles go the short way round between keys."""
        k = lambda *v: [[(0, x), (1000, x)] for x in v]   # noqa: E731
        psk = {"root_trans": {"q": (0.0, 0.0, 0.0, 1.0), "t": (0.0, 0.0, 0.0)}}
        pet = {"ticks": 1000, "bones": {"root_trans": {"pos": k(0.0, 0.05, 0.0)}, "root_rot": {"rot": k(0, 0, 10)}}, "ik": {}}
        carrier = {"ticks": 1000, "bones": {"l_handcontrol0": {"pos": k(0.1, 0.3, 1.3)}, "l_handcontrol0rot": {"rot": k(90.0, 0.0, 0.0)}}, "ik": {}}
        got = studio._held_pet(pet, psk, carrier, {})
        rt = got["bones"]["root_trans"]
        for c, want in enumerate((0.1, 0.3, 1.35)):   # (turned a quarter about x, the pet's 5 cm forward is 5 cm up)
            self.assertTrue(all(abs(v - want) < 1e-9 for _, v in rt["pos"][c]), (c, rt["pos"][c][:2]))
        self.assertTrue(all(abs(v - w) < 1e-6 for c, w in enumerate((90.0, 0.0, 0.0)) for _, v in rt["rot"][c]))
        self.assertEqual(len(rt["pos"][0]), 31)   # (a key every frame at 30 a second)
        self.assertEqual(got["bones"]["root_rot"], pet["bones"]["root_rot"])
        self.assertIs(studio._held_pet(dict(pet, bones={"root_trans": {"pos": k(0.0, 0.1, 1.2)}}), psk, carrier, {})["bones"]["root_trans"]["pos"][2][0][1], 1.2)
        self.assertIs(studio._held_pet(pet, psk, {"ticks": 1000, "bones": {}, "ik": {}}, {}), pet)
        turning = dict(carrier, bones={**carrier["bones"], "l_handcontrol0rot": {"rot": [[(0, 0.0)], [(0, 0.0)], [(0, 170.0), (1000, 190.0)]]}})
        z = [v for _, v in studio._held_pet(pet, psk, turning, {})["bones"]["root_trans"]["rot"][2]]
        self.assertTrue(all(abs(b - a) < 1.0 for a, b in zip(z, z[1:])), z[12:20])

    def test_nothing_kept_on_a_planner_hides_its_own_methods(self):
        # 8.38: a lot's lists were kept under a new method's name, so no Sim could be drawn in Scene once a lot was read
        import face3d
        with tempfile.TemporaryDirectory() as d:
            pl = face3d.Planner(d)
            studio._cache(pl)
            hidden = [n for n in vars(pl) if callable(getattr(face3d.Planner, n, None))]
            self.assertEqual(hidden, [])

    def test_lot_tables_not_saved_half_read(self):
        """(1.05, review) a catalogue or texture package that couldn't be read is skipped for now, but the lot tables
        aren't saved then, so the next start reads them again rather than keeping the gap until a file changes."""
        from unittest import mock
        import discovery
        with tempfile.TemporaryDirectory() as d:
            class P:
                objects_file = os.path.join(d, "objects.json")
            for partial in (True, False):
                pl = P()
                def reader(key, val):
                    def f(planner):
                        if partial:
                            studio._cache(planner)["_lot_partial"] = True
                        studio._cache(planner)[key] = val
                        return val
                    return f
                with mock.patch.object(discovery, "game_folders", lambda *a: []), mock.patch.object(discovery, "game_installs", lambda: []),                         mock.patch.object(studio, "lot_ground_textures", reader("_groundtex", {})), mock.patch.object(studio, "floor_materials", reader("_floormats", {})),                         mock.patch.object(studio, "_lot_catalogue", lambda planner: {"_roofs": {}, "_fences": {}}),                         mock.patch.object(studio, "_catalog_scripts", reader("_scripts", {"walls": {}, "roofs": {}})),                         mock.patch.object(studio, "_game_catalogue_files", lambda planner: ([], [])):
                    studio.lot_tables(pl)
                self.assertEqual(os.path.exists(os.path.join(d, "studio_lot_tables.json")), not partial, partial)

    def test_the_crib_is_for_babies_only(self):
        """(1.04, part D, R5) the crib's uses are the game's baby crib loops, offered to a baby only, and a baby gets
        no other use; the crib is a piece Studio offers (face3d.OBJECTS, its own family of models)."""
        import face3d
        crib = [u for u in studio.USES if u[2] == "crib"]
        self.assertEqual([u[0] for u in crib], ["u-cribawake", "u-cribsleep", "u-cribcry"])
        self.assertTrue(all(u[3][0].startswith("{a}2o-crib-") for u in crib))
        self.assertIn(("crib", "Crib", "cribcheap", "crib"), face3d.OBJECTS)
        self.assertEqual(studio.OBJ_FAMILY["crib"], "crib")
        self.assertEqual(studio.CRIB_SLOT_Z, 0.5)
        for age, key in ((3, "u-cribsleep"), (1, "u-cribawake"), (5, "u-crossleg"), (5, "u-relax")):
            self.assertIsNone(studio.use_pose(None, age, "f", key), (age, key))   # (refused before anything is read)

    def test_an_odd_pose_file_leaves_that_use_out(self):
        """(audit 20 Dec) an IndexError from reading one pack's clip escaped, so the Sim's whole list of uses failed and
        the use stayed "not there" for good; now that one clip is left out."""
        import face3d
        class P:
            def _body_res(self, *a):
                return {"pelvis": {}}
        pl = P()
        pl._studio_lists = {"_anims": {"odd_anim": ("x.package", 0, 10, False)}}
        key = next(u[0] for u in studio.USES if u[2] != "crib")
        age = next(a for a in face3d.SKELETONS if a != 5)
        with mock.patch.object(face3d, "anim_names", lambda *a: ["odd_anim"]), \
                mock.patch.object(face3d, "read_res", side_effect=IndexError("cut short")), \
                mock.patch.object(studio, "_shaped_points", lambda sk, *a: sk):
            self.assertIsNone(studio.use_pose(pl, age, "f", key))

    def test_the_pillow_is_drawn_only_for_a_held_thing(self):
        """(1.04, part D; owner: draw it) pair_prop gives a pillow fight's pillow for either half, and nothing for a
        pair with nothing held, a half or sex that isn't one, or a baby; the route checks the same before reading."""
        class P:
            def _body_res(self, *a):
                raise AssertionError("nothing read for a bad request")
        for args in (("hug", 3, "f", "a"), ("pillow", 3, "f", "c"), ("pillow", 3, "x", "a"), ("pillow", 5, "f", "a")):
            self.assertIsNone(studio.pair_prop(P(), *args), args)
        sent = []

        class H:
            def _send(self, code, body):
                sent.append((code, body))
        for qs in ({"pair": ["pillow"], "who": ["a"], "age": ["9"], "sex": ["f"]}, {"pair": ["hug"], "who": ["a"], "age": ["3"], "sex": ["f"]},
                   {"pair": ["pillow"], "who": ["a"], "age": ["x"], "sex": ["f"]}):
            studio.pair_prop_route(H(), qs)
        self.assertEqual([c for c, _ in sent], [400, 400, 400])
        self.assertIn("/api/studio/pairprop.json", studio.GET_ROUTES)

    def test_baby_hung_from_the_carrier(self):
        """(1.04, part D, R5) a baby in arms hangs from a bone of the carrier as the game's slots hang it: the baby's
        keyed root offset is taken in that bone's frame as the carrier moves and turns, frame by frame; a carrier
        without the bone gives nothing."""
        q = (0.0, 0.0, 0.0, 1.0)
        k = lambda *v: [[(0, x), (1000, x)] for x in v]   # noqa: E731
        csk = {"root_trans": {"parent": None, "bone": 0, "q": q, "t": [0.0, 0.0, 0.0]},
               "root_grip": {"parent": "root_trans", "bone": None, "q": q, "t": [0.0, 0.1, 1.2]}}
        bsk = {"root_trans": {"parent": None, "bone": 0, "q": q, "t": [0.0, 0.0, 0.0]}}
        baby = {"ticks": 1000, "bones": {"root_trans": {"pos": k(0.0, 0.05, 0.0), "rot": k(0.0, 0.0, 0.0)}}, "ik": {}}
        walking = {"ticks": 1000, "ik": {}, "bones": {"root_trans": {"pos": [[(0, 0.0), (1000, 1.0)], [(0, 0.0)], [(0, 0.0)]]}}}
        got = studio._hung_baby(baby, bsk, walking, csk, "root_grip")["bones"]["root_trans"]
        self.assertEqual(len(got["pos"][0]), 31)   # (a key every frame at 30 a second)
        for (t, x), (_, y), (_, z) in zip(*got["pos"]):
            self.assertAlmostEqual(x, t / 1000)
            self.assertAlmostEqual(y, 0.15)
            self.assertAlmostEqual(z, 1.2)
        turned = {"ticks": 1000, "ik": {}, "bones": {"root_trans": {"rot": k(0.0, 0.0, 90.0)}}}
        got = studio._hung_baby(baby, bsk, turned, csk, "root_grip")["bones"]["root_trans"]
        self.assertEqual([round(c[0][1], 6) for c in got["pos"]], [-0.15, 0.0, 1.2])   # (the bone and the offset turned with the carrier)
        self.assertAlmostEqual(got["rot"][2][0][1], 90.0, places=4)
        self.assertIsNone(studio._hung_baby(baby, bsk, walking, csk, "bellytarget_surface"))

    def test_crib_hand_overs(self):
        """(1.05, Part 5, R5) at a crib the baby's half is the game's parts one after the other: each moment from the
        part playing then, the last cut at the carrier's length (or going round for the tuck-in's sleep loop), a turn
        kept within half a turn of the one before; a part keyed in the crib slot's frame is turned and moved with
        it. Every part is in the kid pairs' index, and each crib pair is a baby's with a teen or older."""
        line = lambda a, b, T: [[(0, a), (T, b)]]   # noqa: E731
        one = {"ticks": 1000, "bones": {"x": {"rot": line(0.0, 170.0, 1000) * 3}}, "ik": {}, "morphs": {}}
        two = {"ticks": 1000, "bones": {"x": {"rot": line(-170.0, -100.0, 1000) * 3}}, "ik": {}, "morphs": {}}
        got = studio._joined_anim([(one, 0.0), (two, 1000.0)], 1500)
        self.assertEqual(got["ticks"], 1500)
        keys = got["bones"]["x"]["rot"][0]
        self.assertEqual(keys[0], (0.0, 0.0))
        self.assertEqual(keys[-1][0], 1500)
        at = dict(keys)
        self.assertAlmostEqual(at[1000.0], 190.0)   # (the second part's -170, kept beside the first's 170)
        self.assertAlmostEqual(keys[-1][1], -135.0 + 360.0)
        self.assertTrue(all(abs(b[1] - a[1]) < 180 for a, b in zip(keys, keys[1:])))
        looped = studio._joined_anim([(one, 0.0)], 1500, loop_last=True)["bones"]["x"]["rot"][0]
        self.assertAlmostEqual(dict(looped)[1500], 85.0)   # (half way round its second time)
        q = (0.0, 0.0, 0.0, 1.0)
        bsk = {"root_trans": {"parent": None, "bone": 0, "q": q, "t": [0.0, 0.0, 0.0]}}
        lying = {"ticks": 1000, "bones": {"root_trans": {"pos": [[(0, 0.0)], [(0, -0.1)], [(0, 0.05)]], "rot": [[(0, 0.0)], [(0, 0.0)], [(0, 0.0)]]}}, "ik": {}}
        a = math.pi / 2
        got = studio._root_framed(lying, bsk, (0.0, 0.0, math.sin(a / 2), math.cos(a / 2)), [-0.2, 0.9, 0.5])["bones"]["root_trans"]
        self.assertEqual([round(c[0][1], 6) for c in got["pos"]], [-0.1, 0.9, 0.55])   # (its offset turned with the slot)
        self.assertAlmostEqual(got["rot"][2][0][1], 90.0, places=4)
        # (a part without a weight doesn't hold that target; a bone it doesn't key stays where the part before left it)
        held = {"ticks": 1000, "bones": {"t": {"pos": line(0.0, 1.0, 1000) * 3}}, "ik": {"w_a": [(0, 1.0), (1000, 1.0)]}, "morphs": {}}
        free = {"ticks": 1000, "bones": {}, "ik": {}, "morphs": {}}
        got = studio._joined_anim([(held, 0.0), (free, 1000.0)], 2000)
        self.assertEqual(dict(got["ik"]["w_a"])[1500], 0.0)
        self.assertEqual(dict(got["bones"]["t"]["pos"][0])[1500], 1.0)
        # (as face3d.hand_weights reads them: a hand target keyed without its weight is held, one carried over from
        # another part isn't, and a plain reach weight a part doesn't key reaches fully)
        own = {"ticks": 1000, "bones": {"l_handcontrol0": {"pos": line(0.0, 1.0, 1000) * 3}}, "ik": {}, "morphs": {}, "reach": {}}
        other = {"ticks": 1000, "bones": {}, "ik": {}, "morphs": {}, "reach": {"l_handcontrol0": [(0, 0.5), (1000, 0.5)]}}
        got = studio._joined_anim([(own, 0.0), (other, 1000.0)], 2000)
        self.assertEqual(dict(got["ik"]["l_handcontrol0_a"])[500], 1.0)
        self.assertEqual(dict(got["ik"]["l_handcontrol0_a"])[1500], 0.0)
        self.assertEqual(dict(got["reach"]["l_handcontrol0"])[500], 1.0)
        self.assertEqual(dict(got["reach"]["l_handcontrol0"])[1500], 0.5)
        # (1.05) the tosses: start, both loops and the end, in order, for each half
        toss = next(p for p in studio.PET_PAIRS if p[0] == "toss")
        self.assertEqual(studio._pet_names(toss, "f", 1), tuple("f2a-soc-play-tossinair-" + s for s in ("start", "loop1", "loop2", "stop")))
        self.assertEqual(studio._pet_names(next(p for p in studio.PET_PAIRS if p[0] == "hug"), "f", 0), "a2f-soc-hug-accept")
        names = studio._pair_names()
        self.assertIn("a2w-soc-play-tossinair-stop", names)
        for key, parts in studio.CRIB_PARTS.items():
            entry = next(p for p in studio.KID_PAIRS if p[0] == key)
            self.assertEqual((entry[2], entry[3], entry[5]), ("a2b", "crib", parts[0][0]))
            self.assertTrue(all(n in names for n, _ in parts))
            self.assertTrue(all(w in ("hand", "crib") for _, w in parts))

    def test_body_points_for_fat_and_pregnant_sims(self):
        """(0.99) a fat or pregnant Sim's body points move towards their "_fat" and "_pregnant" twins by the game's
        weights (both added on the belly); a twin on another bone is ignored, and a plain Sim's skeleton is the same
        object, so nothing changes for them."""
        q = (0.0, 0.0, 0.0, 1.0)
        sk = {"root_rot": {"parent": None, "q": q, "t": [0.0, 0.0, 0.0]},
              "pelvis": {"parent": "root_rot", "q": q, "t": [0.0, 0.0, 1.0]},
              "bellytarget_surface": {"parent": "root_rot", "q": q, "t": [0.0, 0.117, 1.155]},
              "bellytarget_surface_fat": {"parent": "root_rot", "q": q, "t": [0.0, 0.146, 1.155]},
              "bellytarget_surface_pregnant": {"parent": "root_rot", "q": q, "t": [0.0, 0.197, 1.155]},
              "l_hiptarget_surface": {"parent": "pelvis", "q": q, "t": [-0.107, -0.087, 0.1]},
              "l_hiptarget_surface_fat": {"parent": "root_rot", "q": q, "t": [-0.5, -0.5, 0.5]}}
        self.assertIs(studio._shaped_points(sk, 0.0, 0.0), sk)
        fat = studio._shaped_points(sk, 1.0, 0.0)
        self.assertEqual([round(v, 6) for v in fat["bellytarget_surface"]["t"]], [0.0, 0.146, 1.155])
        self.assertEqual(fat["l_hiptarget_surface"]["t"], [-0.107, -0.087, 0.1])   # (its twin isn't on its bone)
        self.assertEqual(sk["bellytarget_surface"]["t"], [0.0, 0.117, 1.155])   # (the skeleton itself untouched)
        half = studio._shaped_points(sk, 0.0, 0.5)
        self.assertEqual([round(v, 6) for v in half["bellytarget_surface"]["t"]], [0.0, 0.157, 1.155])
        both = studio._shaped_points(sk, 1.0, 1.0)
        self.assertEqual([round(v, 6) for v in both["bellytarget_surface"]["t"]], [0.0, 0.226, 1.155])
        self.assertIs(both["pelvis"], sk["pelvis"])

    def test_baby_poses_are_studio_only(self):
        """(0.95) a baby's body poses: the game's own lying clips, offered only in Studio (the tracker's own views of a
        baby stay as they were: face3d asks for none outside it), with Studio's own labels on the page."""
        import face3d
        self.assertEqual(face3d.BABY_STANCE_KEYS[0], "stand")
        self.assertTrue(all(len(p) == 1 and p[0].startswith("b-floor-") for _, _, p in face3d.BABY_STANCES))

        class Tracker:   # (no photo studio: _stance answers before reading anything)
            pass
        self.assertIsNone(face3d.Planner._stance(Tracker(), 5, "m", "stand"))
        page = pagefiles.page_text(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "web"), "scene.js")   # (8.33: with its parts)
        labels = re.search(r"const BABY_POSES = \{([^}]*)\}", page).group(1)
        self.assertEqual(re.findall(r'"?([\w-]+)"?: "', labels), face3d.BABY_STANCE_KEYS)

    def test_furniture_from_downloads(self):
        """(0.44) custom furniture: the list and a piece are asked for by a short id only, and a view of Downloads'
        parts falls back to the game's own (a custom piece often borrows its meshes or textures)."""
        self.assertEqual(self.req("GET", "/api/studio/ccobject.json?id=../x")[0], 400)
        self.assertEqual(self.req("GET", "/api/studio/ccobject.json?id=cc0123")[0], 400)
        code, r = self.req("GET", "/api/studio/ccobject.json?id=cc0123456789abcdef")
        self.assertEqual(code, 200)
        self.assertIn("error", r)
        self.assertIn("pieces", self.req("GET", "/api/studio/ccfurniture.json")[1])

        class Game:
            def _obj_res(self, kind, name):
                return b"game:" + name.encode()
            other = "kept"
        view = studio._CCObjects(Game(), {"txtr": {}, "cres": {}})
        self.assertEqual(view._obj_res("txtr", "wood"), b"game:wood")
        self.assertEqual(view._obj_res("txmt", "##0x1c050000!wood_txmt"), b"game:wood_txmt")   # (a SimPE-made reference: looked up bare)
        self.assertEqual(view.other, "kept")
        self.assertEqual(view._objects(), {"txtr": {}, "cres": {}})

    def test_a_look_at_a_thing_and_the_new_routes(self):
        """(E9) a Sim may look at a piece, a thing on the lot or what they hold, kept with the scene; (E2, E11) the
        routes for them refuse what isn't theirs."""
        sc = a_scene()
        for look in ("camera", "held", "i0", "t123", "0000a001"):
            sc["sims"][0]["look"] = look
            self.assertEqual(studio.check_scene(sc)["sims"][0]["look"], look)
        for look in ("i", "t1234567", "heldx", "i-1"):
            sc["sims"][0]["look"] = look
            with self.assertRaises(studio.Bad):
                studio.check_scene(sc)
        self.assertEqual(self.req("GET", "/api/studio/held.json?item=sword&way=carry")[0], 404)
        self.assertIn("error", self.req("GET", "/api/studio/held.json?item=rose&way=eat&age=Adult&sex=f")[1])
        self.assertNotIn("data:", str(self.req("GET", "/api/studio/roompic.json?name=../x")[1]))

    def test_places_in_a_hand(self):
        """(E2) a thing's place in a hand's own space and back, and as the other hand has it."""
        import math
        at, x = ((0.0, 0.0, math.sin(0.4), math.cos(0.4)), [1.0, 2.0, 3.0]), ((math.sin(0.2), 0.0, 0.0, math.cos(0.2)), [0.1, -0.2, 0.3])
        q, t = studio._in(at, studio._on(at, x))
        for a, b in zip(list(q) + list(t), list(x[0]) + x[1]):
            self.assertAlmostEqual(a, b, places=9)
        self.assertEqual(studio._mirrored(studio._mirrored(x)), x)

    def test_things_a_sim_holds(self):
        """(0.46) the hand props: each a game piece and a grip, kept with a scene as "<item>|<hand>", asked for by key
        only; the piece's drawing is copied, never changed where face3d keeps it."""
        keys = [h[0] for h in studio.HELD]
        self.assertEqual(len(keys), len(set(keys)))
        for k, label, base, hand, grip in studio.HELD:
            with self.subTest(k=k):
                self.assertRegex(k, r"^[a-z]+$")
                self.assertRegex(base, r"^[a-z0-9]+$")
                self.assertIn(hand, ("l", "r"))
                self.assertTrue(label[:1].isupper() and len(label.split()) <= 3, label)
                self.assertEqual(len(grip), 6)
                self.assertTrue(all(abs(v) < 1 for v in grip[:3]) and all(-360 <= v <= 360 for v in grip[3:]), grip)
        sc = a_scene()
        sc["sims"][0]["hold"] = "rose|l"
        self.assertEqual(studio.check_scene(sc)["sims"][0]["hold"], "rose|l")
        self.assertEqual(studio.check_scene(a_scene())["sims"][0]["hold"], "")   # (an older scene: holding nothing)
        sc["sims"][0]["hold"] = "phone|l|ear"   # (E2: and how, one of the thing's own ways)
        self.assertEqual(studio.check_scene(sc)["sims"][0]["hold"], "phone|l|ear")
        self.assertEqual(set(studio.HOLD_WAYS), set(keys), "a way to hold each thing")
        for k, ways in studio.HOLD_WAYS.items():
            self.assertEqual(len({w[0] for w in ways}), len(ways), k)
            self.assertTrue(all(w[4] in "lrb" and w[1][:1].isupper() for w in ways), k)
        for bad in ("rose", "rose|x", "sword|r", "rose|r|r", "rose|r|ear", "phone|r|", 1, True):
            with self.subTest(bad=bad):
                sc2 = a_scene()
                sc2["sims"][0]["hold"] = bad
                with self.assertRaises(studio.Bad):
                    studio.check_scene(sc2)
        self.assertEqual(self.req("GET", "/api/studio/held.json?item=sword")[0], 404)
        self.assertEqual(self.req("GET", "/api/studio/held.json?item=../x")[0], 404)
        self.assertIn("items", self.req("GET", "/api/studio/held.json")[1])

        kept = {"body": {"parts": [{"mesh": {}, "tex": "t"}]}, "hair": None, "use": "", "label": "Potted plant", "item": "plant", "slots": []}

        class Game:
            asked = []

            def status(self):
                return "ready"

            def _objects(self):
                return {"shpe": {"accessoryrose_untagged0_shpe": 1}}

            def object_stage(self, key, model=None):
                self.asked.append((key, model))
                return kept
        g = Game()
        self.assertEqual(studio.held_list(g), [["rose", "Rose", "r", [["carry", "Holding it out", "r"]]]])   # (only what the game has)
        got = studio.held_stage(g, "rose")
        self.assertEqual((got["label"], got["item"], got["hand"], got["held"]), ("Rose", "rose", "r", True))
        self.assertEqual(len(got["grip"]), 6)
        self.assertEqual(g.asked, [("plant", "accessoryrose")])
        self.assertEqual(kept["label"], "Potted plant")   # (face3d's own copy unchanged)
        self.assertIsNone(studio.held_stage(g, "guitar"))   # (not in this game)
        self.assertIsNone(studio.held_stage(g, "sword"))

    def test_hairstyle_outlines_through_the_route(self):
        """(0.48) a bad box, range, age or sex is refused; before the game's files are read, it says so."""
        for q in ("age=Adult&sex=x&box=0,1,0,1", "age=Adult&sex=f&box=0,1,0", "age=Adult&sex=f&box=0,1,0,nan", "age=Adult&sex=f&box=0,1,0,1&n=500",
                  "age=Baby&sex=f&box=0,1,0,1", "age=Adult&sex=f&box=0,1,0,1&from=-1", "age=Adult&sex=f&box=a,b,c,d", "age=Adult&sex=f&box=0,1,0,1"):
            with self.subTest(q=q):
                code, r = self.req("GET", "/api/studio/photo/hairs.json?" + q)
                self.assertIn(code, (200, 400))
                self.assertTrue(code == 400 or "error" in r, r)

    def test_outfit_looks_through_the_route(self):
        """(0.50) a bad range, age or sex is refused; before the game's files are read, it says so."""
        for q in ("age=Adult&sex=x", "age=Adult&sex=f&n=500", "age=Baby&sex=f", "age=Adult&sex=f&from=-1", "age=Adult&sex=f&from=a", "age=Adult&sex=f"):
            with self.subTest(q=q):
                code, r = self.req("GET", "/api/studio/photo/outfits.json?" + q)
                self.assertIn(code, (200, 400))
                self.assertTrue(code == 400 or "error" in r, r)

    def test_your_pose_packs(self):
        """(0.39) Downloads' animations: a name with an age letter is offered by age as the game's are, one without
        keeps its own; labels are the creator's words, numbers without leading zeros."""
        self.assertEqual(studio._cc_move_key("a-pose-wave_anim"), "cc:{a}-pose-wave")
        self.assertEqual(studio._cc_move_key("a2o-sofa-pose1_anim"), "cc:{a}2o-sofa-pose1")
        self.assertEqual(studio._cc_move_key("MyPose_Sitting_anim"), "cc:MyPose_Sitting")
        self.assertEqual(studio._cc_names("cc:MyPose_Sitting", 3, "f"), ["MyPose_Sitting_anim"])
        self.assertEqual(studio._cc_label("pose_wave-02"), "Pose wave 2")
        self.assertEqual(studio._cc_move_key("a-" + "x" * 50 + "_anim"), "cc:{a}-" + "x" * 50)   # (moves_for leaves out keys over 60)

    def test_partner_dance_moves(self):
        """(1.00) The game's partner dances for matching a couple: couples rave's moves at each level and the slow and
        close dances' loops, not their joining, turning or ending clips; move names in plain words."""
        rx = studio.PAIR_DANCES
        for n in ("a2a-couplesdance-rave-beg-sima-posaheadbob", "a2a-couplesdance-rave-dif-simb-posbswitchplaces",
                  "a2a-slowdance-sima-loop3", "a2a-closedance-simb-loop1"):
            self.assertTrue(rx.fullmatch(n), n)
        for n in ("a2a-couplesdance-rave-join-sima-accept", "a2a-slowdance-sima-turn90cw", "a2a-slowdance-simb-endgood",
                  "a2a-closedance-hotsmooch-smoocher-accept", "a2a-slowdance-sima-dancestart"):
            self.assertFalse(rx.fullmatch(n), n)
        self.assertEqual(studio._move_label("beg-posashouldershake", "Rave"), "Easy: shoulder shake (A)")
        self.assertEqual(studio._move_label("switchplaces", "Partner dances"), "Switch places")

    def test_dance_library_without_a_skeleton(self):
        """(0.91) The game's dances for matching: no skeleton (a baby, or nothing installed) gives an empty library at
        the copy's frame rate. (1.05) An empty one isn't kept: the files may not have been readable yet."""
        class NoBody:
            def _body_res(self, *a):
                return None
        p = NoBody()
        got = studio.dance_library(p, 3, "f")
        self.assertEqual((got["fps"], got["clips"], got["bones"][:2]), (studio.DANCE_FPS, [], ["spine0", "spine1"]))
        self.assertIsNot(studio.dance_library(p, 3, "f"), got)
        self.assertNotIn((3, "f"), studio._cache(p).get("_dances", {}))
        self.assertEqual(studio.dance_library(p, 5, "m")["clips"], [])

    def test_background_pictures(self):
        soi, eoi = bytes((0xFF, 0xD8, 0xFF, 0xE0)), bytes((0xFF, 0xD9))
        jpeg = soi + bytes(200) + eoi
        code, r = self.req('POST', '/api/studio/picture', {'data': base64.b64encode(jpeg).decode()})
        self.assertEqual(code, 200)
        self.assertRegex(r['id'], r'^[0-9a-f]{16}$')
        code, body = self.req('GET', f"/api/studio/picture?id={r['id']}")
        self.assertEqual((code, body), (200, jpeg))
        big = base64.b64encode(soi + bytes(3_000_000) + eoi).decode()
        for bad in ('not base64!', base64.b64encode(b'<svg onload=x>').decode(), base64.b64encode(b'PNG....').decode(), big[:3_900_000], 5, None):
            with self.subTest(bad=str(bad)[:30]):
                self.assertEqual(self.req('POST', '/api/studio/picture', {'data': bad})[0], 400)
        for pid, code in (('../tracker', 400), ('0' * 15, 400), ('0123456789abcdef', 404)):   # (1651: 404 is only for one that's gone)
            with self.subTest(pid=pid):
                self.assertEqual(self.req('GET', f'/api/studio/picture?id={pid}')[0], code)

    def test_sounds_through_the_routes(self):
        import discovery
        root = GameSounds.made_up_game(self)
        was = discovery.game_installs, discovery.game_folders
        discovery.game_installs = lambda *a, **k: [root]
        discovery.game_folders = lambda roots: [os.path.join(root, "Base"), os.path.join(root, "EP6")]
        sound._sets.update(sig=None, sets=None)
        try:
            code, got = self.req("GET", "/api/studio/sounds")
            self.assertEqual(code, 200)
            self.assertEqual(sorted(x["key"] for x in got["sets"]), ["base-collegerock", "base-sfx1", "ep6-voice1"])
            self.assertNotIn("path", got["sets"][0])   # (where the game is isn't sent)
            self.assertEqual(self.req("GET", "/api/studio/sounds/base-sfx1.json")[1], {"clips": [["00000030", "xa"]]})
            self.assertIn("error", self.req("GET", "/api/studio/sounds/base-nothing.json")[1])
            code, wav = self.req("GET", "/api/studio/sound/base-sfx1/00000030.wav")
            self.assertEqual((code, wav[:4]), (200, b"RIFF"))
            self.assertTrue(self.req("GET", "/api/studio/sound/base-sfx1/00000031.wav")[1]["error"].startswith("Couldn't play that sound: "))
            for path in ("/api/studio/sound/base%2fsfx1/00000030.wav", "/api/studio/sound/base-sfx1/30.wav", "/api/studio/sounds/BASE-SFX1.json"):
                with self.subTest(path=path):
                    self.assertEqual(self.req("GET", path)[0], 404)
        finally:
            discovery.game_installs, discovery.game_folders = was
            sound._sets.update(sig=None, sets=None)
        wav = a_wav()
        code, got = self.req("POST", "/api/studio/mysound", {"data": base64.b64encode(wav).decode(), "name": "Hello"})
        self.assertEqual(code, 200)
        self.assertEqual(self.req("GET", "/api/studio/mysounds")[1]["sounds"][0]["name"], "Hello")
        self.assertEqual(self.req("GET", f"/api/studio/mysound?id={got['id']}"), (200, wav))
        self.assertEqual(self.req("GET", "/api/studio/mysound?id=../x")[0], 400)
        self.assertEqual(self.req("POST", "/api/studio/mysound", {"data": base64.b64encode(b"<script>").decode(), "name": "x"})[0], 400)
        self.assertTrue(self.req("POST", "/api/studio/mysound", {"data": base64.b64encode(b"only some words here").decode(), "name": "x"})[1]["final"], "(620) no Try again")

    def test_the_pose_model_files_and_the_page_policy(self):
        for name, ctype in studio.MP_FILES.items():
            with self.subTest(name=name):
                c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
                c.request("GET", "/studio/lib/" + name, headers={"Host": f"127.0.0.1:{self.port}"})
                r = c.getresponse()
                self.assertEqual((r.status, r.getheader("Content-Type")), (200, ctype))
                self.assertEqual(hashlib.sha256(r.read()).hexdigest(), studio.MP_SHA256[name])
                c.close()
                # (2051) asked about each time, so one that changed is never mixed with a kept copy of the others; the week's keeping was under /studio/mp/
                self.assertEqual(r.getheader("Cache-Control"), "private, no-cache")
                c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
                c.request("GET", "/studio/lib/" + name, headers={"Host": f"127.0.0.1:{self.port}", "If-None-Match": r.getheader("ETag")})
                r2 = c.getresponse()
                self.assertEqual((r2.status, r2.read()), (304, b""))
                c.close()
                self.assertEqual(self.req("GET", "/studio/mp/" + name)[0], 404)
        self.assertEqual(set(studio.MP_SHA256), set(studio.MP_FILES))   # (0.25) every file pinned
        was = studio.MP_SHA256["face_landmarker.task"]
        studio.MP_SHA256["face_landmarker.task"] = "0" * 64; studio._mp_ok.clear()
        try:
            self.assertEqual(self.req("GET", "/studio/lib/face_landmarker.task")[0], 404)   # (a changed file isn't served)
        finally:
            studio.MP_SHA256["face_landmarker.task"] = was; studio._mp_ok.clear()
        for path in ("/studio/lib/LICENSE-mediapipe.txt", "/studio/lib/../sound.py", "/studio/lib/vision_bundle.mjs.map"):
            with self.subTest(path=path):
                self.assertEqual(self.req("GET", path)[0], 404)
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        c.request("GET", "/", headers={"Host": f"127.0.0.1:{self.port}"})
        r = c.getresponse()
        csp = r.getheader("Content-Security-Policy")
        r.read()
        c.close()
        self.assertIn("script-src 'self' 'wasm-unsafe-eval'", csp)
        self.assertIn("media-src 'self' blob:", csp)
        self.assertIn("connect-src 'self';", csp)   # (nothing the page loads can send anything elsewhere)
        self.assertNotIn("unsafe-eval'", csp.replace("'wasm-unsafe-eval'", ""))
        body, plain = server.page()
        self.assertNotIn("wasm", plain)   # (without Studio the page's policy is as it was)

    def test_a_video_from_a_link(self):
        class Resp(io.BytesIO):
            def __init__(self, data, length=None):
                super().__init__(data)
                self.headers = {"Content-Length": str(len(data) if length is None else length)}
        mp4 = bytes(4) + b"ftypisom" + bytes(500)
        asked, was = [], video._open
        def fake(url, watch=None):
            asked.append(url)
            if url.endswith("/moved"):
                raise urllib.error.HTTPError(url, 302, "Found", {"Location": "https://cdn.example.com/dance.mp4"}, None)
            if url.endswith("/home"):
                raise urllib.error.HTTPError(url, 302, "Found", {"Location": "http://192.168.1.1/x.mp4"}, None)
            if url.endswith("/big.mp4"):
                return Resp(mp4, length=video.MAX_VIDEO + 1)
            if url.endswith("/page.html"):
                return Resp(b"<!doctype html><html>" + bytes(100))
            if url.endswith("/drops.mp4"):   # (0.24) the connection drops part-way
                r = Resp(mp4)
                def broken(n=-1):
                    raise ConnectionResetError("reset")
                r.read = r.read1 = broken
                return r
            return Resp(mp4)
        video._open = fake
        try:
            code, got = self.req("POST", "/api/studio/video/fetch", {"url": "https://example.com/moved"})
            self.assertEqual(code, 200)
            self.assertEqual((got["ext"], got["size"]), ("mp4", len(mp4)))
            self.assertEqual(asked, ["https://example.com/moved", "https://cdn.example.com/dance.mp4"])
            self.assertEqual(self.req("GET", f"/api/studio/video?id={got['id']}"), (200, mp4))
            for url, why in (("https://example.com/home", "internet"), ("http://127.0.0.1:8722/api/status", "internet"), ("http://localhost/x.mp4", "internet"),
                             ("file:///C:/Windows/win.ini", "http"), ("https://www.youtube.com/watch?v=x", "choose it instead"), ("https://example.com/big.mp4", "200 MB"),
                             ("https://example.com/page.html", "MP4 or WebM"), ("https://user:pw@example.com/a.mp4", "http"), ("http://[::1]/a.mp4", "internet"),
                             ("http://10.0.0.5/a.mp4", "internet"), ("https://example.com:22/a.mp4", "internet"), ("https://example.com/drops.mp4", "stopped sending"),
                             ("http://example.com:99999/a.mp4", "can use"), ("http://[::1/a.mp4", "can use")):   # (0.74: a broken port or address, said plainly)
                with self.subTest(url=url):
                    code, r = self.req("POST", "/api/studio/video/fetch", {"url": url})
                    self.assertEqual(code, 400)
                    self.assertIn(why, r["error"])
            self.assertEqual(self.req("GET", "/api/studio/video?id=../x")[0], 400)
        finally:
            video._open = was

    def test_video_link_addresses(self):
        # a name is looked up and every address it gives must be public; IPv6 forms that carry an IPv4 address are
        # judged by that one; the connection itself is checked too (a name that changes its answer gets nowhere)
        for a, ok in (("93.184.215.14", True), ("127.0.0.1", False), ("192.168.1.1", False), ("10.1.2.3", False), ("169.254.1.1", False),
                      ("::1", False), ("fe80::1%3", False), ("fc00::1", False), ("::ffff:127.0.0.1", False), ("::ffff:93.184.215.14", True),
                      ("64:ff9b::7f00:1", False), ("::127.0.0.1", False), ("2002:7f00:1::", False), ("2606:2800:220:1:248:1893:25c8:1946", True), ("not an address", False)):
            with self.subTest(a=a):
                self.assertEqual(video.addr_ok(a), ok)
        import socket
        was = socket.getaddrinfo
        try:
            socket.getaddrinfo = lambda host, *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0))]
            with self.assertRaisesRegex(video.VideoError, "internet"):
                video._open("https://sneaky.example.com/a.mp4")
            socket.getaddrinfo = lambda host, *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.215.14", 0)), (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.1", 0))]
            with self.assertRaisesRegex(video.VideoError, "internet"):
                video._open("https://half.example.com/a.mp4")
        finally:
            socket.getaddrinfo = was
        conn = video._checked(http.client.HTTPConnection)("127.0.0.1", self.port)   # (the connection's own check: this PC refused)
        with self.assertRaisesRegex(video.VideoError, "internet"):
            conn.connect()
        # (Part 9) checked before anything is sent: for https, before the TLS handshake (the server hears nothing)
        import socket
        import threading
        srv, heard = socket.socket(), []
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)

        def serve():
            c, _ = srv.accept()
            with c:
                c.settimeout(5)
                try:
                    heard.append(c.recv(10))
                except OSError as e:
                    heard.append(e)
        t = threading.Thread(target=serve, daemon=True)
        t.start()
        try:
            with self.assertRaisesRegex(video.VideoError, "internet"):
                video._checked(http.client.HTTPSConnection)("127.0.0.1", srv.getsockname()[1]).connect()
            t.join(5)
        finally:
            srv.close()
        self.assertEqual(heard, [b""])

    def test_a_slow_website_is_stopped_when_the_time_is_up(self):
        """(Part 9) the time limit covers the whole fetch, the headers too: a website sending its headers a byte at a
        time is stopped when the time is up (1 s here, from a server on this PC, the address checks stood in for)."""
        import socket
        import threading
        srv, stop = socket.socket(), threading.Event()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)

        def serve():
            try:
                c, _ = srv.accept()
            except OSError:
                return
            with c:
                try:
                    c.recv(4096)
                    c.sendall(b"HTTP/1.1 200 OK\r\n")
                    while not stop.is_set():
                        c.sendall(b"X")
                        stop.wait(0.2)
                except OSError:
                    pass
        t = threading.Thread(target=serve, daemon=True)
        t.start()
        try:
            with mock.patch.object(video, "check_url", lambda u: u), mock.patch.object(video, "_public", lambda h, w=None: True), \
                    mock.patch.object(video, "addr_ok", lambda a: True), mock.patch.object(video, "MAX_SECONDS", 1):
                t0 = time.monotonic()
                with self.assertRaisesRegex(video.VideoError, "too slowly"):
                    video.fetch(f"http://127.0.0.1:{srv.getsockname()[1]}/a.mp4", os.path.join(self.data, "videos"))
                self.assertLess(time.monotonic() - t0, 5)
        finally:
            stop.set()
            srv.close()
            t.join(5)

    def test_a_music_video_from_a_video_no_longer_kept(self):
        """(Part 9) a music video started from a video the tracker no longer keeps says so, not "bad request"."""
        project = {"v": 1, "name": "Vroom Vroom", "dur": 202.4, "cuts": [1.5], "cast": [{"sim": "0000a001", "name": "Ann", "t": 20.9}],
                   "shots": [{"t0": 0, "t1": 1.5, "who": {"0": {"i": 0, "how": "sure", "v": 0.81}}}]}
        code, r = self.req("POST", "/api/studio/mv/save", {"project": project, "video": "0123456789abcdef"})
        self.assertEqual(code, 400)
        self.assertIn("isn't there any more", r["error"])

    def test_a_kept_world_isnt_used_once_a_save_added_to_it(self):
        """(Part 9) the checker's world is kept while the game and Downloads stay as they were, but not once a save
        has added to it (after an Undo Downloads looks as it did, though that file has gone), nor when a file
        couldn't be opened."""
        from studio import cc_check, savedsim
        unreadable = []

        def build(pkgs, downloads):
            wld = cc_check.World(game=set(), premade_parts={"x"})
            wld.downloads_unreadable = list(unreadable)
            return wld
        dl = os.path.join(self.data, "dl")
        os.makedirs(dl)
        with mock.patch.object(cc_check.World, "from_install", side_effect=build), mock.patch.object(savedsim, "game_packages", lambda i: []), \
                mock.patch.dict(studio._saved_world, {"key": None, "world": None}):
            a = studio._saved_sim_world(self.data, dl)
            self.assertIs(studio._saved_sim_world(self.data, dl)._dl, a._dl)   # (one kept world, each look at it its own: World.for_one_check)
            a.add_download((1, 2, 3, 4), "Sims 2 Tracker made\\x.package")
            b = studio._saved_sim_world(self.data, dl)
            self.assertIsNot(b._dl, a._dl)
            self.assertIs(studio._saved_sim_world(self.data, dl)._dl, b._dl)
            unreadable.append("held.package")
            studio._saved_world.update(key=None)
            c = studio._saved_sim_world(self.data, dl)
            self.assertIsNot(studio._saved_sim_world(self.data, dl)._dl, c._dl, "one that couldn't open a file isn't kept")

    def test_a_lot_reads_the_index_under_the_planners_lock(self):
        """(Part 9) Downloads' index is brought up to date for a lot under the planner's lock, as for faces, so a new
        index never replaces the one a face is part-way through."""
        import threading
        held = []
        planner = type("P", (), {})()
        planner._work = threading.Lock()
        planner.install = type("I", (), {"idx": None, "ready": lambda self, d: held.append(planner._work.locked())})()
        self.assertIs(studio.lot_planner(planner, "Downloads"), planner)
        self.assertEqual(held, [True])

    def test_photo_sim_into_the_game_and_undo(self):
        """(0.73b) Put in the game: refused while the 3D files aren't read; then (the maker and the checker stood in
        for, the game folder a temporary one) saved into SavedSims with a record, listed, refused while the game is
        open, and Undo moves the file out."""
        from studio import cc_check, dbpf_write, savedsim
        sim = {"name": "Dolma", "sex": "f", "fit": {"uumodnosesmallbig": 0.4}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black", "v": 2}
        sid = self.req("POST", "/api/studio/photosim", {"sim": sim})[1]["id"]
        for body in ({"id": "nope"}, {"id": sid, "age": "Toddler"}):
            self.assertEqual(self.req("POST", "/api/studio/photosim/ingame", body)[0], 400)
        code, got = self.req("POST", "/api/studio/photosim/ingame", {"id": sid, "hood": "nowhere"})
        self.assertEqual(code, 200)
        self.assertIn("aren't read yet", got["error"])          # (no 3D files in the test game)
        self.assertEqual(self.req("GET", "/api/studio/photosim/ingame?hood=nowhere"), (200, {"sims": []}))
        game = os.path.join(self.data, "fake game")
        os.makedirs(os.path.join(game, "Downloads"))
        running = [False]

        def ok(*a):
            return cc_check.Report()
        planner = mock.Mock(status=lambda: "ready", game_faces=lambda: object())
        import pkgwrite   # (phase 4c: the one gate reads what's saved, so the stand-in is a real package)
        raw = pkgwrite.package_bytes([(0x12345678, 1, 1, 0, b"made")])
        made = {"raw": raw, "file": "Sims 2 Tracker Dolma", "age": "Teen", "held": 2, "kept_clothes": False, "hair": None}
        with mock.patch.object(server.Handler, "_get_planner", lambda h: planner), \
                mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g"), lambda: running[0]))), \
                mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: mock.Mock()), \
                mock.patch.object(studio, "_game_running", lambda: running[0]), \
                mock.patch.object(savedsim, "make", lambda planner, install, spec, names, age: dict(made, age=age or "Adult")), \
                mock.patch.object(cc_check, "check_saved_sim", ok), mock.patch.object(cc_check, "check_saved_sim_file", ok):
            code, got = self.req("POST", "/api/studio/photosim/ingame", {"id": sid, "hood": "x", "age": "Teen"})
            self.assertEqual((code, got.get("file"), got.get("age"), got.get("held")), (200, "Sims 2 Tracker Dolma.package", "Teen", 2), got)
            with open(os.path.join(game, "SavedSims", "Sims 2 Tracker Dolma.package"), "rb") as fh:
                self.assertEqual(fh.read(), raw)
            got = self.req("POST", "/api/studio/photosim/ingame", {"id": sid, "hood": "x", "age": "Teen"})[1]
            self.assertEqual((got.get("file"), got.get("same")), ("Sims 2 Tracker Dolma.package", True), "(1275) the very same Sim isn't written twice")
            self.assertEqual(os.listdir(os.path.join(game, "SavedSims")), ["Sims 2 Tracker Dolma.package"])
            raw = made["raw"] = pkgwrite.package_bytes([(0x12345678, 1, 1, 0, b"changed")])
            got = self.req("POST", "/api/studio/photosim/ingame", {"id": sid, "hood": "x"})[1]     # (a second: its own name)
            self.assertNotIn("same", got)
            self.assertEqual(got.get("file"), "Sims 2 Tracker Dolma 2.package", got)
            listed = self.req("GET", "/api/studio/photosim/ingame?hood=x")[1]["sims"]
            self.assertEqual([(r["file"], r["tag"], r["state"]) for r in listed], [("Sims 2 Tracker Dolma.package", sid, "saved"), ("Sims 2 Tracker Dolma 2.package", sid, "saved")])
            running[0] = True
            self.assertIn("is open", self.req("POST", "/api/studio/photosim/ingame", {"id": sid, "hood": "x"})[1]["error"])
            self.assertIn("is open", self.req("POST", "/api/studio/photosim/ingame/undo", {"hood": "x", "file": "Sims 2 Tracker Dolma.package"})[1]["error"])
            running[0] = False
            self.assertEqual(self.req("POST", "/api/studio/photosim/ingame/undo", {"hood": "x", "file": "Sims 2 Tracker Dolma.package"}), (200, {"ok": True, "put_back": True}))
            self.assertEqual(sorted(os.listdir(os.path.join(game, "SavedSims"))), ["Sims 2 Tracker Dolma 2.package"])
            self.assertIn("no record", self.req("POST", "/api/studio/photosim/ingame/undo", {"hood": "x", "file": "Sims 2 Tracker Dolma.package"})[1]["error"])
            self.assertEqual(len(self.req("GET", "/api/studio/photosim/ingame?hood=x")[1]["sims"]), 1)

    def test_photo_sims_glasses_go_in_with_them(self):
        """(656) What they wear at that age is handed to the maker, what it made to the checker, and what isn't made for the age is said."""
        from studio import cc_check, dbpf_write, savedsim, worn
        import pkgwrite
        looks = studio.photo_accessories()["looks"]
        ear = next(k for k, v in looks["earrings"].items() if v["at"].get("2f") and not v["at"].get("1f"))
        sim = {"name": "Pema", "sex": "f", "fit": {"uumodnosesmallbig": 0.4}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black", "v": 2,
               "acc": {"glasses": "eyeglassesthinrims", "earrings": ear}}
        sid = self.req("POST", "/api/studio/photosim", {"sim": sim})[1]["id"]
        game, asked, world, works = os.path.join(self.data, "glasses game"), [], mock.Mock(), [True]
        os.makedirs(os.path.join(game, "Downloads"))

        def make(planner, install, spec, names, age, acc=None):
            asked.append([m for m, _ in acc[0]])
            return {"raw": pkgwrite.package_bytes([(0x12345678, 1, 1, 0, b"made")]), "file": "Sims 2 Tracker Pema", "age": age, "held": 0, "kept_clothes": False,
                    "hair": None, "worn": [{"key": "it"}] if works[0] else [], "unworn": [] if works[0] else [m for m, _ in acc[0]]}
        with mock.patch.object(server.Handler, "_get_planner", lambda h: mock.Mock(status=lambda: "ready", game_faces=lambda: object())), \
                mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "gg"), lambda: False))), \
                mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: world), \
                mock.patch.object(studio, "_game_running", lambda: False), mock.patch.object(savedsim, "make", make), \
                mock.patch.object(cc_check, "check_saved_sim", lambda *a: cc_check.Report()), mock.patch.object(cc_check, "check_saved_sim_file", lambda *a: cc_check.Report()):
            off = lambda age: self.req("POST", "/api/studio/photosim/ingame", {"id": sid, "hood": "x", "age": age})[1].get("off")
            self.assertIsNone(off("Teen"))
            world.add_worn.assert_called_once_with([{"key": "it"}])
            self.assertEqual(off("Child"), ["acc_earrings"], "(1021) by name: only those aren't made for a child")
            works[0] = False
            self.assertEqual(off("Teen"), ["acc_glasses", "acc_earrings"], "none could be made")
            world.add_worn.assert_called_with([])
            # (1001) undone and put back: what they wear is worked out again from the file, for the checker
            file = self.req("GET", "/api/studio/photosim/ingame?hood=x")[1]["sims"][0]["file"]
            self.assertTrue(self.req("POST", "/api/studio/photosim/ingame/undo", {"hood": "x", "file": file})[1]["put_back"])
            read = mock.Mock(return_value=[{"key": "again"}])
            with mock.patch.object(worn, "notes_for", read):
                got = self.req("POST", "/api/studio/made/putback", {"hood": "x", "file": file, "place": "savedsims"})[1]
            self.assertTrue(got.get("ok"), got)
            self.assertEqual((read.call_args.args[0], read.call_args.args[1]), ("install", studio.photo_accessories()))
            world.add_worn.assert_called_with([{"key": "again"}])
        self.assertEqual(asked, [["glasses", "earrings"], ["glasses"], ["glasses", "earrings"]])

    def test_the_games_own_hair_left_off_says_so(self):
        """(1006) Caesar bald is the game's own and made for an adult, so the reason isn't Studio, Body Shop or their age."""
        planner = mock.Mock(_hair_db=lambda: {"by_key": {"a": {}}})
        with mock.patch.object(studio, "photo_hair_db", lambda p: {"by_key": {"a": {"cc": False}, "bald": {"cc": False}, "theirs": {"cc": True}}}):
            self.assertEqual([studio._games_own_hair(planner, k) for k in ("a", "bald", "theirs", "gone", None)], [False, True, False, False, False])
            # (2289) an elder's from Downloads that comes in no grey is known beforehand
            made = {"blue": None, "greyed": "g"}
            with mock.patch.object(studio, "MADE_HAIR_IN_GAME", True), mock.patch.object(studio, "_made_hair", lambda p, spec, stage: (made.get(spec["style"]), spec)), \
                    mock.patch.object(studio, "_pick_hair", lambda p, style, sex: "other"), \
                    mock.patch.object(studio, "photo_hair_db", lambda p: {"by_key": {"a": {"cc": False}, "bald": {"cc": False}, "blue": {"cc": True, "fam": 1}, "greyed": {"cc": True, "fam": 2}, "1c050000:00000001": {"cc": True, "fam": 3}}}):
                planner._hair_db = lambda: {"by_key": {"a": {}}, "parts": []}
                self.assertEqual([studio._hair_cant(planner, k, 4, "m") for k in ("a", "bald", "blue", "greyed", "1c050000:00000001", "gone")], [False, True, True, False, False, False])
                self.assertFalse(studio._hair_cant(planner, "blue", 3, "m"), "an adult wears it")

    def test_a_song_into_the_game_and_undo(self):
        """(0.76) A song sent in pieces, put in a station the game made, listed, refused while the game is open, and
        undone (the game folder a temporary one)."""
        import base64 as b64m
        import test_gamemusic
        from studio import dbpf_write
        game = os.path.join(self.data, "song game")
        for d in ("Downloads", os.path.join("Music", "pop")):
            os.makedirs(os.path.join(game, d))
        running = [False]
        song = test_gamemusic.mp3(3)
        send = lambda at, piece, total=len(song): self.req("POST", "/api/studio/gamesong/piece", {"at": at, "total": total, "b64": b64m.b64encode(piece).decode()})
        for body in ({"at": -1, "total": 5, "b64": "AAAA"}, {"at": 0, "total": 10 ** 9, "b64": "AAAA"}, {"at": 0, "total": 2, "b64": "AAAA"},
                     {"at": True, "total": 5, "b64": "AAAA"}, {"at": 0, "total": 5, "b64": "!!"}):
            self.assertEqual(self.req("POST", "/api/studio/gamesong/piece", body)[0], 400, body)
        self.assertEqual(self.req("GET", "/api/studio/gamesongs?hood=nowhere")[1]["stations"], [])
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g2"), lambda: running[0]))),                 mock.patch.object(studio, "_game_running", lambda: running[0]):
            self.assertEqual(self.req("GET", "/api/studio/gamesongs?hood=x")[1], {"stations": [{"key": "pop", "name": "Pop"}], "songs": []})
            half = len(song) // 2
            self.assertEqual(send(0, song[:half]), (200, {"have": half}))
            self.assertEqual(send(half + 5, song[half:])[0], 400)          # (a gap: refused)
            self.assertEqual(send(half, song[half:]), (200, {"have": len(song)}))
            for body in ({"station": "../pop", "total": len(song)}, {"station": "pop", "total": 0}):
                self.assertEqual(self.req("POST", "/api/studio/gamesong", dict(body, hood="x"))[0], 400)
            self.assertIn("wasn't all sent", self.req("POST", "/api/studio/gamesong", {"hood": "x", "station": "pop", "total": len(song) + 1})[1]["error"])
            self.assertIn("no station", self.req("POST", "/api/studio/gamesong", {"hood": "x", "station": "rock", "total": len(song)})[1]["error"])
            running[0] = True
            self.assertIn("is open", self.req("POST", "/api/studio/gamesong", {"hood": "x", "station": "pop", "total": len(song)})[1]["error"])
            running[0] = False
            code, got = self.req("POST", "/api/studio/gamesong", {"hood": "x", "station": "pop", "total": len(song), "name": "My <song>: 1"})
            self.assertEqual((code, got.get("file"), got.get("station_name"), got.get("seconds")), (200, "Sims 2 Tracker My song 1.mp3", "Pop", 3), got)
            with open(os.path.join(game, "Music", "pop", "Sims 2 Tracker My song 1.mp3"), "rb") as fh:
                self.assertEqual(fh.read(), song)
            self.assertIn("wasn't all sent", self.req("POST", "/api/studio/gamesong", {"hood": "x", "station": "pop", "total": len(song)})[1]["error"])   # (the piece file went)
            send(0, song)
            self.assertEqual(self.req("POST", "/api/studio/gamesong", {"hood": "x", "station": "pop", "total": len(song), "name": "My song 1"})[1]["file"], "Sims 2 Tracker My song 1 2.mp3")
            listed = self.req("GET", "/api/studio/gamesongs?hood=x")[1]["songs"]
            self.assertEqual([(r["file"], r["station"], r["state"]) for r in listed], [("Sims 2 Tracker My song 1.mp3", "pop", "saved"), ("Sims 2 Tracker My song 1 2.mp3", "pop", "saved")])
            send(0, song[:417] + b"junk" + song[421:])
            self.assertIn("damaged or unusual", self.req("POST", "/api/studio/gamesong", {"hood": "x", "station": "pop", "total": len(song)})[1]["error"])
            self.assertEqual(self.req("POST", "/api/studio/gamesong/undo", {"hood": "x", "file": "Sims 2 Tracker My song 1.mp3"}), (200, {"ok": True, "put_back": True}))
            self.assertEqual(sorted(os.listdir(os.path.join(game, "Music", "pop"))), ["Sims 2 Tracker My song 1 2.mp3"])
            self.assertIn("no record", self.req("POST", "/api/studio/gamesong/undo", {"hood": "x", "file": "Sims 2 Tracker My song 1.mp3"})[1]["error"])

    def test_a_song_on_the_radio_plays_as_scene_music(self):
        """(Phase 5, P9) A song put on the game's radio is listed with its id and played back from the station's folder
        ("radio:<id>", read only) for Scene's music and the video editor, until it's undone; a scene keeps it as its
        music, and a shared scene says it's left out."""
        import madefiles
        import test_gamemusic
        from studio import dbpf_write, sharing, videoedit
        os.makedirs(os.path.join(self.game, "Downloads"))
        os.makedirs(os.path.join(self.game, "Music", "pop"))
        made = dbpf_write.MadeFolder(os.path.join(self.game, "Downloads"), os.path.join(self.data, "studio", "games", madefiles.game_id(self.game)), lambda: False)
        song = test_gamemusic.mp3(3)
        made.save_song("Sims 2 Tracker Tune.mp3", song, "pop", "the song “Tune”")
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (self.game, "install", made)):
            listed = self.req("GET", "/api/studio/gamesongs?hood=x")[1]["songs"]
        sid = listed[0]["id"]
        self.assertRegex(sid, r"^[0-9a-f]{16}$")
        self.assertEqual(self.req("GET", "/api/studio/radiosong?id=" + sid), (200, song))
        for bad in ("", "../x", "0" * 16, sid.upper()):
            self.assertEqual(self.req("GET", "/api/studio/radiosong?id=" + bad)[0], 400, bad)
        doc = studio.check_scene({"v": 1, "name": "Radio", "hood": self.home, "sims": [], "items": [], "music": {"src": "radio:" + sid, "at": 0, "vol": 0.8, "name": "Tune"}})
        self.assertEqual(doc["music"]["src"], "radio:" + sid)
        self.assertTrue(videoedit.SOUND_SRC.fullmatch("radio:" + sid))
        sc = studio._scenes(mock.Mock(store=self.store))
        plan = sharing.Plan("scene", "A scene")
        sent = sharing._add_scene(plan, sc, sc.save(doc)["id"])
        self.assertEqual((sent["music"], plan.left_out[-1]), (None, sharing.RADIO_LEFT))   # (the song isn't sent, and that's said)
        made.undo("Sims 2 Tracker Tune.mp3", "music", "pop")
        self.assertEqual(self.req("GET", "/api/studio/radiosong?id=" + sid)[0], 400)   # (undone: not played any more)

    def test_a_recolour_into_the_game_and_undo(self):
        """(0.77) A hairstyle recoloured: refused for a bad key or colour, refused while the game is open,
        saved into the made folder (checked by the real checker), listed, and undone (the game's parts stood in for)."""
        import test_recolour
        from studio import dbpf_write
        for body in ({"key": "x", "kind": "hair", "small": False, "recipe": "#112233"}, {"key": "2c17b74a:00000001", "kind": "hair", "small": False, "recipe": "red"}, {"key": "2c17b74a:00000001"}):
            self.assertEqual(self.req("POST", "/api/studio/make", dict(body, hood="x"))[0], 400, body)
        self.assertIn("aren't read yet", self.req("POST", "/api/studio/make", {"hood": "x", "key": "2c17b74a:00000001", "kind": "hair", "small": False, "recipe": "#2a5adc"})[1]["error"])
        self.assertEqual(self.req("GET", "/api/studio/recolours?hood=nowhere"), (200, {"recolours": []}))
        game = os.path.join(self.data, "recolour game")
        os.makedirs(os.path.join(game, "Downloads"))
        running = [False]
        planner = mock.Mock(status=lambda: "ready", game_faces=lambda: object())
        fake, world = test_recolour.FakeGame(), test_recolour.world()    # (one world, as the server keeps it)
        with mock.patch.object(server.Handler, "_get_planner", lambda h: planner),                 mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g3"), lambda: running[0]))),                 mock.patch.object(studio, "_recolour_source", lambda planner, install: fake),                 mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: world),                 mock.patch.object(studio, "_game_running", lambda: running[0]):
            running[0] = True
            self.assertIn("is open", self.req("POST", "/api/studio/make", {"hood": "x", "key": "2c17b74a:00000001", "kind": "hair", "small": False, "recipe": "#2a5adc", "name": "Bea hair"})[1]["error"])
            running[0] = False
            code, got = self.req("POST", "/api/studio/make", {"hood": "x", "key": "2c17b74a:00000001", "kind": "hair", "small": False, "recipe": "#2a5adc", "name": "Bea's <hair>"})
            self.assertEqual((code, got.get("file"), got.get("tone"), got.get("parts")), (200, "Sims 2 Tracker Beas hair hair.package", "black", 3), got)   # (3 parts: 935, the game's grey with them)
            folder = os.path.join(game, "Downloads", dbpf_write.FOLDER)
            self.assertEqual(os.listdir(folder), ["Sims 2 Tracker Beas hair hair.package"])
            got = self.req("POST", "/api/studio/make", {"hood": "x", "key": "2c17b74a:00000001", "kind": "hair", "small": False, "recipe": "#2a5adc", "name": "Bea's <hair>"})[1]
            self.assertIn("already there", got.get("error", ""), got)     # (the same recolour again)
            self.assertEqual(len(os.listdir(folder)), 1)
            listed = self.req("GET", "/api/studio/recolours?hood=x")[1]["recolours"]
            self.assertEqual([(r["file"], r["state"]) for r in listed], [("Sims 2 Tracker Beas hair hair.package", "saved")])
            self.assertIn("no record", self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": "Sims 2 Tracker other.package"})[1]["error"])
            self.assertEqual(self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": "Sims 2 Tracker Beas hair hair.package"}), (200, {"ok": True, "put_back": True}))
            self.assertEqual(os.listdir(folder), [])
            self.assertEqual(self.req("GET", "/api/studio/recolours?hood=x")[1]["recolours"], [])
            # (8.37, item 27) Put it back: the kept copy saved again through MadeFolder.save, checked against the game as it
            # is now (a fresh world: the old one holds the file as written), and not offered twice; a changed copy refused
            name = "Sims 2 Tracker Beas hair hair.package"
            running[0] = True
            self.assertIn("is open", self.req("POST", "/api/studio/made/putback", {"hood": "x", "file": name})[1]["error"])
            running[0] = False
            self.assertIn("no copy", self.req("POST", "/api/studio/made/putback", {"hood": "x", "file": "Sims 2 Tracker other.package"})[1]["error"])
            with mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: test_recolour.world()):
                self.assertEqual(self.req("POST", "/api/studio/made/putback", {"hood": "x", "file": name}), (200, {"ok": True, "file": name, "what": "the hair recolour “Bea's hair”"}))
                self.assertEqual(os.listdir(folder), [name])
                self.assertEqual([r["file"] for r in self.req("GET", "/api/studio/recolours?hood=x")[1]["recolours"]], [name])
                self.assertIn("no copy", self.req("POST", "/api/studio/made/putback", {"hood": "x", "file": name})[1]["error"])
                self.assertEqual(self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": name}), (200, {"ok": True, "put_back": True}))
                home = os.path.join(self.data, "g3", "made")
                with open(os.path.join(home, "manifest.json"), encoding="utf-8") as f:
                    recs = [r for r in json.load(f)["made"] if r.get("undone")]
                self.assertEqual([bool(r["undone"].get("back")) for r in recs], [True, False])   # (the first put back, noted)
                newest = os.path.join(home, recs[1]["undone"]["kept"])
                with open(newest, "ab") as f:
                    f.write(b"x")
                self.assertIn("changed since", self.req("POST", "/api/studio/made/putback", {"hood": "x", "file": name})[1]["error"])
                self.assertEqual(os.listdir(folder), [])

    def test_a_recolour_made_again_keeps_the_hair_colour_it_had(self):
        """(1158) 8.83 files a dark near-grey as black where 8.82 said brown: undone and made again it changed colour, though a Sim could have worn it."""
        import dbpf
        import test_recolour
        from studio import dbpf_write, recolour
        game = os.path.join(self.data, "tone game")
        os.makedirs(os.path.join(game, "Downloads"))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g5", "made"), lambda: False)
        fake = test_recolour.FakeGame()
        def make(name="Bea"):
            got = self.req("POST", "/api/studio/make", {"hood": "x", "key": "2c17b74a:00000001", "kind": "hair", "small": False, "recipe": "#2f2e2f", "name": name})[1]
            pk = dbpf.Package(os.path.join(made.folder, got["file"]))
            tones = {p["hairtone"][:8] for p in (recolour.props_of(recolour.cpf_items(pk.data(e))) for e in pk.entries if e[0] == 0xEBCF3E27) if p["age"] != 16}
            made.undo(got["file"])
            return got["tone"], tones
        black, brown = ("black", {"00000001"}), ("brown", {"00000002"})
        with mock.patch.object(server.Handler, "_get_planner", lambda h: mock.Mock(status=lambda: "ready", game_faces=lambda: object())), \
                mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", made)), \
                mock.patch.object(studio, "_recolour_source", lambda planner, install: fake), mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: test_recolour.world()), \
                mock.patch.object(studio, "_game_running", lambda: False):
            with mock.patch.object(recolour, "nearest_hair", lambda c, elder=False: "brown"):   # (as 8.82 filed it)
                self.assertEqual(make(), brown)
            self.assertEqual(make(), brown, "the same one again")
            check = lambda name: self.req("POST", "/api/studio/make/check", {"hood": "x", "key": "2c17b74a:00000001", "kind": "hair", "small": False, "recipe": "#2f2e2f", "name": name})[1]
            self.assertEqual([(c["ok"], c["tone"]) for c in (check("Bea"), check("Cleo"))], [(True, "brown"), (True, "black")], "1213: Check says the colour the file gets")
            self.assertEqual(make("Cleo"), black, "another one goes by the colour")
            for r in made.manifest()["made"]:
                os.remove(os.path.join(made.home, r["undone"]["kept"]))
            self.assertEqual(make(), black, "no copy to go by")

    def test_something_just_made_can_be_shared(self):
        """(plan 204) made, then shared, both through their own routes: the recipe was written beside the game folder's record
        and looked for in the data folder, so Share refused everything as "from before 7.92", and Export all left it out."""
        import madefiles
        import test_recolour
        from studio import dbpf_write, share
        game = os.path.join(self.data, "share game")
        os.makedirs(os.path.join(game, "Downloads"))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "studio", "games", madefiles.game_id(game)), lambda: False)
        fake, world = test_recolour.FakeGame(), test_recolour.world()
        with mock.patch.object(server.Handler, "_get_planner", lambda h: mock.Mock(status=lambda: "ready", game_faces=lambda: object())), \
                mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", made)), mock.patch.object(studio, "_game_of", lambda h, hood: game), \
                mock.patch.object(studio, "_recolour_source", lambda planner, install: fake), mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: world), \
                mock.patch.object(studio, "_game_running", lambda: False):
            file = self.req("POST", "/api/studio/make", {"hood": "x", "key": "2c17b74a:00000001", "kind": "hair", "small": False, "recipe": "#2a5adc", "name": "Bea"})[1]["file"]
            for ask in ({"kind": "made", "made": [file], "hood": "x"}, {"kind": "made", "made": [file]}, {"kind": "all"}):
                plan = self.req("POST", "/api/studio/share/plan", ask)[1]
                self.assertEqual((plan.get("error"), plan.get("left_out")), (None, []), ask)
                got = self.req("POST", "/api/studio/share/make", ask)[1]
                self.assertNotIn("error", got, ask)
                with share.open_shared(os.path.join(self.data, "studio", "outgoing", got["token"], got["name"])) as s:
                    self.assertEqual([(r["name"], r["recipe"]) for r in s.json("made/recipes.json")], [("Bea", "#2a5adc")], ask)

    def test_what_a_sim_wears(self):
        """(8.38) a Sim's own hair and clothes for Make for the game: at their age, each once, hair first, and nothing
        that isn't in the game or Downloads any more."""
        import face3d
        self.assertEqual(self.req("GET", "/api/studio/make/worn.json?hood=x&guid=../x")[0], 400)
        k = "2c17b74a:%08x"
        info = {"outfits": {}, "outfits_by_age": {
            8: {1: {1: k % 1, 4: k % 2, 16: k % 3}, 32: {1: k % 1, 8: k % 4}, 16: {8: k % 9}},   # (9: gone from Downloads)
            2: {1: {8: k % 5}}}}
        planner = mock.Mock(_hair_db=lambda: {"by_key": {k % 1: {"name": "amhair_bob_red", "stem": "bob", "colour": "red"}}})
        out = lambda name, part: (name, "a.package", 8, 1, 0, part, 0)
        planner.install.idx = {"gzps": {k % 1: ("amhair_bob_red", "a.package")}, "outfits": {
            k % 2: out("aftopshirt_red", 4), k % 3: out("afbottompants_blue", 16), k % 4: out("afbodydress_blue", 8), k % 5: out("cfbodydress_red", 8)}}
        hood = {"sims": [{"guid": "00000001", "age": "Adult"}, {"guid": "00000002", "age": "Child"}]}
        with mock.patch.object(studio, "_make_ready", lambda *a: (planner, "install", mock.Mock(downloads=self.data))), \
                mock.patch.object(studio, "_cc_file", lambda *a: ""), mock.patch.object(face3d, "character_file", lambda d, g: g), \
                mock.patch.object(face3d, "character_info", lambda f: info), \
                mock.patch.object(type(self.store), "hood", lambda s, h: hood), mock.patch.object(server.Handler, "watcher", mock.Mock(hood_path=lambda h: "x"), create=True):
            got = self.req("GET", "/api/studio/make/worn.json?hood=x&guid=00000001")[1]["worn"]
            self.assertEqual([(x["kind"], x["key"], x["when"], x["what"]) for x in got],
                             [("hair", k % 1, "Everyday", "hair"), ("clothes", k % 2, "Everyday", "top"),
                              ("clothes", k % 3, "Everyday", "bottom"), ("clothes", k % 4, "Formal", "outfit")])
            got = self.req("GET", "/api/studio/make/worn.json?hood=x&guid=00000002")[1]["worn"]
            self.assertEqual([x["key"] for x in got], [k % 5])   # (the child's own, not the adult's)

    def test_make_for_the_game_routes(self):
        """(Make for the game, stage 1) hair and furniture colours through the maker's routes: bad requests refused,
        each picture painted by a recipe (a layer from the page as a PNG data URL), checked without saving, put in
        the game (furniture only while FURNITURE_IN_GAME is on), listed with its kind, and undone; (stage 2) make-up
        listed, planned and checked but never put in the game before its test."""
        import base64
        import test_furniture
        import test_makeup
        import test_recolour
        from studio import dbpf_write
        png = "data:image/png;base64," + base64.b64encode(paint_png(4, 4)).decode()
        for body in ({"kind": "skins", "key": "2c17b74a:00000001", "recipe": "#112233"}, {"kind": "hair", "key": "sofatest_cres", "recipe": "#112233"},
                     {"kind": "furniture", "key": "2c17b74a:00000001", "recipe": "#112233"}, {"kind": "hair", "key": "2c17b74a:00000001", "recipe": "red"},
                     {"kind": "hair", "key": "2c17b74a:00000001", "recipe": {"textures": [{"colour": "#112233", "layer": "http://x/y.png"}]}},
                     {"kind": "hair", "key": "2c17b74a:00000001", "recipe": {"textures": ["keep"] * 17}},
                     {"kind": "hair", "key": "2c17b74a:00000001", "recipe": {"textures": [], "more": 1}}):
            self.assertEqual(self.req("POST", "/api/studio/make/preview", dict(body, hood="x"))[0], 400, body)
        self.assertEqual(self.req("GET", "/api/studio/make/items.json?hood=x&kind=nothing")[0], 400)   # (an unknown kind)
        self.assertIn("aren't read yet", self.req("POST", "/api/studio/make/plan", {"hood": "x", "kind": "hair", "key": "2c17b74a:00000001"})[1]["error"])
        game = os.path.join(self.data, "maker game")
        os.makedirs(os.path.join(game, "Downloads"))
        planner = mock.Mock(status=lambda: "ready", game_faces=lambda: object(), _tid=lambda kind, name: "%s-%s" % (kind, name))
        hair, world = test_recolour.FakeGame(), test_recolour.world()
        sofa = test_furniture.FakeGame()
        sofa.models = lambda: ["sofatest_cres"]
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "studio", "games", "g4"), lambda: False)
        with mock.patch.object(server.Handler, "_get_planner", lambda h: planner), \
                mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", made)), \
                mock.patch.object(studio, "_recolour_source", lambda planner, install: hair), \
                mock.patch.object(studio, "_furniture_source", lambda planner, install: sofa), \
                mock.patch.object(studio, "_makeup_source", lambda planner, install: test_makeup.FakeGame()), \
                mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: test_makeup.world() if sofa_world[0] == "makeup" else test_furniture.world() if sofa_world[0] else world), \
                mock.patch.object(studio, "_game_running", lambda: False):
            sofa_world = [False]
            got = self.req("POST", "/api/studio/make/plan", {"hood": "x", "kind": "hair", "key": "2c17b74a:00000001"})[1]
            self.assertEqual((got["what"], got["parts"], got["tested"], len(got["textures"])), ("hair", 2, True, 1), got)
            self.assertEqual([t.split("-")[0] for t in got["textures"][0]["tids"]], ["t", "h", "ob"])   # (each id the 3D view may know it by)
            recipe = {"textures": [{"style": "ombre", "colour": "#2a5adc", "second": "#e0c080", "amount": 40, "layer": png}]}
            own = self.req("POST", "/api/studio/make/preview", dict({"hood": "x", "kind": "hair", "key": "2c17b74a:00000001", "recipe": {"textures": [{"colour": "#112233"}] * 2}, "size": 128}, own=True))[1]   # (8.47: Hold to compare, every kind)
            self.assertTrue(own.get("pictures"), own)
            got = self.req("POST", "/api/studio/make/preview", {"hood": "x", "kind": "hair", "key": "2c17b74a:00000001", "recipe": recipe, "size": 128})[1]
            pic = got["pictures"][0]
            self.assertEqual(len(base64.b64decode(pic["rgba"])), pic["w"] * pic["h"] * 4, got)
            self.assertEqual(self.req("POST", "/api/studio/make/preview", {"hood": "x", "kind": "hair", "key": "2c17b74a:00000001", "recipe": recipe, "size": 300})[0], 400)
            got = self.req("POST", "/api/studio/make/check", {"hood": "x", "kind": "hair", "key": "2c17b74a:00000001", "recipe": recipe})[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual(got["kinds"]["TXTR"], 1)
            self.assertFalse(os.path.isdir(os.path.join(game, "Downloads", dbpf_write.FOLDER)) and os.listdir(os.path.join(game, "Downloads", dbpf_write.FOLDER)))   # (checked, not saved)
            got = self.req("POST", "/api/studio/make", {"hood": "x", "kind": "hair", "key": "2c17b74a:00000001", "recipe": recipe, "name": "Ombre", "small": True})[1]
            self.assertEqual((got.get("file"), got.get("kind")), ("Sims 2 Tracker Ombre hair.package", "recolour"), got)
            self.assertIn("already there", self.req("POST", "/api/studio/make", {"hood": "x", "kind": "hair", "key": "2c17b74a:00000001", "recipe": recipe, "name": "Ombre"})[1]["error"])
            self.assertEqual(got["replaced_by"], [])
            # (Phase 5, P6) a default replacement in Downloads for the same hair: named by the check and after saving,
            # by the last Downloads check's name for it when it knew it, else by its file; never a reason to refuse
            swapped = test_recolour.world()
            swapped.add_download(test_recolour.CRES, os.path.join("Hair", "Default hair.package"))
            with mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: swapped):
                got = self.req("POST", "/api/studio/make/check", {"hood": "x", "kind": "hair", "key": "2c17b74a:00000001", "recipe": recipe})[1]
                self.assertTrue(got["ok"], got)
                self.assertEqual(got["replaced_by"], [{"file": os.path.join("Hair", "Default hair.package"), "name": "Default hair"}])
                got = self.req("POST", "/api/studio/make", {"hood": "x", "kind": "hair", "key": "2c17b74a:00000001", "recipe": recipe, "name": "Swapped", "small": True})[1]
                self.assertEqual([x["name"] for x in got["replaced_by"]], ["Default hair"], got)
                self.assertEqual(self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": got["file"]}), (200, {"ok": True, "put_back": True}))
            # (1107) a colour whose material's number is one of the game's own: its name steps on, by Check and by Put in the game
            from studio import recolour
            real = recolour.make
            for kind, key, what, word in (("hair", "2c17b74a:00000001", 0x49596978, "hair"), ("hair", "2c17b74a:00000001", 0x1C4A276C, "hair"),
                                          ("clothes", "2c17b74a:00000010", 0x49596978, "outfit"), ("clothes", "2c17b74a:00000010", 0xEBCF3E27, "outfit")):   # (a material, a texture, a part)
                seen = []
                with self.subTest(kind=kind, what=what), mock.patch.object(recolour, "make", lambda *a, **k: seen.append(real(*a, **k)) or seen[-1]):
                    body = {"hood": "x", "kind": kind, "key": key, "recipe": "#28aa46", "name": "Taken", "small": True}
                    got = self.req("POST", "/api/studio/make/check", body)[1]
                    self.assertTrue(got.get("ok"), got)
                    taken = test_recolour.world(*[(r[0], test_recolour.GAME, *r[2:4]) for r in seen[0]["resources"] if r[0] == what])
                    with mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: taken):
                        got = self.req("POST", "/api/studio/make/check", body)[1]
                        self.assertTrue(got["ok"], got)
                        got = self.req("POST", "/api/studio/make", body)[1]
                    self.assertEqual((got.get("file"), [r["name"] for r in seen[1:]]), ("Sims 2 Tracker Taken %s.package" % word, [seen[0]["name"] + "n2"] * 2), got)
                    self.assertEqual(self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": got["file"]}), (200, {"ok": True, "put_back": True}))
            kept = os.path.join(self.data, "kept-cc.json")
            with open(kept, "w", encoding="utf-8") as f:
                json.dump({"report": {"known": [{"id": "x", "name": "Smooth default hair", "files": ["Hair/Default hair.package"]}]}}, f)
            h = mock.Mock(store=mock.Mock(instances=lambda: [{"id": 3, "path": game}]), _cc_saved=lambda i: kept)
            rep = mock.Mock(replaced=[(1, 2, 3, os.path.join("Hair", "Default hair.package"))])
            self.assertEqual(studio._replaced_names(h, made, rep), [{"file": os.path.join("Hair", "Default hair.package"), "name": "Smooth default hair"}])
            # furniture: planned, shown and checked; refused while its game test is switched off, put in once it's on
            sofa_world[0] = True
            got = self.req("POST", "/api/studio/make/plan", {"hood": "x", "kind": "furniture", "key": "sofatest_cres"})[1]
            self.assertEqual(([t["subset"] for t in got["textures"]], got["tested"]), (["fabric", "frame"], True), got)
            self.assertEqual(got["textures"][0]["colours"], [["sofatest_fabric_red", "Red"], ["sofatest_fabric_blue", "Blue"]])
            green = {"hood": "x", "kind": "furniture", "key": "sofatest_cres", "recipe": {"textures": [{"colour": "#208040"}, "keep"]}, "starts": {"fabric": "sofatest_fabric_blue"}}
            own = self.req("POST", "/api/studio/make/preview", dict(green, own=True))[1]   # (8.47: Hold to compare, every kind)
            self.assertTrue(own.get("pictures"), own)
            self.assertEqual([p["index"] for p in self.req("POST", "/api/studio/make/preview", green)[1]["pictures"]], [0, 1])
            got = self.req("POST", "/api/studio/make/check", green)[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual(got["kinds"], {"TXTR": 1, "TXMT": 1, "MMAT": 2})
            with mock.patch.object(studio, "FURNITURE_IN_GAME", False):
                self.assertIn("test in the game", self.req("POST", "/api/studio/make", dict(green, name="Green"))[1]["error"])
            got = self.req("POST", "/api/studio/make", dict(green, name="Green"))[1]
            self.assertEqual((got.get("file"), got.get("kind")), ("Sims 2 Tracker Green furniture.package", "furniture"), got)
            # (E14, 1281) its recipe is kept, so it can be shared and opened again; then what was on screen, with its picture
            listed = self.req("GET", "/api/studio/recolours?hood=x")[1]["recolours"]
            mine = next(r for r in listed if r["kind"] == "furniture")
            self.assertEqual((mine["again"], mine["noshare"]), (True, ""), mine)
            again = "/api/studio/made/again.json?hood=x&file=" + got["file"].replace(" ", "%20")
            draft = self.req("GET", again)[1]["draft"]
            self.assertEqual((draft["kind"], draft["item"]["key"], draft["name"], draft["state"]["starts"], [r.get("colour") for r in draft["state"]["recipes"]]),
                             ("furniture", "sofatest_cres", "Green", {"fabric": "sofatest_fabric_blue"}, ["#208040", None]), draft)
            self.assertTrue(draft["state"]["recipes"][1]["keep"])
            shown = {"kind": "furniture", "item": {"key": "sofatest_cres"}, "name": "Green, as shown", "state": {"recipes": []}}
            self.assertEqual(self.req("POST", "/api/studio/made/again", {"hood": "x", "file": got["file"], "draft": shown, "pic": png}), (200, {"ok": True}))
            self.assertEqual(self.req("GET", again)[1]["draft"]["name"], "Green, as shown")
            self.assertEqual(self.req("GET", again.replace("again.json", "pic.json"))[1], {"png": png})
            self.assertEqual(self.req("POST", "/api/studio/made/again", {"hood": "x", "file": got["file"], "draft": shown, "pic": "x"})[0], 400)
            self.assertEqual(self.req("GET", "/api/studio/made/again.json?hood=x&file=nothing.package")[0], 400)
            self.assertEqual(self.req("GET", "/api/studio/make/drafts.json")[1]["drafts"], [])   # (not one to carry on)
            self.assertEqual(sorted((r["file"], r["kind"]) for r in listed), [("Sims 2 Tracker Green furniture.package", "furniture"), ("Sims 2 Tracker Ombre hair.package", "recolour")])
            self.assertEqual(self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": "Sims 2 Tracker Green furniture.package"}), (200, {"ok": True, "put_back": True}))
            self.assertEqual([r["kind"] for r in self.req("GET", "/api/studio/recolours?hood=x")[1]["recolours"]], ["recolour"])
            # (stage 2) make-up: listed, planned, shown, checked and put in the game since its game test (12 Dec 2026);
            # the route still refuses it while MAKEUP_IN_GAME is off
            sofa_world[0] = "makeup"
            got = self.req("GET", "/api/studio/make/items.json?hood=x&kind=makeup")[1]
            self.assertEqual(sorted((x["label"], x["what"], x["who"]) for x in got["items"]),
                             [("Bright pink", "lipstick", "everyone"), ("Bushy, black", "eyebrows", "everyone"), ("Eyeliner", "eyeliner", "everyone"),
                              ("Yellow", "eyeshadow", "everyone")], got)
            for word, label in (("lipstick", "Bright pink"), ("brows", "Bushy, black"), ("eyeshadow", "Yellow"),   # (1743: by what it is, as Find's hint says)
                                ("pink%20lipstick", "Bright pink"), ("lipstick%20%20pink", "Bright pink")):   # (1792: each word, in any order)
                self.assertEqual([x["label"] for x in self.req("GET", "/api/studio/make/items.json?hood=x&kind=makeup&find=" + word)[1]["items"]], [label], word)
            self.assertEqual(self.req("GET", "/api/studio/make/items.json?hood=x&kind=makeup&find=yellow%20lipstick")[1]["items"], [])   # (all of them)
            got = self.req("POST", "/api/studio/make/plan", {"hood": "x", "kind": "makeup", "key": test_makeup.LIP})[1]
            self.assertEqual((got["what"], got["tested"], got["ages"], len(got["textures"])), ("lipstick", True, ["Child", "Teen", "Adult", "Elder"], 1), got)
            blue = {"hood": "x", "kind": "makeup", "key": test_makeup.LIP, "recipe": "#2050d0", "name": "Blue"}
            own = self.req("POST", "/api/studio/make/preview", dict(blue, own=True))[1]   # (8.47: Hold to compare, every kind)
            self.assertTrue(own.get("pictures"), own)
            self.assertEqual([p["index"] for p in self.req("POST", "/api/studio/make/preview", blue)[1]["pictures"]], [0])
            got = self.req("POST", "/api/studio/make/check", blue)[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual(got["kinds"], {"TXTR": 1, "TXMT": 1, "XTOL": 1, "3IDR": 2, "BINX": 1})
            with mock.patch.object(studio, "MAKEUP_IN_GAME", False):
                self.assertIn("make-up waits for its test in the game", self.req("POST", "/api/studio/make", blue)[1]["error"])
            got = self.req("POST", "/api/studio/make", blue)[1]
            self.assertEqual(got.get("kind"), "makeup", got)
            listed = self.req("GET", "/api/studio/recolours?hood=x")[1]["recolours"]
            self.assertEqual(sorted(r["kind"] for r in listed), ["makeup", "recolour"])
            # (1697, 1698) one named for what it is isn't called it twice, and a second of the name is told from the first
            two = self.req("POST", "/api/studio/make", dict(blue, name="Blue lipstick", recipe="#30a040"))[1]
            self.assertEqual((got["file"], two.get("file")), ("Sims 2 Tracker Blue lipstick.package", "Sims 2 Tracker Blue lipstick 2.package"), two)
            what = {r["file"]: r["what"] for r in self.req("GET", "/api/studio/recolours?hood=x")[1]["recolours"]}
            self.assertEqual([what[x["file"]].endswith(" (2)") for x in (got, two)], [False, True], what)
            for x in (two, got):
                self.assertEqual(self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": x["file"]}), (200, {"ok": True, "put_back": True}))
            self.assertEqual([r["kind"] for r in self.req("GET", "/api/studio/recolours?hood=x")[1]["recolours"]], ["recolour"])
            # (stage 2) eye colours: their own list, planned with their strength, checked, put in the game (switched on
            # 12 Dec 2026, after their game test and the owner's yes to rule C; refused while EYES_IN_GAME is off)
            got = self.req("GET", "/api/studio/make/items.json?hood=x&kind=eyes")[1]
            self.assertEqual(sorted((x["label"], x["what"]) for x in got["items"]), [("Dark brown", "eye colour"), ("Green", "eye colour")], got)
            got = self.req("POST", "/api/studio/make/plan", {"hood": "x", "kind": "eyes", "key": test_makeup.EYE_G})[1]
            self.assertEqual((got["what"], got["tested"], got["genetic"]), ("eye colour", True, 2.0), got)
            self.assertEqual(self.req("POST", "/api/studio/make/plan", {"hood": "x", "kind": "makeup", "key": test_makeup.EYE_G})[0], 400)
            violet = {"hood": "x", "kind": "eyes", "key": test_makeup.EYE_G, "recipe": "#8030c0", "name": "Violet"}
            got = self.req("POST", "/api/studio/make/check", violet)[1]
            self.assertTrue(got["ok"], got)
            with mock.patch.object(studio, "EYES_IN_GAME", False):
                self.assertIn("eye colours aren't switched on in the tracker yet", self.req("POST", "/api/studio/make", violet)[1]["error"])
            # (rule C) Undo first names the Sims who carry it, and takes it out on a yes
            got = self.req("POST", "/api/studio/make", violet)[1]
            self.assertEqual(got.get("error"), None, got)
            file = got["file"]
            rec = next(r for r in self.req("GET", "/api/studio/recolours?hood=x")[1]["recolours"] if r["file"] == file)
            self.assertEqual((rec["kind"], rec["what"]), ("eyes", "the eye colour “Violet”"))
            fam = studio._eye_family(made, file)
            self.assertRegex(fam, r"^[0-9a-f]{8}-[0-9a-f]{4}-")
            seen = []
            with mock.patch.object(studio, "eye_carriers", lambda h, g, f: seen.append((g, f)) or [("Bea Test", "Pleasantview")]):
                got = self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": file})[1]
                self.assertEqual(got, {"ask": True, "what": "eyes", "count": 1, "sims": [{"name": "Bea Test", "hood": "Pleasantview"}]})
                self.assertEqual(seen, [(game, fam)])
                self.assertTrue(any(r["file"] == file for r in made.manifest()["made"] if r.get("state", "in") != "out"))
                self.assertTrue(os.path.isfile(os.path.join(game, "Downloads", dbpf_write.FOLDER, file)))
                got = self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": file, "confirm": True})[1]
                self.assertEqual(got.get("error"), None, got)
            self.assertFalse(os.path.isfile(os.path.join(game, "Downloads", dbpf_write.FOLDER, file)))
            # (who carries it: shown or hidden eye gene, only in this game's neighbourhoods)
            hoods = {"1~N001": {"name": "Pleasantview", "sims": [
                {"first": "Bea", "last": "Test", "genes": {"raw": {"3": ["", fam.upper()]}}},
                {"first": "Al", "last": "Other", "genes": {"raw": {"3": ["00000000-0000-0000-0000-000000000001", ""]}}},
                {"first": "", "last": "", "genes": {"raw": {"3": [fam, fam]}}}, {"first": "No", "genes": None}]},
                     "2~N002": {"name": "Elsewhere", "sims": [{"first": "Cy", "genes": {"raw": {"3": [fam, ""]}}}]}}
            store = mock.Mock(hoods=lambda: [{"id": k, "folder": k[2:], "name": ""} for k in hoods], hood=hoods.get)
            with mock.patch.object(studio, "_game_of", lambda h, k: game if k == "1~N001" else "other game"):
                self.assertEqual(studio.eye_carriers(mock.Mock(store=store), game, fam),
                                 [("A Sim with no name", "Pleasantview"), ("Bea Test", "Pleasantview")])
                # (8.37, item 27) a skin tone: the tone shown (gene 6) or either skin range gene (2), not the eye gene
                hoods["1~N001"]["sims"] += [{"first": "Di", "last": "Skin", "genes": {"raw": {"6": [fam, fam]}}},
                                            {"first": "Ed", "last": "Range", "genes": {"raw": {"2": ["x", fam]}}}]
                self.assertEqual(studio.eye_carriers(mock.Mock(store=store), game, fam, ("6", "2")), [("Di Skin", "Pleasantview"), ("Ed Range", "Pleasantview")])

    def test_make_skin_tones_routes(self):
        """(Phase 4b group 3) skin tones in Make for the game: the game's tones listed with their colours, planned,
        shown with the place On the scale would give, checked with the player's choice, never put in the game before
        their test in it (SKINS_IN_GAME); bad keys and choices refused."""
        import test_skins
        from studio import dbpf_write, skins
        game = os.path.join(self.data, "skin game")
        os.makedirs(os.path.join(game, "Downloads"))
        planner = mock.Mock(status=lambda: "ready", game_faces=lambda: object(), _tid=lambda kind, name: "%s-%s" % (kind, name))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g5"), lambda: False)
        fake = test_skins.FakeGame()
        with mock.patch.object(server.Handler, "_get_planner", lambda h: planner), \
                mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", made)), \
                mock.patch.object(studio, "_skin_source", lambda planner, install: fake), \
                mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: test_skins.world()), \
                mock.patch.object(skins, "genetic_on_scale", lambda src, target: 0.42), \
                mock.patch.object(studio, "_game_running", lambda: False), mock.patch.object(studio, "SKINS_IN_GAME", False):
            got = self.req("GET", "/api/studio/make/items.json?hood=x&kind=skins")[1]
            self.assertEqual([(x["key"], x["label"], x["what"]) for x in got["items"]], [(test_skins.MEDIUM, "Medium", "skin tone")], got)
            self.assertRegex(got["items"][0]["colour"], r"^#[0-9a-f]{6}$")
            got = self.req("POST", "/api/studio/make/plan", {"hood": "x", "kind": "skins", "key": test_skins.MEDIUM})[1]
            self.assertEqual((got["what"], got["parts"], got["tested"], got["from"]), ("skin tone", 11, False, "Medium"), got)
            tone = {"hood": "x", "kind": "skins", "key": test_skins.MEDIUM, "recipe": "#966450", "name": "Bea"}
            own = self.req("POST", "/api/studio/make/preview", dict(tone, own=True))[1]   # (8.47: Hold to compare, every kind)
            self.assertTrue(own.get("pictures"), own)
            got = self.req("POST", "/api/studio/make/preview", tone)[1]
            self.assertEqual(([p["index"] for p in got["pictures"]], got["genetic"]), ([0, 1], 0.42), "the face and the body")
            for g in ("off", "scale"):
                got = self.req("POST", "/api/studio/make/check", dict(tone, genetic=g))[1]
                self.assertTrue(got["ok"], got)
                self.assertEqual((got["kinds"]["SKIN"], got["kinds"]["GZPS"], got["kinds"]["IMG"]), (1, 11, 1))
            self.assertEqual(self.req("POST", "/api/studio/make/check", dict(tone, genetic="half"))[0], 400)
            self.assertEqual(self.req("POST", "/api/studio/make/plan", {"hood": "x", "kind": "skins", "key": "00000005-0000-0000-0000-000000000000"})[0], 400)
            self.assertEqual(self.req("POST", "/api/studio/make/check", dict(tone, recipe={"textures": ["keep"]}))[1], {"error": "Couldn't check it: a skin tone is one colour."})
            self.assertIn("skin tones wait for their test in the game", self.req("POST", "/api/studio/make", tone)[1]["error"])
            self.assertFalse(os.path.isdir(os.path.join(game, "Downloads", dbpf_write.FOLDER)) and os.listdir(os.path.join(game, "Downloads", dbpf_write.FOLDER)))
            # (8.37, item 27) on: Undo of a made tone first names the Sims who have it (shown or range genes), as eyes do
            with mock.patch.object(studio, "SKINS_IN_GAME", True):
                got = self.req("POST", "/api/studio/make", tone)[1]
                self.assertEqual(got.get("error"), None, got)
                file, fam = got["file"], studio._eye_family(made, got["file"], "SKIN")
                self.assertEqual(fam, got["family"].lower())
                seen = []
                with mock.patch.object(studio, "eye_carriers", lambda h, g, f, genes=("3",): seen.append((f, genes)) or [("Di Skin", "Pleasantview")]):
                    got = self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": file})[1]
                    self.assertEqual(got, {"ask": True, "what": "skin", "count": 1, "sims": [{"name": "Di Skin", "hood": "Pleasantview"}]})
                    self.assertEqual(seen, [(fam, ("6", "2"))])
                    self.assertEqual(self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": file, "confirm": True})[1], {"ok": True, "put_back": True})
        from studio import cc_check
        self.assertTrue(studio.SKINS_IN_GAME)   # (on in 8.11 after the 17-18 Dec Legacy copy sittings)
        self.assertNotIn(cc_check.T["SKIN"], cc_check.AWAITING_GAME_TEST)

    def test_make_walls_routes(self):
        """(Phase 6 extra) walls and floors in Make for the game: the game's listed, planned with their sizes and price,
        shown, checked with a GUID nothing has, and never put in the game before their test in it (COVERINGS_IN_GAME);
        bad sizes, prices and keys refused."""
        import test_coverings as tc
        from studio import dbpf_write
        game = os.path.join(self.data, "walls game")
        os.makedirs(os.path.join(game, "Downloads"))
        planner = mock.Mock(status=lambda: "ready", game_faces=lambda: object(), _tid=lambda kind, name: "%s-%s" % (kind, name))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g6"), lambda: False)
        with mock.patch.object(server.Handler, "_get_planner", lambda h: planner), \
                mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", made)), \
                mock.patch.object(studio, "_covering_source", lambda planner, install: tc.FakeGame()), \
                mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: tc.world()), \
                mock.patch.object(studio, "_game_running", lambda: False), mock.patch.object(studio, "COVERINGS_IN_GAME", False):
            got = self.req("GET", "/api/studio/make/items.json?hood=x&kind=walls")[1]
            self.assertEqual(sorted(x["what"] for x in got["items"]), ["floor", "wall"], got)
            wall = "%08x" % tc.WALL
            got = self.req("POST", "/api/studio/make/plan", {"hood": "x", "kind": "walls", "key": wall})[1]
            self.assertEqual((got["what"], got["tested"], got["sizes"], got["cost"]), ("wall", False, [[256, 512], [512, 1024]], 3), got)
            ask = {"hood": "x", "kind": "walls", "key": wall, "recipe": "#966450", "name": "Kitchen cream", "cost": 7, "description": "Warm."}
            own = self.req("POST", "/api/studio/make/preview", dict(dict(ask, tsize=[512, 1024]), own=True))[1]   # (8.47: Hold to compare, every kind)
            self.assertTrue(own.get("pictures"), own)
            got = self.req("POST", "/api/studio/make/preview", dict(ask, tsize=[512, 1024]))[1]
            self.assertEqual([p["index"] for p in got["pictures"]], [0], got)
            got = self.req("POST", "/api/studio/make/check", ask)[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual(got["kinds"], {"TXTR": 1, "TXMT": 1, "COVER": 1, "STR#": 1})
            for bad in ({"tsize": [256, 256]}, {"cost": 0}, {"cost": 501}):
                got = self.req("POST", "/api/studio/make/check", dict(ask, **bad))[1]
                self.assertIn("error", got, bad)
            self.assertTrue(self.req("POST", "/api/studio/make/check", dict(ask, description="Caf\u00e9"))[1].get("ok"), "an accent goes in plain (724)")
            self.assertEqual(self.req("POST", "/api/studio/make/plan", {"hood": "x", "kind": "walls", "key": "../wall"})[0], 400)
            self.assertIn("walls and floors wait for their test in the game", self.req("POST", "/api/studio/make", ask)[1]["error"])
            self.assertFalse(os.path.isdir(os.path.join(game, "Downloads", dbpf_write.FOLDER)) and os.listdir(os.path.join(game, "Downloads", dbpf_write.FOLDER)))
        # (8.04) switched on after Phase 6's Sitting 1: made, recorded as a covering, and undone
        from studio import cc_check
        self.assertTrue(studio.COVERINGS_IN_GAME)
        self.assertNotIn(cc_check.T["COVER"], cc_check.AWAITING_GAME_TEST)
        with mock.patch.object(server.Handler, "_get_planner", lambda h: planner), \
                mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", made)), \
                mock.patch.object(studio, "_covering_source", lambda planner, install: tc.FakeGame()), \
                mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: tc.world()), \
                mock.patch.object(studio, "_game_running", lambda: False):
            got = self.req("POST", "/api/studio/make", dict(ask, tsize=[512, 1024]))[1]
            self.assertEqual(got.get("kind"), "covering", got)
            self.assertTrue(os.path.isfile(os.path.join(made.folder, got["file"])))
            self.assertEqual(self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": got["file"]}), (200, {"ok": True, "put_back": True}))
            self.assertFalse(os.path.isfile(os.path.join(made.folder, got["file"])))

    def test_make_paintings_routes(self):
        """(Phase 6 extra) paintings: furniture's list kept to the game's paintings (only=paintings) under their own
        names, and a painting's plan saying where its picture is and which way up; other furniture as before."""
        import test_furniture as tf
        from studio import furniture
        game = os.path.join(self.data, "paint game")
        os.makedirs(os.path.join(game, "Downloads"))
        planner = mock.Mock(status=lambda: "ready", game_faces=lambda: object(), _tid=lambda kind, name: "%s-%s" % (kind, name))

        class Source(tf.PaintingGame):
            def models(self):
                return ["sofatest_cres", "chairtest_cres"]

            def records(self, model):
                return super().records("sofatest_cres" if model == "chairtest_cres" else model)
        src = Source(tf.UPRIGHT)
        with mock.patch.object(server.Handler, "_get_planner", lambda h: planner), \
                mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", None)), \
                mock.patch.object(studio, "_furniture_source", lambda planner, install: src), \
                mock.patch.dict(furniture.PAINTINGS, {"sofatest_cres": ("fabric", "Test painting")}):
            every = self.req("GET", "/api/studio/make/items.json?hood=x&kind=furniture")[1]
            self.assertEqual(sorted((x["key"], x["what"]) for x in every["items"]), [("chairtest_cres", "furniture"), ("sofatest_cres", "furniture")])
            got = self.req("GET", "/api/studio/make/items.json?hood=x&kind=furniture&only=paintings")[1]
            self.assertEqual([(x["key"], x["label"], x["what"]) for x in got["items"]], [("sofatest_cres", "Test painting", "painting")], got)
            got = self.req("POST", "/api/studio/make/plan", {"hood": "x", "kind": "furniture", "key": "sofatest_cres"})[1]
            self.assertEqual(got["painting"], {"part": 0, "box": [0.25, 0.0, 0.75, 1.0], "turn": 0, "mirror": False}, got)
            got = self.req("POST", "/api/studio/make/plan", {"hood": "x", "kind": "furniture", "key": "chairtest_cres"})[1]
            self.assertNotIn("painting", got)
            self.assertEqual(len(got["textures"]), 2)

    def test_lot_maker_routes(self):
        """(Phase 6 stage 2) the Lot maker: the sizes the game has templates for (plain ones only), the bin's picture,
        Check against the template, Put in the lot bin refused until its sitting (LOTS_IN_GAME), Undo; bad requests
        refused."""
        import test_lots as tl
        from studio import dbpf_write, lots
        game = os.path.join(self.data, "lot game")
        install = os.path.join(self.data, "lot install")
        os.makedirs(os.path.join(game, "Downloads"))
        os.makedirs(os.path.join(game, "LotCatalog"))
        open(os.path.join(game, "LotCatalog", "cx_00000001.package"), "wb").close()
        folder = os.path.join(install, "Base", "TSData", "Res", "LotTemplates")
        os.makedirs(folder)
        with open(os.path.join(folder, "LotTemplate30x30.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(tl.template()))
        played = tl.template(5, 5) + [(lots.T_PICTURE, tl.G, lots.PICTURES[0], 0, b"x")]
        with open(os.path.join(folder, "CommunityLotTemplate50x50.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(played))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g7"), lambda: False)
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, install, made)), \
                mock.patch.object(studio, "_game_running", lambda: False):
            got = self.req("GET", "/api/studio/lots/start.json?hood=x")[1]
            self.assertEqual((got["sizes"], got["tested"], got["made"], got["next"], got["bin"]),
                             ([{"kind": "home", "width": 30, "depth": 30}], True, [], "cx_00000002.package", True), got)
            ask = {"hood": "x", "kind": "home", "width": 30, "depth": 30, "name": "Maple Corner", "description": "Quiet."}
            got = self.req("POST", "/api/studio/lots/preview", ask)[1]
            self.assertEqual(got["tiles"], [30, 30])
            self.assertTrue(got["picture"].startswith("data:image/jpeg;base64,/9j/"))
            got = self.req("POST", "/api/studio/lots/check", ask)[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual((got["kinds"], got["next"]), ({"PART": 4, "LOT": 1, "BIN": 3, "PICTURE": 5}, "cx_00000002.package"))
            self.assertIn("isn't one the tracker knows", self.req("POST", "/api/studio/lots/check", dict(ask, kind="community", width=50, depth=50))[1]["error"])
            self.assertIn("has no home lot of 4 by 4", self.req("POST", "/api/studio/lots/check", dict(ask, width=40, depth=40))[1]["error"])
            self.assertIn("its name can have", self.req("POST", "/api/studio/lots/check", dict(ask, name="Caf\u00e9"))[1]["error"])
            for bad in ({"kind": "beach"}, {"width": 70}, {"width": "30"}, {"depth": 10}, {"name": 3}, {"description": None}):
                self.assertEqual(self.req("POST", "/api/studio/lots/check", dict(ask, **bad))[0], 400, bad)
                self.assertEqual(self.req("POST", "/api/studio/lots/put", dict(ask, **bad))[0], 400, bad)
            with mock.patch.object(studio, "LOTS_IN_GAME", False):   # (as it was before Sitting 1)
                self.assertIn("only after they've been tested", self.req("POST", "/api/studio/lots/put", ask)[1]["error"])
            self.assertEqual(sorted(os.listdir(os.path.join(game, "LotCatalog"))), ["cx_00000001.package"])
            self.assertTrue(studio.LOTS_IN_GAME)   # (on since 8.05: Sitting 1 part C)
            got = self.req("POST", "/api/studio/lots/put", ask)[1]
            self.assertEqual(got, {"ok": True, "file": "cx_00000002.package"})
            got = self.req("GET", "/api/studio/lots/start.json?hood=x")[1]
            self.assertEqual(([r["what"] for r in got["made"]], got["next"]), (["Maple Corner"], "cx_00000003.package"))
            self.assertIn("no record", self.req("POST", "/api/studio/lots/undo", {"hood": "x", "file": "cx_00000001.package"})[1]["error"])
            self.assertEqual(self.req("POST", "/api/studio/lots/undo", {"hood": "x", "file": "cx_00000002.package"})[1], {"ok": True, "put_back": True})
            self.assertEqual(sorted(os.listdir(os.path.join(game, "LotCatalog"))), ["cx_00000001.package"])
            self.assertEqual(self.req("GET", "/api/studio/lots/start.json?hood=x")[1]["made"], [])

    def test_lot_maker_leftover_sizes(self):
        """(r25) A community template saved from a played lot (its bin mark, pictures and imposter left in) is offered,
        without those parts, only once LEFTOVER_SIZES_IN_GAME is on; one whose street strip is the wrong size never is."""
        import test_lots as tl
        from studio import dbpf_write, lots
        game = os.path.join(self.data, "left game")
        install = os.path.join(self.data, "left install")
        os.makedirs(os.path.join(game, "Downloads"))
        os.makedirs(os.path.join(game, "LotCatalog"))
        folder = os.path.join(install, "EP1", "TSData", "Res", "LotTemplates")
        os.makedirs(folder)
        imposter = (lots.T_CRES, tl.G, 0xFFFB4CD4, 0, b"\x01\x00cResource" + bytes(20) + b"N004_Lot4!imposter_cres" + bytes(30))
        left = [(lots.T_BINMARK, tl.G, 0, 0, lots.BINMARK), (lots.T_PICTURE, tl.G, lots.PICTURES[0], 0, b"x"), imposter]
        with open(os.path.join(folder, "CommunityLotTemplate40x30.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(tl.built_template() + left))
        with open(os.path.join(folder, "CommunityLotTemplate50x50.package"), "wb") as f:     # (no street strip of its size)
            f.write(dbpf_write.package_bytes(tl.template(5, 5) + left))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g8"), lambda: False)
        ask = {"hood": "x", "kind": "community", "width": 40, "depth": 30, "name": "Maple Square", "description": ""}
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, install, made)), \
                mock.patch.object(studio, "_game_running", lambda: False):
            self.assertTrue(studio.LEFTOVER_SIZES_IN_GAME, "on since the 19 Dec sitting placed and opened one of each")
            with mock.patch.object(studio, "LEFTOVER_SIZES_IN_GAME", False):
                self.assertEqual(self.req("GET", "/api/studio/lots/start.json?hood=x")[1]["sizes"], [])
                self.assertIn("isn't one the tracker knows", self.req("POST", "/api/studio/lots/check", ask)[1]["error"])
            self.assertEqual(self.req("GET", "/api/studio/lots/start.json?hood=x")[1]["sizes"], [{"kind": "community", "width": 40, "depth": 30}])
            got = self.req("POST", "/api/studio/lots/check", ask)[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual(self.req("POST", "/api/studio/lots/put", ask)[1], {"ok": True, "file": "cx_00000001.package"})
            with open(os.path.join(game, "LotCatalog", "cx_00000001.package"), "rb") as f:
                self.assertNotIn(b"N004_Lot4!", f.read(), "the played lot's imposter left out")
            self.assertEqual(self.req("POST", "/api/studio/lots/undo", {"hood": "x", "file": "cx_00000001.package"})[1], {"ok": True, "put_back": True})
            self.assertEqual(os.listdir(os.path.join(game, "LotCatalog")), [])

    def test_a_family_and_their_home(self):
        """(Phase 6 extra) A family and their home: refused until Put in the lot bin is switched on; then the lot in the
        lot bin and each photo Sim in SavedSims, each recorded; all or nothing when one can't go in; Undo takes them
        all out again; bad requests refused."""
        import pkgwrite
        import test_lots as tl
        from studio import cc_check, dbpf_write, savedsim
        game = os.path.join(self.data, "family game")
        install = os.path.join(self.data, "family install")
        for d in ("Downloads", "LotCatalog"):
            os.makedirs(os.path.join(game, d))
        folder = os.path.join(install, "Base", "TSData", "Res", "LotTemplates")
        os.makedirs(folder)
        with open(os.path.join(folder, "LotTemplate30x30.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(tl.template()))
        ids = [self.req("POST", "/api/studio/photosim", {"sim": {"name": n, "sex": x, "fit": {}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black", "v": 2}})[1]["id"]
               for n, x in (("Dolma", "f"), ("Tenzin", "m"))]
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g11"), lambda: False)
        raw = pkgwrite.package_bytes([(0x12345678, 1, 1, 0, b"made")])
        refuse = []

        def make(planner, install, spec, names, age):
            if spec["name"] in refuse:
                raise savedsim.Cannot("their hair isn't in your game")
            return {"raw": raw, "file": "Sims 2 Tracker " + spec["name"], "age": age or "Adult", "held": 0, "kept_clothes": False, "hair": None}
        ok = lambda *a: cc_check.Report()
        planner = mock.Mock(status=lambda: "ready", game_faces=lambda: object())
        ask = {"hood": "x", "kind": "home", "width": 30, "depth": 30, "name": "Maple Corner", "description": "Quiet.",
               "sims": [{"id": ids[0], "age": "Adult"}, {"id": ids[1], "age": "Child"}]}
        listing = lambda d: sorted(os.listdir(os.path.join(game, d))) if os.path.isdir(os.path.join(game, d)) else []
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, install, made)), \
                mock.patch.object(studio, "_game_running", lambda: False), \
                mock.patch.object(server.Handler, "_get_planner", lambda h: planner), \
                mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: mock.Mock()), \
                mock.patch.object(savedsim, "make", make), \
                mock.patch.object(cc_check, "check_saved_sim", ok), mock.patch.object(cc_check, "check_saved_sim_file", ok):
            with mock.patch.object(studio, "LOTS_IN_GAME", False):   # (as it was before Sitting 1)
                self.assertIn("only after they've been tested", self.req("POST", "/api/studio/lots/family", ask)[1]["error"])
            self.assertEqual((listing("LotCatalog"), listing("SavedSims")), ([], []))
            with mock.patch.object(studio, "LOTS_IN_GAME", True):
                for bad in ({"sims": []}, {"sims": [{"id": "nope"}]}, {"sims": [{"id": ids[0], "age": "Toddler"}]}, {"sims": [{"id": ids[0], "x": 1}]},
                            {"sims": [{"id": ids[0]}] * 9}, {"sims": [{"id": "0" * 16}]}, {"width": "30"}):
                    self.assertEqual(self.req("POST", "/api/studio/lots/family", dict(ask, **bad))[0], 400, bad)
                refuse.append("Tenzin")
                got = self.req("POST", "/api/studio/lots/family", ask)[1]
                self.assertEqual(got, {"error": "Couldn't put them in the game: their hair isn't in your game (Tenzin). Nothing was put in."})
                self.assertEqual((listing("LotCatalog"), listing("SavedSims")), ([], []), "Dolma came out again")
                # (audit 20 Dec) a Sim that can't come out again is named, not "Nothing was put in"
                real_undo = made.undo

                def stuck(f, place, *a, **k):
                    if place == "savedsims":
                        raise dbpf_write.Refused("The Sims 2 is open.")
                    return real_undo(f, place, *a, **k)
                with mock.patch.object(made, "undo", stuck):
                    got = self.req("POST", "/api/studio/lots/family", ask)[1]
                self.assertEqual(got, {"error": "Couldn't put them in the game: their hair isn't in your game (Tenzin). Sims 2 Tracker Dolma "
                                                "stayed in the Sim Bin: open them in Studio and press Undo under In the game."})
                real_undo("Sims 2 Tracker Dolma.package", "savedsims")
                self.assertEqual(listing("SavedSims"), [])
                # (audit 20 Dec) anything unexpected takes the ones already in out again too
                refuse.clear()
                real_make = savedsim.make

                def broken(planner, install, spec, names, age):
                    if spec["name"] == "Tenzin":
                        raise RuntimeError("odd")
                    return make(planner, install, spec, names, age)
                with mock.patch.object(savedsim, "make", broken):
                    self.assertEqual(self.req("POST", "/api/studio/lots/family", ask)[0], 500)
                self.assertEqual((listing("LotCatalog"), listing("SavedSims")), ([], []), "Dolma came out again")
                self.assertIs(savedsim.make, real_make)
                # (audit 20 Dec) face details made with a Sim come out with them
                calls, undone = [], []

                def into(h, sc, b):
                    calls.append(b["id"])
                    return {"error": "Couldn't put them in the game: no."} if len(calls) == 2 else {"file": "a.package", "details": ["a details.package"]}
                with mock.patch.object(studio, "photo_sim_into_game", into), \
                        mock.patch.object(made, "undo", lambda f, place, *a, **k: undone.append((f, place))):
                    self.assertIn("Nothing was put in", self.req("POST", "/api/studio/lots/family", ask)[1]["error"])
                self.assertEqual(undone, [("a.package", "savedsims"), ("a details.package", "downloads")])
                with mock.patch.object(studio, "photo_sim_into_game", lambda h, sc, b: {"file": b["id"] + ".package", **({"off": ["acc"]} if b["id"] == ids[1] else {})}):
                    got = self.req("POST", "/api/studio/lots/family", ask)[1]   # (668: said for each Sim)
                self.assertEqual(got["off"], [{"name": "Tenzin", "off": ["acc"]}])
                made.undo(got["lot"], "lotcatalog")
                got = self.req("POST", "/api/studio/lots/family", ask)[1]
                self.assertEqual(got, {"ok": True, "lot": "cx_00000001.package", "sims": ["Sims 2 Tracker Dolma.package", "Sims 2 Tracker Tenzin.package"], "name": "Maple Corner"})
                self.assertEqual((listing("LotCatalog"), listing("SavedSims")), (["cx_00000001.package"], got["sims"]))
                self.assertEqual(sorted((r["place"], r["file"]) for r in made.manifest()["made"] if not r.get("undone")),
                                 [("lotcatalog", "cx_00000001.package"), ("savedsims", "Sims 2 Tracker Dolma.package"), ("savedsims", "Sims 2 Tracker Tenzin.package")])
                self.assertEqual(self.req("POST", "/api/studio/lots/family/undo", {"hood": "x", "lot": got["lot"], "sims": got["sims"]})[1], {"ok": True})
                self.assertEqual((listing("LotCatalog"), listing("SavedSims")), ([], []))
                self.assertIn("no record", self.req("POST", "/api/studio/lots/family/undo", {"hood": "x", "lot": got["lot"], "sims": []})[1]["error"])
                self.assertEqual(self.req("POST", "/api/studio/lots/family/undo", {"hood": "x", "lot": got["lot"], "sims": ["../x.package"]})[0], 400)

    def test_lot_maker_sims2pack(self):
        """(Phase 6 extra) Save as a Sims2Pack: refused until Put in the lot bin is switched on; then the same package
        Put writes, as the game packs a lot (one Lot file, the game's header, its manifest), saved through the shared
        file route and nothing written to the game; bad requests refused."""
        import sims2pack
        import test_lots as tl
        from studio import dbpf_write
        game = os.path.join(self.data, "pack game")
        install = os.path.join(self.data, "pack install")
        os.makedirs(os.path.join(game, "Downloads"))
        os.makedirs(os.path.join(game, "LotCatalog"))
        folder = os.path.join(install, "Base", "TSData", "Res", "LotTemplates")
        os.makedirs(folder)
        with open(os.path.join(folder, "LotTemplate30x30.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(tl.template()))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g9"), lambda: False)
        ask = {"hood": "x", "kind": "home", "width": 30, "depth": 30, "name": "Maple Corner?.", "description": "Quiet."}   # (? and a last . left out of the file name)
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, install, made)), \
                mock.patch.object(studio, "_game_running", lambda: False):
            with mock.patch.object(studio, "LOTS_IN_GAME", False):   # (as it was before Sitting 1)
                self.assertIn("only after they've been tested", self.req("POST", "/api/studio/lots/sims2pack", ask)[1]["error"])
            with mock.patch.object(studio, "LOTS_IN_GAME", True):
                for bad in ({"kind": "beach"}, {"width": "30"}, {"name": 3}):
                    self.assertEqual(self.req("POST", "/api/studio/lots/sims2pack", dict(ask, **bad))[0], 400, bad)
                got = self.req("POST", "/api/studio/lots/sims2pack", ask)[1]
                self.assertEqual(got.get("name"), "Maple Corner.Sims2Pack", got)
                st, raw = self.req("GET", "/api/studio/share/file?token=" + got["token"])
                self.assertEqual((st, len(raw), raw[:18]), (200, got["size"], sims2pack.MAGIC))
                path = os.path.join(self.data, "pack.Sims2Pack")
                with open(path, "wb") as f:
                    f.write(raw)
                pack = sims2pack.read(path)
                self.assertEqual((pack.type, [(p.name, p.type) for p in pack.files]), ("Lot", [("lotSegmentForUpload.sims", "Lot")]))
                built = studio._lot_build(None, studio.Scenes(self.data), ask, "x")[0]
                self.assertEqual(pack.files[0].read(), dbpf_write.package_bytes(built["resources"]))   # (what Put writes, byte for byte)
                self.assertEqual(os.listdir(os.path.join(game, "LotCatalog")), [])
                self.assertEqual(self.req("GET", "/api/studio/share/file?token=" + "0" * 32)[0], 400)

    def test_made_sims2pack(self):
        """(Phase 6 extra) made items and saved Sims as one Sims2Pack: each as the tracker recorded it, with the
        packager's type text; a tracker-made file a Sim needs goes in too, other Downloads content is only named; a file
        changed since, or undone, or not the tracker's, is refused, and so is a kind still switched off for the player's
        own game (walls, tables, face details: another player's game would take it with no tracker to undo it), and the
        made list offers it only when on; nothing in the game changes; bad requests refused."""
        import hashlib as hl
        import json as js
        import sims2pack
        import test_coverings as tc
        from studio import coverings, dbpf_write
        game = os.path.join(self.data, "mpack game")
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g10"), lambda: False)
        os.makedirs(made.folder)
        os.makedirs(made.saved_sims)
        os.makedirs(made.home)
        rows = []
        pkg = lambda n: dbpf_write.package_bytes([(0x11111111, 0x7FD5438F, n, 0, b"made %d" % n)])

        def put(place, name, raw, **rec):
            with open(os.path.join(made.saved_sims if place == "savedsims" else made.folder, name), "wb") as f:
                f.write(raw)
            rows.append({"file": name, "sha256": hl.sha256(raw).hexdigest(), "size": len(raw), "state": "saved", "undone": None,
                         "resources": [], "needs_downloads": [], **({"place": place} if place != "downloads" else {}), **rec})
        wall = dbpf_write.package_bytes([(coverings.COVER, 0x1C050000, 1, 0, tc.entry("wall", tc.WALL, "wall_test_cream"))])
        put("downloads", "Sims 2 Tracker Cream wall.package", wall, kind="covering", what="the wall “Cream”")
        put("downloads", "Sims 2 Tracker Blue hair.package", pkg(1), kind="recolour", what="the hair recolour “Blue”")
        put("downloads", "Sims 2 Tracker Old.package", pkg(2), kind="table", what="the table “Old”", undone={"at": 1})
        os.remove(os.path.join(made.folder, "Sims 2 Tracker Old.package"))   # (as Undo moves it out: one still there counts as in the game, 2374)
        put("downloads", "Sims 2 Tracker Moved.package", pkg(3), kind="decor", what="the decor “Moved”")
        with open(os.path.join(made.folder, "Sims 2 Tracker Moved.package"), "ab") as f:
            f.write(b"!")
        put("downloads", "Sims 2 Tracker Marks.package", pkg(5), kind="makeup", what="the face details “Marks”")
        put("downloads", "Sims 2 Tracker Rose.package", pkg(6), kind="makeup", what="the blush colour “Rose”")
        put("savedsims", "Anna Photo.package", pkg(4), what="the saved Sim “Anna”",
            needs_downloads=[[1, 2, 3, "Sims 2 Tracker made\\Sims 2 Tracker Blue hair.package"], [1, 2, 4, "Hair by Someone.package"]])
        with open(os.path.join(made.home, dbpf_write.MANIFEST), "w", encoding="utf-8") as f:
            js.dump({"made": rows}, f)
        ask = {"hood": "x", "files": [], "sims": ["Anna Photo.package"]}

        def pack_of(got):
            st, raw = self.req("GET", "/api/studio/share/file?token=" + got["token"])
            self.assertEqual((st, len(raw)), (200, got["size"]))
            path = os.path.join(self.data, "made.Sims2Pack")
            with open(path, "wb") as f:
                f.write(raw)
            return sims2pack.read(path)
        place = mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", made))
        with place, mock.patch.object(studio, "COVERINGS_IN_GAME", False), mock.patch.object(studio, "MEASURED_IN_GAME", False), \
                mock.patch.object(studio, "DECOR_IN_GAME", False), mock.patch.object(studio, "DETAILS_IN_GAME", False):
            for f in ("Sims 2 Tracker Cream wall.package", "Sims 2 Tracker Moved.package", "Sims 2 Tracker Marks.package"):
                self.assertIn("still waiting for its test in the game", self.req("POST", "/api/studio/made/sims2pack", dict(ask, sims=[], files=[f]))[1]["error"])
            self.assertNotIn("error", self.req("POST", "/api/studio/made/sims2pack", dict(ask, sims=[], files=["Sims 2 Tracker Rose.package"]))[1])
            listed = {r["file"]: r["pack"] for r in self.req("GET", "/api/studio/recolours?hood=x")[1]["recolours"]}
            self.assertEqual(listed, {"Sims 2 Tracker Cream wall.package": False, "Sims 2 Tracker Blue hair.package": True, "Sims 2 Tracker Moved.package": False,
                                      "Sims 2 Tracker Marks.package": False, "Sims 2 Tracker Rose.package": True}, "offered only when on")
        with place, mock.patch.object(studio, "COVERINGS_IN_GAME", True), mock.patch.object(studio, "MEASURED_IN_GAME", True), \
                mock.patch.object(studio, "DECOR_IN_GAME", True):
            got = self.req("POST", "/api/studio/made/sims2pack", ask)[1]
            self.assertNotIn("error", got)
            self.assertEqual((got["name"], got["needs"]), ("saved Sim Anna.Sims2Pack", ["Hair by Someone.package"]), got)
            pack = pack_of(got)
            self.assertEqual((pack.type, [(p.name, p.type) for p in pack.files]),
                             ("Sim", [("Anna Photo.package", "sim"), ("Sims 2 Tracker Blue hair.package", "Hairtone")]))
            self.assertEqual(pack.files[0].read(), pkg(4))
            got = self.req("POST", "/api/studio/made/sims2pack", dict(ask, sims=[], files=["Sims 2 Tracker Cream wall.package", "Sims 2 Tracker Blue hair.package"]))[1]
            pack = pack_of(got)
            self.assertEqual((got["name"], pack.type, [p.type for p in pack.files], pack.files[0].read()),
                             ("2 made items.Sims2Pack", "Object", ["WallPattern", "Hairtone"], wall))
            for f, why in (("Sims 2 Tracker Moved.package", "has changed since"), ("Sims 2 Tracker Old.package", "isn't one the tracker made"),
                           ("Other.package", "isn't one the tracker made")):
                self.assertIn(why, self.req("POST", "/api/studio/made/sims2pack", dict(ask, sims=[], files=[f]))[1]["error"])
            for bad in ({"files": "x"}, {"sims": []}, {"files": ["../x.package"]}, {"files": ["x.txt"]}, {"sims": ["a.package"] * 2},
                        {"sims": ["a%d.package" % i for i in range(51)]}, {"hood": 1}):
                self.assertEqual(self.req("POST", "/api/studio/made/sims2pack", dict(ask, **bad))[0], 400, bad)
        self.assertEqual(sorted(os.listdir(made.folder)), ["Sims 2 Tracker Blue hair.package", "Sims 2 Tracker Cream wall.package", "Sims 2 Tracker Marks.package",
                                                           "Sims 2 Tracker Moved.package", "Sims 2 Tracker Rose.package"])

    def test_lot_maker_room_routes(self):
        """(Phase 6 stage 2b) a lot with one room: placed on flat ground in the middle, walls and floor only from the
        game's catalogue, refused while ROOMS_IN_GAME is off even once lots are on; bad rooms refused."""
        import test_lots as tl
        from studio import dbpf_write
        game = os.path.join(self.data, "room game")
        install = os.path.join(self.data, "room install")
        os.makedirs(os.path.join(game, "Downloads"))
        os.makedirs(os.path.join(game, "LotCatalog"))
        folder = os.path.join(install, "Base", "TSData", "Res", "LotTemplates")
        os.makedirs(folder)
        with open(os.path.join(folder, "CommunityLotTemplate40x30.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(tl.built_template(bumps={(20, 15)})))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g8"), lambda: False)
        cov = {"walls": [{"guid": "2cd905d3", "name": '"Paste" Paint'}], "floors": [{"guid": "8d5b8978", "name": "Carpet"}, {"guid": "acc12d01", "name": "Lino"}],
               "roofs": [{"guid": "0cdcc049", "name": "Slate"}]}
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, install, made)), \
                mock.patch.object(studio, "_game_running", lambda: False), mock.patch.object(studio, "_lot_coverings", lambda install: cov):
            got = self.req("GET", "/api/studio/lots/start.json?hood=x")[1]
            self.assertEqual((got["walls"], got["floors"], got["roofs"], got["wall"], got["floor"], got["rooms_tested"]),
                             (cov["walls"], cov["floors"], cov["roofs"], "2cd905d3", "8d5b8978", True))
            self.assertEqual(got["roof"], "0cdcc049")   # (no Gray Slate in this catalogue: its first roof, never "the game's own")
            ask = {"hood": "x", "kind": "community", "width": 40, "depth": 30, "name": "Room lot", "description": "",
                   "room": {"width": 4, "depth": 4, "wall": "2cd905d3", "floor": "acc12d01"}}
            got = self.req("POST", "/api/studio/lots/preview", ask)[1]
            self.assertEqual(got["room"], [15, 13, 19, 17])     # (beside the bump at 20, 15)
            got = self.req("POST", "/api/studio/lots/check", ask)[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual(got["kinds"]["BUILT"], 21)
            self.assertEqual(self.req("POST", "/api/studio/lots/preview", dict(ask, room=None))[1]["room"], [])
            self.assertIn("no flat ground for a 28 × 4 room", self.req("POST", "/api/studio/lots/check", dict(ask, room=dict(ask["room"], width=28)))[1]["error"])
            self.assertIn("isn't in your game's catalogue", self.req("POST", "/api/studio/lots/check", dict(ask, room=dict(ask["room"], wall="2cc64250")))[1]["error"])
            for bad in ({"width": 1}, {"width": 41}, {"depth": "4"}, {"wall": "2CD905D3"}, {"floor": "acc12d0"}, {"more": 1}):
                self.assertEqual(self.req("POST", "/api/studio/lots/check", dict(ask, room=dict(ask["room"], **bad)))[0], 400, bad)
            self.assertEqual(self.req("POST", "/api/studio/lots/check", dict(ask, room=[4, 4]))[0], 400)
            self.assertTrue(studio.ROOMS_IN_GAME)   # (on since 8.05: Sitting 1 parts D and E)
            with mock.patch.object(studio, "LOTS_IN_GAME", True), mock.patch.object(studio, "ROOMS_IN_GAME", False):
                self.assertIn("lots with walls or floors go in the game only after", self.req("POST", "/api/studio/lots/put", ask)[1]["error"])
                self.assertEqual(os.listdir(os.path.join(game, "LotCatalog")), [])
                with mock.patch.object(studio, "ROOMS_IN_GAME", True):
                    self.assertEqual(self.req("POST", "/api/studio/lots/put", ask)[1], {"ok": True, "file": "cx_00000001.package"})
            self.assertEqual(os.listdir(os.path.join(game, "LotCatalog")), ["cx_00000001.package"])

    def test_a_video_in_a_painting_held_and_checked(self):
        """(8.47) a painting's video waits for its sitting, and a request its page never sends is refused."""
        ask = {"hood": "x", "kind": "furniture", "key": "paintinglargemetro_cres", "recipe": "#204060", "name": "Sea", "moving": {"part": 0, "across": 4, "down": 4, "fps": 5, "sheet": "data:image/png;base64,AAAA"}}
        with mock.patch.object(studio, "MOVING_IN_GAME", False):
            self.assertIn("waits for its test", self.req("POST", "/api/studio/make", ask)[1]["error"])
        for bad in ("x", {"part": "0", "sheet": ""}, {"part": 0, "sheet": "http://x"}):
            with self.assertRaises(studio.Bad):
                studio._moving_asked(None, "k", {"moving": bad})
        self.assertIsNone(studio._moving_asked(None, "k", {}))

    def test_new_shapes_held_and_bad_requests_refused(self):
        """(8.47) new shapes wait for their sitting, and only the page's own requests are taken (what they make: test_reshape)."""
        ask = {"hood": "x", "kind": "clothes", "key": "2c17b74a:00000001", "sliders": {"fit": 10}, "name": "Loose"}
        with mock.patch.object(studio, "SHAPES_IN_GAME", False):
            self.assertIn("wait for their test", self.req("POST", "/api/studio/shapes/put", ask)[1]["error"])
        for bad in ({"kind": "decor"}, {"key": "../x"}, {"key": 5}):
            self.assertEqual(self.req("POST", "/api/studio/shapes/plan", dict(ask, **bad))[0], 400, bad)
        self.assertEqual(set(studio.SHAPE_ROUTES) - set(studio.POST_ROUTES), set())
        note = {"kind": "clothes", "key": "2c17b74a:00000001"}
        studio._shape_note(self.data, "ab" * 32, note)
        self.assertEqual(studio._shape_note(self.data, "ab" * 32), note, "what it was made from, for Put it back")
        self.assertIsNone(studio._shape_note(self.data, "cd" * 32))

    def test_made_table_routes(self):
        """(Phase 6 stage 5) tables from their sizes: listed with their top's height, made and checked by Check, Put
        refused while MEASURED_IN_GAME is off or the checker holds OBJD (both, before 8.23), and saved and recorded
        (with Undo's kind) now both are lifted after the 19 Dec night sitting; requests the page never sends refused."""
        import test_measured as tm
        from studio import cc_check, dbpf_write, measured
        game = os.path.join(self.data, "tables game")
        os.makedirs(os.path.join(game, "Downloads"))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g11"), lambda: False)
        files = tm.scene_files()

        class Src:
            def objects(self):
                return tm.objects()
            scene = staticmethod(tm.scene_of(files))
            def heights(self):
                return {"endtable": tm.SLOT_Z}
        floors = {"floors": [["floor_fakewood", "Fake wood"], ["floor_fakestone", "Fake stone"]], "walls": []}
        tex = {"floor_fakewood": tm.FINISH, "floor_fakestone": tm.FRAME_FINISH}
        ask = {"hood": "x", "kind": "endtable", "width": 60, "depth": 45, "top": 4, "leg": 5, "base": "pedestal", "price": 150,
               "top_finish": "floor_fakewood", "frame_finish": "floor_fakestone", "name": "Oak side table", "description": "Small."}
        with mock.patch.dict(measured.KINDS, {"endtable": tm.KIND}, clear=True), \
                mock.patch.object(studio, "_make_ready", lambda h, sc, hood, doing: (object(), "install", made)), \
                mock.patch.object(studio, "_table_source", lambda planner, install: Src()), \
                mock.patch.object(studio, "room_materials", lambda planner: floors), \
                mock.patch.object(studio, "_cover_texture", lambda planner, name: tex.get(name)), \
                mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: tm.world()), \
                mock.patch.object(studio, "_game_running", lambda: False):
            got = self.req("GET", "/api/studio/tables.json?hood=x")[1]
            self.assertEqual(got["kinds"], [{"key": "endtable", "label": "End table", "height": 80}])
            self.assertEqual((got["finishes"], got["tested"]), (floors["floors"], True))
            got = self.req("POST", "/api/studio/tables/check", ask)[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual((got["height"], got["resources"]), (80, 15))
            self.assertLess(0, got["cost_medium"])   # (2395: at the game's Medium too, which the memory line asks by)
            self.assertLessEqual(got["cost_medium"], got["cost"])
            self.assertIn("from the list", self.req("POST", "/api/studio/tables/check", dict(ask, top_finish="floor_other"))[1]["error"])
            # (8.47) the other furniture: drawn from the server's own boxes, and held until its sitting
            from studio import madeshapes
            with mock.patch.dict(measured.KINDS, madeshapes.KINDS):
                sofa = dict(ask, kind="sofa", width=260, depth=80, top=90, leg=14, base="arms")
                got = self.req("POST", "/api/studio/tables/shape", sofa)[1]
                self.assertEqual((got["tiles"], len(got["boxes"]), {b[0] for b in got["boxes"]}), (3, 14, {"top", "frame"}))
                self.assertIn("back height", self.req("POST", "/api/studio/tables/shape", dict(sofa, top=10))[1]["error"])
                self.assertEqual(self.req("POST", "/api/studio/tables/shape", dict(sofa, base="four"))[0], 400)
                with mock.patch.object(studio, "FURNITURE_SIZES_IN_GAME", False):
                    self.assertIn("waits for its test", self.req("POST", "/api/studio/tables/put", sofa)[1]["error"])
                # (28 Dec 2026) what opens has a switch of its own, on since its sitting that day
                doors = dict(ask, kind="wardrobe", width=140, depth=84, top=210, leg=8, base="rail")
                got = self.req("POST", "/api/studio/tables/shape", doors)[1]
                self.assertEqual((got["tiles"], {b[0] for b in got["boxes"]}), (2, {"top", "frame"}))
                self.assertTrue(studio.MOVING_FURNITURE_IN_GAME)
                with mock.patch.object(studio, "MOVING_FURNITURE_IN_GAME", False):
                    self.assertIn("furniture that opens waits for its test", self.req("POST", "/api/studio/tables/put", doors)[1]["error"])
                with mock.patch.object(Src, "heights", lambda s: {k: 1.0 for k in measured.KINDS}):
                    told = {k["key"]: (k.get("tested"), k.get("opens")) for k in self.req("GET", "/api/studio/tables.json?hood=x")[1]["kinds"]}
                self.assertEqual((told["sofa"], told["wardrobe"], told["drawers"]), ((True, None), (True, True), (True, True)))
            # (29 Dec 2026) a bed: its frame with the game's own bedding drawn in it, and held if its switch is off
            from studio import madebeds
            with mock.patch.dict(measured.KINDS, madebeds.KINDS):
                bed = dict(ask, kind="doublebed", width=110, depth=65, top=5, leg=7, base="slats", legs="four", bedding="blue")
                got = self.req("POST", "/api/studio/tables/shape", bed)[1]
                self.assertEqual((got["tiles"], got["deep"], {b[0] for b in got["boxes"]}), (2, 3, {"top", "frame", "bedding"}))
                self.assertIn("headboard height must be from 60 to 180 cm", self.req("POST", "/api/studio/tables/shape", dict(bed, width=20))[1]["error"])
                for bad in ({"legs": "wheels"}, {"legs": None}, {"bedding": "silk"}, {"bedding": 3}, {"base": "arms"}):
                    self.assertEqual(self.req("POST", "/api/studio/tables/shape", dict(bed, **bad))[0], 400, bad)
                self.assertTrue(studio.BEDS_IN_GAME, "Sims have slept in both in the Legacy game")
                with mock.patch.object(studio, "BEDS_IN_GAME", False):
                    self.assertIn("a made bed waits for its test", self.req("POST", "/api/studio/tables/put", bed)[1]["error"])
                with mock.patch.object(Src, "heights", lambda s: {k: 1.0 for k in measured.KINDS}), mock.patch.object(Src, "bedding", lambda s: {"blue": "Blue"}, create=True):
                    told = next(k for k in self.req("GET", "/api/studio/tables.json?hood=x")[1]["kinds"] if k["key"] == "doublebed")
                self.assertEqual((told["tested"], told["bedding"], list(told["legs"])), (True, {"blue": "Blue"}, ["four", "solid"]))
            self.assertEqual(len(self.req("POST", "/api/studio/tables/shape", ask)[1]["boxes"]), 3, "a pedestal end table")
            # (plan 277) with the picture each finish wears, for the page's 3D view; none for a photo or a finish not in the list
            with mock.patch.object(studio, "_material_tex", lambda planner, name: "tex " + name):
                got = studio.tables_shape(dict(ask, frame_finish="photo"), object())
                self.assertEqual(got["looks"], {"top": "tex floor_fakewood", "frame": None})
            # (stage 6) the top's finish from the player's photo: a 256 by 256 PNG
            png = "data:image/png;base64," + base64.b64encode(studio.face3d_png(*tm.picture())).decode()
            got = self.req("POST", "/api/studio/tables/check", dict(ask, top_finish="photo", top_picture=png))[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual(got["resources"], 16, "and its own picture")
            self.assertIn("pick the part of your photo", self.req("POST", "/api/studio/tables/check", dict(ask, top_finish="photo"))[1]["error"])
            small = "data:image/png;base64," + base64.b64encode(studio.face3d_png(4, 4, bytes(64))).decode()
            self.assertIn("isn't 256 by 256", self.req("POST", "/api/studio/tables/check", dict(ask, top_finish="photo", top_picture=small))[1]["error"])
            self.assertEqual(self.req("POST", "/api/studio/tables/check", dict(ask, top_finish="photo", top_picture=5))[0], 400)
            self.assertIn("width must be from 30 to 98", self.req("POST", "/api/studio/tables/check", dict(ask, width=120))[1]["error"])
            for bad in ({"kind": "sofa"}, {"base": "three"}, {"name": 5}):
                self.assertEqual(self.req("POST", "/api/studio/tables/check", dict(ask, **bad))[0], 400, bad)
            self.assertTrue(studio.MEASURED_IN_GAME)
            self.assertNotIn(cc_check.T["OBJD"], cc_check.AWAITING_GAME_TEST)
            with mock.patch.object(studio, "MEASURED_IN_GAME", False):   # (as before 8.23)
                self.assertIn("made tables wait for their test", self.req("POST", "/api/studio/tables/put", ask)[1]["error"])
            with mock.patch.object(cc_check, "AWAITING_GAME_TEST", cc_check.AWAITING_GAME_TEST | {cc_check.T["OBJD"]}):   # (held, as before 8.23)
                self.assertIn("a made table or decor goes into the game only after", self.req("POST", "/api/studio/tables/put", ask)[1]["error"])
            got = self.req("POST", "/api/studio/tables/put", ask)[1]
            self.assertEqual(got["file"], "Sims 2 Tracker Oak side table.package", got)
            self.assertEqual([r["kind"] for r in made.manifest()["made"]], ["table"])
            self.assertEqual(self.req("POST", "/api/studio/tables/put", ask)[1]["error"], studio.SAME_THERE, "2237: the same again")
            self.assertIn("table", studio.MADE_KINDS)
            self.assertEqual(os.listdir(os.path.join(game, "Downloads")), ["Sims 2 Tracker made"])
            with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", made)):
                listed = self.req("GET", "/api/studio/recolours?hood=x")[1]
                self.assertEqual([(r["kind"], r["noshare"]) for r in listed["recolours"]], [("table", "sizes")], listed)   # (2238: making it again never helped)
                self.assertNotIn("error", self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": got["file"]})[1])
            self.assertEqual(os.listdir(os.path.join(game, "Downloads", "Sims 2 Tracker made")), [], "Undo took it out")

    def test_made_decor_routes(self):
        """(Phase 6 stage 6) decor from a photo: its shape for the page to draw, made and checked by Check, Put refused
        while DECOR_IN_GAME is off, saved and recorded with it on (8.24); the model offered only when its files are here
        and match; requests the page never sends refused, and a table request can't ask for decor."""
        import base64 as b64
        import test_measured as tm
        import test_photoshape as tp
        from studio import cc_check, dbpf_write, measured
        game = os.path.join(self.data, "decor game")
        os.makedirs(os.path.join(game, "Downloads"))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g12"), lambda: False)
        files = tm.scene_files()

        class Src:
            def objects(self):
                return tm.objects()
            scene = staticmethod(tm.scene_of(files))
        png = "data:image/png;base64," + base64.b64encode(studio.face3d_png(*tm.picture())).decode()
        ask = {"hood": "x", "way": "turned", "profile": tp.PROFILE, "width": 30, "height": 45, "turn": 0, "detail": 1200, "smooth": 1,
               "price": 60, "picture": png, "name": "Painted jug", "description": "From a photo."}
        with mock.patch.dict(measured.KINDS, {"decor": tm.DECOR, "endtable": tm.KIND}, clear=True), \
                mock.patch.object(studio, "_make_ready", lambda h, sc, hood, doing: (object(), "install", made)), \
                mock.patch.object(studio, "_table_source", lambda planner, install: Src()), \
                mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: tm.world()), \
                mock.patch.object(studio, "_game_running", lambda: False):
            info = self.req("GET", "/api/studio/decor.json?hood=x")[1]
            self.assertEqual((info["height"], info["detail"], info["tested"]), ([5, 200], [200, 2000], True), "on since 8.24")
            self.assertEqual((info["model"]["here"], info["model"]["offered"]), (False, True), "no model here, and offered (models-2)")
            self.assertEqual(self.req("GET", "/api/studio/decor/model?file=decoder.onnx")[0], 404)
            got = self.req("POST", "/api/studio/decor/shape", ask)[1]
            self.assertEqual((got["height"], got["across"]), (45, [30, 30]), got.get("error"))
            self.assertEqual(len(got["faces"]) // 3, got["triangles"])
            self.assertEqual(len(got["pos"]), len(got["uv"]))
            got = self.req("POST", "/api/studio/decor/shape", dict(ask, way="model", grid=b64.b64encode(tp.ball()).decode(), n=40, detail=500))[1]
            self.assertLessEqual(got["triangles"], 500)
            self.assertIn("height must be from 5 to 200", self.req("POST", "/api/studio/decor/shape", dict(ask, height=300))[1]["error"])
            self.assertIn("couldn't be read", self.req("POST", "/api/studio/decor/shape", dict(ask, way="model", grid="!!", n=40))[1]["error"])
            got = self.req("POST", "/api/studio/decor/check", ask)[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual(got["height"], 45)
            self.assertIn("pick the part of your photo", self.req("POST", "/api/studio/decor/check", dict(ask, picture="x"))[1]["error"])
            for bad in ({"way": "drawn"}, {"height": "45"}, {"detail": 1.5}, {"profile": "x"}, {"price": None}, {"name": 5},
                        {"way": "model", "grid": 5, "n": 40}):
                self.assertEqual(self.req("POST", "/api/studio/decor/check", dict(ask, **bad))[0], 400, bad)
            self.assertEqual(self.req("POST", "/api/studio/decor/shape", dict(ask, smooth="1"))[0], 400)
            table = {"hood": "x", "kind": "decor", "width": 60, "depth": 45, "top": 4, "leg": 5, "base": "four", "price": 150,
                     "top_finish": "a", "frame_finish": "b"}
            self.assertEqual(self.req("POST", "/api/studio/tables/check", table)[0], 400, "decor isn't a table")
            self.assertTrue(studio.DECOR_IN_GAME)   # (8.24, the 19 Dec late sitting)
            with mock.patch.object(studio, "DECOR_IN_GAME", False):   # (as before 8.24: tables on doesn't let decor in)
                self.assertIn("made decor waits for its test", self.req("POST", "/api/studio/decor/put", ask)[1]["error"])
            with mock.patch.object(cc_check, "AWAITING_GAME_TEST", cc_check.AWAITING_GAME_TEST | {cc_check.T["OBJD"]}):
                self.assertIn("a made table or decor goes into the game only after", self.req("POST", "/api/studio/decor/put", ask)[1]["error"])
            got = self.req("POST", "/api/studio/decor/put", ask)[1]
            self.assertEqual(got["file"], "Sims 2 Tracker Painted jug decor.package", got)
            self.assertEqual([r["kind"] for r in made.manifest()["made"]], ["decor"])
            self.assertIn("decor", studio.MADE_KINDS)
            with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", made)):
                self.assertNotIn("error", self.req("POST", "/api/studio/recolour/undo", {"hood": "x", "file": got["file"]})[1])
            self.assertEqual(os.listdir(os.path.join(game, "Downloads", "Sims 2 Tracker made")), [], "Undo took it out")
        # the model's files: offered only when every one is here and matches
        root = os.path.join(self.data, "studio", "models", "triposr")
        os.makedirs(root, exist_ok=True)
        import hashlib
        fake = [dict(m, size=4, sha256=hashlib.sha256(m["name"].encode()[:4]).hexdigest()) for m in studio.SHAPE_MODEL]
        with mock.patch.object(studio, "SHAPE_MODEL", fake):
            for m in fake[:-1]:
                with open(os.path.join(root, m["name"]), "wb") as f:
                    f.write(m["name"].encode()[:4])
            self.assertFalse(self.req("GET", "/api/studio/decor.json?hood=x")[1]["model"]["here"], "one file missing")
            with open(os.path.join(root, fake[-1]["name"]), "wb") as f:
                f.write(b"xxxx")
            self.assertFalse(self.req("GET", "/api/studio/decor.json?hood=x")[1]["model"]["here"], "one file doesn't match")
            with open(os.path.join(root, fake[-1]["name"]), "wb") as f:
                f.write(fake[-1]["name"].encode()[:4])
            self.assertTrue(self.req("GET", "/api/studio/decor.json?hood=x")[1]["model"]["here"])
            st, body = self.req("GET", "/api/studio/decor/model?file=decoder.onnx")[:2]
            self.assertEqual((st, body), (200, b"deco"))
            self.assertEqual(self.req("GET", "/api/studio/decor/model?file=..%5Ctracker.db")[0], 404)

    def test_photo_to_3d_model_download(self):
        """(Phase 6 stage 6) The photo-to-3D model from the tracker's GitHub pre-release models-2, pinned: its six files
        by name, size and SHA-256 (as the plan chat checked them on the release, 16 Dec), 514 MB in all, each URL one
        online.fetch_model trusts. On the player's click only the files not here and matching are fetched, each
        checked; a wrong one isn't kept; a request with a body is refused; with no URL nothing is fetched."""
        import hashlib
        from studio import online
        base = "https://github.com/Albinoboy64/sims2-tracker/releases/download/models-2/"
        self.assertEqual(studio.SHAPE_MODEL_URL, base)
        self.assertEqual([(m["name"], m["size"], m["sha256"]) for m in studio.SHAPE_MODEL], [
            ("triplane_q8.onnx", 885712, "7721f5a45e79e02de8c6e909c21fb8e922fd0b594038a8fc1cfefa42c79ad6d5"),
            ("triplane_q8.onnx.data", 483785728, "50bf9b1c1218dc2c7fb6051d0d2cb7a48a1c5f75cc86e67a9d0e09a931298e35"),
            ("decoder.onnx", 173796, "6ff43581f1d2b46aa61764c2729a8d33985b51cb6c8088cf36ffee3fd70355eb"),
            ("ort.webgpu.min.mjs", 70742, "329cd956772397a1aedd668e911195d39afefb182f6fc14aafa4f08ac8d8f379"),
            ("ort-wasm-simd-threaded.asyncify.mjs", 53457, "59cf781530e1a16df2a291d78798e3ec1152467edaec402d6f9599d85047c302"),
            ("ort-wasm-simd-threaded.asyncify.wasm", 28747738, "ca319e9539cd0f1e291cf56074760121eaf39650f5dbf84b6e52c07f4b2944ec")])
        self.assertTrue(all(online.model_trusted(base + m["name"]) for m in studio.SHAPE_MODEL))
        info = self.req("GET", "/api/studio/decor.json?hood=x")[1]["model"]
        self.assertEqual((info["offered"], info["mb"], info["job"]["state"]), (True, 514, "idle"))
        root = os.path.join(self.data, "studio", "models", "triposr")
        os.makedirs(root, exist_ok=True)
        body = {m: m.encode()[:4] for m in ("triplane_q8.onnx", "decoder.onnx")}
        fake = [dict(name=n, size=4, sha256=hashlib.sha256(b).hexdigest()) for n, b in body.items()]
        with open(os.path.join(root, "decoder.onnx"), "wb") as f:
            f.write(body["decoder.onnx"])   # (already here and right: not fetched again)
        asked = []

        class Reply(io.BytesIO):
            def __init__(self, url, raw):
                super().__init__(raw)
                self.url = url

            def geturl(self):
                return self.url

        def opener(url):
            asked.append(url)
            return Reply(url, serve.get(url.rsplit("/", 1)[1], b"????"))
        serve = dict(body)
        wait = lambda: [time.sleep(0.02) for _ in range(500) if studio._shape_job.get("state") == "running"]
        with mock.patch.object(studio, "SHAPE_MODEL", fake), mock.patch.object(online, "_open_model", opener), \
                mock.patch.dict(studio._shape_job, {"state": "idle"}, clear=True):
            self.assertEqual(self.req("POST", "/api/studio/decor/model/get", {"x": 1})[0], 400)
            serve["triplane_q8.onnx"] = b"bad!"
            self.assertEqual(self.req("POST", "/api/studio/decor/model/get", {})[1]["job"]["state"], "running")
            wait()
            self.assertEqual((studio._shape_job["state"], asked), ("error", [base + "triplane_q8.onnx"]))
            self.assertIn("damaged or changed", studio._shape_job["error"])
            self.assertFalse(os.path.exists(os.path.join(root, "triplane_q8.onnx")), "a wrong file isn't kept")
            serve["triplane_q8.onnx"] = body["triplane_q8.onnx"]
            self.req("POST", "/api/studio/decor/model/get", {})
            wait()
            self.assertEqual(studio._shape_job["state"], "done")
            got = self.req("GET", "/api/studio/decor.json?hood=x")[1]["model"]
            self.assertEqual((got["here"], got["job"]["state"]), (True, "done"))
            self.assertEqual(self.req("POST", "/api/studio/decor/model/get", {})[1], {"job": {"state": "done"}})
            self.assertEqual(asked, [base + "triplane_q8.onnx"] * 2, "only what wasn't here, never twice")
            with mock.patch.object(studio, "SHAPE_MODEL_URL", ""):
                self.assertIn("isn't offered yet", self.req("POST", "/api/studio/decor/model/get", {})[1]["error"])

    def test_lot_maker_building_routes(self):
        """(Phase 6 stage 7) From a real building: the buildings near a typed place (the map service only asked then,
        with that place) or in a map file, nearest first, with the credit; one proposed for the game's lot sizes;
        requests the page never sends refused, and nothing read from or written to the game."""
        import test_building as tb
        from studio import osm_outline
        with open(os.path.join(tb.DATA, "real_cambridge_lodge_and_garage.json"), "rb") as f:
            data = f.read()
        asked = []

        def fetch(lat, lon, radius_m=60, cache_dir=None, told=None):
            asked.append((lat, lon, radius_m, cache_dir))
            told["kept"] = 5.0
            return data
        with mock.patch.object(osm_outline, "fetch_area", fetch):
            got = self.req("POST", "/api/studio/lots/area", {"place": "https://www.openstreetmap.org/#map=19/52.19950/0.10967"})[1]
            self.assertEqual(asked, [(52.1995, 0.10967, studio.AREA_RADIUS, os.path.join(self.data, "studio", "osm"))])
            self.assertEqual(got["credit"], "Map data © OpenStreetMap contributors, ODbL")
            self.assertEqual((got["centre"], got["kept"]), ([52.1995, 0.10967], 5.0), "with when it's from, if the service didn't answer (722)")
            self.assertEqual(got["buildings"][0]["id"], "way/160958920", "the garage at the place given comes first")
            first = got["buildings"][0]
            self.assertEqual((first["kind"], first["roof"], first["levels"]), ("garage", "", None))
            searched = []

            def find(text, cache_dir=None):   # (8.37, item 35) an address or postcode, through OpenStreetMap's search
                searched.append((text, cache_dir))
                return (52.1995, 0.10967, "The Old Lodge, Cambridge") if text == "CB3 9AX" else None
            with mock.patch.object(osm_outline, "find_place", find):
                self.assertIn("doesn't know it", self.req("POST", "/api/studio/lots/area", {"place": "the old lodge"})[1]["error"])
                self.assertEqual(len(asked), 1, "no map asked for a place the search doesn't know")
                self.assertIn("type an address", self.req("POST", "/api/studio/lots/area", {"place": "https://example.com/somewhere"})[1]["error"])
                self.assertEqual(len(searched), 1, "a link without a position isn't searched for")
                by_code = self.req("POST", "/api/studio/lots/area", {"place": " CB3 9AX "})[1]
                self.assertEqual((by_code["found"], by_code["centre"], searched[-1]), ("The Old Lodge, Cambridge", [52.1995, 0.10967], ("CB3 9AX", os.path.join(self.data, "studio", "osm"))))
                self.assertEqual(len(asked), 2)
            del asked[1:]
            from_file = self.req("POST", "/api/studio/lots/area", {"file": base64.b64encode(data).decode()})[1]
            self.assertEqual(len(asked), 1, "a map file is read here")
            self.assertEqual({b["id"] for b in from_file["buildings"]}, {b["id"] for b in got["buildings"]})
            self.assertIsNone(from_file["centre"])
            self.assertEqual(self.req("POST", "/api/studio/lots/area", {"file": base64.b64encode(b"<osm><way").decode()})[1]["error"],
                             "Couldn't read that map file. Try exporting it again from openstreetmap.org.", "(8.35) in plain words")
            for bad in ({}, {"place": "1.5, 2.5", "file": ""}, {"place": 5}, {"file": "!!"}):
                self.assertEqual(self.req("POST", "/api/studio/lots/area", bad)[0], 400, bad)

        def busy(*a, **k):
            raise ValueError("Couldn't get the map: OpenStreetMap's map service is busy. Try again in a minute.")
        with mock.patch.object(osm_outline, "fetch_area", busy):
            self.assertIn("is busy", self.req("POST", "/api/studio/lots/area", {"place": "52.2, 0.1"})[1]["error"])
        garage = first
        ask = {"hood": "x", "kind": "home", "turn": None, "building": {k: garage[k] for k in ("outline", "holes", "levels", "height", "kind")} | {"roof": None}}
        with mock.patch.object(studio, "_lot_place", lambda h, sc, hood: ("game", "install", None, {})), \
                mock.patch.object(studio, "_lot_sizes", lambda temps: tb.SIZES):
            got = self.req("POST", "/api/studio/lots/building", ask)[1]
            self.assertEqual((got["template"], got["roof"], got["storeys"]), ([20, 20], "gable", 1), got)
            plain = self.req("POST", "/api/studio/lots/building", dict(ask, turn=0))[1]
            turned = self.req("POST", "/api/studio/lots/building", dict(ask, turn=1))[1]
            self.assertEqual((turned["turn"], turned["across"]), (1, plain["across"][::-1]))
            self.assertIn("Couldn't build it: on the grid it's", self.req("POST", "/api/studio/lots/building", dict(ask, building=dict(ask["building"], outline=tb.box(60, 8))))[1]["error"])
            for bad in ({"kind": "flat"}, {"turn": "1"}, {"building": "x"}, {"building": dict(ask["building"], levels="2")},
                        {"building": dict(ask["building"], roof=5)}, {"hood": 5}, {"scale": 0.5}, {"scale": None}):
                self.assertEqual(self.req("POST", "/api/studio/lots/building", dict(ask, **bad))[0], 400, bad)

    def test_lot_maker_scan_route(self):
        """(Phase 6 stage 7) a phone's room scan: proposed on the smallest lot, or on the one the player chose;
        refused plainly when it can't be read, and for anything the page never sends."""
        import test_building as tb
        import test_roomscan as tr
        ask = {"hood": "x", "kind": "home", "file": base64.b64encode(tr.room()).decode(), "size": None}
        narrow = {"kind": "home", "width": 14, "depth": 20}      # (made up: 1 tile back from the street once the edges are clear)
        with mock.patch.object(studio, "_lot_place", lambda h, sc, hood: ("game", "install", None, {})), \
                mock.patch.object(studio, "_lot_sizes", lambda temps: tb.SIZES + [narrow]):
            got = self.req("POST", "/api/studio/lots/scan", ask)[1]
            self.assertEqual((got["template"], got["across"], len(got["doors"]), got["objects"][0][2]), ([20, 20], [4, 3], 1, "fridge"), got)
            chosen = self.req("POST", "/api/studio/lots/scan", dict(ask, size=[40, 50]))[1]
            self.assertEqual(chosen["template"], [40, 50], "on the lot already chosen")
            self.assertIn("more than this lot takes", self.req("POST", "/api/studio/lots/scan", dict(ask, size=[14, 20]))[1]["error"])
            self.assertIn("Couldn't use the room scan: this isn't a room scan saved as JSON", self.req("POST", "/api/studio/lots/scan", dict(ask, file=base64.b64encode(b"{").decode()))[1]["error"])
            for bad in ({"file": "!!"}, {"file": 5}, {"kind": "flat"}, {"size": [30]}, {"size": ["30", 30]}, {"hood": 5}, {"scale": 1.3}, {"scale": "1.5"}, {"scale": True}):
                self.assertEqual(self.req("POST", "/api/studio/lots/scan", dict(ask, **bad))[0], 400, bad)
            roomy = self.req("POST", "/api/studio/lots/scan", dict(ask, scale=2.0))[1]
            self.assertEqual(roomy["across"], [8, 6], "(r26) at 2 tiles a metre")

    def test_lot_view_roof_shape(self):
        """(r33) a made roof as the game draws its own: eaves 0.5 m out on every side, their edge 0.225 m under the
        walls' top, and the ridge half the span plus the eave above that (a 6 x 8 gable on 3 m walls: ridge at 6.275);
        gable ends filled up to the roof; a hipped roof's ridge ends in by half the span."""
        faces = studio.roof_faces(0, 8, 0, 6, 3.0, "gable")
        pts = [p for c, f in faces if c for p in f]
        self.assertEqual((min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts)), (-0.5, 8.5, -0.5, 6.5))
        self.assertAlmostEqual(min(p[2] for p in pts), 2.775)
        self.assertAlmostEqual(max(p[2] for p in pts), 6.275)
        ends = [f for c, f in faces if not c]
        self.assertEqual(len(ends), 2)
        self.assertEqual(sorted({round(p[2], 3) for p in ends[0]}), [3.0, 3.275, 6.275], "the gable's wall reaches the roof over the wall line")
        self.assertTrue(all(p[0] == 0 for p in ends[0]) and all(p[0] == 8 for p in ends[1]))
        hip = [f for c, f in studio.roof_faces(0, 8, 0, 6, 3.0, "hipped") if c]
        self.assertEqual(sorted({p[0] for f in hip for p in f if abs(p[2] - 6.275) < 1e-9}), [3.0, 5.0], "the ridge's ends, in by half the span")
        turned = studio.roof_faces(0, 6, 0, 8, 3.0, "gable")
        self.assertAlmostEqual(max(p[2] for c, f in turned for p in f), 6.275, msg="ridge along the longer side either way")

    def test_lot_maker_planread_route(self):
        """(r26, r28) a floor plan picture's room labels, read by Windows' text reading (stood in for here) and deleted
        after; refused plainly for anything that isn't a picture, and for anything the page never sends."""
        from studio import planread
        seen = []
        def lines(path, run=None):
            seen.append(os.path.exists(path))
            return {"2": [(10, 10, 60, 20, "Kitchen"), (10, 22, 90, 32, "4.20m x 3.10m")]}
        png = base64.b64encode(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + (800).to_bytes(4, "big") + (600).to_bytes(4, "big") + bytes(14)).decode()
        with mock.patch.object(planread, "read_lines", lines):
            got = self.req("POST", "/api/studio/lots/planread", {"picture": png})[1]
            self.assertEqual([(r["name"], r["width"], r["depth"], r["box"]) for r in got["rooms"]], [("Kitchen", 4.2, 3.1, [10, 10, 90, 32])])
            self.assertEqual(seen, [True])
            self.assertIn("isn't a picture", self.req("POST", "/api/studio/lots/planread", {"picture": base64.b64encode(b"%PDF").decode()})[1]["error"])
            for bad in ({}, {"picture": 5}, {"picture": "!!"}):
                self.assertEqual(self.req("POST", "/api/studio/lots/planread", bad)[0], 400, bad)
        with mock.patch.object(planread, "read_lines", lambda path, run=None: {}):
            self.assertTrue(self.req("POST", "/api/studio/lots/planread", {"picture": png})[1]["none"])

    def test_lot_maker_colours_route(self):
        """(Phase 6 stage 7) walls and floors like a photo's: the game's nearest to each colour, of the kind asked, each
        covering's colour worked out once; refused while the 3D files aren't read, and for anything the page never sends."""
        import test_coverings as tc
        from studio import coverings
        game = tc.FakeGame()
        game.entries["%08x" % tc.FENCE] = coverings.entry_props(tc.entry("wall", tc.FENCE, "wall_test_red"))
        game.mats["wall_test_red"] = tc.w.material("s2t_wall_test_red", "Wallpaper", [("stdMatBaseTextureName", "wall_test_red")], ["wall_test_red"])
        real = game.texture
        reads = []

        def texture(name, want=1024):
            reads.append(name)
            return (2, 2, bytes((210, 40, 40, 255)) * 4) if name == "wall_test_red" else real(name, want)
        game.texture = texture
        ask = {"hood": "x", "kind": "wall", "colours": [[200, 50, 45], [150, 150, 130]]}
        planner = type("P", (), {})()
        with mock.patch.object(studio, "_make_ready", lambda h, sc, hood, doing: (planner, "install", None)), \
                mock.patch.object(studio, "_covering_source", lambda planner, install: game), \
                mock.patch.object(studio, "_cache", lambda planner: planner.__dict__.setdefault("c", {})):
            got = self.req("POST", "/api/studio/lots/colours", ask)[1]
            self.assertEqual([[m["guid"] for m in row] for row in got["matches"]], [["%08x" % tc.FENCE, "%08x" % tc.WALL], ["%08x" % tc.WALL, "%08x" % tc.FENCE]])
            self.assertEqual(got["matches"][0][0]["colour"], "#d22828")
            self.assertEqual(got["matches"][0][0]["name"], "Test wall")
            floors = self.req("POST", "/api/studio/lots/colours", dict(ask, kind="floor", colours=[[1, 2, 3]]))[1]
            self.assertEqual([m["guid"] for m in floors["matches"][0]], ["%08x" % tc.FLOOR])
            self.assertEqual(len(reads), 3, "each covering's colour worked out once")
            # (plan 203) the game's roofs, fences and ground paints are in the same list since 8.47, with no material; nor has a damaged entry
            for k, extra in enumerate(({"type": "roof", "name": "Red tiles"}, {"type": "fence", "name": "Picket"}, {"type": "terrainpaint"}, {"type": "wall"}, {})):
                game.entries["%08x" % (0x44440000 + k)] = dict(extra, guid=0x44440000 + k)
            planner.c.clear()
            self.assertEqual(self.req("POST", "/api/studio/lots/colours", ask), (200, got))
            for bad in ({"kind": "roof"}, {"colours": []}, {"colours": [[1, 2]]}, {"colours": [[1, 2, 300]]}, {"colours": [[1, 2, 3.5]]},
                        {"colours": [[1, 2, 3]] * 7}, {"hood": 5}):
                self.assertEqual(self.req("POST", "/api/studio/lots/colours", dict(ask, **bad))[0], 400, bad)
        with mock.patch.object(studio, "_make_ready", lambda h, sc, hood, doing: {"error": "Couldn't %s: the game's 3D files aren't read yet. Try again in a moment." % doing}):
            self.assertIn("Couldn't match the colours: the game's 3D files", self.req("POST", "/api/studio/lots/colours", ask)[1]["error"])

    def thing_pictures(self, install, made):
        """(plan 267) the picker's picture of a thing, drawn from the game's mesh and texture, once."""
        route = "/api/studio/lots/thingpic.json?hood=x&key="
        self.assertEqual(self.req("GET", route + "..%2Fx")[0], 400)
        drawn = []
        box = lambda planner, model: drawn.append(model) or [([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], [(0, 0), (1, 0), (1, 1), (0, 1)],
                                                              [(0, 1, 2), (0, 2, 3)], (1, 1, bytes([200, 40, 40, 255])))]
        planner = mock.Mock(spec=["install"])
        with mock.patch.object(studio, "_make_ready", lambda h, sc, hood, doing: {"error": "Couldn't %s: not read yet." % doing}):
            self.assertIn("Couldn't show it", self.req("GET", route + "Base/00000001/40")[1]["error"])
        with mock.patch.object(studio, "_make_ready", lambda h, sc, hood, doing: (planner, install, made)), mock.patch.object(studio, "_thing_pieces", box):
            got = self.req("GET", route + "Base/00000001/40")[1]["png"]
            self.assertTrue(got.startswith("data:image/png;base64,"), got[:40])
            self.assertEqual((self.req("GET", route + "Base/00000001/40")[1]["png"], len(drawn)), (got, 1), "drawn once, then kept")
            self.assertEqual(self.req("GET", route + "steps")[1], {"png": ""})
        front = studio.thing_picture(box(None, "m"), 40, 0.0)
        at = lambda x, y: front[4 * (40 * y + x):4 * (40 * y + x) + 4]
        self.assertEqual((at(20, 20)[3], at(0, 0)[3], at(20, 20)[0] > 3 * at(20, 20)[1]), (255, 0, True), "solid and red in the middle, clear at the edge")
        self.assertIsNone(studio.thing_picture([], 40, 0.0))
        # (972) one finer than THING_PIC_TRIS is drawn whole, as a coarser one is: a sheet of 2 x 80 x 80 and one of 2 x 8 x 8
        def sheet(n):
            pts = [(x / n, 0, z / n) for z in range(n + 1) for x in range(n + 1)]
            return [(pts, [(0, 0)] * len(pts), [t for z in range(n) for x in range(n) for a in [z * (n + 1) + x] for t in ((a, a + 1, a + n + 2), (a, a + n + 2, a + n + 1))], (1, 1, b"\xc8\x28\x28\xff"))]
        dots = [sum(1 for v in studio.thing_picture(sheet(n), 40, 0.0, 0.0)[3::4] if v) for n in (8, 80)]
        self.assertGreater(2 * 80 * 80, studio.THING_PIC_TRIS)
        self.assertGreater(dots[1], 0.97 * dots[0], f"no gaps in a detailed one: {dots}")
        # (965) seen as the 3D views show it, not mirrored: what's at the game's +x is on the viewer's left
        sides = [([(x, 0, 0), (x + 1, 0, 0), (x + 1, 0, 1), (x, 0, 1)], [(0, 0)] * 4, [(0, 1, 2), (0, 2, 3)], (1, 1, bytes(c + [255]))) for x, c in ((0, [255, 0, 0]), (1, [0, 0, 255]))]
        two = studio.thing_picture(sides, 40, 0.0)
        self.assertGreater(two[4 * (40 * 20 + 8) + 2], 0, "blue, at the greater x, on the left")
        self.assertGreater(two[4 * (40 * 20 + 32)], 0, "red on the right")

    def test_clothes_pictures(self):
        """(819) a top, bottom or outfit drawn from its own mesh and texture, once, on a plain figure where skin shows."""
        import face3d
        route = "/api/studio/wardrobe/pic.json?hood=x&key="
        self.assertEqual(self.req("GET", route + "..%2Fx")[0], 400)
        square = lambda z0, z1: face3d.mesh_json([(0, 0, z0), (1, 0, z0), (1, 0, z1), (0, 0, z1)], [(0, 0.9), (1, 0.9), (1, 0.1), (0, 0.1)], [(0, 1, 2), (0, 2, 3)])
        asked = []

        class Planner:
            install = mock.Mock(idx={"outfits": {"0000000a:00000001": ["aftop_red", 0, 8, 1, 7, 4], "0000000a:00000010": ["afbottom_red", 0, 8, 1, 7, 16]}})
            tex = mock.Mock(_load=lambda name, want: (1, 1, bytes([200, 40, 40, 255] if name == "cloth" else [9, 9, 9, 0])))

            def _body_mesh(self, v, key, cut):
                asked.append(key)
                return [(square(1, 2), "cloth", True), (square(0, 1), "bare", True)]
        planner = Planner()
        with mock.patch.object(studio, "_make_ready", lambda h, sc, hood, doing: {"error": "Couldn't %s: not read yet." % doing}):
            self.assertIn("Couldn't show it", self.req("GET", route + "0000000a:00000001")[1]["error"])
        with mock.patch.object(studio, "_make_ready", lambda h, sc, hood, doing: (planner, None, None)):
            got = self.req("GET", route + "0000000a:00000001")[1]["png"]
            self.assertTrue(got.startswith("data:image/png;base64,"), got[:40])
            self.assertEqual((self.req("GET", route + "0000000a:00000001")[1]["png"], asked), (got, ["0000000a:00000001"]), "drawn once, then kept")
            self.assertEqual(self.req("GET", route + "0000000b:00000001")[1], {"png": ""}, "one the game hasn't got")
            with mock.patch.object(planner, "_body_mesh", side_effect=ValueError("odd"), create=True):
                self.assertEqual(self.req("GET", route + "0000000a:00000010")[1], {"png": ""}, "an odd one has no picture, and the list still works")
        top, bottom = (studio._clothes_pieces(planner, "0000000a:000000" + k) for k in ("01", "10"))
        self.assertEqual([len(p[2]) for p in top], [2, 0], "a top's bare arms below it are left out")
        self.assertEqual([len(p[2]) for p in bottom], [2, 2], "legs under a skirt stay, so its length shows")
        self.assertEqual((top[0][3][2], bottom[1][3][2]), (bytes([200, 40, 40, 255]), bytes(studio.CLOTHES_FIGURE) + b"\xff"))

    def test_clothes_drawn_to_compare_their_shape(self):
        """(P1) a top is drawn with a plain bottom and a bottom with a plain top, a full outfit by itself; a bad request is refused."""
        import face3d
        route = "/api/studio/photo/clotheslook/pic.json?hood=x&age=Adult&sex=f&key="
        for bad in (route + "..%2Fx", route.replace("sex=f", "sex=x") + "0000000a:00000001", route.replace("Adult", "Baby") + "0000000a:00000001"):
            self.assertEqual(self.req("GET", bad)[0], 400)
        mesh = face3d.mesh_json([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], [(0, 0.9), (1, 0.9), (1, 0.1), (0, 0.1)], [(0, 1, 2), (0, 2, 3)])
        k = "0000000a:0000000%d"
        outfits = {k % 1: ["aftoptank_red", 0, 8, 1, 7, 4], k % 2: ["afbottomslacks_red", 0, 8, 1, 7, 16], k % 3: ["afbodydress_red", 0, 8, 1, 7, 8], k % 4: ["aftopzebra_red", 0, 8, 1, 7, 4],
                   k % 5: ["afbottomskirt_red", 0, 8, 1, 7, 16], k % 6: ["cc_afbottomslacks", 1, 8, 1, 7, 16]}
        asked = []

        class Planner:
            install = mock.Mock(idx={"outfits": outfits})
            tex = mock.Mock(_load=lambda name, want: (1, 1, bytes([200, 40, 40, 255])))

            def _body_mesh(self, v, key, cut):
                asked.append(v[0])
                return [(mesh, "cloth", True)]
        planner = Planner()
        with mock.patch.object(studio, "_make_ready", lambda h, sc, hood, doing: (planner, None, None)), mock.patch.object(studio, "_is_cc", lambda p, pkg: pkg == 1), \
                mock.patch.object(studio, "studio_bottoms", lambda *a: [x for x, v in outfits.items() if v[5] == 16]), \
                mock.patch.object(studio, "studio_outfits", lambda *a: [x for x, v in outfits.items() if v[5] != 16]):
            for n, want in ((4, ["aftopzebra_red", "afbottomslacks_red"]), (5, ["afbottomskirt_red", "aftoptank_red"]), (3, ["afbodydress_red"])):
                with self.subTest(n=n):
                    self.assertTrue(self.req("GET", route + k % n)[1]["png"].startswith("data:image/png;base64,"))
                    self.assertEqual(asked, want)
                    asked.clear()
            self.assertEqual(self.req("GET", route + k % 9)[1], {"png": ""}, "one the game hasn't got")
            with mock.patch.object(planner, "_body_mesh", side_effect=ValueError("odd"), create=True):
                self.assertEqual(self.req("GET", route + k % 3)[1], {"png": ""}, "an odd one isn't compared; the rest are")

    def test_lot_maker_things_routes(self):
        """(Phase 6 stage 4) things from the game's own bin lots: listed for the size's template (one a kind, only
        what fits its version), copied in by Check, Put refused while THINGS_IN_GAME is off even with rooms on, and
        written whole once it's on; bad things refused."""
        import test_lotthings as tt
        import test_lotversion as tv
        from studio import dbpf_write, lotthings
        game = os.path.join(self.data, "things game")
        install = os.path.join(self.data, "things install")
        os.makedirs(os.path.join(game, "Downloads"))
        os.makedirs(os.path.join(game, "LotCatalog"))
        folder = os.path.join(install, "Base", "TSData", "Res", "LotTemplates")
        os.makedirs(folder)
        with open(os.path.join(folder, "CommunityLotTemplate40x30.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(tv.template()))
        shipped = os.path.join(install, "Base", "TSData", "Res", "UserData", "LotCatalog")
        os.makedirs(shipped)
        with open(os.path.join(shipped, "cx_00000001.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(tt.bin_lot()))
        with open(os.path.join(shipped, "cx_00000002.package"), "wb") as f:   # (a newer lot: its things don't fit a 171 template)
            f.write(dbpf_write.package_bytes(tt.bin_lot(190)))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g10"), lambda: False)
        cov = {"walls": [{"guid": "2cd905d3", "name": "Paint", "cost": 5}], "floors": [{"guid": "8d5b8978", "name": "Carpet", "cost": 3}], "roofs": []}
        walls = [list(a) + list(b) + ["2cd905d3", "2cd905d3"] for a, b in lotwalls_room(12, 12, 16, 16)]
        floors = [[x, y, "8d5b8978"] for x in range(12, 16) for y in range(12, 16)]
        things = [["Base/00000001/20", 13, 12, 2, 0], ["Base/00000001/30", 14, 15, 6, 0], ["Base/00000001/40", 12, 13, 0, 0]]
        ask = {"hood": "x", "kind": "community", "width": 40, "depth": 30, "name": "Thing lot", "description": "",
               "plan": {"walls": walls, "floors": floors, "things": things}}
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, install, made)), \
                mock.patch.object(studio, "_game_running", lambda: False), mock.patch.object(studio, "_lot_coverings", lambda install: cov), \
                mock.patch.object(studio, "MULTI_PART_THINGS_IN_GAME", False):   # (as before 8.23)
            got = self.req("GET", "/api/studio/lots/things.json?hood=x&kind=community&width=40&depth=30")[1]
            self.assertEqual([r["key"] for r in got["things"]], ["Base/00000001/40"], "(r36) one-part things only, with its switch off")
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, install, made)), \
                mock.patch.object(studio, "_game_running", lambda: False), mock.patch.object(studio, "_lot_coverings", lambda install: cov), \
                mock.patch.object(studio, "MULTI_PART_THINGS_IN_GAME", True):
            got = self.req("GET", "/api/studio/lots/things.json?hood=x&kind=community&width=40&depth=30")[1]
            self.assertEqual(got, {"things": [{"key": "Base/00000001/20", "kind": "door", "name": studio._words("doorvalue"), "parts": [[0, 0], [0, -1]], "dir": 2},
                                              {"key": "Base/00000001/30", "kind": "window", "name": studio._words("windowdoublehung"), "parts": [[0, 0], [0, 1]], "dir": 6},
                                              {"key": "Base/00000001/40", "kind": "thing", "name": studio._words("fridgecheap"), "parts": [[0, 0]], "dir": 0}], "tested": True})
            self.assertEqual(self.req("GET", "/api/studio/lots/things.json?hood=x&kind=community&width=60&depth=60")[1]["things"], [])
            with mock.patch.object(studio, "_words", lambda m: "Roofing"):   # (plan 267: things the game calls the same are told apart)
                offers = {k: dict(o, kind="thing") for k, o in studio._lot_things_offered(install, made).items()}
                with mock.patch.object(studio, "_lot_things_offered", lambda i, m: offers):
                    rows = self.req("GET", "/api/studio/lots/things.json?hood=x&kind=community&width=40&depth=30")[1]["things"]
                    self.assertEqual(sorted(r["name"] for r in rows), ["Roofing (%d of %d)" % (n + 1, len(rows)) for n in range(len(rows))])
            self.thing_pictures(install, made)
            self.assertEqual(self.req("GET", "/api/studio/lots/things.json?hood=x&kind=castle&width=40&depth=30")[0], 400)
            got = self.req("POST", "/api/studio/lots/check", ask)[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual(got["kinds"]["THING"], 8)   # (five state records, and object records for the three leads only, r36)
            newer = dict(ask, plan=dict(ask["plan"], things=[["Base/00000002/40", 12, 13, 0, 0]]))   # (8.46: the lot's brought up to the newest version for it)
            got = self.req("POST", "/api/studio/lots/check", newer)[1]
            self.assertTrue(got["ok"], got)
            with mock.patch.object(studio, "NEWEST_THINGS_IN_GAME", False):
                self.assertIn("only after they've been tested", self.req("POST", "/api/studio/lots/put", newer)[1]["error"])
            with mock.patch.object(studio, "NEWEST_THINGS_IN_GAME", True):
                rows = self.req("GET", "/api/studio/lots/things.json?hood=x&kind=community&width=40&depth=30")[1]["things"]
                self.assertEqual([r["key"].split("/")[1] for r in rows], ["00000001"] * 3, "the ones that need no newer lot come first")
            self.assertIn("isn't in your game's own lots", self.req("POST", "/api/studio/lots/check", dict(ask, plan=dict(ask["plan"], things=[["Base/00000009/40", 12, 13, 0, 0]])))[1]["error"])
            self.assertIn("isn't on a wall", self.req("POST", "/api/studio/lots/check", dict(ask, plan=dict(ask["plan"], things=[["Base/00000001/30", 13, 13, 6, 0]])))[1]["error"])
            for bad in (["Base/1/40", 12, 13, 0, 0], ["Base/00000001/40", 12, 13, 1, 0], ["Base/00000001/40", 12, 13, 0, 4], ["Base/00000001/40", 12, 13, 0],
                        ["../x/00000001/40", 12, 13, 0, 0], ["Base/00000001/40", 12, 61, 0, 0], ["Base/00000001/40", 12, 13, True, 0]):
                self.assertEqual(self.req("POST", "/api/studio/lots/check", dict(ask, plan=dict(ask["plan"], things=[bad])))[0], 400, bad)
            too_many = self.req("POST", "/api/studio/lots/check", dict(ask, plan=dict(ask["plan"], things=[things[2]] * 201)))[1]   # (1311: refused in words)
            self.assertFalse(too_many["ok"])
            self.assertIn("up to 200. Take some of them out", too_many["problems"][0])
            self.assertEqual(self.req("POST", "/api/studio/lots/check", dict(ask, plan=dict(ask["plan"], things=[things[2]] * (studio.PLAN_MOST["things"] + 1))))[0], 400)
            self.assertTrue((studio.THINGS_IN_GAME, studio.MULTI_PART_THINGS_IN_GAME) == (True, True))   # (8.23, the 19 Dec night sitting)
            with mock.patch.object(studio, "LOTS_IN_GAME", True), mock.patch.object(studio, "ROOMS_IN_GAME", True), \
                    mock.patch.object(studio, "THINGS_IN_GAME", False):   # (as before 8.23)
                self.assertIn("doors, windows and things go in the game only after", self.req("POST", "/api/studio/lots/put", ask)[1]["error"])
                self.assertIn("doors, windows and things go to other players only after", self.req("POST", "/api/studio/lots/sims2pack", ask)[1]["error"])
                self.assertEqual(os.listdir(os.path.join(game, "LotCatalog")), [])
                with mock.patch.object(studio, "THINGS_IN_GAME", True):
                    self.assertEqual(self.req("POST", "/api/studio/lots/put", ask)[1], {"ok": True, "file": "cx_00000001.package"})
            import dbpf
            p = dbpf.Package(os.path.join(game, "LotCatalog", "cx_00000001.package"))
            self.assertEqual(sorted(e[2] for e in p.entries if e[0] in lotthings.STATES), [7, 8, 9, 10, 11, 12])   # (7: the template's own)

    def test_a_roof_never_goes_in_with_covering_0(self):
        """(18 Dec sitting) a roof row with covering 0 draws only its gable ends in the game, so a roof with none
        picked gets Gray Slate (the covering roofs passed with on 17 Dec), else the catalogue's first; with no roofs
        in the catalogue it's refused."""
        import struct
        import dbpf
        import test_lots as tl
        from studio import dbpf_write, lotwalls
        game = os.path.join(self.data, "roof game")
        install = os.path.join(self.data, "roof install")
        os.makedirs(os.path.join(game, "Downloads"))
        os.makedirs(os.path.join(game, "LotCatalog"))
        folder = os.path.join(install, "Base", "TSData", "Res", "LotTemplates")
        os.makedirs(folder)
        with open(os.path.join(folder, "CommunityLotTemplate40x30.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(tl.built_template(bumps={(20, 15)})))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g10"), lambda: False)
        cov = {"walls": [{"guid": "2cc64250", "name": "Wall"}], "floors": [{"guid": "8d5b8978", "name": "Carpet"}],
               "roofs": [{"guid": "0cdcc049", "name": "Neutral Slate"}, {"guid": "2cdcc1f8", "name": "Gray Slate"}]}
        walls, floors = tl.two_rooms()
        plan = {"walls": [[a[0], a[1], b[0], b[1], "2cc64250", "2cc64250"] for a, b, r, l in walls], "floors": [[x, y, "8d5b8978"] for (x, y) in floors],
                "roofs": [[12, 11, 16, 17, "gable"]], "roof": ""}
        ask = {"hood": "x", "kind": "community", "width": 40, "depth": 30, "name": "Roofed", "description": "", "plan": plan}

        def coverings():
            p = dbpf.Package(os.path.join(game, "LotCatalog", "cx_00000001.package"))
            rows = lotwalls.read_roofs(p.data(next(e for e in p.entries if e[0] == lotwalls.T_ROOF)))["rows"]
            return {struct.unpack_from("<I", r, 32)[0] for r in rows}

        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, install, made)), \
                mock.patch.object(studio, "_game_running", lambda: False), mock.patch.object(studio, "_lot_coverings", lambda install: cov), \
                mock.patch.object(studio, "LOTS_IN_GAME", True), mock.patch.object(studio, "ROOMS_IN_GAME", True), \
                mock.patch.object(studio, "ROOFS_IN_GAME", True):
            for roofs, want in ((cov["roofs"], 0x2CDCC1F8), (cov["roofs"][:1], 0x0CDCC049)):
                cov["roofs"] = roofs
                self.assertEqual(self.req("POST", "/api/studio/lots/put", ask)[1], {"ok": True, "file": "cx_00000001.package"})
                self.assertEqual(coverings(), {want})
                self.assertEqual(self.req("POST", "/api/studio/lots/undo", {"hood": "x", "file": "cx_00000001.package"})[1], {"ok": True, "put_back": True})
            cov["roofs"] = []
            self.assertIn("your game's catalogue has no roofs", self.req("POST", "/api/studio/lots/put", ask)[1]["error"])
            self.assertTrue(self.req("POST", "/api/studio/lots/put", dict(ask, plan=dict(plan, roofs=[])))[1]["ok"])   # (no roof, no covering needed)
            self.assertEqual(coverings(), set())

    def test_lot_maker_plan_routes(self):
        """(Phase 6 stage 3) the builder's plan: walls and floors as drawn, the ground it can't go on, only coverings
        from the game's catalogue, refused while ROOMS_IN_GAME is off; plans the page never sends refused."""
        import test_lots as tl
        from studio import dbpf_write
        game = os.path.join(self.data, "plan game")
        install = os.path.join(self.data, "plan install")
        os.makedirs(os.path.join(game, "Downloads"))
        os.makedirs(os.path.join(game, "LotCatalog"))
        folder = os.path.join(install, "Base", "TSData", "Res", "LotTemplates")
        os.makedirs(folder)
        with open(os.path.join(folder, "CommunityLotTemplate40x30.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(tl.built_template(bumps={(20, 15)})))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g9"), lambda: False)
        cov = {"walls": [{"guid": g, "name": g} for g in ("2cc64250", "2cd905d3", "ace48517")],
               "floors": [{"guid": g, "name": g} for g in ("8d5b8978", "acc12d01", "1f0a2b3c")], "roofs": []}
        walls, floors = tl.two_rooms()
        plan = {"walls": [[a[0], a[1], b[0], b[1], r, l] for a, b, r, l in walls], "floors": [[x, y, g] for (x, y), g in floors.items()]}
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, install, made)), \
                mock.patch.object(studio, "_game_running", lambda: False), mock.patch.object(studio, "_lot_coverings", lambda install: cov):
            ask = {"hood": "x", "kind": "community", "width": 40, "depth": 30, "name": "Two rooms", "description": ""}
            got = self.req("POST", "/api/studio/lots/preview", ask)[1]
            self.assertEqual(got["ground"], [])   # (18 Dec: a gentle bump is levelled under what's built, never dark)
            self.assertEqual(sorted(studio._lot_uneven(studio._lot_parts(os.path.join(folder, "CommunityLotTemplate40x30.package")), 40, 30)),
                             [[19, 14], [19, 15], [20, 14], [20, 15]])   # (the four tiles round it)
            got = self.req("POST", "/api/studio/lots/preview", dict(ask, plan=plan))[1]
            self.assertEqual([got["rooms"], got["uneven"]], [2, False], got)
            got = self.req("POST", "/api/studio/lots/check", dict(ask, plan=plan))[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual(got["kinds"]["BUILT"], 21)
            # (18 Dec: on the bump, levelled as Build mode levels it, for the plan, its view and Check; into the game
            # only once levelling has passed its sitting, LEVEL_GROUND_IN_GAME. Before, all of it was refused)
            on_bump = dict(plan, floors=plan["floors"] + [[19, 15, "8d5b8978"]])
            got = self.req("POST", "/api/studio/lots/check", dict(ask, plan=on_bump))[1]
            self.assertTrue(got["ok"], got)
            self.assertTrue(self.req("POST", "/api/studio/lots/preview", dict(ask, plan=on_bump))[1]["uneven"])
            self.assertTrue(studio.LEVEL_GROUND_IN_GAME)   # (8.24, the 19 Dec late sitting)
            with mock.patch.object(studio, "LEVEL_GROUND_IN_GAME", False):   # (as before 8.24)
                for route in ("put", "sims2pack"):
                    self.assertIn("on sloping ground go in the game only after", self.req("POST", "/api/studio/lots/" + route, dict(ask, plan=on_bump))[1]["error"])
            self.assertIn("token", self.req("POST", "/api/studio/lots/sims2pack", dict(ask, plan=on_bump))[1])
            steep = tl.built_template(bumps={(20, 15): 1.0})   # (more than lotwalls.STEEP: dark, and refused)
            self.assertEqual(sorted(studio._lot_ground(steep, 40, 30)), [[19, 14], [19, 15], [20, 14], [20, 15]])
            with mock.patch.object(studio, "_lot_parts", lambda path: steep):   # (975: the refusal says where, for the plan to show)
                got = self.req("POST", "/api/studio/lots/preview", dict(ask, plan=on_bump))[1]
            self.assertIn("too steep to level", got["error"])
            self.assertEqual(sorted(got["ground"]), [[19, 14], [19, 15], [20, 14], [20, 15]])
            # (1007) no one tile too steep, but a metre from end to end: which of the building's tiles are out of step is said apart, as
            # ground a smaller building could stand on
            slope = tl.built_template(bumps={(18, 15): -0.5, (21, 15): 0.5})
            long = dict(plan, walls=[], floors=[[x, 15, "8d5b8978"] for x in range(16, 22)])
            with mock.patch.object(studio, "_lot_parts", lambda path: slope):
                got = self.req("POST", "/api/studio/lots/preview", dict(ask, plan=long))[1]
            self.assertEqual((("too steep to level" in got["error"]), got["ground"], got["steep"], got["steep_corners"]), (True, [], [[20, 15], [21, 15]], [[21, 15]]))
            nope = dict(plan, walls=plan["walls"][:-1] + [plan["walls"][-1][:5] + ["2cc64251"]])
            self.assertIn("isn't in your game's catalogue", self.req("POST", "/api/studio/lots/check", dict(ask, plan=nope))[1]["error"])
            twice = dict(plan, floors=plan["floors"] + [plan["floors"][0][:2] + ["acc12d01"]])
            self.assertIn("two floors are on one tile", self.req("POST", "/api/studio/lots/check", dict(ask, plan=twice))[1]["error"])
            self.assertIn("a wall has to run along whole tiles",
                          self.req("POST", "/api/studio/lots/check", dict(ask, plan={"walls": [[12, 12, 14, 12, "2cc64250", "2cc64250"]], "floors": []}))[1]["error"])
            self.assertIn("nothing to build", self.req("POST", "/api/studio/lots/check", dict(ask, plan={"walls": [], "floors": []}))[1]["error"])
            for bad in ([], {"walls": []}, {"walls": [], "floors": [], "more": 1}, {"walls": [[12, 12, 13, 12, "2cc64250"]], "floors": []},
                        {"walls": [[12, 12, 13, 12, "2CC64250", "2cc64250"]], "floors": []}, {"walls": [], "floors": [[12, -1, "8d5b8978"]]},
                        {"walls": [], "floors": [[12, 12.0, "8d5b8978"]]}, {"walls": [], "floors": [[12, 12, "8d5b8978"]] * (studio.PLAN_MOST["floors"] + 1)}):
                self.assertEqual(self.req("POST", "/api/studio/lots/check", dict(ask, plan=bad))[0], 400, bad)
            self.assertEqual(self.req("POST", "/api/studio/lots/check", dict(ask, plan=plan, room={"width": 4, "depth": 4, "wall": "2cc64250", "floor": "8d5b8978"}))[0], 400)
            # (upper storeys: a last 1 puts a wall, floor or roof on the storey above the ground)
            upstairs = dict(plan, walls=plan["walls"] + [[a[0], a[1], b[0], b[1], "ace48517", "2cc64250", 1] for a, b in tl.lw_room(12, 12, 16, 16)],
                            floors=plan["floors"] + [[x, y, "acc12d01", 1] for x in range(12, 16) for y in range(12, 16)])
            got = self.req("POST", "/api/studio/lots/check", dict(ask, plan=upstairs))[1]
            self.assertTrue(got.get("ok"), got)
            self.assertEqual(self.req("POST", "/api/studio/lots/preview", dict(ask, plan=upstairs))[1]["rooms"], 3)
            for bad in (dict(plan, walls=[plan["walls"][0] + [4]]), dict(plan, floors=[plan["floors"][0] + [True]]),
                        dict(plan, floors=[plan["floors"][0] + [1, 1]])):
                self.assertEqual(self.req("POST", "/api/studio/lots/check", dict(ask, plan=bad))[0], 400, bad)
            # (stage 3b: roofs in a covering from the catalogue; plans without them as before)
            cov["roofs"] = [{"guid": "0cdcc049", "name": "Slate"}]
            roofed = dict(plan, roofs=[[12, 11, 16, 17, "gable"], [16, 11, 19, 17, "hipped"]], roof="0cdcc049")   # (clear of the bump at 20, 15)
            got = self.req("POST", "/api/studio/lots/check", dict(ask, plan=roofed))[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual(got["kinds"]["BUILT"], 22)       # (the roofs' record too)
            self.assertIn("that roof isn't in your game's catalogue",
                          self.req("POST", "/api/studio/lots/check", dict(ask, plan=dict(roofed, roof="0cdcc04a")))[1]["error"])
            self.assertTrue(self.req("POST", "/api/studio/lots/check", dict(ask, plan=dict(roofed, roof="")))[1]["ok"])   # (the game's own)
            self.assertTrue(self.req("POST", "/api/studio/lots/check", dict(ask, plan=dict(roofed, roofs=[[18, 13, 21, 16, "gable"]])))[1]["ok"])   # (over the bump, levelled)
            tall = dict(ask, plan=dict(plan, floors=plan["floors"] + [[x, y, "acc12d01", lev] for lev in (1, 2) for x in range(12, 16) for y in range(12, 16)]))
            self.assertTrue(self.req("POST", "/api/studio/lots/check", tall)[1]["ok"])   # (8.45: more storeys, held until their sitting)
            with mock.patch.object(studio, "TALL_IN_GAME", False):
                self.assertIn("more than one storey upstairs go", self.req("POST", "/api/studio/lots/put", tall)[1]["error"])
            shed = dict(ask, plan=dict(roofed, roofs=[[12, 11, 16, 17, "shed2"]]))   # (8.45: sheds and mansards, held until their sitting)
            self.assertTrue(self.req("POST", "/api/studio/lots/check", shed)[1]["ok"])
            with mock.patch.object(studio, "SHEDS_IN_GAME", False):
                for route in ("put", "sims2pack"):
                    self.assertIn("shed roofs go", self.req("POST", "/api/studio/lots/" + route, shed)[1]["error"])
            mans = dict(ask, plan=dict(plan, walls=[], floors=[[x, y, "8d5b8978"] for x in range(14, 23) for y in range(12, 20)], roofs=[[14, 12, 23, 20, "mansard"]], roof=""))
            built = studio._lot_build(mock.Mock(_planner_ready=lambda p: False), None, mans, "x")[0]
            with mock.patch.object(studio, "_lot_parts", side_effect=PermissionError(13, "Permission denied", "C:\\x")):   # (8.58: crashed instead of saying so)
                self.assertEqual(studio._lot_build(mock.Mock(_planner_ready=lambda p: False), None, mans, "check it"),
                                 {"error": "Couldn't check it: the game's lot template couldn't be read (Windows refused access to a file). Try again."})
            from studio import lotwalls as lw2
            fl = lw2.read_array(next(r[4] for r in built["resources"] if r[0] == lw2.T_ARRAY and r[2] == 0))
            n = fl["w"] * fl["h"]
            self.assertEqual([k for k in range(n) if fl["cells"][2 * n + k] != bytes(8)], [x * fl["h"] + y for x in range(17, 20) for y in range(15, 17)], "its flat top laid, as the game's lots have it")
            with mock.patch.object(studio, "MANSARDS_IN_GAME", False):
                self.assertIn("mansard roofs go", self.req("POST", "/api/studio/lots/put", mans)[1]["error"])
            self.assertIn("ground floor or the storey over it", self.req("POST", "/api/studio/lots/check", dict(mans, plan=dict(mans["plan"], roofs=[[14, 12, 23, 20, "mansard", 2]])))[1]["error"])
            self.assertIn("a roof has to cover whole tiles", self.req("POST", "/api/studio/lots/check", dict(ask, plan=dict(roofed, roofs=[[12, 11, 12, 17, "gable"]])))[1]["error"])
            for bad in (dict(roofed, roofs=[[12, 11, 16, 17, "dome"]]), dict(roofed, roofs=[[12, 11, 16, 17]]), dict(roofed, roof="0CDCC049"),
                        dict(roofed, roofs=[[12, 11, 16.5, 17, "gable"]]), {k: v for k, v in roofed.items() if k != "roof"},
                        dict(roofed, roofs=[[12, 11, 13, 12, "gable"]] * (studio.LOT_MOST_ROOFS + 1)), dict(roofed, roofs="gable")):
                self.assertEqual(self.req("POST", "/api/studio/lots/check", dict(ask, plan=bad))[0], 400, bad)
            with mock.patch.object(studio, "LOTS_IN_GAME", True), mock.patch.object(studio, "ROOMS_IN_GAME", False):
                self.assertIn("lots with walls or floors go in the game only after", self.req("POST", "/api/studio/lots/put", dict(ask, plan=plan))[1]["error"])
                with mock.patch.object(studio, "ROOMS_IN_GAME", True):
                    self.assertEqual(self.req("POST", "/api/studio/lots/put", dict(ask, plan=plan))[1], {"ok": True, "file": "cx_00000001.package"})
            self.assertEqual(os.listdir(os.path.join(game, "LotCatalog")), ["cx_00000001.package"])
            # (8.05) As shipped: ground-floor walls, floors and paint go in and come out again; (8.23) roofs too, after
            # the 19 Dec night sitting; (8.26) an upstairs too, after the 20 Dec sitting. With its switch off, an upstairs
            # waits, for the lot bin, a family's home and a Sims2Pack alike.
            self.assertEqual((studio.LOTS_IN_GAME, studio.ROOMS_IN_GAME, studio.ROOFS_IN_GAME, studio.UPSTAIRS_IN_GAME), (True, True, True, True))
            got = self.req("GET", "/api/studio/lots/start.json?hood=x")[1]
            self.assertEqual((got["tested"], got["rooms_tested"], got["roofs_tested"], got["upstairs_tested"]), (True, True, True, True))
            upstairs = dict(plan, walls=plan["walls"] + [[12, 12, 13, 12, plan["walls"][0][4], plan["walls"][0][5], 1]])
            upfloor = dict(plan, floors=plan["floors"] + [[12, 12, plan["floors"][0][2], 1]])
            for route, words in (("put", "in the game only after"), ("sims2pack", "to other players only after")):
                with mock.patch.object(studio, "ROOFS_IN_GAME", False):   # (as before 8.23)
                    self.assertIn("roofs go " + words, self.req("POST", "/api/studio/lots/" + route, dict(ask, plan=roofed))[1]["error"])
                with mock.patch.object(studio, "UPSTAIRS_IN_GAME", False):   # (as before 8.26)
                    for up in (upstairs, upfloor):
                        self.assertIn("upstairs rooms go " + words, self.req("POST", "/api/studio/lots/" + route, dict(ask, plan=up))[1]["error"])
            with mock.patch.object(studio, "ROOFS_IN_GAME", False):
                self.assertIn("roofs go in the game only after", self.req("POST", "/api/studio/lots/family", dict(ask, plan=roofed, sims=[{"id": "0" * 16}]))[1]["error"])
            self.assertIn("token", self.req("POST", "/api/studio/lots/sims2pack", dict(ask, plan=roofed))[1], "(8.23) roofs on")
            self.assertEqual(os.listdir(os.path.join(game, "LotCatalog")), ["cx_00000001.package"])
            self.assertEqual(self.req("POST", "/api/studio/lots/undo", {"hood": "x", "file": "cx_00000001.package"})[1], {"ok": True, "put_back": True})
            self.assertEqual(self.req("POST", "/api/studio/lots/put", dict(ask, plan=plan))[1], {"ok": True, "file": "cx_00000001.package"})
            self.assertEqual(self.req("POST", "/api/studio/lots/undo", {"hood": "x", "file": "cx_00000001.package"})[1], {"ok": True, "put_back": True})
            self.assertEqual(os.listdir(os.path.join(game, "LotCatalog")), [])

    def test_lot_maker_view_route(self):
        """(Phase 6 stage 3) the small 3D view: the made lot's own records read as Scene reads a placed lot's, on flat
        ground with the street; the plan's walls and floors reach the wall and floor readers."""
        import test_lots as tl
        from studio import dbpf_write
        game = os.path.join(self.data, "view game")
        install = os.path.join(self.data, "view install")
        os.makedirs(os.path.join(game, "Downloads"))
        os.makedirs(os.path.join(game, "LotCatalog"))
        folder = os.path.join(install, "Base", "TSData", "Res", "LotTemplates")
        os.makedirs(folder)
        with open(os.path.join(folder, "CommunityLotTemplate40x30.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(tl.built_template()))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g10"), lambda: False)
        cov = {"walls": [{"guid": g, "name": g} for g in ("2cc64250", "2cd905d3", "ace48517")],
               "floors": [{"guid": g, "name": g} for g in ("8d5b8978", "acc12d01", "1f0a2b3c")], "roofs": []}
        walls, floors = tl.two_rooms()
        plan = {"walls": [[a[0], a[1], b[0], b[1], r, l] for a, b, r, l in walls], "floors": [[x, y, g] for (x, y), g in floors.items()]}

        class Planner:
            def __init__(self):
                self.pngs = {}

            def _png(self, key, maker):
                self.pngs[key] = maker()
                return True
        planner, seen = Planner(), {}

        def floor_parts(pl, p, lv, bounds, place):
            seen["floors"] = (studio.lot_tiles(p)[0], bounds, place(25, 15, lv[3][lv[0] * lv[1]]))
            return [{"mesh": {"floor": 1}, "tex": "f"}]

        def wall_parts(pl, p, lv, place, turn, openings=(), roofs=()):
            seen["walls"], seen["roofs"] = len(studio._wall_layer(p) or []), roofs
            return [{"mesh": {"wall": 1}, "tex": "w"}], []
        ask = {"hood": "x", "kind": "community", "width": 40, "depth": 30, "name": "Two rooms", "description": "", "plan": plan}
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, install, made)), \
                mock.patch.object(studio, "_game_running", lambda: False), mock.patch.object(studio, "_lot_coverings", lambda install: cov), \
                mock.patch.object(studio, "lot_floor_parts", floor_parts), mock.patch.object(studio, "lot_wall_parts", wall_parts), \
                mock.patch.object(server.Handler, "_get_planner", lambda h: planner), mock.patch.object(server.Handler, "_planner_ready", lambda h, p: True):
            got = self.req("POST", "/api/studio/lots/view", ask)[1]
            self.assertEqual((got["room"], got["lot"]["w"], got["lot"]["d"]), (True, 40, 30), got)
            kinds = [p["tex"] for p in got["body"]["parts"]]
            self.assertEqual(kinds, ["lm-lawn", "f", "w"])
            self.assertEqual([seen["walls"], seen["roofs"]], [26, []])   # (the plan's walls, as the wall reader finds them; no roofs to cut them)
            self.assertEqual(seen["floors"][1], (0, 40, 0, 30))
            self.assertEqual(seen["floors"][2], (0.0, 0.0, 0.0))       # (the lot's middle: the scene's)
            self.assertEqual(planner.pngs["lm-lawn"][:3], (4, 4, 0))
            # (Phase 6: as Scene's set, where the scene stands: before the rooms on the street's side, or among them)
            for where, spot in (("middle", [25, 15]), ("front", [11.5, 14.5]), ("inside", [15.5, 14.5])):
                self.assertEqual(self.req("POST", "/api/studio/lots/view", dict(ask, where=where))[1]["lot"]["spot"], spot, where)
            self.assertEqual(self.req("POST", "/api/studio/lots/view", dict(ask, where="roof"))[0], 400)
            self.assertIn("isn't in your game's catalogue", self.req("POST", "/api/studio/lots/view", dict(ask, plan=dict(plan, floors=[[12, 12, "00c0ffee"]])))[1]["error"])
        with mock.patch.object(server.Handler, "_get_planner", lambda h: planner), mock.patch.object(server.Handler, "_planner_ready", lambda h, p: False):
            self.assertIn("aren't read yet", self.req("POST", "/api/studio/lots/view", ask)[1]["error"])

    def test_unsaved_scenes_set_aside(self):
        """(8.37, item 25) a scene that was never saved, set aside when another takes its place: listed newest first, at
        most UNSAVED_KEPT, taken off the list on its own; anything but a scene refused."""
        self.assertEqual(self.req("GET", "/api/studio/unsaved"), (200, {"scenes": []}))
        ats = []
        for k in range(studio.UNSAVED_KEPT + 1):
            code, got = self.req("POST", "/api/studio/unsaved", {"scene": a_scene(name=f"Scene {k}")})
            self.assertEqual(code, 200, got)
            ats.append(got["at"])
            time.sleep(0.002)
        listed = self.req("GET", "/api/studio/unsaved")[1]["scenes"]
        self.assertEqual([x["scene"]["name"] for x in listed], [f"Scene {k}" for k in range(studio.UNSAVED_KEPT, 0, -1)])
        self.assertEqual(self.req("POST", "/api/studio/unsaved", {"forget": ats[-1]})[0], 200)
        self.assertEqual(len(self.req("GET", "/api/studio/unsaved")[1]["scenes"]), studio.UNSAVED_KEPT - 1)
        for bad in ({"scene": {"v": 1, "sims": [{"guid": "x y"}]}}, {"scene": "x"}, {"forget": True}, {"forget": "1"}):
            self.assertEqual(self.req("POST", "/api/studio/unsaved", bad)[0], 400, bad)
        with open(os.path.join(self.data, "studio", "unsaved.json"), "w", encoding="utf-8") as f:
            f.write("{damaged")
        self.assertEqual(self.req("GET", "/api/studio/unsaved"), (200, {"scenes": []}))

    def test_the_last_scene_is_put_aside_before_a_new_one_takes_its_place(self):
        """(plan 302) aside: the kept scene goes with the unsaved ones first, once; one that can't be read is kept as it is;
        and when it can't be put there, it isn't written over."""
        auto = lambda name, **k: self.req("POST", "/api/studio/autosave", dict(scene=a_scene(name=name), **k))
        names = lambda: [x["scene"]["name"] for x in self.req("GET", "/api/studio/unsaved")[1]["scenes"]]
        last = lambda: self.req("GET", "/api/studio/autosave")[1]["scene"]["name"]
        auto("One"); auto("Two")
        self.assertEqual((last(), names()), ("Two", []), "the same scene going on is kept in place")
        auto("Three", aside=True); auto("Three", aside=True)
        self.assertEqual((last(), names()), ("Three", ["Two"]))
        import safefile
        real = safefile.write_json
        with mock.patch.object(safefile, "write_json", lambda p, *a, **k: (_ for _ in ()).throw(OSError(28, "No space")) if p.endswith("unsaved.json") else real(p, *a, **k)):
            self.assertNotEqual(auto("Four", aside=True)[0], 200)
        self.assertEqual((last(), names()), ("Three", ["Two"]))
        path = os.path.join(self.data, "studio", "autosave.json")
        with open(path, "wb") as f:
            f.write(b"{half a scene")
        auto("Five", aside=True)
        self.assertEqual((last(), names()), ("Five", ["Two"]))
        gone = os.path.join(self.data, "studio", "removed")
        self.assertEqual([open(os.path.join(gone, f), "rb").read() for f in os.listdir(gone) if f.startswith("last_")], [b"{half a scene"])

    def in_pieces(self, path, body, piece=2_000_000):
        """A request sent as web/bigsend.js sends one over 3.5 MB."""
        text, rid = json.dumps(body), os.urandom(8).hex()
        for at in range(0, len(text), piece):
            code, got = self.req("POST", "/api/studio/pieces", {"id": rid, "path": path, "at": at, "total": len(text), "text": text[at:at + piece]})
            if code != 200:
                break
        return code, got

    def test_a_request_over_4_mb_goes_in_pieces(self):
        """(audit of 8.47, item 6) a floor plan photo, a room scan and a draft with pictures were refused before their
        handlers saw them; in pieces they arrive whole, each to its own limit and no other route at all."""
        from studio import planread
        photo = base64.b64encode(b"\x89PNG\r\n\x1a\n" + os.urandom(6_000_000)).decode()
        seen = []
        with mock.patch.object(planread, "read_picture", lambda data, folder: seen.append(len(data)) or {"rooms": [], "area": None, "text": ""}):
            self.assertEqual(self.in_pieces("/api/studio/lots/planread", {"picture": photo}), (200, {"rooms": [], "area": None, "text": ""}))
        self.assertEqual(seen, [6_000_008])
        scan = base64.b64encode(json.dumps({"rooms": [], "pad": "x" * 6_000_000}).encode()).decode()
        code, got = self.in_pieces("/api/studio/lots/scan", {"hood": "", "kind": "home", "file": scan, "scale": 1.0, "size": None})
        self.assertEqual(code, 200, got)
        big = "data:image/png;base64," + "A" * 5_000_000
        draft = {"kind": "furniture", "only": "", "item": {"key": "k", "label": "Sofa \u00e9 \U0001f600"}, "name": "Big", "title": "Furniture",
                 "state": {"recipes": [], "pics": [{"img": big, "paint": None}, {"img": big, "paint": None}]}}
        code, got = self.in_pieces("/api/studio/make/draft/keep", {"draft": draft})
        self.assertEqual(code, 200, got)
        self.assertEqual(self.req("POST", "/api/studio/make/draft", {"id": got["id"]})[1]["draft"], draft)
        self.assertNotIn("error", self.req("GET", "/api/studio/make/drafts.json")[1]["drafts"][0])
        # (plan 301) the page sends in pieces only what this limit can't carry whole: both sides hold the same number
        self.assertIn("const STUDIO_BODY = %s;" % format(studio.MAX_BODY, "_"), pagefiles.page_text(server.HERE))
        # refused: a route that isn't on the list, more than its limit (before the rest is sent), and a piece missing
        for path, total in (("/api/studio/scene", 5_000_000), ("/api/quit", 5_000_000), ("/api/studio/make/draft/keep", studio.MAX_DRAFT + 1),
                            ("/api/studio/pieces", 10)):
            code, got = self.req("POST", "/api/studio/pieces", {"id": "0" * 16, "path": path, "at": 0, "total": total, "text": "{"})
            self.assertEqual((code, got.get("error")), (400, "it's too big to send"), path)
        ask = {"id": "1" * 16, "path": "/api/studio/lots/scan", "total": 100}
        self.assertEqual(self.req("POST", "/api/studio/pieces", dict(ask, at=0, text="{" * 10)), (200, {"got": 10}))
        self.assertEqual(self.req("POST", "/api/studio/pieces", dict(ask, at=20, text="x"))[0], 400)
        self.assertEqual(studio._big, {})
        for bad in (dict(ask, at=-1, text="x"), dict(ask, at=0, text=""), dict(ask, at=0, text="x" * 101), dict(ask, id="../x", at=0, text="x"),
                    dict(ask, at=0, text="x" * 100), dict(ask, at=0, total=3, text="NaN")):
            self.assertEqual(self.req("POST", "/api/studio/pieces", bad)[0], 400, str(bad)[:80])
        self.assertEqual(studio._big, {})

    def test_make_drafts_kept(self):
        """(8.37, item 26) Make for the game's drafts: kept as made, kept again under their id, listed, opened, deleted
        to studio/removed and put back; anything the page never writes is refused, and a damaged file is listed as such."""
        pic = "data:image/png;base64,iVBORw0KGgo="
        draft = {"kind": "hair", "only": "", "item": {"key": "2c17b74a:00000001", "label": "Bob", "who": "", "what": "hair"},
                 "name": "Blue bob", "title": "Hair colours",
                 "state": {"recipes": [{"style": "even", "colour": "#3a5fcd", "picture": {"scale": 100, "img": None}}], "at": 0,
                           "pics": [{"img": pic, "paint": None}], "small": True}}
        code, got = self.req("POST", "/api/studio/make/draft/keep", {"draft": draft})
        self.assertEqual(code, 200, got)
        did = got["id"]
        self.assertEqual(self.req("POST", "/api/studio/make/draft/keep", {"id": did, "draft": dict(draft, name="Kept again")})[1]["id"], did)
        listed = self.req("GET", "/api/studio/make/drafts.json")[1]["drafts"]
        self.assertEqual([(d["id"], d["name"], d["kind"], d["title"]) for d in listed], [(did, "Kept again", "hair", "Hair colours")])
        self.assertEqual(self.req("POST", "/api/studio/make/draft", {"id": did})[1]["draft"]["state"]["pics"][0]["img"], pic)
        self.assertEqual(self.req("POST", "/api/studio/make/draft/forget", {"id": did}), (200, {"ok": True}))
        self.assertEqual(self.req("GET", "/api/studio/make/drafts.json")[1]["drafts"], [])
        self.assertTrue(os.path.isfile(os.path.join(self.data, "studio", "removed", "draft_" + did + ".json")))
        self.assertEqual(self.req("POST", "/api/studio/make/draft/unforget", {"id": did}), (200, {"ok": True}))
        self.assertEqual(self.req("POST", "/api/studio/make/draft/unforget", {"id": did})[0], 400)
        # (plan 312) listed again without reading them whole; one whose file has changed since is read again
        path = os.path.join(self.data, "studio", "drafts", did + ".json")
        self.req("GET", "/api/studio/make/drafts.json")   # (put back since the last list: read once)
        with mock.patch.object(server._studio_mod.MakerDrafts, "check", side_effect=AssertionError("read whole")):
            self.assertEqual([d["name"] for d in self.req("GET", "/api/studio/make/drafts.json")[1]["drafts"]], ["Kept again"])
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(dict(doc, draft=dict(doc["draft"], name="From another PC")), f)
        self.assertEqual([d["name"] for d in self.req("GET", "/api/studio/make/drafts.json")[1]["drafts"]], ["From another PC"])
        # (8.44) a table's form with its marks, and decor drawn round with many clicks
        for kind, state in (("tables", {"kind": "end", "width": 60, "marks": {"scale": [[1.5, 2], [30, 40.25]]}, "photo": pic, "top_picture": pic}),
                            ("decor", {"outline": [[k, k + 0.5] for k in range(400)], "closed": True, "photo": None}), ("hairstyles", {"recipes": []})):
            code, got = self.req("POST", "/api/studio/make/draft/keep", {"draft": {"kind": kind, "item": {"key": "x"}, "name": "", "state": state}})
            self.assertEqual(code, 200, got)
            self.assertEqual(self.req("POST", "/api/studio/make/draft", {"id": got["id"]})[1]["draft"]["state"], state)
            self.req("POST", "/api/studio/make/draft/forget", {"id": got["id"]})
        for bad in (dict(draft, kind="songs"), dict(draft, state={"outline": [[1, 2]] * 1001}), dict(draft, extra=1), dict(draft, item="x"), dict(draft, state=[]),
                    dict(draft, state={"pics": [{"img": "data:text/html;base64,PGI+"}]}), dict(draft, name="x" * 201),
                    dict(draft, state={"deep": [[[[[[[[[[1]]]]]]]]]]})):
            self.assertEqual(self.req("POST", "/api/studio/make/draft/keep", {"draft": bad})[0], 400, bad)
        for bad in ({"id": "../x"}, {"id": 5}, {}):
            self.assertEqual(self.req("POST", "/api/studio/make/draft", bad)[0], 400, bad)
        with open(os.path.join(self.data, "studio", "drafts", "0123456789abcdef.json"), "w", encoding="utf-8") as f:
            f.write("{damaged")
        listed = self.req("GET", "/api/studio/make/drafts.json")[1]["drafts"]
        self.assertIn("Couldn't read this draft", next(d for d in listed if d["id"] == "0123456789abcdef")["error"])

    def test_lot_maker_keeps_lots(self):
        """(Phase 6) the lot being made, kept as it's built: kept again under its id, listed, opened, deleted to
        studio/removed and put back; anything the page never sends is refused, and a damaged file is listed as such."""
        lot = {"kind": "home", "width": 30, "depth": 30, "name": "Kept", "description": "",
               "plan": {"walls": [[12, 12, 13, 12, "2cd905d3", "2cd905d3"]], "floors": [[12, 12, "8d5b8978"]], "roofs": [], "roof": ""}}
        st, got = self.req("POST", "/api/studio/lots/keep", {"lot": lot})
        self.assertEqual(st, 200, got)
        pid = got["id"]
        self.assertRegex(pid, "^[0-9a-f]{16}$")
        self.assertEqual(self.req("POST", "/api/studio/lots/plan", {"id": pid})[1]["lot"], lot)
        self.assertEqual(self.req("POST", "/api/studio/lots/keep", {"id": pid, "lot": dict(lot, name="Kept again")})[1]["id"], pid)
        self.assertEqual([(p["id"], p["name"], p["walls"]) for p in studio.LotPlans(self.data).list()], [(pid, "Kept again", 1)])
        for bad in ({"lot": dict(lot, kind="castle")}, {"lot": dict(lot, extra=1)}, {"lot": {k: v for k, v in lot.items() if k != "plan"}},
                    {"lot": dict(lot, plan={"walls": [[1, 2]], "floors": []})}, {"id": "../x", "lot": lot}, {"id": "0" * 16, "lot": lot}, {"lot": [lot]}):
            with self.subTest(bad=str(bad)[:60]):
                self.assertEqual(self.req("POST", "/api/studio/lots/keep", bad)[0], 400)
        # (1311) a plan bigger than one lot is made with is kept, and opened again whole; one no lot could hold isn't
        wall, floor = lot["plan"]["walls"][0], lot["plan"]["floors"][0]
        huge = dict(lot, width=60, depth=60, plan=dict(lot["plan"], walls=[wall] * 4001, floors=[floor] * 3680))
        self.assertEqual(self.req("POST", "/api/studio/lots/keep", {"id": pid, "lot": huge})[1].get("id"), pid)
        self.assertEqual(self.req("POST", "/api/studio/lots/plan", {"id": pid})[1]["lot"], huge)
        self.assertEqual(self.req("POST", "/api/studio/lots/keep", {"lot": dict(huge, plan=dict(huge["plan"], floors=[floor] * 14401))})[0], 400)
        self.assertEqual(studio._lot_too_big(lot["plan"]), "")
        self.assertIn("4,001 tiles of wall in all, and the Lot maker can make a lot with up to 4,000. Take some walls out", studio._lot_too_big(huge["plan"]))
        self.assertIn("3,680 tiles of floor in all", studio._lot_too_big(dict(huge["plan"], walls=[wall])))
        self.assertIn("201 doors, windows and things", studio._lot_too_big(dict(lot["plan"], things=[0] * 201)))
        got = self.req("POST", "/api/studio/lots/check", dict(huge, hood="x"))[1]   # (1314: an answer, and why)
        self.assertFalse(got["ok"], got)
        self.assertRegex(got["problems"][0], r"^it has 4,001 tiles of wall in all, .* then try again\.$")
        self.assertRegex(self.req("POST", "/api/studio/lots/put", dict(huge, hood="x"))[1]["error"], "^Couldn't put it in the lot bin: it has 4,001 tiles of wall")
        self.assertEqual(self.req("POST", "/api/studio/lots/keep", {"id": pid, "lot": dict(lot, name="Kept again")})[1]["id"], pid)
        self.assertEqual(self.req("POST", "/api/studio/lots/forget", {"id": pid})[1], {"ok": True})
        self.assertEqual(studio.LotPlans(self.data).list(), [])
        self.assertTrue(os.path.isfile(os.path.join(self.data, "studio", "removed", "lot_" + pid + ".json")))
        self.assertEqual(self.req("POST", "/api/studio/lots/unforget", {"id": pid})[1], {"ok": True})
        self.assertEqual(self.req("POST", "/api/studio/lots/unforget", {"id": pid})[0], 400)
        with open(os.path.join(self.data, "studio", "lotplans", "0123456789abcdef.json"), "w") as f:
            f.write("{")
        listed = {p["id"]: p for p in studio.LotPlans(self.data).list()}
        self.assertEqual(listed[pid]["name"], "Kept again")
        self.assertIn("Couldn't read this lot", listed["0123456789abcdef"]["error"])

    def test_lot_maker_view_roofs(self):
        """(stage 3b) a made lot's roofs in the view: the covered faces in the covering's texture, up from the ceiling
        to a ridge half the span higher (45 degrees), along the longer side; a gable's two ends as plain wall, a
        hipped roof's none."""
        import test_lots as tl
        from dbpf import Package
        from studio import dbpf_write, lotwalls
        walls, floors = tl.two_rooms()

        class Planner:
            def _png(self, key, maker):
                return True

        def drawn(roofs):
            lot = lotwalls.built_lot(tl.built_template(), "Roofed", "", walls, floors, roofs, 0x0CDCC049)
            p = Package("roofed", dbpf_write.package_bytes(lot["resources"]))
            with mock.patch.object(studio, "roof_patterns", return_value={0x0CDCC049: "slate"}), \
                    mock.patch.object(studio, "_roof_tex", side_effect=lambda pl, n: "t-" + n):
                parts = studio.lot_view_roofs(Planner(), p, studio.lot_levels(p), lambda X, Y, Z: (X, Y, Z))
            out = {}
            for pt in parts:
                m = pt["mesh"]
                P = struct.unpack("<%df" % (m["n"] * 3), base64.b64decode(m["pos"]))
                out[pt["tex"]] = (m.get("roof"), m.get("wall"), [(P[i], P[i + 1], P[i + 2]) for i in range(0, len(P), 3)])
            return out
        gable = drawn([((12, 11), (16, 17), "gable")])
        self.assertEqual(sorted(gable), ["lm-gable", "t-slate"])
        roof, wall, pts = gable["t-slate"]
        self.assertEqual((roof, wall), (1, None))
        top = [p for p in pts if abs(p[2] - 5.275) < 1e-5]               # (r33: eaves 0.225 under the 3 m ceiling, then half of 4 tiles + 0.5 up)
        self.assertEqual({p[0] for p in top}, {14.0})                       # (the ridge along y, the longer side)
        self.assertEqual(round(min(p[2] for p in pts), 3), 2.775)          # (the eaves 0.5 past the walls, 0.225 below their top)
        self.assertEqual(gable["lm-gable"][:2], (None, 1))
        self.assertEqual({p[1] for p in gable["lm-gable"][2]}, {11.0, 17.0})   # (its ends on the short walls)
        hipped = drawn([((16, 11), (19, 17), "hipped")])
        self.assertEqual(sorted(hipped), ["t-slate"])
        self.assertAlmostEqual(max(p[2] for p in hipped["t-slate"][2]), 4.775, places=5)
        tall = drawn([((12, 11), (16, 17), "tall")])
        self.assertAlmostEqual(max(p[2] for p in tall["t-slate"][2]), 6.275, places=5)   # (its ridge across the short way: half of 6 up)
        # (18 Dec) in the Lot maker's view the gable ends are left to the attic walls the writer puts under them, cut to
        # the roof by lot_wall_parts as Scene cuts a placed lot's: before, those walls stood a whole storey up through it
        lot = lotwalls.built_lot(tl.built_template(), "Roofed", "", walls, floors, [((12, 11), (16, 17), "gable")], 0x0CDCC049)
        p = Package("roofed", dbpf_write.package_bytes(lot["resources"]))
        tris = []
        with mock.patch.object(studio, "roof_patterns", return_value={0x0CDCC049: "slate"}), \
                mock.patch.object(studio, "_roof_tex", side_effect=lambda pl, n: "t-" + n):
            parts = studio.lot_view_roofs(Planner(), p, studio.lot_levels(p), lambda X, Y, Z: (X, Y, Z), tris)
        self.assertEqual([pt["tex"] for pt in parts], ["t-slate"])
        self.assertEqual(len(tris), 4)
        roof_at = studio._roof_over(tris)
        self.assertAlmostEqual(roof_at(14.0, 11.0, 3.0), 5.275, places=5)    # (over the gable end's middle: the ridge)
        self.assertAlmostEqual(roof_at(12.0, 11.0, 3.0), 3.275, places=5)    # (over its corner: where the roof meets the wall)
        upper = drawn([((12, 11), (16, 17), "gable", 1)])
        self.assertAlmostEqual(max(p[2] for p in upper["t-slate"][2]), 8.275, places=5)   # (on top of the storey above: 6 m, then 2.275)

    def test_lot_walls_drawn_on_their_own_sides(self):
        """(Phase 6) a wall's first pattern is drawn on the side its first room is, (dy, -dx), as the game's own lots have
        it and the Lot maker writes it: a room made by lotwalls.built_lot, read back as Scene reads a lot, has its
        inside covering inside and its outside covering outside."""
        import test_lots as tl
        from dbpf import Package
        from studio import dbpf_write, lotwalls
        inside, outside = "ace48517", "2cc64250"
        edge = [((x, 12), (x + 1, 12)) for x in (12, 13)] + [((14, y), (14, y + 1)) for y in (12, 13)] \
            + [((x + 1, 14), (x, 14)) for x in (13, 12)] + [((12, y + 1), (12, y)) for y in (13, 12)]   # (round it anticlockwise)
        lot = lotwalls.built_lot(tl.built_template(), "Room", "", [(a, b, outside, inside) for a, b in edge], {})
        p = Package("room", dbpf_write.package_bytes(lot["resources"]))

        class Planner:
            def _png(self, key, maker):
                return True
        with mock.patch.object(studio, "floor_materials", return_value={}), mock.patch.object(studio, "_cc_cat", return_value={"floormats": {}}), \
                mock.patch.object(studio, "_catalog_scripts", return_value={"walls": {}}), \
                mock.patch.object(studio, "_material_tex", side_effect=lambda pl, n: "t-" + n if n in (inside, outside) else None):
            parts, drawn = studio.lot_wall_parts(Planner(), p, studio.lot_levels(p), lambda X, Y, Z: (X, Y, Z), lambda *n: n)
        self.assertEqual(len(drawn), 8)
        at = {pt["tex"]: struct.unpack("<%df" % (pt["mesh"]["n"] * 3), base64.b64decode(pt["mesh"]["pos"])) for pt in parts}
        xy = lambda P: [(P[i], P[i + 1]) for i in range(0, len(P), 3)]
        within = lambda x, y: 12 <= x <= 14 and 12 <= y <= 14   # (the room, its walls' middles on its edge)
        self.assertTrue(all(within(x, y) for x, y in xy(at["t-" + inside])), "the inside covering, inside")
        self.assertTrue(any(not within(x, y) for x, y in xy(at["t-" + outside])), "the outside covering, outside")

    def test_lot_maker_coverings(self):
        """(stage 2b) the walls and floors the room can have: the catalogue's shown ones, repeated names numbered; (3b)
        its roofs from their own entries; (r17) walls and floors with their catalogue cost."""
        from studio import coverings, dbpf_write, recolour
        install = os.path.join(self.data, "cov install")
        os.makedirs(os.path.join(install, "Base", "TSData", "Res", "Catalog", "Materials"))

        def entry(kind, guid, name, shown=1, old=0, cost=0, sub=""):
            v = {k: 0 for k in coverings.ENTRY_KEYS}
            v.update({k: "" for k, t in coverings.ENTRY_KIND.items() if t == coverings.TEXT})
            v.update(type=kind, guid=guid, name=name, showincatalog=shown, deprecated=old, material="m_%x" % guid, cost=cost, subsort=sub)
            return (coverings.COVER, 0x1C050000, guid, 0, coverings.entry_xml(v))
        with open(os.path.join(install, "Base", "TSData", "Res", "Catalog", "Materials", "c.package"), "wb") as f:
            f.write(dbpf_write.package_bytes([entry("floor", 0x30, "Olding Linoleum"), entry("floor", 0x20, "Olding Linoleum"),
                                              entry("floor", 0x10, "Carpet", cost=3, sub="carpet"), entry("wall", 0x40, '"Paste" Paint', cost=7, sub="paint"),
                                              entry("wall", 0x50, "Hidden", shown=0), entry("wall", 0x60, "Old", old=1)]))
        T, U = 0x0B8BEA18, 0xEB61E4F7   # (text, number)
        roof = lambda guid, name, shown=1, kind="roof": (studio.LOT_ROOF_ENTRY, 0x1C050000, guid, 0, recolour.cpf_bytes(
            [(T, "type", kind), (U, "guid", guid), (T, "name", name), (U, "showincatalog", shown), (T, "texturetop", "roof-%x" % guid)]))
        os.makedirs(os.path.join(install, "Base", "TSData", "Res", "Catalog", "Patterns"))
        with open(os.path.join(install, "Base", "TSData", "Res", "Catalog", "Patterns", "r.package"), "wb") as f:   # (stage 3b)
            f.write(dbpf_write.package_bytes([roof(0x70, "Gray Slate"), roof(0x80, "Hidden", shown=0), roof(0x90, "Not a roof", kind="wall")]))
        got = studio._lot_coverings(install)
        self.assertEqual(got["roofs"], [{"guid": "00000070", "name": "Gray Slate"}])
        self.assertEqual(got["floors"], [{"guid": "00000010", "name": "Carpet", "cost": 3, "group": "carpet"}, {"guid": "00000020", "name": "Olding Linoleum", "cost": 0, "group": "other"},
                                         {"guid": "00000030", "name": "Olding Linoleum 2", "cost": 0, "group": "other"}])   # (8.37, item 42: with the game's own group)
        self.assertEqual(got["walls"], [{"guid": "00000040", "name": '"Paste" Paint', "cost": 7, "group": "paint"}])   # (each with its price, r17 Q2)
        self.assertEqual(studio._lot_coverings(os.path.join(self.data, "none")), {"walls": [], "floors": [], "roofs": []})

    def test_photo_sims_wearing_a_downloads_file(self):
        """(Phase 5, P8) before Set aside: the photo Sims whose hairstyle or clothes come from these Downloads files;
        nothing said until the game's 3D files are read."""
        dl = os.path.join(self.data, "wear game", "Downloads")
        hair, outfit = "2c17b74a:00000001", "1a2b3c4d:00000002"
        planner = mock.Mock(status=lambda: "ready")
        skirt = "1a2b3c4d:00000003"
        planner.install.idx = {"pkgs": ["game.package", os.path.join(dl, "Hair", "bob.package"), os.path.join(dl, "dress.package"), os.path.join(dl, "skirt.package")],
                               "gzps": {hair: ("bob", 1)}, "outfits": {outfit: ("dress", 2), skirt: ("skirt", 3)}}   # (628: the index keeps each part's package by number)
        base = {"sex": "f", "fit": {}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black"}
        self.req("POST", "/api/studio/photosim", {"sim": dict(base, name="Wendy", style=hair, sname="Bob")})
        self.req("POST", "/api/studio/photosim", {"sim": dict(base, name="Pema", outfit=outfit, oname="Dress", bottom=skirt, bname="Skirt")})
        self.req("POST", "/api/studio/photosim", {"sim": dict(base, name="Lin")})
        ask = {"folder": dl, "files": ["Hair\\bob.package", "dress.package", "skirt.package", "other.package"]}
        with mock.patch.object(server.Handler, "_get_planner", lambda h: planner):
            got = self.req("POST", "/api/studio/photosims/wearing", ask)[1]
            self.assertEqual(got, {"wearing": {"Hair\\bob.package": [{"name": "Wendy", "what": "hair"}],
                                               "dress.package": [{"name": "Pema", "what": "clothes"}],
                                               "skirt.package": [{"name": "Pema", "what": "clothes"}]}})
            self.assertEqual(self.req("POST", "/api/studio/photosims/wearing", {"folder": dl, "files": "x"})[0], 400)
        cold = mock.Mock(status=lambda: "cold")
        with mock.patch.object(server.Handler, "_get_planner", lambda h: cold):
            self.assertEqual(self.req("POST", "/api/studio/photosims/wearing", ask)[1], {"wearing": {}, "unknown": True})

    def test_make_hairstyles_routes(self):
        """(Phase 4b group 4) hairstyles in Make for the game: each photo Sim with their photo's hair outline kept, planned
        in the style's colours, shown as outlines with how closely they match, checked with the game's copies taken as
        its own, put in the game since 8.07's Sitting B (HAIRSTYLES_IN_GAME, still obeyed when off); another Sim's id refused."""
        import test_hairstyles as th
        from studio import dbpf_write
        game = os.path.join(self.data, "hair game")
        os.makedirs(os.path.join(game, "Downloads"))
        key = "2c17b74a:00000001"
        planner = mock.Mock(status=lambda: "ready", game_faces=lambda: object(), _tid=lambda kind, name: "%s-%s" % (kind, name))
        planner.install.idx = {"gzps": {key: 1}}
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.data, "g6"), lambda: False)
        grid = base64.b64encode(bytes(studio.HAIR_GRID * studio.HAIR_GRID // 8)).decode()
        fit = {"hair": grid, "known": grid, "box": [-0.2, 0.2, 1.5, 1.9], "turn": 0.05, "mid": [0.0, 0.0]}
        sim = {"name": "Dolma", "sex": "f", "fit": {}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black", "style": key, "sname": "Test bob",
               "look": {"v": 1, "hair": [{"turn": 0.05, "grid": grid, "fit": fit}, {"turn": 0.8, "grid": grid, "fit": dict(fit, turn=0.8)}]}}
        sid = self.req("POST", "/api/studio/photosim", {"sim": sim})[1]["id"]
        other = self.req("POST", "/api/studio/photosim", {"sim": dict(sim, name="Bare", look={"v": 1})})[1]["id"]
        steps = [{"shape": [0.05] + [0.0] * (2 * studio.HAIR_SHAPE_K), "turn": 0.05, "mid": [0.0, 0.0]}]
        with mock.patch.object(server.Handler, "_get_planner", lambda h: planner), \
                mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, "install", made)), \
                mock.patch.object(studio, "_hair_source", lambda planner, install: th.FakeGame()), \
                mock.patch.object(studio, "hairstyle_steps", lambda *a, **k: (steps, {"front": [0.5, 0.6], "side": [0.4, 0.45]})), \
                mock.patch.object(studio, "steps_move", lambda planner, age, sex, s: th.up if s else None), \
                mock.patch.object(studio, "hairstyle_views", lambda *a, **k: [(0, (2, 2, bytes(16))), (1, (2, 2, bytes(16)))]), \
                mock.patch.object(studio, "_saved_sim_world", lambda install, downloads: th.world()), \
                mock.patch.object(studio, "_game_running", lambda: False):
            got = self.req("GET", "/api/studio/make/items.json?hood=x&kind=hairstyles")[1]
            self.assertEqual([(x["key"], x["sim"], x["label"]) for x in got["items"]], [(key, sid, "Dolma's hairstyle")], got)
            self.assertIn("face on and side", got["items"][0]["what"])
            ask = {"hood": "x", "kind": "hairstyles", "key": key, "sim": sid, "name": "Dolma bob"}
            got = self.req("POST", "/api/studio/make/plan", ask)[1]
            self.assertEqual((got["what"], got["parts"], got["views"], got["tested"], got["from"]), ("hairstyle", 2, [True, True], True, "Test bob"), got)
            own = self.req("POST", "/api/studio/make/preview", dict(ask, own=True))[1]   # (8.47: Hold to compare, every kind)
            self.assertTrue(own.get("pictures"), own)
            got = self.req("POST", "/api/studio/make/preview", ask)[1]
            self.assertEqual(([p["index"] for p in got["pictures"]], got["scores"]["front"]), ([0, 1], [0.5, 0.6]))
            got = self.req("POST", "/api/studio/make/check", ask)[1]
            self.assertTrue(got["ok"], got)
            self.assertEqual((got["kinds"]["CRES"], got["kinds"]["GMDC"], got["kinds"]["GZPS"]), (1, 2, 2))
            for bad in (dict(ask, sim=other), dict(ask, sim="0" * 16), dict(ask, sim="x"), dict(ask, key="2c17b74a:00000002")):
                self.assertEqual(self.req("POST", "/api/studio/make/check", bad)[0], 400, bad)
            with mock.patch.object(studio, "HAIRSTYLES_IN_GAME", False):   # (the switch still holds them back when off)
                self.assertIn("hairstyles wait for their test in the game", self.req("POST", "/api/studio/make", ask)[1]["error"])
            self.assertFalse(os.path.isdir(os.path.join(game, "Downloads", dbpf_write.FOLDER)) and os.listdir(os.path.join(game, "Downloads", dbpf_write.FOLDER)))
            self.assertTrue(studio.HAIRSTYLES_IN_GAME)   # (on in 8.07 after Sitting B)
            got = self.req("POST", "/api/studio/make", ask)[1]
            self.assertNotIn("error", got, got)
            self.assertTrue(os.path.isfile(os.path.join(game, "Downloads", dbpf_write.FOLDER, got["file"])))
            # (17 Dec) other ages wait for their own game test: a teen photo Sim is refused while it's off; with it on,
            # the adults' style also carries the teens' model and mesh, in one family
            self.assertTrue(studio.HAIRSTYLE_AGES_IN_GAME)   # (on since 18 Dec, after its Legacy copy test)
            teen = self.req("POST", "/api/studio/photosim", {"sim": dict(sim, name="Tess", age="Teen")})[1]["id"]
            with mock.patch.object(studio, "HAIRSTYLE_AGES_IN_GAME", False):   # (switched off, a teen is refused as before)
                self.assertIn("for teens, children and elders wait", self.req("POST", "/api/studio/make", dict(ask, sim=teen, name="Tess bob"))[1]["error"])
            with mock.patch.object(studio, "HAIRSTYLE_AGES_IN_GAME", True), \
                    mock.patch.object(studio, "_hair_source", lambda planner, install: th.FakeGame(teen=True)):
                got = self.req("POST", "/api/studio/make", dict(ask, name="Dolma bob two"))[1]
                self.assertNotIn("error", got, got)
                self.assertEqual(got["parts"], 3)
                with open(os.path.join(game, "Downloads", dbpf_write.FOLDER, got["file"]), "rb") as f:
                    raw = f.read()
                self.assertEqual(raw.count(b"s2t_tghair"), raw.count(b"s2t_ghair"), "only each model's own node keeps its name")
                self.assertIn(b"_t_cres", raw)

    def test_a_photo_sim_is_drawn_in_a_couple_pose(self):   # (1587: the pose was left out and they stood)
        seen = []

        class Planner:
            def __init__(self):
                self.install = self

            def ready(self, _):
                pass

            def rig(self, _):
                seen.append((self._stance_key, self._partner_age))
                return None, "Stopped here."

            def _pose_turns(self, *_):
                seen.append((self._stance_key, self._partner_age))
                raise ValueError("Stopped here.")

        spec = {"sex": "f", "tone": 2, "hair": "black"}
        for stance, partner in (("c-kisscheek-a", 4), ("o-sit", None)):
            p = Planner()
            self.assertRaises(ValueError, studio.photo_face, p, "", spec, stance=stance, age=3, partner=partner)
            self.assertRaises(ValueError, studio.wear_on, p, "", {}, 3, "f", stance, tone=2, partner=partner)
            self.assertEqual(seen, [(stance, partner)] * 2)
            self.assertIsNone(p._partner_age, "let go of afterwards")
            seen.clear()

    def test_photo_sims_through_the_routes(self):
        sim = {"name": "Dolma", "sex": "f", "fit": {"uumodnosesmallbig": 0.4}, "tone": 3, "eye": "dkbrown", "brow": "combed", "hair": "black"}
        code, got = self.req("POST", "/api/studio/photosim", {"sim": sim})
        self.assertEqual(code, 200)
        self.assertEqual(self.req("GET", "/api/studio/photosims")[1]["sims"][0]["id"], got["id"])
        self.assertEqual(self.req("POST", "/api/studio/photosim", {"sim": dict(sim, sex="q")})[0], 400)
        self.assertEqual(self.req("POST", "/api/studio/photo/fit", {"sex": "f", "rows": [1] * 5, "d": [[0, 0, 0]] * 5})[0], 400)   # (too few points)
        self.assertEqual(self.req("POST", "/api/studio/photo/fit", {"sex": "x", "rows": [1] * 20, "d": [[0, 0, 0]] * 20})[0], 400)
        self.assertIn(self.req("GET", f"/api/studio/photo/face.json?hood=nowhere&id={got['id']}")[0], (200, 404))   # (no 3D files or no such neighbourhood: never a crash)
        self.assertEqual(self.req("POST", "/api/studio/photosim/delete", {"id": got["id"]})[0], 200)
        self.assertEqual(self.req("POST", "/api/studio/photosim/delete", {"id": got["id"]})[0], 400)
        self.assertEqual(self.req("GET", "/api/studio/photo/sliders.json")[0], 200)
        for q in ("age=Adult&sex=x&kind=outfit", "age=Old&sex=f&kind=outfit", "age=Adult&sex=f&kind=shoes"):
            with self.subTest(q=q):
                self.assertIn(self.req("GET", "/api/studio/wardrobe.json?" + q)[0], (200, 400))   # (no 3D files in the test game: an answer, never a crash)
        self.assertIn(self.req("GET", "/api/studio/photo/face.json?hood=nowhere&spec=" + "%5B" * 5000)[0], (200, 400, 404))   # (deeply nested: refused, no crash)

    def test_photo_sims_limit(self):
        sc = studio.Scenes(self.data)
        sc.MAX_PHOTO_SIMS = 3
        sim = {"name": "A", "sex": "f", "fit": {}, "tone": 1, "eye": "dkbrown", "brow": "combed", "hair": "black"}
        for k in range(3):
            sc.save_photo_sim(sim, "%016x" % k)
        with self.assertRaises(studio.Bad):   # (a made-up new id counts as a new one)
            sc.save_photo_sim(sim, "%016x" % 99)
        sc.save_photo_sim(dict(sim, name="B"), "%016x" % 1)   # (changing one already there is fine)

    def test_extra_backgrounds_wait_for_the_game_files(self):
        self.assertEqual(self.req("GET", "/api/studio/extras"), (200, {"extras": None}))   # the test game has no 3D files

    def test_what_isnt_sent_by_its_page_is_refused(self):
        for path in studio.POST_ROUTES:
            for raw in (b"[1, 2]", b"not json", b'"text"', b'{"scene": {"v": 1, "sims": [{"guid": "x y"}]}}'):
                with self.subTest(path=path, raw=raw):   # (0.57: the bench route doesn't exist unless switched on, so it's not found)
                    self.assertEqual(self.req("POST", path, raw=raw)[0], 404 if path == "/api/studio/bench" and raw.startswith(b"{") else 400)
        self.assertEqual(self.req("GET", "/api/studio/scene?id=../../x")[0], 400)
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)   # too big: refused before it's read
        c.putrequest("POST", "/api/studio/scene")
        for k, v in (("Host", f"127.0.0.1:{self.port}"), ("Content-Type", "application/json"), ("Content-Length", str(studio.MAX_BODY + 1))):
            c.putheader(k, v)
        c.endheaders()
        self.assertEqual(c.getresponse().status, 413)
        c.close()

    def test_another_website_is_refused(self):
        for path in studio.GET_ROUTES + ["/studio/shell.js"]:
            with self.subTest(path=path):
                self.assertEqual(self.req("GET", path, headers=CROSS_SITE)[0], 403)
        for path in studio.POST_ROUTES:
            with self.subTest(path=path):
                self.assertEqual(self.req("POST", path, {}, headers=CROSS_SITE)[0], 403)

    def test_whether_the_game_is_in_front(self):
        """(0.74) the page's drawing rests while the game's window is in front: the server only looks."""
        import gamefocus
        for front in (True, False):
            with mock.patch.object(gamefocus, "game_in_front", lambda is_game: front and is_game(r"C:\Games\TSBin\Sims2EP9.exe")):
                self.assertEqual(self.req("GET", "/api/studio/front"), (200, {"game": front}))

    def test_every_route_is_listed(self):
        """(0.25) every path handle_get and handle_post answer is in GET_ROUTES or POST_ROUTES (patterns by an example),
        so the cross-site and hostile-request checks reach them all."""
        with open(studio.handle_get.__code__.co_filename, encoding="utf-8") as f:   # (server_parts/routes.py since 8.30)
            src = f.read()
        get_src = src[src.index("def handle_get("):src.index("def handle_post(")]
        post_src = src[src.index("def handle_post("):src.index("GET_ROUTES = [")]
        for part, listed in ((get_src, studio.GET_ROUTES), (post_src, studio.POST_ROUTES)):
            literals = set(re.findall(r'path == "(/api/studio/[^"]+)"', part))
            for group in re.findall(r'path in \(([^)]*)\)', part):
                literals |= set(re.findall(r'"(/api/studio/[^"]+)"', group))
            patterns = re.findall(r're\.fullmatch\(r"(/api/studio/[^"]+)", path\)', part)
            with self.subTest(handler="get" if listed is studio.GET_ROUTES else "post"):
                self.assertEqual(sorted(literals - set(listed)), [])
                for pat in patterns:
                    self.assertTrue(any(re.fullmatch(pat, x) for x in listed), pat + " has no example in the list")

    def test_room_for_a_video_or_picture(self):
        """(0.25) the tracker's own free-space check, asked before a video or a big picture goes to Downloads."""
        import savebackup
        self.assertEqual(self.req("GET", "/api/studio/space?mb=1&what=this+video"), (200, {"ok": True}))
        was = savebackup.free_space
        savebackup.free_space = lambda path: 10_000_000   # (a nearly full drive)
        try:
            code, r = self.req("GET", "/api/studio/space?mb=300&what=this+video")
            self.assertEqual(code, 200)
            self.assertTrue(r["error"].startswith("Couldn't save this video:") and r["error"].endswith("try again."), r["error"])
        finally:
            savebackup.free_space = was
        self.assertEqual(self.req("GET", "/api/studio/space?mb=lots")[0], 400)

    def test_their_own_colouring_at_another_age(self):
        """(0.56) a life stage the game saved no face for: that stage's skin in their own tone (an alien's green too),
        their own eyes and brows, no make-up on a younger face; a saved one is used as it is."""
        import face3d
        alien_teen = {"sex": "m", "faces": {2: ["tmface-s5", "uuface-eye-green", "uuface-browtweased-blond"], 4: ["emface-s5", "uuface-eye-green", "uuface-browtweased-grey"]}}
        self.assertEqual(face3d.other_age_face(alien_teen, {}, 1), ["cuface-s5", "uuface-eye-green", "uuface-browtweased-blond"])
        self.assertEqual(face3d.other_age_face(alien_teen, {}, 0), ["puface-s5", "uuface-eye-green", "uuface-browtweased-blond"])
        elder_only = {"sex": "m", "faces": {4: ["emface-s5", "uuface-eye-alien", "uuface-browcombed-grey"]}}
        self.assertEqual(face3d.other_age_face(elder_only, {"hair": ["Red", "Red"]}, 3), ["amface-s5", "uuface-eye-alien", "uuface-browcombed-red"])
        made_up = {"sex": "f", "faces": {3: ["afface-s4", "uuface-eye-gray", "uuface-lip-sparklingwine", "uuface-eyeliner", "uuface-browbushy-black"]}}
        self.assertEqual(face3d.other_age_face(made_up, {}, 2), ["afface-s4", "uuface-eye-gray", "uuface-browbushy-black"])   # (a teen girl: the women's face)
        self.assertEqual(face3d.other_age_face(made_up, {}, 4), ["efface-s4", "uuface-eye-gray", "uuface-browbushy-grey"])
        custom = {"sex": "f", "faces": {3: ["##0x1c0532fa!mycustomskin"]}}
        self.assertEqual(face3d.other_age_face(custom, {"skin": ["Dark"], "eyes": ["Light Blue"], "hair": ["Blond"]}, 1),
                         ["cuface-s4", "uuface-eye-ltblue", "uuface-browcombed-blond"])

    def test_the_pose_worker_talks_only_to_the_tracker(self):
        """(0.35) the pose model's worker gets its own rules (a worker doesn't take the page's): only this tracker
        may be contacted, so MediaPipe's usage log to Google is refused there too."""
        for name in ("mpworker.js", "ortworker.js"):   # (audit of 8.47, item 49: and the picture models')
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
            c.request("GET", "/studio/" + name, headers={"Host": f"127.0.0.1:{self.port}"})
            r = c.getresponse(); r.read(); c.close()
            self.assertEqual(r.status, 200)
            policy = r.getheader("Content-Security-Policy") or ""
            self.assertIn("connect-src 'self'", policy)
            self.assertIn("default-src 'none'", policy)
            self.assertNotIn("http", policy)

    def test_a_script_is_put_together_again_when_a_part_changes(self):
        """(2418) It's kept put together between requests, and a changed part shows at the next one."""
        web = os.path.join(self.tmp, "web")
        os.makedirs(os.path.join(web, "scene"))
        part = os.path.join(web, "scene", "a.js")
        for p, words in ((os.path.join(web, "scene.js"), "// include scene/a.js\n"), (part, "first();\n")):
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write(words)
        real = studio.pagefiles.page_bytes
        with mock.patch.object(studio, "WEB", web), mock.patch.object(studio.pagefiles, "page_bytes", side_effect=real) as made:
            self.assertEqual([self.req("GET", "/studio/scene.js")[1] for _ in range(2)], [b"first();\n"] * 2)
            self.assertEqual(made.call_count, 1)
            with open(part, "w", encoding="utf-8", newline="\n") as f:
                f.write("the second();\n")
            self.assertEqual(self.req("GET", "/studio/scene.js")[1], b"the second();\n")

    def test_switched_off_the_routes_dont_exist(self):
        server.STUDIO = None
        self.assertEqual(self.req("GET", "/api/studio/info")[0], 404)
        self.assertEqual(self.req("GET", "/studio/shell.js")[0], 404)
        self.assertIsNone(self.req("GET", "/api/status")[1]["studio"])


    def test_a_music_video_made_in_pieces(self):
        """(0.75) a music video through its routes: kept with a copy of its song, movement kept part by part, the video
        written in pieces (a stopped write carried on from where it got to, past bytes cut off), then given back whole."""
        song = bytes(4) + b"ftypisom" + bytes(500)
        code, r = self.req("POST", "/api/studio/video/part", {"index": 0, "data": base64.b64encode(song).decode(), "last": True})
        self.assertEqual(code, 200)
        project = {"v": 1, "name": "Vroom Vroom", "dur": 202.4, "cuts": [1.5, 3.25], "cast": [{"sim": "0000a001", "name": "Ann", "t": 20.9}],
                   "shots": [{"t0": 0, "t1": 1.5, "who": {"0": {"i": 0, "how": "sure", "v": 0.81}}}]}
        code, made = self.req("POST", "/api/studio/mv/save", {"project": project, "video": r["id"]})
        self.assertEqual(code, 200)
        mid = made["id"]
        self.assertRegex(mid, r"^[0-9a-f]{16}$")
        self.assertEqual(self.req("GET", f"/api/studio/mv/video?id={mid}")[1], song)
        self.assertEqual(self.req("GET", "/api/studio/mv/list")[1]["videos"][0]["name"], "Vroom Vroom")
        part = {"motion": {"fps": 15, "bones": ["pelvis"], "q": [0, 0, 0, 10000], "lift": [0], "turn": [0]}, "cam": None}
        self.assertEqual(self.req("POST", "/api/studio/mv/part", {"id": mid, "n": 3, "who": 1, "data": part})[0], 200)
        self.assertEqual(self.req("GET", f"/api/studio/mv/part?id={mid}&n=3&who=1")[1], part)
        got = self.req("GET", f"/api/studio/mv/project?id={mid}")[1]
        self.assertEqual((got["project"]["cast"][0]["name"], got["parts"], got["out"]["size"]), ("Ann", ["3-1"], 0))
        self.assertIsNone(got["scene"], "one saved without its scene has none")
        # (8.37, item 30) the scene it's made in, kept with it through the scene's own checker; a bad one refused
        scene = {"v": 1, "name": "", "hood": "1~N001", "sims": [], "items": []}
        self.assertEqual(self.req("POST", "/api/studio/mv/save", {"id": mid, "project": project, "scene": scene})[0], 200)
        kept = self.req("GET", f"/api/studio/mv/project?id={mid}")[1]["scene"]
        self.assertEqual((kept["v"], kept["hood"], kept["sims"]), (1, "1~N001", []))
        self.assertEqual(self.req("POST", "/api/studio/mv/save", {"id": mid, "project": project, "scene": {"v": 1, "sims": "lots"}})[0], 400)
        with open(os.path.join(self.data, "studio", "musicvideos", mid, "scene.json"), "w", encoding="utf-8") as f:
            f.write('{"v": 2}')
        self.assertIsNone(self.req("GET", f"/api/studio/mv/project?id={mid}")[1]["scene"], "a changed one is left out")
        b = lambda x: base64.b64encode(x).decode()   # noqa: E731
        self.assertEqual(self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "start", "data": b(b"head" + bytes(12))})[1], {"size": 16})
        self.assertEqual(self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "add", "at": 16, "data": b(b"AAAA"), "state": {"frames": 1}})[1], {"size": 20})
        self.assertEqual(self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "add", "at": 20, "data": b(b"lost")})[1], {"size": 24})
        # (the page stopped after its last kept state: it carries on from that state's offset, the bytes after it cut off)
        out = self.req("GET", f"/api/studio/mv/project?id={mid}")[1]["out"]
        self.assertEqual((out["size"], out["state"]), (24, {"frames": 1}))
        self.assertEqual(self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "add", "at": 20, "data": b(b"BB")})[1], {"size": 22})
        self.assertEqual(self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "patch", "at": 4, "data": b(b"XY")})[1], {"size": 22})
        self.assertEqual(self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "end", "name": "Vroom Vroom/../x"})[1], {"file": "Vroom Vroom..x.mp4"})
        code, data = self.req("GET", f"/api/studio/mv/file?id={mid}")
        self.assertEqual((code, data), (200, b"headXY" + bytes(10) + b"AAAABB"))
        self.assertEqual(self.req("GET", f"/api/studio/mv/project?id={mid}")[1]["out"]["file"], "Vroom Vroom..x.mp4")
        # what the page sends wrongly is refused, and nothing outside the music video's folder is touched
        for path, body in (("/api/studio/mv/out", {"id": mid, "op": "add", "at": 99, "data": b(b"x")}),
                           ("/api/studio/mv/out", {"id": mid, "op": "patch", "at": 5000, "data": b(b"x")}),
                           ("/api/studio/mv/out", {"id": mid, "op": "add", "at": 0, "data": "not base64!"}),
                           ("/api/studio/mv/out", {"id": mid, "op": "delete"}),
                           ("/api/studio/mv/out", {"id": "../../x", "op": "start", "data": ""}),
                           ("/api/studio/mv/part", {"id": mid, "n": 400, "who": 0, "data": {}}),
                           ("/api/studio/mv/part", {"id": mid, "n": 1, "who": 6, "data": {}}),
                           ("/api/studio/mv/part", {"id": mid, "n": True, "who": 0, "data": {}}),
                           ("/api/studio/mv/part", {"id": mid, "n": 1, "who": 0, "data": {"bad key!": 1}}),
                           ("/api/studio/mv/part", {"id": mid, "n": 1, "who": 0, "data": {"x": "y" * 301}}),
                           ("/api/studio/mv/save", {"id": mid, "project": {"a": [[[[[[[[[[1]]]]]]]]]]}}),
                           ("/api/studio/mv/save", {"project": {"name": "x"}, "video": "../videos/x"}),
                           ("/api/studio/mv/save", {"id": "0123456789abcdef", "project": {"name": "x"}}),
                           ("/api/studio/mv/delete", {"id": "zz"})):
            with self.subTest(path=path, body=str(body)[:60]):
                self.assertEqual(self.req("POST", path, body)[0], 400)
        for path in (f"/api/studio/mv/part?id={mid}&n=../1&who=0", f"/api/studio/mv/part?id={mid}&n=9&who=0", "/api/studio/mv/project?id=..%2F..",
                     "/api/studio/mv/file?id=0123456789abcdef", "/api/studio/mv/nothing"):
            with self.subTest(path=path):
                self.assertIn(self.req("GET", path)[0], (400, 404))
        # dropped movement goes with any half-written video; a removed music video is moved aside, never deleted
        self.assertEqual(self.req("POST", "/api/studio/mv/drop", {"id": mid})[0], 200)
        self.assertEqual(self.req("GET", f"/api/studio/mv/project?id={mid}")[1]["parts"], [])
        self.assertEqual(self.req("POST", "/api/studio/mv/delete", {"id": mid})[0], 200)
        self.assertEqual(self.req("GET", "/api/studio/mv/list")[1]["videos"], [])
        self.assertTrue(os.path.isdir(os.path.join(self.data, "studio", "removed", "musicvideos", mid)))
        self.assertEqual(self.req("POST", "/api/studio/clear", {"what": "removed"})[0], 200)
        self.assertFalse(os.path.exists(os.path.join(self.data, "studio", "removed", "musicvideos", mid)))

    def test_the_list_marks_the_music_video_a_new_one_sets_aside(self):
        """(8.35) a fourth music video set the oldest aside without a word: the list marks the one that would go, so the
        page asks first, naming it."""
        song = base64.b64encode(bytes(4) + b"ftypisom" + bytes(100)).decode()
        vid = self.req("POST", "/api/studio/video/part", {"index": 0, "data": song, "last": True})[1]["id"]
        root = os.path.join(self.data, "studio", "musicvideos")
        ids = []
        for k in range(3):
            ids.append(self.req("POST", "/api/studio/mv/save", {"project": {"name": f"Song {k}"}, "video": vid})[1]["id"])
            for dp, dn, fn in os.walk(os.path.join(root, ids[-1])):
                for x in dn + fn:
                    os.utime(os.path.join(dp, x), (1_000_000 + k, 1_000_000 + k))
            rows = self.req("GET", "/api/studio/mv/list")[1]["videos"]
            self.assertEqual([r["aside"] for r in rows], [False] * len(rows) if k < 2 else [False, False, True], k)
        self.assertEqual(rows[2]["id"], ids[0], "the oldest")
        ids.append(self.req("POST", "/api/studio/mv/save", {"project": {"name": "Song 3"}, "video": vid})[1]["id"])
        self.assertTrue(os.path.isdir(os.path.join(self.data, "studio", "removed", "musicvideos", ids[0])), "the one marked is the one set aside")

    def test_only_the_last_three_music_videos_are_kept(self):
        """(0.75) starting a fourth music video moves the oldest aside."""
        from studio import musicvideo
        song = base64.b64encode(bytes(4) + b"ftypisom" + bytes(100)).decode()
        vid = self.req("POST", "/api/studio/video/part", {"index": 0, "data": song, "last": True})[1]["id"]
        root = os.path.join(self.data, "studio", "musicvideos")

        def age(mid, at):   # (everything in its folder last written then)
            for dp, dn, fn in os.walk(os.path.join(root, mid)):
                for x in dn + fn:
                    os.utime(os.path.join(dp, x), (at, at))
        ids = []
        for k in range(4):
            ids.append(self.req("POST", "/api/studio/mv/save", {"project": {"name": f"Song {k}"}, "video": vid})[1]["id"])
            age(ids[-1], 1_000_000 + k)   # (each a second newer than the last)
        kept = [r["id"] for r in self.req("GET", "/api/studio/mv/list")[1]["videos"]]
        self.assertEqual(kept, ids[:0:-1])
        self.assertEqual(musicvideo.KEEP, 3)
        self.assertTrue(os.path.isdir(os.path.join(self.data, "studio", "removed", "musicvideos", ids[0])))
        # the oldest by its project, but its movement written a moment ago (being made in another window): kept
        os.utime(os.path.join(root, ids[1], "parts"), None)
        ids.append(self.req("POST", "/api/studio/mv/save", {"project": {"name": "Song 4"}, "video": vid})[1]["id"])
        self.assertTrue(os.path.isdir(os.path.join(root, ids[1])), "one being worked on isn't moved aside")
        self.assertFalse(os.path.isdir(os.path.join(root, ids[2])), "the oldest one not being worked on is")
        # a folder left without its project (stopped while the song was copied in) goes once it's a day old
        stray = os.path.join(root, "00000000000000ff")
        os.makedirs(stray)
        with open(os.path.join(stray, "source.mp4"), "wb") as f:
            f.write(bytes(10))
        age("00000000000000ff", time.time() - 2 * 86400)
        self.req("POST", "/api/studio/mv/save", {"project": {"name": "Song 5"}, "video": vid})
        self.assertFalse(os.path.isdir(stray))

    def test_a_finished_music_video_never_takes_the_songs_place(self):
        """(0.75, review) a song called "source" or a Windows device name, and one made again: the song's own copy is
        never written over, and the old video stays until the new one is whole."""
        song = bytes(4) + b"ftypisom" + bytes(100)
        vid = self.req("POST", "/api/studio/video/part", {"index": 0, "data": base64.b64encode(song).decode(), "last": True})[1]["id"]
        b = lambda x: base64.b64encode(x).decode()   # noqa: E731
        for name, want in (("source", "source.mp4"), ("Source", "Source.mp4"), ("CON", "Music video CON.mp4"), ("nul.txt", "Music video nul.txt.mp4")):
            with self.subTest(name=name):
                mid = self.req("POST", "/api/studio/mv/save", {"project": {"name": name}, "video": vid})[1]["id"]
                self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "start", "data": b(b"one")})
                self.assertEqual(self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "end", "name": name})[1], {"file": want})
                self.assertEqual(self.req("GET", f"/api/studio/mv/video?id={mid}")[1], song)
                self.assertEqual(self.req("GET", f"/api/studio/mv/file?id={mid}")[1], b"one")
                # made again: the first stays until the second is finished, and a stopped write's state doesn't carry over
                self.assertEqual(self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "start", "data": b(b"tw")})[0], 200)
                self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "add", "at": 2, "data": b(b"o"), "state": {"frames": 1}})
                self.assertEqual(self.req("GET", f"/api/studio/mv/file?id={mid}")[1], b"one")
                self.assertEqual(self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "start", "data": b(b"tw")})[0], 200)
                self.assertIsNone(self.req("GET", f"/api/studio/mv/project?id={mid}")[1]["out"]["state"])
                self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "add", "at": 2, "data": b(b"o")})
                self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "end", "name": "Second"})
                self.assertEqual(self.req("GET", f"/api/studio/mv/file?id={mid}")[1], b"two")
                self.assertEqual(self.req("GET", f"/api/studio/mv/project?id={mid}")[1]["out"]["file"], "Second.mp4")

    def test_a_music_videos_joins_are_kept(self):
        """(1.07) A music video's choice of cuts or cross-fades between shots is kept and given back as sent, as is a
        stopped video's state saying which it was drawn with; what isn't plain data is still refused."""
        song = bytes(4) + b"ftypisom" + bytes(500)
        r = self.req("POST", "/api/studio/video/part", {"index": 0, "data": base64.b64encode(song).decode(), "last": True})[1]
        opts = {"hands": True, "face": True, "game": False, "feet": True, "camera": True, "size": "720", "joins": "fade", "lips": False}
        project = {"v": 1, "name": "Vroom Vroom", "dur": 4.0, "cuts": [2.0], "cast": [], "opts": opts,
                   "shots": [{"t0": 0, "t1": 2.0}, {"t0": 2.0, "t1": 4.0}]}
        code, made = self.req("POST", "/api/studio/mv/save", {"project": project, "video": r["id"]})
        self.assertEqual(code, 200)
        mid = made["id"]
        self.assertEqual(self.req("GET", f"/api/studio/mv/project?id={mid}")[1]["project"]["opts"]["joins"], "fade")
        # (changed back to cuts on the finished screen: kept the same way)
        project["opts"] = {**opts, "joins": "cut"}
        self.assertEqual(self.req("POST", "/api/studio/mv/save", {"id": mid, "project": project})[0], 200)
        self.assertEqual(self.req("GET", f"/api/studio/mv/project?id={mid}")[1]["project"]["opts"]["joins"], "cut")
        # (the drawing's state carries the joins, so a resume with other joins starts afresh in the page)
        b = lambda x: base64.b64encode(x).decode()   # noqa: E731
        self.assertEqual(self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "start", "data": b(bytes(16))})[0], 200)
        state = {"v": 1, "w": 1280, "h": 720, "n": 120, "fps": 30, "joins": "fade", "frames": 1, "at": 16}
        self.assertEqual(self.req("POST", "/api/studio/mv/out", {"id": mid, "op": "add", "at": 16, "data": "", "state": state})[0], 200)
        self.assertEqual(self.req("GET", f"/api/studio/mv/project?id={mid}")[1]["out"]["state"]["joins"], "fade")
        # hostile choices are refused as any other bad project is (the page itself treats anything but "fade" as cuts)
        for bad in ("f" * 301, {"a": [[[[[[[[1]]]]]]]]}):
            with self.subTest(bad=str(bad)[:20]):
                self.assertEqual(self.req("POST", "/api/studio/mv/save", {"id": mid, "project": {**project, "opts": {**opts, "joins": bad}}})[0], 400)
        self.assertEqual(self.req("POST", "/api/studio/mv/save", {"id": mid, "project": {**project, "opts": {**opts, "joins!": "fade"}}})[0], 400)
        self.assertEqual(self.req("GET", f"/api/studio/mv/project?id={mid}")[1]["project"]["opts"]["joins"], "cut")

    # ---- (1.07) the video editor's videos
    def a_video(self, **over):
        p = {"v": 1, "name": "The Baldwins' week", "join": {"k": "xfade", "d": 0.5}, "start": "fade", "end": "fade", "size": "1080",
             "clips": [{"id": "c0000001", "kind": "card", "name": "", "len": 4, "in": 0, "out": 4, "text": "The Baldwins", "text2": "", "font": "plain", "colour": "white", "bg": "black"}],
             "titles": [{"id": "f0000001", "at": 1, "dur": 3, "text": "Monday", "text2": "", "style": "low", "font": "plain", "colour": "white", "fade": True}],
             "sounds": [{"id": "50000001", "row": "music", "src": "own:0123456789abcdef", "name": "Song", "at": 0, "in": 0, "dur": 30, "len": 200, "vol": 0.8, "fade": True}]}
        p.update(over)
        return p

    def test_a_video_kept_and_checked(self):
        """(1.07) a video's plan is kept in its fixed layout: defaults filled in, anything else refused, nothing written
        outside its own folder."""
        code, r = self.req("POST", "/api/studio/edit/save", {"project": self.a_video()})
        self.assertEqual(code, 200)
        vid = r["id"]
        self.assertRegex(vid, r"^[0-9a-f]{16}$")
        got = self.req("GET", f"/api/studio/edit/project?id={vid}")[1]
        self.assertEqual(got["project"]["clips"][0]["cam"], "none")   # (filled in)
        self.assertEqual(got["project"]["clips"][0]["join"], {"k": "xfade", "d": 0.5})
        self.assertEqual((got["media"], got["out"]["size"], got["out"]["file"]), ([], 0, ""))
        lst = self.req("GET", "/api/studio/edit/list")[1]["videos"]
        self.assertEqual([(v["id"], v["name"], v["clips"], v["dur"]) for v in lst], [(vid, "The Baldwins' week", 1, 4.0)])
        card = self.a_video()["clips"][0]
        bad = [{"clips": [{**card, "kind": "film"}]}, {"clips": [{**card, "m": "0123456789abcdef.mp4"}]},
               {"clips": [{**card, "kind": "scene"}]}, {"clips": [{**card, "kind": "pic", "m": "0123456789abcdef.mp4"}]},
               {"clips": [{**card, "kind": "vid"}]}, {"clips": [{**card, "kind": "vid", "m": "0123456789abcdef.jpg"}]},
               {"clips": [{**card, "kind": "scene", "m": "../../x.mp4"}]}, {"clips": [{**card, "in": 3.95}]},
               {"clips": [{**card, "out": 5}]}, {"clips": [{**card, "join": {"k": "spin"}}]}, {"clips": [{**card, "cam": "zoom"}]},
               {"clips": [{**card, "extra": 1}]}, {"clips": [card, card]}, {"clips": [{**card, "id": f"c000{n:04d}", "len": 3600, "out": 3600} for n in range(2)]},
               {"clips": [card] * 0 + [{**card, "id": "c%07d" % n} for n in range(201)]},
               {"titles": [{"id": "t1", "at": 0, "dur": 1}]}, {"titles": [{**self.a_video()["titles"][0], "style": "huge"}]},
               {"sounds": [{**self.a_video()["sounds"][0], "src": "/etc/passwd"}]}, {"sounds": [{**self.a_video()["sounds"][0], "dur": 300}]},
               {"name": "x" * 81}, {"name": "a\nb"}, {"v": 2}, {"v": True}, {"size": "4k"}, {"other": 1}]
        for over in bad:
            with self.subTest(over=str(over)[:80]):
                self.assertEqual(self.req("POST", "/api/studio/edit/save", {"id": vid, "project": self.a_video(**over)})[0], 400)
        self.assertEqual(self.req("POST", "/api/studio/edit/save", {"id": "0123456789abcdef", "project": self.a_video()})[0], 400)
        self.assertEqual(self.req("POST", "/api/studio/edit/save", {"id": "../x", "project": self.a_video()})[0], 400)
        self.assertEqual(self.req("GET", f"/api/studio/edit/project?id={vid}")[1]["project"]["name"], "The Baldwins' week")   # (unchanged)
        # deleted: moved aside, Undo puts it back, Clear removes it for good
        self.assertEqual(self.req("POST", "/api/studio/edit/delete", {"id": vid})[0], 200)
        self.assertEqual(self.req("GET", "/api/studio/edit/list")[1]["videos"], [])
        self.assertEqual(self.req("POST", "/api/studio/edit/restore", {"id": vid})[0], 200)
        self.assertEqual(len(self.req("GET", "/api/studio/edit/list")[1]["videos"]), 1)
        self.assertEqual(self.req("POST", "/api/studio/edit/restore", {"id": vid})[0], 400)
        self.req("POST", "/api/studio/edit/delete", {"id": vid})
        self.assertEqual(self.req("POST", "/api/studio/clear", {"what": "removed"})[0], 200)
        self.assertFalse(os.path.exists(os.path.join(self.data, "studio", "removed", "edits", vid)))
        self.assertIn("edits", [x[0] for x in self.req("GET", "/api/studio/info")[1]["usage"]["parts"]])

    def test_a_split_clips_share_of_its_camera_move_is_kept(self):
        """(8.37) a clip split in two keeps each half's share of its camera move, so the move carries on across the cut
        instead of starting again; a clip that was never split has none, and a share that isn't one is refused."""
        card = self.a_video()["clips"][0]
        halves = [{**card, "cam": "in", "camTo": 0.5}, {**card, "id": "c0000002", "cam": "in", "camFrom": 0.5}, {**card, "id": "c0000003"}]
        code, r = self.req("POST", "/api/studio/edit/save", {"project": self.a_video(clips=halves)})
        self.assertEqual(code, 200)
        got = self.req("GET", f"/api/studio/edit/project?id={r['id']}")[1]["project"]["clips"]
        self.assertEqual([(c.get("camFrom"), c.get("camTo")) for c in got], [(0.0, 0.5), (0.5, 1.0), (None, None)])
        for bad in ({"camFrom": 0.6, "camTo": 0.4}, {"camTo": 1.5}, {"camFrom": "half"}, {"camFrom": True}):
            with self.subTest(bad=bad):
                self.assertEqual(self.req("POST", "/api/studio/edit/save", {"id": r["id"], "project": self.a_video(clips=[{**card, **bad}])})[0], 400)

    def test_a_videos_clips_pictures_and_finished_file(self):
        """(1.07) a clip's video written in pieces, then sent back whole or in a range (the preview jumps about); its
        scene copy checked as scenes are; pictures from this PC and kept pictures; the finished video in pieces."""
        vid = self.req("POST", "/api/studio/edit/save", {"project": self.a_video()})[1]["id"]
        b = lambda x: base64.b64encode(x).decode()   # noqa: E731
        head = b"\x00\x00\x00\x0cftyp" + bytes(4)   # (an MP4 or MOV starts with its ftyp box)
        code, r = self.req("POST", "/api/studio/edit/media", {"id": vid, "op": "start", "data": b(head)})
        self.assertEqual(code, 200)
        m = r["m"]
        self.assertRegex(m, r"^[0-9a-f]{16}\.mp4$")
        self.assertEqual(self.req("POST", "/api/studio/edit/media", {"id": vid, "op": "add", "m": m, "at": 12, "data": b(b"lost")})[1], {"size": 16})
        self.assertEqual(self.req("POST", "/api/studio/edit/media", {"id": vid, "op": "add", "m": m, "at": 12, "data": b(b"ABCDEF")})[1], {"size": 18})
        self.assertEqual(self.req("POST", "/api/studio/edit/media", {"id": vid, "op": "patch", "m": m, "at": 8, "data": b(b"zz")})[1], {"size": 18})
        self.assertEqual(self.req("GET", f"/api/studio/edit/media?id={vid}&m={m}")[0], 400)   # (not whole yet)
        self.assertEqual(self.req("POST", "/api/studio/edit/media", {"id": vid, "op": "end", "m": m})[1], {"m": m})
        self.assertEqual(self.req("GET", f"/api/studio/edit/media?id={vid}&m={m}"), (200, b"\x00\x00\x00\x0cftypzz" + bytes(2) + b"ABCDEF"))
        # (1.07) a video file from the PC comes the same way: anything that isn't an MP4 or MOV is refused at the end,
        # and its part file goes
        junk = self.req("POST", "/api/studio/edit/media", {"id": vid, "op": "start", "data": b(b"RIFF" + bytes(20))})[1]["m"]
        self.assertEqual(self.req("POST", "/api/studio/edit/media", {"id": vid, "op": "end", "m": junk})[0], 400)
        self.assertEqual(self.req("POST", "/api/studio/edit/media", {"id": vid, "op": "end", "m": junk})[0], 400)   # (gone)
        self.assertFalse(any(f.startswith(junk[:-4]) for f in os.listdir(os.path.join(self.data, "studio", "edits", vid, "media"))))
        self.assertEqual(self.req("GET", f"/api/studio/edit/media?id={vid}&m={m}", headers={"Range": "bytes=12-13"}), (206, b"AB"))
        self.assertEqual(self.req("GET", f"/api/studio/edit/media?id={vid}&m={m}", headers={"Range": "bytes=-2"}), (206, b"EF"))
        self.assertEqual(self.req("GET", f"/api/studio/edit/media?id={vid}&m={m}", headers={"Range": "bytes=16-"}), (206, b"EF"))
        self.assertEqual(self.req("GET", f"/api/studio/edit/media?id={vid}&m={m}", headers={"Range": "bytes=40-"})[0], 416)
        # the scene it came from, checked as saved scenes are
        self.assertEqual(self.req("POST", "/api/studio/edit/scene", {"id": vid, "m": m, "scene": a_scene()})[0], 200)
        self.assertEqual(self.req("GET", f"/api/studio/edit/scene?id={vid}&m={m}")[1]["scene"]["name"], "Roselands at home")
        self.assertEqual(self.req("POST", "/api/studio/edit/scene", {"id": vid, "m": m, "scene": a_scene(sims="x")})[0], 400)
        self.assertEqual(self.req("POST", "/api/studio/edit/scene", {"id": vid, "m": "../x.mp4", "scene": a_scene()})[0], 400)
        # pictures: a PNG or JPEG from this PC, or a picture kept with Sims (copied, so removing it there keeps the video's)
        png = b"\x89PNG\r\n\x1a\n" + bytes(20)
        p1 = self.req("POST", "/api/studio/edit/picture", {"id": vid, "data": b(png)})[1]["m"]
        self.assertRegex(p1, r"^[0-9a-f]{16}\.png$")
        self.assertEqual(self.req("GET", f"/api/studio/edit/media?id={vid}&m={p1}"), (200, png))
        self.assertEqual(self.req("POST", "/api/studio/edit/picture", {"id": vid, "data": b(b"GIF89a" + bytes(10))})[0], 400)
        os.makedirs(os.path.join(self.data, "studio", "pictures"), exist_ok=True)
        with open(os.path.join(self.data, "studio", "pictures", "00000000000000aa.jpg"), "wb") as fh:
            fh.write(b"\xff\xd8\xff\xe0" + bytes(10))
        with open(os.path.join(self.data, "studio", "kept.json"), "w", encoding="utf-8") as fh:
            json.dump([{"id": "00000000000000aa", "guids": ["0000a001"], "hood": "1~N001", "made": 5}, {"id": "../x"}], fh)
        self.assertEqual(self.req("GET", "/api/studio/edit/pictures")[1]["pictures"], [{"id": "00000000000000aa", "made": 5, "guids": ["0000a001"], "hood": "1~N001"}])
        p2 = self.req("POST", "/api/studio/edit/picture", {"id": vid, "kept": "00000000000000aa"})[1]["m"]
        self.assertRegex(p2, r"^[0-9a-f]{16}\.jpg$")
        self.assertEqual(self.req("POST", "/api/studio/edit/picture", {"id": vid, "kept": "../pictures/x"})[0], 400)
        self.assertEqual(self.req("POST", "/api/studio/edit/mv", {"id": vid, "mv": "0123456789abcdef"})[0], 400)
        for path in (f"/api/studio/edit/media?id={vid}&m=..%2Fproject.json", f"/api/studio/edit/media?id={vid}&m=0123456789abcdef.mp4",
                     f"/api/studio/edit/scene?id={vid}&m={p1}", "/api/studio/edit/file?id=" + vid, "/api/studio/edit/nothing"):
            with self.subTest(path=path):
                self.assertIn(self.req("GET", path)[0], (400, 404))
        # a plan naming them is kept; the finished video, written in pieces and carried on, then given back whole
        clips = [{"id": "c0000002", "kind": "scene", "m": m, "name": "Hug", "len": 6, "in": 1, "out": 5, "sound": True},
                 {"id": "c0000003", "kind": "pic", "m": p1, "name": "", "len": 4, "in": 0, "out": 4, "cam": "in"}]
        self.assertEqual(self.req("POST", "/api/studio/edit/save", {"id": vid, "project": self.a_video(clips=clips)})[0], 200)
        self.assertEqual(sorted(self.req("GET", f"/api/studio/edit/project?id={vid}")[1]["media"]), sorted([m, p1, p2]))
        self.assertEqual(self.req("POST", "/api/studio/edit/out", {"id": vid, "op": "start", "data": b(b"head")})[1], {"size": 4})
        self.assertEqual(self.req("POST", "/api/studio/edit/out", {"id": vid, "op": "add", "at": 4, "data": b(b"AB"), "state": {"frames": 2}})[1], {"size": 6})
        self.assertEqual(self.req("GET", f"/api/studio/edit/project?id={vid}")[1]["out"]["state"], {"frames": 2})
        self.assertEqual(self.req("POST", "/api/studio/edit/out", {"id": vid, "op": "add", "at": 9, "data": b(b"x")})[0], 400)
        self.assertEqual(self.req("POST", "/api/studio/edit/out", {"id": vid, "op": "end", "name": "Week/../one"})[1], {"file": "Week..one.mp4"})
        self.assertEqual(self.req("GET", f"/api/studio/edit/file?id={vid}"), (200, b"headAB"))
        self.assertEqual(self.req("GET", "/api/studio/edit/list")[1]["videos"][0]["file"], "Week..one.mp4")
        # media nothing names goes a day after it was last used: a save that names a file marks it used (a clip added
        # long ago, taken out today, can still come back with Undo today)
        from studio import videoedit
        eds = videoedit.Edits(os.path.join(self.data, "studio"))
        old = time.time() - 2 * 86400
        for f in (p2, m, m[:-4] + ".json"):
            os.utime(os.path.join(eds.root, vid, "media", f), (old, old))
        self.assertEqual(self.req("POST", "/api/studio/edit/save", {"id": vid, "project": self.a_video(clips=clips)})[0], 200)
        self.assertEqual(sorted(self.req("GET", f"/api/studio/edit/project?id={vid}")[1]["media"]), sorted([m, p1]))
        self.assertTrue(os.path.isfile(os.path.join(eds.root, vid, "media", m[:-4] + ".json")))
        self.assertEqual(self.req("POST", "/api/studio/edit/save", {"id": vid, "project": self.a_video(clips=clips[1:])})[0], 200)
        self.assertEqual(sorted(self.req("GET", f"/api/studio/edit/project?id={vid}")[1]["media"]), sorted([m, p1]))   # (taken out today: kept)

    def test_made_videos_on_their_sims_pages(self):
        """(Phase 5, P10) a made video is listed on the pages of the Sims in its clips from Scene (from each clip's
        copy of its scene), only once it's made; Remove takes it off one Sim's page, and Undo puts it back."""
        b = lambda x: base64.b64encode(x).decode()   # noqa: E731
        vid = self.req("POST", "/api/studio/edit/save", {"project": self.a_video()})[1]["id"]
        m = self.req("POST", "/api/studio/edit/media", {"id": vid, "op": "start", "data": b(b"\x00\x00\x00\x0cftyp" + bytes(4))})[1]["m"]
        self.req("POST", "/api/studio/edit/media", {"id": vid, "op": "end", "m": m})
        self.assertEqual(self.req("POST", "/api/studio/edit/scene", {"id": vid, "m": m, "scene": a_scene()})[0], 200)
        clips = [{"id": "c0000002", "kind": "scene", "m": m, "name": "Hug", "len": 6, "in": 1, "out": 5, "sound": True}]
        self.req("POST", "/api/studio/edit/save", {"id": vid, "project": self.a_video(clips=clips)})
        on = lambda guid, hood="1~N001": self.req("GET", f"/api/studio/edit/sim?hood={hood}&guid={guid}")[1]["videos"]   # noqa: E731
        self.assertEqual(on("0000a001"), [])   # (not made yet)
        self.req("POST", "/api/studio/edit/out", {"id": vid, "op": "start", "data": b(b"head")})
        self.req("POST", "/api/studio/edit/out", {"id": vid, "op": "end", "name": "Hugs"})
        self.assertEqual([(v["id"], v["name"], v["file"]) for v in on("0000a001")], [(vid, "The Baldwins' week", "Hugs.mp4")])
        self.assertEqual(len(on("0000a002")), 1)
        self.assertEqual((on("0000c001"), on("0000a001", "1~N002")), ([], []))   # (not in it; the same ID in another neighbourhood)
        for bad in ("/api/studio/edit/sim?hood=1~N001&guid=x", "/api/studio/edit/sim?hood=&guid=0000a001"):
            self.assertEqual(self.req("GET", bad)[0], 400)
        code, got = self.req("POST", "/api/studio/edit/offpage", {"id": vid, "hood": "1~N001", "guid": "0000a001"})
        self.assertEqual((code, got["was"]), (200, {"id": vid, "guid": "0000a001", "hood": "1~N001"}))
        self.assertEqual((on("0000a001"), len(on("0000a002"))), ([], 1))   # (off Arthur's page only; the video stays)
        self.assertEqual(len(self.req("GET", "/api/studio/edit/list")[1]["videos"]), 1)
        self.assertEqual(self.req("POST", "/api/studio/edit/onpage", {"was": got["was"]})[0], 200)
        self.assertEqual(len(on("0000a001")), 1)
        for body in ({"id": "../x", "hood": "1~N001", "guid": "0000a001"}, {"id": vid, "hood": "1~N001", "guid": "zz"}, {"id": vid, "hood": "", "guid": "0000a001"}):
            self.assertEqual(self.req("POST", "/api/studio/edit/offpage", body)[0], 400, body)
        self.assertEqual(self.req("POST", "/api/studio/edit/onpage", {"was": {"id": "../x"}})[0], 400)


@unittest.skipUnless(studio, "the studio folder isn't here")
class SceneUxRoutes(TempCase):
    """(8.35, review D7, D22) Undo for a removed music video, and the scene save messages the page acts on."""

    def setUp(self):
        super().setUp()
        self._was = server.STUDIO
        server.STUDIO = studio
        import discovery
        p = mock.patch.object(discovery, "game_installs", lambda *a, **k: [])
        p.start()
        self.addCleanup(p.stop)
        self.port = self.start_server().server_address[1]

    def tearDown(self):
        server.STUDIO = self._was
        super().tearDown()

    def req(self, path, body):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        c.request("POST", path, body=json.dumps(body), headers={"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"})
        r = c.getresponse()
        got = r.read()
        c.close()
        return r.status, json.loads(got)

    def test_a_removed_music_video_comes_back_with_undo(self):
        song = base64.b64encode(bytes(4) + b"ftypisom" + bytes(100)).decode()
        vid = self.req("/api/studio/video/part", {"index": 0, "data": song, "last": True})[1]["id"]
        mid = self.req("/api/studio/mv/save", {"project": {"name": "Vroom Vroom"}, "video": vid})[1]["id"]
        here = os.path.join(self.data, "studio", "musicvideos", mid)
        self.assertEqual(self.req("/api/studio/mv/delete", {"id": mid})[0], 200)
        self.assertFalse(os.path.exists(here))
        self.assertEqual(self.req("/api/studio/mv/restore", {"id": mid}), (200, {"ok": True}))
        self.assertTrue(os.path.isfile(os.path.join(here, "project.json")) or os.listdir(here), "moved back whole")
        self.assertFalse(os.path.exists(os.path.join(self.data, "studio", "removed", "musicvideos", mid)))
        # (put back once only; nothing outside the removed folder, and never over one that's there)
        for body in ({"id": mid}, {"id": "../../x"}, {"id": "0123456789abcdef"}, {"id": 5}):
            with self.subTest(body=body):
                self.assertEqual(self.req("/api/studio/mv/restore", body)[0], 400)

    def test_scene_save_refusals_the_page_acts_on(self):
        sc = studio.Scenes(self.data)
        got = sc.save(a_scene())
        os.remove(sc._path(got["id"]))
        with self.assertRaisesRegex(studio.Bad, "isn't there any more"):   # (the page then saves it as a new one)
            sc.save(a_scene(), got["id"])
        page = pagefiles.page_text(os.path.join(server.HERE, "studio", "web"), "scene.js")
        self.assertIn("""if (/isn't there any more/.test(m)) { S.id = "";""", page)
        self.assertIn("its saved copy was deleted. Press Save scene to keep it as a new one.", page)
        with mock.patch.object(studio, "MAX_SCENES", 1):
            sc.save(a_scene())   # (the one allowed)
            with self.assertRaises(studio.Bad) as e:
                sc.save(a_scene())
        self.assertEqual(str(e.exception), "there are already 1 saved scenes. Delete some in Open a scene, then try again")
        self.assertIn('toast(couldnt("save the scene", m), true)', page)   # (no second Try again)


@unittest.skipUnless(studio, "the studio folder isn't here")
class SceneUxPage(unittest.TestCase):
    """(8.35, review D) Scene's and the shell's smaller fixes, in their source (Scene's page code has no runner of its own)."""

    @classmethod
    def setUpClass(cls):
        web = os.path.join(server.HERE, "studio", "web")
        cls.scene = pagefiles.page_text(web, "scene.js")
        with open(os.path.join(web, "shell.js"), encoding="utf-8") as f:
            cls.shell = f.read()
        with open(os.path.join(web, "musicvideo.js"), encoding="utf-8") as f:
            cls.mv = f.read()

    def test_browser_downloads_have_one_wording(self):
        """D28, E5: "Downloads" in the tracker is the game's folder; files the browser saves say where they go."""
        for text in (self.scene, self.shell):
            self.assertNotIn("Saved to your Downloads folder", text)
            self.assertNotIn("as a video in your Downloads folder", text)
        self.assertNotIn("It goes to your Downloads folder", self.shell)
        self.assertNotIn("<b>Save to your Downloads folder</b>", self.shell)
        self.assertIn("`Saving ${part || `“${name}”`} to Windows' Downloads folder.`", self.scene)
        self.assertIn('{action: {label: "Stop", run: () => { stopped = true; note = null; }}}', self.shell)   # (opening a shared file)
        self.assertIn("if (f.size > 2e6 && note)", self.shell)

    def test_nothing_is_lost_or_put_in_the_game_unasked(self):
        """D2, D5, D6, D7/E22, D8/E10, D9."""
        self.assertIn('box.querySelector("[data-sc-dlg-close]").onclick = closeAsked;', self.scene)
        self.assertIn("if (dlg) return closeAsked();", self.scene)
        self.assertIn("Close without saving?\"}</b> ${ph.id ? \"Your latest changes aren't saved.\" : \"This Sim isn't saved yet.\"}", self.scene)
        self.assertIn("Stopped finding the people in ${MV.bgJob.name", self.scene)
        self.assertIn("The story page's ${STORY.shots.length} shots weren't saved.", self.scene)
        self.assertIn("Shots are kept until Scene closes.", self.scene)
        self.assertIn("toast(`Removed shot ${i + 1}.`, false, 8000, {action: {label: \"Undo\"", self.scene)
        for text in (self.scene, self.mv):
            self.assertNotIn('ok: "Remove it"', text, "(8.37, item 51) it can be undone, so it doesn't ask first")
        self.assertIn('api("/api/studio/mv/restore", {id})', self.scene)   # (E32: the one list of music videos)
        self.assertNotIn("/api/studio/mv/delete", self.mv, "a second start screen for music videos (E32)")
        self.assertIn('ok: "Put it in the game"', self.scene)
        self.assertIn("const stopped = () => st.stop || !body.isConnected;", self.scene)
        self.assertIn("Stopped: nothing was put in the game.", self.scene)
        self.assertIn("Stop recording (${Math.round(", self.scene)
        self.assertIn("Closing this box throws the recording away.", self.scene)
        self.assertIn('"#toast, #studioMaker, #studioLots, #studioVideos, #ask"', self.scene, "the tracker's ask box works over Scene")

    def test_recording_the_timeline_says_so(self):
        """D4."""
        self.assertIn('S.playing?.rec || S.playing?.record ? "Recording…"', self.scene)
        self.assertIn("Recording the timeline: ${S.time.toFixed(1)} of", self.scene)
        self.assertIn("savingNote(a.download, `the first ${me.at.toFixed(1)} s`)", self.scene)
        self.assertNotIn(" animation.${rt.ext}", self.scene)

    def test_found_clothes_keep_a_chosen_bottom(self):
        """(803) Find the closest, Find online's try and Check for closer matches dropped it, even for a top."""
        self.assertEqual(self.scene.count("delete sp.bottom; delete sp.bname; }"), 2, "only where clothes are put on (wearFound), and by hand")
        for part in ("wearFound(ph.spec, k, nm, part, low)", "wearFound(ph.spec, x.key, x.name, x.part)", "wearFound(s, top[0], top[1], top[4], top[5])", "if (part !== 4 || (low && "):
            self.assertIn(part, self.scene)
        items = [["a:1", "aftop_blue", "", 4, 7], ["a:2", "afbody_red", "", 8, 7]]
        with mock.patch.object(studio, "studio_outfits", return_value=["a:1", "a:2"]), mock.patch.object(studio, "wardrobe", return_value=items), \
                mock.patch.object(studio, "outfit_look", return_value=None):
            got = studio.outfit_looks(types.SimpleNamespace(install=mock.Mock(idx={"outfits": {}}), model=mock.Mock()), 3, "f")["items"]
        self.assertEqual([(x[0], x[4]) for x in got], [("a:1", 4), ("a:2", 8)], "which are tops is sent")
        with mock.patch.object(studio, "studio_bottoms", return_value=["a:3"]), mock.patch.object(studio, "wardrobe", side_effect=lambda p, a, s, kind, d=None: [["a:3", "afbottom_jeans", "", 16, 7]] if kind == "bottom" else items), \
                mock.patch.object(studio, "outfit_look", return_value={"top": None, "low": [20, 30, 90], "cover": [-1, -1, 1, 1]}):
            got = studio.outfit_looks(types.SimpleNamespace(install=mock.Mock(idx={"outfits": {}}), model=mock.Mock()), 3, "f", bottoms=True)["items"]
        self.assertEqual([(x[0], x[4], x[3]["low"]) for x in got], [("a:3", 16, [20, 30, 90])], "(637) the bottoms, by the same reading")

    def test_the_feet_and_floor_fixes_are_apart(self):
        """(801) 8.64 had how it's copied and two fixes as one tick. (805) A new copy starts on Normal smoothing."""
        for part in ('const FIX_COPY = ["carry", "Keep feet on the floor"', '["floor", "Never through the floor"', '["feet", "Keep planted feet where they are"',
                     "smoothFix(a, m, o)", "const wantFeet = q => fixFor(picks[q][1]).carry", "let fixAll = fixStart()"):
            self.assertIn(part, self.scene)
        self.assertNotIn("floor: o.feet", self.scene)

    def test_copying_choices_are_remembered(self):
        """(D3, D4) the face tick is one setting for Scene and music videos, ticked at first; the feet and the camera are
        remembered too, in each apart. (D5) the photo box no longer says half a minute."""
        for page in (self.scene, self.mv):
            self.assertIn('store.get("scCopyFace", true)', page)
            self.assertIn('store.set("scCopyFace", ', page)
            self.assertNotIn('"scMvFace",', page, "the old setting held whichever was opened first")
        for key, first, page in (("scMvFeet", "true", self.scene), ("scMvCam", "false", self.scene), ("mvFeet", "true", self.mv), ("mvCam", "true", self.mv)):
            self.assertIn('store.get("%s", %s)' % (key, first), page)
            self.assertIn('store.set("%s", ' % key, page)
        self.assertIn("It's made from the photo in a few seconds.", self.scene)

    def test_focus_and_controls(self):
        """D10, D11, D12, D13, D15, D16, D17, D18, D25, D29, D30, D31, D33, D35."""
        for idp in ('id="scTool-${k}"', 'id="scLay-${k}"', 'id="scGrp-${k}"', 'id="scPts-${k}"', 'id="scPick-s${i}"', 'id="scList-${ref}"'):
            self.assertIn(idp, self.scene)
        self.assertIn("if (keep && !set.contains(document.activeElement)) set.querySelector(keep)?.focus", self.scene)
        self.assertNotIn("playMove(si, t.value)", self.scene)   # (each arrow step through the list played it)
        self.assertIn("scMovePlay: playChosen", self.scene)
        self.assertIn('id="scPhFace"', self.scene)
        self.assertNotIn('"Hidden" : "Hide"', self.scene)
        self.assertNotIn('aria-pressed="${locked}"', self.scene)
        self.assertIn('btn.textContent = "Stop"; }', self.scene)
        self.assertNotIn('data-snd-tab="game" role="tab"', self.scene)
        self.assertNotIn('data-ward-kind="hair" role="tab"', self.scene)
        self.assertIn('storyDialog(`[data-sc-drop="${Math.min(i, STORY.shots.length - 1)}"]`)', self.scene)
        self.assertIn("toast(`Removed ${andList(names)}.${locked.length ? ` ${andList(locked)}", self.scene)   # (8.37: and which locked ones stayed)
        self.assertIn('}, w, "Putting it on…");', self.scene)
        self.assertGreaterEqual(self.scene.count("if (saveBusy(box)) return;"), 3, "Save scene, Save as new and Save pose")
        self.assertNotIn('setTimeout(() => document.querySelector("#scPhGameGo")', self.scene)
        self.assertIn('ok: "Clear for good", danger: true', self.scene, "(8.37, item 51) Clear can't be undone, so it asks")
        self.assertIn('id="scMtsCancel" title="Stops getting it ready; nothing goes in"', self.scene)

    def test_messages(self):
        """D19, D20, D21, D23, D24, D26, D27, D34."""
        for old in ('toast("Give the scene a name.", true)', 'toast("Give the pose a name.", true)',
                    'toast("Paste a link to a video file first.", true)', 'toast("The camera can have up to 5 points.", true)',
                    "File menu's Recolour", "Photo still works", "from Photo first", "Photo and videos show them",
                    "Couldn't follow it:", "confirm(`⚠", "Add… in In the scene."):
            self.assertNotIn(old, self.scene)
        for new in ("Save picture still works.",
                    "Add a shot first with Save picture or video, Add to a story page.", 'couldnt("follow the download", er)',
                    'couldnt("compare the pictures", er)', ">Install anyway</button>",
                    "Add… at the top.", "the 3D view isn't ready yet. Try again in a moment.", " The newest 200."):
            self.assertIn(new, self.scene)


if __name__ == "__main__":
    unittest.main()
