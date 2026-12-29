"""Make for the game (Phase 4b group 4): hairstyles reshaped to a photo Sim's outlines (studio/hairstyles.py), the
checker's rule for the game's models and mesh nodes they copy (cc_check.World.add_copied, copied_digest,
read_copied), and the server's parts that don't need the game (the photo look's kept outlines, the steps a hairstyle is
made and shared with). In memory only: a stand-in for one of the game's hairstyles, nothing read from a real install.
Skipped where the studio folder isn't present."""
import base64
import math
import struct
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)

try:
    from studio import cc_check as cc
    from studio import dbpf_write as w
    from studio import hairstyles as hs
    from studio import recolour as rc
    from studio import studio_server as ss
except ImportError:
    hs = None

S, U, F = 0x0B8BEA18, 0xEB61E4F7, 0xABC78708
GAME = 0x1C0532FA
ZERO = "00000000-0000-0000-0000-000000000000"
FAMILY = "1bfa1cac-5e22-483e-9304-a15a7baf1caf"
STR = (0x53545223, 0x7FC1695F, 1, 0)
COLL = (0x6C4F359D, 0x7FC1695F, 0x0CDBC411, 0)
TXMT = (0x49596978, GAME, 0xFF200001, 0)
TAIL = b"\x07"   # (a byte the face-template layout doesn't have, so only the copy rule takes these as the game's)


def mesh(name, lift=0.0):
    """A small three-group hair mesh (the cap and two strand shells), every point above the head."""
    tri = [(0.0, 0.0, 1.70 + lift), (0.12, 0.0, 1.80 + lift), (0.0, 0.12, 1.85 + lift), (-0.1, -0.05, 1.75 + lift)]
    groups = [{"name": n, "pos": tri, "norm": [(0.0, 0.0, 1.0)] * 4, "uv": [(0.0, 0.0)] * 4, "faces": [0, 1, 2, 0, 2, 3]}
              for n in ("hair", "hairalpha3", "hairalpha5")]
    return w.mesh(name, groups)


def game_part(name, tone, flags=0, age=8):
    return [(U, "age", age), (U, "category", 895), (S, "creator", ZERO), (S, "family", FAMILY), (U, "fitness", 0),
            (U, "flags", flags), (U, "gender", 1), (F, "genetic", 0.0), (S, "hairtone", tone), (S, "name", name),
            (U, "numoverrides", 1), (U, "outfit", 1), (U, "override0resourcekeyidx", 2), (U, "override0shape", 0),
            (S, "override0subset", "hair"), (U, "product", 1), (U, "resourcekeyidx", 0), (U, "shapekeyidx", 1), (S, "type", "skin")]


class FakeGame:
    """One of the game's hairstyles in three colours (one hidden), its model, shapes (the near one and an earlier
    pack's separate far one), mesh nodes and meshes, in memory. teen: the same style (its family) for teens too, a
    model and mesh of their own, and a hidden child copy of it as the game has (r3; skipped)."""

    def __init__(self, far=True, misnamed=False, teen=False):
        P, T = w.PREFIX, cc.T
        self.scenes = {}

        def add(t, d):
            g, i, i2 = cc.name_key(hs._rcol_name(d), t)
            self.scenes[(t, i)] = d
            return (t, GAME, i, i2)

        def level(stem, lift):
            gm = mesh("s2t_" + stem + "_tslocator", lift)
            add(T["GMDC"], gm[4])
            add(T["GMND"], cc.node_bytes(P + "s2t_%s_tslocator_gmnd" % stem, gm[1:4]) + TAIL)
            return add(T["SHPE"], w.shape("s2t_%s_untagged0_shpe" % stem, P + "s2t_%s_tslocator_gmnd" % stem)[4])
        self.shape = level("ghair", 0.0)
        if far:
            level("other" if misnamed else "ghairlod15", 0.01)
        self.cres = add(T["CRES"], cc.model_bytes(P + "s2t_ghair_cres", P + "s2t_ghair", self.shape[1:]) + TAIL)
        self.parts = {"2c17b74a:00000001": game_part("afhairtest_brown", "00000002-0000-0000-0000-000000000000"),
                      "2c17b74a:00000002": game_part("afhairtest_black", "00000001-0000-0000-0000-000000000000"),
                      "2c17b74a:00000003": game_part("afhairtest_hidden", "00000003-0000-0000-0000-000000000000", flags=1)}
        self.lists = {}
        if teen:
            tshape = level("tghair", 0.0)
            level("tghairlod15", 0.01)
            tcres = add(T["CRES"], cc.model_bytes(P + "s2t_tghair_cres", P + "s2t_tghair", tshape[1:]) + TAIL)
            self.parts["2c17b74a:00000011"] = game_part("tfhairtest_brown", "00000002-0000-0000-0000-000000000000", age=4)
            self.parts["2c17b74a:00000012"] = game_part("cfhairtest_brown_clone", "00000002-0000-0000-0000-000000000000", flags=9, age=2)
            self.lists = {k: [tcres, tshape, TXMT] for k in ("2c17b74a:00000011", "2c17b74a:00000012")}

    def part(self, key):
        return self.parts.get(key)

    def parts_list(self, key):
        return self.lists.get(key, [self.cres, self.shape, TXMT])

    def family(self, fam):
        return [k for k, v in self.parts.items() if rc.props_of(v)["family"] == fam]

    def catalogue(self, key):
        if key not in self.parts:
            return None
        items = [(U, "binidx", 2), (S, "creatorid", ZERO), (U, "iconidx", 0), (U, "objectidx", 3), (U, "sortindex", 30),
                 (U, "stringindex", 36), (U, "stringsetidx", 1)]
        g, i = (int(x, 16) for x in key.split(":"))
        return items, [(0, 0, 0, 0), STR, COLL, (cc.T["GZPS"], g, i, 0)]

    def scene(self, t, i):
        return self.scenes.get((t, i))


