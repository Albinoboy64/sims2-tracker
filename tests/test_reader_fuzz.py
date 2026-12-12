"""3D plan, Part 6 item 4: damaged game files can't hang or crash any reader. Every reader of the game's files
(packages, character files, neighbourhoods, backups, the Live link's files and the game's own logs) is given 400 damaged made-up files of
its kind, each read within a processor-time limit (tools/reader_fuzz.py; the same run on copies of real files is
`py tools\\reader_fuzz.py <copy of a game's user folder>`). Seeded, so a failure repeats."""
import json
import os
import struct
import sys
import unittest

from helpers import package, gzps, objd

import face3d
import sims2data
import test_health
import test_map
import test_moredata
import test_tidy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import reader_fuzz  # noqa: E402

CASES = 400


def read(path):
    with open(path, "rb") as f:
        return f.read()


class ReaderFuzz(unittest.TestCase):
    def setUp(self):
        self.run_ = reader_fuzz.Run(seed=20261210)
        self.addCleanup(self.run_.close)
        self.seeds = os.path.join(self.run_.tmp, "seeds")

    def done(self, kind):
        self.assertEqual(self.run_.tried.get(kind), CASES)
        self.assertEqual(self.run_.found, [])

    def character(self, name="a.package"):
        jpeg = b"\xff\xd8\xff\xe0" + b"picture" * 40
        return read(package(os.path.join(self.seeds, name), [
            (sims2data.T_OBJD, 1, 1, objd("Rick", 0x1234), True),
            (sims2data.T_CTSS, 1, 1, test_tidy.ctss([(1, "Rick"), (1, "A biography"), (1, "Contrary")]), False),
            (sims2data.T_IMG, 1, 0x08, jpeg, True),
            (face3d.T_AGED, 1, 1, gzps(age=8, gender=1, name="skin"), False)]))

    def test_packages(self):
        cc = read(package(os.path.join(self.seeds, "cc.package"), [
            (0x11111111, 1, 2, b"plain bytes " * 30, False), (0x22222222, 3, 4, b"squeezed " * 60, True),
            (face3d.T_GZPS, 0x1C050000, 5, gzps(age=8, gender=2, outfit=4, name="dress"), True)]))
        wide = reader_fuzz.rebuild([(0x49596978, 0x1C050000, 7, 0xABCD, b"\0" * 64), (0x1C4A276C, 0x1C050000, 8, 0x1234, b"x" * 200)])
        self.run_.packages([cc, wide, self.character()], CASES)
        self.done("package")

    def test_character_files(self):
        self.run_.characters([self.character()], CASES)
        self.done("character")

    def hood(self):
        res = [(test_map.hoodmap.T_TERRAIN, 1, 1, test_map.terrain_bytes(), False),
               (test_map.hoodmap.T_DECOR, 1, 1, test_map.decor_bytes(), True),
               (test_map.hoodmap.T_FAMI, 1, 1, test_map.fami(5, [100, 101]), False),
               (test_map.hoodmap.T_STR, 1, 1, test_map.strings("Contrary"), False),
               (sims2data.T_FAMILY_TIES, 1, 1, test_health.ties([(0, [1]), (1, [0])]), True),
               (sims2data.T_NGBH, 1, 1, test_moredata.ngbh(True, {100: [(0xAAAA, [1, 2])]}), False)]
        res += [(test_map.hoodmap.T_SDSC, 1, 100 + k, test_map.sdsc(0x1000 + k, ver), k % 2 == 0)
                for k, ver in enumerate(sorted(sims2data.GUID_OFFSET))]
        return read(package(os.path.join(self.seeds, "N001_Neighborhood.package"), res))

    def test_neighbourhoods(self):
        self.run_.hoods([("N001", self.hood(), {"N001_User00001.package": self.character()})], CASES)
        self.done("neighbourhood")

    def test_backups(self):
        folder = os.path.join(self.seeds, "N001")
        os.makedirs(os.path.join(folder, "Characters"))
        for name, data in (("N001_Neighborhood.package", self.hood()), ("Characters/N001_User00001.package", self.character())):
            with open(os.path.join(folder, name), "wb") as f:
                f.write(data)
        self.run_.backups([("N001", reader_fuzz.zip_hood(folder, "N001"))], CASES)
        self.done("backup")

    def test_live_link_files(self):
        live = {"v": 1, "bridge": 18, "t": 1_780_000_000, "where": "lot", "every": 5, "ms": 1.5,
                "clock": {"0": 17, "5": 2}, "weather": {"season": "summer"},
                "sims": [{"nid": 24, "name": "N001 Don", "obj": 5, "act": {"obj": 9, "name": "Sleep"},
                          "p": {"2": 400, "156": 28}, "m": {"0": 50, "1": -20}}],
                "rels": [[24, 25, 10, 20, 30, 40]]}
        lines = lambda *ds: "".join(json.dumps(d) + "\n" for d in ds).encode()
        files = {"live.json": json.dumps(live).encode(),
                 "session.jsonl": lines({"t": 1_780_000_000, "event": "game_started"},
                                        {"t": 1_780_000_100, "event": "lot_ready", "family": 1, "lot": 5, "folder": "N001"}),
                 "events.jsonl": lines({"t": 1_780_000_200, "event": "npc", "type": 1, "nid": 30, "name": "N001 X", "family": 1, "lot": 5, "folder": "N001"},
                                       {"t": 1_780_000_300, "event": "aspiration", "nid": 24, "name": "N001 Don", "old": 1, "new": 2, "age": 3, "family": 1, "lot": 5, "folder": "N001"}),
                 "notes.jsonl": lines({"t": 1_780_000_400, "note": "hello"})}
        self.run_.live(files, CASES)
        self.done("live")

    def test_game_logs_and_program_header(self):
        import test_stability as ts
        files = {"PC-config-log.txt": ts.UC_LOG.format(force=12010, video=4003463168).replace("\n", "\r\n").encode(),
                 "OTHER-config-log.txt": ts.LEGACY_LOG.encode(),
                 "Sims2Exception 2026.12.11 22.40.03.txt": ts.crash_text(mem=3912448, hood="Pleasantview", lot="Goth").encode(),
                 "program.exe": ts.pe_header(0x0122),
                 "0b5fd9e1-6d36-4c2b-9a7c-1f2e3d4c5b6a.dmp": ts.make_dump(),
                 "ObjectError_N001_t3.txt": ts.OBJECT_ERROR.encode()}
        self.run_.logs(files, CASES)
        self.done("logs")

    def test_a_hang_or_a_stray_error_is_found(self):
        """The harness itself: what it's there to catch is caught."""
        with self.assertRaises(reader_fuzz.Finding):
            reader_fuzz.timed("stray", lambda: [][1])
        reader_fuzz.timed("allowed", lambda: int("x"), ValueError)
        old = reader_fuzz.CPU_LIMIT
        reader_fuzz.CPU_LIMIT = 0.01
        try:
            with self.assertRaisesRegex(reader_fuzz.Finding, "processor seconds"):
                # (about 0.3 s: Windows counts a thread's processor time in 15.6 ms ticks, so a job of a few ticks
                # can be counted as none on a busy machine)
                reader_fuzz.timed("slow", lambda: sum(range(20_000_000)))
        finally:
            reader_fuzz.CPU_LIMIT = old


