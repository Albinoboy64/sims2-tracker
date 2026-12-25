"""Phase 6 extra: walls and floors of the player's own (studio/coverings.py) and the checker's rules for them
(cc_check.check_covering). In memory only: a stand-in for the game's catalogue, materials and textures, nothing read
from a real install. Skipped where the studio folder isn't present (Sims 2 Tracker Classic)."""
import os
import shutil
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)

try:
    from studio import cc_check as cc
    from studio import coverings as co
    from studio import dbpf_write as w
except ImportError:
    co = None

GAME = 0x7FD5438F
WALL, FLOOR, FENCE, OBJECT = 0x50483280, 0x1048A19F, 0x22222222, 0x33333333


def entry(kind, guid, material, cost=3):
    v = {"type": kind, "name": "Test %s" % kind, "description": "A test.", "guid": guid, "cost": cost, "deprecated": 0,
         "showincatalog": 1, "version": 2, "nicenessmultiplier": 1.0, "crapscore": 0.0, "resourcerestypeid": co.COVER,
         "resourcegroupid": GAME, "resourceid": 0x7048, "stringsetrestypeid": co.STRINGSET, "stringsetgroupid": GAME,
         "stringsetid": 123, "material": material, "subsort": "paint" if kind == "wall" else "wood",
         "surfacetype": "" if kind == "wall" else "wood", "routingcost": 0.0 if kind == "wall" else 1.0,
         "brightness": 5, "filename": "001_" + material}
    return co.entry_xml(v)


class FakeGame:
    def __init__(self):
        self.entries = {"%08x" % WALL: co.entry_props(entry("wall", WALL, "wall_test_cream")),
                        "%08x" % FLOOR: co.entry_props(entry("floor", FLOOR, "floor_test_oak"))}
        self.mats = {"wall_test_cream": w.material("s2t_wall_test_cream", "Wallpaper", [("stdMatBaseTextureName", "wall_test_cream"), ("stdMatAlphaBlendMode", "none")], ["wall_test_cream"]),
                     "floor_test_oak": w.material("s2t_floor_test_oak", "Floor", [("stdMatBaseTextureName", "floor_test_oak"), ("floorMaterialScaleU", "2.0")], ["floor_test_oak"])}

    def items(self):
        return self.entries

    def material(self, name):
        m = self.mats.get(name)
        return m[4] if m else None

    def texture(self, name, want=1024):
        side = 8
        px = bytearray()
        for k in range(side * 2 * side):
            v = 60 + (k * 7) % 120
            px += bytes((v, v, v - 20, 255))
        return (side, 2 * side, bytes(px)) if name == "wall_test_cream" else (side, side, bytes(px[:side * side * 4])) if name == "floor_test_oak" else None


def world(**over):
    args = dict(game={(co.COVER, GAME, 0x7048, 0)}, game_groups={GAME}, downloads={}, object_guids={OBJECT},
                covering_guids={WALL, FLOOR, FENCE})
    args.update(over)
    return cc.World(**args)


def made(key=WALL, target=(200, 180, 150), **kw):
    return co.make(FakeGame(), "%08x" % key, target, kw.pop("label", "Kitchen cream"), kw.pop("taken", {WALL, FLOOR, FENCE, OBJECT}), **kw)


def raw_of(m, change=None):
    res = list(m["resources"])
    if change:
        res = [change(r) for r in res]
    return w.package_bytes(res)


