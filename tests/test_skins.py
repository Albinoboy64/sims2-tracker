"""Make for the game (Phase 4b group 3): skin tones of the player's own (studio/skins.py) and the checker's rules for
them (cc_check.check_skintone, check_skin_part, check_icon and a skin tone's catalogue entry). In memory only: a
stand-in for the game's skin tone and its parts, materials and textures, nothing read from a real install. Skipped
where the studio folder isn't present."""
import unittest

import helpers  # noqa: F401  (puts the repo on the path)

try:
    from studio import cc_check as cc
    from studio import dbpf_write as w
    from studio import recolour as rc
    from studio import skins as sk
except ImportError:
    sk = None

U, S, F = 0xEB61E4F7, 0x0B8BEA18, 0xABC78708
MESH = 0x1C0532FA
ZERO = "00000000-0000-0000-0000-000000000000"
MEDIUM = "00000002-0000-0000-0000-000000000000"
SKIN_FACE = (213, 160, 130)    # (a game tone's face colour, as sRGB)


def part(name, outfit, age, gender, inst, fitness=0):
    """One of the game's skin parts (the base game's form), its list of parts naming the game's model, shape and the
    tone's material."""
    items = [(U, "age", age), (U, "category", 128), (S, "creator", ZERO), (S, "family", "21afb87c-e872-4f4c-af3c-c3685ed4e220"),
             (U, "fitness", fitness), (U, "flags", 0 if outfit == 2 else 9), (U, "gender", gender), (F, "genetic", 0.0),
             (S, "hairtone", ZERO), (S, "name", name), (U, "numoverrides", 1), (U, "outfit", outfit), (U, "override0resourcekeyidx", 2),
             (U, "override0shape", 0), (S, "override0subset", {1: "hair", 2: "face"}.get(outfit, "body")), (U, "parts", outfit),
             (U, "priority", 0), (U, "resourcekeyidx", 0), (U, "shapekeyidx", 1), (U, "shoe", 0), (S, "skintone", MEDIUM),
             (U, "species", 1), (S, "type", "skin"), (U, "version", 2)]
    refs = [(cc.T["CRES"], MESH, 0xFF000000 | inst, 0), (cc.T["SHPE"], MESH, 0xFF100000 | inst, 0),
            (cc.T["TXMT"], MESH, 0xFF200000 | (inst % 3), 0)]
    return name, (items, rc.props_of(items), refs)


AGES = ((32, 3, "bu"), (1, 3, "pu"), (2, 3, "cu"), (4, 1, "tf"), (4, 2, "tm"), (8, 1, "af"), (8, 2, "am"), (16, 1, "ef"), (16, 2, "em"))
TEXTURES = ("afface-s2", "uubody-s2", "uubald-s2")


class FakeGame:
    install = "fake"

    def __init__(self, size=16, drop_age=None):
        parts = dict(part("CASIE_%sface_s2" % p, 2, a, g, k) for k, (a, g, p) in enumerate(AGES) if a != drop_age)
        parts.update([part("CASIE_aftopnaked_nude_s2", 4, 8, 1, 20), part("CASIE_afhairbald_skin_s2", 1, 8, 1, 21)])
        self._tones = {MEDIUM: ("Medium", 0.3, parts)}
        self.mats = {}
        for k, tex in enumerate(TEXTURES):
            m = w.material("s2t_m%d" % k, "SimStandardMaterial", [("stdMatBaseTextureName", tex)], [tex])
            self.mats[0xFF200000 | k] = cc.read_rcol(m[4], cc.T["TXMT"])["block"]
        px = bytearray()
        for k in range(size * size):
            px += bytes((240, 240, 238, 255)) if k < size else bytes(min(255, c + (k % 5) * 3) for c in SKIN_FACE) + b"\xff"   # (the first row an eye's white)
        self.px = (size, size, bytes(px))

    def tones(self):
        return self._tones

    def tone(self, key):
        return self._tones.get(key)

    def material(self, ref):
        return self.mats.get(ref[2])

    def texture(self, name, want=1024):
        return self.px if name in TEXTURES else None


