"""Speed check (end-of-work plan, phase 4.2): how long a player waits for the five slow things, timed the same way
on every release so a slower one shows.

    py -B tools\\speed_check.py <scratch folder> [--code <tracker folder>] [--port 8851] [--out times.json]

<scratch folder> holds `game`: a copy of a game's user folder (its Neighborhoods and Downloads folders), as
tools\\scratch_server.py uses. Each run deletes `<scratch folder>\\data` first, starts that copy of the tracker
(--code, by default this one) with Studio on, and times:

- startup: from starting the program until it answers;
- first neighbourhood: until the first neighbourhood's Sims can be shown;
- Downloads check: a full custom content check of the copy's Downloads folder;
- 3D faces: reading the game's 3D files (the index is built the first time) and drawing the first Sim's face;
- Studio's first lot: the first lot of that neighbourhood drawn in Scene, with its furniture.

It runs twice: "cold" (a new data folder, as on a first start) and "warm" (the same data folder again, as on any
later start). Only the copy in the scratch folder is read; the real game folder is read for its 3D files only.
Record the times and the copy used in CLAUDE.md ("Speed check"); a release more than 20% slower on any of them
than the baseline is looked into before it goes out.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMIT = 1800   # (seconds any one step may take before the check gives up on it)


def _get(base, path, timeout=600):
    with urllib.request.urlopen(base + path, timeout=timeout) as r:
        return json.loads(r.read() or b"null")


def _post(base, path, body, timeout=600):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"null")


def _until(what, test, every=0.1):
    """Calls test() until it gives something true; returns (seconds, that). Gives up after LIMIT."""
    t0 = time.perf_counter()
    while True:
        try:
            got = test()
        except OSError:
            got = None
        if got:
            return time.perf_counter() - t0, got
        if time.perf_counter() - t0 > LIMIT:
            raise SystemExit("Gave up waiting for %s." % what)
        time.sleep(every)


def one_run(code, scratch, port):
    base = "http://127.0.0.1:%d" % port
    log = open(os.path.join(scratch, "speed-server.log"), "a", encoding="utf-8")
    t0 = time.perf_counter()
    proc = subprocess.Popen([sys.executable, "-B", os.path.join(code, "tools", "scratch_server.py"), scratch, "--studio", "--port", str(port)],
                            cwd=code, stdout=log, stderr=subprocess.STDOUT)
    out = {}
    try:
        _until("the tracker to answer", lambda: _get(base, "/api/status", 2))
        out["startup"] = time.perf_counter() - t0

        def first_hood():
            hoods = [h for h in _get(base, "/api/hoods", 10).get("hoods", []) if h.get("folder") not in ("Tutorial",)]
            if not hoods:
                return None
            data = _get(base, "/api/hood/%s" % urllib.parse.quote(str(hoods[0]["id"])), 30)
            return (hoods[0], data) if data and data.get("sims") else None
        _, (hood, data) = _until("the first neighbourhood", first_hood)
        out["first neighbourhood"] = time.perf_counter() - t0
        inst = hood["instance"]

        t1 = time.perf_counter()
        _post(base, "/api/ccscan", {"instance": inst, "action": "start"})
        _until("the Downloads check", lambda: _get(base, "/api/ccscan?instance=%d" % inst, 10).get("state") == "done", 0.25)
        out["Downloads check"] = time.perf_counter() - t1

        t1 = time.perf_counter()
        _until("the 3D files", lambda: _get(base, "/api/face3d/status", 10).get("state") == "ready", 0.25)
        face = None
        for s in [s for s in data["sims"] if s.get("guid")][:40]:   # (the first Sim the game has saved a face for)
            face = _get(base, "/api/face3d/%s/%s.json" % (urllib.parse.quote(str(hood["id"])), s["guid"]), LIMIT)
            if face and not face.get("error"):
                break
        if not face or face.get("error"):
            raise SystemExit("No face could be drawn: %s" % (face or {}).get("error"))
        out["3D faces"] = time.perf_counter() - t1

        t1 = time.perf_counter()
        lots = _get(base, "/api/studio/lots.json?hood=%s" % urllib.parse.quote(str(hood["id"])), 60).get("lots") or []
        lot = None
        for x in lots:
            got = _get(base, "/api/studio/lot.json?hood=%s&id=%d&things=1" % (urllib.parse.quote(str(hood["id"])), x["id"]), LIMIT)
            if got and not got.get("error"):
                lot = got
                break
        if lot is None:
            raise SystemExit("No lot in that neighbourhood could be drawn.")
        out["Studio's first lot"] = time.perf_counter() - t1
        out["neighbourhood"] = hood.get("folder")
    finally:
        try:
            _post(base, "/api/quit", {"instance": _get(base, "/api/status", 10)["instance"]}, 10)
        except OSError:
            pass
        try:
            proc.wait(30)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()
    return out


def main():
    ap = argparse.ArgumentParser(description="Time the five slow things a player waits for.")
    ap.add_argument("scratch")
    ap.add_argument("--code", default=ROOT, help="the tracker's folder to time (default: this one)")
    ap.add_argument("--port", type=int, default=8851)
    ap.add_argument("--out")
    a = ap.parse_args()
    if 8722 <= a.port < 8800:
        sys.exit("Ports 8722 to 8799 are kept for your own tracker: use another one.")
    scratch = os.path.realpath(a.scratch)
    if not os.path.isdir(os.path.join(scratch, "game", "Neighborhoods")):
        sys.exit("No copy of a game's user folder in %s\\game." % scratch)
    shutil.rmtree(os.path.join(scratch, "data"), ignore_errors=True)
    got = {}
    for run in ("cold", "warm"):
        got[run] = one_run(os.path.realpath(a.code), scratch, a.port)
        print(run + ": " + ", ".join("%s %s" % (k, ("%.1f s" % v) if isinstance(v, float) else v) for k, v in got[run].items()), flush=True)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump({"code": os.path.realpath(a.code), "when": time.strftime("%Y-%m-%d %H:%M"), "runs": got}, f, indent=1)


if __name__ == "__main__":
    main()
