"""(Phase 6 stage 5) Tables from their sizes (studio/measured.py): a copy of one of the game's tables with its code
byte for byte, a new GUID and group, and a shape of the player's sizes; and the checker's side (cc_check). Everything
here is made up: a small "game" table with the same kinds of files as the base game's end tables."""
import os
import struct
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)

try:
    import ccscan
    from studio import cc_check, measured
    from studio import dbpf_write as w
except ImportError:   # (a copy without Studio)
    measured = None

s7 = lambda t: bytes([len(t)]) + (t.encode("latin1") if isinstance(t, str) else t)
MODEL, SOURCE, GROUP, GUID = "tablefake", "Table - End - Fake", 0x7F00F00D, 0x1234ABCD
SLOT_Z = 0.8
FINISH, FRAME_FINISH = "floor-fakewood", "floor-fakestone"
KIND = {"label": "End table", "source": SOURCE, "model": MODEL, "slot": "slot_table_std_0"}
T = cc_check.T if measured else {}


def objd(name=SOURCE, guid=GUID, price=95):
    words = [0] * 0x6C
    words[0x07], words[0x09], words[0x28] = 0x80, 4, 2   # (TTAB id, type, function sort: surfaces)
    words[measured.W_GUID], words[measured.W_GUID + 1], words[measured.W_PRICE] = guid & 0xFFFF, guid >> 16, price
    words[measured.W_PROXY], words[measured.W_PROXY + 1] = guid & 0xFFFF, guid >> 16   # (its own, as the game's are)
    words[0x46], words[0x47] = 0x5678, 0x0ABC   # (the original GUID: another, kept)
    return name.encode().ljust(64, b"\0") + struct.pack("<%dH" % len(words), *words)


def objects():
    """The made-up game's object files: the table's group, and another object's beside it."""
    names = measured.text_bytes("Model - Names", [(1, "", ""), (1, MODEL, ""), (2, MODEL, "")])
    mine = [(measured.T_OBJD, GROUP, 0x41AB, 0, objd()), (measured.T_OBJF, GROUP, 0x41AB, 0, b"OBJf" + bytes(range(60))),
            (measured.T_BHAV, GROUP, 0x1000, 0, b"Function - Main".ljust(64, b"\0") + bytes(range(1, 40))),
            (measured.T_BHAV, GROUP, 0x1008, 0, b"Function - Init".ljust(64, b"\0") + bytes(range(2, 30))),
            (measured.T_BCON, GROUP, 0x1000, 0, b"Tuning".ljust(64, b"\0") + b"\x01\x80\x05\x00"),
            (measured.T_SLOT, GROUP, 0x80, 0, b"SLOT" + bytes(40)),
            (measured.T_STR, GROUP, measured.MODEL_LIST, 0, names),
            (measured.T_CTSS, GROUP, 0x7D0, 0, measured.text_bytes("Catalog", [(1, "Fake end table", ""), (1, "A table.", "")])),
            (measured.T_NREF, GROUP, 0x41AB, 0, b"TableEnd_Fake")]
    other = [(measured.T_OBJD, 0x7F00BEEF, 0x41AB, 0, objd("Chair - Fake", 0x0BADF00D)),
             (measured.T_BHAV, 0x7F00BEEF, 0x1000, 0, b"x" * 70)]
    return mine + other


def _node(name, t, kids=()):
    return (s7("cTransformNode") + struct.pack("<2I", 0x65246462, 7) + s7("cCompositionTreeNode") + struct.pack("<2I", 0, 11)
            + s7("cObjectGraphNode") + struct.pack("<2I", 0, 4) + struct.pack("<I", 0) + s7(name)
            + struct.pack("<I", len(kids)) + b"".join(struct.pack("<BBI", 1, 0, k) for k in kids)
            + struct.pack("<3f", *t) + struct.pack("<4f", 0, 0, 0, 1) + struct.pack("<I", 0xFFFFFFFF))


def _links(*keys):
    return struct.pack("<2I", 0xFFFF0001, len(keys)) + b"".join(struct.pack("<4I", g, i, i2, t) for t, g, i, i2 in keys)


def _gkey(name, t):
    g, i, i2 = ccscan.name_key(name, t)
    return (t, 0x1C0532FA if g is None else g, i, i2)


def scene_files():
    """{(kind, name): bytes} of the made-up table's model, shape, mesh node and materials, as the game's are laid out."""
    shape_name, gmnd_name = MODEL + "_root_rot_shpe", MODEL + "_root_rot_tslocator_gmnd"
    res = s7("cResourceNode") + struct.pack("<2I", 0xE519C933, 7) + s7("cSGResource") + struct.pack("<2I", 0, 2) + s7(MODEL + "_cres")
    blocks = [(0xE519C933, res), (0x65246462, _node("tableend", (0, 0, 0), kids=(2, 3))),
              (0x65246462, _node("slot_table_std_0", (0, 0, SLOT_Z))), (0x65246462, _node("route_table_std_0_s", (0, -0.7, 0)))]
    cres = (_links(_gkey(shape_name, T["SHPE"])) + struct.pack("<I", len(blocks)) + struct.pack("<%dI" % len(blocks), *[t for t, _ in blocks])
            + b"".join(b for _, b in blocks))
    shape = (_links(_gkey(gmnd_name, T["GMND"])) + struct.pack("<2I", 1, T["SHPE"]) + s7("cShape") + struct.pack("<2I", T["SHPE"], 8)
             + s7("cSGResource") + struct.pack("<2I", 0, 2) + s7(shape_name)
             + s7("cReferentNode") + struct.pack("<2I", 0, 1) + s7("cObjectGraphNode") + struct.pack("<3I", 0, 4, 0) + s7("")
             + struct.pack("<I", 1) + struct.pack("<I", 0)
             + struct.pack("<I", 1) + bytes([0, 0, 0, 0, 1]) + s7(gmnd_name)
             + struct.pack("<I", 2) + s7("groundshadow") + s7(MODEL + "_shadow_alpha") + bytes(9)
             + s7("wood") + s7(MODEL + "_wood") + bytes([0, 0, 0, 0, 1, 0, 0, 0, 0]))
    gmnd = (_links(_gkey(MODEL + "_root_rot_tslocator_gmdc", T["GMDC"])) + struct.pack("<2I", 1, T["GMND"]) + s7("cGeometryNode")
            + struct.pack("<2I", T["GMND"], 12) + s7("cSGResource") + struct.pack("<2I", 0, 2) + s7(gmnd_name) + bytes(30))
    props = [("stdMatBaseTextureName", "tablefake_wood_base"), ("stdMatBaseTextureEnabled", "true"),
             ("stdMatSpecCoef", "0.2,0.2,0.2"), ("stdMatBaseTextureAddressingU", "tile")]
    mat = w.material("s2t_gamewood", "StandardMaterial", props, ["tablefake_wood_base"])[4]
    sprops = [("stdMatAlphaBlendMode", "blend"), ("stdMatBaseTextureName", "tablefake-shadow-alpha"), ("stdMatDiffCoef", "0,0,0")]
    smat = w.material("s2t_gameshadow", "StandardMaterial", sprops, ["tablefake-shadow-alpha"])[4]
    return {("cres", MODEL + "_cres"): cres, ("shpe", shape_name): shape, ("gmnd", gmnd_name): gmnd,
            ("txmt", MODEL + "_wood_txmt"): mat, ("txmt", MODEL + "_shadow_alpha_txmt"): smat}


