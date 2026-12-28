"""Studio: furniture that moves with the Sims on it (studio/server_parts/moving_pieces.py)."""
import array
import base64
import struct
import types
import unittest
from unittest import mock

import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)
import face3d  # noqa: E402
from studio import studio_server as studio  # noqa: E402

b64 = lambda kind, vals: base64.b64encode(array.array(kind, vals).tobytes()).decode()


def mesh(groups, points, moves, normals=True, joint=None, joints=()):
    """A mesh of one part: points, and what its blend shapes do: {point: (shape number, (x, y, z))}, their normals' change twice as much."""
    n = len(points)
    slots, d = bytearray(4 * n), [0.0] * (3 * n)
    for v, (k, m) in moves.items():
        slots[4 * v] = k
        d[3 * v:3 * v + 3] = m
    els = [(face3d.E_MORPH_SLOTS, 0, bytes(slots)), (face3d.E_MORPH_DELTAS, 0, struct.pack("<%df" % len(d), *d))]
    if normals:
        els.append((face3d.E_MORPH_NORMS, 0, struct.pack("<%df" % len(d), *(2 * c for c in d))))
    return types.SimpleNamespace(v=points, n=[(0.0, 0.0, 1.0)] * n, joint=joint, _g={
        "groups": [(0, "g", [], [])], "links": [([0, 1, 2][:len(els)], n)], "els": els, "morphs": groups, "joints": list(joints)})


class Planner:
    def __init__(self, nodes):
        self.nodes = nodes

    def object_nodes(self, model):
        return self.nodes


def node(turn=(0.0, 0.0, 0.0, 1.0), at=(0.0, 0.0, 0.0)):
    return {"turn": turn, "at": at}


def floats(text):
    return [round(c, 4) for c in array.array("f", base64.b64decode(text))]


SEAT = [("", ""), ("chairlivingindents", "slot_0_indent"), ("chairlivingindents", "slot_1_indent")]
WATER = [("", ""), ("blend_waterripple", "ripple1")]
PTS = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 1.0, 0.0)]


def part(tid, n=3):
    return {"mesh": {"pos": b64("f", [0.0] * (3 * n))}, "tex": tid}


