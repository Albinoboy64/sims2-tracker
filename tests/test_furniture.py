"""Make for the game, stage 1: new colours for the game's furniture (studio/furniture.py) and the checker's rules for
object recolours (MMAT). In memory or a temporary folder only: a stand-in for the game's records, materials and
textures, nothing read from a real install. Skipped where the studio folder isn't present (Sims 2 Tracker Classic)."""
import os
import shutil
import tempfile
import unittest
import zlib

import helpers  # noqa: F401  (puts the repo on the path)

try:
    from studio import cc_check as cc
    from studio import dbpf_write as w
    from studio import furniture as fu
    from studio import recolour as rc
except ImportError:
    fu = None

GAME = 0x8C6965AC
SOFA, ARMCHAIR = 0x5AEE2B8A, 0x5AEE2B8B
U, S, I, B = 0xEB61E4F7, 0x0B8BEA18, 0x0C264712, 0xCBA908E1


def record(name, subset, guid=SOFA, default=False, state=-1, flags=0, family=None):
    """One of the game's object recolours, each value of the kind the game's own have."""
    return [(S, "creator", "00000000-0000-0000-0000-000000000000"), (B, "defaultMaterial", default),
            (S, "family", family or "%08x-1111-2222-3333-444444444444" % zlib.crc32((name + subset).encode())),
            (U, "flags", 0), (U, "materialStateFlags", flags), (S, "modelName", "sofatest_cres"), (S, "name", name),
            (U, "objectGUID", guid), (I, "objectStateIndex", state), (S, "subsetName", subset), (S, "type", "modelMaterial")]


