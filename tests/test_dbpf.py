"""The package reader: one index reader for the whole tracker (audit D9), and damaged files."""
import os
import struct
import unittest

from helpers import TempCase, package, qfs_literal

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
                {(e[0], e[1], e[2], e[6]) for e in face3d._package_index(path)},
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
        """Each reader keeps its own rule: the save reader refuses only that resource, the 3D reader leaves it
        out, and the custom content scan reports the file as cut short."""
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
            with self.assertRaisesRegex(ValueError, "parts are missing"):
                ccscan._entries(f.read())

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
