"""Safe writes, and tidying up after a crash. For the tracker's own files only, never game files."""
import json
import os
import shutil
import sys
import threading
import time

# Half-written files and folders end in this while they're being made, so a crash or power cut never
# leaves something that looks finished, and leftovers are easy to recognise as the tracker's own.
TEMP = ".tracker-part"


def open_shared(path, buffering=-1):
    """Open a file to read it, letting another program delete or rename it meanwhile. Python's own open() doesn't
    allow that on Windows, so a save the game made at the very moment the tracker was reading a file could fail. Used
    for the game's files (saves, the Live link's files, Downloads); the tracker only ever reads them. buffering as
    open()'s (0 for reads by seeking that shouldn't read ahead)."""
    if os.name != "nt":
        return open(path, "rb", buffering=buffering)
    import ctypes
    import msvcrt
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                wintypes.DWORD, wintypes.HANDLE]
    h = k32.CreateFileW(os.path.abspath(path), 0x80000000, 0x1 | 0x2 | 0x4, None, 3, 0x80, None)   # GENERIC_READ;
    if h in (None, wintypes.HANDLE(-1).value):   # share read, write and delete; OPEN_EXISTING; FILE_ATTRIBUTE_NORMAL
        err = ctypes.get_last_error()
        raise OSError(None, ctypes.FormatError(err).strip(), path, err)
    try:
        fd = msvcrt.open_osfhandle(h, os.O_RDONLY | getattr(os, "O_BINARY", 0))
    except OSError:
        k32.CloseHandle(wintypes.HANDLE(h))
        raise
    return os.fdopen(fd, "rb", buffering=buffering)


def read_shared(path, limit=-1):
    """A file's bytes, read with open_shared."""
    with open_shared(path) as f:
        return f.read(limit)


def copy_shared(src, dst):
    """shutil.copy2 (the bytes, then the times and attributes), reading the source with open_shared, so the game can
    still rename or replace it while it's copied (phase 4c: hoodversions.copy_tree)."""
    with open_shared(src) as fin, open(dst, "wb") as fout:
        shutil.copyfileobj(fin, fout, 1 << 20)
    shutil.copystat(src, dst)
    return dst


class Unreadable(ValueError):
    """A list of the tracker's own is there but can't be read, so it mustn't be written over."""


def _unread_says(path, what):
    """(311) Said each time a damaged list stops a change, so it also says the way out."""
    return (f"The tracker can't read {what}, so nothing was changed. To start a new list, close the tracker and rename "
            f"{path}. Your custom content stays as it is.")


def read_list(path, empty, what):
    """(audit of 8.47, item 21) A JSON list of the tracker's own: `empty` when there's no such file yet. One that's
    there but can't be read (another program holding it for a moment, or damaged) used to count as empty, and the next
    change then wrote a list with only that change in it. Now that stops the change (Unreadable), after a few tries."""
    for k in range(4):
        try:
            got = json.loads(read_shared(path).decode("utf-8"))
        except FileNotFoundError:
            return empty
        except OSError as e:
            if not os.path.lexists(path):   # (open_shared's own error isn't always FileNotFoundError)
                return empty
            if k == 3:
                raise Unreadable(f"Another program is using {what} ({os.path.basename(path)}), so nothing was changed. "
                                 "Try again in a moment.") from e
            time.sleep(0.1 * (k + 1))
            continue
        except ValueError as e:
            raise Unreadable(_unread_says(path, what)) from e
        if type(got) is not type(empty):
            raise Unreadable(_unread_says(path, what))
        return got
    return empty


def write_json(path, obj, **dump_args):
    """Write a JSON file so a crash or power cut leaves the old file or the new one, never half of one."""
    write_bytes(path, json.dumps(obj, **dump_args).encode("utf-8"))


REPLACE_TRIES = 9


def write_bytes(path, data):
    """Write a file so a crash or power cut leaves the old file or the new one, never half of one."""
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}{TEMP}"   # one per writer (audit SV13); still ends in TEMP
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        for k in range(REPLACE_TRIES):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                # Windows refuses to replace a file another thread or program has open for a moment (a reader of the
                # same list, a virus scanner): tried again for about two seconds before giving up (audit 20 Dec)
                if k == REPLACE_TRIES - 1:
                    raise
                time.sleep(0.05 * (k + 1))
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _drop(path, gone):
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.remove(path)
        gone.append(path)
    except OSError:
        pass


def same_bytes(a, b):
    """Whether two files hold the same bytes (either may still be open in another program)."""
    with open_shared(a) as fa, open_shared(b) as fb:
        while True:
            x, y = fa.read(1 << 20), fb.read(1 << 20)
            if x != y:
                return False
            if not x:
                return True


