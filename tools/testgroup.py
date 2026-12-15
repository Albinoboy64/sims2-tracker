"""One test group of the build (tools\\build_portable.py runs eight of these at once, from the tests folder).

    py -B tools\\testgroup.py <seconds before the thread dump> <times.json> test_a test_b ...

Runs the named test modules like `python -m unittest`, prints where every thread is shortly before the build's time
limit (so a stuck group shows what it was doing), and writes how long each test file took to times.json (release
tooling (g), 15 Dec 2026). A file's time runs from the end of the file before it to its own last test, so its class
and module set-up count too.
"""
import faulthandler
import json
import os
import sys
import time
import unittest

TIMES = {}
_last = [time.perf_counter()]


class TimedResult(unittest.TextTestResult):
    def stopTest(self, test):
        super().stopTest(test)
        now = time.perf_counter()
        mod = type(test).__module__
        TIMES[mod] = TIMES.get(mod, 0.0) + now - _last[0]
        _last[0] = now


def main():
    dump_after, out, mods = float(sys.argv[1]), sys.argv[2], sys.argv[3:]
    sys.path.insert(0, os.getcwd())   # the tests folder: its helpers module
    faulthandler.dump_traceback_later(max(1.0, dump_after), exit=False)
    prog = unittest.main(module=None, argv=["unittest", *mods], exit=False,
                         testRunner=unittest.TextTestRunner(resultclass=TimedResult))
    try:
        with open(out, "w", encoding="utf-8") as f:
            json.dump({m: round(t, 1) for m, t in TIMES.items()}, f)
    except OSError:
        pass
    sys.exit(0 if prog.result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
