"""One test group of the build (tools\\build_portable.py runs eight of these at once, from the tests folder).

    py -B tools\\testgroup.py <seconds before the thread dump> <times.json> test_a test_b ...

Runs the named test modules like `python -m unittest`, prints where every thread is shortly before the build's time
limit (so a stuck group shows what it was doing), and writes how long each test file took to times.json (release
tooling (g), 15 Dec 2026). A file's time runs from the end of the file before it to its own last test, so its class
and module set-up count too. With S2T_SHUFFLE=<seed> the tests run in a shuffled order (the shuffled run).

It also watches for tests reading the PC's real game folders (faster builds, 16 Dec 2026): build_portable passes the
real save folders and installs in S2T_REAL_FOLDERS, and any file opened or folder listed under one of them is named
with the test that did it, failing the group. Tests use made-up folders; one that reaches the real game is slower,
depends on what's on this PC, and could hold a file the game wants. A test that would change the real game is refused
before it happens (tools\\realgame.py) and fails the group too, reading on purpose (REAL_GAME) or not.
"""
import faulthandler
import json
import os
import sys
import time
import unittest

import realgame

TIMES = {}
_last = [time.perf_counter()]
REAL = []          # the real game folders, each normcased and ending in a separator
READS = {}         # {test id: set of real paths it opened or listed}
_current = ["(loading the test files)"]


def _watch(event, args):
    """An audit hook: notes opens and listings under a real game folder. It must never raise."""
    if event not in ("open", "os.listdir", "os.scandir") or not args:
        return
    p = args[0]
    try:
        if isinstance(p, bytes):
            p = os.fsdecode(p)
        if not isinstance(p, str):   # (a file descriptor)
            return
        k = os.path.join(os.path.normcase(os.path.abspath(p)), "")
    except Exception:
        return
    if _current[0] is None:
        return
    for r in REAL:
        if k.startswith(r):
            READS.setdefault(_current[0], set()).add(p)
            return


class TimedResult(unittest.TextTestResult):
    def startTest(self, test):
        _current[0] = None if getattr(test, "REAL_GAME", None) else test.id()   # (read on purpose, and said why)
        super().startTest(test)

    def stopTest(self, test):
        super().stopTest(test)
        now = time.perf_counter()
        mod = type(test).__module__
        TIMES[mod] = TIMES.get(mod, 0.0) + now - _last[0]
        _last[0] = now


_class_setup = unittest.suite.TestSuite._handleClassSetUp


def _handle_class_setup(suite, test, result):
    """A class's setUpClass runs before its first test starts: its reads go under that class, not the test before."""
    cls = type(test)
    _current[0] = None if getattr(cls, "REAL_GAME", None) else f"{cls.__module__}.{cls.__qualname__} (class set-up)"
    return _class_setup(suite, test, result)


def shuffled(suite, seed):
    """The same tests with their classes in a random order and each class's tests shuffled (a class stays together,
    so its setUpClass runs once). Finds tests that only pass after, or before, another."""
    import random
    rnd = random.Random(seed)
    by_class = {}

    def walk(s):
        for x in s:
            if isinstance(x, unittest.TestSuite):
                walk(x)
            else:
                by_class.setdefault(type(x), []).append(x)
    walk(suite)
    classes = list(by_class)
    rnd.shuffle(classes)
    out = unittest.TestSuite()
    for c in classes:
        tests = by_class[c]
        rnd.shuffle(tests)
        out.addTests(tests)
    return out


def main():
    dump_after, out, mods = float(sys.argv[1]), sys.argv[2], sys.argv[3:]
    sys.path.insert(0, os.getcwd())   # the tests folder: its helpers module
    faulthandler.dump_traceback_later(max(1.0, dump_after), exit=False)
    REAL[:] = realgame.folder_keys((os.environ.get("S2T_REAL_FOLDERS") or "").split(os.pathsep))
    realgame.guard()
    if REAL:
        unittest.suite.TestSuite._handleClassSetUp = _handle_class_setup
        sys.addaudithook(_watch)
    seed = os.environ.get("S2T_SHUFFLE")
    if seed:   # (the shuffled run) classes in a random order, and each class's tests too, the same for the same seed
        print(f"Shuffled with seed {seed}.")
        result = unittest.TextTestRunner(resultclass=TimedResult).run(shuffled(unittest.defaultTestLoader.loadTestsFromNames(mods), seed))
    else:
        result = unittest.main(module=None, argv=["unittest", *mods], exit=False,
                               testRunner=unittest.TextTestRunner(resultclass=TimedResult)).result
    try:
        with open(out, "w", encoding="utf-8") as f:
            json.dump({m: round(t, 1) for m, t in TIMES.items()}, f)
    except OSError:
        pass
    why = {}   # (audit of 8.47, item 55) what was skipped, for the build to add up
    for _, reason in result.skipped:
        reason = " ".join(str(reason).split())
        why[reason] = why.get(reason, 0) + 1
    for reason, n in sorted(why.items()):
        print(f"Skipped {n}: {reason}")
    for test, paths in sorted(READS.items()):
        shown = sorted(paths)
        print(f"Read the PC's real game folders: {test}: {shown[0]}" + (f" and {len(shown) - 1} more" if len(shown) > 1 else ""))
    for said in realgame.CHANGES:
        print(f"Tried to change the PC's real game, refused: {said}")
    sys.exit(0 if result.wasSuccessful() and not READS and not realgame.CHANGES else 1)


if __name__ == "__main__":
    main()
