"""A photo Sim's glasses in the shape of the photo's lenses (P8): what a saved one may hold, the game's pair reshaped, and into the game."""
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
    from studio import lensshape as ls, savedsim, studio_server as ss
except ImportError:
    ls = None

D, MID, UP = 0.1, 0.001, 1.6   # (the made-up face's eyes)
ROUND = {"r": [0.25] * 16, "gap": 0.74, "drop": 0.05, "rim": 0.03}


def pair():
    """A made-up pair, wide and low: (points, which are the lenses', the arms' ends)."""
    P, lens, ends = [], set(), []
    for s in (1, -1):
        for grow, isl in ((1.0, True), (1.12, False)):
            for k in range(24):
                t = 2 * math.pi * k / 24
                if isl:
                    lens.add(len(P))
                P.append([MID + s * (0.035 + 0.026 * grow * math.cos(t)), 0.10 - 4 * (0.035 + 0.026 * grow * math.cos(t)) ** 2, UP + 0.012 * grow * math.sin(t)])
        for y in (0.08, 0.05, 0.02, -0.02):
            P.append([MID + s * 0.068, y, UP + 0.01])
        ends.append(len(P) - 1)
    P.append([MID, 0.10, UP + 0.004])   # (the bridge)
    return P, lens, ends


def wall(y):
    """A flat face at a depth."""
    return [[-0.2, y, 1.4], [0.2, y, 1.4], [0.2, y, 1.8], [-0.2, y, 1.8]], [(0, 1, 2), (0, 2, 3)]


