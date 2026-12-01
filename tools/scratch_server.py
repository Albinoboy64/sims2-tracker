"""A test copy of the tracker on a scratch copy of your saves, for trying changes by hand (see CLAUDE.md).

    py tools\\scratch_server.py <scratch folder> [--copy-saves] [--port 8801]

--copy-saves copies your game's Neighborhoods folder (and its two small cache files) into <scratch folder>\\game
first; the copy is only read from then on. The tracker's data for the test goes in <scratch folder>\\data. It
never looks at your real Documents folder, never checks for updates, and refuses your own tracker's ports
(8722/8723) and any scratch folder inside your game's save folder. Stop it with POST /api/quit or Ctrl+C;
delete the scratch folder when you're done.
"""
import argparse
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import discovery  # noqa: E402
import server  # noqa: E402
import updater  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Run the tracker on a scratch copy of your saves.")
    ap.add_argument("scratch")
    ap.add_argument("--copy-saves", action="store_true", help="copy your game's Neighborhoods folder in first")
    ap.add_argument("--port", type=int, default=8801)
    a = ap.parse_args()
    if a.port in (8722, 8723):
        sys.exit("That's your own tracker's port: use another one (8801 is the usual).")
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
    discovery.documents_folders = lambda: []          # never the real save folder
    discovery.quick_scan = lambda *x, **k: [game]
    discovery.deep_scan = lambda *x, **k: ([], True)
    updater.Updater.check = lambda self, *x, **k: None   # no network
    sys.argv = ["server", game, "--port", str(a.port), "--data", os.path.join(scratch, "data"), "--no-browser", "--no-deep-scan"]
    server.main()


if __name__ == "__main__":
    main()
