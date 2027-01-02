"""Copies of Sims in the player's game (N2) and an outfit for each occasion (N3): what's read from their file, the face kept beyond the sliders, and
the records both are kept in."""
import json
import os
import tempfile
import time
import types
import unittest
import zlib
from unittest import mock

import helpers  # noqa: F401 - puts the tracker's folder on the path; the PC's real game can't be changed from here on

import face3d
from ts2gen import lxnr

try:
    from studio import savedsim, studio_server as studio
except ImportError:   # (a copy without Studio)
    studio = None

UVS = [(0.1, 0.2, 0.0), (0.3, 0.4, 0.0), (0.5, 0.6, 0.0)]
OFFS = [(0.01, 0.0, -0.002), (0.0, 0.003, 0.0), (0.0, 0.0, 0.0)]
SPEC = {"name": "Mortimer Goth", "sex": "m", "fit": {"uumodnosesmallbig": 0.4}, "tone": 1, "eye": "dkbrown", "brow": "combed", "hair": "black", "v": 2}


def stored(offs=OFFS, keys=(3, 3 | 15 << 16), far=None):
    """A game's stored face record: these offsets for each key (age | sex << 8 | detail << 16)."""
    return lxnr.build(5, sorted(keys), {k: [x for o, uv in zip(far if far and k >> 16 else offs, UVS) for x in (o, uv)] for k in keys})


class Faces:
    """Enough of face3d.GameFaces: three points and one slider, which moves the first of them 1 cm along x at 1."""
    names_sliders = ["uumodnosesmallbig"]

    def __init__(self):
        self.stages = {"%d|%d|0|0" % (a, s): {"uv": [uv[:2] for uv in UVS], "v": [(0, 0, 0)] * 3, "alpha": {}} for a in range(6) for s in (0, 1)}

    def project(self, w, age, s01):
        return [(0.01 * w.get("uumodnosesmallbig", 0.0), 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)]

    def fit_within(self, y, age, s01, limit=1.0, use=None, ridge=0.0):
        return {"uumodnosesmallbig": max(-limit, min(limit, y[0][0] / 0.01))}


