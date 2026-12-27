"""The PC's real game is read-only to tests (audit item 1117, 27 Dec 2026).

    import realgame; realgame.guard()

After that, nothing in this Python process can change a file or folder of the real saves, a real game install or the
game's crash dumps, start a program or file in them, or start the game through Steam: the attempt is refused before it
happens (a PermissionError), kept in CHANGES and printed, whichever thread made it. Python tells an audit hook about
each of these before doing it, so a test can't slip past by swapping a function, and one left-over thread of an earlier
test can't either: on 26 Dec such a thread met another test's stand-in and the game's own Objects07.package was renamed.

tests/helpers.py switches it on for a test file run by hand, tools/testgroup.py for every group of a build. There is no
switch for turning it off: a test that reads the real game on purpose (REAL_GAME) still can't change it. It doesn't
reach into other programs a test starts (Edge, git, another Python), so one that's handed a real folder isn't started.
"""
import os
import re
import sys
import threading
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHANGES = []       # what was refused, in words, oldest first
_folders = []      # the real folders, each normcased and ending in a separator
_on = [False]
WRITES = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
# What Python calls each change, and which of its arguments are the paths it would change. (A file's own number instead
# of its name can only come from an open, which was refused if it was for writing.)
PATHS = {"os.remove": (0,), "os.rename": (0, 1), "os.rmdir": (0,), "os.mkdir": (0,), "os.chmod": (0,), "os.utime": (0,),
         "os.truncate": (0,), "os.link": (0, 1), "os.symlink": (1,), "_winapi.CopyFile2": (1,), "_winapi.CreateJunction": (1,),
         "sqlite3.connect": (0,), "os.startfile": (0,), "os.startfile/2": (0,), "sims2tracker.recycle": (0,)}


def real_game_folders():
    """The PC's real save folders, game installs and the game's crash dumps."""
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    try:
        import tempfile
        import discovery
        import stability
        dumps = os.path.join(tempfile.gettempdir(), *stability.DUMP_FOLDER)   # (the Legacy Collection's crash dumps)
        return list(discovery.quick_scan()) + list(discovery.game_installs()) + ([dumps] if os.path.isdir(dumps) else [])
    except Exception:   # (a PC without the game, or a folder that can't be read: nothing to watch)
        return []


def folder_keys(paths):
    """Each folder as it's compared: its full name in lower case, ending in a separator, so a folder whose name only
    starts the same isn't taken for it."""
    return sorted({os.path.join(os.path.normcase(os.path.abspath(p.strip())), "") for p in paths if p and p.strip()})


def _names(p):
    """A path as it was given and as it really is: past a link, a junction or a short name such as PROGRA~2."""
    if isinstance(p, bytes):
        p = os.fsdecode(p)
    p = os.fspath(p)
    if p.lower().startswith("file:"):   # (a database can be named that way)
        p = urllib.request.url2pathname(urllib.parse.urlsplit(p).path)
    for x in (os.path.abspath(p), os.path.realpath(p)):
        x = os.path.normcase(x)
        yield os.path.join(x[4:] if x.startswith("\\\\?\\") else x, "")


def is_real(p):
    if p is None or isinstance(p, int):
        return False
    try:
        return any(n.startswith(f) for n in _names(p) for f in _folders)
    except (TypeError, ValueError, OSError):   # (not a path at all)
        return False


def _hands_over(args):
    """A program about to be started: is it in the real game, or is it given one of its folders? (Windows gets the
    program and what it's given as one line, so the paths are looked for inside it.)"""
    for a in args[:2]:
        for one in ([a] if isinstance(a, (str, bytes)) else list(a or ())):
            try:
                one = os.path.normcase(os.fsdecode(one))
            except (TypeError, ValueError):
                continue
            if any(f in one + os.sep or f[:-1] + '"' in one for f in _folders):
                return True
            if any(is_real(q or w) for q, w in re.findall(r'"([^"]+)"|(\S+)', one) if ":" in (q or w)):   # (through a link)
                return True
    return False


def _hook(event, args):
    if event == "open":
        if not isinstance(args[2], int) or not args[2] & WRITES or not is_real(args[0]):
            return
        what = args[0]
    elif event in PATHS:
        got = [args[i] for i in PATHS[event] if i < len(args)]
        what = next((p for p in got if is_real(p)), None)
        if what is None and event.startswith("os.startfile") and str(got[0]).lower().startswith("steam:"):
            what = got[0]
        if what is None or event == "os.mkdir" and os.path.isdir(what):   # (making a folder that's there changes nothing)
            return
    elif event == "subprocess.Popen":
        if not _hands_over(args):
            return
        what = args[1]
    else:
        return
    said = f"{event} {what} (thread {threading.current_thread().name})"
    CHANGES.append(said)
    print(f"Tried to change the PC's real game, refused: {said}", file=sys.stderr, flush=True)
    raise PermissionError(13, "a test may not change the real game (tools/realgame.py)", str(what))


def guard(folders=None):
    """Switch the guard on for the rest of this process. The folders are S2T_REAL_FOLDERS's (a build looks them up once
    for all its groups), else looked up here. Asked again, it only adds folders."""
    if folders is None:
        folders = [p for p in os.environ.get("S2T_REAL_FOLDERS", "").split(os.pathsep) if p.strip()] or real_game_folders()
    _folders[:] = sorted({*_folders, *folder_keys(folders)})
    if not _on[0]:
        _on[0] = True
        sys.addaudithook(_hook)