def world(copies=()):
    wd = cc.World({STR, COLL, TXMT}, {GAME, 0x7FC1695F}, {}, set(), {})
    wd.add_copied(copies)
    return wd


def up(V):
    return [(x * 1.1, y * 1.1, z + 0.01) for x, y, z in V]


@unittest.skipIf(hs is None, "Studio isn't part of this copy")
class Making(unittest.TestCase):
    def test_chain_finds_both_levels_of_detail(self):
        g = FakeGame()
        ch = hs.chain(g, "2c17b74a:00000001")
        self.assertEqual((len(ch["shapes"]), len(ch["nodes"]), len(ch["meshes"])), (2, 2, 2))
        self.assertTrue(ch["base"].endswith("s2t_ghair"))
        self.assertEqual(len(hs.chain(FakeGame(far=False), "2c17b74a:00000001")["meshes"]), 1)

    def test_colours_are_the_shown_ones_of_that_style(self):
        g = FakeGame()
        got = hs.colours(g, "2c17b74a:00000001", hs.chain(g, "2c17b74a:00000001"))
        self.assertEqual([k for k, _i, _r in got], ["2c17b74a:00000001", "2c17b74a:00000002"])

    def test_passes_the_checker_only_with_the_games_own_copies(self):
        got = hs.make(FakeGame(), "2c17b74a:00000001", up, "Bea", "ab12")
        raw = w.package_bytes(got["resources"])
        self.assertFalse(cc.check(raw, world()).ok, "a model of its own isn't taken without the game's to compare")
        rep = cc.check(raw, world(got["copied"]))
        self.assertTrue(rep.ok, rep.problems)
        kinds = sorted(cc.NAMES[r[0]] for r in got["resources"])
        for k, n in (("CRES", 1), ("SHPE", 2), ("GMND", 2), ("GMDC", 2), ("GZPS", 2), ("BINX", 2), ("3IDR", 4)):
            self.assertEqual(kinds.count(k), n, k)
        self.assertEqual(got["parts"], 2)
        self.assertEqual(hs.make(FakeGame(), "2c17b74a:00000001", up, "Bea", "ab12")["resources"], got["resources"], "the same every time")

    def test_a_changed_copy_is_refused(self):
        got = hs.make(FakeGame(), "2c17b74a:00000001", up, "Bea", "ab12")
        res = [r[:4] + (r[4][:-1] + b"\x09",) if r[0] == cc.T["CRES"] else r for r in got["resources"]]
        rep = cc.check(w.package_bytes(res), world(got["copied"]))
        self.assertFalse(rep.ok)
        self.assertIn("isn't laid out the way the tracker makes it", " ".join(rep.problems))

    def test_names_are_its_own_and_links_follow_them(self):
        got = hs.make(FakeGame(), "2c17b74a:00000001", None, "Bea", "ab12")
        self.assertTrue(got["name"].startswith("s2t_bea_hairtest_hsab12"))
        for t, g, i, i2, d in got["resources"]:
            if t in (cc.T["CRES"], cc.T["SHPE"], cc.T["GMND"], cc.T["GMDC"]):
                names = [x[2] for x in cc.scene_names(d)]
                self.assertTrue(names and all(n.startswith(w.PREFIX + got["name"]) for n in names), names)
                self.assertNotIn(b"s2t_ghair", d.replace(b"s2t_ghair\x00", b""), "no game name left but the model's node")
                self.assertEqual(cc.name_key(hs._rcol_name(d), t), (g, i, i2))
        far = [hs._rcol_name(r[4]) for r in got["resources"] if r[0] == cc.T["SHPE"]]
        self.assertEqual(sorted(n[len(w.PREFIX + got["name"]):] for n in far), ["_untagged0_shpe", "lod15_untagged0_shpe"])

    def test_parts_point_at_the_new_model_and_keep_the_games_material(self):
        got = hs.make(FakeGame(), "2c17b74a:00000001", None, "Bea", "ab12")
        cres = next(r[:4] for r in got["resources"] if r[0] == cc.T["CRES"])
        parts = [r for r in got["resources"] if r[0] == cc.T["GZPS"]]
        lists = {r[2]: r[4] for r in got["resources"] if r[0] == cc.T["3IDR"]}
        for p in parts:
            props = rc.props_of(rc.cpf_items(p[4]))
            self.assertEqual(props["family"], got["family"])
            self.assertEqual(props["creator"], ZERO)
            self.assertNotIn("product", props)
            refs = [struct.unpack_from("<4I", lists[p[2]], 12 + 16 * k) for k in range(3)]
            self.assertEqual(refs[0], cres)
            self.assertEqual(refs[2], TXMT)

    def test_mesh_points_move_and_nothing_else(self):
        g = FakeGame()
        old = hs.chain(g, "2c17b74a:00000001")["meshes"][0]
        new = hs.moved_mesh(old, up)
        self.assertEqual(len(new), len(old))
        for a, b in zip(hs.points(old), hs.points(new)):
            for p, q in zip(up([a])[0], b):
                self.assertAlmostEqual(p, q, places=5)
        self.assertEqual(hs.moved_mesh(old, lambda V: V), old)
        with self.assertRaises(hs.HairstyleError):
            hs.moved_mesh(old, lambda V: [(x, y, z + 20) for x, y, z in V])

    def test_refusals(self):
        with self.assertRaisesRegex(hs.HairstyleError, "can't find"):
            hs.make(FakeGame(), "2c17b74a:00000099", None, "Bea", "ab12")
        g = FakeGame()
        g.catalogue = lambda key: None
        with self.assertRaisesRegex(hs.HairstyleError, "catalogue entry"):
            hs.make(g, "2c17b74a:00000001", None, "Bea", "ab12")
        g = FakeGame()
        del g.scenes[next(k for k in g.scenes if k[0] == cc.T["GMDC"])]
        with self.assertRaisesRegex(hs.HairstyleError, "mesh"):
            hs.chain(g, "2c17b74a:00000001")

    def test_recolours_in_downloads_arent_taken_for_the_games(self):
        """(2231) A recolour set joins the game's own family; a new shape made with it had no entry of the game's, and the style was refused."""
        src = hs.GameSource.__new__(hs.GameSource)
        src.ins, src._fam = mock.Mock(idx={"gzps": {"a": ["game", 0, "fam"], "b": ["set", 5, "fam"], "c": ["game too", 1, "fam"]}, "cc_from": 5}), None
        self.assertEqual(src.family("fam"), ["a", "c"])
        self.assertEqual(rc.InstallSource.family(src, "fam"), ["a", "b", "c"], "a recolour still takes them")

    def test_other_ages_join_its_family(self):
        """(17 Dec) with move_for, the style's other ages (each its own model and mesh) are made too, in the same family,
        so a Sim keeps it growing up; hidden copies are skipped, and nothing changes without move_for."""
        key, seen = "2c17b74a:00000001", []
        plain = hs.make(FakeGame(), key, up, "Bea", "ab12")
        self.assertEqual(hs.make(FakeGame(teen=True), key, up, "Bea", "ab12")["resources"], plain["resources"])
        self.assertEqual(plain["ages"], [8])
        got = hs.make(FakeGame(teen=True), key, up, "Bea", "ab12", move_for=lambda bits: seen.append(bits) or up)
        self.assertEqual((got["ages"], seen, got["parts"]), ([8, 4], [4], 3))
        self.assertEqual(got["resources"][:len(plain["resources"])], plain["resources"], "the adults' part as before")
        rep = cc.check(w.package_bytes(got["resources"]), world(got["copied"]))
        self.assertTrue(rep.ok, rep.problems)
        kinds = sorted(cc.NAMES[r[0]] for r in got["resources"])
        self.assertEqual((kinds.count("CRES"), kinds.count("GMDC"), kinds.count("GZPS")), (2, 4, 3))
        fams = {rc.props_of(rc.cpf_items(r[4]))["family"] for r in got["resources"] if r[0] == cc.T["GZPS"]}
        self.assertEqual(fams, {got["family"]})
        teen = [hs._rcol_name(r[4]) for r in got["resources"] if r[0] == cc.T["CRES"]][1]
        self.assertEqual(teen, w.PREFIX + got["name"] + "_t_cres")
        g = FakeGame(teen=True)
        self.assertEqual(hs.other_ages(g, "2c17b74a:00000011", hs.chain(g, "2c17b74a:00000011")), [(8, "2c17b74a:00000001")], "from a teen's style, the adults'")

    def test_an_age_turned_down_is_left_out(self):
        key = "2c17b74a:00000001"
        plain = hs.make(FakeGame(), key, up, "Bea", "ab12")
        got = hs.make(FakeGame(teen=True), key, up, "Bea", "ab12", move_for=lambda bits: up, accept=lambda r, c: False)
        self.assertEqual((got["resources"], got["ages"]), (plain["resources"], [8]))

        def refuse(bits):
            raise hs.HairstyleError("that age's head couldn't be read")
        self.assertEqual(hs.make(FakeGame(teen=True), key, up, "Bea", "ab12", move_for=refuse)["ages"], [8])
        g = FakeGame(teen=True)
        del g.scenes[next(k for k, d in g.scenes.items() if k[0] == cc.T["GMDC"] and b"tghair" in d)]
        self.assertEqual(hs.make(g, key, up, "Bea", "ab12", move_for=lambda bits: up)["ages"], [8], "a teen mesh missing")

    def test_saved_and_undone_since_sitting_b(self):
        """(8.07) made hairstyles passed Sitting B, so their models and mesh nodes go in; face templates stay held by FACE."""
        import os
        import tempfile
        self.assertTrue(ss.HAIRSTYLES_IN_GAME)
        self.assertNotIn(cc.T["CRES"], cc.AWAITING_GAME_TEST)
        self.assertNotIn(cc.T["GMND"], cc.AWAITING_GAME_TEST)
        self.assertIn(cc.T["FACE"], cc.AWAITING_GAME_TEST)
        got = hs.make(FakeGame(), "2c17b74a:00000001", up, "Bea", "ab12")
        with tempfile.TemporaryDirectory() as tmp:
            dl, home = os.path.join(tmp, "Downloads"), os.path.join(tmp, "made")
            os.makedirs(dl)
            made = w.MadeFolder(dl, home, lambda: False)
            saved = made.save("Sims 2 Tracker Bea hairstyle", w.package_bytes(got["resources"]), world(got["copied"]), "the hairstyle", kind="hairstyle")
            path = os.path.join(dl, w.FOLDER, saved["file"])
            self.assertTrue(os.path.isfile(path))
            made.undo(saved["file"], "downloads")
            self.assertFalse(os.path.exists(path))
            with mock.patch.object(cc, "AWAITING_GAME_TEST", cc.AWAITING_GAME_TEST | {cc.T["CRES"]}):   # (held, as before 8.07)
                with self.assertRaisesRegex(w.Refused, "only after"):
                    made.save("Sims 2 Tracker Bea hairstyle", w.package_bytes(got["resources"]), world(got["copied"]), "the hairstyle", kind="hairstyle")


