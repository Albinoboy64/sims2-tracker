"""sims2pack: reading and writing the game's Sims2Pack files (brief 7). Made-up packs in a temporary folder; real
packs only when S2T_SIMS2PACK_SAMPLES names a folder of them (never in the repo)."""
import os
import random
import shutil
import struct
import tempfile
import time
import unittest

from helpers import package

import dbpf
import safefile
import sims2pack
from sims2pack import Damaged, Pack, PackedFile


def pkg_bytes(case, name, n=3):
    """A small real DBPF package's bytes."""
    path = package(os.path.join(case.tmp, "pkgs", name), [(0x6C589723, 0xFFFFFFFF, i, bytes([i]) * (40 + i), False)
                                                          for i in range(n)])
    with open(path, "rb") as f:
        return f.read()


CRC = "0e7fc4781971426acf4cd81b8ccf5781"


def game_layout(pkg, description="Joe likes peas.\n\n(a test)"):
    """A pack laid out exactly as the game's own packager writes one (from a real saved Sim, 13 Dec 2026)."""
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<Sims2Package type="Sim">\n'
           '  <ArchiveVersion>1</ArchiveVersion>\n'
           '  <GameVersion>2141707388.153.1,2141707388.182.1</GameVersion>\n'
           '  <CodeVersion>17</CodeVersion>\n'
           '  <PackagedFile>\n'
           '    <Name>b4aa8631_9af3ed76.package</Name>\n'
           f'    <Length>{len(pkg)}</Length>\n'
           '    <Type>sim</Type>\n'
           '    <Identifiers>\n'
           f'      <Crc>{CRC}</Crc>\n'
           f'      <Guid>{CRC}</Guid>\n'
           '      <Version>0</Version>\n'
           '    </Identifiers>\n'
           '    <Offset>0</Offset>\n'
           '    <DisplayName><![CDATA[]]></DisplayName>\n'
           f'    <Description><![CDATA[{description}]]></Description>\n'
           '  </PackagedFile>\n'
           '</Sims2Package>').encode("utf-8")
    return sims2pack.MAGIC + struct.pack("<i", 22 + len(xml)) + xml + pkg


def raw_pack(xml, body=b""):
    xml = xml.encode("utf-8") if isinstance(xml, str) else xml
    return sims2pack.MAGIC + struct.pack("<i", 22 + len(xml)) + xml + body


def edit(pack_bytes, old, new):
    """The pack with its description edited and the header's offset put right, so only the edit is wrong."""
    start = struct.unpack_from("<i", pack_bytes, 18)[0]
    xml = pack_bytes[22:start]
    assert old in xml, old
    return raw_pack(xml.replace(old, new), pack_bytes[start:])


def entry(name, length, offset, type_="Lot", ids=True):
    idpart = (f"<Identifiers><Crc>{CRC}</Crc><Guid>{CRC}</Guid><Version>0</Version></Identifiers>" if ids
              else f"<Crc>{CRC}</Crc>")
    return (f"<PackagedFile><Name>{name}</Name><Length>{length}</Length><Type>{type_}</Type>{idpart}"
            f"<Offset>{offset}</Offset><Description><![CDATA[]]></Description></PackagedFile>")


