"""8.45: the video editor's speed, volume by time and two pictures at once, as the tracker keeps them (studio/videoedit.py)."""
import os
import unittest

import helpers

from studio import videoedit as ve

M, M2 = "0123456789abcdef.mp4", "fedcba9876543210.mp4"


def clip(**more):
    return {"id": "c0000001", "kind": "vid", "m": M, "name": "One", "len": 20, "in": 2, "out": 6, "sound": True, **more}


def project(*clips, **more):
    return {**ve.blank("Check"), "clips": list(clips), **more}


PAIR = {"id": "c0000002", "kind": "vid", "m": M2, "name": "Two", "len": 9, "in": 0, "out": 3, "sound": True, "vol": 0.5, "place": "br"}


class Kept(unittest.TestCase):
    def test_kept_as_sent(self):
        got = ve.check_project(project(clip(speed=0.5, vary=[[2, 1], [4.5, 0.25]], pair=dict(PAIR, speed=2))))["clips"][0]
        self.assertEqual((got["speed"], got["vary"], got["pair"]), (0.5, [[2.0, 1.0], [4.5, 0.25]], dict(PAIR, speed=2.0, len=9.0, **{"in": 0.0, "out": 3.0})))
        self.assertEqual(ve.clip_seconds(got), 8)
        plain = ve.check_project(project(clip(speed=1)))["clips"][0]
        self.assertFalse({"speed", "vary", "pair"} & set(plain), "a plain clip is kept as before")

    def test_the_ten_minutes_are_the_videos(self):
        long = [clip(id="c00000%02d" % i, speed=0.25, len=3600, **{"in": 0, "out": 50}) for i in range(3)]
        self.assertEqual(len(ve.check_project(project(*long))["clips"]), 3)
        with self.assertRaisesRegex(ve.EditError, "longer than 10 minutes"):
            ve.check_project(project(*long, clip(id="c0000009")))

    def test_refused(self):
        sound = {"id": "50000001", "row": "music", "src": "own:0123456789abcdef", "name": "", "at": 0, "in": 0, "dur": 5, "len": 5}
        for bad in (clip(speed=5), clip(speed="fast"), clip(speed=4, **{"in": 0, "out": 0.2}), clip(vary=[[1, 1]]), clip(vary=[[3, 1], [2, 1]]), clip(vary=[[1, 2], [2, 1]]),
                    clip(vary=[[i, 1] for i in range(13)]), clip(pair=dict(PAIR, place="middle")), clip(pair=dict(PAIR, kind="card")), clip(pair=dict(PAIR, id="c0000001")),
                    clip(pair=dict(PAIR, m="../x.mp4")), clip(pair=dict(PAIR, pair=PAIR)), clip(kind="pic", m="0123456789abcdef.jpg", speed=2)):
            with self.subTest(bad=bad), self.assertRaises(ve.EditError):
                ve.check_project(project(bad))
        self.assertEqual(ve.check_project(project(clip(), sounds=[dict(sound, vary=[[0, 0.1], [5, 1]])]))["sounds"][0]["vary"], [[0.0, 0.1], [5.0, 1.0]])


class Files(helpers.TempCase):
    def test_the_second_pictures_file_is_the_videos_too(self):
        from studio import share, sharing, studio_server
        eds = ve.Edits(os.path.join(self.data, "studio"))
        vid = eds.save(None, project(clip(kind="scene", pair=dict(PAIR, kind="vid"))))["id"]
        media = os.path.join(eds._dir(vid), "media")
        for n in (M, M2, "0000000000000000.mp4"):
            with open(os.path.join(media, n), "wb") as f:
                f.write(b"x")
            os.utime(os.path.join(media, n), (1, 1))
        eds._prune(eds._dir(vid), eds._read(eds._dir(vid)), 1)
        self.assertEqual(sorted(os.listdir(media)), [M, M2], "kept while the plan names it")
        self.assertTrue(share and studio_server)
        plan = type("Plan", (), {"entries": {}, "offers": [], "left_out": [], "lines": [], "counts": {}, "private": {},
                                 "add": lambda s, k, v: s.entries.__setitem__(k, v), "offer": lambda s, k, t, files, drop: s.offers.append((k, files, drop))})()
        sharing._add_video(plan, type("SC", (), {"root": eds.studio})(), vid)
        base = "edits/%s/" % vid
        self.assertNotIn(base + "media/" + M2, plan.entries, "a video file from the PC goes only if it's ticked")
        kind, files, drop = plan.offers[0]
        self.assertEqual((kind, list(files)), ("vid", [base + "media/" + M2]))
        drop(plan.entries)
        import json
        self.assertNotIn("pair", json.loads(plan.entries[base + "project.json"])["clips"][0], "and its place in the plan goes with it")


if __name__ == "__main__":
    unittest.main()
