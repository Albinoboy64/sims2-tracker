"""Health check before each release (end-of-work plan, phase 4.5): the tracker's own checks, run on a scratch copy
the way a player sees them, so a release that starts flagging something new is noticed before it goes out.

    py -B tools\\health_check.py <scratch folder> [--code <tracker folder>] [--port 8852] [--out now.json]
                                 [--compare last.json]

<scratch folder> holds `game`, a copy of a game's user folder (as tools\\scratch_server.py uses); its `data` folder
is made afresh. It starts that copy of the tracker, waits for every neighbourhood to be read, and lists what the
player would see from:

- the Save check (each neighbourhood's findings, and the game folder's own);
- the Downloads check (a full custom content check of the copy's Downloads folder);
- the stability check (graphics memory, crashes, object errors).

With --compare it prints what's new or gone against an earlier run (say the last release's): anything new is either
a real finding to mention in What's new, or a check that has started saying something it shouldn't. Only the copy
is read; the real game folder is read for its edition and settings only, as the tracker always does.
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
sys.path.insert(0, os.path.join(ROOT, "tools"))
from speed_check import _get, _post, _until  # noqa: E402


def gather(base):
    """{"lines": [what the player sees, one per line]} from the running tracker."""
    lines = []
    idle = [0]

    def settled():   # quiet for 2 s: since 8.56 the first neighbourhood is read on its own, with a pause before the rest
        idle[0] = 0 if _get(base, "/api/status", 10)["progress"].get("busy") else idle[0] + 1
        return idle[0] >= 5
    _until("every neighbourhood to be read", settled, 0.5)
    hoods = _get(base, "/api/hoods", 30).get("hoods", [])
    for h in sorted(hoods, key=lambda x: str(x.get("folder"))):
        got = _get(base, "/api/hood/%s/health" % urllib.parse.quote(str(h["id"])), 60) or {}
        for f in got.get("findings") or []:
            lines.append("Save check, %s: [%s] %s%s" % (h.get("folder"), f.get("level"), f.get("title"),
                                                         " (%d)" % f["count"] if f.get("count") else ""))
    for inst, finds in sorted((_get(base, "/api/health", 60).get("locations") or {}).items()):
        for f in finds or []:
            lines.append("Save check, game folder: [%s] %s" % (f.get("level"), f.get("title")))
    for inst in sorted({h["instance"] for h in hoods}):
        _post(base, "/api/ccscan", {"instance": inst, "action": "start"})
        _until("the Downloads check", lambda: _get(base, "/api/ccscan?instance=%d" % inst, 10).get("state") == "done", 0.25)
        rep = _get(base, "/api/ccscan?instance=%d" % inst, 30).get("report") or {}
        lines.append("Downloads check: %d files, %d packages" % (rep.get("files", 0), rep.get("packages", 0)))
        for f in rep.get("findings") or []:
            lines.append("Downloads check: [%s] %s, %d file%s" % (f.get("level"), f.get("kind"), len(f.get("files") or []),
                                                                  "" if len(f.get("files") or []) == 1 else "s"))
        st = _get(base, "/api/stability?instance=%d" % inst, 120) or {}
        for r in st.get("graphics") or []:
            lines.append("Stability: [%s] %s" % (r.get("level"), r.get("title")))
        lines.append("Stability: %d recent crash report%s" % (len(st.get("crashes") or []), "" if len(st.get("crashes") or []) == 1 else "s"))
    return {"lines": lines}


def main():
    ap = argparse.ArgumentParser(description="The tracker's own checks on a scratch copy, as a player sees them.")
    ap.add_argument("scratch")
    ap.add_argument("--code", default=ROOT)
    ap.add_argument("--port", type=int, default=8852)
    ap.add_argument("--out")
    ap.add_argument("--compare")
    a = ap.parse_args()
    if 8722 <= a.port < 8800:
        sys.exit("Ports 8722 to 8799 are kept for your own tracker: use another one.")
    scratch = os.path.realpath(a.scratch)
    if not os.path.isdir(os.path.join(scratch, "game", "Neighborhoods")):
        sys.exit("No copy of a game's user folder in %s\\game." % scratch)
    shutil.rmtree(os.path.join(scratch, "data"), ignore_errors=True)
    base = "http://127.0.0.1:%d" % a.port
    code = os.path.realpath(a.code)
    with open(os.path.join(scratch, "health-server.log"), "a", encoding="utf-8") as log:
        proc = subprocess.Popen([sys.executable, "-B", os.path.join(code, "tools", "scratch_server.py"), scratch, "--port", str(a.port)],
                                cwd=code, stdout=log, stderr=subprocess.STDOUT)
        try:
            _until("the tracker to answer", lambda: _get(base, "/api/status", 2))
            got = gather(base)
        finally:
            try:
                _post(base, "/api/quit", {"instance": _get(base, "/api/status", 10)["instance"]}, 10)
            except OSError:
                pass
            try:
                proc.wait(30)
            except subprocess.TimeoutExpired:
                proc.kill()
    got.update(code=code, when=time.strftime("%Y-%m-%d %H:%M"))
    for line in got["lines"]:
        print(line)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(got, f, indent=1)
    if a.compare:
        with open(a.compare, encoding="utf-8") as f:
            old = json.load(f)["lines"]
        new = [x for x in got["lines"] if x not in old]
        gone = [x for x in old if x not in got["lines"]]
        print("\nNew since %s:" % a.compare, *(new or ["(nothing)"]), sep="\n  ")
        print("Gone since then:", *(gone or ["(nothing)"]), sep="\n  ")


if __name__ == "__main__":
    main()
