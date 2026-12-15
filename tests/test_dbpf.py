"""The package reader: one index reader for the whole tracker (audit D9), and damaged files."""
import os
import struct
import unittest

from helpers import TempCase, package, qfs_literal, qfs_compress as helpers_compress

import ccscan
import dbpf
import face3d

T_A, T_B = 0x11111111, 0x22222222


class IndexTests(TempCase):
    def make(self, name="p.package"):
        return package(os.path.join(self.tmp, name), [(T_A, 1, 2, b"plain bytes", False), (T_B, 3, 4, b"squeezed " * 20, True)])

    def readers(self, path):
        """What each part of the tracker reads from the same file: (type, group, inst, compressed)."""
        with open(path, "rb") as f:
            raw = f.read()
        p = dbpf.Package(path)
        return ({(e[0], e[1], e[2], (e[0], e[1], e[2], e[3]) in p.compressed) for e in p.entries},
                {(e[0], e[1], e[2], bool(e[6])) for e in face3d._package_index(path)},   # (it holds the full size)
                {(e[0], e[1], e[2], e[6]) for e in ccscan._entries(raw)})

    def test_every_reader_agrees(self):
        path = self.make()
        pkg, faces, scan = self.readers(path)
        self.assertEqual(pkg, faces)
        self.assertEqual(pkg, scan)
        self.assertIn((T_B, 3, 4, True), pkg)
        self.assertIn((T_A, 1, 2, False), pkg)
        p = dbpf.Package(path)
        self.assertEqual(p.data(next(e for e in p.entries if e[0] == T_B)), b"squeezed " * 20)

    def cut(self, path, keep):
        with open(path, "rb") as f:
            raw = f.read()
        with open(path, "wb") as f:
            f.write(raw[:keep])

    def test_an_index_cut_short_is_damage_everywhere(self):
        path = self.make()
        self.cut(path, os.path.getsize(path) - 10)
        with self.assertRaises(dbpf.Damaged):
            dbpf.Package(path)
        self.assertEqual(face3d._package_index(path), [])
        with open(path, "rb") as f:
            with self.assertRaisesRegex(ValueError, "list of contents"):
                ccscan._entries(f.read())

    def test_an_index_claiming_millions_of_entries_is_refused(self):
        path = self.make()
        with open(path, "r+b") as f:
            f.seek(0x24)
            f.write(struct.pack("<I", dbpf.MAX_ENTRIES + 1))
        with self.assertRaises(dbpf.Damaged):
            dbpf.Package(path)
        self.assertEqual(face3d._package_index(path), [])

    def test_a_resource_past_the_end(self):
        """As in the game (research G8 8.3), only that resource is lost: the save reader refuses it when asked,
        the 3D reader leaves it out, and the custom content scan counts it and reads the rest."""
        path = self.make()
        with open(path, "r+b") as f:
            raw = f.read()
            cnt, off = struct.unpack_from("<2I", raw, 0x24)
            f.seek(off + 16)   # the first entry's size
            f.write(struct.pack("<I", 10 ** 7))
        p = dbpf.Package(path)
        first = next(e for e in p.entries if e[0] == T_A)
        with self.assertRaises(dbpf.Damaged):
            p.data(first)
        self.assertNotIn(T_A, [e[0] for e in face3d._package_index(path)])
        with open(path, "rb") as f:
            self.assertNotIn(T_A, [e[0] for e in ccscan._entries(f.read())])
        rec = ccscan.read_package(path)
        self.assertEqual((rec["state"], rec["cut"]), ("ok", 1))

    def test_not_a_package(self):
        path = os.path.join(self.tmp, "x.package")
        with open(path, "wb") as f:
            f.write(b"not a package at all" * 10)
        with self.assertRaises(ValueError):
            dbpf.Package(path)
        self.assertEqual(face3d._package_index(path), [])

    def test_a_short_compressed_block_is_damage(self):
        block = qfs_literal(b"abcdefgh" * 30)
        with self.assertRaises(dbpf.Damaged):
            dbpf.qfs_decompress(block[:-20])


