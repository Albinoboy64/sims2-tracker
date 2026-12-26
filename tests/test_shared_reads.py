"""(phase 4c, AWARENESS part 4) The last plain reads of files the game owns now go through safefile.open_shared, so
the game can rename or replace a file while the tracker reads it: copying a neighbourhood folder
(hoodversions.copy_tree), and Downloads reads in ccdeps.downloads_index, ccscan.describe and read_package,
modchanges.sha256 and madefiles.changed_since_made. Each test renames the file while it's held open, which a plain
open() refuses on Windows. Temporary folders only."""
import hashlib
import os
import shutil
import tempfile
import unittest

from helpers import T, bhav, objd, package, txtr

import ccdeps
import ccscan
import hoodversions
import madefiles
import modchanges
import safefile


class SharedReads(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.downloads = os.path.join(self.dir, "Downloads")
        self.pkg = package(os.path.join(self.downloads, "thing.package"), [
            (T["BHAV"], 0x7FD46CD0, 0x1001, bhav("Thing - Main"), False),
            (T["OBJD"], 0x7FD46CD0, 0x41A7, objd("Thing", 0x12345678), True),
            (T["TXTR"], 0x1C050000, 0x2001, txtr("thing_txtr", 8, 8, b"\x10\x20\x30\xff" * 64), True)])

    def renamed_while_read(self, fn, *args, opens=1):
        """fn(*args) with every open_shared of the package followed by the game renaming it and putting it back.
        opens: how many times it's opened shared (face3d's index reader already was)."""
        real, seen = safefile.open_shared, []
        mine = os.path.join(os.path.abspath(self.dir), "")   # (never a file another test's thread is reading: it could be the real game's)

        def spy(p, *a, **k):
            f = real(p, *a, **k)
            if os.path.abspath(p).startswith(mine) and os.path.basename(p) in ("thing.package", "Neighborhood.package"):
                seen.append(os.path.basename(p))
                os.replace(p, p + ".x")
                os.replace(p + ".x", p)
            return f
        safefile.open_shared = spy
        try:
            got = fn(*args)
        finally:
            safefile.open_shared = real
        self.assertEqual(len(seen), opens, f"{fn.__name__} didn't read through open_shared")
        return got

    def test_downloads_index(self):
        got = self.renamed_while_read(ccdeps.downloads_index, self.downloads, opens=2)
        self.assertIn(0x12345678, got["objects"])

    def test_describe(self):
        self.assertTrue(self.renamed_while_read(ccscan.describe, self.pkg, opens=2)["kind"] is not None)

    def test_read_package(self):
        rec = self.renamed_while_read(ccscan.read_package, self.pkg)
        self.assertEqual(rec["state"], "ok")

    def test_sha256(self):
        with open(self.pkg, "rb") as f:
            want = hashlib.sha256(f.read()).hexdigest()
        self.assertEqual(self.renamed_while_read(modchanges.sha256, self.pkg), want)

    def test_changed_since_made(self):
        rec = {"sha256": modchanges.sha256(self.pkg)}
        self.assertFalse(self.renamed_while_read(madefiles.changed_since_made, self.downloads, "thing.package", rec))

    def test_copy_tree_and_copy_shared(self):
        hood = os.path.join(self.dir, "N001")
        os.makedirs(os.path.join(hood, "Lots"))
        main = os.path.join(hood, "Neighborhood.package")
        shutil.copy2(self.pkg, main)
        os.utime(main, (1_600_000_000, 1_600_000_000))
        with open(os.path.join(hood, "Lots", "N001_Lot1.package"), "wb") as f:
            f.write(b"lot")
        dst = os.path.join(self.dir, "copy")
        self.renamed_while_read(hoodversions.copy_tree, hood, dst)
        with open(main, "rb") as a, open(os.path.join(dst, "Neighborhood.package"), "rb") as b:
            self.assertEqual(a.read(), b.read())
        self.assertEqual(int(os.path.getmtime(os.path.join(dst, "Neighborhood.package"))), 1_600_000_000)
        with open(os.path.join(dst, "Lots", "N001_Lot1.package"), "rb") as f:
            self.assertEqual(f.read(), b"lot")
        self.assertFalse(os.path.exists(dst + safefile.TEMP))

    def test_buffering_passed_on(self):
        with safefile.open_shared(self.pkg, buffering=0) as f:
            self.assertEqual(f.read(4), b"DBPF")
            self.assertFalse(hasattr(f, "raw"))   # unbuffered: the file object itself, no read-ahead


if __name__ == "__main__":
    unittest.main()