@unittest.skipIf(co is None, "Studio isn't part of this copy")
class Making(unittest.TestCase):
    def test_a_wall_and_a_floor_pass_the_checker(self):
        for key, kind in ((WALL, "wall"), (FLOOR, "floor")):
            m = made(key)
            self.assertEqual(m["what"], kind)
            rep = cc.check(raw_of(m), world())
            self.assertTrue(rep.ok, rep)
            self.assertEqual(sorted(r["kind"] for r in rep.resources), ["COVER", "STR#", "TXMT", "TXTR"])

    def test_sizes_are_the_games_and_dxt1(self):
        m = made(WALL, size=(512, 1024))
        tex = cc.read_rcol(m["resources"][0][4], cc.T["TXTR"])["block"]
        self.assertEqual((tex["width"], tex["height"], tex["format"], tex["levels"]), (512, 1024, 4, 11))
        with self.assertRaises(co.CoveringError):
            made(WALL, size=(256, 256))     # (a wall's texture is twice as tall as it is wide)
        with self.assertRaises(co.CoveringError):
            made(FLOOR, size=(2048, 2048))

    def test_the_entry_is_the_games_layout_with_its_own_values(self):
        m = made(FLOOR, cost=12, description="Made from a photo.")
        e = next(r for r in m["resources"] if r[0] == co.COVER)
        props = cc.read_cpf(e[4], "entry")
        self.assertEqual(list(props), list(co.ENTRY_KEYS))
        self.assertEqual((props["type"], props["cost"], props["guid"], props["resourceid"], props["stringsetid"]),
                         ("floor", 12, m["guid"], e[2], e[2]))
        self.assertEqual((props["surfacetype"], props["routingcost"], props["subsort"]), ("wood", 1.0, "wood"))
        self.assertNotIn(m["guid"], {WALL, FLOOR, FENCE, OBJECT})
        self.assertTrue(props["material"].startswith(w.PREFIX + "s2t_kitchencream_floor_"))

    def test_accents_go_in_as_typed(self):
        """In the entry and in the text list the game reads them from (seen on the Legacy copy, 25 Dec 2026); its names inside the file stay plain."""
        m = made(label="Caf\u00e9 \u0416\u0443\u043a", description="Zo\u00eb\u2019s \u201cŒuvre\u201d \u2013 €5, ğış. \u6a4b")
        rep = cc.check(raw_of(m), world())
        self.assertTrue(rep.ok, rep.problems)
        said = "Zo\u00eb\u2019s \u201cŒuvre\u201d \u2013 €5, ğış."
        entry = cc.read_cpf(next(r for r in m["resources"] if r[0] == co.COVER)[4], "entry")
        texts = next(r for r in m["resources"] if r[0] == co.STRINGSET)
        self.assertEqual((entry["name"], entry["description"]), ("Caf\u00e9 \u0416\u0443\u043a", said))
        self.assertIn(("\x01Caf\u00e9 \u0416\u0443\u043a\0\0\x01%s\0" % said).encode(), texts[4])
        self.assertRegex(m["name"], "^s2t_cafe[0-9a-f]{4}_wall_")
        self.assertNotEqual(m["name"], made(label="Caf\u00e9 \u0414\u043e\u043c")["name"])
        self.assertTrue(made(label="Caf\u00e9")["name"].startswith("s2t_cafe_wall_"))
        for a, b in (("Caf\u00e9".encode(), "Caf\u00e9".encode("latin1")), ("\u0416".encode(), "\u6a4b".encode()), ("\u0416".encode(), b"\xd0")):
            bad = raw_of(m, lambda r, a=a, b=b: r[:4] + (r[4].replace(a, b),) if r[0] in (co.COVER, co.STRINGSET) else r)
            self.assertFalse(cc.check(bad, world()).ok, b)

    def test_the_same_input_makes_the_same_bytes(self):
        self.assertEqual(raw_of(made()), raw_of(made()))

    def test_a_guid_already_taken_is_never_used(self):
        first = made()["guid"]
        again = made(taken={WALL, FLOOR, FENCE, OBJECT, first})["guid"]
        self.assertNotEqual(first, again)
        self.assertNotIn(again, {WALL, FLOOR, FENCE, OBJECT, first})

    def test_a_name_the_game_uses_steps_to_the_next(self):
        # (the game numbers its textures by the same 24-bit name hash, so a made name can land on one of them)
        first = made()
        tex = next(r for r in first["resources"] if r[0] == cc.T["TXTR"])
        game = world(game={(co.COVER, GAME, 0x7048, 0), (cc.T["TXTR"], GAME, tex[2], 0)})
        self.assertIsNotNone(game.clash(tex[0], tex[2]))
        again = made(clash=game.clash)
        self.assertEqual(again["name"], first["name"] + "_2")
        self.assertTrue(cc.check(raw_of(again), game).ok)
        self.assertFalse(cc.check(raw_of(first), game).ok)
        self.assertEqual(made(clash=world().clash)["name"], first["name"])
        with self.assertRaises(co.CoveringError):
            made(clash=lambda t, i: "game")

    def test_bad_requests(self):
        for kw in ({"label": ""}, {"label": "\u6a4b"}, {"cost": 0}, {"cost": 501}, {"subsort": "carpet"}):
            with self.assertRaises(co.CoveringError, msg=kw):
                made(**kw)
        with self.assertRaises(co.CoveringError):
            co.make(FakeGame(), "deadbeef", (1, 2, 3), "x", set())
        with self.assertRaises(co.CoveringError):
            co.make(FakeGame(), "../x", (1, 2, 3), "x", set())

    def test_plan_and_preview(self):
        p = co.plan(FakeGame(), "%08x" % WALL)
        self.assertEqual((p["what"], p["size"], p["sizes"]), ("wall", [256, 512], [[256, 512], [512, 1024]]))
        tw, th, px = co.previews(FakeGame(), "%08x" % WALL, (10, 200, 10))
        self.assertEqual((tw, th, len(px)), (128, 256, 128 * 256 * 4))
        self.assertTrue(all(a == 255 for a in px[3::4]))

    def test_resample(self):
        px = bytes([0, 0, 0, 255, 255, 255, 255, 255] * 2)
        self.assertEqual(co.resample(2, 2, px, 2, 2), px)
        big = co.resample(2, 2, px, 4, 4)
        self.assertEqual(len(big), 64)
        self.assertEqual(big[:4], bytes((0, 0, 0, 255)))