@unittest.skipUnless(ls, "needs the Studio")
class LensShapeTests(unittest.TestCase):
    def test_what_a_saved_one_may_hold(self):
        self.assertEqual(ls.checked(ROUND), ROUND)
        self.assertEqual(ls.checked({**ROUND, "gap": 0.70049})["gap"], 0.7)
        for bad in (None, [], {}, {**ROUND, "more": 1}, {**ROUND, "r": [0.25] * 15}, {**ROUND, "r": [0.25] * 15 + ["x"]}, {**ROUND, "r": [0.25] * 15 + [0.7]}, {**ROUND, "gap": True},
                    {**ROUND, "gap": float("nan")}, {**ROUND, "drop": 0.5}, {**ROUND, "rim": 0}, {k: v for k, v in ROUND.items() if k != "rim"}):
            self.assertIsNone(ls.checked(bad), bad)
        spec = {"name": "Ida", "sex": "f", "fit": {}, "tone": 2, "eye": "dkbrown", "brow": "combed", "hair": "brown", "acc": {"glasses": "eyeglassesthinrims"}, "lens": ROUND}
        self.assertEqual(ss._photo_spec(spec)["lens"], ROUND)
        self.assertNotIn("lens", ss._photo_spec({**spec, "acc": {"nose": "noseringc_gold"}}), "never without glasses")
        self.assertNotIn("lens", ss._photo_spec({**spec, "lens": {"r": []}}))
        self.assertEqual(ss._photo_spec({**spec, "lens": {**ROUND, "side": -0.107}})["lens"], {**ROUND, "side": -0.107}, "(2350) where they are in the photo is kept")
        for bad in (2, float("nan"), "0", True, None):
            self.assertNotIn("lens", ss._photo_spec({**spec, "lens": {**ROUND, "side": bad}}))

    def test_the_lenses_take_the_shape_asked_for(self):
        P, lens, ends = pair()
        out = ls.reshaped(P, lens, ROUND, (MID, UP, D))
        self.assertEqual(len(out), len(P))
        for k in lens:
            x, z = abs(out[k][0] - MID) - 0.037, out[k][2] - (UP - 0.005)
            self.assertAlmostEqual(math.hypot(x, z), 0.025, delta=0.0006, msg="round, half the gap from the middle and a little below the eyes")
        rim = [math.hypot(abs(out[k][0] - MID) - 0.037, out[k][2] - UP + 0.005) - 0.025 for k in list(range(24, 48))]
        self.assertGreater(max(rim), 0.001)
        self.assertLess(max(rim), 0.008)
        thick = ls.reshaped(P, lens, {**ROUND, "rim": 0.06}, (MID, UP, D))
        self.assertGreater(max(p[0] for p in thick), max(p[0] for p in out) + 0.002, "a thicker rim goes further out")
        n = len(P) // 2
        for a, b in zip(out[:n], out[n:2 * n]):
            self.assertAlmostEqual(a[0] - MID, MID - b[0], places=6, msg="the same each side")
            self.assertAlmostEqual(a[2], b[2], places=6)
        for k in ends:
            self.assertEqual([round(v, 9) for v in out[k]], [round(v, 9) for v in P[k]], "the arms' ends stay on the ears")
        self.assertLess(max(math.dist(a, b) for a, b in zip(P, out)), 0.04, "well inside what a saved Sim's checker takes")

    def test_a_square_lens_keeps_its_corners(self):
        P, lens, _ = pair()
        r = [min(0.27 / max(abs(math.cos(t)), 1e-9), 0.2 / max(abs(math.sin(t)), 1e-9)) for t in (2 * math.pi * k / 16 for k in range(16))]
        out = ls.reshaped(P, lens, {**ROUND, "r": r}, (MID, UP, D))
        X, Z = [out[k][0] - MID - 0.037 for k in lens if out[k][0] > MID], [out[k][2] - UP + 0.005 for k in lens if out[k][0] > MID]
        self.assertAlmostEqual(max(X), 0.027, delta=0.001)
        self.assertAlmostEqual(max(Z), 0.020, delta=0.001)
        self.assertGreater(max(math.hypot(x, z) for x, z in zip(X, Z)), 0.028, "further out at the corners")

    def test_kept_in_front_of_the_face(self):
        P, lens, ends = pair()
        plain = ls.reshaped(P, lens, ROUND, (MID, UP, D))
        for depth, moved in ((0.02, 0.0), (0.0855, None)):
            face, tris = wall(depth)
            out = ls.reshaped(P, lens, {**ROUND, "gap": 0.9}, (MID, UP, D), face, tris)
            free = ls.reshaped(P, lens, {**ROUND, "gap": 0.9}, (MID, UP, D))
            on = [b[1] - a[1] for a, b in zip(free, out)]
            if moved is not None:
                self.assertEqual(max(map(abs, on)), 0.0, "nothing in the way")
            else:
                self.assertTrue(0 < max(on) <= ls.FORWARD, "brought forward, and no more than a little")
                self.assertAlmostEqual(on[ends[0]], 0.0, places=9)
        self.assertEqual(len(plain), len(P))

    def test_left_alone_without_a_lens_each_side(self):
        P, lens, _ = pair()
        self.assertEqual(ls.reshaped(P, {k for k in lens if P[k][0] > MID}, ROUND, (MID, UP, D)), P)
        self.assertEqual(ls.reshaped(P, set(), ROUND, (MID, UP, D)), P)

    def test_the_eyes_found_by_their_places_in_the_texture(self):
        places = [ls.EYES[0], ls.EYES[1], ls.INNER[0], ls.INNER[1], (0.9, 0.9)]
        points = [[0.05, 0.1, 1.61], [-0.05, 0.1, 1.61], [0.017, 0.1, 1.6], [-0.017, 0.1, 1.6], [0, 0, 1.5]]
        mid, up, d = ls.eyes_of(points, places)
        self.assertEqual((round(mid, 9), round(up, 6), round(d, 6)), (0.0, 1.605, 0.1))
        self.assertIsNone(ls.eyes_of(points, [(0.9, 0.9)] * 5))

    def test_only_glasses_are_reshaped(self):
        P, lens, _ = pair()
        tri = [(a, a + 1, a + 2) for a in sorted(lens) if a + 2 in lens]
        mesh = types.SimpleNamespace(v=P, t=tri + [(48, 49, 50)], groups=["Lens", "Frame"], group_sizes=[len(tri), 1])
        head = types.SimpleNamespace(uv=[ls.EYES[0], ls.EYES[1], ls.INNER[0], ls.INNER[1]], t=[])
        face = [[0.05, 0.1, 1.61], [-0.05, 0.1, 1.61], [0.017, 0.1, 1.6], [-0.017, 0.1, 1.6]]
        with mock.patch.object(ss, "_acc_mesh", lambda planner, name: mesh):
            self.assertNotEqual(ss._in_lens_shape(None, {"mesh": "m"}, P, face, head, ROUND), P)
            self.assertEqual(ss._in_lens_shape(None, {"mesh": "m"}, P[:-1], face, head, ROUND), P[:-1], "another mesh's points")
            self.assertEqual(ss._in_lens_shape(None, None, P, face, head, ROUND), P)
            mesh.groups = ["Ring", "Frame"]
            self.assertEqual(ss._in_lens_shape(None, {"mesh": "m"}, P, face, head, ROUND), P, "no lenses: jewellery")

    def put(self, on, **over):
        """What photo_sim_into_game asks for their glasses' shape with, and the switches the record names."""
        seen = {}
        P = types.SimpleNamespace(install=types.SimpleNamespace(idx={"outfits": {}}, ready=lambda folder: None), game_faces=lambda: {}, _hair_db=lambda: {"by_key": {}},
                                  overlay_layer=lambda *a, **k: None, model=types.SimpleNamespace(mesh=lambda name: name))
        made = types.SimpleNamespace(downloads="DL", saved_sims="SS", home=os.path.join("nowhere", "made"), folder="DL", manifest=lambda: {"made": []},
                                     save=lambda stem, raw, world, what, **kw: seen.update(uses=kw.get("uses")) or {"file": stem + ".package"}, undo=lambda *a: None)
        spec = {"id": "a9f494337c6e8bcc", "name": "Dev", "sex": "f", "fit": {}, "tone": 2, "eye": "dkbrown", "brow": "combed", "hair": "brown", "beard": "", "v": 2,
                "acc": {"glasses": "eyeglassesthinrims"}, "lens": ROUND, **over}

        def make(planner, install, sp, names, age, **kw):
            return {"file": "Sims 2 Tracker Dev", "raw": b"x", "age": "Adult", "held": 0, "kept_clothes": False, "bottom": None, "wear": "", "worn": [{"key": (1, 2, 3, 4), "jewellery": "glasses" not in spec["acc"]}]}
        with mock.patch.object(ss, "LENS_IN_GAME", on), mock.patch.object(ss, "_ingame_place", lambda *a: ("game", "install", made)), mock.patch.object(ss, "_game_running", lambda: False), \
                mock.patch.object(ss, "_saved_sim_world", lambda *a: mock.Mock()), mock.patch.object(savedsim, "make", make), \
                mock.patch.object(ss, "acc_on_face", lambda planner, lens=None, head=None: seen.update(lens=lens, head=head)):
            got = ss.photo_sim_into_game(types.SimpleNamespace(_get_planner=lambda: P, _planner_ready=lambda p: True), types.SimpleNamespace(photo_sims=lambda: {"sims": [spec]}), {"id": spec["id"], "hood": "x"})
        self.assertNotIn("error", got)
        return seen

    def test_into_the_game_once_its_switch_is_on(self):
        off, on = self.put(False), self.put(True)
        self.assertEqual((off["lens"], off["uses"]), (None, None), "the game's own shape till its sitting")
        self.assertEqual((on["lens"], on["head"], on["uses"]), (ROUND, savedsim._head_name(3, 1), ("LENS_IN_GAME",)))
        self.assertIsNone(self.put(True, acc={"nose": "noseringc_gold"})["lens"])

    def test_waits_for_its_sitting(self):
        self.assertIs(ss.LENS_IN_GAME, False)
        self.assertFalse(ss._made_switched_on({"place": "savedsims", "kind": "sim", "what": "the saved Sim", "uses": ["LENS_IN_GAME"]}), "Put it back waits with it")


if __name__ == "__main__":
    unittest.main()
