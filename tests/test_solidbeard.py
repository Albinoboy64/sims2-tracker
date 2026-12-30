"""A photo Sim's solid beard (P9): what a saved one may hold, the game's own given the photo's outline, how it's drawn, and into the game."""
import math
import os
import sys
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import helpers  # noqa: F401, E402 - (keeps the tests away from the PC's real game)

try:
    from studio import beardshape as bs, savedsim, studio_server as ss, worn
except ImportError:
    bs = None

EYES = (0.001, 1.757, 0.1)   # (the made-up face's: the middle, the height, the distance)
LONG = {"tip": 2.0, "w": [1.5, 1.6, 1.3, 0.6]}


def beard():
    """A made-up beard round the jaw, its mouth at the game's own height: down from the cheeks to a tip 6 cm below it."""
    P = []
    for z in [1.75, 1.72, 1.69] + [1.668 - 0.005 * k for k in range(13)]:
        t = max(0.0, (1.668 - z) / 0.06)
        for k in range(-6, 7):
            a = k / 6
            P.append([EYES[0] + a * 0.075 * (1 - 0.6 * t), 0.12 - 0.09 * a * a, z])
    return P


def wide(P, z, near=0.004):
    return max(abs(p[0] - EYES[0]) for p in P if abs(p[2] - z) < near) * 2 / EYES[2]


@unittest.skipUnless(bs, "needs the Studio")
class BeardShapeTests(unittest.TestCase):
    def test_what_a_saved_one_may_hold(self):
        self.assertEqual(bs.checked(LONG), LONG)
        self.assertEqual(bs.checked({**LONG, "tip": 2})["tip"], 2.0)
        for bad in (None, [], {}, {**LONG, "more": 1}, {**LONG, "tip": 9}, {**LONG, "tip": True}, {**LONG, "tip": float("nan")}, {**LONG, "w": [1, 1, 1]}, {**LONG, "w": [1, 1, 1, "x"]},
                    {**LONG, "w": [1, 1, 1, 0]}, {"tip": 2.0}, {**LONG, "w": 1.5}):
            self.assertIsNone(bs.checked(bad), bad)
        spec = {"name": "Al", "sex": "m", "fit": {}, "tone": 2, "eye": "dkbrown", "brow": "combed", "hair": "brown", "solid": LONG}
        self.assertEqual(ss._photo_spec(spec)["solid"], LONG)
        self.assertNotIn("solid", ss._photo_spec({**spec, "sex": "f"}), "men only, as the game's is")
        self.assertNotIn("solid", ss._photo_spec({**spec, "solid": {"tip": 1}}))

    def test_it_takes_the_outline_asked_for(self):
        P = beard()
        out = bs.reshaped(P, P, LONG, EYES)
        self.assertEqual(len(out), len(P))
        self.assertAlmostEqual(EYES[1] - min(p[2] for p in out), 0.2, delta=0.003)
        mouth, tip = 1.668, min(p[2] for p in out)
        for t, w in ((1 / 3, 1.6), (2 / 3, 1.3), (0.92, 0.6)):
            self.assertAlmostEqual(wide(out, mouth - t * (mouth - tip), 0.006), w, delta=0.2, msg=t)
        for p, q in zip(P, out):
            if p[2] > 1.70:
                self.assertAlmostEqual(p[2], q[2], places=6, msg="the cheeks and moustache stay up")
            self.assertLessEqual(math.dist(p, q), bs.MOST + 1e-9)
        for p, q in zip(out[::13], out[12::13]):
            self.assertAlmostEqual(p[0] - EYES[0], EYES[0] - q[0], places=6, msg="the same on both sides")

    def test_never_further_than_a_saved_sim_may_have_it(self):
        P = beard()
        for ask in ({"tip": 2.5, "w": [2.4] * 4}, {"tip": 2.5, "w": [0.15] * 4}, {"tip": 1.4, "w": [2.4, 0.15, 2.4, 0.15]}):
            near = [[x, y + 0.03, z] for x, y, z in P]   # (a face well forward of the plain one)
            for moved in (P, near):
                out = bs.reshaped(moved, P, ask, EYES)
                self.assertLess(max(math.dist(p, q) for p, q in zip(P, out)), worn.MAX_MOVE, ask)
                self.assertTrue(all(math.isfinite(x) for p in out for x in p))

    def test_never_inside_the_jaw(self):
        P = beard()
        out = bs.reshaped(P, P, {"tip": 2.2, "w": [0.2, 0.2, 0.2, 0.2]}, EYES)
        for p, q in zip(P, out):
            if q[2] > 1.668 - bs.CHIN * EYES[2]:
                self.assertGreaterEqual(abs(q[0] - EYES[0]), abs(p[0] - EYES[0]) - 1e-9, "beside the jaw it's only ever wider")


