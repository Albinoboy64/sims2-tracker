"""Starts Sims 2 Tracker Studio (test): the tracker with Studio switched on, from the test build's own folder.

"Start Studio (test).bat" runs this with the build's own Python. It uses the build's own data folder (started from a
copy of your tracker's data, see studio/test_build.py), its own port (8850, outside 8722-8799 where your own tracker
lives) and never checks for updates, so it can't turn into the released tracker or touch your own copy's data. Like
the tracker, it only ever reads your saves and game files.
"""
import os
import sys

STUDIO = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(STUDIO)
BUILD = os.path.dirname(APP)
PORT = 8850
sys.path.insert(0, APP)

import server  # noqa: E402
import updater  # noqa: E402


def main():
    updater.Updater.check = lambda self, *a, **k: None   # a test build never updates itself
    data = os.path.join(BUILD, "data")
    os.makedirs(data, exist_ok=True)
    sys.argv = ["server", "--port", str(PORT), "--data", data, "--studio"] + [a for a in sys.argv[1:] if a == "--no-browser"]
    return server.main()


if __name__ == "__main__":
    sys.exit(main())
