"""Safer behind the scenes (7.22): the daily data copy is checked before older ones go (I-DB1), "get ready" for TS2
Extender writes nothing in the game folder (I-EX4), a mod updated in place is seen (I-GH1, I-GF5), moves follow
junctions to the real drive (I-CC2), an Undo cut short is noticed (I-CC3) and a big texture's preview reads only
the pixels it keeps (I-CC5). Made-up files in temporary folders only."""
import errno
import os
import random
import sqlite3
import struct
import time
import types

from helpers import LC_FILES, Fake, T, TempCase, bhav, make_zip, package, s7

import ccscan
import face3d
import gamemods
import health
import hoodversions
import modchanges
import modinstall
import safefile
from test_modinstall import Base


class DataCopy(TempCase):
    """I-DB1."""

    def damaged_sqlite(self):
        real = sqlite3

        class Conn:
            def __init__(self, c):
                self.c = c

            def __getattr__(self, name):
                return getattr(self.c, name)

            def backup(self, out, **kw):
                return self.c.backup(out.c, **kw)

            def execute(self, q, *a):
                if "quick_check" in q:
                    return types.SimpleNamespace(fetchone=lambda: ("*** in database main *** Page 3: btreeInitPage() returns error code 11",))
                return self.c.execute(q, *a)
        return types.SimpleNamespace(connect=lambda *a, **k: Conn(real.connect(*a, **k)), Error=real.Error)

    def test_a_damaged_copy_doesnt_push_the_good_ones_out(self):
        import db
        folder = os.path.join(self.tmp, "copies")
        os.makedirs(folder)
        olds = ["tracker-2026-11-01.db", "tracker-2026-11-20.db", "tracker-2026-11-30.db"]
        for n in olds:
            with open(os.path.join(folder, n), "wb") as f:
                f.write(b"older copy")
        real = db.sqlite3
        db.sqlite3 = self.damaged_sqlite()
        try:
            self.assertIsNone(self.store.backup(folder, keep=1))
        finally:
            db.sqlite3 = real
        names = sorted(os.listdir(folder))
        self.assertEqual([n for n in names if n in olds], olds, "every older copy is still there")
        self.assertEqual([n for n in names if n.endswith("-damaged.db")], [time.strftime("tracker-%Y-%m-%d-damaged.db")])
        self.assertTrue(self.store.setting("db_copy_damaged"))
        f = health.data_copy_finding(self.store.setting("db_copy_damaged"))
        self.assertEqual(f["level"], "warn")
        os.remove(os.path.join(folder, time.strftime("tracker-%Y-%m-%d-damaged.db")))
        made = self.store.backup(folder, keep=1)       # the next good copy: the warning goes, the rotation runs again
        self.assertTrue(made and os.path.isfile(made))
        self.assertIsNone(self.store.setting("db_copy_damaged"))
        self.assertEqual(sorted(os.listdir(folder)), [os.path.basename(made)])

    def test_the_copy_is_on_the_disk_before_it_takes_its_name(self):
        """Part 9 backups review, #9: a power cut after the rename could leave a half-written copy under today's name,
        and today's copy was then never made again."""
        import db
        folder = os.path.join(self.tmp, "copies")
        steps, real_fsync, real_replace = [], db.os.fsync, db.os.replace

        def fsync(fd):
            steps.append(("fsync", fd))
            return real_fsync(fd)

        def replace(a, b):
            steps.append(("replace", os.path.basename(a)))
            return real_replace(a, b)
        db.os.fsync, db.os.replace = fsync, replace
        try:
            made = self.store.backup(folder, keep=1)
        finally:
            db.os.fsync, db.os.replace = real_fsync, real_replace
        self.assertTrue(made and os.path.isfile(made))
        kinds = [k for k, _ in steps]
        self.assertIn("fsync", kinds)
        self.assertIn(("replace", os.path.basename(made) + ".tracker-part"), steps)
        self.assertLess(kinds.index("fsync"), steps.index(("replace", os.path.basename(made) + ".tracker-part")),
                        "flushed before the rename")


