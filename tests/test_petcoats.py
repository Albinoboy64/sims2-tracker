"""(8.47, OUTSTANDING 20) New coat colours for dogs and cats (studio/petcoats.py) and the checker's rules for them (studio/cc_pets.py). In
memory only: two made-up coats for cats and one more to tell the fur by."""
import unittest

import helpers  # noqa: F401  (puts the repo on the path)

try:
    from studio import cc_check as cc
    from studio import dbpf_write as w
    from studio import petcoats as pc
    from studio import recolour as rc
except ImportError:
    pc = None

U, S, F = 0xEB61E4F7, 0x0B8BEA18, 0xABC78708
SKIN, MAT, CAT = 0x2C17B74A, 0x1C0532FA, 0x7F9C49C4
ZERO = "00000000-0000-0000-0000-000000000000"
STR, COLL = (0x53545223, CAT, 7, 0), (0x6C4F359D, CAT, 0x01020304, 0)
PARTS = (("fubodysm", 8, 1), ("fufacesm", 2, 1), ("futailsm", 320, 1))
SHARED = (180, 40, 60)     # (the tongue: the same in every coat)


class FakeGame(pc.GameSource if pc else object):
    def __init__(self, listed=True):
        self.listed, self.mats, self._coats = listed, {}, {}
        for n, (colour, rgb) in enumerate((("black", (30, 28, 30)), ("white", (230, 228, 226)), ("orange", (200, 120, 50)))):
            parts = []
            for m, (part, where, fur) in enumerate(PARTS):
                name, i = "%s_c%s" % (part, colour), 0x100 + 16 * n + m
                items = [(U, "age", 24), (U, "bin", 0), (U, "category", 7), (U, "coatcolor", n + 1), (S, "creator", ZERO), (S, "family", "0000000%d-1111-2222-3333-444444444444" % n),
                         (U, "flags", 0), (U, "gender", 3), (F, "genetic", 0.0), (S, "hairtone", ZERO), (U, "layer", 0), (U, "materialkeyidx", 0), (S, "name", name), (U, "parts", where),
                         (U, "petcoats", fur), (U, "product", 7), (S, "skintone", ZERO), (U, "species", 8), (U, "subtype", 10), (S, "type", "textureoverlay"), (U, "version", 3)]
                ref = (cc.T["TXMT"], MAT, 0xFF000000 + i, 0)
                tex = name.replace("_", "-")
                self.mats[ref[2]] = cc.read_rcol(w.material("s2t_g%x" % i, "SimStandardMaterial", [("stdMatBaseTextureName", tex), ("stdMatDiffCoef", "1,1,1")], [tex])[4], cc.T["TXMT"])["block"]
                parts.append(("%08x:%08x" % (SKIN, i), items, rc.props_of(items), [ref]))
            self._coats[parts[0][0]] = {"name": colour, "animal": "cats", "parts": parts}
        self.rgb = {"black": (30, 28, 30), "white": (230, 228, 226), "orange": (200, 120, 50)}

    def material(self, ref):
        return self.mats.get(ref[2])

    def catalogue(self, key):
        g, i = (int(x, 16) for x in key.split(":"))
        return [(U, "binidx", 1), (S, "creatorid", ZERO), (U, "iconidx", 0), (U, "objectidx", 2), (U, "sortindex", 5), (U, "stringindex", 6), (U, "stringsetidx", 3)], \
            [(0, 0, 0, 0), COLL, (cc.T["XTOL"], g, i, 0), STR]

    def texture(self, name, want=1024):
        rgb = self.rgb[name.split("-c")[1]]
        return 8, 8, b"".join(bytes(SHARED if k < 16 else rgb) + b"\xff" for k in range(64))


KEY = "%08x:%08x" % (SKIN, 0x100)


def world(copies=()):
    return cc.World({STR, COLL}, {SKIN, MAT, CAT}, {}, set(), {})


@unittest.skipIf(pc is None, "Studio isn't part of this copy")
class PetCoats(unittest.TestCase):
    def test_a_whole_coat_that_passes(self):
        got = pc.make(FakeGame(), KEY, (60, 90, 140), "Bea", small=False)
        rep = cc.check(w.package_bytes(got["resources"]), world())
        self.assertTrue(rep.ok, rep.problems)
        self.assertEqual((got["parts"], got["kind"], got["what"]), (3, "petcoat", "coat for cats"))
        over = [rc.props_of(rc.cpf_items(r[4])) for r in got["resources"] if r[0] == cc.T["XTOL"]]
        self.assertEqual({p["family"] for p in over}, {got["family"]}, "one family, as a pet's description names it")
        self.assertEqual({(p["parts"], p["petcoats"], p["coatcolor"]) for p in over}, {(8, 1, 1), (2, 1, 1), (320, 1, 1)}, "the game's values kept")
        self.assertTrue(all("product" not in p and p["name"].startswith("s2t_bea_black_3c5a8c_") for p in over))
        self.assertEqual(pc.make(FakeGame(), KEY, (60, 90, 140), "Bea", small=False)["resources"], got["resources"], "the same every time")

    def test_only_the_fur_is_painted(self):
        (_, (tw, th, px)), = pc.previews(FakeGame(), KEY, (60, 90, 140))
        self.assertEqual(tuple(px[:3]), SHARED, "the tongue, the same in every coat")
        self.assertGreater(px[4 * 40 + 2], px[4 * 40], "the fur is blue now")
        few = FakeGame()
        few._coats = {KEY: few._coats[KEY]}
        self.assertIsNone(pc.fur(few, "cats", "fubodysm", 8, 8), "with nothing to compare, the whole picture is painted")

    def test_the_name_steps_past_a_clash(self):
        first = {r[2] for r in pc.make(FakeGame(), KEY, (60, 90, 140), "Bea")["resources"] if r[0] == cc.T["TXMT"]}
        got = pc.make(FakeGame(), KEY, (60, 90, 140), "Bea", clash=lambda t, i: i in first)
        self.assertTrue(got["name"].endswith("_sn2"))
        self.assertFalse(first & {r[2] for r in got["resources"]})

    def test_the_checker_refuses_anything_else(self):
        res = pc.make(FakeGame(), KEY, (60, 90, 140), "Bea", small=False)["resources"]
        n = next(k for k, r in enumerate(res) if r[0] == cc.T["XTOL"])

        def with_(**over):
            items = [(t, k, over.get(k, v)) for t, k, v in rc.cpf_items(res[n][4])]
            return cc.check(w.package_bytes(res[:n] + [res[n][:4] + (rc.cpf_bytes(items),)] + res[n + 1:]), world()).problems
        for bad, why in (({"flags": 8}, "never use"), ({"subtype": 12}, "never use"), ({"species": 2}, "."), ({"coatcolor": 40}, "never use"), ({"name": "fubody"}, "isn't named"),
                         ({"family": "x"}, "family ID"), ({"family": "0" * 8 + "-1111-2222-3333-444444444444"}, "more than one pet coat"), ({"parts": 2}, "two pictures")):
            self.assertIn(why, " ".join(with_(**bad)), bad)
        some = [r for r in res if r[0] != cc.T["BINX"]]
        self.assertFalse(cc.check(w.package_bytes(some), world()).ok, "every part must be listed")

    def test_held_until_its_sitting(self):
        from studio import studio_server
        self.assertEqual("pet coat" not in cc.AWAITING_OVERLAYS, studio_server.PETS_IN_GAME, "the checker's hold and the server's switch go together")


if __name__ == "__main__":
    unittest.main()