@unittest.skipUnless(studio, "the studio folder isn't here")
class OwnShape(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sc = studio.Scenes(tmp.name)
        self.addCleanup(lambda: self.sc.root in studio.SHAPE_ROOTS and studio.SHAPE_ROOTS.remove(self.sc.root))
        studio._SHAPES_READ.clear()

    def test_kept_by_what_is_in_it_and_read_back(self):
        raw = stored()
        sid = studio.save_shape(self.sc, raw)
        self.assertEqual(sid, studio.save_shape(self.sc, raw), "the same shape is kept once")
        self.assertEqual(os.listdir(os.path.join(self.sc.root, "shapes")), [sid + ".face"])
        got = studio.own_shape(sid)
        self.assertEqual(sorted(got), [3, 3 | 15 << 16])
        for a, b in zip(got[3][face3d._key(*UVS[0][:2])], OFFS[0]):
            self.assertAlmostEqual(a, b, 6)
        for no in ("", None, "0" * 16, "../../x", sid.upper() + "x"):
            self.assertIsNone(studio.own_shape(no))

    def test_damaged_ones_are_refused(self):
        raw = stored()
        good = zlib.compress(raw)
        self.assertTrue(studio.read_shape(good, studio.shape_id(raw)))
        far = zlib.compress(stored([(0.2, 0.0, 0.0)] + OFFS[1:]))
        nan = zlib.compress(raw.replace(lxnr.struct.pack("<f", 0.01), lxnr.struct.pack("<f", float("nan"))))
        for bad, why in ((b"", "empty"), (good[:-3], "cut short"), (good + b"x", "more after it"), (far, "20 cm from the head"), (nan, "not a number"),
                         (zlib.compress(stored(keys=(9,))), "an age there isn't"), (zlib.compress(stored(keys=())), "no faces"),
                         (zlib.compress(b"\0" * 5_000_000), "too big"), (zlib.compress(raw[:40]), "a record cut short")):
            with self.subTest(why=why), self.assertRaises(studio.Bad):
                studio.read_shape(bad)
        with self.assertRaises(studio.Bad):   # (renamed: not the one the Sim was saved with)
            studio.read_shape(good, "0" * 16)

    def test_ones_nobody_has_are_tidied_after_a_day(self):
        kept, loose, new = (studio.save_shape(self.sc, stored([(x, 0.0, 0.0)] + OFFS[1:])) for x in (0.01, 0.02, 0.03))
        self.sc.save_photo_sim(dict(SPEC, shape=kept))
        at = lambda s: os.path.join(self.sc.root, "shapes", s + ".face")   # noqa: E731
        for s in (kept, loose):
            os.utime(at(s), (time.time() - 2 * 86400,) * 2)
        studio.save_shape(self.sc, stored([(0.04, 0.0, 0.0)] + OFFS[1:]))
        self.assertEqual([os.path.isfile(at(s)) for s in (kept, loose, new)], [True, False, True])

    def test_drawn_and_written_on_top_of_the_sliders(self):
        planner = types.SimpleNamespace(game_faces=Faces)
        sid = studio.save_shape(self.sc, stored())
        got = studio.shape_points(planner, sid)
        self.assertEqual(list(got), [(3, 0)], "only the ages and sexes it has")
        self.assertAlmostEqual(got[(3, 0)][1][1], 0.003, 6)
        self.assertIsNone(studio.shape_points(planner, "0" * 16), "gone: the sliders' own face")
        spec = studio._photo_spec(dict(SPEC, shape=sid))
        self.assertEqual(studio.photo_parent(spec, 3, planner)["rest"], got)
        base = stored([(0.0, 0.0, 0.0)] * 3, keys=(3,))
        planner.install = None
        with mock.patch.object(savedsim, "_far_offsets", return_value=None):
            raw, _ = savedsim.face_shapes(planner, {"uumodnosesmallbig": 0.5}, base, studio.own_shape(sid))
        now = lxnr.parse(raw)["shapes"][3]
        self.assertAlmostEqual(now[0][0], 0.005 + 0.01, 5)
        self.assertAlmostEqual(now[2][1], 0.003, 5)


@unittest.skipUnless(studio, "the studio folder isn't here")
class CopiedFace(unittest.TestCase):
    def copy(self, offs, keys=(3,), far=None):
        raw = stored(offs, keys, far)
        with mock.patch.object(face3d, "_package_index", return_value=[(face3d.T_LXNR, 1, 1, 0, 0, len(raw), False)]), \
             mock.patch.object(face3d, "read_res", return_value=raw), \
             mock.patch.object(savedsim, "_far_offsets", return_value=(types.SimpleNamespace(uv=UVS), [(0.0, 0.0, 0.0)] * 3)):
            return studio.copied_face(types.SimpleNamespace(game_faces=Faces), "x.package", "m")

    def test_a_face_of_sliders_is_only_sliders(self):
        got = self.copy([(0.013, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)])
        self.assertEqual((got["fit"], got["raw"], got["plain"]), ({"uumodnosesmallbig": 1.3}, None, set()), "past 1 as theirs is, not brought in")

    def test_a_face_the_sliders_cant_make_keeps_the_rest(self):
        got = self.copy([(0.013, 0.0, 0.0), (0.0, 0.004, 0.0), (0.0, 0.0, 0.0)])
        self.assertEqual(got["fit"], {"uumodnosesmallbig": 1.0}, "the sliders within the ordinary range, so there's room to move them")
        rest = studio.read_shape(zlib.compress(got["raw"]))[3]
        self.assertAlmostEqual(rest[face3d._key(*UVS[0][:2])][0], 0.003, 4)
        self.assertAlmostEqual(rest[face3d._key(*UVS[1][:2])][1], 0.004, 4)

    def test_ages_the_game_never_filled_in(self):
        """101 Sims' files have only their grown-up face: the copy has it at every age, and the page is told."""
        gaps = {3: [(0.01, 0.0, 0.0), (0.0, 0.004, 0.0), (0.0, 0.0, 0.0)], 2: [(0.0, 0.0, 0.0)] * 3}
        raw = lxnr.build(5, [2, 3], {k: [x for o, uv in zip(v, UVS) for x in (o, uv)] for k, v in gaps.items()})
        rest, _, plain = studio.face_rest(types.SimpleNamespace(game_faces=Faces), lxnr.parse(raw)["shapes"], {"uumodnosesmallbig": 1.0})
        self.assertEqual((sorted(rest), plain), ([3], {2}))

    def test_no_stored_face(self):
        with mock.patch.object(face3d, "_package_index", return_value=[]):
            self.assertIsNone(studio.copied_face(types.SimpleNamespace(game_faces=Faces), "x.package", "m"))


@unittest.skipUnless(studio, "the studio folder isn't here")
class CopiedLook(unittest.TestCase):
    """What's read of their colours, hair and clothes, and what the page is told couldn't be."""
    OUTFITS = {"000000a0:00000001": ["casie_ambodytux_black", 0, 8, 2, 32, 8, 4], "000000a0:00000002": ["ambodytux_black", 0, 8, 2, 32, 8, 0], "000000a0:00000003": ["amtopshirt_red", 0, 8, 2, 7, 4, 0],
               "000000a0:00000004": ["ambottomjeans_blue", 0, 8, 2, 7, 16, 0], "000000a0:00000005": ["ambodytrunks_red", 0, 4, 2, 8, 8, 0], "000000a0:00000006": ["casie_ambodyodd_red", 0, 8, 2, 64, 8, 4]}

    def look(self, layers, clothes, aged=None, sim=None, pieces=(), faces=None, unread=(False, False)):
        hair = [{"key": "000000b0:00000001", "name": "amhairshort_black", "colour": "black", "sex": "m", "ages": 8, "fam": "f", "cc": False, "tone": ""},
                {"key": "000000b0:00000002", "name": "amhairshort_brown", "colour": "brown", "sex": "m", "ages": 8, "fam": "f", "cc": False, "tone": ""}]
        p = types.SimpleNamespace(install=types.SimpleNamespace(idx={"outfits": self.OUTFITS, "gzps": {}, "overlays": {}, "cc_from": 1}), _hair_db=lambda: {"by_key": {}, "parts": []})
        info = {"sex": "m", "faces": {3: layers} if faces is None else faces, "outfits_by_age": {8: clothes}}
        with mock.patch.object(studio, "_aged", return_value=aged or {"skincolor": "00000001-0000-0000-0000-000000000000", "haircolor": "00000001-0000-0000-0000-000000000000"}), \
             mock.patch.object(studio, "photo_hair_db", return_value={"parts": hair, "by_key": {x["key"]: x for x in hair}}), \
             mock.patch.object(studio, "photo_custom_items", return_value={"skin": [], "hair": [], "eye": [], "makeup": {}}), \
             mock.patch.object(studio, "hat_hair", return_value=None), mock.patch.object(face3d, "stored_pieces", return_value={3: list(pieces)}), \
             mock.patch.object(studio, "_is_cc", return_value=False), mock.patch.object(studio, "worn_looks", return_value=({}, 0)), \
             mock.patch.object(studio, "unread_pieces", side_effect=lambda f, ages: setattr(self, "ages", ages) or unread):
            return studio.copied_look(p, "x", info, dict({"age": "Adult", "genes": {}}, **(sim or {})))

    def test_everything_of_the_games_own(self):
        got, lost = self.look(["amface-s1", "uuface-eye-green", "uuface-browbushy-black", "uuface-beard-black"],
                              {1: {1: "000000b0:00000001", 4: "000000a0:00000003", 16: "000000a0:00000004"}, 32: {1: "000000b0:00000001", 8: "000000a0:00000001"}, 64: {8: "000000a0:00000006"}})
        self.assertEqual(lost, [])
        self.assertEqual((got["tone"], got["eye"], got["brow"], got["beard"], got["hair"], got["style"]), (1, "green", "bushy", "uuface-beard", "black", "000000b0:00000001"))
        self.assertEqual((got["outfit"], got["bottom"]), ("000000a0:00000003", "000000a0:00000004"))
        self.assertEqual(got["wears"], {"formal": ["000000a0:00000002", ""], "underwear": ["000000a0:00000006", ""]}, "the one Create-a-Sim lists, where it lists one; else the Sim's own")
        self.assertEqual(studio._photo_spec(dict(SPEC, **got))["wears"], got["wears"])

    def test_every_piece_of_the_games_make_up(self):
        """(2428) Thirteen are named another way in the game's records, twelve of them with a longer name of Open for Business's own: a copy wears them too."""
        table, n = studio.photo_makeup(), 0
        for kind, items in table.items():
            for tex in items:
                with self.subTest(piece=tex):
                    got, lost = self.look(["amface-s1", "uuface-eye-green", tex, "uuface-browbushy-black"], {})
                    self.assertEqual((got.get("makeup"), lost), ({kind: tex}, []))
                    self.assertEqual(studio._photo_spec(dict(SPEC, **got))["makeup"], {kind: tex})
                    n += 1
        self.assertEqual(n, 53)

    def test_what_couldnt_be_copied_is_said(self):
        got, lost = self.look(["amface-alien", "uuface-stubble1-black", "uuface-beard-black", "amface-statue", "uuoddlayer"],
                              {1: {1: "000000b0:00000009", 8: "000000a0:00000009"}, 8: {8: "000000a0:00000005"}, 512: {1: "000000b0:00000001"}}, aged={"skincolor": "aaaaaaaa-0000-0000-0000-000000000001", "haircolor": "x"})
        self.assertEqual(lost, ["their skin", "their eyes", "some of their facial hair", "their painted face", "some of their face paint or make-up", "their hairstyle",
                                "their everyday and swimwear clothes"])
        self.assertNotIn("wears", got)
        self.assertEqual((got["outfit"], got["style"], got["tone"]), ("", "", 2))


    def test_a_file_without_a_face_for_their_age(self):
        """(2433) BJ Ryan, an adult, has only his elder face's layers: the nearest there are is used, and with none at all it's said."""
        elder = ["emface-s2", "uuface-eye-gray", "uuface-browtweased-grey"]
        got, lost = self.look([], {}, faces={4: elder})
        self.assertEqual((got["eye"], got["brow"], lost), ("gray", "tweased", []))
        self.assertEqual(self.ages, "34", "and what's on that face is looked for at its age")
        got, lost = self.look([], {}, faces={1: ["cuface-s2", "uuface-eye-green"], 4: elder}, sim={"age": "Adult"})
        self.assertEqual(got["eye"], "gray", "the nearer age")
        got, lost = self.look([], {}, faces={})
        self.assertEqual((got["eye"], got["brow"], lost), ("dkbrown", "combed", ["their eyes", "their brows", "their make-up"]))

    def test_shapes_on_the_face_a_copy_cant_wear_are_said(self):
        bare = ["amface-s1", "uuface-eye-green", "uuface-browbushy-black"]
        self.assertEqual(self.look(bare, {}, unread=(True, False))[1], ["their facial hair"])
        self.assertEqual(self.look(bare + ["uuface-stubble1-black"], {}, unread=(True, False))[1], ["some of their facial hair"])
        self.assertEqual(self.look(bare, {}, unread=(False, True))[1], ["some of their jewellery or glasses"])


@unittest.skipUnless(studio, "the studio folder isn't here")
class CharacterFiles(helpers.TempCase):
    """Read from character files laid out as the game's are."""
    @staticmethod
    def face(name, *layers):
        s7 = lambda b: bytes([len(b)]) + b   # (a text with its length first)
        return (s7(b"cMaterialDefinition") + s7(name) + b"numTexturesToComposite" + s7(b"%d" % len(layers))
                + b"".join(s7(b"baseTexture%d" % n) + s7(x.encode()) for n, x in enumerate(layers)))

    def file(self, n, parts):
        return helpers.package(os.path.join(self.tmp, "N001_User%05d.package" % n), [(t, 1, k, d, False) for k, (t, d) in enumerate(parts, 1)])

    def info(self, n, age, sex, *faces):
        return face3d.character_info(self.file(n, [(face3d.T_AGED, helpers.gzps(age=age, gender=sex, name="skin"))] + [(face3d.T_MATD, self.face(*f)) for f in faces]))["faces"]

    def test_a_teen_girls_own_face(self):
        """(2433) The game gives teen girls the women's face texture, so their eyes, brows and make-up were filed as a woman's and a copy lost them."""
        girl = ["afface-s2", "uuface-eye-green", "uuface-lip-black", "uuface-browtweased-blond"]
        woman, old = ["afface-s2", "uuface-eye-gray", "uuface-browbushy-blond"], ["efface-s2", "uuface-eye-gray", "uuface-browbushy-grey"]
        for order in (0, 1):   # (whichever comes first in the file)
            with self.subTest(order=order):
                two = [(b"ss_customFace_0xe0d220f_2_1_cmpm", *girl), (b"ss_customFace_0xe0d2210_3_1_cmpm", *woman)][::-1 if order else 1]
                got = self.info(1 + order, 4, 1, (b"ss_customFace_0xe0d2211_4_1_cmpm", *old), *two)
                self.assertEqual((got[2], got[3], got[4]), (girl, woman, old))
        self.assertEqual(self.info(3, 4, 1, (b"ss_0xd421b06_cmpm", *girl), (b"ss_0xad421b07_cmpm", *old))[2], girl, "materials that say no age (older saves)")
        self.assertNotIn(2, self.info(4, 8, 1, (b"ss_customFace_0xe0d2210_3_1_cmpm", *woman)), "a woman has no teen face")
        boy, man = ["tmface-s2", "uuface-eye-green"], ["amface-s2", "uuface-eye-gray"]
        self.assertEqual(self.info(5, 4, 2, (b"ss_customFace_0xe0d220f_2_1_cmpm", *boy), (b"ss_customFace_0xe0d2210_3_1_cmpm", *man)), {2: boy, 3: man})

    def test_who_has_a_body(self):
        """(2434) the dead ancestors in the game's own family trees are only a name and a picture"""
        self.assertFalse(studio.has_body(self.file(1, [(face3d.T_OBJD, b"\0" * 0x60)])))
        self.assertTrue(studio.has_body(self.file(2, [(face3d.T_OBJD, b"\0" * 0x60), (face3d.T_AGED, helpers.gzps(age=8, gender=1, name="skin"))])))

    def test_shapes_the_copy_cant_read(self):
        s7 = lambda b: bytes([len(b)]) + b   # (a text with its length first)
        shape = lambda name, *more: (face3d.T_SHPE, s7(b"cShape") + s7(name + b"_shpe") + b"".join(map(s7, more)))
        for name, more, ages, want in ((b"##0x7f00ac88!0xcdaf77b2_age4_10", [b"frame", b"lens"], "4", (False, True)), (b"##0x7f00ac88!0xcdaf77b2_age4_00", [b"face"], "4", (False, False)),
                                       (b"#0x7f00ac88!0xcdaf77b2_age4_10", [b"frame"], "3", (False, False)), (b"#0x6f0012ad!age4_10", [b"frame"], "4", (False, False)),
                                       (b"#0x6f0012ad!age3_10", [b"mustache_l1"], "37", (True, False)), (b"0x2d2e5d72_age4_10", [b"beard"], "4", (True, False))):
            with self.subTest(name=name, ages=ages):
                self.assertEqual(studio.unread_pieces(self.file(1, [shape(name, *more)]), ages), want)


@unittest.skipUnless(studio, "the studio folder isn't here")
class Wears(unittest.TestCase):
    def test_the_same_kinds_everywhere(self):
        self.assertEqual(studio.WEARS, savedsim.WEARS)
        self.assertEqual(set(studio.WEARS.values()), set(studio.cc_check.SAVED_WEAR) if hasattr(studio, "cc_check") else set(studio.WEARS.values()))

    def test_checked(self):
        good = {"formal": ["00000001:00000002", ""], "swimwear": ["00000001:00000003", "00000001:00000004"]}
        self.assertEqual(studio._photo_spec(dict(SPEC, wears=good))["wears"], good)
        self.assertNotIn("wears", studio._photo_spec(dict(SPEC, wears={})))
        self.assertNotIn("shape", studio._photo_spec(dict(SPEC, shape="")))
        for bad in ([1], {"maternity": ["00000001:00000002", ""]}, {"formal": "00000001:00000002"}, {"formal": ["00000001:00000002"]}, {"formal": ["../x", ""]}, {"formal": ["00000001:00000002", None]}):
            with self.subTest(bad=bad), self.assertRaises(studio.Bad):
                studio._photo_spec(dict(SPEC, wears=bad))
        for bad in ("../x", "0" * 15, 7):
            with self.subTest(shape=bad), self.assertRaises(studio.Bad):
                studio._photo_spec(dict(SPEC, shape=bad))

    def test_underwear_has_a_list_of_its_own(self):
        idx = {"cc_from": 1, "outfits": {"a": ["afbodyunderwear_white", 0, 8, 1, 64, 8, 0], "b": ["casie_afbodyunderwear_x", 0, 8, 1, 64, 8, 4], "c": ["afbodytowel_x", 0, 8, 1, 64, 8, 9],
                                         "d": ["my set", 1, 8, 1, 64, 8, 0], "e": ["ambodyunderwear_x", 0, 8, 2, 64, 8, 0], "f": ["afbodyrobe_x", 0, 8, 1, 80, 8, 0], "g": ["afbodydress", 0, 8, 1, 7, 8, 0],
                                         "h": ["tfbodyunderwear_x", 0, 4, 1, 64, 8, 0]}}
        p = types.SimpleNamespace(install=types.SimpleNamespace(idx=idx))
        self.assertEqual(studio.underwear_parts(p, 3, "f"), ["f", "a", "d"])
        self.assertEqual(studio.underwear_parts(p, 2, "f"), ["h"])


@unittest.skipUnless(studio, "the studio folder isn't here")
class Switches(unittest.TestCase):
    def test_no_name_is_used_by_two_parts(self):
        """The server's parts run in one namespace, so a second use of a name quietly takes the first one's place (the switch for a copied Sim's own
        face was once called what made shapes' is, and so was on)."""
        import ast
        seen, twice = {}, []
        for part in ("studio_server",) + tuple("server_parts/" + p for p in studio.SERVER_PARTS):
            with open(os.path.join(os.path.dirname(studio.__file__), *part.split("/")) + ".py", encoding="utf-8") as f:
                body = ast.parse(f.read()).body
            names = {n.name for n in body if hasattr(n, "name")} | {t.id for n in body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
            twice += ["%s: %s and %s" % (n, seen[n], part) for n in names if n in seen]
            seen.update((n, part) for n in names if n not in seen)
        self.assertEqual(twice, [])


@unittest.skipUnless(studio, "the studio folder isn't here")
class CopyRoute(unittest.TestCase):
    """POST /api/studio/copysim's own refusals, before anything of theirs is read."""
    def copy(self, sim, **body):
        h = types.SimpleNamespace(_get_planner=lambda: None, _planner_ready=lambda p: False)
        with mock.patch.object(studio, "_sim_in", return_value=(None, "x", sim) if sim else None):
            return studio.copy_sim(h, None, {"hood": "1~N001", "guid": "00000001", **body})

    def test_refusals(self):
        with self.assertRaises(studio.Gone):
            self.copy(None)
        for age in ("Baby", "Toddler", None):
            with self.assertRaisesRegex(studio.Bad, "only children and older"):
                self.copy({"age": age, "guid": "00000001"})
        with mock.patch.object(face3d, "character_file", return_value=None), self.assertRaisesRegex(studio.Bad, "hasn't saved a 3D face"):
            self.copy({"age": "Adult", "guid": "00000001"})
        with mock.patch.object(face3d, "character_file", return_value="x.package"), mock.patch.object(studio, "has_body", return_value=True), self.assertRaisesRegex(studio.Bad, "aren't read yet"):
            self.copy({"age": "Adult", "guid": "00000001"})

    def test_no_body_is_final(self):
        """(2434) no Try again, as it can't help"""
        with mock.patch.object(face3d, "character_file", return_value="x.package"), mock.patch.object(studio, "has_body", return_value=False):
            self.assertEqual(self.copy({"age": "Elder", "guid": "00000001"}), {"error": "the game never made a body for them", "final": True})

    def test_who_is_left_out_of_the_list(self):
        sims = [{"guid": "00000001", "age": "Elder"}, {"guid": "00000002", "age": "Adult"}, {"guid": "00000003", "age": "Toddler"}, {"guid": "00000004", "age": "Adult", "species": "cat"},
                {"guid": "00000005", "age": "Adult"}, {"guid": "00000006", "age": "Adult"}]
        h = types.SimpleNamespace(store=types.SimpleNamespace(stamp=lambda k: 1, hood=lambda k: {"sims": sims}), watcher=types.SimpleNamespace(hood_path=lambda k: "x"))

        def body(f):
            if f == "5":
                raise OSError("in use")
            return f == "2"
        with mock.patch.object(face3d, "hood_characters", return_value={"0000000%d" % n: str(n) for n in range(1, 6)}), mock.patch.object(studio, "has_body", side_effect=body):
            self.assertEqual(studio.cant_copy(h, "1~N001"), {"none": ["00000001"]}, "one the game has open, or with no file, stays in the list and says why")
            self.assertEqual(studio.cant_copy(h, "../x"), {"none": []})


if __name__ == "__main__":
    unittest.main()
