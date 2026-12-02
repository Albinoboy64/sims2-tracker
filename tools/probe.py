"""Plan B6.6 Step 0: the read-only probe for TS2 Extender (tools\\TS2TrackerProbe.lua). Not part of the app.

    py tools\\probe.py add <game's Documents folder> <neighbour id> [<neighbour id> ...]
    py tools\\probe.py remove <game's Documents folder>
    py tools\\probe.py report <game's Documents folder> <neighborhood folder>

"add" puts the probe in the game's Lua folder and writes which Sims to read (TS2Tracker\\probe_want.txt).
"remove" takes the probe out again (only the probe; the tracker bridge stays). "report" reads TS2Tracker\\probe.json
and compares the person data the game answered with the same Sims' records in the save (SDSC: offset 0x0C + 2 x index).
Only ever on the owner's OK, with the game closed, playing a "New Version" copy and quitting without saving.
"""
import json
import os
import shutil
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
NAME = "TS2TrackerProbe.lua"


def add(docs, nids):
    lua = os.path.join(docs, "Lua")
    os.makedirs(lua, exist_ok=True)
    shutil.copyfile(os.path.join(HERE, NAME), os.path.join(lua, NAME))
    folder = os.path.join(docs, "TS2Tracker")
    os.makedirs(folder, exist_ok=True)
    for old in ("probe.json", "probe_step.txt", "probe_skip.txt"):   # a fresh test
        if os.path.exists(os.path.join(folder, old)):
            os.remove(os.path.join(folder, old))
    with open(os.path.join(folder, "probe_want.txt"), "w", encoding="ascii") as f:
        f.write(" ".join(str(int(n)) for n in nids[:8]))
    print("probe added:", os.path.join(lua, NAME))


def remove(docs):
    p = os.path.join(docs, "Lua", NAME)
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            if not f.readline().startswith("-- TS2TrackerProbe.lua"):
                sys.exit("That file isn't the tracker's probe; left alone.")
        os.remove(p)
        print("probe removed")
    else:
        print("no probe there")


def sdsc_by_instance(hood_dir):
    import dbpf
    import sims2data
    pkg = next(os.path.join(hood_dir, f) for f in os.listdir(hood_dir) if f.endswith("_Neighborhood.package"))
    p = dbpf.Package(pkg)
    return {e[2]: p.data(e) for e in p.of_type(sims2data.T_SDSC)}


def report(docs, hood_dir):
    with open(os.path.join(docs, "TS2Tracker", "probe.json"), encoding="utf-8") as f:
        p = json.load(f)
    runs = p.get("runs", {})
    print("skipped steps (closed the game last time):", [k for k, v in (p.get("skip") or {}).items() if v])
    print("events seen:", list((runs.get("events") or {}).keys()))
    for label, run in runs.items():
        if not isinstance(run, dict) or "done" not in run:
            continue
        print(f"== {label}: done={sorted(run.get('done', {}))} skipped={sorted(run.get('skipped', {}))}")
        print("   times (ms):", {k[3:]: round(v, 2) for k, v in run.items() if k.startswith("ms_")})
        print("   errors:", {k: v for k, v in run.items() if k.startswith("error_")})
        print("   state:", run.get("state"), "trip:", run.get("trip"), "tiles:", run.get("tiles"))
        g = run.get("globals", {})
        print("   simulator globals:", {k: v.get("r", v.get("err")) for k, v in g.items() if isinstance(v, dict)} if isinstance(g, dict) else g)
        print("   rels:", run.get("rels"))
        print("   Sims on the lot:", {k: (v.get("name") or {}).get("r") for k, v in (run.get("sims") or {}).items()})
        print("   motives:", {k: {i: (x.get("r") or {}).get("1", x.get("err")) for i, x in m.items() if isinstance(x, dict)} for k, m in (run.get("motives") or {}).items()})
    g = runs.get("g")
    if isinstance(g, dict):
        print("Lua tables:", sorted(k for k, v in g.items() if isinstance(v, dict)))
    try:
        sd = sdsc_by_instance(hood_dir)
    except Exception as e:  # noqa: BLE001
        print("couldn't read the save to compare:", e)
        return
    for run in runs.values():
        if not isinstance(run, dict):
            continue
        for nid, vals in (run.get("person") or {}).items():
            d = sd.get(int(nid))
            if not d or not isinstance(vals, dict):
                continue
            same = diff = 0
            for idx, r in vals.items():
                if not idx.isdigit() or not r.get("ok") or not r.get("r"):
                    continue
                off = 0x0C + 2 * int(idx)
                if off + 2 <= len(d):
                    if struct.unpack_from("<h", d, off)[0] == r["r"].get("1"):
                        same += 1
                    else:
                        diff += 1
            print(f"  {run.get('label')}: Sim {nid}: {same} values match the save, {diff} differ")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd, docs = sys.argv[1], sys.argv[2]
    if cmd == "add":
        add(docs, [int(x) for x in sys.argv[3:]])
    elif cmd == "remove":
        remove(docs)
    elif cmd == "report":
        report(docs, sys.argv[3])
    else:
        sys.exit(__doc__)