GAME_KEYS = ({(cc.T["CRES"], MESH, 0xFF000000 | k, 0) for k in range(32)} | {(cc.T["SHPE"], MESH, 0xFF100000 | k, 0) for k in range(32)}
             | {(cc.T["TXMT"], MESH, 0xFF200000 | k, 0) for k in range(3)}) if sk else set()


def world():
    return cc.World(game=GAME_KEYS, game_groups={MESH}, downloads={})


def make(target=(150, 100, 80), genetic=0.0, game=None, label="Bea"):
    sk._made.clear()
    return sk.make(game or FakeGame(), MEDIUM, target, label, genetic)


def changed(got, kind, change):
    """The package with one resource's property set changed."""
    out = []
    for r in got["resources"]:
        if r[0] == kind:
            r = r[:4] + (rc.cpf_bytes([(t, k, change.get(k, v)) for t, k, v in rc.cpf_items(r[4])]),)
        out.append(r)
    return out


@unittest.skipIf(sk is None, "Studio isn't part of this copy")
class Making(unittest.TestCase):
    def test_passes_the_checker(self):
        got = make()
        rep = cc.check(w.package_bytes(got["resources"]), world())
        self.assertTrue(rep.ok, rep.problems)
        kinds = sorted(cc.NAMES[r[0]] for r in got["resources"])
        self.assertEqual(kinds.count("GZPS"), 11)
        self.assertEqual(kinds.count("TXTR"), 3)
        self.assertEqual(kinds.count("SKIN"), 1)
        self.assertEqual([k for k in kinds if k in ("BINX", "IMG", "STR#")], ["BINX", "IMG", "STR#"])
        self.assertEqual(got["parts"], 11)
        self.assertEqual(make()["resources"], got["resources"], "the same every time")

    def test_the_record_is_the_games_form(self):
        got = make(genetic=0.45)
        rec = rc.props_of(rc.cpf_items(next(r for r in got["resources"] if r[0] == sk.SKIN)[4]))
        self.assertEqual({k: v for k, v in rec.items() if k not in ("family", "genetic", "name")},
                         {"age": 63, "creator": cc.TRACKER_CREATOR, "flags": 0, "gender": 3, "preview": "", "product": 0,
                          "species": 1, "type": "skintone", "version": 6})
        self.assertAlmostEqual(rec["genetic"], 0.45, places=5)
        self.assertEqual(rec["name"], "Bea")
        self.assertEqual(rec["family"], got["family"])
        self.assertNotEqual(make(genetic=0.0)["family"], got["family"], "a different value is a different tone")

    def test_the_record_reads_as_custom_content(self):
        """(Sitting B, r22) the made tones weren't in Create-a-Sim's custom skins list: with no creator and no product
        number the game counts a tone as its own, and that list leaves its own out. Body Shop's carry both."""
        got = make()
        rec = rc.props_of(rc.cpf_items(next(r for r in got["resources"] if r[0] == sk.SKIN)[4]))
        self.assertNotEqual(rec.get("creator"), ZERO)
        self.assertEqual(rec.get("product"), 0)
        self.assertEqual(cc.TRACKER_CREATOR, "47637589-4806-4c6a-bbdf-2c6b1c5259a5", "made up once, kept")

    def test_a_clashing_name_steps_to_a_free_one(self):
        """(Sitting B) "Porcelain" was refused: one made material's 24-bit ID was a game material's. The tone now takes
        the next free name by itself, keeping the name the player gave it; only when every try clashes is it refused."""
        plain = make()
        mat = next(r for r in plain["resources"] if r[0] == cc.T["TXMT"])
        busy = cc.World(game=GAME_KEYS | {(mat[0], MESH, mat[2], 0)}, game_groups={MESH}, downloads={})   # (any group clashes)
        sk._made.clear()
        got = sk.make(FakeGame(), MEDIUM, (150, 100, 80), "Bea", 0.0, clash=busy.clash)
        self.assertEqual(got["name"], plain["name"] + "_2")
        self.assertTrue(cc.check(w.package_bytes(got["resources"]), busy).ok)
        self.assertFalse(cc.check(w.package_bytes(plain["resources"]), busy).ok, "the first name really clashes")
        rec = rc.props_of(rc.cpf_items(next(r for r in got["resources"] if r[0] == sk.SKIN)[4]))
        self.assertEqual(rec["name"], "Bea")
        self.assertNotEqual(got["family"], plain["family"])
        sk._made.clear()
        self.assertEqual(sk.make(FakeGame(), MEDIUM, (150, 100, 80), "Bea", 0.0, clash=world().clash)["resources"],
                         plain["resources"], "nothing clashing: the same as before")
        with self.assertRaisesRegex(sk.SkinError, "clash"):
            sk.make(FakeGame(), MEDIUM, (150, 100, 80), "Bea", 0.0, clash=lambda t, i: "game")

    def test_parts_wear_the_new_tone(self):
        got = make()
        for r in got["resources"]:
            if r[0] != cc.T["GZPS"]:
                continue
            p = rc.props_of(rc.cpf_items(r[4]))
            self.assertEqual(p["skintone"], got["family"])
            self.assertNotIn("version", p)
            self.assertTrue(p["name"].startswith("s2t_bea_skin_"))
            refs = cc.read_idr(next(x for x in got["resources"] if x[0] == cc.T["3IDR"] and x[2] == r[2])[4])
            self.assertEqual(refs[0][1:3], (MESH, refs[0][2]), "the game's own model")
            self.assertEqual(refs[2][1], w.GROUP, "its own material")

    def test_catalogue_entry_is_body_shops(self):
        got = make()
        binx = next(r for r in got["resources"] if r[0] == cc.T["BINX"])
        p = rc.props_of(rc.cpf_items(binx[4]))
        refs = [tuple(x) for x in cc.read_idr(next(r for r in got["resources"] if r[0] == cc.T["3IDR"] and r[2] == binx[2])[4])]
        self.assertEqual(refs[p["binidx"]], sk.SKIN_BIN)
        self.assertEqual(refs[p["objectidx"]][0], sk.SKIN)
        self.assertEqual(refs[p["iconidx"]][0], cc.T["IMG"])
        self.assertEqual([x[0] for x in refs[:3]], [cc.T["CRES"], cc.T["SHPE"], cc.T["TXMT"]], "the first part's, as Body Shop's")
        cc.check_icon(sk.icon((150, 100, 80)))

    def test_whites_stay_and_skin_moves(self):
        game = FakeGame(size=8)
        w0, h0, px = game.px
        out = sk.shift(w0, h0, px, rc.lab(SKIN_FACE), rc.lab((90, 60, 45)))
        self.assertEqual(out[:4], px[:4], "an eye's white is the game's")
        self.assertLess(out[8 * 4 * 2], px[8 * 4 * 2], "skin is darker")

    def test_scale_and_nearest(self):
        class Four(FakeGame):
            def __init__(self):
                super().__init__()
                self.faces = {"00000001-0000-0000-0000-000000000000": (235, 200, 175), MEDIUM: SKIN_FACE,
                              "00000003-0000-0000-0000-000000000000": (170, 115, 85), "00000004-0000-0000-0000-000000000000": (95, 60, 45)}
                self._tones = {f: ("T", sk.GAME_TONES[f], self._tones[MEDIUM][2]) for f in self.faces}

            def texture(self, name, want=1024):
                return None

        from unittest import mock
        four = Four()
        with mock.patch.object(sk, "face_lab", lambda src, key: rc.lab(four.faces[key])):
            self.assertEqual(sk.genetic_on_scale(four, (235, 200, 175)), 0.1)
            self.assertEqual(sk.genetic_on_scale(four, (60, 40, 30)), 0.9, "darker than Dark: kept at 0.9")
            mid = sk.genetic_on_scale(four, (190, 135, 105))
            self.assertTrue(0.3 < mid < 0.6, mid)
            self.assertEqual(sk.nearest_tone(four, (100, 62, 44)), "00000004-0000-0000-0000-000000000000")

    def test_refused(self):
        with self.assertRaises(sk.SkinError):
            make(genetic=0.95)
        with self.assertRaises(sk.SkinError):
            make(target={"textures": []})
        with self.assertRaises(sk.SkinError):
            make(game=FakeGame(drop_age=32))   # (no baby's face)
        with self.assertRaises(sk.SkinError):
            sk.plan(FakeGame(), "00000009-0000-0000-0000-000000000000")

    def test_waits_for_its_game_test(self):
        self.assertTrue(sk.ON)   # (on in 8.11 after the 17-18 Dec Legacy copy sittings)
        self.assertNotIn(sk.SKIN, cc.AWAITING_GAME_TEST)
        self.assertEqual(cc.T["SKIN"], sk.SKIN)
        self.assertEqual(cc.SKIN_BIN, sk.SKIN_BIN)


