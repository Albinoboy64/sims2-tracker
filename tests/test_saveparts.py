"""v6.71 save reading: wants and fears for every Sim, pregnancies, base-game careers, and backup folders kept
apart as copies. Hand-made records only."""
import os
import struct
import unittest

from helpers import TempCase

import db
import sims2data

MEET, MARRY, FIRST_WOOHOOS = 0x0D9ACDBC, 0x0D9ACDD3, 0x0D9ACDE4   # from wants.json


def entry(inst, guid, points=500, kind=0):
    """A version 10 entry as the game writes it: marker, GUID, kind of value, the value, points, influence, flag."""
    return (sims2data.want_marker(inst) + struct.pack("<IB", guid, kind) + b"\x00" * sims2data.WANT_VALUE_LEN[kind]
            + struct.pack("<ii", points, 0) + b"\x06")


def swaf(inst, wants, fears, ltw=True):
    """A wants/fears record: version, how many lifetime wants, the lifetime want, then each list as (slots, count) +
    entries. wants and fears are GUIDs, or (GUID, points)."""
    out = struct.pack("<II", 6, 1 if ltw else 0) + (entry(inst, FIRST_WOOHOOS, 25000) if ltw else b"")
    for lst, slots in ((wants, 4), (fears, 3)):
        out += struct.pack("<II", slots, len(lst))
        out += b"".join(entry(inst, *(g if isinstance(g, tuple) else (g,))) for g in lst)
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

    def test_the_points_each_one_pays(self):
        rec = swaf(0x21, [(MEET, 500), (MARRY, 8000)], [(MEET, -750)])
        ltw, wants, fears = sims2data._want_lists(rec, 0x21)
        self.assertEqual(ltw, (FIRST_WOOHOOS, None, 25000))
        self.assertEqual(sims2data._named(wants), (["Meet", "Marry"], [500, 8000]))
        self.assertEqual(sims2data._named(fears), (["Meet"], [-750]))

    def test_a_sim_with_no_lifetime_want_still_has_wants(self):
        """Children (and adults never given one) have no lifetime want: before Part 6 their wants weren't read."""
        rec = swaf(0x30, [MEET, MARRY], [MEET], ltw=False)
        self.assertEqual(sims2data._wants_fears(rec, 0x30), (["Meet", "Marry"], ["Meet"]))
        self.assertIsNone(sims2data._want_lists(rec, 0x30)[0])

    def test_no_wants_but_fears_stay_fears(self):
        """The old reader took the first list it found for the wants, so fears showed as wants."""
        rec = swaf(0x21, [], [MEET, MARRY])
        self.assertEqual(sims2data._wants_fears(rec, 0x21), ([], ["Meet", "Marry"]))

    def test_every_kind_of_value_is_sized(self):
        for kind in sims2data.WANT_VALUE_LEN:
            rec = swaf(0x21, [(MEET, 1000)], [])
            plain = entry(0x21, FIRST_WOOHOOS, 25000)
            rec = rec[:8] + entry(0x21, FIRST_WOOHOOS, 25000, kind) + rec[8 + len(plain):]
            self.assertEqual(sims2data._want_lists(rec, 0x21)[1], [(MEET, None, 1000)], kind)

    def test_a_record_that_does_not_add_up_gives_nothing(self):
        rec = swaf(0x21, [MEET, MARRY], [MEET])
        self.assertEqual(sims2data._wants_fears(rec[:-10], 0x21), ([], []), "cut short")
        head = entry(0x21, MEET)[:10]
        unknown = rec.replace(head + b"\x00", head + b"\x09", 1)
        self.assertEqual(sims2data._wants_fears(unknown, 0x21), ([], []), "a kind of value the tracker doesn't know")


class LifetimeHappiness(unittest.TestCase):
    def test_the_games_limits(self):
        self.assertEqual(sims2data.lifetime_happiness(10540), 10540)
        self.assertEqual(sims2data.lifetime_happiness(-5), 0)
        self.assertEqual(sims2data.lifetime_happiness(-12000), 30000, "below -10,000 the game reads it as full")
        self.assertEqual(sims2data.lifetime_happiness(31000), 30000)

    def test_the_next_benefit_point(self):
        self.assertEqual(sims2data.next_benefit(10540, 5), (12000, 6))     # Benjamin Baldwin
        self.assertEqual(sims2data.next_benefit(0, 0), (2000, 2))           # the first step gives two
        self.assertEqual(sims2data.next_benefit(22000, 9), (24000, 11))
        self.assertEqual(sims2data.next_benefit(7500, 6), (15000, 7), "points once reached are kept")
        self.assertIsNone(sims2data.next_benefit(30000, 16))

    def test_read_from_a_sims_record(self):
        d = bytearray(0x200)
        struct.pack_into("<I", d, 4, 0x36)
        struct.pack_into("<H", d, sims2data.O_AGE, 0x13)          # adult
        struct.pack_into("<hhh", d, sims2data.O_LIFETIME_HAPPINESS, 10540, 5, 0)
        got = sims2data._extra_fields(bytes(d), 0x36, 0, None)
        self.assertEqual((got["happiness"], got["benefit_points"], got["benefit_next"]), (10540, 5, [12000, 6]))
        self.assertNotIn("benefits_spent", got)
        struct.pack_into("<h", d, sims2data.O_BENEFITS_SPENT, 2)
        self.assertEqual(sims2data._extra_fields(bytes(d), 0x36, 0, None)["benefits_spent"], 2)
        self.assertNotIn("happiness", sims2data._extra_fields(bytes(d), 0x32, 0, None), "before Free Time there's none")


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
        self.assertEqual(sims2data.career_guid_of(0x36, 0xE0A7C012, 0xE0A7C012), 0)   # (2365) but the Sim's own number isn't one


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