def shape_with(name, node, parts):
    """A shape like dbpf_write.shape, with each mesh group's material named in it (parts: [(group, material)])."""
    body = w.s7("cReferentNode") + struct.pack("<2I", 0, 1) + w.s7("cObjectGraphNode") + struct.pack("<3I", 0, 4, 0) + w.s7("")
    body += struct.pack("<2I", 0, 1) + bytes([0, 0, 0, 0, 1]) + w.s7(node) + struct.pack("<I", len(parts))
    body += b"".join(w.s7(g) + w.s7(m) + bytes(9) for g, m in parts)
    return w.rcol(cc.T["SHPE"], name, 8, body)[1]


@unittest.skipIf(hs is None, "Studio isn't part of this copy")
class GameSlips(unittest.TestCase):
    """(17 Dec 2026) The top hat's and crown's slips in the game's own files, mended in the copy only with
    GAME_SLIPS_IN_GAME on (on in 8.11, after a made top hat and crown were worn right on the Legacy copy)."""

    def test_stale_material_key_follows_the_full_one(self):
        full = TXMT[:3] + (0x5A509D88,)
        g = FakeGame()
        g.lists = {k: [g.cres, g.shape, full, TXMT] for k in g.parts}
        wd = cc.World({STR, COLL, full}, {GAME, 0x7FC1695F}, {}, set(), {})
        with mock.patch.object(hs, "GAME_SLIPS_IN_GAME", False):
            got = hs.make(g, "2c17b74a:00000001", up, "Bea", "ab12")
        wd.add_copied(got["copied"])
        rep = cc.check(w.package_bytes(got["resources"]), wd)
        self.assertFalse(rep.ok, "off: refused as the game's file has it")
        self.assertIn("needs a material", " ".join(rep.problems))
        with mock.patch.object(hs, "GAME_SLIPS_IN_GAME", True):
            got = hs.make(g, "2c17b74a:00000001", up, "Bea", "ab12")
        rep = cc.check(w.package_bytes(got["resources"]), wd)
        self.assertTrue(rep.ok, rep.problems)
        lists = [r[4] for r in got["resources"] if r[0] == cc.T["3IDR"] and struct.pack("<I", TXMT[2]) in r[4]]
        self.assertTrue(lists)
        for d in lists:
            refs = [struct.unpack_from("<4I", d, 12 + 16 * k) for k in range((len(d) - 12) // 16)]
            self.assertEqual([r for r in refs if r[0] == cc.T["TXMT"]], [full] * 2)
        self.assertEqual(hs._mended_refs([g.cres, g.shape, TXMT]), [g.cres, g.shape, TXMT], "nothing to mend")

    def test_far_shape_takes_the_near_material_the_game_lacks(self):
        node = w.PREFIX + "s2t_ghair_tslocator_gmnd"
        near = shape_with("s2t_ghair_untagged0_shpe", node, [("hair", "afhairtest_red"), ("hat", "afhairtest_crown")])
        far = shape_with("s2t_ghairlod15_untagged0_shpe", node, [("hair", "afhairtest_red"), ("hat", "afhairtest_crown_crown")])
        lacks = cc.name_key("afhairtest_crown_crown", cc.T["TXMT"])[1]

        class Src:
            def ref(self, t, g, i):
                return None if i == lacks else b"txmt"
        got = hs._mended_far_shape(Src(), near, far)
        self.assertEqual(cc.read_rcol(got, cc.T["SHPE"])["block"]["parts"], [("hair", "afhairtest_red"), ("hat", "afhairtest_crown")])
        self.assertEqual(got.replace(w.s7("hat") + w.s7("afhairtest_crown"), w.s7("hat") + w.s7("afhairtest_crown_crown")), far, "only that name changes")

        class Every:
            def ref(self, t, g, i):
                return b"txmt"
        self.assertEqual(hs._mended_far_shape(Every(), near, far), far, "nothing missing, nothing changed")
        self.assertEqual(hs._mended_far_shape(object(), near, far), far)

    def test_on_after_the_game_test(self):
        self.assertTrue(hs.GAME_SLIPS_IN_GAME)   # (on in 8.11: a made crown and top hat worn right on the Legacy copy)


@unittest.skipIf(hs is None, "Studio isn't part of this copy")
class Server(unittest.TestCase):
    G = ss.HAIR_GRID if hs else 0

    def grid(self, ones=()):
        b = bytearray(self.G * self.G // 8)
        for i in ones:
            b[i >> 3] |= 1 << (i & 7)
        return base64.b64encode(bytes(b)).decode()

    def look(self, **fit):
        base = {"hair": self.grid([1]), "known": self.grid([1, 2]), "box": [-0.2, 0.2, 1.5, 1.9], "turn": 0.1, "mid": [0.0, 0.0]}
        base.update(fit)
        return {"v": 1, "hair": [{"turn": 0.1, "grid": self.grid([3]), "fit": base}]}

    def test_photo_look_keeps_a_sound_fit(self):
        got = ss._photo_look(self.look())
        self.assertEqual(got["hair"][0]["fit"]["box"], [-0.2, 0.2, 1.5, 1.9])
        for bad in ({"box": [0.2, -0.2, 1.5, 1.9]}, {"box": [0, 1, 2]}, {"mid": [0.0]}, {"hair": "nope"}, {"turn": "x"}):
            with self.assertRaises(ss.Bad, msg=bad):
                ss._photo_look(self.look(**bad))

    def test_fits_pick_face_on_and_side(self):
        def fit(t):
            return {"hair": "", "known": "", "box": [0, 1, 0, 1], "turn": t, "mid": [0, 0]}
        spec = {"look": {"hair": [{"fit": fit(0.5)}, {"fit": fit(-0.05)}, {"fit": fit(0.2)}, {"fit": fit(0.9)}, {"grid": "x"}]}}
        front, side = ss._hair_fits(spec)
        self.assertEqual((front["turn"], side["turn"]), (-0.05, 0.9))
        self.assertEqual(ss._hair_fits({}), (None, None))
        self.assertEqual(ss._hair_fits({"look": {"hair": [{"fit": fit(0.45)}]}}), (None, None), "between the two: neither")

    def test_turned_reshape_turns_back(self):
        prof = (0.0, 1.7, [0.1] * 32)
        flat = ss.turned_reshape([0.2] + [0.0] * 8, prof)
        turned = ss.turned_reshape([0.2] + [0.0] * 8, prof, 0.0, (0.0, 0.0))
        V = [(0.0, 0.05, 1.95), (0.2, 0.0, 1.7)]
        self.assertEqual(flat(V), turned(V))
        self.assertIsNone(ss.turned_reshape([], prof, 0.7, (0.0, 0.0)))
        spun = ss._turned(ss._turned(V, 0.7, (0.1, 0.0)), -0.7, (0.1, 0.0))
        for a, b in zip(V, spun):
            for p, q in zip(a, b):
                self.assertAlmostEqual(p, q, places=6)

    def test_every_kind_the_made_list_shows_is_kept_in_the_record(self):
        # (16 Dec 2026) "hairstyle" was in MADE_KINDS but not dbpf_write.KINDS, so a made hairstyle's record would have
        # had no kind and missed the made list and its Undo once hairstyles are switched on
        self.assertEqual(set(ss.MADE_KINDS) - set(w.KINDS), set())

    def test_every_kind_make_for_the_game_returns_is_kept_and_undoable(self):
        # (Sitting A, 16 Dec 2026) made glasses and jewellery are "accessories", which neither list held: the record
        # kept no kind and Undo said it had no record of them
        import inspect
        import re
        made = set(re.findall(r'return res, "([a-z]+)"', inspect.getsource(ss._make_resources)))
        self.assertIn("accessories", made)
        self.assertEqual(made - set(ss.MADE_KINDS), set(), "listed and undone in the made list")
        self.assertEqual(made - set(w.KINDS), set(), "kept in the record")

    def test_recipe_kept_for_sharing(self):
        ok = {"age": "Adult", "sex": "f", "steps": [{"shape": [0.1] + [0.0] * (2 * ss.HAIR_SHAPE_K), "turn": 0.7, "mid": [0.0, 0.1]}]}
        self.assertIs(ss._hair_recipe(ok), ok)
        self.assertEqual(ss._make_target("hairstyles", {}), None)
        for bad in (dict(ok, age="Baby"), dict(ok, sex="x"), dict(ok, steps=[{"shape": [9.0] * 9, "turn": 0, "mid": [0, 0]}]),
                    dict(ok, steps=[{"shape": [0.0] * 3, "turn": 0, "mid": [0, 0]}]), dict(ok, steps=[{"shape": [0.0] * 9, "turn": math.inf, "mid": [0, 0]}]),
                    dict(ok, more=1), None):
            with self.assertRaises(ss.Bad, msg=bad):
                ss._hair_recipe(bad)
        from studio import sharing
        kept = sharing.check_recipe({"kind": "hairstyles", "key": "2c17b74a:00000001", "recipe": ok, "name": "Bea", "small": True})
        self.assertEqual(kept["recipe"], ok)
        self.assertEqual(ss._hair_tag(ok["steps"]), ss._hair_tag([dict(s) for s in ok["steps"]]))


if __name__ == "__main__":
    unittest.main()
