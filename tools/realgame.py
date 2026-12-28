"""The PC's real game is read-only to tests (audit items 1117 and 1136, 27 Dec 2026).

    import realgame; realgame.guard()

After that, this Python process is refused any ordinary change to the real saves, a real game install or the game's
crash dumps, before it happens and whichever thread asks: a PermissionError, kept in CHANGES and printed, and the
process ends as failed. Python tells an audit hook about each file call before doing it, so swapping a function doesn't
get past, and nor does a left-over thread of an earlier test: on 26 Dec such a thread met another test's stand-in and
the game's own Objects07.package was renamed. Refused too:
- starting a program that's in one of those folders, is given one (on its line, or in a new environment variable) or is
  started in one, and starting the game through Steam;
- moving the folder above one of them;
- Windows' own calls that change files or start programs (WINDOWS), wherever they'd be used: Python can't say what
  they're given. Use Python's own calls instead.
These say no a little too often, on purpose (1161): also to a program that would only have read the game, and to a
function of some other library that happens to be called "remove".

It stops accidents, not a test that sets out to get past it (1159, 1160). What it can't see:
- what another program does once it's running (Edge, git, another Python, the tracker's own reading processes), or is told
  in a way that doesn't show the folder: typed to it, encoded, in a .bat file, split between two variables;
- a file opened through Windows itself (CreateFileW) and what SQLite does after ATTACH or VACUUM INTO. test_realgame
  counts the first in each file that has it, and checks that none does the second;
- one of Windows' calls that isn't in WINDOWS, or is asked for by number, and a hard link outside that was there already.

What it looks after is what real_game_folders finds, and the install named in S2T_TEST_GAME. Not Windows' own Downloads,
the tracker's data, or a save folder kept somewhere only a deep search finds. The tools (scratch_server, release_check and
the like) run without it.

tests/helpers.py switches it on for a test file run by hand, tools/testgroup.py for every group of a build. There is no
switch for turning it off: a test that reads the real game on purpose (REAL_GAME) still can't change it. (Left set by hand,
S2T_REAL_FOLDERS would be believed.)
"""
import atexit
import os
import re
import sys
import threading
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHANGES = []       # what was refused, in words, oldest first
_folders = ()      # the real folders, each normcased and ending in a separator (1162: a tuple, so a test can't empty it by mistake)
_ids = set()       # and as Windows numbers them, for a name that says nothing (\\localhost\C$\...)
_start = {}        # the environment as it was when the guard went on
_on = [False]
WRITES = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND | getattr(os, "O_TEMPORARY", 0)   # (deleted when it's closed)
# What Python calls each change, and which of its arguments are the paths it would change. (Python gives a file's own
# number instead of its name for one that's open already; opening it for writing was refused.)
PATHS = {"os.remove": (0,), "os.rename": (0, 1), "os.rmdir": (0,), "os.mkdir": (0,), "os.chmod": (0,), "os.utime": (0,),
         "os.truncate": (0,), "os.link": (0, 1), "os.symlink": (1,), "_winapi.CopyFile2": (1,), "_winapi.CreateJunction": (1,),
         "sqlite3.connect": (0,), "sims2tracker.recycle": (0,)}
# Each way of starting a program: which arguments name it or are given to it, which is the folder it starts in, and which
# its environment (None: this process's own).
STARTS = {"subprocess.Popen": ((0, 1), 2, 3), "_winapi.CreateProcess": ((0, 1), 2, None), "os.system": ((0,), None, None),
          "os.spawn": ((1, 2), None, 3), "os.exec": ((0, 1), None, 2), "os.startfile": ((0,), None, None), "os.startfile/2": ((0, 2), 3, None)}
WINDOWS = re.compile(r"(Nt|Zw)?(DeleteFile|MoveFile|CopyFile|ReplaceFile|CreateDirectory|RemoveDirectory|CreateHardLink|CreateSymbolicLink"
                     r"|SetFileAttributes|SetFileInformation|WriteFile|CreateProcess|ShellExecute|WinExec)|WritePrivateProfile|SHCreateDirectory|_?w?(remove|unlink|rename|rmdir|mkdir|system|fopen|s?open)$")
WINAPI_WRITE = 0x40000000 | 0x10000000 | 0x10000 | 0x116   # (_winapi.CreateFile: write, all, delete, or a part of write)
OPEN_EXISTING = 3   # (_winapi.CreateFile: any other way makes a file or empties one, even when it's opened to be read)


def real_game_folders():
    """The PC's real save folders, game installs and the game's crash dumps: none on a PC without the game. A look-up that
    fails isn't hidden: tests that don't know which folders to leave alone don't run."""
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    import tempfile
    import discovery
    import stability
    for docs in discovery.documents_folders():   # (1162: one that can't be read was passed over, and its saves with it)
        for base in (docs, os.path.join(docs, "EA Games"), os.path.join(docs, "Electronic Arts")):
            if os.path.isdir(base):
                os.listdir(base)
    dumps = os.path.join(tempfile.gettempdir(), *stability.DUMP_FOLDER)   # (the Legacy Collection's crash dumps)
    return list(discovery.quick_scan()) + list(discovery.game_installs()) + ([dumps] if os.path.isdir(dumps) else [])


def folder_keys(paths):
    """Each folder as it's compared: its full name in lower case, as given and as it really is (Documents can be a link),
    ending in a separator, so a folder whose name only starts the same isn't taken for it."""
    return sorted({n for p in paths if p and p.strip() for n in _names(p.strip())})