@unittest.skipIf(sk is None, "Studio isn't part of this copy")
class Checker(unittest.TestCase):
    def test_refuses_a_record_unlike_the_games(self):
        got = make()
        for change in ({"flags": 1}, {"age": 127}, {"species": 2}, {"genetic": 0.05}, {"genetic": 0.95}, {"family": MEDIUM},
                       {"family": ZERO}, {"name": ""}, {"creator": "11111111-0000-0000-0000-000000000000"},
                       {"creator": ZERO}, {"product": 1}, {"version": 1}):
            with self.subTest(change=change):
                self.assertFalse(cc.check(w.package_bytes(changed(got, sk.SKIN, change)), world()).ok)

    def test_refuses_parts_not_for_its_tone(self):
        got = make()
        for change in ({"skintone": MEDIUM}, {"genetic": 0.5}, {"species": 2}):
            with self.subTest(change=change):
                self.assertFalse(cc.check(w.package_bytes(changed(got, cc.T["GZPS"], change)), world()).ok)

    def test_refuses_a_tone_without_every_age(self):
        got = make()
        res, gone = [], None
        for r in got["resources"]:
            if r[0] == cc.T["GZPS"] and gone is None and rc.props_of(rc.cpf_items(r[4])).get("outfit") == 2:
                gone = r[2]
                continue
            if r[0] == cc.T["3IDR"] and r[2] == gone:
                continue
            res.append(r)
        rep = cc.check(w.package_bytes(res), world())
        self.assertFalse(rep.ok)
        self.assertIn("every age", rep.problems[0])

    def test_refuses_a_picture_without_a_tone(self):
        got = make()
        no_tone = [r for r in got["resources"] if r[0] not in (sk.SKIN, cc.T["BINX"]) and not (r[0] == cc.T["3IDR"] and any(
            b[0] == cc.T["BINX"] and b[2] == r[2] for b in got["resources"]))]
        rep = cc.check(w.package_bytes(no_tone), world())
        self.assertFalse(rep.ok)
        self.assertIn("picture", rep.problems[0])

    def test_refuses_a_bad_picture(self):
        for bad in (b"not a png", sk.png(32, 32, [b"\0" * 96] * 32), sk.icon((1, 2, 3))[:-20]):
            with self.subTest(bad=bad[:12]):
                with self.assertRaises(cc.Bad):
                    cc.check_icon(bad)

    def test_saving_is_held_back_while_skin_waits(self):
        """Held back while SKIN is in AWAITING_GAME_TEST; taken out in 8.11 after the 17-18 Dec sittings, so saved."""
        import os
        import tempfile
        from unittest import mock
        got = make()
        with tempfile.TemporaryDirectory() as tmp:
            dl = os.path.join(tmp, "Downloads")
            os.makedirs(dl)
            made = w.MadeFolder(dl, os.path.join(tmp, "home"), lambda: False)
            with mock.patch.object(cc, "AWAITING_GAME_TEST", cc.AWAITING_GAME_TEST | {sk.SKIN}):
                with self.assertRaisesRegex(w.Refused, "a skin tone goes into the game only after"):
                    made.save("Sims 2 Tracker Bea skin tone", w.package_bytes(got["resources"]), world(), "the skin tone “Bea”", kind="skin")
            self.assertFalse(os.path.isdir(os.path.join(dl, w.FOLDER)) and os.listdir(os.path.join(dl, w.FOLDER)), "nothing written")
            self.assertNotIn(sk.SKIN, cc.AWAITING_GAME_TEST)
            rec = made.save("Sims 2 Tracker Bea skin tone", w.package_bytes(got["resources"]), world(), "the skin tone “Bea”", kind="skin")
            self.assertTrue(os.path.isfile(os.path.join(dl, w.FOLDER, rec["file"])), rec)


if __name__ == "__main__":
    unittest.main()
