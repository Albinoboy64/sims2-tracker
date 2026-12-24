"""v6.30: the custom content checker, on a fake Downloads folder of fake mods (built like real ones:
the hashes and layouts were checked on custom content downloaded from ModTheSims, 2026-12-01)."""
import http.client
import json
import os
import struct
import time
import unittest
from unittest import mock

from helpers import TempCase, T, bhav, objd, package, wait_for

import cc
import ccscan
import face3d
import server



def s7(text):
    b = text.encode("latin1")
    return bytes([len(b)]) + b


def txmt(name, texture):
    """A material (RCOL with one cMaterialDefinition block) whose base texture is `texture`."""
    body = s7("cMaterialDefinition") + struct.pack("<II", 0x49596978, 11) + s7("cSGResource") + struct.pack("<II", 0, 2) + s7(name)
    body += s7("desc") + s7("StandardMaterial") + struct.pack("<I", 2)
    body += s7("stdMatBaseTextureName") + s7(texture) + s7("stdMatDiffCoef") + s7("1,1,1,1")
    return struct.pack("<I", 0) + struct.pack("<II", 1, 0x49596978) + body + struct.pack("<I", 0)


def txtr(name, w, h):
    return (struct.pack("<I", 0) + struct.pack("<II", 1, 0x1C4A276C) + s7("cImageData") + struct.pack("<II", 0x1C4A276C, 9)
            + s7("cSGResource") + struct.pack("<II", 0, 2) + s7(name) + struct.pack("<iiII", w, h, 1, 1) + bytes(32))


def shpe(name, parts, ver=8):
    """A shape (RCOL with one cShape block) laid out like the game's own: each part names its material."""
    body = s7("cShape") + struct.pack("<II", 0xFC6EB1F7, ver) + s7("cSGResource") + struct.pack("<II", 0, 2) + s7(name)
    body += s7("cReferentNode") + struct.pack("<II", 0, 1) + s7("cObjectGraphNode") + struct.pack("<II", 0, 4)
    body += struct.pack("<I", 1) + b"\x01\x00" + struct.pack("<I", 0) + s7("")          # one extension, no file name
    if ver != 6:
        body += struct.pack("<II", 1, 0)                                                    # one level of detail
    body += struct.pack("<I", 1) + (struct.pack("<IB", 0, 1) + s7(name + "_gmnd") if ver >= 8 else bytes(10))
    body += struct.pack("<I", len(parts)) + b"".join(s7(sub) + s7(mat) + bytes(9) for sub, mat in parts)
    return struct.pack("<I", 0) + struct.pack("<II", 1, 0xFC6EB1F7) + body


def cpf(fields):
    d = bytearray(b"\xe0\x50\xe7\xcb") + struct.pack("<HI", 2, len(fields))
    for k, v in fields.items():
        d += struct.pack("<II", 0x0B8BEA18, len(k)) + k.encode() + struct.pack("<I", len(v)) + v.encode()
    return bytes(d)


class FakeGame:
    """The game's own resources, without reading an install."""
    def __init__(self, have=(), behaviour=(), scene=()):
        self.loose2 = {(t << 32) | i for t, i in have} | {(t << 32) | i for t, g, i in scene}
        self.behaviour = {(t << 64) | (g << 32) | i for t, g, i in behaviour}
        self.scene = {(t << 64) | (g << 32) | i for t, g, i in scene}

    def replaces(self, t, g, i):
        return ((t << 64) | (g << 32) | i) in self.scene

    def has(self, t, i):
        return ((t << 32) | i) in self.loose2

    def changes(self, t, g, i):
        return ((t << 64) | (g << 32) | i) in self.behaviour


class HashTests(unittest.TestCase):
    def test_names_become_ids_like_the_game(self):
        # a texture from a ModTheSims download: name -> (instance, second instance) as stored in the file
        name = "marrick-food-pepphotpocket[56178241-83d1-47f3-b0eb-1499babf48ea]-foodcookhotdog-cooked"
        g, i, i2 = ccscan.name_key("##0x1C050000!" + name, T["TXTR"])
        self.assertEqual((g, i, i2), (0x1C050000, 0xFFE8C672, 0x304EE689))
        self.assertEqual(ccscan.name_key(name + "_txtr", T["TXTR"])[1:], (0xFFE8C672, 0x304EE689))   # suffix already there

    def test_shape_materials(self):
        for ver in (6, 7, 8):
            d = shpe("hair_shpe", [("hair", "##0x1c050000!afhairbob_brown"), ("alpha", "afhairbob_alpha")], ver)
            self.assertEqual(ccscan.shape_materials(d), ["##0x1c050000!afhairbob_brown", "afhairbob_alpha"], ver)
        with self.assertRaises((ValueError, IndexError, struct.error)):
            ccscan.shape_materials(shpe("x", [("a", "b")])[:-12])                           # cut short

    def test_materials_the_game_makes_itself_arent_counted(self):
        r = ccscan.RUNTIME_MATERIAL.search
        self.assertTrue(r("n004_lot2!roofmaterial") and r("mirrorboundingboxmaterial") and r("file19material"))
        self.assertFalse(r("##0x1c050000!afhairbob_brown") or r("afhairbob_alpha"))

    def test_readers(self):
        self.assertEqual(ccscan.material_textures(txmt("red_sofa_txmt", "##0x1c050000!red_sofa-base")), ["##0x1c050000!red_sofa-base"])
        self.assertEqual(ccscan.texture_size(txtr("big_txtr", 2048, 1024)), (2048, 1024))
        self.assertEqual(ccscan.property_set(cpf({"modelName": "sofa", "name": "sofa_red"})), {"modelName": "sofa", "name": "sofa_red"})
        self.assertEqual(ccscan.property_set(b'<cGZPropertySetString><AnyString key="modelName" type="0x0b8bea18">chair</AnyString></cGZPropertySetString>'),
                         {"modelName": "chair"})
        idr = struct.pack("<III", 0, 2, 1) + struct.pack("<4I", T["CRES"], 0x1C050000, 0xFF000001, 0x22)
        self.assertEqual(ccscan.idr_refs(idr), [(T["CRES"], 0x1C050000, 0xFF000001, 0x22)])