class Pieces(unittest.TestCase):
    def shapes(self, meshes, stage, nodes=None, model="sofa1"):
        rows = [(tid, blended, None, m, list(range(len(m.v))), [(0, 1, 2)]) for tid, blended, m in meshes]
        with mock.patch.object(studio, "_object_meshes", lambda *a, **k: list(rows)):
            return studio.piece_shapes(Planner(nodes or {}), model, stage)

    def test_a_seat_gets_a_dent_for_each_place(self):
        m = mesh(SEAT, PTS, {0: (1, (0, 0, -0.08)), 2: (2, (0, 0, -0.07))})
        stage = {"use": "sit", "slots": [[0, 0, 0, 0], [1, 0, 0, 0]], "body": {"parts": [part("wood"), part("cloth")]}, "hair": None}
        flat = mesh([], PTS, {})
        got = self.shapes([("cloth", False, m), ("wood", False, flat)], stage, {"slot_1": node(), "slot_0": node(), "slot_0_fx": node()})
        self.assertEqual(got["dents"], ["slot_0_indent", "slot_1_indent"])
        self.assertIsNone(got["shapes"][0])   # (matched to the stage's own order by its picture and points)
        self.assertEqual(floats(got["shapes"][1]["d"])[2], -0.08)
        self.assertEqual(floats(got["shapes"][1]["n"])[2], -0.16)
        # with_shapes: a new stage, the planner's own left alone
        out = studio.with_shapes(stage, got)
        self.assertNotIn("morph", stage["body"]["parts"][1]["mesh"])
        self.assertNotIn("morph", out["body"]["parts"][0]["mesh"])
        self.assertEqual(out["body"]["parts"][1]["mesh"]["morph"]["names"], ["", "slot_0_indent", "slot_1_indent"])
        self.assertEqual((out["dents"], out["use"]), (["slot_0_indent", "slot_1_indent"], "sit"))
        self.assertNotIn("when", out["body"]["parts"][1]["mesh"])
        # (1824) fewer shapes than parts: every part's still there; and a tub with nowhere for its water in use keeps the still water
        self.assertEqual([p["tex"] for p in studio.with_shapes(stage, dict(got, shapes=[None]))["body"]["parts"]], ["wood", "cloth"])
        self.assertNotIn("when", studio.with_shapes(stage, dict(got, bubbles=[{"tex": "w"}]))["body"]["parts"][1]["mesh"])

    def test_nothing_made_up(self):
        stage = {"use": "sit", "slots": [[0, 0, 0, 0], [1, 0, 0, 0]], "body": {"parts": [part("cloth")]}, "hair": None}
        two = {"slot_0": node(), "slot_1": node()}
        # shapes by another name, which the game's own clips don't move either (the comfy sofa's, the Socialite loveseat's)
        self.assertEqual(self.shapes([("cloth", False, mesh([("", ""), ("blendshape", "slot_0_indent")], PTS, {0: (1, (0, 0, -1))}))], stage, two), {})
        # places that can't be matched to the seats
        good = mesh(SEAT, PTS, {0: (1, (0, 0, -0.08))})
        self.assertEqual(self.shapes([("cloth", False, good)], stage, {"slot_0": node()}), {})
        # shapes that move none of its points
        self.assertEqual(self.shapes([("cloth", False, mesh(SEAT, PTS, {}))], stage, two), {})
        # a bed, a table: not looked at
        with mock.patch.object(studio, "_object_meshes", side_effect=AssertionError):
            self.assertEqual(studio.piece_shapes(Planner({}), "bed1", {"use": "bed"}), {})
            self.assertEqual(studio.piece_shapes(Planner({}), "bed1", None), {})
        self.assertIs(studio.with_shapes(stage, {}), stage)

    def test_a_part_without_its_shading_changes(self):
        stage = {"use": "sit", "slots": [[0, 0, 0, 0]], "body": {"parts": [part("cloth")]}, "hair": None}
        got = self.shapes([("cloth", False, mesh(SEAT, PTS, {0: (1, (0, 0, -0.08))}, normals=False))], stage, {"slot_0": node()})
        self.assertIn("d", got["shapes"][0])
        self.assertNotIn("n", got["shapes"][0])

    def test_moves_turn_with_the_node_and_the_lot(self):
        quarter = (0.0, 0.0, 2 ** -0.5, 2 ** -0.5)   # (x to y)
        rows = [("w", True, None, mesh(WATER, PTS, {1: (1, (0.5, 0, 0))}, joint="root_rot"), [0, 1, 2], [(0, 1, 2)])]
        with mock.patch.object(studio, "_object_meshes", lambda *a, **k: rows):
            P = Planner({"root_rot": node(quarter)})
            (_, _, m), = studio.piece_morphs(P, "tub1", "tub")
            self.assertEqual(floats(m["d"])[12:15], [0.0, 0.5, 0.0])
            (_, _, m), = studio.piece_morphs(P, "tub1", "tub", {}, lambda v: (v[0], -v[1], v[2]))
            self.assertEqual((floats(m["d"])[12:15], floats(m["n"])[12:15]), ([0.0, -0.5, 0.0], [0.0, -1.0, 0.0]))
            self.assertEqual(floats(studio.piece_morphs(P, "tub1", "tub")[0][2]["d"])[12:15], [0.0, 0.5, 0.0])   # (the lot's isn't what's kept)

    def tub(self, dressed=True):
        still, foam, side = (mesh(WATER, PTS, {1: (1, (0, 0, 0.04))}) for _ in range(3))
        side = mesh([], PTS, {})

        def meshes(planner, model, mats, lit=False):
            on = mats.get("water") == "hottubsunken_waterbubbly"
            return [("wood", False, None, side, [0, 1, 2], [(0, 1, 2)])] + ([("foam", True, 127, foam, [0, 1, 2], [(0, 1, 2)])] if on and dressed else []) \
                + [("bubbly" if on and dressed else "still", True, None, still, [0, 1, 2], [(0, 1, 2)])]

        def pieces(planner, model, mats, lit=False):
            return [(tid, b, a, [(x, y, 0.9 if tid == "foam" else 0.8) for x, y, _ in PTS], [(0, 0)] * 3, T, [(0.0, 0.0, 1.0)] * 3)
                    for tid, b, a, _, _, T in meshes(planner, model, mats)]
        return mock.patch.multiple(studio, _object_meshes=meshes, _object_pieces=pieces)

    def test_a_tub_in_use_bubbles(self):
        stage = {"use": "tub", "slots": [[0, 0, 0, 0]], "body": {"parts": [part("wood")]}, "hair": {"more": [part("still")]}, "sink": -0.9}
        with self.tub():
            out = studio.moving_piece(Planner({}), "tub1", stage)
        more = out["hair"]["more"]
        self.assertEqual([(p["tex"], p["mesh"]["when"], "morph" in p["mesh"]) for p in more],
                         [("still", "idle", True), ("bubbly", "used", True), ("foam", "used", True)])   # (the foam last, over the water)
        self.assertEqual(more[2]["mesh"]["tested"], [[0, 3, 127]])
        self.assertEqual((out["ripples"], out["sink"], len(stage["hair"]["more"])), (True, -0.9, 1))
        # a game without those surfaces: the still water stays, whoever's in it
        with self.tub(dressed=False):
            out = studio.moving_piece(Planner({}), "tub1", stage)
        self.assertEqual([(p["tex"], p["mesh"].get("when")) for p in out["hair"]["more"]], [("still", None)])

    def test_a_tub_off_a_lot(self):
        stage = {"use": "tub", "slots": [[0, 0, 0, 0]], "body": {"parts": [part("wood")]}, "hair": {"more": [part("still")]}}
        with self.tub():
            out = studio.lot_thing_moving(Planner({}), "tub1", stage, {"side": "oak"}, lambda v: (-v[0], -v[1], v[2]), 0.75)
        pos = floats(out["hair"]["more"][1]["mesh"]["pos"])
        self.assertEqual(pos[3:6], [-1.0, 0.0, 1.55])   # (turned as it stands, and raised with it)
        self.assertEqual([p["mesh"].get("when") for p in out["hair"]["more"]], ["idle", "used", "used"])
        plain = {"use": "", "body": {"parts": []}}
        self.assertIs(studio.lot_thing_moving(Planner({}), "x", plain, {}, None), plain)

    def test_an_odd_file_is_drawn_still(self):
        stage = {"use": "tub", "slots": [], "body": {"parts": [part("wood")]}, "hair": None}
        with mock.patch.object(studio, "_object_meshes", side_effect=ValueError("damaged")), self.assertLogs("tracker", "INFO"):
            self.assertIs(studio.moving_piece(Planner({}), "tub1", stage), stage)
            self.assertIs(studio.lot_thing_moving(Planner({}), "tub1", stage, {}, None), stage)

    def test_how_they_move(self):
        key = lambda name, *ks: {"name": name, "keys": [list(ks)]}
        clips = {c: (200, "", 0, [("chairlivingindents", [key("slot_%d_indent" % n, (0, 1.0), (100, 0.0), (200, 1.0)), key("slot_9_indent", (0, 0.0))], []),
                                  ("chairliving", [key("bone", (0, 5.0))], [])]) for n, c in enumerate(studio.BOUNCE_CLIPS)}
        clips[studio.WATER_CLIP] = (100, "", 0, [("blend_waterripple", [key("b", (0, 0.5)), key("a", (0, -0.5))], [])])
        with mock.patch.object(studio, "_anim_index", lambda *a: {c + "_anim": (c,) for c in clips}), \
                mock.patch.object(face3d, "read_res", lambda c: c), mock.patch.object(face3d, "_anim_parse", lambda c: clips[c]):
            P = Planner({})
            got = studio.piece_moves(P)
            self.assertEqual(len(got["bounce"]["seats"]), 3)
            self.assertEqual([len(s) for s in got["bounce"]["seats"]], [6, 6, 6])   # (200 ms at 30 a second)
            self.assertEqual((got["bounce"]["seats"][1][0], got["bounce"]["still"]), (1.0, got["bounce"]["seats"][0][3]))
            self.assertEqual(got["water"], {"names": ["a", "b"], "rows": [[-0.5, 0.5]] * 3})
            self.assertIs(studio.piece_moves(P), got)
            P = Planner({})   # (1829) one that can't be read is tried again, not left out for good
            with mock.patch.object(face3d, "_anim_parse", side_effect=ValueError("damaged")):
                self.assertEqual(studio.piece_moves(P), {"fps": face3d.ANIM_FPS, "again": True})
            self.assertIn("water", studio.piece_moves(P))
            self.assertNotIn("again", studio.piece_moves(P))
        with mock.patch.object(studio, "_anim_index", lambda *a: {}):   # (none of them in the game's files)
            self.assertEqual(studio.piece_moves(Planner({})), {"fps": face3d.ANIM_FPS})

    def test_what_the_page_asks(self):
        sent, seen = [], []
        P = Planner({})
        P.object_stage = lambda key, *a: seen.append(key) or {"use": "sit"}
        ready = True

        class H:
            def _get_planner(self):
                return P

            def _planner_ready(self, planner):
                return ready

            def _send(self, code, body, *a):
                sent.append((code, body))
        ask = lambda path, **qs: (studio.handle_get(H(), "/api/studio/" + path, {k: [v] for k, v in qs.items()}), sent.pop())[1]
        key = face3d.OBJECTS[0][0]
        with mock.patch.object(studio, "piece_moves", lambda p: {"fps": 30}), mock.patch.object(studio, "piece_shapes", lambda *a: {"shapes": [None]}):
            self.assertEqual(ask("piecemoves.json"), (200, {"fps": 30}))
            self.assertEqual(ask("pieceshapes.json", piece=key), (200, {"shapes": [None]}))
            self.assertEqual(seen, [key])
            self.assertEqual([ask("pieceshapes.json", piece="../x")[0], ask("pieceshapes.json")[0]], [404, 404])
            ready = False   # (the game's files not read yet)
            self.assertEqual([ask("piecemoves.json"), ask("pieceshapes.json", piece=key)], [(200, {}), (200, {})])
        ready = True
        with mock.patch.object(studio, "piece_shapes", side_effect=ValueError("damaged")):
            self.assertEqual(ask("pieceshapes.json", piece=key), (200, {}))


if __name__ == "__main__":
    unittest.main()
