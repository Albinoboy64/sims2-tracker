"""Fingerprints of what every Make for the game writer puts out (end plan 1.2): each writer is given the same made-up
inputs its own tests use, and the whole package it makes is hashed. A change to any byte of any writer's output fails
here, so a change to shared code (dbpf_write, paint, recolour's catalogue records) can't alter what goes into players'
games unnoticed.

After a change that is meant to alter an output, write the new fingerprints with
    set S2T_PRINTS_UPDATE=1 && py -B -m unittest test_writer_prints
and say in the commit which outputs changed and why. The saved Sim's print needs the Legacy Collection installed
(S2T_TEST_GAME), as test_savedsim does; it's skipped where that isn't there."""
import hashlib
import json
import os
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)

PRINTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "writer_prints.json")

try:
    from studio import dbpf_write as w
except ImportError:   # (a copy without the Studio)
    w = None


def outputs():
    """{name: package bytes} for every writer, from fixed inputs."""
    import test_furniture
    import test_makeup
    import test_recolour
    from studio import recolour as rc
    out = {
        "recolour_hair": w.package_bytes(rc.make(test_recolour.FakeGame(), "2c17b74a:00000001", (40, 90, 220), "x")["resources"]),
        "furniture_sofa": w.package_bytes(test_furniture.make()["resources"]),
    }
    for name, key in (("makeup_lipstick", test_makeup.LIP), ("makeup_brows", test_makeup.BROW),
                      ("makeup_eyeliner", test_makeup.LINER), ("makeup_eyeshadow", test_makeup.SHADOW),
                      ("eyes_green", test_makeup.EYE_G)):
        out[name] = w.package_bytes(test_makeup.make(key)["resources"])
    import test_coverings   # (Phase 6: walls and floors, and a photo laid flat in a painting)
    import test_paint
    out["covering_wall"] = w.package_bytes(test_coverings.made(test_coverings.WALL)["resources"])
    out["covering_floor"] = w.package_bytes(test_coverings.made(test_coverings.FLOOR, cost=12, description="A test.")["resources"])
    size = 8
    photo = test_paint.png(size, size, bytes(v for k in range(size * size) for v in ((k * 29) % 256, (k * 7) % 256, 90, 255)))
    flat = {"textures": [{"style": "even", "colour": [90, 60, 30], "second": [90, 60, 30], "amount": 50, "layer": photo, "flat": True}, "keep"]}
    out["furniture_photo_flat"] = w.package_bytes(test_furniture.make(flat)["resources"])
    import test_lots   # (Phase 6 stage 2: an empty lot for the lot bin, from a made-up template)
    out["lot_empty"] = w.package_bytes(test_lots.made()["resources"])
    from studio import lotwalls   # (stage 2b: one room on a made-up template)
    out["lot_room"] = w.package_bytes(lotwalls.walled_lot(test_lots.built_template(), "Room test", "", (16, 12, 22, 16), "2cd905d3", "8d5b8978")["resources"])
    out["lot_built"] = w.package_bytes(lotwalls.built_lot(test_lots.built_template(), "Two rooms", "", *test_lots.two_rooms())["resources"])   # (stage 3)
    out["lot_roofs"] = w.package_bytes(lotwalls.built_lot(test_lots.built_template(), "Roofed", "", *test_lots.two_rooms(),
                                                          [((12, 11), (16, 17), "gable"), ((16, 11), (20, 17), "hipped"),
                                                           ((12, 17), (19, 19), "tall")], 0x0CDCC049)["resources"])   # (stage 3b)
    import test_lotthings   # (stage 4: a door, a window and a fridge copied from a made-up bin lot)
    lot, _ = test_lotthings.room_lot()
    out["lot_things"] = w.package_bytes(test_lotthings.place(lot, test_lotthings.bin_lot(), test_lotthings.THINGS))
    import test_measured   # (stage 5: a made table, copied from a made-up game table, in each base)
    for base in ("four", "pedestal", "solid"):
        out["made_table_" + base] = w.package_bytes([tuple(r) for r in test_measured.made({"base": base})["resources"]])
    out["made_table_photo"] = w.package_bytes([tuple(r) for r in test_measured.made({"top_finish": test_measured.picture()})["resources"]])
    import test_photoshape   # (stage 6: decor turned from an outline, and from a made-up model grid)
    out["made_decor_turned"] = w.package_bytes([tuple(r) for r in test_measured.decor()["resources"]])
    out["made_decor_model"] = w.package_bytes([tuple(r) for r in test_measured.decor(spec={
        "way": "model", "grid": test_photoshape.ball(stretch=(1, 1.5, 1)), "n": 40, "height": 30, "turn": 30, "detail": 600, "smooth": 1})["resources"]])
    import test_savedsim
    if test_savedsim.HAVE:
        out["savedsim_adult_f"] = test_savedsim.build()["raw"]
        for name, wear in (("everyday", 1), ("formal", 32)):   # (1155: a separate top and bottom, for every day and beside the everyday clothes)
            with mock.patch.object(test_savedsim.ss, "pick_clothes", return_value=[(wear << 16 | 4, "2c17b74a:00000004"), (wear << 16 | 16, "2c17b74a:00000010")]):
                out["savedsim_top_bottom_" + name] = test_savedsim._build("Adult", "f", 2)["raw"]
    return out


@unittest.skipIf(w is None, "Studio isn't part of this copy")
class WriterPrints(unittest.TestCase):
    REAL_GAME = "the saved Sim's print is built from the Legacy copy's premades"   # (tools/testgroup.py: reads the real game on purpose)
    def test_every_writer_makes_the_same_bytes(self):
        got = {k: hashlib.sha256(v).hexdigest() for k, v in outputs().items()}
        if os.environ.get("S2T_PRINTS_UPDATE"):
            kept = {}
            if os.path.exists(PRINTS):
                with open(PRINTS, encoding="utf-8") as f:
                    kept = json.load(f)
            kept.update(got)
            with open(PRINTS, "w", encoding="utf-8", newline="\n") as f:
                json.dump(dict(sorted(kept.items())), f, indent=1)
                f.write("\n")
        with open(PRINTS, encoding="utf-8") as f:
            want = json.load(f)
        for name, digest in got.items():
            with self.subTest(writer=name):
                self.assertIn(name, want, "a writer with no fingerprint yet: write them (see the top of this file)")
                self.assertEqual(digest, want[name], f"{name}'s output changed")
        self.assertGreaterEqual(len(got), 7, "every writer was made")

    def test_every_output_passes_the_damage_checks(self):
        """(Phase 7 item 9) Everything the writers put out against the damage the research found crashes the game:
        the deep check's readers (cc_deep, the Downloads check's look inside every part), the loader rules every
        package reader follows (dbpf), and the one gate's rules for written textures (gamegate, r9)."""
        import dbpf
        import gamegate
        from studio import cc_deep
        for name, raw in outputs().items():
            with self.subTest(writer=name):
                dbpf.Package("", raw=raw)   # (the game's loader rules: a refusal raises)
                self.assertEqual(cc_deep.problems(raw), [])
                # (full colour, as Make for the game saves them unless the player picks Make smaller: studio_server)
                self.assertEqual(gamegate.written_problems(gamegate.inspect_bytes(raw), full_colour=True), [])

    def test_a_one_byte_change_is_caught(self):
        raw = bytearray(outputs()["makeup_lipstick"])
        raw[len(raw) // 2] ^= 1
        with open(PRINTS, encoding="utf-8") as f:
            self.assertNotEqual(hashlib.sha256(raw).hexdigest(), json.load(f)["makeup_lipstick"])


if __name__ == "__main__":
    unittest.main()
