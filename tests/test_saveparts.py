"""v6.71 save reading: wants and fears for every Sim, pregnancies, base-game careers, and backup folders kept
apart as copies. Hand-made records only."""
import os
import struct
import unittest

from helpers import TempCase

import db
import sims2data

MEET, MARRY, FIRST_WOOHOOS = 0x0D9ACDBC, 0x0D9ACDD3, 0x0D9ACDE4   # from wants.json


def entry(inst, guid):
    return sims2data.want_marker(inst) + struct.pack("<I", guid) + b"\x00" + struct.pack("<H", 0)


def swaf(inst, wants, fears):
    """A wants/fears record: version, padding, the lifetime want, then each list as (slots, count) + entries."""
    out = struct.pack("<II", 6, 0) + entry(inst, FIRST_WOOHOOS)
    for lst in (wants, fears):
        out += struct.pack("<I", len(lst))
        out += b"".join(entry(inst, g) for g in lst)
    return out


class Wants(unittest.TestCase):
    def test_each_sim_has_their_own_marker(self):
        a, b = swaf(0x21, [MEET, MARRY], [MEET]), swaf(0x1A7, [MARRY], [])
        self.assertEqual(sims2data._wants_fears(a, 0x21), (["Meet", "Marry"], ["Meet"]))
        self.assertEqual(sims2data._wants_fears(b, 0x1A7), (["Marry"], []))
        # read with another Sim's number, nothing matches (the old bug read only instance 0x18)
        self.assertEqual(sims2data._wants_fears(a, 0x18), ([], []))

    def test_too_many_wants_is_not_guessed(self):
        bad = swaf(0x21, [MEET] * 5, [])
        self.assertEqual(sims2data._wants_fears(bad, 0x21), ([], []))


class Pregnancy(unittest.TestCase):
    def test_reads_babies_and_father(self):
        insts = {0x1D: 0x92638A9E, 0x11A: 0x1234ABCD}
        self.assertEqual(sims2data.pregnancy([(0x6C7EEEF4, [5, 4, 120]), (sims2data.TOKEN_PREGNANCY, [9, 29, 75, 1])], insts),
                         ("a baby", "92638a9e"))
        self.assertEqual(sims2data.pregnancy([(sims2data.TOKEN_PREGNANCY, [9, 282, 30, 2])], insts), ("twins", "1234abcd"))
        self.assertEqual(sims2data.pregnancy([(sims2data.TOKEN_PREGNANCY, [9, 217, 2, 3, 57])], insts), ("3 babies", ""))
        self.assertIsNone(sims2data.pregnancy([(sims2data.TOKEN_PREGNANCY, [9, 29])], insts))      # too short: not guessed
        self.assertIsNone(sims2data.pregnancy([(sims2data.TOKEN_PREGNANCY, [9, 29, 7, 0])], insts))  # no babies
        self.assertIsNone(sims2data.pregnancy([], insts))

    def test_expecting_then_born_logged(self):
        sim = {"guid": "0000a001", "first": "Stella", "last": "Roth", "dead": False}
        before = {"sims": [dict(sim, expecting="")]}
        during = {"sims": [dict(sim, expecting="twins")]}
        after = {"sims": [dict(sim, expecting="")]}
        older = {"sims": [dict(sim)]}   # read by a tracker before v6.71: no field, so nothing is logged
        self.assertIn(("0000a001", "expecting", "", "twins"), db.diff_snapshots(before, during))
        self.assertIn(("0000a001", "expecting", "twins", ""), db.diff_snapshots(during, after))
        self.assertFalse([c for c in db.diff_snapshots(older, during) if c[1] == "expecting"])


class Careers(unittest.TestCase):
    def test_base_game_records_have_no_career_guid(self):
        # a v0x20 record's 0xBE is a running number: no "Unknown (...)" career
        science = int(next(k for k, v in sims2data.CAREERS.items() if v["name"] == "Science"), 16)
        self.assertEqual(sims2data.career_guid_of(0x20, 0xE0A7C012), 0)
        self.assertEqual(sims2data.career_guid_of(0x20, science), science)   # a real career is still a career
        self.assertEqual(sims2data.career_guid_of(0x36, 0xE0A7C012), 0xE0A7C012)   # newer records: as stored


class BackupFolders(TempCase):
    def test_backup_found_by_itself_is_a_hidden_copy(self):
        self.assertTrue(db.looks_like_copy(r"C:\Users\x\Documents\EA Games\TS2UC_backup_20261202_075847"))
        self.assertFalse(db.looks_like_copy(r"C:\Users\x\Documents\EA Games\The Sims 2 Ultimate Collection"))
        auto, _ = self.store.add_instance(os.path.join(self.tmp, "TS2UC_backup_20261202"), "auto")
        mine, _ = self.store.add_instance(os.path.join(self.tmp, "My Backup Game"), "manual")
        rows = {r["id"]: r for r in self.store.instances()}
        self.assertEqual((rows[auto]["hidden"], rows[auto]["label"]), (1, "TS2UC_backup_20261202 (a copy)"))
        self.assertEqual(rows[mine]["hidden"], 0, "a folder the owner adds themselves is shown")


if __name__ == "__main__":
    unittest.main()