def remove_tree(path):
    """Remove a folder of copies, read-only files too (a copy keeps the mark, and Windows won't remove a file that has
    it). What still won't go is left: the caller looks."""
    import stat

    def again(remove, p, _why):
        if remove not in (os.unlink, os.remove, os.rmdir):
            return
        try:
            os.chmod(p, stat.S_IREAD | stat.S_IWRITE)
            remove(p)
        except OSError:
            pass
    shutil.rmtree(path, **{"onexc" if sys.version_info >= (3, 12) else "onerror": again})


def remove_file(path):
    """Remove a file, one marked read-only too."""
    try:
        os.remove(path)
    except PermissionError:
        import stat
        was = os.stat(path).st_mode
        if was & stat.S_IWRITE:   # (something else has it open)
            raise
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
        try:
            os.remove(path)
        except OSError:
            os.chmod(path, was)
            raise


def drive_of(path):
    """The drive a path is really on: junctions and links followed (a Documents or Downloads folder moved to
    another drive with a junction is on that drive), from the nearest folder that exists. "" if unknown."""
    p = os.path.abspath(path)
    while p and not os.path.exists(p):
        up = os.path.dirname(p)
        if up == p:
            break
        p = up
    try:
        p = os.path.realpath(p)
    except (OSError, ValueError):
        pass
    if p.startswith("\\\\?\\"):
        p = p[4:]
    return os.path.splitdrive(p)[0].upper()


_DEVICES = ({"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
            | {k + d for k in ("COM", "LPT") for d in "0123456789\u00b9\u00b2\u00b3"})


def reserved_name(part):
    """Whether Windows takes this file or folder name for a device: CON, LPT2, "aux .txt", COM\u00b9 and the like (one
    check for every place that makes or accepts a name, readiness review)."""
    return isinstance(part, str) and part.split(".")[0].rstrip(" ").upper() in _DEVICES


def holds(path, data):
    """Whether the file at path holds exactly these bytes (read in pieces; False if it can't be read)."""
    try:
        if os.path.getsize(path) != len(data):
            return False
        at = 0
        with open(path, "rb") as f:
            for piece in iter(lambda: f.read(1 << 20), b""):
                if piece != data[at:at + len(piece)]:
                    return False
                at += len(piece)
        return at == len(data)
    except OSError:
        return False


def plain_relative(rel):
    """Whether `rel` is a plain relative path, before anything looks at it on disk. A path from a request that starts
    with \\\\server (or a drive) would replace the folder it's joined to, and only looking it up makes Windows contact
    that server and offer it the player's sign-in (readiness review)."""
    if not isinstance(rel, str) or not rel or "\0" in rel:
        return False
    return not (os.path.isabs(rel) or os.path.splitdrive(rel)[0] or rel[:1] in "\\/")


def same_volume(a, b):
    """Whether two paths are on one drive, so a rename moves between them (audit I-CC2)."""
    return drive_of(a) == drive_of(b)


def tidy_leftovers(data_dir, app_dir):
    """Remove half-written files and work folders a crash or power cut left in the tracker's own folders
    (call at start, before anything else runs). Returns what was removed, for the log."""
    gone = []
    # the data folder, daily copies of tracker.db, old copies being read (SR9), the app
    for folder in (data_dir, os.path.join(data_dir, "backups"), os.path.join(data_dir, "_old copies"), app_dir):
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        for n in names:
            if n.endswith(TEMP):
                _drop(os.path.join(folder, n), gone)
    # Updates being got ready (downloaded and unpacked) are only ever needed while the tracker runs.
    _drop(os.path.join(data_dir, "Custom Content Changes", "_incoming"), gone)
    # Mod-list backups being made, and mods being moved into the Mod Archive, end in TEMP too.
    for sub in ("Custom Content Backups", "Custom Content Archive"):
        for dp, dirs, files in os.walk(os.path.join(data_dir, sub)):
            for n in dirs + files:
                if n.endswith(TEMP):
                    _drop(os.path.join(dp, n), gone)
            dirs[:] = [d for d in dirs if not d.endswith(TEMP)]
    # Custom content change sets: a set being made, or a file being copied in, ends in TEMP.
    for dp, dirs, files in os.walk(os.path.join(data_dir, "Custom Content Changes"), topdown=True):
        for n in dirs + files:
            if n.endswith(TEMP):
                _drop(os.path.join(dp, n), gone)
        dirs[:] = [d for d in dirs if not d.endswith(TEMP)]
    # Stored neighborhood versions: a copy cut short is a "<folder>.tracker-part"
    # in the version's own folder, which then has nothing else in it.
    shelves = os.path.join(data_dir, "Neighborhood Versions")
    try:
        vids = [e for e in os.scandir(shelves) if e.is_dir() and not e.name.startswith("_")]
    except OSError:
        vids = []
    for v in vids:
        try:
            inside = os.listdir(v.path)
        except OSError:
            continue
        for n in inside:
            if n.endswith(TEMP):
                _drop(os.path.join(v.path, n), gone)
        try:
            if not os.listdir(v.path):
                os.rmdir(v.path)
        except OSError:
            pass
    return gone