def _names(p):
    """A path as it was given and as it really is: past a link, a junction or a short name such as PROGRA~2."""
    if isinstance(p, bytes):
        p = os.fsdecode(p)
    p = os.fspath(p)
    if p.lower().startswith("file:"):   # (a database can be named that way)
        p = urllib.request.url2pathname(urllib.parse.urlsplit(p).path)
    for x in (os.path.abspath(p), os.path.realpath(p)):
        x = os.path.normcase(x)
        if x.startswith("\\\\?\\unc\\"):
            x = "\\\\" + x[8:]
        yield os.path.join(x[4:] if x.startswith("\\\\?\\") else x, "")


def _numbered(p):
    """The path and the folders above it, as Windows numbers them: the same whatever they're called."""
    p = p.rstrip(os.sep)
    while True:
        try:
            st = os.stat(p)
            yield st.st_dev, st.st_ino
        except OSError:   # (not there yet: the folder it would be in is)
            pass
        up = os.path.dirname(p)
        if up == p:
            return
        p = up


def is_real(p):
    if p is None or isinstance(p, int) or str(p).lower().startswith("\\\\.\\pipe\\"):   # (a pipe: asking about one can use it up)
        return False
    try:
        names = list(_names(p))
        return any(n.startswith(f) for n in names for f in _folders) or any(n.startswith("\\\\") and not _ids.isdisjoint(_numbered(n)) for n in names)
    except (TypeError, ValueError, OSError):   # (not a path at all)
        return False


def _is_above(p):
    """A folder with a real one somewhere in it."""
    try:
        return any(f.startswith(n) for n in _names(p) for f in _folders)
    except (TypeError, ValueError, OSError):
        return False


def _named_in(a, cwd=None):
    """Whether a program's line, or one thing it's given, names a real folder. (Windows gets the program and what it's given
    as one line, so the paths are looked for inside it.) cwd: where the program starts, for a path told from there."""
    try:
        a = os.fsdecode(a)
    except (TypeError, ValueError):
        return False
    if "steam://" in a.lower():
        return True
    a = os.path.normcase(a)
    if any(f in a + os.sep or f[:-1] + '"' in a for f in _folders):
        return True
    words = [q or w for q, w in re.findall(r'"([^"]+)"|(\S+)', a)]
    return any(is_real(w) for w in words if ":" in w or w.startswith("\\\\")) \
        or cwd is not None and any(is_real(os.path.join(cwd, w)) or _is_above(os.path.join(cwd, w)) for w in words if ":" not in w and (w[:1] not in ("", ".", "-", "/") or re.match(r"\.\.?[\\/]", w)))   # (through a link; from its own folder: 1160; and a folder with one in it: 1238)


def _starts(args, given, folder, env):
    """Whether a program about to be started is in the real game, is given one of its folders, or starts in or just above one."""
    def at(k):
        return args[k] if k is not None and k < len(args) else None
    cwd = at(folder) or os.getcwd()
    for a in map(at, given):
        if any(_named_in(x, os.fsdecode(cwd)) for x in ([a] if isinstance(a, (str, bytes)) or a is None else a)):
            return True
    if is_real(cwd) or any(os.path.dirname(f[:-1]) + os.sep == n for n in _names(cwd) for f in _folders):
        return True
    env = at(env) if at(env) is not None else os.environ
    return any(_start.get(k) != v and _named_in(v) for k, v in (env.items() if hasattr(env, "items") else ()))


def _hook(event, args):
    if event == "open":
        if not isinstance(args[2], int) or not args[2] & WRITES or not is_real(args[0]):
            return
        what = args[0]
    elif event in PATHS:
        what = next((args[i] for i in PATHS[event] if i < len(args) and is_real(args[i])), None)
        if what is None and event == "os.rename" and _is_above(args[0]):
            what = args[0]
        if what is None or event == "os.mkdir" and os.path.isdir(what):   # (making a folder that's there changes nothing)
            return
    elif event in STARTS:
        if not _starts(args, *STARTS[event]):
            return
        what = next((a for a in args if isinstance(a, (str, bytes)) or isinstance(a, (list, tuple)) and a), "")
    elif event == "ctypes.dlsym":   # (told once for each function of each library, so a refused one is refused every time)
        if not isinstance(args[1], str) or not WINDOWS.match(args[1]):
            return
        what = f"{args[1]}, Windows' own call: use Python's"
    elif event == "_winapi.CreateFile":
        if not args[1] & WINAPI_WRITE and args[3] == OPEN_EXISTING or not is_real(args[0]):
            return
        what = args[0]
    else:
        return
    said = f"{event} {what} (thread {threading.current_thread().name})"
    CHANGES.append(said)
    print(f"Tried to change the PC's real game, refused: {said}", file=sys.stderr, flush=True)
    raise PermissionError(13, "a test may not change the real game (tools/realgame.py)", str(what))


def _ended():
    """A refusal that the code carried on past still fails a test file run by hand."""
    if CHANGES:
        print(f"FAILED: {len(CHANGES)} change(s) to the PC's real game refused, the first: {CHANGES[0]}", file=sys.stderr, flush=True)
        sys.stdout.flush()
        os._exit(1)


def guard(folders=None):
    """Switch the guard on for the rest of this process. The folders are S2T_REAL_FOLDERS's (a build looks them up once
    for all its groups), else looked up here, with the install named in S2T_TEST_GAME. Asked again, it only adds folders."""
    global _folders
    if folders is None:
        folders = [p for p in os.environ.get("S2T_REAL_FOLDERS", "").split(os.pathsep) if p.strip()] or real_game_folders()
        folders += [os.environ.get("S2T_TEST_GAME", "")]
    _folders = tuple(sorted({*_folders, *folder_keys(folders)}))
    for f in _folders:
        try:
            _ids.add((os.stat(f).st_dev, os.stat(f).st_ino))
        except OSError:
            pass
    if not _on[0]:
        _on[0] = True
        _start.update(os.environ)
        atexit.register(_ended)
        sys.addaudithook(_hook)
