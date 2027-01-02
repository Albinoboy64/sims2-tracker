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

    def look(self, layers, clothes, aged=None, sim=None, pieces=()):
        hair = [{"key": "000000b0:00000001", "name": "amhairshort_black", "colour": "black", "sex": "m", "ages": 8, "fam": "f", "cc": False, "tone": ""},
                {"key": "000000b0:00000002", "name": "amhairshort_brown", "colour": "brown", "sex": "m", "ages": 8, "fam": "f", "cc": False, "tone": ""}]
        p = types.SimpleNamespace(install=types.SimpleNamespace(idx={"outfits": self.OUTFITS, "gzps": {}, "overlays": {}, "cc_from": 1}), _hair_db=lambda: {"by_key": {}, "parts": []})
        info = {"sex": "m", "faces": {3: layers}, "outfits_by_age": {8: clothes}}
        with mock.patch.object(studio, "_aged", return_value=aged or {"skincolor": "00000001-0000-0000-0000-000000000000", "haircolor": "00000001-0000-0000-0000-000000000000"}), \
             mock.patch.object(studio, "photo_hair_db", return_value={"parts": hair, "by_key": {x["key"]: x for x in hair}}), \
             mock.patch.object(studio, "photo_custom_items", return_value={"skin": [], "hair": [], "eye": [], "makeup": {}}), \
             mock.patch.object(studio, "hat_hair", return_value=None), mock.patch.object(face3d, "stored_pieces", return_value={3: list(pieces)}), \
             mock.patch.object(studio, "_is_cc", return_value=False), mock.patch.object(studio, "worn_looks", return_value=({}, 0)):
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
        with mock.patch.object(face3d, "character_file", return_value="x.package"), self.assertRaisesRegex(studio.Bad, "aren't read yet"):
            self.copy({"age": "Adult", "guid": "00000001"})


if __name__ == "__main__":
    unittest.main()