@unittest.skipIf(co is None, "Studio isn't part of this copy")
@unittest.skipIf(co is None, "the studio folder isn't here")
class NearestColours(unittest.TestCase):
    """(Phase 6 stage 7) the game's walls and floors nearest a colour from a photo of a room."""

    def test_colour_of_a_covering(self):
        g = FakeGame()
        from studio import recolour
        lab = co.colour_of(g, "%08x" % WALL)
        want = recolour.mean_lab(*g.texture("wall_test_cream"))
        self.assertEqual(lab, want)
        self.assertIsNone(co.colour_of(g, "%08x" % FENCE), "not in the catalogue")
        self.assertIsNone(co.colour_of(g, "nothex"))
        g.mats["wall_test_cream"] = w.material("s2t_x", "Wallpaper", [("stdMatBaseTextureName", "wall_gone")], ["wall_gone"])
        self.assertIsNone(co.colour_of(g, "%08x" % WALL), "its texture can't be read")

    def test_nearest_first(self):
        from studio import recolour
        labs = {"red": recolour.lab((200, 40, 40)), "cream": recolour.lab((240, 230, 210)), "brick": recolour.lab((170, 70, 50)),
                "navy": recolour.lab((20, 30, 90))}
        self.assertEqual(co.nearest(labs, (190, 50, 45)), ["red", "brick", "cream", "navy"])
        self.assertEqual(co.nearest(labs, (235, 228, 215), most=1), ["cream"])
        self.assertEqual(co.nearest({}, (1, 2, 3)), [])