def scene_of(files):
    def scene(kind, name):
        if kind == "names":
            return sorted(n for k, n in files if k == "shpe" and n.startswith(name.lower()))
        return files.get((kind, name.lower()))
    return scene


def world(guids=(GUID, 0x0BADF00D), groups=(GROUP, 0x7F00BEEF), downloads=None):
    """A checker's world for the made-up game: its object GUIDs and groups, and its floors' textures."""
    game = [_gkey(t + "_txtr", T["TXTR"]) for t in (FINISH, FRAME_FINISH)] + [(T["OBJD"], g, 0x41AB, 0) for g in groups]
    out = cc_check.World(game=game, game_groups=groups, downloads=downloads or {}, object_guids=guids)
    return out


def picture(seed=1):
    """A made-up 256 by 256 photo crop: a wood-like stripe pattern."""
    px = bytearray()
    for y in range(256):
        for x in range(256):
            v = (x * 7 + y * seed) % 64
            px += bytes((120 + v, 80 + v // 2, 40, 255))
    return (256, 256, bytes(px))


BODY = {"width": 60, "depth": 45, "top": 4, "leg": 5, "base": "four", "price": 120, "top_finish": FINISH, "frame_finish": FRAME_FINISH}


def made(body=None, label="Oak side table", files=None, taken_guids=(GUID, 0x0BADF00D), taken_groups=(GROUP, 0x7F00BEEF)):
    with mock.patch.dict(measured.KINDS, {"endtable": KIND}):
        return measured.make(objects(), scene_of(files or scene_files()), "endtable", dict(BODY, **(body or {})), label,
                             "A small oak table.", set(taken_guids), set(taken_groups))


def checked(res, wld=None, files=None, allow=True):
    wld = wld or world()
    if allow:
        wld.allow_objects(objects(), scene_of(files or scene_files()))
    with mock.patch.dict(measured.KINDS, {"endtable": KIND}):
        return cc_check.check(w.package_bytes([tuple(r) for r in res]), wld)


@unittest.skipIf(measured is None, "Studio isn't part of this copy")
class Made(unittest.TestCase):
    def test_object_files_copied_byte_for_byte_but_name_guid_and_price(self):
        got = made()
        src = {(t, i): d for t, g, i, i2, d in objects() if g == GROUP}
        mine = {(t, i): (g, d) for t, g, i, i2, d in got["resources"] if t in measured.OBJECT_TYPES}
        self.assertEqual(sorted(mine), sorted(src), "every one of the game table's files, no other object's")
        self.assertEqual({g for g, _ in mine.values()}, {got["group"]})
        self.assertEqual(got["group"] & 0xFF000000, 0x7F000000)
        self.assertNotEqual(got["group"], GROUP)
        for k in src:
            if k[0] in (measured.T_OBJF, measured.T_BHAV, measured.T_BCON, measured.T_SLOT):
                self.assertEqual(mine[k][1], src[k], "copied byte for byte")
        d, s = mine[(measured.T_OBJD, 0x41AB)][1], src[(measured.T_OBJD, 0x41AB)]
        self.assertEqual(d[:64].rstrip(b"\0"), b"Oak side table")
        self.assertEqual(measured.guid_of(d), got["guid"])
        self.assertNotIn(got["guid"], (GUID, 0x0BADF00D))
        self.assertEqual(measured._words(d)[measured.W_PRICE], 120)
        changed = [k for k, (a, b) in enumerate(zip(measured._words(d), measured._words(s))) if a != b]
        self.assertEqual(changed, [measured.W_GUID, measured.W_GUID + 1, measured.W_PRICE, measured.W_PROXY, measured.W_PROXY + 1])
        self.assertEqual(measured._guid_at(d, measured.W_PROXY), got["guid"], "the proxy GUID follows its own")
        other = measured.new_objd(objd(guid=GUID) [:64 + 2 * measured.W_PROXY] + struct.pack("<HH", 1, 0) + objd()[64 + 2 * measured.W_PROXY + 4:], "X", 7, 10)
        self.assertEqual(measured._guid_at(other, measured.W_PROXY), 1, "a proxy GUID of another object's is kept")
        names = measured.text_list(mine[(measured.T_STR, measured.MODEL_LIST)][1])[1]
        self.assertEqual([t for _, t, _ in names], ["", w.PREFIX + got["name"], w.PREFIX + got["name"]])
        self.assertEqual([t for _, t, _ in measured.text_list(mine[(measured.T_CTSS, 0x7D0)][1])[1]], ["Oak side table", "A small oak table."])
        self.assertEqual(mine[(measured.T_NREF, 0x41AB)][1], got["name"].encode(), "a name of its own (r19)")

    def test_a_game_table_whose_code_names_itself_isnt_copied(self):
        for what in (struct.pack("<I", GUID), struct.pack("<I", GROUP)):
            parts = [(t, g, i, i2, d + what if t == measured.T_BHAV and i == 0x1008 else d) for t, g, i, i2, d in objects()]
            with self.assertRaisesRegex(measured.MeasuredError, "names itself in its code"):
                measured.object_files(parts, SOURCE)
        self.assertEqual(measured.object_files(objects(), SOURCE)["group"], GROUP)

    def test_model_copied_renamed_with_its_slots(self):
        got = made()
        by = {r[0]: r for r in got["resources"] if r[0] in (T["CRES"], T["SHPE"], T["GMND"], T["GMDC"])}
        self.assertEqual(len([r for r in got["resources"] if r[0] == T["TXMT"]]), 2)
        import face3d
        cres = by[T["CRES"]][4]
        self.assertAlmostEqual(face3d.object_nodes(cres)["slot_table_std_0"]["at"][2], SLOT_Z, places=5, msg="the slot is the game's")
        self.assertEqual(measured._own_name(cres), w.PREFIX + got["name"] + "_cres")
        self.assertNotIn(MODEL.encode(), cres.replace(b"tableend", b""), "no name of the game's model is left")
        # each link names the next made file
        link = lambda d: struct.unpack_from("<4I", d, 8)
        g, i, i2, t = link(cres)
        self.assertEqual((t, g, i, i2), tuple(by[T["SHPE"]][:4]))
        g, i, i2, t = link(by[T["SHPE"]][4])
        self.assertEqual((t, g, i, i2), tuple(by[T["GMND"]][:4]))
        g, i, i2, t = link(by[T["GMND"]][4])
        self.assertEqual((t, g, i, i2), tuple(by[T["GMDC"]][:4]))
        parts = measured.shape_parts(by[T["SHPE"]][4])
        self.assertEqual(parts, [("groundshadow", MODEL + "_shadow_alpha"), ("top", w.PREFIX + got["name"] + "_top"),
                                 ("frame", w.PREFIX + got["name"] + "_frame")], "the game's shadow, the made materials")
        mats = {cc_check.read_rcol(r[4], T["TXMT"])["name"]: cc_check.read_rcol(r[4], T["TXMT"])["block"] for r in got["resources"] if r[0] == T["TXMT"]}
        self.assertEqual(mats[w.PREFIX + got["name"] + "_top_txmt"]["props"]["stdMatBaseTextureName"], FINISH)
        self.assertEqual(mats[w.PREFIX + got["name"] + "_frame_txmt"]["props"]["stdMatBaseTextureName"], FRAME_FINISH)
        self.assertEqual(mats[w.PREFIX + got["name"] + "_top_txmt"]["props"]["stdMatSpecCoef"], "0.2,0.2,0.2", "the rest is the game's")

    def test_shape_to_the_sizes_top_at_the_slot(self):
        import face3d
        for base in measured.BASES:
            got = made({"base": base, "width": 98, "depth": 30})
            mesh = face3d.Mesh(next(r[4] for r in got["resources"] if r[0] == T["GMDC"]))
            self.assertEqual(mesh.groups, ["top", "frame", "groundshadow"])
            top = mesh.v[:mesh.group_sizes[0] * 0 + 24]
            self.assertAlmostEqual(max(v[2] for v in top), SLOT_Z, places=4, msg=base)
            self.assertAlmostEqual(max(abs(v[0]) for v in top), 0.49, places=4)
            self.assertAlmostEqual(max(abs(v[1]) for v in top), 0.15, places=4)
            self.assertGreaterEqual(min(v[2] for v in mesh.v), 0)
            for a, b, c in mesh.t:   # (counter-clockwise from outside, as the game's meshes are)
                A, B, C = mesh.v[a], mesh.v[b], mesh.v[c]
                u, v = [B[k] - A[k] for k in range(3)], [C[k] - A[k] for k in range(3)]
                cr = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
                self.assertGreater(sum(cr[k] * mesh.n[a][k] for k in range(3)), 0, base)
        self.assertEqual(len(measured.shape_groups(0.8, 0.6, 0.45, 0.04, "four", 0.05)[1]["faces"]), 4 * 5 * 6, "four legs of five faces")

    def test_a_photo_reads_the_right_way_round_on_every_side(self):
        """(2305) the front and one side had it back to front: a finish runs to the right and up as each side is seen."""
        P, N, U, _ = measured._box(-0.3, -0.2, 0.1, 0.4, 0.25, 0.8)
        minus = lambda a, b: [round(x - y, 9) for x, y in zip(a, b)]
        for k in range(0, len(P), 4):
            with self.subTest(side=N[k]):
                ways = []
                for c in (0, 1):   # (which way along the piece u and v grow, a metre to each picture)
                    steps = [(minus(P[k + j], P[k]), round(U[k + j][c] - U[k][c], 9)) for j in (1, 3)]
                    ways.append(next([round(x / du, 9) + 0.0 for x in dp] for dp, du in steps if du))
                (ax, ay, az), (bx, by, bz) = ways
                self.assertEqual((ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx), N[k], "right times up faces whoever's looking")
                self.assertEqual(ways[1], [0, 0, 1] if N[k][2] == 0 else [0, -N[k][2], 0], "up a side, and away from the front on the top")

    def test_a_photo_is_whole_and_centred(self):
        """(2322) its two edges met down the middle of every side of a piece on one tile, so it was seen as two halves."""
        groups = measured.shape_groups(0.8, 0.98, 0.45, 0.04, "four", 0.05)
        both = measured.photos_centred(groups, [picture(), picture()])
        flat = [(g["name"], p, tuple(n), uv) for g in both if g["name"] != measured.SHADOW for p, n, uv in zip(g["pos"], g["norm"], g["uv"])]
        for n, ((a, b), (ua, vb)) in measured.FACE_WAYS.items():
            side = [(p, uv) for _, p, m, uv in flat if m == n]
            for axis, c, way in ((0, a, ua), (1, b, vb)):
                mid = (0.0, 0.0, 0.4)[c]
                for p, uv in side:
                    self.assertAlmostEqual(uv[axis], 0.5 + way * (p[c] - mid), msg=(n, axis))
                    self.assertTrue(0 <= uv[axis] <= 1, "one picture, no join on the piece")
        self.assertEqual(measured.photos_centred(groups, [FINISH, FRAME_FINISH]), groups, "the game's own finishes stay as they are")
        one = measured.photos_centred(groups, [picture(), FRAME_FINISH])
        self.assertEqual((one[0]["uv"], one[1], one[2]), (both[0]["uv"], groups[1], groups[2]), "only the part that wears it, by the whole piece's middle")

    def test_choices_refused(self):
        for bad, why in (({"width": 99}, "width"), ({"width": 29}, "width"), ({"depth": float("nan")}, "depth"), ({"top": True}, "top"),
                         ({"leg": "5"}, "leg"), ({"base": "three"}, "base"), ({"price": 9}, "price"), ({"price": 120.5}, "price"),
                         ({"top_finish": "../x"}, "finish"), ({"frame_finish": None}, "finish"), ({"top": 8, "width": 30}, None)):
            if why is None:
                made(bad)   # (a thick top on a narrow table is fine)
                continue
            with self.assertRaises(measured.MeasuredError, msg=bad) as e:
                made(bad)
            self.assertIn(why, str(e.exception))
        with self.assertRaisesRegex(measured.MeasuredError, "name"):
            made(label="  ")
        files = scene_files()
        del files[("cres", MODEL + "_cres")]
        with self.assertRaisesRegex(measured.MeasuredError, "3D files"):
            made(files=files)
        with mock.patch.dict(measured.KINDS, {"endtable": dict(KIND, source="Table - None")}), \
                self.assertRaisesRegex(measured.MeasuredError, "isn't in its objects"):
            measured.make(objects(), scene_of(scene_files()), "endtable", BODY, "X", "", set(), set())

    def test_new_guid_and_group_step_past_taken_ones(self):
        first = made()
        again = made(taken_guids=(GUID, 0x0BADF00D, first["guid"]), taken_groups=(GROUP, 0x7F00BEEF, first["group"]))
        self.assertEqual(again["name"], first["name"], "the same table")
        self.assertNotEqual(again["guid"], first["guid"])
        self.assertNotEqual(again["group"], first["group"])
        with self.assertRaisesRegex(measured.MeasuredError, "GUID"):
            measured.free_guid("x", type("All", (), {"__contains__": lambda s, v: True})())


@unittest.skipIf(measured is None, "Studio isn't part of this copy")
class FromAPhoto(unittest.TestCase):
    """(Phase 6 stage 6) a finish from the player's photo: a texture of its own, named after its material."""
    def setUp(self):
        self.got = made({"top_finish": picture()})
        self.res = [list(r) for r in self.got["resources"]]

    def test_made_with_its_own_picture(self):
        texs = [r for r in self.res if r[0] == T["TXTR"]]
        self.assertEqual(len(texs), 1, "only the top's: the frame keeps a game floor")
        img = cc_check.read_rcol(texs[0][4], T["TXTR"])
        self.assertEqual(img["name"], w.PREFIX + self.got["name"] + "_top_txtr")
        self.assertEqual((img["block"]["width"], img["block"]["height"], img["block"]["format"], img["block"]["levels"]), (256, 256, 4, 9))
        mat = next(cc_check.read_rcol(r[4], T["TXMT"])["block"] for r in self.res if r[0] == T["TXMT"] and b"_top_txmt" in r[4])
        self.assertEqual(mat["props"]["stdMatBaseTextureName"], w.PREFIX + self.got["name"] + "_top")
        self.assertNotEqual(made({"top_finish": picture(3)})["name"], self.got["name"], "another photo, another name")
        rep = checked(self.res)
        self.assertTrue(rep.ok, rep.problems)
        both = made({"top_finish": picture(), "frame_finish": picture(5)})["resources"]
        self.assertEqual(len([r for r in both if r[0] == T["TXTR"]]), 2)
        self.assertTrue(checked(both).ok)

    def test_marks_from_a_phone_or_word_processor(self):
        """(plan 139) curly quotes, long dashes and accents go in as typed (seen in the game, 25 Dec 2026), and what it can't show never as "?"."""
        from studio import coverings
        said = "Mum\u2019s \u201cgood\u201d table \u2013 oak\u2026"
        from studio import plaintext
        from studio import studio_server as ss
        for typed, plain, want in (("Nan\u2019s  table ", "Nan's table", False), ("Caf\u00e9", "Cafe", True), ("Cafe\u0301", "Caf\u00e9", False), ("\u4e2d\u6587 table", "table", True), ("", "Table", False), (None, "Table", False)):
            self.assertIs(plaintext.changed(typed, plain), want, typed)
        for body, want in (({"name": "\u4e2d\u6587 table"}, {"named": "table"}), ({"name": "\u4e2d\u6587", "description": "\u6a4b"}, {"named": "Table", "described": ""}),
                           ({"name": "Oak", "description": "Na\u00efve  art \u2013 \u20ac5"}, {}), ({"name": "\u0416\u0443\u043a", "description": "\u0395\u03bb \u00a35"}, {"described": "GBP5"}), ({"name": "Oak", "description": ""}, {}), ({}, {}),
                           ({"name": 'The "Abstract Truth #1": 50% off?'}, {}), ({"name": "Oak " * 12}, {"named": ("Oak " * 10).strip(), "cut": True}),
                           ({"name": "\u4e2d" + "Oak " * 12}, {"named": ("Oak " * 10).strip()})):
            self.assertEqual(ss._plain_words(body, ss._make_title(body, "tables")), want, "(904) letters that go are said to")
        self.assertEqual(ss._plain_words({"name": "Oak", "description": "\u6a4b"}, "Oak", "Oak"), {"described": "Oak"}, "(956) a table's description is then its name")
        self.assertEqual(plaintext.game_text("\u041f\u0440\u0438\u0432\u0456\u0442, \u0407\u0436\u0430\u043a \u0454 \u0490"), "\u041f\u0440\u0438\u0432i\u0442, I\u0436\u0430\u043a \u0435 \u0413", "(950) Ukrainian's own letters, as the nearest that show")
        self.assertEqual(plaintext.plain_marks(said), 'Mum\'s "good" table - oak...')
        self.assertEqual(coverings._text(said, "description"), said)
        self.assertEqual(plaintext.game_text(said), said)
        for typed, want in (("C\u0153ur, Ma\u00eftre & \u017b\u00f3\u0142w\u2122 \U0001f600\u20ac5", "C\u0153ur, Ma\u00eftre & \u017b\u00f3\u0142w\u2122 \u20ac5"), ("\u0401\u0436\u0438\u043a", "\u0415\u0436\u0438\u043a"),
                            ("T\u00fcrk\u00e7e \u011f\u0131\u015f", "T\u00fcrk\u00e7e \u011f\u0131\u015f"), ("\u0395\u03bb\u03bb \u65e5\u672c \ud55c a", "   a"), ("i\u0306 \u0103 \u00f0", "i a d"), ("\u041d\u043e\u0438\u0306", "\u041d\u043e\u0439")):
            self.assertEqual(plaintext.game_text(typed), want, typed)
            self.assertEqual(plaintext.game_text(want), want, "the same again")
        self.assertEqual(plaintext.plain_marks("C\u0153ur, Ma\u00eftre & \u017b\u00f3\u0142w\u2122 \U0001f600\u20ac5"), "Coeur, Maitre & Zolw(TM) EUR5")

    def test_a_long_name_with_letters_that_have_no_plain_one(self):
        """(944) 21 plain letters or more and a Russian one: the tracker's own checker refused it. Two such names still don't share IDs."""
        res = made(label="Grandmothers old kitchen \u0416 table")
        self.assertTrue(checked(res["resources"]).ok, checked(res["resources"]).problems)
        self.assertNotEqual(res["name"], made(label="Grandmothers old kitchen \u042f table")["name"])

    def test_an_old_description_put_back(self):
        """(945) up to 8.60 \u00e9 and \u00a3 went in as one byte each, which the checker refuses now: Put it back writes them as they are today."""
        res = made(label="Oak table")["resources"]
        old = [(*r[:4], r[4].replace(b"A small oak table.", "Caf\u00e9, \u00a35".encode("latin1"))) if r[0] == measured.T_CTSS else r for r in res]
        self.assertFalse(checked(old).ok)
        now = measured.text_now(w.package_bytes(old))
        got = next(now[off:off + size] for t, _, _, _, off, size in cc_check.read_header(now) if t == measured.T_CTSS)
        self.assertEqual([x[1] for x in measured.text_list(got)[1]], ["Oak table", "Caf\u00e9, GBP5"])
        self.assertTrue(checked([(t, g, i, i2, now[off:off + size]) for t, g, i, i2, off, size in cc_check.read_header(now)]).ok)
        for typed, want in ((b"\xb6\xac", "Oak table"), (b"A \xb6 table", "A table")):   # (990: nothing left of it is the name again, and no gap is left)
            odd = [(*r[:4], r[4].replace(b"A small oak table.", typed)) if r[0] == measured.T_CTSS else r for r in res]
            now = measured.text_now(w.package_bytes(odd))
            parts = [(t, g, i, i2, now[off:off + size]) for t, g, i, i2, off, size in cc_check.read_header(now)]
            self.assertEqual([x[1] for x in measured.text_list(next(p[4] for p in parts if p[0] == measured.T_CTSS))[1]], ["Oak table", want])
            self.assertTrue(checked(parts).ok, checked(parts).problems)
        raw = w.package_bytes(res)
        self.assertIs(measured.text_now(raw), raw, "one made today is put back as it is")

    def test_a_made_items_name(self):
        """(724) A name lost its apostrophe and its accented letters, though its description kept them; its file's name has neither. A name in
        Russian is kept, its file called by its kind and its names inside the game's files its own."""
        from studio import plaintext, studio_server as ss
        for said, name, file in (("Nan\u2019s caf\u00e9 table", "Nan\u2019s caf\u00e9 table", "Nans cafe table"), ("St. Ives, blue & white", "St. Ives, blue & white", "St Ives blue white"),
                                 ("\u041e\u0436!", "\u041e\u0436!", ""), ("\u4e2d\u6587!", "Table", "Table"), ("  a \u2026 b  ", "a \u2026 b", "a b"), ("\u201cOak\u201d", "\u201cOak\u201d", "Oak"), ('The "big" one', 'The "big" one', "The big one"), (None, "Table", "Table")):
            got = ss._make_title({"name": said}, "tables")
            self.assertEqual((got, plaintext.file_words(got)), (name, file))
            self.assertEqual(ss._make_title({"name": got}, "tables"), got, "a shared one keeps its name")
        for title, once, want in (("Oak desk", True, "Oak desk"), ("Oak desk", False, "Oak desk desk"), ("\u0414\u043e\u043c", True, "desk"), ("Caf\u00e9", False, "Cafe desk")):
            self.assertEqual(ss._file_stem(title, "desk", once), "Sims 2 Tracker " + want)
        self.assertEqual(ss._make_title({"name": "Caf\u00e9"}, "skins"), "Cafe", "a skin tone's accents haven't been seen in the game")
        res = made(label="Nan\u2019s caf\u00e9 table")["resources"]
        self.assertTrue(checked(res).ok, checked(res).problems)
        self.assertEqual(next(r[4] for r in res if r[0] == measured.T_OBJD)[:64].split(b"\0")[0], b"Nans cafe table", "the object's own name in plain letters")
        self.assertIn("Nan\u2019s caf\u00e9 table\0".encode(), next(r[4] for r in res if r[0] == measured.T_CTSS), "UTF-8, as the game's own")
        one, two = made(label="\u0416\u0443\u043a"), made(label="\u0414\u043e\u043c")
        self.assertTrue(checked(one["resources"]).ok, checked(one["resources"]).problems)
        self.assertNotEqual(one["name"], two["name"], "two names with no plain letters aren't one table")
        self.assertRegex(one["name"], "^s2t_table[0-9a-f]{4}_")
        for bad in ("\u4e2d", "a\u0301"):
            with self.assertRaises(measured.MeasuredError):
                made(label=bad)

    def test_text_the_game_doesnt_show_is_refused(self):
        """The checker takes the letters seen in the game as UTF-8, and nothing else: not Chinese, nor an accent written the old one-byte way."""
        good = made(label="Caf\u00e9")["resources"]
        for new in ("Caf\u4e2d".encode(), "Caf\u00e9".encode("latin1"), b"Caf\x07"):
            res = [(r[0], r[1], r[2], r[3], r[4].replace("Caf\u00e9".encode(), new)) if r[0] == measured.T_CTSS else r for r in good]
            self.assertFalse(checked(res).ok, new)
        raw = bytes(64) + b"\xfd\xff\x01\x00\x01Caf\xe9 \xc5\x81\x00\x00"
        self.assertEqual(measured.text_bytes(*measured.text_list(raw)), raw, "the game's own odd lines are copied byte for byte")
        with self.assertRaises(cc_check.Bad):
            cc_check.shown_text(cc_check.read_str(raw, "text list")[0][1], "wall")

    def test_photo_finish_refused(self):
        for bad in ((128, 128, bytes(128 * 128 * 4)), (256, 256, b"x"), (256, 256)):
            with self.assertRaisesRegex(measured.MeasuredError, "finish"):
                made({"top_finish": bad})
        def drop(res):
            res.remove(next(r for r in res if r[0] == T["TXTR"]))
        def small(res):
            r = next(r for r in res if r[0] == T["TXTR"])
            levels = [bytes(max(1, (128 >> (7 - k)) // 4) ** 2 * 8) for k in range(8)]
            r[4] = w.texture(self.got["name"] + "_top", 128, 128, 4, levels)[4]
        def extra(res):
            res.append(list(w.texture(self.got["name"] + "_other", 4, 4, 4, [bytes(8)] * 3)))
        for fn, why in ((drop, "picture isn't in it"), (small, "isn't one the tracker makes"), (extra, "files the tracker doesn't make")):
            res = [list(r) for r in self.res]
            fn(res)
            self.assertIn(why, checked(res).problems[0], why)


@unittest.skipIf(measured is None, "Studio isn't part of this copy")
class Checked(unittest.TestCase):
    def setUp(self):
        self.res = [list(r) for r in made()["resources"]]

    def tampered(self, fn):
        res = [list(r) for r in self.res]
        fn(res)
        return checked(res)

    def of(self, res, t, i=None):
        return next(r for r in res if r[0] == t and (i is None or r[2] == i))

    def test_made_table_passes(self):
        rep = checked(self.res)
        self.assertTrue(rep.ok, rep.problems)
        self.assertEqual(len(rep.resources), len(self.res))

    def test_without_the_servers_permission_an_object_is_behaviour(self):
        rep = checked(self.res, allow=False)
        self.assertIn("game behaviour", rep.problems[0])

    def test_changed_code_refused(self):
        for t in (measured.T_BHAV, measured.T_BCON, measured.T_OBJF, measured.T_SLOT):
            def flip(res, t=t):
                r = self.of(res, t)
                r[4] = r[4][:-1] + bytes([r[4][-1] ^ 1])
            self.assertIn("byte for byte", self.tampered(flip).problems[0], hex(t))

    def test_object_record_changes_refused(self):
        def word(res):
            r = self.of(res, measured.T_OBJD)
            b = bytearray(r[4]); b[64 + 2 * 0x28] ^= 1; r[4] = bytes(b)
        self.assertIn("more than its name, GUID and price", self.tampered(word).problems[0])
        def proxy(res):
            r = self.of(res, measured.T_OBJD)
            b = bytearray(r[4]); struct.pack_into("<HH", b, 64 + 2 * measured.W_PROXY, GUID & 0xFFFF, GUID >> 16); r[4] = bytes(b)
        self.assertIn("more than its name, GUID and price", self.tampered(proxy).problems[0], "the game table's proxy GUID left in")
        for g in (GUID, 0x0BADF00D):
            def guid(res, g=g):
                r = self.of(res, measured.T_OBJD); r[4] = measured.new_objd(r[4], "X", g, 120)
            self.assertIn("GUID", self.tampered(guid).problems[0])
        def price(res):
            r = self.of(res, measured.T_OBJD); r[4] = measured.new_objd(r[4], "X", measured.guid_of(r[4]), 9000)
        self.assertIn("price", self.tampered(price).problems[0])

    def test_group_clash_refused(self):
        def into(res):
            for r in res:
                if r[0] in measured.OBJECT_TYPES:
                    r[1] = 0x7F00BEEF
        self.assertIn("object group", self.tampered(into).problems[0])
        g = self.of(self.res, measured.T_OBJD)[1]
        dl = world(downloads={(measured.T_BHAV, g, 0x1000, 0): "someone's.package"})
        self.assertIn("object group", checked(self.res, dl).problems[0])

    def test_a_scene_part_clashing_in_another_group_refused(self):
        """(audit 20 Dec) the made table's own model, mesh and materials were checked only against the same group, but
        the game finds them by name in any group, as it does every made resource."""
        mat = self.of(self.res, T["TXMT"])
        wld = world()
        wld._game_ti.add(cc_check._k2(mat[0], mat[2]))
        self.assertIn("same ID as one of the game's own", checked(self.res, wld).problems[0])

    def test_model_and_files_refused(self):
        def shape(res):
            r = self.of(res, T["SHPE"]); r[4] = r[4].replace(b"groundshadow", b"groundshadoX")
        self.assertIn("shape isn't the game table's", self.tampered(shape).problems[0])
        self.assertIn("aren't the game table's", self.tampered(lambda res: res.append([measured.T_BHAV, res[-1][1], 0x2000, 0, b"x" * 70])).problems[0])
        self.assertIn("files the tracker doesn't make", self.tampered(lambda res: res.append([measured.T_BHAV, 0x7F00CAFE, 0x2000, 0, b"x" * 70])).problems[0])
        self.assertIn("files the tracker doesn't make", self.tampered(lambda res: res.append(list(w.texture("s2t_extra", 4, 4, 1, [bytes(8)] * 3)))).problems[0])
        self.assertIn("aren't the game table's", self.tampered(lambda res: res.remove(self.of(res, measured.T_BCON))).problems[0])
        def models(res):
            r = self.of(res, measured.T_STR, measured.MODEL_LIST)
            r[4] = measured.text_bytes("Model - Names", [(1, "", ""), (1, MODEL, ""), (2, MODEL, "")])
        self.assertIn("model list", self.tampered(models).problems[0])
        def nref(res):
            self.of(res, measured.T_NREF)[4] = b"TableEnd_Fake"
        self.assertIn("name isn't its own", self.tampered(nref).problems[0])

    def test_mesh_out_of_place_refused(self):
        name = cc_check.read_rcol(self.of(self.res, T["GMDC"])[4], T["GMDC"])["name"][len(w.PREFIX):-len("_gmdc")]
        for groups, why in ((measured.shape_groups(0.9, 0.5, 0.5, 0.04, "four", 0.05), "outside its tile or above its top"),
                            (measured.shape_groups(0.8, 1.2, 0.5, 0.04, "four", 0.05), "outside its tile"),
                            (measured.shape_groups(0.7, 0.5, 0.5, 0.04, "four", 0.05), "isn't at the height"),
                            (measured.shape_groups(0.8, 0.5, 0.5, 0.04, "four", 0.05)[:2], "isn't one the tracker makes")):
            def mesh(res, groups=groups):
                self.of(res, T["GMDC"])[4] = w.mesh(name, groups, click=True)[4]
            self.assertIn(why, self.tampered(mesh).problems[0])
        good = measured.shape_groups(0.8, 0.5, 0.5, 0.04, "four", 0.05)   # (8.47: without its own shape the game never finds it under the pointer)
        other = w.click_shape(measured.shape_groups(0.8, 0.4, 0.4, 0.04, "four", 0.05))
        for swap, why in ((lambda d: w.mesh(name, good)[4], "can't be clicked on"),
                          (lambda d: d.replace(w.click_shape(good), other), "isn't the mesh's own")):
            def mesh2(res, swap=swap):
                r = self.of(res, T["GMDC"])
                r[4] = swap(w.mesh(name, good, click=True)[4])
            self.assertIn(why, self.tampered(mesh2).problems[0])

    def test_material_refused(self):
        def tex(res):
            r = self.of(res, T["TXMT"]); r[4] = r[4].replace(FINISH.encode(), b"floor-notthere")
        self.assertIn("isn't one of the game's", self.tampered(tex).problems[0])
        def prop(res):
            r = self.of(res, T["TXMT"]); r[4] = r[4].replace(b"0.2,0.2,0.2", b"0.9,0.2,0.2")
        self.assertIn("with a new texture", self.tampered(prop).problems[0])

    def test_downloads_save_waits_for_the_game_test(self):
        """Held back while OBJD is in AWAITING_GAME_TEST; taken out in 8.23 after the 19 Dec night sitting, so saved
        (made decor has its own switch in the server, studio_server.DECOR_IN_GAME, on in 8.24)."""
        import tempfile
        from studio import cc_check as cc
        with tempfile.TemporaryDirectory() as tmp:
            dl = os.path.join(tmp, "Downloads")
            os.makedirs(dl)
            folder = w.MadeFolder(dl, os.path.join(tmp, "home"), lambda: False)
            wld = world()
            wld.allow_objects(objects(), scene_of(scene_files()))
            raw = w.package_bytes([tuple(r) for r in self.res])
            with mock.patch.dict(measured.KINDS, {"endtable": KIND}), \
                    mock.patch.object(cc, "AWAITING_GAME_TEST", cc.AWAITING_GAME_TEST | {cc.T["OBJD"]}), \
                    self.assertRaisesRegex(w.Refused, "a made table or decor goes into the game only after"):
                folder.save("Sims 2 Tracker Oak table", raw, wld, "the table", kind="table")
            self.assertEqual(os.listdir(dl), [])
            self.assertNotIn(cc.T["OBJD"], cc.AWAITING_GAME_TEST)
            with mock.patch.dict(measured.KINDS, {"endtable": KIND}):
                folder.save("Sims 2 Tracker Oak table", raw, wld, "the table", kind="table")
            self.assertEqual(os.listdir(dl), ["Sims 2 Tracker made"])



# (stage 6) decor from a photo: the made-up game object copied as a "decor" kind, its mesh a shape from the photo
DECOR = {"label": "Decor from a photo", "source": SOURCE, "model": MODEL, "slot": None, "material": MODEL + "_wood", "family": "decor"}
PROFILE = [[0.5, 0], [1, 0.3], [0.7, 0.7], [0.4, 0.9], [0.5, 1]]


def decor(price=60, label="Painted jug", spec=None, pic=None):
    from studio import photoshape
    shape, _n = photoshape.made_shape(dict({"way": "turned", "profile": PROFILE, "width": 30, "height": 45, "turn": 0,
                                            "detail": 2000, "smooth": 0}, **(spec or {})))
    with mock.patch.dict(measured.KINDS, {"decor": DECOR}):
        return measured.make(objects(), scene_of(scene_files()), "decor",
                             {"shape": shape, "picture": (256, 256, photoshape.picture(pic or picture())), "price": price},
                             label, "From a photo.", {GUID, 0x0BADF00D}, {GROUP, 0x7F00BEEF})


def decor_checked(res):
    wld = world()
    wld.allow_objects(objects(), scene_of(scene_files()))
    with mock.patch.dict(measured.KINDS, {"decor": DECOR}):
        return cc_check.check(w.package_bytes([tuple(r) for r in res]), wld)


@unittest.skipIf(measured is None, "Studio isn't part of this copy")
class Decor(unittest.TestCase):
    def setUp(self):
        self.got = decor()
        self.res = [list(r) for r in self.got["resources"]]

    def of(self, res, t):
        return next(r for r in res if r[0] == t)

    def test_made_and_passes(self):
        got = self.got
        self.assertRegex(got["name"], r"^s2t_paintedjug_decor_[0-9a-f]{8}$")
        self.assertAlmostEqual(got["height"], 0.45, places=4)
        mesh = cc_check.read_rcol(self.of(self.res, T["GMDC"])[4], T["GMDC"])["block"]
        self.assertEqual([g["name"] for g in mesh["groups"]], ["body", "groundshadow"])
        mats = {cc_check.read_rcol(r[4], T["TXMT"])["name"]: cc_check.read_rcol(r[4], T["TXMT"])["block"] for r in self.res if r[0] == T["TXMT"]}
        self.assertEqual(sorted(mats), sorted(w.PREFIX + got["name"] + p + "_txmt" for p in ("_body", "_groundshadow")))
        m = mats[w.PREFIX + got["name"] + "_body_txmt"]
        self.assertEqual(m["props"]["stdMatBaseTextureName"], w.PREFIX + got["name"] + "_body")
        # (Sitting 3, 17 Dec: the jug's shadow was the Vase Collection's picture of its own vases, two blobs off to one
        # side) its shadow is the game's shadow material wearing one soft oval of its own, 64 by 64, 8-bit alpha
        sm = mats[w.PREFIX + got["name"] + "_groundshadow_txmt"]
        self.assertEqual((sm["props"]["stdMatBaseTextureName"], sm["props"]["stdMatAlphaBlendMode"], sm["textures"]),
                         (w.PREFIX + got["name"] + "_groundshadow", "blend", [w.PREFIX + got["name"] + "_groundshadow"]))
        pic = next(cc_check.read_rcol(r[4], T["TXTR"]) for r in self.res if r[0] == T["TXTR"] and "groundshadow" in cc_check.read_rcol(r[4], T["TXTR"])["name"])
        self.assertEqual((pic["block"]["width"], pic["block"]["height"], pic["block"]["format"]), (64, 64, 3))
        shpe = self.of(self.res, T["SHPE"])[4]
        self.assertIn((w.PREFIX + got["name"] + "_groundshadow").encode(), shpe)
        lv = measured.shadow_levels()
        big = lv[-1]                    # (the largest size, last: the middle dark, the edges' middles and corners clear)
        self.assertEqual(([len(x) for x in lv], big[32 * 64 + 32] > 200, big[0], big[63], big[32 * 64]),
                         ([1, 4, 16, 64, 256, 1024, 4096], True, 0, 0, 0))
        self.assertEqual(m["props"]["stdMatSpecCoef"], "0.2,0.2,0.2", "the game material's other settings kept")
        src = {(t, i): d for t, g, i, i2, d in objects() if g == GROUP}
        for t, g, i, i2, d in self.res:
            if t in (measured.T_BHAV, measured.T_BCON, measured.T_OBJF, measured.T_SLOT):
                self.assertEqual(d, src[(t, i)], "code copied byte for byte")
        rep = decor_checked(self.res)
        self.assertTrue(rep.ok, rep.problems)
        self.assertNotEqual(decor(pic=picture(3))["name"], got["name"], "another photo, another name")

    def test_choices_refused(self):
        for kw, why in (({"price": 5}, "price"), ({"label": ""}, "name")):
            with self.assertRaisesRegex(measured.MeasuredError, why):
                decor(**kw)
        with mock.patch.dict(measured.KINDS, {"decor": DECOR}):
            for body, why in (({"shape": {"faces": []}}, "shape"), ({"picture": (128, 128, b"")}, "picture"),
                              ({"shape": {"pos": [(0, 0, 0), (0.7, 0, 0), (0, 0, 0.3)], "faces": [0, 1, 2]}}, "outside its tile")):
                full = dict({"shape": {"pos": [(0, 0, 0), (0.1, 0, 0), (0, 0, 0.3)], "faces": [0, 1, 2], "norm": [(0, 0, 1)] * 3,
                                       "uv": [(0, 0)] * 3}, "picture": picture(), "price": 60}, **body)
                with self.assertRaisesRegex(measured.MeasuredError, why):
                    measured.make(objects(), scene_of(scene_files()), "decor", full, "Jug", "", set(), set())

    def test_tampering_refused(self):
        def tall(res):
            r = self.of(res, T["GMDC"])
            groups = [{"name": "body", "pos": [(0, 0, 0), (0.1, 0, 0), (0, 0, 2.5)], "norm": [(0, 0, 1)] * 3, "uv": [(0, 0)] * 3,
                       "faces": [0, 1, 2]}, measured._shadow_under([(0, 0, 0), (0.1, 0.1, 0)])]
            r[4] = w.mesh(cc_check.read_rcol(r[4], T["GMDC"])["name"][len(w.PREFIX):-len("_gmdc")], groups, click=True)[4]
        def game_tex(res):
            r = self.of(res, T["TXMT"])
            name = (w.PREFIX + self.got["name"] + "_body").encode()
            r[4] = r[4].replace(name, b"floor-fakewood".ljust(len(name), b"x"))
        def dropped(res):
            res.remove(self.of(res, T["TXTR"]))
        def game_shadow(res):   # (the shadow wearing a picture that isn't the tracker's oval)
            r = next(r for r in res if r[0] == T["TXTR"] and b"groundshadow" in r[4][:200])
            r[4] = measured.picture_texture(cc_check.read_rcol(r[4], T["TXTR"])["name"][len(w.PREFIX):-len("_txtr")], bytes(256 * 256 * 4))[4]
        def code(res):
            r = next(r for r in res if r[0] == measured.T_BHAV)
            r[4] = r[4][:-1] + b"\x7f"
        for fn, why in ((tall, "outside its tile"), (game_tex, "material"), (dropped, "picture isn't in it"),
                        (game_shadow, "picture isn't one the tracker makes"),
                        (code, "byte for byte")):
            res = [list(r) for r in self.res]
            fn(res)
            rep = decor_checked(res)
            self.assertFalse(rep.ok, fn.__name__)
            self.assertIn(why, " ".join(rep.problems), fn.__name__)


if __name__ == "__main__":
    unittest.main()