class NothingWrittenBeforeTheClick(Base):
    """I-EX4."""

    def test_get_ready_leaves_the_game_folder_alone(self):
        before = self.tree()
        fake = Fake({"LC": make_zip(LC_FILES)})
        inst = self.installer(fake)
        seen = []
        real = modinstall.os.open

        def no_probe(path, *a, **k):
            seen.append(path)
            return real(path, *a, **k)
        modinstall.os.open = no_probe
        try:
            plan = inst.prepare(self.install, self.exe, self.docs, modinstall.latest_release(fake))
        finally:
            modinstall.os.open = real
        self.assertEqual(self.tree(), before)
        self.assertFalse([p for p in seen if p.startswith(self.install)], "no file opened for writing in the game folder")
        self.assertFalse(plan["needs_admin"], "a folder in the user's own temp folder can be written")

    def test_windows_says_without_a_probe(self):
        self.assertTrue(modinstall._writable(self.tsbin))
        self.assertEqual(sorted(os.listdir(self.tsbin)), ["Sims2EP9.exe"])
        self.assertFalse(modinstall._writable(os.path.join(self.tmp, "not there")))
        if os.name == "nt":
            import ctypes
            if not ctypes.windll.shell32.IsUserAnAdmin():
                self.assertFalse(modinstall._writable(os.path.join(os.environ["SystemRoot"], "System32")))


class ModUpdatedInPlace(Base):
    """I-GH1 and the rest of I-GF5."""

    def test_an_ini_overwritten_in_place_is_seen(self):
        ini = os.path.join(self.tsbin, "TS2Extender.ini")
        self.write(ini, b"[General]\nVersion=0.9.0\n")
        self.assertEqual(gamemods.scan(self.install)["extender_version"], "0.9.0")
        t = os.stat(self.tsbin).st_mtime
        self.write(ini, b"[General]\nVersion=1.0.0\n")
        os.utime(self.tsbin, (t, t))                        # overwriting a file doesn't change its folder's time
        st = gamemods.scan(self.install)
        self.assertEqual(st["extender_version"], "1.0.0")
        n = gamemods.note(st, None, None, {"version": "1.0.0"})
        self.assertEqual((n["installed"], n["version_from"], n["kind"]), ("1.0.0", "ini", None))
        self.assertEqual(gamemods.note(st, None, None, {"version": "1.1.0"})["kind"], "update")


class SameDrive(TempCase):
    """I-CC2."""

    def test_drives(self):
        self.assertTrue(safefile.same_volume(self.tmp, os.path.join(self.tmp, "not", "made", "yet")))
        self.assertEqual(safefile.drive_of(os.path.join(self.tmp, "nope")), os.path.splitdrive(os.path.realpath(self.tmp))[0].upper())

    def test_a_folder_move_windows_calls_another_drive_is_copied(self):
        src = os.path.join(self.tmp, "a", "N001")
        dst = os.path.join(self.tmp, "b", "N001")
        package(os.path.join(src, "N001_Neighborhood.package"), [(T["BHAV"], 1, 1, b"x" * 40, False)])
        real = hoodversions.os.rename

        def rename(a, b):
            if a == src and b == dst:   # a junction makes "the same drive" really two
                e = OSError(errno.EXDEV, "The system cannot move the file to a different disk drive")
                e.winerror = 17
                raise e
            return real(a, b)
        hoodversions.os.rename = rename
        try:
            hoodversions.move_tree(src, dst)
        finally:
            hoodversions.os.rename = real
        self.assertTrue(os.path.isfile(os.path.join(dst, "N001_Neighborhood.package")))
        self.assertFalse(os.path.exists(src))


class UndoCutShort(TempCase):
    """I-CC3."""

    def test_finish_undo(self):
        dl = os.path.join(self.game, "Downloads")
        for name in ("a.package", "b.package", "c.package"):
            package(os.path.join(dl, name), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav(name), False)])
        before = modchanges.snapshot(dl)
        ch = modchanges.Changes(self.data)
        ch.put_aside(self.inst, dl, ["a.package", "b.package", "c.package"])
        real, calls = modchanges._move_checked, []

        def move(a, b):
            calls.append(a)
            if len(calls) == 2:
                with open(b + safefile.TEMP, "wb") as f:
                    f.write(b"half")
                raise OSError("the power went")
            return real(a, b)
        modchanges._move_checked = move
        try:
            with self.assertRaises(OSError):
                ch.undo(self.inst)
        finally:
            modchanges._move_checked = real
        self.assertTrue(ch.status(self.inst)["undoing"], "the mark stays, so the page can offer to finish")
        self.assertTrue(any(n.endswith(safefile.TEMP) for n in os.listdir(dl)))
        ch.recover(self.inst)
        self.assertFalse(any(n.endswith(safefile.TEMP) for n in os.listdir(dl)), "the half-copied file goes")
        recycle = hoodversions.recycle
        hoodversions.recycle = lambda p: __import__("shutil").rmtree(p)
        try:
            r = ch.undo(self.inst)
        finally:
            hoodversions.recycle = recycle
        self.assertEqual(r["differences"], [])
        self.assertEqual(modchanges.snapshot(dl), before)
        self.assertIsNone(ch.status(self.inst))


