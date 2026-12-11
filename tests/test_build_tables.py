"""The career and want tables read from the game (build_tables.py), on made-up game files (audit C2: the readers
themselves had no test). Nothing here reads a real game folder."""
import json
import os
import struct
from unittest import mock

from helpers import TempCase, package

import build_tables as B

JOB_GROUP = 0x7F001234


def objd(name, guid):
    d = bytearray(0x80)
    d[:len(name)] = name.encode()
    struct.pack_into("<I", d, 0x5C, guid)
    return bytes(d)


def bcon(label, values):
    return label.encode().ljust(64, b"\0") + b"\0\0" + struct.pack("<11h", *values)


def strings(*texts):
    """A STR# / CTSS text list in US English (language 1)."""
    d = bytearray(64) + struct.pack("<HH", 0xFFFD, len(texts))
    for t in texts:
        d += b"\x01" + t.encode() + b"\x00\x00"
    return bytes(d)


def want(name, folder):
    return f'<?xml version="1.0"?><cGZPropertySetString><AnyString key="nodeText" type="0x0b8bea18">{name}</AnyString>' \
           f'<AnyString key="folder" type="0x0b8bea18">{folder}</AnyString></cGZPropertySetString>'.encode()


class Tables(TempCase):
    def game_files(self):
        root = os.path.join(self.tmp, "Game")
        titles = ["Unemployed"] + [x for lvl in range(1, 11) for x in (f"Level {lvl} title", f"Level {lvl} text")]
        package(os.path.join(root, "Base", "TSData", "Res", "Objects", "objects.package"), [
            (B.T_OBJD, JOB_GROUP, 1, objd("JobData - Science", 0xAABBCCDD), False),
            (B.T_OBJD, 1, 2, objd("Major - Biology", 0x11112222), False),
            (B.T_OBJD, 1, 3, objd("Memory - First Kiss", 0x33334444), False),
            (B.T_OBJD, 1, 4, objd("Chair - Plain", 0x55556666), False),
            (B.T_BCON, JOB_GROUP, 5, bcon("Skill Req - Logic", [0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9]), False),
            (B.T_BCON, JOB_GROUP, 6, bcon("Tuning - Work Day Flags", [0, 0x1F, 0x1F, 0x1F, 0x0F, 0x0F, 0x0F, 0x07, 0x07, 0x07, 0x03]), False),
            (B.T_CTSS, JOB_GROUP, 7, strings("Science"), False),
            (B.T_STR, JOB_GROUP, 0x93, strings(*titles), False)])
        package(os.path.join(root, "Base", "TSData", "Res", "Wants", "Wants.package"), [
            (B.T_XWNT, 1, 0xABCD0001, want("Become Mad Scientist", "Lifetime"), False),
            (B.T_XWNT, 1, 0xABCD0002, b"<no name here/>", False)])
        package(os.path.join(root, "Base", "TSData", "Res", "Locale", "objects.package"), [   # translations: skipped
            (B.T_OBJD, JOB_GROUP, 1, objd("JobData - Ignored", 0x99999999), False)])
        return root

    def test_careers_their_titles_requirements_and_work_days(self):
        careers, majors, tokens = {}, {}, {}
        path = os.path.join(self.game_files(), "Base", "TSData", "Res", "Objects", "objects.package")
        self.assertEqual(B.scan_careers(path, careers, majors, tokens), 1)
        c = careers["aabbccdd"]
        self.assertEqual((c["name"], c["object"], c["titles"][0], len(c["titles"])), ("Science", "JobData - Science", "Level 1 title", 10))
        self.assertEqual(c["req"]["logic"], [0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9])
        self.assertEqual(c["job"]["days"], [0, 5, 5, 5, 4, 4, 4, 3, 3, 3, 2], "a bit for each working weekday")
        self.assertEqual(majors, {"11112222": "Biology"})
        self.assertEqual(tokens, {"33334444": "Memory - First Kiss"})

    def test_pet_careers_four_levels_short_tables_and_their_texts(self):
        """The game's pet careers list their 4 levels twice (dogs, then cats) and keep 9 or 10 values a table, with the
        count in byte 64 (research note G5). They're read as 4 levels, padded to 11, with each level's text."""
        def short(label, values):
            return label.encode().ljust(64, b"\0") + bytes([len(values), 0]) + struct.pack("<%dh" % len(values), *values)
        lv = [("Extra", "Taught to Sit next."), ("Understudy", "Speak next."), ("Stunt Double", "Roll Over next."), ("Star", "Top.")]
        texts = ["Unemployed"] + [x for _ in range(2) for t in lv for x in t]
        path = os.path.join(self.tmp, "objects.package")
        package(path, [(B.T_OBJD, JOB_GROUP, 1, objd("JobData - Pet - ShowBiz", 0xD175CC2D), False),
                       (B.T_BCON, JOB_GROUP, 2, short("Tuning - Daily Wages", [0, 125, 220, 388, 737, 0, 0, 0, 0, 0]), False),
                       (B.T_BCON, JOB_GROUP, 3, short("Tuning - Hours per Day", [0, 7, 6, 5, 4, 7, 7, 7, 7]), False),
                       (B.T_STR, JOB_GROUP, 0x93, strings(*texts), False)])
        careers = {}
        self.assertEqual(B.scan_careers(path, careers), 1)
        c = careers["d175cc2d"]
        self.assertEqual(c["titles"], ["Extra", "Understudy", "Stunt Double", "Star"], "4 levels, not 8")
        self.assertEqual(c["texts"][0], "Taught to Sit next.")
        self.assertEqual(c["job"]["pay"], [0, 125, 220, 388, 737, 0, 0, 0, 0, 0, 0])
        self.assertEqual(c["job"]["hours"], [0, 7, 6, 5, 4, 7, 7, 7, 7, 0, 0])

    def test_wants_by_their_number(self):
        wants = {}
        self.assertEqual(B.scan_wants(os.path.join(self.game_files(), "Base", "TSData", "Res", "Wants", "Wants.package"), wants), 1)
        self.assertEqual(wants, {"abcd0001": {"name": "Become Mad Scientist", "folder": "Lifetime"}})

    def test_build_writes_both_tables_and_skips_translations(self):
        root, said = self.game_files(), []
        with mock.patch.object(B, "HERE", self.tmp):
            self.assertTrue(B.build([root], say=said.append))
        with open(os.path.join(self.tmp, "careers.json"), encoding="utf-8") as f:
            careers = json.load(f)
        with open(os.path.join(self.tmp, "wants.json"), encoding="utf-8") as f:
            wants = json.load(f)
        self.assertEqual(sorted(k for k in careers if not k.startswith("_")), ["aabbccdd"], "the Locale copy is skipped")
        self.assertEqual((careers["_version"], careers["_majors"], "_skipped" in careers), (B.TABLES_VERSION, {"11112222": "Biology"}, False))
        self.assertEqual(list(wants), ["abcd0001"])

    def test_build_tells_how_far_it_has_got(self):
        """About 20 s on a first start with every pack, so the start screen shows a real percentage (Part 6, item 9)."""
        root, got = self.game_files(), []
        with mock.patch.object(B, "HERE", self.tmp):
            self.assertTrue(B.build([root], say=lambda m: None, progress=got.append))
        self.assertEqual(len(got), 2, "once after each file read")
        self.assertEqual(got, sorted(got))
        self.assertEqual(got[-1], 1.0)

    def test_nothing_found_writes_nothing(self):
        empty = os.path.join(self.tmp, "Empty")
        os.makedirs(empty)
        with mock.patch.object(B, "HERE", self.tmp):
            self.assertFalse(B.build([empty], say=lambda m: None))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "careers.json")))
