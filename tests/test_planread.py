"""The room labels on a floor plan picture (studio/planread.py, research r26 and r28). Windows' text reading is stood
in for: these tests never start PowerShell."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

import helpers  # noqa: F401  (puts the repo on the path)
from studio import planread

PNG = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + (800).to_bytes(4, "big") + (600).to_bytes(4, "big") + bytes(25)   # (an 800 x 600 header)
LINES = {"2": [[100, 80, 180, 96, "KITCHEN"], [96, 100, 200, 116, "4.20m x 3.10m"],
               [400, 80, 470, 96, "Bedroom 1"], [396, 100, 520, 116, "3.45m x 2.90m (11'4\" x 9'6\")"],
               [40, 600, 400, 616, "Approx. Gross Internal Area 74.3 sq m / 800 sq ft"]],
         "3": [[100, 80, 180, 96, "KITCHEN"], [96, 100, 200, 116, "4.20m x 3.10m"],
               [700, 300, 760, 316, "BATH"], [700, 320, 780, 336, "7'0\"X4'O\""]]}


class Fake:
    def __init__(self, out="", code=0, boom=None):
        self.out, self.code, self.boom, self.calls = out, code, boom, []

    def __call__(self, args, **k):
        self.calls.append((args, k))
        if self.boom:
            raise self.boom
        self.seen = os.path.exists(k["env"]["S2T_PLAN_PICTURE"])
        return subprocess.CompletedProcess(args, self.code, self.out, "")


class PlanRead(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_labels_with_their_boxes(self):
        got = planread.labels({k: [tuple(r) for r in v] for k, v in LINES.items()})
        self.assertEqual([(r["name"], r["width"], r["depth"]) for r in got["rooms"]],
                         [("KITCHEN", 4.2, 3.1), ("Bedroom 1", 3.45, 2.9), ("BATH", 2.13, 1.22)], "the kitchen once, the bath's O read as 0")
        self.assertEqual(got["rooms"][0]["box"], [96, 80, 200, 116])
        self.assertEqual(got["area"], 74.3)
        feet = planread.labels({"2": [(0, 0, 10, 10, "Total area approx. 1,076 sq ft")]})
        self.assertEqual((feet["rooms"], feet["area"]), ([], 100.0))
        self.assertIsNone(planread.labels({"2": [(0, 0, 10, 10, "Scale 1 m2")]})["area"], "too small to be a house")

    def test_feet_and_inches_slips(self):
        """(r28's real listing plan, as Windows read it) the feet mark lost, a space for it, and no "x" between the sides,
        put right; "1010\"" left alone (10'0\" or 10'10\"); one label read differently in two passes kept once."""
        self.assertEqual(planread.slips('140" 12\'8"'), "14'0\"X12'8\"")
        self.assertEqual(planread.slips('148"X3\'0"'), "14'8\"X3'0\"")
        self.assertEqual(planread.slips('7\'0"X5 0"'), "7'0\"X5'0\"")
        for same in ('12\'8"', '140" 1010"'[5:], "4.2m x 3.1m", '1999"'):
            self.assertEqual(planread.slips(same), same)
        got = planread.labels({"2": [(548, 1246, 710, 1270, "LYING OO"), (548, 1275, 710, 1302, '140" 12\'8"'),
                                     (1119, 826, 1257, 850, "KIT?HEN"), (1119, 855, 1257, 880, '140" 1010"'),
                                     (1158, 480, 1281, 505, "UTILITY"), (1158, 510, 1281, 534, '148"X3\'0"')],
                               "3": [(571, 1246, 709, 1270, "OO"), (571, 1275, 709, 1302, '140" 12\'8"'),
                                     (1119, 826, 1257, 850, "KITCHEN"), (1119, 855, 1257, 879, '140" 10\'0"')]})
        self.assertEqual([(r["name"], r["width"], r["depth"]) for r in got["rooms"]],
                         [("UTILITY", 4.47, 0.91), ("LYING OO", 4.27, 3.86), ("KITCHEN", 4.27, 3.05)])

    def test_read_through_windows_and_tidied_away(self):
        run = Fake(json.dumps(LINES))
        got = planread.read_picture(PNG, os.path.join(self.tmp, "read"), run)
        self.assertEqual(len(got["rooms"]), 3)
        args, k = run.calls[0]
        self.assertTrue(os.path.isabs(args[0]) and os.path.isfile(args[0]), args[0])
        self.assertEqual(args[1:4], ["-NoProfile", "-NonInteractive", "-Command"])
        self.assertEqual(k["env"]["S2T_PLAN_PASSES"], "2,3")
        self.assertTrue(run.seen, "the picture was there while it was read")
        self.assertEqual(os.listdir(os.path.join(self.tmp, "read")), [], "and deleted after")
        one = Fake(json.dumps({"2": [10, 10, 50, 20, "Hall 2.00m x 1.50m"]}))   # (one line comes back flattened)
        self.assertEqual(planread.read_picture(PNG, self.tmp, one)["rooms"][0]["name"], "Hall")

    def test_no_text_reading_here(self):
        self.assertEqual(planread.read_picture(PNG, self.tmp, Fake('{"none": true}')), {"rooms": [], "area": None, "text": "", "none": True})

    def test_a_picture_that_says_it_is_huge(self):
        """Readiness review: only the file size was checked, so a small file saying it's 50,000 pixels square went to
        Windows' decoder, which could take many GB of memory for it."""
        import struct
        def png(w, h):
            return b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + struct.pack(">II", w, h) + bytes(25)
        jpeg = lambda w, h: b"\xff\xd8\xff\xe0\0\x10" + bytes(14) + b"\xff\xc0\0\x11\x08" + struct.pack(">HH", h, w) + bytes(20)
        gif = lambda w, h: b"GIF89a" + struct.pack("<HH", w, h) + bytes(10)
        bmp = lambda w, h: b"BM" + bytes(16) + struct.pack("<ii", w, -h) + bytes(10)
        for make in (png, jpeg, gif, bmp):
            self.assertEqual(planread.picture_size(make(4000, 3000)), (4000, 3000), make)
            with self.assertRaisesRegex(planread.Unread, "too big"):
                planread.read_picture(make(50_000, 50_000), self.tmp, Fake("{}"))
        self.assertEqual(planread.read_picture(jpeg(4000, 3000), self.tmp, Fake('{"none": true}'))["none"], True)

    def test_refused(self):
        for data, why in ((b"", "too big"), (b"GIF8" + bytes(10), "isn't a picture"), (b"%PDF-1.7", "isn't a picture")):
            with self.assertRaisesRegex(planread.Unread, why):
                planread.read_picture(data, self.tmp, Fake("{}"))
        for run, why in ((Fake("", 1), "couldn't open"), (Fake("not json"), "can't read"),
                         (Fake(boom=subprocess.TimeoutExpired("powershell", 90)), "didn't answer"), (Fake(boom=OSError()), "didn't answer")):
            with self.assertRaisesRegex(planread.Unread, why):
                planread.read_picture(PNG, self.tmp, run)
        self.assertEqual(os.listdir(self.tmp), [], "nothing left behind")


if __name__ == "__main__":
    unittest.main()