def build(parts, version=(1, 1), itype=None, holes=b"", head=None, dir_records=None, dir_key=None):
    """A package's bytes laid out by hand, for the game's loader rules (research G8): parts = [(t, g, i, i2,
    stored bytes)], the index after them, then any spare-space list. `itype` is the index type written (1 or 2
    by default from whether any part has a second instance); `dir_records` [(t, g, i, i2, size)] adds a
    compression list under `dir_key`; `head` {header offset: value} changes header fields last."""
    itype = itype if itype is not None else (2 if any(p[3] for p in parts) else 1)
    wide = itype == 2 and version[0] == 1 and version[1] != 0
    parts = list(parts)
    if dir_records is not None:
        rec = b"".join(struct.pack("<5I" if wide else "<4I", *(r if wide else r[:3] + r[4:])) for r in dir_records)
        parts.append((*(dir_key or dbpf.DIR_KEY), rec))
    body, index = bytearray(), bytearray()
    for t, g, i, i2, data in parts:
        o = 96 + len(body)
        index += struct.pack("<6I", t, g, i, i2, o, len(data)) if wide else struct.pack("<5I", t, g, i, o, len(data))
        body += data
    off = 96 + len(body)
    hoff = off + len(index) if holes else 0
    h = bytearray(96)
    h[:4] = b"DBPF"
    struct.pack_into("<2I", h, 4, *version)
    struct.pack_into("<I", h, 0x20, 7)
    struct.pack_into("<7I", h, 0x24, len(parts), off, len(index), len(holes) // 8, hoff, len(holes), itype)
    for at, v in (head or {}).items():
        struct.pack_into("<I", h, at, v)
    return bytes(h) + bytes(body) + bytes(index) + holes


def index_of(raw):
    return dbpf.read_index(lambda o, n: raw[o:o + n], len(raw))


class GameLoaderRuleTests(TempCase):
    """The game's own loader rules (research G8, rules_g7_g8.md), followed by the one reader and the custom content
    scan: each case is one the game was found to refuse, open or crash on."""

    def refused(self, raw, why="refused"):
        with self.assertRaises(dbpf.Damaged) as got:
            index_of(raw)
        self.assertEqual(got.exception.why, why)
        path = os.path.join(self.tmp, "x.package")
        with open(path, "wb") as f:
            f.write(raw)
        return ccscan.read_package(path)

    def test_index_types(self):
        one = [(T_A, 1, 2, 0, b"abcd"), (T_B, 3, 4, 0, b"efgh")]
        entries, _, wide = index_of(build(one, itype=1))
        self.assertEqual((len(entries), wide), (2, False))
        entries, _, wide = index_of(build([(T_A, 1, 2, 9, b"abcd")], itype=2))
        self.assertEqual((entries[0][3], wide), (9, True))
        for version in ((1, 1), (1, 2)):   # 24-byte entries only for exactly 2; 0 refused on 1.1 and 1.2
            self.assertEqual(self.refused(build(one, version=version, itype=0))["state"], "broken")
            for bad in (3, 7):   # (these pass the game's header check, then get no room: may crash, follow-up)
                got = self.refused(build(one, version=version, itype=bad), "crash")
                self.assertEqual(got["state"], "crash")
                self.assertIn("may crash", got["why"])
                empty = build([], version=version, itype=bad, head={0x28: 0, 0x2C: 0})   # (as the game's own empty ones)
                self.assertEqual(index_of(empty)[0], [], "no entries: nothing to read")
        for version in ((1, 0), (0, 5)):   # 0.x and 1.0: always 20-byte entries, whatever the header says
            for written in (0, 2, 3):
                raw = build(one, version=version, itype=1, head={0x3C: written})
                entries, _, wide = index_of(raw)
                self.assertEqual(([e[:3] for e in entries], wide), ([(T_A, 1, 2), (T_B, 3, 4)], False))

    def test_another_games_package(self):
        self.refused(build([(T_A, 1, 2, 0, b"abcd")], version=(4, 0)), "game")
        self.assertEqual(self.refused(build([(T_A, 1, 2, 0, b"abcd")], version=(4, 0)), "game")["state"], "broken")

    def test_where_the_index_sits(self):
        parts = [(T_A, 1, 2, 0, b"abcd")]
        raw = build(parts)
        off = struct.unpack_from("<I", raw, 0x28)[0]
        self.refused(build(parts, head={0x28: len(raw)}))                 # at the very end: refused (strictly less)
        self.refused(build(parts, head={0x2C: len(raw) - off + 1}))       # its size runs past the end
        empty = bytearray(96)
        empty[:4] = b"DBPF"
        struct.pack_into("<2I", empty, 4, 1, 1)
        struct.pack_into("<I", empty, 0x3C, 1)
        self.assertEqual(index_of(bytes(empty))[0], [])                    # the game's own empty packages: 0 / 0
        struct.pack_into("<I", empty, 0x28, 96)
        self.refused(bytes(empty))                                         # a writer's "index at 96" in 96 bytes

    def test_the_spare_space_list(self):
        parts = [(T_A, 1, 2, 0, b"abcd")]
        self.assertEqual(len(index_of(build(parts, holes=struct.pack("<2I", 96, 4)))[0]), 1)
        raw = build(parts)
        self.refused(build(parts, head={0x34: len(raw)}))                  # past the end even with no holes
        self.assertEqual(len(index_of(build(parts, head={0x34: 8, 0x38: 4}))[0]), 1)   # no holes: only where it sits
        held = build(parts, holes=struct.pack("<2I", 96, 4))
        self.refused(build(parts, holes=struct.pack("<2I", 96, 4), head={0x38: 16}))   # count isn't size / 8
        self.refused(build(parts, holes=struct.pack("<2I", 96, 4), head={0x34: 0x20})) # inside the header
        hoff = struct.unpack_from("<I", held, 0x34)[0]
        self.assertEqual(len(index_of(build(parts, holes=struct.pack("<2I", 96, 4), head={0x34: hoff}))[0]), 1)

    def test_impossible_counts_and_the_crash(self):
        parts = [(T_A, 1, 2, 0, b"abcd")]
        self.refused(build(parts, head={0x24: dbpf.COUNT_LIMIT}))
        self.refused(build(parts, head={0x30: dbpf.COUNT_LIMIT}))
        self.assertEqual(self.refused(build(parts, head={0x24: 5}))["state"], "broken")     # a little more: refused
        rec = self.refused(build(parts, head={0x24: 20_000_000}), "crash")                    # 400 MB claimed in a tiny file
        self.assertEqual(rec["state"], "crash")
        self.assertIn("run out of memory", rec["why"])

    def test_compressed_only_when_stored_smaller(self):
        data = b"squeezed " * 40
        packed = qfs_literal(data)            # literal runs only: bigger than the data, so the game reads it raw
        small = helpers_compress(data)
        raw = build([(T_A, 1, 2, 0, packed), (T_B, 3, 4, 0, small)],
                    dir_records=[(T_A, 1, 2, 0, len(data)), (T_B, 3, 4, 0, len(data))])
        entries, comp, _ = index_of(raw)
        self.assertEqual(comp, {(T_B, 3, 4, 0): len(data)})
        p = dbpf.Package("", raw=raw)
        self.assertEqual(p.data(next(e for e in p.entries if e[0] == T_A)), packed)
        self.assertEqual(p.data(next(e for e in p.entries if e[0] == T_B)), data)

    def test_helper_compresses_a_short_match_far_back(self):
        # Brief 3 found the test helper crashed on a 4-byte match more than 16 KB back (only the 4-byte form reaches
        # that far, and it needs 5 or more): such matches are now left as literals.
        data = b"ABCD" + bytes((i * 7 + 3) % 251 for i in range(20000)) + b"ABCDz"
        self.assertEqual(dbpf.qfs_decompress(helpers_compress(data)), data)

    def test_only_the_games_own_compression_list(self):
        data = b"squeezed " * 40
        small = helpers_compress(data)
        for key in ((dbpf.T_DIR, 0, 0x286B1F03, 0), (dbpf.T_DIR, 0xE86B1EEF, 1, 0)):
            raw = build([(T_B, 3, 4, 0, small)], dir_records=[(T_B, 3, 4, 0, len(data))], dir_key=key)
            self.assertEqual(index_of(raw)[1], {}, "a DIR under another group or instance is ignored")
        raw = build([(T_B, 3, 4, 5, small)], itype=2, dir_records=[(T_B, 3, 4, 5, len(data))])
        self.assertEqual(index_of(raw)[1], {(T_B, 3, 4, 5): len(data)})

    def test_the_listed_size_must_match(self):
        data = b"squeezed " * 40
        small = helpers_compress(data)
        raw = build([(T_B, 3, 4, 0, small)], dir_records=[(T_B, 3, 4, 0, len(data) + 1)])
        p = dbpf.Package("", raw=raw)
        with self.assertRaises(dbpf.Damaged) as got:
            p.data(p.entries[0])
        self.assertEqual(got.exception.why, "part")
        path = os.path.join(self.tmp, "x.package")
        with open(path, "wb") as f:
            f.write(raw)
        self.assertEqual(ccscan.read_package(path)["bad"], 0, "only parts the scan looks at are counted")
        # the 3D faces' reader too: a whole read is refused, a quick look at the start still works
        e = face3d._package_index(path)[0]
        self.assertEqual(e[6], len(data) + 1)
        with self.assertRaises(ValueError):
            face3d.read_res(path, *e[4:7])
        self.assertTrue(face3d.read_res(path, *e[4:7], limit=8).startswith(data[:8]))
        good = build([(T_B, 3, 4, 0, small)], dir_records=[(T_B, 3, 4, 0, len(data))])
        with open(path, "wb") as f:
            f.write(good)
        self.assertEqual(face3d.read_res(path, *face3d._package_index(path)[0][4:7]), data)

    def test_a_package_wrapped_inside_another_file(self):
        """When a header fails, the game looks through the file for its 16-byte marker and opens the package that
        starts at the "DBPF" after it, with offsets counted from there (G8 follow-up 6)."""
        data = b"inside " * 30
        inner = build([(T_A, 1, 2, 0, b"abcd"), (T_B, 3, 4, 0, helpers_compress(data))],
                      dir_records=[(T_B, 3, 4, 0, len(data))])
        bad_head = bytearray(96)                    # an outer header the game refuses: its index is past the end
        bad_head[:4] = b"DBPF"
        struct.pack_into("<II", bad_head, 4, 1, 1)
        struct.pack_into("<3I", bad_head, 0x24, 1, 0x7FFFFFF0, 20)
        was = dbpf.SCAN_CHUNK
        try:
            for chunk in (dbpf.SCAN_CHUNK, 64):     # (64: the marker falls across two reads)
                dbpf.SCAN_CHUNK = chunk
                for before in (b"RIFF" + bytes(500), bytes(bad_head) + bytes(60)):   # not a package; a bad header
                    raw = before + dbpf.MARKER + inner
                    p = dbpf.Package("", raw=raw)
                    self.assertEqual(p.data(p.entries[0]), b"abcd")
                    self.assertEqual(p.data(p.entries[1]), data, "offsets count from the inner DBPF")
                    self.assertEqual(p.entries[0][4], len(before) + 16 + 96)
                    path = os.path.join(self.tmp, "wrapped.package")
                    with open(path, "wb") as f:
                        f.write(raw)
                    self.assertEqual(ccscan.read_package(path)["state"], "ok")
                    self.assertEqual(len(face3d._package_index(path)), 3)
        finally:
            dbpf.SCAN_CHUNK = was
        for raw in (bytes(200) + dbpf.MARKER + b"nope" + bytes(100),      # a marker with no package after it
                    dbpf.MARKER + inner[:40]):                           # a file under 96 bytes isn't looked through
            with self.assertRaises(dbpf.Damaged):
                index_of(raw)

    def test_what_each_kind_of_block_damage_does(self):
        """The game's decoder (G8 follow-up 5): too much is a failed read, a stop code before the full size leaves
        the rest unfilled, running out of data reads stray memory. Each gets its own words in the deep check."""
        from studio import cc_deep
        block = bytearray(qfs_literal(b"abcd" * 25))           # 100 bytes, then the stop code
        for size, why, words in ((10, "more than", "will be missing"), (200, "ends early", "partly filled")):
            bad = bytearray(block)
            bad[6:9] = size.to_bytes(3, "big")
            with self.assertRaises(dbpf.Damaged) as got:
                dbpf.qfs_decompress(bytes(bad))
            self.assertIn(why, str(got.exception))
            self.assertIn(words, cc_deep._unpack_words(got.exception))
        no_stop = bytearray(block[:-1])                          # (the data runs out before any stop code)
        no_stop[6:9] = (200).to_bytes(3, "big")
        with self.assertRaises(dbpf.Damaged) as got:
            dbpf.qfs_decompress(bytes(no_stop))
        self.assertIn("rarely, crashes", cc_deep._unpack_words(got.exception))

    def test_the_second_signature(self):
        data = b"a block with the packed size too " * 8
        plain = helpers_compress(data)
        body = plain[9:]
        block = struct.pack("<I", 12 + len(body)) + b"\x11\xfb" + (12 + len(body)).to_bytes(3, "big") + len(data).to_bytes(3, "big") + body
        self.assertEqual(dbpf.qfs_decompress(block), data)
        self.assertEqual(dbpf.qfs_decompress(block, 16)[:16], data[:16])
        self.assertEqual(dbpf.qfs_size(block), (len(data), 12))
        for bad in (b"\x12\xfb", b"\x10\xfa"):
            with self.assertRaises(dbpf.Damaged):
                dbpf.qfs_decompress(plain[:4] + bad + plain[6:])

    def test_the_scans_words(self):
        """Only the crash case says the game can crash; a damaged part says the rest of the file still works."""
        dl = os.path.join(self.tmp, "Downloads")
        os.makedirs(dl)
        parts = [(T_A, 1, 2, 0, b"abcd")]
        files = {"refused.package": build(parts, itype=0), "crash.package": build(parts, head={0x24: 20_000_000}),
                 "sure.package": build(parts, head={0x24: 120_000_000})}   # (400 MB may fail, 2.4 GB always does)
        cut = bytearray(build([(T_A, 1, 2, 0, b"abcd"), (T_B, 3, 4, 0, b"efgh")]))
        off = struct.unpack_from("<I", cut, 0x28)[0]
        struct.pack_into("<I", cut, off + 16, 10 ** 6)    # the first part runs past the end
        files["cut.package"] = bytes(cut)
        for name, raw in files.items():
            with open(os.path.join(dl, name), "wb") as f:
                f.write(raw)
        rep = ccscan.scan(dl, None)
        found = {x["files"][0]: x for x in rep["findings"] if x["kind"] == "broken"}
        self.assertEqual(set(found), set(files))
        self.assertEqual(found["crash.package"]["what"], ccscan.FIX_CRASH)
        self.assertIn("may run out of memory", found["crash.package"]["detail"])
        self.assertIn("runs out of memory and crashes", found["sure.package"]["detail"])
        self.assertEqual(found["refused.package"]["what"], ccscan.FIX_REFUSED)
        self.assertEqual(found["cut.package"]["what"], ccscan.FIX_PARTS)
        self.assertIn("run past the end", found["cut.package"]["detail"])
        for name in ("refused.package", "cut.package"):
            self.assertNotIn("crash", found[name]["what"] + found[name]["detail"])

    def test_sims_missing_custom_content_counts_refused_files(self):
        """The Health check's Downloads list (cc.py): a package the game won't open is unreadable, not empty."""
        import cc
        dl = os.path.join(self.tmp, "DL")
        os.makedirs(dl)
        parts = [(face3d.T_GZPS, 1, 2, 0, b"abcd")]
        for name, raw in (("fine.package", build(parts)), ("refused.package", build(parts, itype=3)),
                          ("cut.package", build(parts, head={0x24: 5}))):
            with open(os.path.join(dl, name), "wb") as f:
                f.write(raw)
        got = cc.scan_downloads(dl)
        self.assertEqual(got["unreadable"], 2)
        self.assertEqual(got["parts"], {(1, 2): ["fine.package"]})

    def test_the_deep_check_reads_parts_as_the_game_does(self):
        try:
            from studio import cc_deep
        except ImportError:
            self.skipTest("Studio isn't here")
        data = b"not a texture at all " * 30
        raw = build([(cc_deep.T["TXTR"], 1, 2, 0, qfs_literal(data))], dir_records=[(cc_deep.T["TXTR"], 1, 2, 0, len(data))])
        got = cc_deep.problems(raw)
        self.assertEqual(len(got), 1)
        self.assertNotIn("unpacked", got[0], "stored bigger than listed: read raw (and found to be no texture)")


class NeighbourhoodFileTests(TempCase):
    def touch(self, path, when):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(b"DBPF")
        os.utime(path, (when, when))
        return path

    def test_the_right_file_when_a_folder_holds_two(self):
        """Audit SR8: a stray "Copy of N001_Neighborhood.package" could be read instead of the real one."""
        import sims2data
        folder = os.path.join(self.tmp, "N001")
        own = self.touch(os.path.join(folder, "N001_Neighborhood.package"), 1000)
        self.touch(os.path.join(folder, "Copy of N001_Neighborhood.package"), 2000)
        self.assertEqual(sims2data.hood_file(folder), own, "the one named after the folder, even if older")
        renamed = os.path.join(self.tmp, "JSPH")
        self.touch(os.path.join(renamed, "N004_Neighborhood.package"), 1000)
        newer = self.touch(os.path.join(renamed, "N009_Neighborhood.package"), 3000)
        self.assertEqual(sims2data.hood_file(renamed), newer, "else the one saved last")
        self.assertIsNone(sims2data.hood_file(os.path.join(self.tmp, "nothing")))

    def test_character_files_that_are_gone_are_forgotten(self):
        """Audit SR7: every character file ever read stayed in the cache for the whole run."""
        import sims2data
        hood = os.path.join(self.tmp, "N002")
        chars = os.path.join(hood, "Characters")
        os.makedirs(chars)
        gone, elsewhere = os.path.join(chars, "Sim9.package"), os.path.join(self.tmp, "N003", "Characters", "Sim1.package")
        try:
            for p in (gone, elsewhere):
                sims2data.CHARACTERS.put(p, (1, 1), 0x1234, ("A", "B"))
            sims2data._character_names(hood)
            self.assertIsNone(sims2data.CHARACTERS.get(gone))
            self.assertIsNotNone(sims2data.CHARACTERS.get(elsewhere), "other neighbourhoods are left alone")
        finally:
            sims2data.CHARACTERS.forget(self.tmp)


if __name__ == "__main__":
    unittest.main()
