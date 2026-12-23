"""The neighbourhood Health check (health.check_neighborhood and check_with_baseline): each warning sign it looks
for, on made-up neighbourhood files (audit C2: this code had no test of its own). It only ever reads."""
import os
import struct
from unittest import mock

from helpers import TempCase, package

import health
import sims2data as S


def sdsc(guid, ver=0x36):
    d = bytearray(S.GUID_OFFSET[ver] + 8)
    struct.pack_into("<I", d, 4, ver)
    struct.pack_into("<I", d, S.GUID_OFFSET[ver], guid)
    return bytes(d)


def fami(members, ver=0x4E):
    d = bytearray(0x10 + 20 + 4 * len(members))
    d[:4] = b"IMAF"
    struct.pack_into("<I", d, 4, ver)
    struct.pack_into("<I", d, 0x10 + 16, len(members))
    for k, m in enumerate(members):
        struct.pack_into("<I", d, 0x10 + 20 + 4 * k, m)
    return bytes(d)


def ties(links):
    """The family-tree record: for each Sim (by record number) the Sims it's linked to."""
    d = bytearray(4) + struct.pack("<I", len(links))
    for me, others in links:
        d += struct.pack("<H", me) + bytes(4) + struct.pack("<I", len(others))   # the Sim, 4 other bytes, how many links
        for other in others:
            d += struct.pack("<IH", 0, other)
    return bytes(d)