class FakeGame:
    def __init__(self, size=16):
        self.recs = [record("sofatest_fabric_red", "fabric", default=True), record("sofatest_fabric_blue", "fabric"),
                     record("sofatest_wood_oak", "frame", default=True), record("sofatest_wood_oak", "frame", guid=ARMCHAIR, default=True),
                     record("sofatest_fabric_red", "fabric", guid=ARMCHAIR, default=True),
                     record("sofatest_lamp_on", "shade", state=1, flags=2), record("sofatest_lamp_off", "shade", default=True)]
        self.mats = {}
        for n in ("sofatest_fabric_red", "sofatest_fabric_blue", "sofatest_wood_oak"):
            tex = n.replace("_", "-")
            self.mats[n] = w.material("s2t_" + n, "StandardMaterial", [("stdMatBaseTextureName", tex), ("stdMatSpecPower", "2")], [tex])
        px = bytearray()
        for k in range(size * size):
            v = 40 + (k * 13) % 150
            px += bytes((v, v // 2, v // 3, 255))
        self.px = (size, size, bytes(px))

    def records(self, model):
        return [(it, rc.props_of(it)) for it in self.recs] if model == "sofatest_cres" else []

    def material(self, name):
        m = self.mats.get(name)
        return m[4] if m else None

    def texture(self, name, want=1024):
        return self.px if name.startswith("sofatest-") else None


def world(**over):
    game = FakeGame()
    mats = {cc.mmat_entry(rc.props_of(r))[0] for r in game.recs}
    fams = {cc.mmat_entry(rc.props_of(r))[1] for r in game.recs}
    crn = cc.ccscan.name_key("sofatest_cres", cc.T["CRES"])
    args = dict(game={(cc.T["CRES"], 0x1C0532FA, crn[1], crn[2])}, game_groups={0x1C0532FA, GAME}, downloads={},
                object_guids={SOFA, ARMCHAIR}, object_materials=mats, material_families=fams)
    args.update(over)
    return cc.World(**args)


def make(target=(40, 90, 200), **kw):
    return fu.make(FakeGame(), "sofatest_cres", target, "Bea", **kw)


@unittest.skipIf(fu is None, "Studio isn't part of this copy")
class Parts(unittest.TestCase):
    def test_parts_with_states_wait(self):
        got = fu.parts(FakeGame(), "sofatest_cres")
        self.assertEqual([p["subset"] for p in got], ["fabric", "frame"])     # (the lamp's shade has a lit state)
        self.assertEqual((got[0]["default"], got[0]["colours"], got[0]["guids"]), ("sofatest_fabric_red", ["sofatest_fabric_red", "sofatest_fabric_blue"], [SOFA, ARMCHAIR]))

    def test_plan(self):
        got = fu.plan(FakeGame(), "sofatest_cres", {"fabric": "sofatest_fabric_blue"})
        self.assertEqual([(p["subset"], p["texture"]) for p in got["parts"]], [("fabric", "sofatest-fabric-blue"), ("frame", "sofatest-wood-oak")])

    def test_refusals(self):
        g = FakeGame()
        for model, starts, why in (("chair_cres", None, "no colours"), ("../x_cres", None, "can't find"), ("sofatest", None, "can't find"),
                                   ("sofatest_cres", {"legs": "x"}, "isn't one of"), ("sofatest_cres", {"fabric": "sofatest_wood_oak"}, "isn't one the game"),
                                   ("sofatest_cres", ["fabric"], "aren't ones"), ("sofatest_cres", {"fabric": 3}, "aren't ones")):
            with self.assertRaisesRegex(fu.FurnitureError, why):
                fu.plan(g, model, starts)
        g.mats.pop("sofatest_wood_oak")
        with self.assertRaisesRegex(fu.FurnitureError, "materials isn't in the game"):
            fu.plan(g, "sofatest_cres")


@unittest.skipIf(fu is None, "Studio isn't part of this copy")
class Making(unittest.TestCase):
    def test_a_colour_for_every_part_and_object_passes_the_checker(self):
        got = make()
        kinds = [r[0] for r in got["resources"]]
        self.assertEqual((kinds.count(cc.T["TXTR"]), kinds.count(cc.T["TXMT"]), kinds.count(cc.T["MMAT"])), (2, 2, 4))
        self.assertEqual((got["parts"], got["objects"]), (2, 2))
        rep = cc.check(w.package_bytes(got["resources"]), world())
        self.assertTrue(rep.ok, rep.problems)
        mm = [rc.props_of(rc.cpf_items(r[4])) for r in got["resources"] if r[0] == cc.T["MMAT"]]
        self.assertEqual({m["defaultMaterial"] for m in mm}, {False})
        self.assertEqual(len({m["family"] for m in mm}), 2)                  # (one family a part, shared by its objects)
        self.assertTrue(all(m["name"].startswith(w.PREFIX + "s2t_bea_sofatest_") for m in mm))
        self.assertEqual(make()["resources"], got["resources"])              # (the same every time)

    def test_a_kept_part_and_the_smaller_format(self):
        got = make({"textures": ["keep", {"style": "ombre", "colour": [10, 20, 30], "second": [200, 200, 200], "amount": 50}]}, small=True)
        self.assertEqual((got["parts"], got["objects"]), (1, 2))
        tex = [cc.read_rcol(r[4], r[0])["block"] for r in got["resources"] if r[0] == cc.T["TXTR"]]
        self.assertEqual([t["format"] for t in tex], [4])
        mm = [rc.props_of(rc.cpf_items(r[4])) for r in got["resources"] if r[0] == cc.T["MMAT"]]
        self.assertEqual({m["subsetName"] for m in mm}, {"frame"})
        self.assertTrue(cc.check(w.package_bytes(got["resources"]), world()).ok)

    def test_starting_from_another_colour_is_another_colour(self):
        a = make(starts={"fabric": "sofatest_fabric_blue"})
        self.assertNotEqual(a["name"], make()["name"])

    def test_previews(self):
        got = fu.previews(FakeGame(), "sofatest_cres", {"textures": [{"colour": [200, 0, 0]}, "keep"]}, size=16)
        self.assertEqual([(k, t) for k, t, _ in got], [(0, "sofatest-fabric-red"), (1, "sofatest-wood-oak")])
        self.assertEqual(got[1][2][2], FakeGame().px[2])                    # (a kept part is the game's own)


@unittest.skipIf(fu is None, "Studio isn't part of this copy")
class Checks(unittest.TestCase):
    def setUp(self):
        self.res = make()["resources"]

    def changed(self, **values):
        """The made package with its first object recolour's values changed (None: left out)."""
        out, done = [], False
        for r in self.res:
            if r[0] == cc.T["MMAT"] and not done:
                items = [(t, k, values.get(k, v)) for t, k, v in rc.cpf_items(r[4]) if values.get(k, 0) is not None]
                r = r[:4] + (rc.cpf_bytes(items),)
                done = True
            out.append(r)
        return out

    def refused(self, res, why, wld=None):
        rep = cc.check(w.package_bytes(res), wld or world())
        self.assertFalse(rep.ok)
        self.assertIn(why, rep.problems[0])

    def test_every_rule(self):
        for values, why in (({"defaultMaterial": True}, "default colour"), ({"flags": 1}, "game's own don't have"),
                            ({"type": "material"}, "game's own don't have"), ({"creator": "12345678-0000-0000-0000-000000000000"}, "game's own don't have"),
                            ({"family": "red"}, "family isn't one"), ({"family": "00000000-0000-0000-0000-000000000000"}, "family isn't one"),
                            ({"subsetName": "legs"}, "doesn't colour"), ({"modelName": "chair_cres"}, "doesn't colour"),
                            ({"objectStateIndex": 2}, "doesn't colour"), ({"materialStateFlags": 2}, "doesn't colour"),
                            ({"objectGUID": 0x77777777}, "isn't installed"), ({"name": "sofatest_fabric_red"}, "its own material"),
                            ({"family": None}, "game's own don't have")):
            self.refused(self.changed(**values), why)

    def test_a_games_family_or_a_value_of_another_kind(self):
        fam = rc.props_of(FakeGame().recs[0])["family"]
        self.refused(self.changed(family=fam), "game's own colour families")
        mm = next(r for r in self.res if r[0] == cc.T["MMAT"])
        items = [(0xABC78708 if k == "flags" else t, k, 0.0 if k == "flags" else v) for t, k, v in rc.cpf_items(mm[4])]
        self.refused([r if r is not mm else r[:4] + (rc.cpf_bytes(items),) for r in self.res], "game's own don't have")
        items = rc.cpf_items(mm[4]) + [(U, "extra", 1)]
        self.refused([r if r is not mm else r[:4] + (rc.cpf_bytes(items),) for r in self.res], "game's own don't have")

    def test_its_id_follows_its_material_and_object(self):
        mm = next(r for r in self.res if r[0] == cc.T["MMAT"])
        self.refused([r if r is not mm else (r[0], r[1], r[2] ^ 1) + r[3:] for r in self.res], "ID doesn't match")

    def test_its_material_must_be_there(self):
        mat = next(r for r in self.res if r[0] == cc.T["TXMT"])
        self.refused([r for r in self.res if r is not mat], "isn't in the package, the game or Downloads")

    def test_a_world_that_knows_no_game_recolours_refuses(self):
        self.refused(self.res, "doesn't colour", world(object_materials=()))


@unittest.skipIf(fu is None, "Studio isn't part of this copy")
class TheWorld(unittest.TestCase):
    def test_from_install_reads_the_games_recolours(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        game = FakeGame()
        mm = [(cc.T["MMAT"], GAME, 0x100 + k, 0, rc.cpf_bytes(r)) for k, r in enumerate(game.recs)]
        bad = (cc.T["MMAT"], GAME, 0x200, 0, rc.cpf_bytes(record("x", "y")[:-1]))      # (not the game's form: left out)
        path = os.path.join(tmp, "Materials.package")
        with open(path, "wb") as f:
            f.write(w.package_bytes(mm + [bad]))
        wld = cc.World.from_install([path], "")
        self.assertEqual(wld.object_materials, world().object_materials)
        self.assertEqual(wld.material_families, world().material_families)
        dl = os.path.join(tmp, "Downloads")
        os.makedirs(dl)
        with open(os.path.join(dl, "someone's.package"), "wb") as f:
            f.write(w.package_bytes([(cc.T["MMAT"], 0x1C050000, 0x300, 0, rc.cpf_bytes(record("cc_red", "fabric")))]))
        self.assertEqual(cc.World.from_install([path], dl).object_materials, wld.object_materials)   # (the game's only)

    def test_saved_recorded_and_undone_as_furniture(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        dl = os.path.join(tmp, "Downloads")
        os.makedirs(dl)
        made = w.MadeFolder(dl, os.path.join(tmp, "data"), lambda: False)
        rec = made.save("Sims 2 Tracker Bea sofa", w.package_bytes(make()["resources"]), world(), "the sofa colour", kind="furniture", full_colour=True)
        self.assertEqual((rec["state"], rec["kind"]), ("saved", "furniture"))
        made.undo("Sims 2 Tracker Bea sofa.package")
        self.assertEqual(os.listdir(os.path.join(dl, w.FOLDER)), [])


# (Phase 6) a painting: a flat picture on the piece's front (+y; the viewer's right -x, up +z), as the game's meshes
# have it, with a back the other way up that must not count
CORNERS = {"tl": (0.0, 0.0, 1.0), "tr": (-1.0, 0.0, 1.0), "br": (-1.0, 0.0, 0.0), "bl": (0.0, 0.0, 0.0)}


class FakePlanner:
    """The 3D files' index for one shape naming its mesh in mixed case, as the game's paintings do."""

    def __init__(self, uvs, back=None):
        pos, uv, faces = [], [], []
        for side, (order, at) in (("front", (("tl", "bl", "br"), ("tl", "br", "tr"))), ("back", (("tl", "br", "bl"), ("tl", "tr", "br")))):
            got = uvs if side == "front" else back
            if got is None:
                continue
            y = 0.0 if side == "front" else -0.05
            for tri in (order, at):
                for c in tri:
                    x, _, z = CORNERS[c]
                    faces.append(len(pos))
                    pos.append((x * (3 if side == "back" else 1), y, z * (3 if side == "back" else 1)))
                    uv.append(got[c])
        mesh = w.mesh("s2t_sofatest_tslocator", [{"name": "fabric", "pos": pos, "norm": [(0.0, 1.0, 0.0)] * len(pos), "uv": uv, "faces": faces}])
        self.res = {("shpe", "sofatest_fabric_shpe"): w.shape("s2t_sofatest_fabric", "SofaTest_tslocator_gmnd")[4],
                    ("gmdc", "sofatest_tslocator_gmdc"): mesh[4]}

    def _objects(self):
        return {"shpe": {n: None for k, n in self.res if k == "shpe"}}

    def _obj_res(self, kind, name):
        return self.res.get((kind, name))


class PaintingGame(FakeGame):
    pieces = fu.GameSource.pieces if fu else None

    def __init__(self, uvs, back=None):
        super().__init__()
        self.planner = FakePlanner(uvs, back)


def uvs(tl, tr, br, bl):
    return {"tl": tl, "tr": tr, "br": br, "bl": bl}


UPRIGHT = uvs((0.25, 0.0), (0.75, 0.0), (0.75, 1.0), (0.25, 1.0))


@unittest.skipIf(fu is None, "Studio isn't part of this copy")
class Paintings(unittest.TestCase):
    def setUp(self):
        keep = dict(fu.PAINTINGS)
        self.addCleanup(lambda: (fu.PAINTINGS.clear(), fu.PAINTINGS.update(keep)))
        fu.PAINTINGS["sofatest_cres"] = ("fabric", "Test painting")

    def box(self, front, back=None):
        return fu.picture_box(PaintingGame(front, back), "sofatest_cres")

    def test_a_mesh_named_in_mixed_case_is_found(self):
        got = PaintingGame(UPRIGHT).pieces("sofatest", ["fabric", "frame"])
        self.assertEqual(len(got), 1)
        self.assertEqual((len(got[0][2]), got[0][3]), (2, 0))

    def test_upright_and_its_box(self):
        self.assertEqual(self.box(UPRIGHT), {"part": 0, "box": [0.25, 0.0, 0.75, 1.0], "turn": 0, "mirror": False})

    def test_turned_mirrored_and_sheared(self):
        cases = [(uvs((1, 0), (1, 1), (0, 1), (0, 0)), 90, False),     # (up is +u, right +v)
                 (uvs((0, 1), (0, 0), (1, 0), (1, 1)), 270, False),    # (up is -u, right -v: Atomic Age kids)
                 (uvs((1, 1), (0, 1), (0, 0), (1, 0)), 180, False),
                 (uvs((1, 0), (0, 0), (0, 1), (1, 1)), 0, True),       # (back to front: Sunset)
                 (uvs((0, 1), (1, 1), (1, 0), (0, 0)), 180, True),     # (upside down only)
                 (uvs((0.3, 0), (1, 0.2), (0.7, 1), (0, 0.8)), 0, False)]   # (sheared: Sophisticated Metro)
        for front, turn, mirror in cases:
            got = self.box(front)
            self.assertEqual((got["turn"], got["mirror"]), (turn, mirror), front)

    def test_only_the_front_counts(self):
        back = uvs((0, 1), (0, 0), (1, 0), (1, 1))   # (bigger, and turned: Gearhead's back)
        self.assertEqual(self.box(UPRIGHT, back)["turn"], 0)

    def test_anything_else_has_none(self):
        self.assertIsNone(fu.picture_box(PaintingGame(UPRIGHT), "chairtest_cres"))
        self.assertIsNone(fu.picture_box(FakeGame(), "sofatest_cres"))          # (no meshes to read)
        self.assertIsNone(self.box(uvs((0.5, 0.5), (0.51, 0.5), (0.51, 0.51), (0.5, 0.51))))   # (almost nothing covered)

    def test_the_games_list(self):
        self.assertEqual(len(fu.PAINTINGS), 29)   # (28 of the game's and this test's own)
        for model, (part, label) in fu.PAINTINGS.items():
            self.assertRegex(model, r"^[a-z0-9]+_cres$")
            self.assertRegex(part, r"^[a-z]+$")
            self.assertTrue(label[:1].isupper() and len(label) <= 40, label)


if __name__ == "__main__":
    unittest.main()