def texture(w, h, fmt, data):
    """A TXTR with one stored size."""
    return (struct.pack("<I", 0) + struct.pack("<II", 1, 0x1C4A276C) + s7("cImageData") + struct.pack("<II", 0x1C4A276C, 9)
            + s7("cSGResource") + struct.pack("<II", 0, 2) + s7("big_txtr") + struct.pack("<4I", w, h, fmt, 1) + bytes(12) + s7("")
            + struct.pack("<I", 1) + b"\x00" + struct.pack("<I", len(data)) + data)


class BigTexturePreview(TempCase):
    """I-CC5: the same picture as decoding it all and shrinking, without decoding it all."""

    def reference(self, data, w, h, fmt, want=128):
        if fmt == 1:
            rgba = b"".join(bytes((data[q * 4 + 2], data[q * 4 + 1], data[q * 4], data[q * 4 + 3])) for q in range(w * h))
        else:
            rgba = face3d.dxt_decode(data, w, h, fmt)
        step = max(1, -(-max(w, h) // want))
        sw, sh = w // step, h // step
        return face3d.png(sw, sh, b"".join(rgba[4 * ((y * step) * w + x * step):4 * ((y * step) * w + x * step) + 4] for y in range(sh) for x in range(sw)))

    def test_same_pixels(self):
        rnd = random.Random(5)
        for fmt, bs, (w, h) in ((4, 8, (512, 512)), (8, 16, (512, 256)), (5, 16, (256, 512)), (1, None, (300, 260))):
            data = bytes(rnd.randrange(256) for _ in range((w // 4) * (h // 4) * bs if bs else w * h * 4))
            self.assertEqual(ccscan.texture_picture(texture(w, h, fmt, data)), self.reference(data, w, h, fmt), fmt)

    def test_a_huge_one_is_quick(self):
        data = bytes(random.Random(1).randrange(256) for _ in range(512 * 512 * 8))   # 2048 x 2048 DXT1
        t = time.perf_counter()
        png = ccscan.texture_picture(texture(2048, 2048, 4, data))
        self.assertLess(time.perf_counter() - t, 1, "decoding it all took over 2 s here; the kept pixels take about 0.15 s")
        self.assertEqual(struct.unpack(">II", png[16:24]), (128, 128))

    def test_too_short(self):
        self.assertIsNone(ccscan.texture_picture(texture(1024, 1024, 4, b"\x00" * 100)))


class SharedReadTests(TempCase):
    """The game can delete or rename a save file while the tracker is reading it."""

    def test_a_file_being_read_can_be_renamed_and_deleted(self):
        import safefile
        path = self._write(b"DBPF" + bytes(200))
        with safefile.open_shared(path) as f:
            head = f.read(4)
            os.rename(path, path + ".old")     # Python's own open() makes Windows refuse this (error 32)
            self.assertEqual(f.read(), bytes(200), "the copy being read is still whole")
            os.remove(path + ".old")
        self.assertEqual(head, b"DBPF")
        self.assertFalse(os.path.exists(path + ".old"))
        self.assertEqual(safefile.read_shared(self._write(b"abc")), b"abc")
        self.assertEqual(safefile.read_shared(self._write(b"abcdef"), 2), b"ab")
        with self.assertRaises(OSError):
            safefile.read_shared(os.path.join(self.tmp, "missing.package"))

    def _write(self, data):
        p = os.path.join(self.tmp, "N001_Neighborhood.package")
        with open(p, "wb") as f:
            f.write(data)
        return p