class ScanTests(TempCase):
    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.tmp, "Downloads")
        os.makedirs(self.dl)

    def put(self, rel, resources):
        path = os.path.join(self.dl, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return package(path, resources)

    def write(self, rel, data):
        path = os.path.join(self.dl, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)

    def kinds(self, rep):
        return sorted((f["kind"], tuple(f["files"])) for f in rep["findings"])

    def test_no_downloads_folder(self):
        rep = ccscan.scan(os.path.join(self.tmp, "none"), FakeGame())
        self.assertEqual((rep["exists"], rep["findings"]), (False, []))

    def test_files_the_game_cant_use(self):
        self.write("house.sims2pack", b"<?xml?>")
        self.write("hair.zip", b"PK\x03\x04")
        self.write("fix\\d3d9.dll", b"MZ")
        self.write("old.package.bak", b"DBPF")
        self.write("notes.txt", b"from modthesims")      # harmless
        head = bytearray(96); head[:4] = b"DBPF"; struct.pack_into("<II", head, 4, 2, 0)
        self.write("sims3.package", bytes(head))
        self.write("empty.package", b"")
        self.write("junk.package", b"hello")
        good = self.put("good.package", [(T["BHAV"], 0x7FD46CD0, 0x1001, bhav("Fix"), False)])
        with open(good, "rb") as f:
            raw = f.read()
        self.write("cut.package", raw[:100])
        rep = ccscan.scan(self.dl, FakeGame())
        k = {kind for kind, _ in self.kinds(rep)}
        self.assertTrue({"sims2pack", "archive", "program", "off", "wrong_game", "broken"} <= k)
        self.assertEqual(sorted(f["files"][0] for f in rep["findings"] if f["kind"] == "broken"), ["cut.package", "empty.package", "junk.package"])
        self.assertEqual(rep["counts"]["problem"], 7)

    def test_a_file_windows_cant_read_is_listed_and_the_rest_checked(self):
        """In 8.58 one locked file ended the whole check: `why` was both the helper's name and a variable's in scan()."""
        for f in ("a.package", "locked.package", "z.package"):
            self.put(f, [(T["BHAV"], 0x7FD46CD0, 0x1001, bhav("Fix"), False)])
        real = ccscan.read_package

        def read(path, *a, **k):
            if os.path.basename(path) == "locked.package":
                raise PermissionError(13, "Permission denied", path)
            return real(path, *a, **k)
        with mock.patch.object(ccscan, "read_package", read):
            rep = ccscan.scan(self.dl, FakeGame())
        self.assertEqual([f for f in rep["findings"] if f["kind"] == "broken"], [], "(621) it may be a good file")
        [broken] = [f for f in rep["findings"] if f["kind"] == "unread"]
        self.assertEqual(broken["files"], ["locked.package"])
        self.assertIn("Windows couldn't read it (Windows refused access to it), so it wasn't checked.", json.dumps(broken))
        self.assertEqual(rep["packages"], 3)

    def test_mods_that_clash_and_which_wins(self):
        self.put("a\\faster school.package", [(T["BHAV"], 0x7F17E3A4, 0x202C, bhav("Wants Satisfy"), False),
                                               (T["BCON"], 0x7F17E3A4, 0x2002, bhav("Tuning - Class Generals", b"\x48"), False)])
        self.put("b\\shorter school.package", [(T["BHAV"], 0x7F17E3A4, 0x202C, bhav("Wants Satisfy"), False),
                                                (T["BCON"], 0x7F17E3A4, 0x2002, bhav("Tuning - Class Generals", b"\x24"), True)])
        rep = ccscan.scan(self.dl, FakeGame(behaviour=[(T["BHAV"], 0x7F17E3A4, 0x202C)]))
        c = [f for f in rep["findings"] if f["kind"] == "conflict"]
        self.assertEqual(len(c), 1)
        self.assertIn("works: b\\shorter school.package, which the game reads last", c[0]["detail"])
        self.assertEqual(c[0]["items"], ["BCON “Tuning - Class Generals” (group 7F17E3A4, 2002)"])
        self.assertIn("1 more part is changed the same way", c[0]["detail"])
        self.assertEqual(sorted(f["files"][0] for f in rep["findings"] if f["kind"] == "global_mod"), ["a\\faster school.package", "b\\shorter school.package"])

    def test_the_same_change_twice_is_only_a_note(self):
        for n in ("x.package", "y.package"):
            self.put(n, [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("Same"), False)])
        rep = ccscan.scan(self.dl, FakeGame())
        self.assertEqual(self.kinds(rep), [("same_file", ("x.package", "y.package"))])   # identical files: one note covers it
        self.put("z.package", [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("Same"), False), (T["BHAV"], 0x7FD46CD0, 0x11, bhav("Other"), False)])
        rep = ccscan.scan(self.dl, FakeGame())
        self.assertIn(("same_change", ("x.package", "y.package", "z.package")), self.kinds(rep))

    def test_objects_that_share_an_id(self):
        self.put("chair.package", [(T["OBJD"], 0xFFFFFFFF, 0x41A8, objd("Chair", 0x52A19D73), False)])
        self.put("table.package", [(T["OBJD"], 0xFFFFFFFF, 0x41A8, objd("Table", 0x52A19D73), False)])
        rep = ccscan.scan(self.dl, FakeGame())
        g = [f for f in rep["findings"] if f["kind"] == "guid"]
        self.assertEqual((len(g), g[0]["items"]), (1, ["ID 52A19D73 (Chair, Table)"]))

    def test_missing_meshes_and_textures(self):
        self.put("sofa recolour.package", [(T["MMAT"], 0x1C050000, 0x5001, cpf({"modelName": "##0x1c050000!sofa_by_someone", "name": "sofa_by_someone_red"}), False)])
        _, ti, ti2 = ccscan.name_key("##0x1c050000!lamp-base", T["TXTR"])
        self.put("lamp.package", [(T["TXMT"], 0x1C050000, 0xFF000010, txmt("lamp_txmt", "##0x1c050000!lamp-base"), True),
                                  (T["TXMT"], 0x1C050000, 0xFF000011, txmt("lamp2_txmt", "##0x1c050000!lamp-shade"), False),
                                  (T["TXTR"], 0x1C050000, ti, txtr("lamp-base_txtr", 4096, 4096), False)])
        _, si, _ = ccscan.name_key("sofa_by_someone", T["CRES"])
        rep = ccscan.scan(self.dl, FakeGame())
        by = {f["kind"]: f for f in rep["findings"]}
        self.assertEqual(by["missing_mesh"]["files"], ["sofa recolour.package"])
        self.assertEqual(by["missing_texture"]["items"], ["material “sofa_by_someone_red”"])   # the recolour's own material
        lamp = [f for f in rep["findings"] if f["kind"] == "missing_texture" and f["files"] == ["lamp.package"]]
        self.assertEqual(lamp[0]["items"], ["texture “lamp-shade”"])                         # lamp-base is in the same file
        self.assertIn("4096×4096", by["big_texture"]["detail"])
        # once the mesh is installed (in the game, here), the recolour is fine
        rep = ccscan.scan(self.dl, FakeGame(have=[(T["CRES"], si)]))
        self.assertNotIn("missing_mesh", {f["kind"] for f in rep["findings"]})

    def test_no_game_found_means_nothing_is_called_missing(self):
        """Audit P9: with the install not found, every recolour of a game mesh was called a problem."""
        self.put("sofa recolour.package", [(T["MMAT"], 0x1C050000, 0x5001, cpf({"modelName": "##0x1c050000!sofa_by_someone", "name": "sofa_by_someone_red"}), False)])
        game = ccscan.GameIndex(lambda: []).ready()
        self.assertIs(game.found, False)
        rep = ccscan.scan(self.dl, game)
        kinds = {f["kind"] for f in rep["findings"]}
        self.assertNotIn("missing_mesh", kinds)
        self.assertNotIn("missing_texture", kinds)
        note = [f for f in rep["findings"] if f["kind"] == "no_game"][0]
        self.assertEqual((note["level"], note["files"]), ("note", []))
        self.assertIn("couldn't find where The Sims 2 is installed", note["detail"])

    def test_a_damaged_texture_size_reserves_nothing(self):
        """Audit P9: a header saying 16,777,216 x 16 made the item view reserve 1 GB before reading a block."""
        def texture(w, h, data):
            return (struct.pack("<I", 0) + struct.pack("<II", 1, 0x1C4A276C) + s7("cImageData") + struct.pack("<II", 0x1C4A276C, 9)
                    + s7("cSGResource") + struct.pack("<II", 0, 2) + s7("t") + struct.pack("<4I", w, h, 4, 1) + bytes(12) + s7("")
                    + struct.pack("<I", 1) + b"\x00" + struct.pack("<I", len(data)) + data)
        real, sizes = face3d.dxt_decode, []
        face3d.dxt_decode = lambda data, w, h, fmt: (sizes.append(w * h), real(data, w, h, fmt))[1]
        try:
            for w, h in ((16_777_216, 16), (4_194_304, 16), (0xFFFFFFFF, 0xFFFFFFFF), (0, 16), (8192, 16)):
                self.assertIsNone(ccscan.texture_picture(texture(w, h, bytes(64))), (w, h))
            self.assertIsNotNone(ccscan.texture_picture(texture(4, 4, bytes(8))), "a real small one still draws")
        finally:
            face3d.dxt_decode = real
        self.assertEqual(sizes, [16], "only the real one was decoded")

    def test_a_part_listed_many_times_isnt_read_over_and_over(self):
        """Audit P9: a part listed 300 times over 5 MB read 1.5 GB."""
        got = []

        def read(o, n):
            got.append(n)
            return bytes(n)
        big = 5 << 20
        many = [(T["BHAV"], 1, 2, 0, 1000 + k, big, 0) for k in range(300)]
        self.assertEqual(ccscan._twice(read, 1 << 30, many)[0][4], False)
        self.assertEqual(sum(got), 0, "too many copies: counted as differing without reading")
        sizes = [(T["BHAV"], 1, 2, 0, 0, 10, 0), (T["BHAV"], 1, 2, 0, 100, 20, 0)]
        self.assertEqual(ccscan._twice(read, 1000, sizes)[0][4], False)
        self.assertEqual(sum(got), 0, "different sizes differ without reading")
        three = [(T["BHAV"], 1, 2, 0, 0, 10, 0), (T["BHAV"], 1, 2, 0, 10, 10, 0), (T["BHAV"], 1, 2, 0, 20, 10, 0)]
        self.assertEqual(ccscan._twice(read, 1000, three)[0][4], True)
        self.assertEqual(sum(got), 30, "the same bytes: every copy read once")
        got.clear()
        data = bytes(10) + b"x" * 10 + bytes(10)
        self.assertEqual(ccscan._twice(lambda o, n: (got.append(n), data[o:o + n])[1], 1000, three)[0][4], False)
        self.assertEqual(sum(got), 20, "stopped at the first copy that differs")

    def test_one_place_listed_under_many_keys_isnt_read_for_minutes(self):
        """(audit 20 Dec) 400 keys all pointing at one 1 MB place read 400 MB; a crafted file could take minutes."""
        import struct
        big = 1 << 20
        head = bytearray(96)
        head[:4] = b"DBPF"
        struct.pack_into("<II", head, 4, 1, 1)
        struct.pack_into("<2I", head, 0x24, 400, 96 + big)
        struct.pack_into("<I", head, 0x3C, 1)
        index = b"".join(struct.pack("<5I", T["BHAV"], 1, k, 96, big) for k in range(400))
        self.write("many.package", bytes(head) + bhav("Same").ljust(big, b"\0") + index)
        self.assertEqual(ccscan.read_package(os.path.join(self.dl, "many.package"))["state"], "too_big")

    def test_a_shape_whose_material_is_missing(self):
        _, mi, mi2 = ccscan.name_key("##0x1c050000!dress_red", T["TXMT"])
        self.put("dress.package", [(T["SHPE"], 0x1C050000, 0xFF000020, shpe("dress_shpe", [("body", "##0x1c050000!dress_red"),
                                                                                             ("trim", "##0x1c050000!dress_trim"),
                                                                                             ("roof", "n001_lot3!roofmaterial")]), True),
                                   (T["TXMT"], 0x1C050000, mi, txmt("dress_red_txmt", "dress_red"), False)])
        _, ti, _ = ccscan.name_key("dress_red", T["TXTR"])
        rep = ccscan.scan(self.dl, FakeGame(have=[(T["TXTR"], ti)]))
        miss = [f for f in rep["findings"] if f["kind"] == "missing_texture"]
        self.assertEqual(miss[0]["items"], ["material “dress_trim” for shape “dress_shpe”"])   # dress_red is in the file; the roof is the game's own
        self.assertEqual(miss[0]["level"], "note")

    def test_why_one_clashing_mod_wins(self):
        self.put("zz_mine\\tuning.package", [(T["BCON"], 0x7F17E3A4, 0x2002, bhav("Tuning", b"\x24"), False)])
        self.put("Hacks\\tuning.package", [(T["BCON"], 0x7F17E3A4, 0x2002, bhav("Tuning", b"\x48"), False)])
        rep = ccscan.scan(self.dl, FakeGame())
        c = [f for f in rep["findings"] if f["kind"] == "conflict"][0]
        self.assertEqual(c["order"], ["Hacks\\tuning.package", "zz_mine\\tuning.package"])
        self.assertIn("each folder counts at its own name's place", c["why"])
        self.assertIn("zz_mine\\tuning.package comes after Hacks\\tuning.package", c["why"])
        self.assertIn("Load last", c["how"])   # 7.40: the tracker renames it (z_), the player no longer has to

    def test_a_part_listed_twice_in_one_file(self):
        """G8 follow-up 1: the game uses the first copy (in a small package), so the scan does too."""
        key = (T["BCON"], 0x7F17E3A4, 0x2002)
        first, second = bhav("Tuning", b"\x24"), bhav("Tuning", b"\x48")
        self.put("a.package", [(*key, first, False), (*key, second, False)])
        self.put("b.package", [(*key, first, False)])
        self.put("same.package", [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("Same"), False)] * 2)
        rep = ccscan.scan(self.dl, FakeGame())
        tw = {f["files"][0]: f for f in rep["findings"] if f["kind"] == "twice_inside"}
        self.assertEqual((tw["a.package"]["level"], tw["same.package"]["level"]), ("note", "info"))
        self.assertIn("lists 1 part twice, with different contents. The game uses only the first copy", tw["a.package"]["detail"])
        self.assertEqual(tw["a.package"]["items"], ["BCON (group 7F17E3A4, 2002)"])
        self.assertIn("exactly the same both times", tw["same.package"]["detail"])
        kinds = self.kinds(rep)
        self.assertIn(("same_change", ("a.package", "b.package")), kinds)   # the first copy is the one compared
        self.assertNotIn("conflict", {k for k, _ in kinds})
        # 64 entries or more, with over 32 in that type and group: the game's sort can put either copy first
        self.put("big.package", [(*key, first, False), (*key, second, False)]
                 + [(key[0], key[1], 0x3000 + n, bhav("Other"), False) for n in range(40)]
                 + [(T["BHAV"], 0x7FD46CD0, 0x4000 + n, bhav("Other"), False) for n in range(30)])
        rep = ccscan.scan(self.dl, FakeGame())
        big = [f for f in rep["findings"] if f["kind"] == "twice_inside" and f["files"] == ["big.package"]][0]
        self.assertIn("usually the first, but in a file this big it can be either", big["detail"])

    def test_a_downloads_folder_on_a_drive_not_listed_in_name_order(self):
        self.put("x\\tuning.package", [(T["BCON"], 0x7F17E3A4, 0x2002, bhav("Tuning", b"\x24"), False)])
        self.put("y\\tuning.package", [(T["BCON"], 0x7F17E3A4, 0x2002, bhav("Tuning", b"\x48"), False)])
        rep = ccscan.scan(self.dl, FakeGame())
        self.assertEqual(rep["drive"], "NTFS")   # (the test folder is on this PC's own drive)
        self.assertNotIn("unsorted_drive", {f["kind"] for f in rep["findings"]})
        old = ccscan.drive_format
        ccscan.drive_format = lambda folder: "FAT32"
        try:
            rep = ccscan.scan(self.dl, FakeGame())
        finally:
            ccscan.drive_format = old
        note = [f for f in rep["findings"] if f["kind"] == "unsorted_drive"]
        self.assertEqual((len(note), note[0]["level"], note[0]["files"]), (1, "note", []))
        self.assertIn("on a FAT32 drive", note[0]["detail"])
        c = [f for f in rep["findings"] if f["kind"] == "conflict"][0]
        self.assertIn("on a FAT32 drive, which Windows doesn't list in name order", c["why"])

    def test_replacements_of_the_game(self):
        self.put("blue sky.package", [(T["TXTR"], 0x1C050000, 0xFF0000AA, txtr("sky_txtr", 256, 256), False)])
        game = FakeGame(scene=[(T["TXTR"], 0x1C050000, 0xFF0000AA)])
        rep = ccscan.scan(self.dl, game)
        self.assertEqual(self.kinds(rep), [("replaces_game", ("blue sky.package",))])
        self.put("pink sky.package", [(T["TXTR"], 0x1C050000, 0xFF0000AA, txtr("sky_txtr", 512, 512), False)])
        rep = ccscan.scan(self.dl, game)
        self.assertIn(("replace_conflict", ("blue sky.package", "pink sky.package")), self.kinds(rep))

    def test_a_set_installed_twice_is_one_finding(self):
        for name in ("Black", "Brown", "Red"):
            data = [(T["BHAV"], 0x7FD46CD0, 0x10, bhav(name), False)]
            self.put(os.path.join("Hair", "Set", f"{name}.package"), data)
            self.put(os.path.join("Hair", "Set again", f"{name}.package"), data)
        rep = ccscan.scan(self.dl, FakeGame())
        same = [f for f in rep["findings"] if f["kind"] == "same_file"]
        self.assertEqual(len(same), 1)
        self.assertEqual(len(same[0]["files"]), 6)
        self.assertIn("installed twice", same[0]["detail"])
        self.put(os.path.join("Hair", "Set", "Blue.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("Blue"), False)])
        same = [f for f in ccscan.scan(self.dl, FakeGame())["findings"] if f["kind"] == "same_file"][0]
        self.assertEqual(sorted(same["extra"]), [os.path.join("Hair", "Set again", n) for n in ("Black.package", "Brown.package", "Red.package")],
                         "the copies in the folder that's only a repeat are the extra ones, whatever sorts first")

    def test_recolours_of_one_missing_mesh_are_one_finding(self):
        for colour in ("red", "blue"):
            self.put(f"sofa {colour}.package", [(T["MMAT"], 0x1C050000, 0x5001, cpf({"modelName": "##0x1c050000!sofa_by_someone", "name": "sofa_" + colour}), False)])
        rep = ccscan.scan(self.dl, FakeGame())
        miss = [f for f in rep["findings"] if f["kind"] == "missing_mesh"]
        self.assertEqual((len(miss), sorted(miss[0]["files"])), (1, ["sofa blue.package", "sofa red.package"]))

    def test_an_item_in_its_creators_own_group_replaces_nothing(self):
        # a real recolour (MTS 313885): its texture has a game texture's instance, but the creator's group
        self.put("recolour.package", [(T["TXTR"], 0x5F8BA5E6, 0xFF9A85EA, txtr("recolour_txtr", 256, 256), False)])
        rep = ccscan.scan(self.dl, FakeGame(scene=[(T["TXTR"], 0x1C0532FA, 0xFF9A85EA)]))
        self.assertEqual(self.kinds(rep), [])

    def test_stop(self):
        self.put("a.package", [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("A"), False)])
        with self.assertRaises(InterruptedError):
            ccscan.scan(self.dl, FakeGame(), stop=lambda: True)


class SpeedTests(ScanTests):
    """7.38: the game's own index kept in a file, and a progress bar that follows the real work."""
    def game_files(self):
        folder = os.path.join(self.tmp, "game")
        os.makedirs(folder, exist_ok=True)
        a = package(os.path.join(folder, "a.package"), [(T["BHAV"], 0x7FD46CD0, 0x1001, bhav("A"), False),
                                                         (T["TXMT"], 0x1C0532FA, 0x22, txmt("m_txmt", "t"), True)])
        return [a]

    def test_the_game_index_is_kept_and_read_again_only_when_the_game_changes(self):
        pkgs, keep = self.game_files(), os.path.join(self.tmp, "game_index.bin")
        first = ccscan.GameIndex(lambda: pkgs, cache=keep)
        self.assertGreater(first.plan(), 0, "nothing kept yet: the game's packages are read")
        first.ready()
        again = ccscan.GameIndex(lambda: pkgs, cache=keep)
        self.assertEqual(again.plan(), 0.0, "read from the file")
        again.ready()
        self.assertEqual((again.loose2, again.behaviour, again.scene), (first.loose2, first.behaviour, first.scene))
        self.assertTrue(again.changes(T["BHAV"], 0x7FD46CD0, 0x1001) and again.replaces(T["TXMT"], 0x1C0532FA, 0x22))
        package(pkgs[0], [(T["BHAV"], 0x7FD46CD0, 0x1002, bhav("B"), False)])   # a patch changes the package
        os.utime(pkgs[0], (time.time() + 5, time.time() + 5))
        patched = ccscan.GameIndex(lambda: pkgs, cache=keep)
        self.assertGreater(patched.plan(), 0)
        patched.ready()
        self.assertTrue(patched.changes(T["BHAV"], 0x7FD46CD0, 0x1002) and not patched.changes(T["BHAV"], 0x7FD46CD0, 0x1001))
        with open(keep, "r+b") as f:   # a damaged file is read again from the game, never trusted
            f.truncate(os.path.getsize(keep) - 3)
        damaged = ccscan.GameIndex(lambda: pkgs, cache=keep)
        self.assertGreater(damaged.plan(), 0)
        self.assertTrue(damaged.ready().changes(T["BHAV"], 0x7FD46CD0, 0x1002))

    def test_progress_follows_the_work_and_ends_full(self):
        big = bytes(4_000_000)
        self.put("a.package", [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("A"), False)])
        self.put("b.package", [(T["BHAV"], 0x7FD46CD0, 0x11, bhav("B") + big, False)])
        self.write("readme.txt", b"hi")
        pl = ccscan.plan(self.dl, {})
        self.assertEqual(len(pl["read"]), 2)
        seen = []
        ccscan.scan(self.dl, FakeGame(), progress=seen.append, planned=pl)
        self.assertEqual(seen[-1], 1.0)
        self.assertEqual(seen, sorted(seen), "the bar never goes back")
        kept = {}
        ccscan.scan(self.dl, FakeGame(), save=kept.update)
        again = ccscan.plan(self.dl, kept)
        self.assertEqual(again["read"], [], "nothing changed: nothing to read")
        self.assertLess(again["seconds"], pl["seconds"] / 3, "a folder the cache knows is quick, and the estimate says so")

    def test_meshes_are_read_from_their_head_with_the_same_result(self):
        """Only a mesh's links and name are needed: a big one isn't decompressed whole, and finds the same."""
        links = struct.pack("<I", 1) + struct.pack("<3I", 0x1C0532FA, 0x99, T["TXMT"])
        gmnd = links + struct.pack("<II", 1, 0x7BA3838C) + s7("cGeometryNode") + struct.pack("<II", 0x7BA3838C, 12) + s7("cSGResource") + struct.pack("<II", 0, 2) + s7("my_gmnd") + bytes(200_000)
        self.put("m.package", [(T["GMND"], 0x1C0532FA, 0x30, gmnd, True)])
        need = [f for f in ccscan.scan(self.dl, FakeGame())["findings"] if f["kind"].startswith("missing")]
        self.assertTrue(need and "my_gmnd" in json.dumps(need, ensure_ascii=False), need)