@unittest.skipUnless(bs, "needs the Studio")
class SolidWornTests(unittest.TestCase):
    SPEC = {"sex": "m", "tone": 2, "eye": "dkbrown", "brow": "combed", "hair": "red", "beard": "uuface-beard", "solid": LONG}

    def test_who_wears_it_and_in_what_colour(self):
        self.assertEqual([ss.solid_worn(self.SPEC, k) for k in (1, 2, 3, 4)], [{}, {}, {"beard": "beardfull_red"}, {"beard": "beardfull_grey"}])
        self.assertEqual(ss.solid_worn({**self.SPEC, "sex": "f"}, 3), {})
        self.assertEqual(ss.solid_worn({**self.SPEC, "solid": None}, 3), {})
        table = ss.photo_accessories()
        for look in table["looks"]["beard"].values():
            for names in look["at"].values():
                self.assertTrue(all(table["items"][n]["mesh"] == "amfacebeardfull" for n in names))
        with self.assertRaises(ss.Bad):
            ss._photo_acc({"beard": "beardfull_red"})   # (kept as "solid", never chosen from the glasses and jewellery)

    def test_nothing_is_painted_under_it(self):
        self.assertFalse([x for x in ss._photo_names(self.SPEC, 3) if "beard" in x])
        self.assertTrue([x for x in ss._photo_names({**self.SPEC, "solid": None}, 3) if "beard" in x])

    def put(self, on, **over):
        """What photo_sim_into_game wears on them, asks for the beard's shape with, draws on the face and records."""
        seen = {}
        P = types.SimpleNamespace(install=types.SimpleNamespace(idx={"outfits": {}}, ready=lambda folder: None), game_faces=lambda: {}, _hair_db=lambda: {"by_key": {}},
                                  overlay_layer=lambda *a, **k: None, model=types.SimpleNamespace(mesh=lambda name: name))
        made = types.SimpleNamespace(downloads="DL", saved_sims="SS", home=os.path.join("nowhere", "made"), folder="DL", manifest=lambda: {"made": []},
                                     save=lambda stem, raw, world, what, **kw: seen.update(uses=kw.get("uses")) or {"file": stem + ".package"}, undo=lambda *a: None)
        spec = {"id": "a9f494337c6e8bcc", "name": "Dev", "fit": {}, "v": 2, **self.SPEC, **over}

        def make(planner, install, sp, names, age, acc=None, **kw):
            seen.update(worn=acc[0] if acc else [], face=names(sp, 3))
            return {"file": "Sims 2 Tracker Dev", "raw": b"x", "age": "Adult", "held": 0, "kept_clothes": False, "bottom": None, "wear": "",
                    "worn": [{"key": (1, 2, 3, 4), "jewellery": False, "parts": [("beard", "amfacebeardfull_red")]}] if acc else []}
        with mock.patch.object(ss, "SOLID_IN_GAME", on), mock.patch.object(ss, "_ingame_place", lambda *a: ("game", "install", made)), mock.patch.object(ss, "_game_running", lambda: False), \
                mock.patch.object(ss, "_saved_sim_world", lambda *a: mock.Mock()), mock.patch.object(savedsim, "make", make), \
                mock.patch.object(ss, "acc_on_face", lambda planner, lens=None, head=None, solid=None: seen.update(solid=solid, head=head)):
            got = ss.photo_sim_into_game(types.SimpleNamespace(_get_planner=lambda: P, _planner_ready=lambda p: True), types.SimpleNamespace(photo_sims=lambda: {"sims": [spec]}), {"id": spec["id"], "hood": "x"})
        self.assertNotIn("error", got)
        return seen

    def test_into_the_game_once_its_switch_is_on(self):
        off, on = self.put(False), self.put(True)
        self.assertEqual((off["worn"], off["uses"]), ([], None))
        self.assertTrue([x for x in off["face"] if "beard" in x], "painted till its sitting")
        self.assertEqual((on["worn"], on["solid"], on["head"], on["uses"]), ([("beard", ["amfacebeardfull_red"])], LONG, savedsim._head_name(3, 0), ("SOLID_IN_GAME",)))
        self.assertFalse([x for x in on["face"] if "beard" in x])

    def test_waits_for_its_sitting(self):
        self.assertIs(ss.SOLID_IN_GAME, False)
        self.assertFalse(ss._made_switched_on({"place": "savedsims", "kind": "sim", "what": "the saved Sim", "uses": ["SOLID_IN_GAME"]}), "Put it back waits with it")


if __name__ == "__main__":
    unittest.main()
