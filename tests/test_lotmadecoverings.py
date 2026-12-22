"""8.45: walls and floors made in Make for the game, used on the Lot maker's lots and packed with a lot's Sims2Pack
(studio/server_parts/lot_made_coverings.py)."""
import hashlib
import json
import os
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)
import test_coverings as tc
import test_lots as tl

from studio import coverings, dbpf_write
from studio import lotwalls as lw

GAME_WALL, FLOOR = "2cd905d3", "8d5b8978"


class MadeOnLots(helpers.TempCase):
    def test_offered_built_with_and_packed(self):
        import sims2pack
        from studio import studio_server as studio
        game, install = os.path.join(self.tmp, "g"), os.path.join(self.tmp, "i")
        folder = os.path.join(install, "Base", "TSData", "Res", "LotTemplates")
        for d in (folder, os.path.join(game, "Downloads"), os.path.join(game, "LotCatalog")):
            os.makedirs(d)
        with open(os.path.join(folder, "CommunityLotTemplate40x30.package"), "wb") as f:
            f.write(dbpf_write.package_bytes(tl.built_template()))
        made = dbpf_write.MadeFolder(os.path.join(game, "Downloads"), os.path.join(self.tmp, "m"), lambda: False)
        os.makedirs(made.folder)
        os.makedirs(made.home)
        mine = "%08x" % tc.WALL
        raw = dbpf_write.package_bytes([(coverings.COVER, 0x1C050000, 1, 0, tc.entry("wall", tc.WALL, "wall_test_cream"))])
        rows = [{"file": n, "sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw), "state": "saved", "undone": undone, "resources": [], "needs_downloads": [],
                 "kind": "covering", "what": "the wall “Cream”"} for n, undone in (("Cream.package", None), ("Gone.package", {"at": 1}))]
        with open(os.path.join(made.folder, "Cream.package"), "wb") as f:
            f.write(raw)
        with open(os.path.join(made.home, dbpf_write.MANIFEST), "w", encoding="utf-8") as f:
            json.dump({"made": rows}, f)
        cov = {"walls": [{"guid": GAME_WALL, "name": "Paint"}], "floors": [{"guid": FLOOR, "name": "Carpet"}], "roofs": []}
        plan = {"walls": [list(a) + list(b) + [mine, GAME_WALL] for a, b in lw.room_walls(14, 12, 18, 16)],
                "floors": [[x, y, FLOOR] for x in range(14, 18) for y in range(12, 16)]}
        ask = {"hood": "x", "kind": "community", "width": 40, "depth": 30, "name": "Cream house", "description": "", "plan": plan}
        h, sc = mock.Mock(), mock.Mock()
        h._planner_ready = lambda planner: False
        out = os.path.join(self.tmp, "out")
        os.makedirs(out)
        with mock.patch.object(studio, "_ingame_place", lambda h, sc, hood: (game, install, made)), mock.patch.object(studio, "_game_running", lambda: False), \
                mock.patch.object(studio, "_lot_coverings", lambda install: cov), mock.patch.object(studio, "_share_dirs", lambda sc: (out, out)):
            got = studio._lot_choices(install, made)
            self.assertEqual([(r["guid"], r.get("made", False)) for r in got["walls"]], [(mine, True), (GAME_WALL, False)], "yours first, the undone one left out")
            self.assertTrue(studio.lots_check(h, sc, ask).get("ok"))
            with mock.patch.object(studio, "MADE_COVERINGS_ON_LOTS", False):
                for route in (studio.lots_put, studio.lots_sims2pack):
                    self.assertIn("walls or floors you've made go in the game only after", route(h, sc, ask)["error"])
                plain = dict(ask, plan=dict(plan, walls=[w[:4] + [GAME_WALL, GAME_WALL] for w in plan["walls"]]))
                self.assertNotIn("error", studio.lots_sims2pack(h, sc, plain))
            with mock.patch.object(studio, "MADE_COVERINGS_ON_LOTS", True):
                r = studio.lots_sims2pack(h, sc, ask)
                pack = sims2pack.read(os.path.join(out, r["token"], r["name"]))
                self.assertEqual([(p.name, p.type) for p in pack.files], [("lotSegmentForUpload.sims", "Lot"), ("Cream.package", "WallPattern")])
                self.assertEqual(pack.files[1].read(), raw)
                with open(os.path.join(made.folder, "Cream.package"), "ab") as f:
                    f.write(b"!")
                self.assertIn("isn't in your game's catalogue", studio.lots_check(h, sc, ask)["error"], "changed since: not offered any more")


if __name__ == "__main__":
    unittest.main()