class CheckRouteTests(TempCase):
    def setUp(self):
        super().setUp()
        self.real_packages = cc.GameParts._packages
        # never read the real install in tests: a one-package stand-in (none at all means the game wasn't found)
        game_pkg = os.path.join(self.tmp, "install", "TSData", "Res", "Objects.package")
        package(game_pkg, [(T["BHAV"], 0x7F000001, 0x1, bhav("G"), False)])
        cc.GameParts._packages = staticmethod(lambda: [game_pkg])
        package(os.path.join(self.game, "Downloads", "x.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("X"), False)])
        package(os.path.join(self.game, "Downloads", "y.package"), [(T["BHAV"], 0x7FD46CD0, 0x10, bhav("Y"), False)])
        self.httpd = self.start_server()   # stopped when the test ends
        self.port = self.httpd.server_address[1]

    def tearDown(self):
        cc.GameParts._packages = self.real_packages
        super().tearDown()

    def req(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"127.0.0.1:{self.port}"}
        if body is not None:
            h["Content-Type"] = "application/json"
        c.request(method, path, body=None if body is None else json.dumps(body), headers=h)
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        return r.status, data

    def test_a_check_runs_in_the_background(self):
        self.assertEqual(self.req("GET", f"/api/ccscan?instance={self.inst}")[1]["state"], "idle")
        self.assertEqual(self.req("POST", "/api/ccscan", {"instance": self.inst})[0], 200)
        st = wait_for(lambda: (lambda s: s if s["state"] != "running" else None)(self.req("GET", f"/api/ccscan?instance={self.inst}")[1]), "the check")
        self.assertEqual(st["state"], "done")
        self.assertEqual([f["kind"] for f in st["report"]["findings"]], ["conflict"])
        # R6: the result is kept, so after a restart the page opens on it instead of checking again
        self.httpd.app.ccjobs.clear()
        code, st = self.req("GET", f"/api/ccscan?instance={self.inst}")
        self.assertEqual((st["state"], st.get("saved")), ("done", True))
        self.assertEqual([f["kind"] for f in st["report"]["findings"]], ["conflict"])
        self.assertTrue(st["finished"] >= st["started"])
        # the next check knows how long the last one took (for the time-left guess) and says how long it has run
        took = st["finished"] - st["started"]
        self.assertEqual(self.req("POST", "/api/ccscan", {"instance": self.inst})[0], 200)
        self.assertAlmostEqual(self.httpd.app.ccjobs[self.inst]["last_took"], took, delta=0.11)
        self.httpd.app.ccjobs[self.inst] = {"state": "running", "progress": 0.4, "started": time.time() - 12, "last_took": 30.0}
        st = self.req("GET", f"/api/ccscan?instance={self.inst}")[1]
        self.assertEqual((st["state"], st["last_took"]), ("running", 30.0))
        self.assertTrue(11 <= st["elapsed"] <= 20, st["elapsed"])
        self.httpd.app.ccjobs[self.inst]["state"] = "done"
        self.assertNotIn("elapsed", self.req("GET", f"/api/ccscan?instance={self.inst}")[1])

    def test_a_stopped_or_failed_check_still_shows_the_last_result(self):
        """(8.35 review C2) Stop or an error in a check again hid the last good report, and with it the Undo banner."""
        self.assertEqual(self.req("POST", "/api/ccscan", {"instance": self.inst})[0], 200)
        good = wait_for(lambda: (lambda s: s if s["state"] != "running" else None)(self.req("GET", f"/api/ccscan?instance={self.inst}")[1]), "the check")
        self.httpd.app.ccjobs[self.inst] = {"state": "stopped", "progress": 1.0, "finished": time.time()}
        st = self.req("GET", f"/api/ccscan?instance={self.inst}")[1]
        self.assertEqual((st["state"], st.get("stopped"), st["finished"]), ("done", True, good["finished"]))
        self.assertEqual([f["kind"] for f in st["report"]["findings"]], ["conflict"])
        self.httpd.app.ccjobs[self.inst] = {"state": "error", "error": "Couldn't finish the check: x. Try again.", "progress": 1.0}
        st = self.req("GET", f"/api/ccscan?instance={self.inst}")[1]
        self.assertEqual((st["state"], st.get("failed")), ("done", "Couldn't finish the check: x. Try again."))
        import healthline
        os.remove(healthline.cc_saved_path(self.data, self.inst))
        self.assertEqual(self.req("GET", f"/api/ccscan?instance={self.inst}")[1]["state"], "error", "nothing kept: the error itself")

    def test_it_says_when_downloads_changed_after_the_check(self):   # (Phase 5, P7)
        import healthline
        healthline._changed.clear()
        self.addCleanup(healthline._changed.clear)
        self.assertEqual(self.req("POST", "/api/ccscan", {"instance": self.inst})[0], 200)
        st = wait_for(lambda: (lambda s: s if s["state"] != "running" else None)(self.req("GET", f"/api/ccscan?instance={self.inst}")[1]), "the check")
        self.assertNotIn("changed_at", st)
        healthline._downloads_changed({"folder": st["folder"], "why": "changed", "at": st["finished"] + 5})
        self.assertEqual(self.req("GET", f"/api/ccscan?instance={self.inst}")[1]["changed_at"], round(st["finished"] + 5, 1))

    @unittest.skipUnless(ccscan.deep_available(), "Studio isn't part of this copy")
    def test_the_deep_check_on_click(self):
        """Studio 0.78: "Look inside every file" adds what the deep check finds, and keeps each file's answer."""
        from studio import dbpf_write as w
        from test_ccwriter import an_anim
        bad = list(an_anim())
        bad[4] = bad[4][:-6]
        with open(os.path.join(self.game, "Downloads", "z.package"), "wb") as f:
            f.write(w.package_bytes([tuple(bad)]))
        self.assertTrue(self.req("GET", f"/api/ccscan?instance={self.inst}")[1]["deep_available"])
        self.assertEqual(self.req("POST", "/api/ccscan", {"instance": self.inst, "action": "deep"})[0], 200)
        st = wait_for(lambda: (lambda s: s if s["state"] != "running" else None)(self.req("GET", f"/api/ccscan?instance={self.inst}")[1]), "the check")
        self.assertEqual(st["state"], "done")
        found = [f for f in st["report"]["findings"] if f["kind"] == "damaged_inside"]
        self.assertEqual([f["files"] for f in found], [["z.package"]])
        self.assertEqual(st["report"]["deep"], {"files": 3, "found": 1})
        with open(os.path.join(self.data, f"ccdeep_cache-{self.inst}.json"), encoding="utf-8") as f:
            self.assertEqual(sorted(json.load(f)["files"]), ["x.package", "y.package", "z.package"])
        # an ordinary check afterwards doesn't look inside
        self.assertEqual(self.req("POST", "/api/ccscan", {"instance": self.inst})[0], 200)
        st = wait_for(lambda: (lambda s: s if s["state"] != "running" else None)(self.req("GET", f"/api/ccscan?instance={self.inst}")[1]), "the check")
        self.assertNotIn("deep", st["report"])

    def test_show_a_file_in_file_explorer(self):
        shown = []
        real, server.show_in_explorer = server.show_in_explorer, shown.append
        try:
            self.assertEqual(self.req("POST", "/api/ccscan", {"instance": self.inst, "action": "show", "file": "x.package"})[0], 200)
            for bad in ("..\\..\\data\\tracker.db", "missing.package", "", None, "C:\\Windows\\notepad.exe", ".", "x.package\0"):
                self.assertEqual(self.req("POST", "/api/ccscan", {"instance": self.inst, "action": "show", "file": bad})[0], 400, bad)
        finally:
            server.show_in_explorer = real
        self.assertEqual(shown, [os.path.realpath(os.path.join(self.game, "Downloads", "x.package"))])

    def test_bad_requests(self):
        self.assertEqual(self.req("GET", "/api/ccscan?instance=x")[0], 400)
        self.assertEqual(self.req("GET", "/api/ccscan?instance=99")[0], 404)
        self.assertEqual(self.req("POST", "/api/ccscan", {"instance": "1"})[0], 400)
        self.assertEqual(self.req("POST", "/api/ccscan", {"instance": self.inst, "action": "zap"})[0], 400)


class NetworkPaths(unittest.TestCase):
    def test_a_network_path_from_a_request_is_never_looked_up(self):
        """Readiness review: file_in, install and rename looked up os.path.join(root, rel) before checking it, and a
        \\\\server path replaces root, so just looking it up made Windows contact that server with the player's sign-in."""
        import tempfile
        import modchanges
        looked, real = [], os.path.realpath
        def watch(p, *a, **k):
            looked.append(str(p))
            return real(p, *a, **k) if "evil" not in str(p) else str(p)
        os.path.realpath = watch
        try:
            with tempfile.TemporaryDirectory() as root:
                ch = modchanges.Changes(root)
                for rel in ("\\\\evil.example\\s\\x.package", "//evil.example/s/x.package", "\\\\?\\UNC\\evil.example\\s\\x.package",
                            "\\evil\\x.package"):
                    self.assertIsNone(ccscan.file_in(root, rel), rel)
                    with self.assertRaises(ValueError):
                        ch.install(None, root, os.path.join(root, "src.package"), rel)
                    with self.assertRaises(ValueError):
                        ch.rename(None, root, rel, "y.package")
        finally:
            os.path.realpath = real
        self.assertFalse([p for p in looked if "evil" in p], looked)


if __name__ == "__main__":
    unittest.main()