class Checker(unittest.TestCase):
    def entry_changed(self, **values):
        m = made()
        e = next(r for r in m["resources"] if r[0] == co.COVER)
        props = cc.read_cpf(e[4], "entry")
        props.update(values)
        new = co.entry_xml(props) if set(props) == set(co.ENTRY_KEYS) else None
        return raw_of(m, lambda r: (r[:4] + (new,)) if r[0] == co.COVER else r)

    def test_each_rule_refuses(self):
        cases = [dict(guid=WALL), dict(guid=FENCE), dict(guid=OBJECT), dict(guid=0), dict(type="fence"),
                 dict(version=1), dict(showincatalog=0), dict(deprecated=1), dict(resourceid=5), dict(stringsetid=5),
                 dict(cost=0), dict(subsort="carpet"), dict(surfacetype="wood"), dict(routingcost=1.0),
                 dict(material="wall_test_cream"), dict(name="Changed"), dict(nicenessmultiplier=2.0)]
        for c in cases:
            rep = cc.check(self.entry_changed(**c), world())
            self.assertFalse(rep.ok, c)

    def test_a_guid_in_downloads_is_refused(self):
        g = made()["guid"]
        self.assertFalse(cc.check(raw_of(made()), world(covering_guids={g})).ok)
        self.assertFalse(cc.check(raw_of(made()), world(object_guids={g})).ok)

    def test_texture_size_and_format(self):
        m = made()
        for bad in (w.texture(m["name"], 256, 256, 4, [b"\0" * max(8, ((256 >> k) // 4 or 1) * ((256 >> k) // 4 or 1) * 8) for k in range(8, -1, -1)]),
                    w.texture(m["name"], 256, 512, 1, [b"\0" * (max(1, 256 >> k) * max(1, 512 >> k) * 4) for k in range(9, -1, -1)])):
            raw = raw_of(m, lambda r: bad if r[0] == cc.T["TXTR"] else r)
            self.assertFalse(cc.check(raw, world()).ok)

    def test_a_floor_material_on_a_wall_is_refused(self):
        m = made()
        mat = next(r for r in m["resources"] if r[0] == cc.T["TXMT"])
        block = cc.read_rcol(mat[4], cc.T["TXMT"])["block"]
        name = cc.read_rcol(mat[4], cc.T["TXMT"])["name"][len(w.PREFIX):-len("_txmt")]
        new = w.material(name, "Floor", list(block["props"].items()), block["textures"], description=block["description"])
        self.assertFalse(cc.check(raw_of(m, lambda r: new if r[0] == cc.T["TXMT"] else r), world()).ok)

    def test_nothing_more_in_the_package(self):
        m = made()
        extra = w.text_list([(1, "x", "")])
        raw = w.package_bytes(list(m["resources"]) + [(co.STRINGSET, w.GROUP, 0xFF000001, 0, extra)])
        self.assertFalse(cc.check(raw, world()).ok)

    def test_saving_waits_for_the_game_test(self):
        """Held back while COVER is in AWAITING_GAME_TEST; taken out in 8.04 after Phase 6's Sitting 1, so saved."""
        tmp = tempfile.mkdtemp()
        try:
            dl = os.path.join(tmp, "Downloads")
            os.makedirs(dl)
            made_folder = w.MadeFolder(dl, os.path.join(tmp, "data"), lambda: False)
            with mock.patch.object(cc, "AWAITING_GAME_TEST", cc.AWAITING_GAME_TEST | {cc.T["COVER"]}):
                with self.assertRaises(w.Refused) as e:
                    made_folder.save("wall", raw_of(made()), world())
            self.assertIn("a wall or floor goes into the game only after", str(e.exception))
            self.assertEqual(os.listdir(dl), [])
            self.assertNotIn(cc.T["COVER"], cc.AWAITING_GAME_TEST)
            made_folder.save("wall", raw_of(made()), world())
            self.assertEqual(len(os.listdir(os.path.join(dl, w.FOLDER))), 1)
        finally:
            shutil.rmtree(tmp)

    def test_world_reads_covering_guids(self):
        tmp = tempfile.mkdtemp()
        try:
            game = os.path.join(tmp, "game.package")
            with open(game, "wb") as f:
                f.write(w.package_bytes([(co.COVER, GAME, 0x7048, 0, entry("wall", WALL, "wall_test_cream"))]))
            dl = os.path.join(tmp, "Downloads")
            os.makedirs(dl)
            with open(os.path.join(dl, "cc.package"), "wb") as f:
                f.write(w.package_bytes([(co.COVER, 0x1C0500AA, 0x7049, 0, entry("floor", 0x44444444, "floor_x"))]))
            wld = cc.World.from_install([game], dl)
            self.assertEqual(wld.covering_guids, {WALL, 0x44444444})
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