class HealthCheck(TempCase):
    def hood(self, sims, fams=(), extra=(), chars=None):
        """A neighbourhood folder: Sim records numbered from 1, households numbered from 1, and character files
        (file name -> Sim ID, read through a stand-in instead of real character files)."""
        folder = os.path.join(self.tmp, "Saves", "N900")
        res = [(S.T_SDSC, 1, i + 1, d, False) for i, d in enumerate(sims)]
        res += [(S.T_FAMI, 1, i + 1, d, False) for i, d in enumerate(fams)]
        package(os.path.join(folder, "N900_Neighborhood.package"), res + list(extra))
        os.makedirs(os.path.join(folder, "Characters"), exist_ok=True)
        self.chars = {}
        for name, guid in (chars or {}).items():
            path = os.path.join(folder, "Characters", name)
            with open(path, "wb") as f:
                f.write(b"made up")
            self.chars[path] = guid
        return folder

    def check(self, folder):
        with mock.patch.object(S.CHARACTERS, "who", lambda path: (self.chars.get(path), ("First", "Last"))), \
                mock.patch.object(S, "_character_names", lambda hood_dir: {g: ("Sim", "%x" % g) for g in self.chars.values()}):
            return {f["title"]: f for f in health.check_neighborhood(folder)}

    def test_a_healthy_neighbourhood_has_nothing_to_say(self):
        folder = self.hood([sdsc(0x1111), sdsc(0x2222)], [fami([0x1111, 0x2222])],
                           extra=[(S.T_SREL, 1, (1 << 16) | 2, b"rel", False), (S.T_SWAF, 1, 1, b"wants", False),
                                  (S.T_FAMILY_TIES, 1, 1, ties([(1, [2]), (2, [1])]), False)],
                           chars={"User00001.package": 0x1111, "User00002.package": 0x2222})
        self.assertEqual(self.check(folder), {})

    def test_each_warning_sign_is_found(self):
        folder = self.hood(
            [sdsc(0x1111), sdsc(0x2222), sdsc(0x1111)],            # 0x1111 has two records
            [fami([0x1111, 0x2222, 0x3333]), fami([0x2222])],       # 0x3333 doesn't exist; 0x2222 is in two households
            extra=[(S.T_SREL, 1, (1 << 16) | 9, b"rel", False),     # a relationship with a Sim who's gone
                   (S.T_SWAF, 1, 9, b"wants", False),               # wants of a Sim who's gone
                   (S.T_FAMILY_TIES, 1, 1, ties([(1, [9])]), False)],   # a family link to a Sim who's gone
            chars={"User00001.package": 0x1111, "User00009.package": 0x1111,   # one Sim, two files
                   "User00004.package": 0x4444})                    # a file with no Sim; 0x2222 has no file
        got = self.check(folder)
        self.assertEqual(set(got), {"The same Sim appears more than once", "A Sim has two records",
                                    "A household lists a Sim who doesn't exist", "A household member has no character file",
                                    "A Sim belongs to two households", "Broken family-tree links",
                                    "Leftovers from Sims who are gone", "Spare character files"})
        self.assertEqual(got["Leftovers from Sims who are gone"]["count"], 2)
        self.assertEqual((got["Spare character files"]["level"], got["Broken family-tree links"]["count"]), ("info", 1))
        self.assertEqual((got["A household member has no character file"]["count"], got["A household member has no character file"]["names"]),
                         (1, ["a Sim (00002222)"]), "once, though two households list them")

    def test_a_family_tree_laid_out_differently_is_said_once(self):
        folder = self.hood([sdsc(0x1111)], extra=[(S.T_FAMILY_TIES, 1, 1, struct.pack("<II", 0, 5), False)],
                           chars={"User00001.package": 0x1111})
        self.assertIn("The family tree can't be read", self.check(folder))

    def test_no_file_or_a_damaged_one(self):
        empty = os.path.join(self.tmp, "Saves", "N901")
        os.makedirs(empty)
        self.assertEqual([f["title"] for f in health.check_neighborhood(empty)], ["No neighbourhood file"])
        with open(os.path.join(empty, "N901_Neighborhood.package"), "wb") as f:
            f.write(b"not a package at all")
        [f] = health.check_neighborhood(empty)
        self.assertEqual((f["title"], f["level"]), ("The neighbourhood file can't be opened", "warn"))

    def test_what_the_games_own_copy_already_has_is_marked_as_shipped(self):
        """check_with_baseline: EA's premades ship with leftovers; the same count or fewer isn't the player's doing."""
        folder = self.hood([sdsc(0x1111)], extra=[(S.T_SWAF, 1, 9, b"wants", False)], chars={"User00001.package": 0x1111})
        original = os.path.join(self.tmp, "Game", "N900")
        package(os.path.join(original, "N900_Neighborhood.package"),
                [(S.T_SDSC, 1, 1, sdsc(0x1111), False), (S.T_SWAF, 1, 9, b"wants", False), (S.T_SWAF, 1, 8, b"wants", False)])
        health._baseline_cache.clear()
        with mock.patch.object(health, "_template_index", lambda roots: {"id:N900": original}), \
                mock.patch.object(health, "_own_roots", lambda hood_dir: []), \
                mock.patch.object(S.CHARACTERS, "who", lambda path: (0x1111, ("A", "B"))), \
                mock.patch.object(S, "_character_names", lambda hood_dir: {}):
            [f] = health.check_with_baseline(folder)
            self.assertEqual((f["title"], f["level"], f.get("shipped")), ("Leftovers from Sims who are gone", "info", True))
            health._baseline_cache.clear()
            package(os.path.join(original, "N900_Neighborhood.package"), [(S.T_SDSC, 1, 1, sdsc(0x1111), False)])
            os.utime(os.path.join(original, "N900_Neighborhood.package"), (1, 1))   # a different file for the cache
            [f] = health.check_with_baseline(folder)
            self.assertFalse(f.get("shipped"), "the original has none, so it's this neighbourhood's own")
        health._baseline_cache.clear()

    def test_the_games_own_tutorial_is_compared_with_the_games(self):
        """(244) The Tutorial has no name inside, so the player's went by its folder's name, didn't match the game's
        nameless one, and its shipped leftovers were called faults."""
        made = {}
        for where in ("game", "mine"):
            made[where] = os.path.join(self.tmp, where, "Tutorial")
            package(os.path.join(made[where], "Tutorial_Neighborhood.package"), [(S.T_SDSC, 1, 1, sdsc(0x1000), False)])
        with mock.patch.object(health, "_template_index", lambda roots: {"id:TUTORIAL": made["game"]}), \
                mock.patch.object(health, "_own_roots", lambda hood_dir: []):
            self.assertEqual(health.template_for(made["mine"], "Tutorial"), made["game"])
            self.assertIsNone(health.template_for(made["mine"], "My own Tutorial"))

    def test_a_neighbourhood_only_named_after_a_premade_isnt_compared_with_it(self):
        """template_for: a premade found by name in another folder counts only if most Sims living in its households
        come from it (an Uber-Megahood called "Pleasantview" with every premade's families, or a remake, isn't the
        game's copy). Townies don't count: every expansion pack adds its own to each neighbourhood."""
        def home(members):
            d = bytearray(fami(members))
            d[0x0C] = 7   # it has a lot
            return bytes(d)
        original = os.path.join(self.tmp, "Game", "N001")
        package(os.path.join(original, "N001_Neighborhood.package"),
                [(S.T_SDSC, 1, i + 1, sdsc(0x1000 + i), False) for i in range(10)])
        idx = {"id:N001": original, "name:pleasantview": original}
        townies = [sdsc(0x9000 + i) for i in range(40)]
        health._same_cache.clear()
        with mock.patch.object(health, "_template_index", lambda roots: idx),                 mock.patch.object(health, "_own_roots", lambda hood_dir: []):
            # a real copy in another folder: its households are the premade's, plus a baby; lots of new townies
            copy = self.hood([sdsc(0x1000 + i) for i in range(10)] + [sdsc(0x5000)] + townies,
                             fams=[home([0x1000, 0x1001, 0x5000]), home([0x1002, 0x1003])])
            self.assertEqual(health.template_for(copy, "Pleasantview"), original)
            # a megahood: one household from it among five from elsewhere
            mega = self.hood([sdsc(0x1000 + i) for i in range(10)] + [sdsc(0x6000 + i) for i in range(10)],
                             fams=[home([0x1000, 0x1001])] + [home([0x6000 + 2 * k, 0x6001 + 2 * k]) for k in range(5)])
            self.assertIsNone(health.template_for(mega, "Pleasantview"))
            # no households at all, no name to go by, or a name no premade has
            empty = self.hood([sdsc(0x1000)])
            self.assertIsNone(health.template_for(empty, "Pleasantview"))
            self.assertIsNone(health.template_for(copy, None))
            self.assertIsNone(health.template_for(copy, "Perfectwood"))
        health._same_cache.clear()

    def test_the_last_saved_by_check_reads_only_changed_files(self):
        """Part 9: the Save check, asked after every save, read every neighbourhood file in full each time."""
        def vers(game):
            kv = lambda k, v: struct.pack("<II", 0x0B8BEA18, len(k)) + k + struct.pack("<I", len(v)) + v
            return struct.pack("<IHI", 0xCBE750E0, 2, 2) + kv(b"0", game.encode()) + kv(b"1", b"1.0")

        def put(code, game):
            folder = os.path.join(self.tmp, "Loc", "Neighborhoods", code)
            package(os.path.join(folder, f"{code}_Neighborhood.package"), [(S.T_VERS, 1, 1, vers(game), False)])
            os.makedirs(os.path.join(folder, "Characters"), exist_ok=True)
            return os.path.join(folder, f"{code}_Neighborhood.package")
        put("N001", "Game A")
        put("N002", "Game A")
        last = put("N003", "Game B")
        reads = []
        real = health.dbpf.Package

        def counted(path, *a, **k):
            reads.append(os.path.basename(path))
            return real(path, *a, **k)
        title = "Neighbourhoods last saved by different games"
        with mock.patch.object(health.dbpf, "Package", counted):
            self.assertIn(title, {f["title"] for f in health.check_location(os.path.join(self.tmp, "Loc"))})
            self.assertEqual(len(reads), 3)
            self.assertIn(title, {f["title"] for f in health.check_location(os.path.join(self.tmp, "Loc"))})
            self.assertEqual(len(reads), 3, "nothing read again")
            package(last, [(S.T_VERS, 1, 1, vers("Game A"), False)])
            os.utime(last, ns=(os.stat(last).st_atime_ns, os.stat(last).st_mtime_ns + 10**9))
            self.assertNotIn(title, {f["title"] for f in health.check_location(os.path.join(self.tmp, "Loc"))})
            self.assertEqual(reads[3:], ["N003_Neighborhood.package"], "only the changed file is read again")
