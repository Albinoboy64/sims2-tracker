"""A test copy of the tracker on a scratch copy of your saves, for trying changes by hand (see CLAUDE.md).

    py tools\\scratch_server.py <scratch folder> [--copy-saves] [--port 8801]

--copy-saves copies your game's Neighborhoods folder (and its two small cache files) into <scratch folder>\\game
first; the copy is only read from then on. The tracker's data for the test goes in <scratch folder>\\data. It
never looks at your real Documents folder, never checks for updates, and refuses the ports your own tracker can
use (8722-8799), any scratch folder inside your game's save folder, and data made with saves kept anywhere else. Stop it with POST /api/quit or Ctrl+C;
delete the scratch folder when you're done.
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import discovery  # noqa: E402
import server  # noqa: E402
import updater  # noqa: E402


# The launcher (Sims 2 Tracker.exe) picks the owner's port from 8722 up (FreePort in tools/build_portable.py): a
# test copy there could be the port in the owner's data\port.txt. Since 6.89 the launcher won't open another
# copy of the tracker anyway (/api/ping's "home"), but test copies still stay out of its way.
OWNER_PORTS = range(8722, 8800)


def port_ok(port):
    return port not in OWNER_PORTS


def _said(value):
    """(1332) A setting as the tracker keeps it, in JSON: a cleared one is null, and a path has its backslashes doubled."""
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return value


def folders_outside(data, scratch):
    """(1220) The save folders the data in `data` knows that aren't in the scratch folder, and the second backup folder if that isn't (1231).
    Data copied from a real tracker still names the real ones, and the test copy would read them and could write to them. A database that
    can't be read (1236: another program has it) stops the test copy: what it names isn't known."""
    path = os.path.join(data, "tracker.db")
    if not os.path.isfile(path):
        return []
    con = sqlite3.connect("file:%s?mode=ro" % urllib.request.pathname2url(path), uri=True)
    try:
        has = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}   # (none: nothing written in it yet)
        rows = [r[0] for r in con.execute("SELECT path FROM instances")] if "instances" in has else []
        rows += [_said(r[0]) for r in con.execute("SELECT value FROM settings WHERE key = 'backup_copy_dir'")] if "settings" in has else []
    except sqlite3.Error as e:
        sys.exit(f"Couldn't read which saves {path} was made with ({e}). Close whatever has it open, or start with an empty data folder.")
    finally:
        con.close()
    return [p for p in rows if p and not within(p, scratch)]


def within(p, folder):
    p, folder = (os.path.normcase(os.path.realpath(x)) for x in (p, folder))
    return p == folder or p.startswith(os.path.join(folder, ""))


def main():
    ap = argparse.ArgumentParser(description="Run the tracker on a scratch copy of your saves.")
    ap.add_argument("scratch")
    ap.add_argument("--copy-saves", action="store_true", help="copy your game's Neighborhoods folder in first")
    ap.add_argument("--port", type=int, default=8801)
    ap.add_argument("--studio", action="store_true", help="switch on Sims 2 Tracker Studio (its folder must be here)")
    a = ap.parse_args()
    if not port_ok(a.port):
        sys.exit("Ports 8722 to 8799 are kept for your own tracker: use another one (8801 is the usual).")
    scratch = os.path.realpath(a.scratch)
    game = os.path.join(scratch, "game")
    real = [os.path.realpath(f) for f in discovery.documents_folders()]
    if any(os.path.commonpath([scratch, r]) == r for r in real if os.path.splitdrive(r)[0].lower() == os.path.splitdrive(scratch)[0].lower()):
        sys.exit("The scratch folder can't be inside your game's save folder.")
    if a.copy_saves:
        saves = discovery.quick_scan()
        if not saves:
            sys.exit("Couldn't find your game's save folder to copy.")
        src = saves[0]
        print(f"Copying {src} -> {game} (only read from now on)...", flush=True)
        os.makedirs(game, exist_ok=True)
        shutil.copytree(os.path.join(src, "Neighborhoods"), os.path.join(game, "Neighborhoods"), dirs_exist_ok=True)
        for f in ("Accessory.cache", "Groups.cache"):
            if os.path.isfile(os.path.join(src, f)):
                shutil.copy2(os.path.join(src, f), game)
    if not os.path.isdir(os.path.join(game, "Neighborhoods")):
        sys.exit(f"No saves in {game}: run with --copy-saves first.")
    data = os.path.join(scratch, "data")
    away = folders_outside(data, scratch)
    if away:
        sys.exit(f"The data in {data} was made with a folder outside the scratch folder ({away[0]}), and a test copy could change them. Start with an empty data folder.")
    discovery.documents_folders = lambda: []          # never the real save folder
    discovery.quick_scan = lambda *x, **k: [game]
    discovery.deep_scan = lambda *x, **k: ([], True)
    updater.Updater.check = lambda self, *x, **k: None   # no network
    # TS2 Extender's installer and the tracker bridge may only ever change files inside the scratch folder here:
    # the game's real program folder is refused (the scratch tracker still reads the real game for 3D faces).
    import bridge
    import modinstall

    def inside(p):
        return within(p, scratch)
    real_run, real_bridge, real_remove = modinstall.run_job, bridge.install, bridge.remove

    def guarded_run(job_path, recover=False):
        import json
        with open(job_path, encoding="utf-8") as f:
            job = json.load(f)
        if not (inside(job.get("game_root", "")) and inside(job.get("user_dir", ""))):
            return {"ok": False, "error": "Scratch tracker: only a fake game folder inside the scratch folder can be changed."}
        return real_run(job_path, recover)
    modinstall.run_job = guarded_run
    modinstall.run_elevated = lambda *x, **k: "declined"
    bridge.install = lambda user_dir: real_bridge(user_dir) if inside(user_dir) else None
    bridge.remove = lambda user_dir: real_remove(user_dir) if inside(user_dir) else False
    sys.argv = ["server", game, "--port", str(a.port), "--data", data, "--no-browser", "--no-deep-scan"] + (["--studio"] if a.studio else [])
    server.main()


if __name__ == "__main__":
    main()