class Sims2PackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def put(self, data, name="test.sims2pack"):
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def damaged(self, data, why=None):
        with self.assertRaises(Damaged) as cm:
            sims2pack.read(self.put(data))
        if why:
            self.assertEqual(cm.exception.why, why)
        return str(cm.exception)

    # ---- Reading and writing back ----

    def test_the_games_own_layout_reads_and_comes_back_identical(self):
        pkg = pkg_bytes(self, "sim.package")
        original = game_layout(pkg)
        pack = sims2pack.read(self.put(original))
        self.assertEqual(pack.type, "Sim")
        self.assertEqual((pack.archive_version, pack.code_version), ("1", "17"))
        self.assertEqual(pack.game_version, "2141707388.153.1,2141707388.182.1")
        [f] = pack.files
        self.assertEqual((f.name, f.type, f.length, f.offset), ("b4aa8631_9af3ed76.package", "sim", len(pkg), 0))
        self.assertEqual((f.crc, f.guid, f.version, f.display_name), (CRC, CRC, "0", ""))
        self.assertEqual(f.description, "Joe likes peas.\n\n(a test)")
        self.assertEqual(f.read(), pkg)
        out = os.path.join(self.tmp, "out.sims2pack")
        sims2pack.write(out, pack)
        with open(out, "rb") as fh:
            self.assertEqual(fh.read(), original)

    def test_read_write_read_again_is_identical(self):
        files = [PackedFile(f"part{i}.package", "Object", pkg_bytes(self, f"p{i}.package", n=i + 1),
                            description=f"Item {i}") for i in range(4)]
        first = os.path.join(self.tmp, "a.sims2pack")
        sims2pack.write(first, Pack("Lot", files))
        second = os.path.join(self.tmp, "b.sims2pack")
        sims2pack.write(second, sims2pack.read(first))
        with open(first, "rb") as a, open(second, "rb") as b:
            self.assertEqual(a.read(), b.read())

    def test_a_pack_made_from_scratch(self):
        lot, cc = pkg_bytes(self, "lot.package", 5), pkg_bytes(self, "cc.package", 2)
        pack = Pack("Lot", [PackedFile("lotSegmentForUpload.sims", "Lot", lot, description="A small house"),
                            PackedFile("cc_sofa.package", "Object", cc, display_name="Sofa")])
        path = os.path.join(self.tmp, "new.sims2pack")
        sims2pack.write(path, pack)
        back = sims2pack.read(path)
        self.assertEqual(back.type, "Lot")
        self.assertEqual((back.game_version, back.archive_version, back.code_version), ("2141707388.153.1", "1", "17"))
        self.assertEqual([(f.name, f.type, f.length, f.offset) for f in back.files],
                         [("lotSegmentForUpload.sims", "Lot", len(lot), 0), ("cc_sofa.package", "Object", len(cc), len(lot))])
        self.assertEqual([f.read() for f in back.files], [lot, cc])
        self.assertEqual(back.files[0].description, "A small house")
        self.assertEqual(back.files[1].display_name, "Sofa")
        import hashlib
        self.assertEqual(back.files[0].crc, hashlib.md5(lot).hexdigest(), "a new file's Crc is its MD5")
        self.assertEqual(back.files[0].guid, back.files[0].crc)
        self.assertEqual(back.trailing, 0)
        # The same input always gives the same bytes.
        again = os.path.join(self.tmp, "again.sims2pack")
        sims2pack.write(again, pack)
        with open(path, "rb") as a, open(again, "rb") as b:
            self.assertEqual(a.read(), b.read())

    def test_odd_text_survives(self):
        pkg = pkg_bytes(self, "x.package")
        text = "Ends ]]> mid-way, & has <tags> and \u00e9\u00e8 \U0001F3E0 too\nnext line"
        path = os.path.join(self.tmp, "odd.sims2pack")
        sims2pack.write(path, Pack("Lot", [PackedFile("Caf\u00e9 & bar.sims", "Lot", pkg, description=text,
                                                      display_name="<b>")]))
        [f] = sims2pack.read(path).files
        self.assertEqual((f.name, f.description, f.display_name), ("Caf\u00e9 & bar.sims", text, "<b>"))

    def test_the_short_layout_other_tools_write_is_read(self):
        # As in a lot repacked by another tool: no ArchiveVersion, CodeVersion, Identifiers or DisplayName.
        pkg = pkg_bytes(self, "lot.package")
        xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<Sims2Package type="Lot">\n'
               '  <GameVersion>2141707388.153.1</GameVersion>\n  <PackagedFile>\n'
               f'    <Name>lotSegmentForUpload.sims</Name>\n    <Length>{len(pkg)}</Length>\n    <Type>Lot</Type>\n'
               f'    <Crc>{CRC}</Crc>\n    <Offset>0</Offset>\n    <Description><![CDATA[]]></Description>\n'
               '  </PackagedFile>\n</Sims2Package>')
        pack = sims2pack.read(self.put(raw_pack(xml, pkg)))
        self.assertEqual((pack.archive_version, pack.code_version), (None, None))
        [f] = pack.files
        self.assertEqual((f.crc, f.guid, f.version, f.display_name), (CRC, None, None, None))
        out = os.path.join(self.tmp, "normal.sims2pack")
        sims2pack.write(out, pack)          # written in the game's own layout
        [g] = sims2pack.read(out).files
        self.assertEqual((g.crc, g.guid, g.version, g.read()), (CRC, CRC, "0", pkg))

    def test_unknown_elements_are_kept(self):
        pkg = pkg_bytes(self, "lot.package")
        ext = "<Sims2CommuniytExt><Title>House</Title></Sims2CommuniytExt>"
        xml = (f'<Sims2Package type="Lot"><GameVersion>1</GameVersion>'
               f'{entry("a.sims", len(pkg), 0)[:-len("</PackagedFile>")]}{ext}</PackagedFile><Note>hi</Note>'
               '</Sims2Package>')
        pack = sims2pack.read(self.put(raw_pack(xml, pkg)))
        self.assertEqual(pack.files[0].extra, [ext])
        self.assertEqual(pack.extra, ["<Note>hi</Note>"])
        out = os.path.join(self.tmp, "kept.sims2pack")
        sims2pack.write(out, pack)
        back = sims2pack.read(out)
        self.assertEqual((back.files[0].extra, back.extra), ([ext], ["<Note>hi</Note>"]))

    def test_files_out_of_order_and_bytes_after_the_last_are_fine(self):
        a, b = pkg_bytes(self, "a.package", 1), pkg_bytes(self, "b.package", 2)
        xml = f'<Sims2Package type="Lot">{entry("b.sims", len(b), len(a))}{entry("a.sims", len(a), 0)}</Sims2Package>'
        pack = sims2pack.read(self.put(raw_pack(xml, a + b + b"\0" * 7)))
        self.assertEqual([f.read() for f in pack.files], [b, a])
        self.assertEqual(pack.trailing, 7)

    def test_reading_shares_the_file_and_notices_a_change(self):
        pkg = pkg_bytes(self, "x.package")
        path = self.put(game_layout(pkg))
        pack = sims2pack.read(path)
        with open(path, "ab") as f:
            f.write(b"more")
        with self.assertRaises(Damaged):
            pack.files[0].read()

    # ---- Each kind of damage ----

    def test_not_a_sims2pack(self):
        self.assertIn("isn't a Sims2Pack", self.damaged(b"PK\x03\x04 a zip file, not a pack" * 3))
        self.damaged(b"")
        self.damaged(sims2pack.MAGIC + b"\x01")       # cut off inside the header

    def test_cut_off(self):
        good = game_layout(pkg_bytes(self, "x.package"))
        for keep in (30, 200, len(good) - 400, len(good) - 1):
            self.damaged(good[:keep])

    def test_wrong_lengths(self):
        pkg = pkg_bytes(self, "x.package")
        good = game_layout(pkg)
        bad_head = bytearray(good)
        struct.pack_into("<i", bad_head, 18, -5)
        self.damaged(bytes(bad_head))
        struct.pack_into("<i", bad_head, 18, len(good) + 10)
        self.damaged(bytes(bad_head))
        struct.pack_into("<i", bad_head, 18, 40)                  # the description cut in the middle
        self.damaged(bytes(bad_head))
        length = f"<Length>{len(pkg)}<".encode()
        self.assertIn("runs past the end", self.damaged(edit(good, length, f"<Length>{len(pkg) + 1}<".encode())))
        self.assertIn("isn't a whole package", self.damaged(edit(good, length, b"<Length>50<")))
        self.damaged(edit(good, b"<Offset>0<", b"<Offset>5<"))   # runs past the end, and no longer a package
        for bad in (b"<Length>-1<", b"<Length>abc<", b"<Length>99999999999<", b"<Length><"):
            self.assertIn("isn't a number", self.damaged(edit(good, length, bad)))

    def test_overlapping_files(self):
        pkg = pkg_bytes(self, "x.package")
        xml = f'<Sims2Package type="Lot">{entry("a.sims", len(pkg), 0)}{entry("b.sims", len(pkg), 0)}</Sims2Package>'
        self.assertIn("overlaps", self.damaged(raw_pack(xml, pkg)))

    def test_junk_xml(self):
        pkg = pkg_bytes(self, "x.package")
        for xml in ("<Sims2Package type='Lot'><PackagedFile>", "not xml at all", "<Other/>", "",
                    '<Sims2Package type="Lot"><GameVersion><b>x</b></GameVersion></Sims2Package>',
                    '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><Sims2Package type="Lot"/>'):
            self.damaged(raw_pack(xml, pkg))
        self.damaged(raw_pack(b"<Sims2Package type='Lot'>\xff\xfe</Sims2Package>", pkg))

    def test_missing_fields(self):
        pkg = pkg_bytes(self, "x.package")
        full = entry("a.sims", len(pkg), 0)
        for tag in ("Name", "Length", "Type", "Offset"):
            cut = full.replace(full[full.index(f"<{tag}>"):full.index(f"</{tag}>") + len(tag) + 3], "")
            self.assertIn(f"no {tag}", self.damaged(raw_pack(f'<Sims2Package type="Lot">{cut}</Sims2Package>', pkg)))

    def test_names_that_arent_plain_file_names(self):
        pkg = pkg_bytes(self, "x.package")
        for name in ("..\\evil.package", "../evil.package", "C:\\Windows\\x.package", "sub/x.package", "con.package",
                     "", " lead.package", "trail.package.", "a" * 300, "tab\there", "x?.package"):
            xml = f'<Sims2Package type="Lot">{entry(name.replace("&", "&amp;"), len(pkg), 0)}</Sims2Package>'
            self.damaged(raw_pack(xml, pkg))
        xml = f'<Sims2Package type="Lot">{entry("A.sims", len(pkg), 0)}{entry("a.SIMS", len(pkg), len(pkg))}</Sims2Package>'
        self.assertIn("same name", self.damaged(raw_pack(xml, pkg + pkg)))

    def test_a_packed_file_that_isnt_a_package(self):
        body = b"JUNK" + b"\0" * 200
        xml = f'<Sims2Package type="Lot">{entry("a.sims", len(body), 0)}</Sims2Package>'
        self.assertIn("isn't a whole package", self.damaged(raw_pack(xml, body)))

    def test_too_many_files(self):
        pkg = pkg_bytes(self, "x.package")
        many = "".join(entry(f"f{i}.sims", len(pkg), 0) for i in range(sims2pack.MAX_FILES + 1))
        self.damaged(raw_pack(f'<Sims2Package type="Lot">{many}</Sims2Package>', pkg), why="limit")

    def test_a_description_too_big(self):
        huge = "x" * (sims2pack.MAX_MANIFEST + 10)
        self.damaged(raw_pack(f'<Sims2Package type="Lot"><Note>{huge}</Note></Sims2Package>'), why="limit")
        long_text = "y" * (sims2pack.MAX_TEXT + 1)
        pkg = pkg_bytes(self, "x.package")
        xml = f'<Sims2Package type="Lot">{entry("a.sims", len(pkg), 0).replace("<![CDATA[]]>", long_text)}</Sims2Package>'
        self.assertIn("too long", self.damaged(raw_pack(xml, pkg)))

    # ---- Writing ----

    def test_write_refuses_what_it_cant_write(self):
        pkg = pkg_bytes(self, "x.package")
        out = os.path.join(self.tmp, "w.sims2pack")
        bad = [Pack("Lot", []),
               Pack("Lot", [PackedFile("..\\x.sims", "Lot", pkg)]),
               Pack("Lot", [PackedFile("a.sims", "Lot", pkg), PackedFile("A.SIMS", "Lot", pkg)]),
               Pack("Lot", [PackedFile("a.sims", "Lot", b"not a package")]),
               Pack("Lot", [PackedFile("a.sims", "", pkg)]),
               Pack('Lot" evil="1', [PackedFile("a.sims", "Lot", pkg)]),
               Pack("Lot", [PackedFile("a.sims", "Lot", pkg, crc="xyz")]),
               Pack("Lot", [PackedFile("a.sims", "Lot", pkg, description="bell \x07")]),
               Pack("Lot", [PackedFile(f"f{i}.sims", "Lot", pkg) for i in range(sims2pack.MAX_FILES + 1)])]
        for pack in bad:
            with self.assertRaises(ValueError):
                sims2pack.write(out, pack)
        self.assertEqual(os.listdir(self.tmp), ["pkgs"], "nothing written, no temporary file left")

    def test_write_replaces_a_file_whole_and_leaves_no_temporary_file(self):
        pkg = pkg_bytes(self, "x.package")
        out = self.put(b"an older pack", "w.sims2pack")
        sims2pack.write(out, Pack("Lot", [PackedFile("a.sims", "Lot", pkg)]))
        self.assertEqual(sims2pack.read(out).files[0].read(), pkg)
        self.assertFalse([n for n in os.listdir(self.tmp) if n.endswith(safefile.TEMP)])

    def test_a_failed_rename_leaves_the_old_file(self):
        pkg = pkg_bytes(self, "x.package")
        out = self.put(b"the old pack", "w.sims2pack")
        real = os.replace

        def refuse(src, dst):
            raise OSError("in use")
        os.replace = refuse
        try:
            with self.assertRaises(OSError):
                sims2pack.write(out, Pack("Lot", [PackedFile("a.sims", "Lot", pkg)]))
        finally:
            os.replace = real
        with open(out, "rb") as f:
            self.assertEqual(f.read(), b"the old pack")
        self.assertFalse([n for n in os.listdir(self.tmp) if n.endswith(safefile.TEMP)])

    # ---- Random damage ----

    def test_random_damage_always_gives_damaged_quickly(self):
        a, b = pkg_bytes(self, "a.package", 4), pkg_bytes(self, "b.package", 2)
        src = os.path.join(self.tmp, "good.sims2pack")
        sims2pack.write(src, Pack("Lot", [PackedFile("lotSegmentForUpload.sims", "Lot", a, description="A house"),
                                          PackedFile("cc.package", "Object", b)]))
        with open(src, "rb") as f:
            good = f.read()
        start = struct.unpack_from("<i", good, 18)[0]
        rng = random.Random(20261213)
        counts = {"damaged": 0, "read": 0}
        kinds = ("cut", "flip", "junk", "offset", "digits", "insert")
        cases = 0
        for kind in kinds:
            for _ in range(60):
                data = bytearray(good)
                if kind == "cut":
                    data = data[:rng.randrange(len(good))]
                elif kind == "flip":
                    for _ in range(rng.randint(1, 6)):
                        data[rng.randrange(len(data))] ^= 1 << rng.randrange(8)
                elif kind == "junk":
                    data = bytearray(rng.randbytes(rng.randrange(0, 3000)))
                    if rng.random() < 0.5:
                        data[:22] = good[:22]
                elif kind == "offset":
                    struct.pack_into("<i", data, 18, rng.choice([0, 21, 22, start - 1, start + 1, len(good),
                                                                 rng.randrange(-2 ** 31, 2 ** 31)]))
                elif kind == "digits":   # a number in the description changed
                    xml = data[22:start]
                    spots = [i for i, c in enumerate(xml) if 48 <= c <= 57]
                    i = 22 + rng.choice(spots)
                    data[i:i + 1] = rng.choice([b"9", b"0", b"99999", b"-", b"", b"x"])
                else:   # junk put into the description
                    i = rng.randrange(22, start)
                    data[i:i] = rng.randbytes(rng.randint(1, 30))
                path = self.put(bytes(data), "fuzz.sims2pack")
                began = time.perf_counter()
                try:
                    pack = sims2pack.read(path)
                    for f in pack.files:
                        f.read()
                    counts["read"] += 1
                    # Cut off or pure junk must never read as a whole pack.
                    self.assertNotIn(kind, ("cut", "junk"), f"a {kind} pack was read")
                except Damaged:
                    counts["damaged"] += 1
                except Exception as e:   # noqa: BLE001 - the point of the test
                    self.fail(f"{kind}: {type(e).__name__}: {e}")
                self.assertLess(time.perf_counter() - began, 1.0, f"{kind} took too long")
                cases += 1
        self.assertGreaterEqual(cases, 300)
        self.assertGreater(counts["damaged"], 200, counts)

    def test_cut_and_junk_are_never_read_as_whole(self):
        good = game_layout(pkg_bytes(self, "x.package"))
        rng = random.Random(7)
        for _ in range(50):
            with self.assertRaises(Damaged):
                sims2pack.read(self.put(good[:rng.randrange(len(good))]))
            with self.assertRaises(Damaged):
                sims2pack.read(self.put(rng.randbytes(rng.randrange(0, 4000))))


@unittest.skipUnless(os.environ.get("S2T_SIMS2PACK_SAMPLES"), "set S2T_SIMS2PACK_SAMPLES to a folder of real packs")
class RealPacks(unittest.TestCase):
    """Every .sims2pack under the folder reads, its packages open, and one in the game's own layout is written back
    byte for byte."""

    def test_real_packs(self):
        found = []
        for d, _, names in os.walk(os.environ["S2T_SIMS2PACK_SAMPLES"]):
            found += [os.path.join(d, n) for n in names if n.lower().endswith(".sims2pack")]
        self.assertTrue(found, "no .sims2pack files in the folder")
        with tempfile.TemporaryDirectory() as tmp:
            for path in found:
                with self.subTest(os.path.basename(path)):
                    pack = sims2pack.read(path)
                    for f in pack.files:
                        dbpf.Package(None, raw=f.read())
                    out = os.path.join(tmp, "out.sims2pack")
                    sims2pack.write(out, pack)
                    if pack.archive_version is not None and pack.code_version is not None:
                        with open(path, "rb") as a, open(out, "rb") as b:
                            self.assertEqual(a.read(), b.read())


if __name__ == "__main__":
    unittest.main()
