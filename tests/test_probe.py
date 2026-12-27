"""The one-off in-game probe (tools\\TS2TrackerProbe.lua, tools\\probe.py): it only reads, and its watch finds NPC types
and a live money reading. In a pretend game (lupa); never touches the real game."""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, REPO)
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)

import probe  # noqa: E402

LUA = os.path.join(REPO, "tools", "TS2TrackerProbe.lua")

try:
    from lupa import lua51
except ImportError:   # a dev-only checker
    lua51 = None


@unittest.skipIf(lua51 is None, "lupa isn't installed (a dev-only Lua checker)")
class ProbeTests(unittest.TestCase):
    def test_watch_reads_npc_types_and_globals_and_never_calls_money_functions(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        L = lua51.LuaRuntime(unpack_returned_tuples=True)
        g = L.globals()
        cbs, writes = {}, []
        g.TS2Extender = True
        L.execute("math = nil; table = nil")
        g.GetUserDirectory = lambda: tmp.replace("\\", "/")
        g.EnsureDirectory = lambda p: os.makedirs(p, exist_ok=True)

        def read(p):
            if not os.path.exists(p):
                return ""
            with open(p, encoding="utf-8") as f:
                return f.read()

        def write(p, s):
            with open(p, "w", encoding="utf-8") as f:
                f.write(s)
        g.ReadFile, g.WriteFile = read, write
        g.GetTS2ExtenderVersion = lambda: "1.0.0-LC"
        L.execute('Delegates = {OnNeighborhoodLoaded = "hood", OnLotLoaded = "lot", OnFrameUpdate = "frame"}')
        g.AddGameCallback = lambda d, f, p: cbs.setdefault(d, []).append(f) or "1"
        fn = L.eval("function(f) return function(...) return f(...) end end")
        state = {"funds": 20_000, "shrink": False}
        written = []
        sims = {49: "N001_User00011 - Don", 197: "N001_User00000 - Mortimer", 300: "N001_User00099 - Shrink"}

        def person(o, i, *_):
            if o not in sims or (o == 300 and not state["shrink"]):
                raise Exception("Object Error running script!")
            return {155: 32 if o == 300 else 0, 31: o}.get(int(i), 5)
        g.GetPersonData = fn(person)
        g.GetPersonMotive = fn(lambda o, m, *_: 0)
        g.GetObjectName = fn(lambda o, *_: sims.get(o, "Chair"))
        g.GetSimulatorGlobal = fn(lambda i, *_: {9: 7, 10: 11, 13: state["funds"]}.get(i, 0))
        g.GetNeighborRelationship = fn(lambda *_: 0)
        money_calls = []      # calling these with guessed arguments closed the real game (game test 1)
        g.GetFamilyFunds = fn(lambda *a: money_calls.append("GetFamilyFunds") or state["funds"])
        g.GetLastSavedFunds = fn(lambda *a: money_calls.append("GetLastSavedFunds") or 20_000)
        g.SetFamilyFunds = fn(lambda *a: written.append(a))
        g.SetFunds = fn(lambda *a: written.append(a))
        world = L.eval("{}")
        world.GetNumTilesX = fn(lambda *_: 10)
        world.GetNumTilesY = fn(lambda *_: 10)
        world.GetObjectsOnTile = fn(lambda x, y, *_: L.table(49, 197, 300, 500) if (x, y) == (3, 4) else L.table())
        g.nWorld = world
        with open(LUA, encoding="utf-8") as f:
            L.execute(f.read())

        def fire(name, *a):
            for f in cbs.get(name, []):
                f(*a)

        def frames(n):
            for _ in range(n):
                fire("frame", 1.0)
        fire("lot")
        frames(150)                       # the 5 / 35 / 65 s runs, then the watch
        state["shrink"] = True
        frames(40)
        state["funds"] += 1000            # kaching
        frames(40)
        self.assertEqual(written, [], "the probe never calls a Set function")
        self.assertEqual(money_calls, [], "the probe never calls a money function")
        with open(os.path.join(tmp, "TS2Tracker", "probe.json"), encoding="utf-8") as f:
            p = json.load(f)
        s = probe.watch_summary(p)
        self.assertEqual(s["npc"].get("N001_User00099 - Shrink"), [32])
        self.assertEqual(s["globals_changed"], {"13": [1000]})
        self.assertIn("GetLastSavedFunds", p["runs"]["money_fns"].values())   # still listed by name


if __name__ == "__main__":
    unittest.main()