class FoundByFuzzing(unittest.TestCase):
    """What the fuzzing found, each pinned down on its own."""

    def setUp(self):
        import tempfile
        import shutil
        self.tmp = tempfile.mkdtemp(prefix="s2t-found-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_a_damaged_backup_says_so(self):
        """Packed data that doesn't unpack used to escape as a zlib error: Compare with backup failed with no
        message, and a restore said only "That couldn't be done"."""
        import hoodversions
        import savebackup
        folder = os.path.join(self.tmp, "N001")
        os.makedirs(os.path.join(folder, "Characters"))
        package(os.path.join(folder, "N001_Neighborhood.package"), [(0x11111111, 1, 1, b"neighbourhood " * 400, False)])
        raw = bytearray(reader_fuzz.zip_hood(folder, "N001"))
        at = raw.index(b"N001_Neighborhood.package") + len(b"N001_Neighborhood.package")
        raw[at + 2:at + 40] = bytes(range(38))         # the packed data, scrambled
        bad = os.path.join(self.tmp, "bad.zip")
        with open(bad, "wb") as f:
            f.write(bytes(raw))
        with self.assertRaisesRegex(ValueError, "damaged"):
            savebackup.read_backup(bad, self.tmp)
        with self.assertRaisesRegex(ValueError, "damaged"):
            hoodversions.extract_backup(bad, os.path.join(self.tmp, "out", "N001"))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "_checking-backup")))
        self.assertTrue(hoodversions.zip_damage(OSError(22, "Invalid argument")))
        self.assertFalse(hoodversions.zip_damage(OSError(28, "No space left on device")), "a full disk isn't damage")

    def test_one_damaged_map_record_leaves_the_rest(self):
        import hoodmap
        path = os.path.join(self.tmp, "N001", "N001_Neighborhood.package")
        package(path, [(hoodmap.T_TERRAIN, 1, 1, test_map.terrain_bytes(), False),
                       (hoodmap.T_DECOR, 1, 1, test_map.decor_bytes()[:40], False),
                       (hoodmap.T_LOT_INFO, 1, 5, test_map.lot_bytes("12 Sim Lane", 10, 20, 3, 2, 1, 1), False)])
        got = hoodmap.read_map(path)
        self.assertIsNotNone(got["terrain"])
        self.assertEqual(got["roads"], [])
        self.assertEqual([x["name"] for x in got["lots"]], ["12 Sim Lane"])

    def test_a_damaged_sim_record_doesnt_stall_the_neighbourhood(self):
        """A damaged Sim record with an unknown version and a huge size made the character ID search read every
        offset of it: one neighbourhood took over a minute to open. The search now stops at GUID_SEARCH_END."""
        import time
        known = {0x1000: ("A", "B")}
        good = bytearray(0x300)
        good[4:8] = struct.pack("<I", 0x40)
        good[0x200:0x204] = struct.pack("<I", 0x1000)
        huge = bytearray(8 << 20)                       # 8 MB: a damaged size
        huge[4:8] = struct.pack("<I", 0x40)
        start = time.thread_time()
        got = sims2data.guess_guid_offsets([bytes(good)] * 3 + [bytes(huge)] * 20, known)
        self.assertIsNone(sims2data._sim_guid(bytes(huge), 0x41, known))
        self.assertLess(time.thread_time() - start, 2.0)
        self.assertEqual(got, {0x40: 0x200}, "the good records still settle the offset")


if __name__ == "__main__":
    unittest.main()
