"""Why something went wrong, in words a player can use: never Windows' own text, a file's path or Python's (122, 411).
The whole reason goes in the log."""
import json
import logging
import os
import stat
import struct
import zipfile

import dbpf

log = logging.getLogger("tracker")

WIN_REASONS = {5: "Windows refused access to a file", 32: "another program is using one of the files",
               33: "another program is using one of the files", 28: "the drive is full", 112: "the drive is full",
               2: "a file it needed has gone", 3: "a folder it needed has gone"}
# Windows' own numbers only: Python's errno uses some of the same for other things
MORE = {19: "the drive is read-only", 21: "the drive isn't ready", 53: "the network folder isn't answering", 67: "the network folder isn't answering",
        64: "the network folder isn't answering", 123: "Windows doesn't allow that name", 206: "the file's path is too long for Windows",
        225: "your antivirus stopped it", 226: "your antivirus stopped it", 1392: "the file is damaged", 23: "the drive couldn't read the file"}


def _read_only(path):
    try:
        st = os.stat(path)
        return stat.S_ISREG(st.st_mode) and not st.st_mode & stat.S_IWRITE
    except (OSError, ValueError):
        return False


def _too_long(path):
    """Whether it's the path's length that stopped it (712): there when asked for in the form that has no limit, or its folder
    is and the file could only be missing or new. With its folder gone too, it's simply not there."""
    whole = os.path.abspath(path)
    whole = whole if whole.startswith("\\\\") else "\\\\?\\" + whole
    try:
        if os.path.exists(whole):
            return True
        return not _long_paths_on() and os.path.isdir(os.path.dirname(whole))
    except (OSError, ValueError):
        return True


def _long_paths_on():
    """Windows' own switch for long paths (Python takes them when it's on)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as k:
            return winreg.QueryValueEx(k, "LongPathsEnabled")[0] == 1
    except (ImportError, OSError):
        return False


def win_reason(e):
    """Why Windows wouldn't do it."""
    n, at = getattr(e, "winerror", None) or 0, [p for p in (e.filename, e.filename2) if isinstance(p, str)] if isinstance(e, OSError) else []
    if (n in (2, 3) or getattr(e, "errno", None) == 2) and any(len(p) >= (248 if n == 3 else 260) and _too_long(p) for p in at):   # (623) what Windows says of a path it can't take
        return MORE[206]
    if (n == 5 or not n and getattr(e, "errno", None) == 13) and any(_read_only(p) for p in at):   # (712: 32 is a file open elsewhere, read-only or not)
        return "a file is read-only"
    return {**WIN_REASONS, **MORE}.get(getattr(e, "winerror", None) or 0) or WIN_REASONS.get(getattr(e, "errno", None) or 0) \
        or {13: "Windows refused access to a file"}.get(getattr(e, "errno", None) or 0) or "Windows couldn't do it"


def why(e):
    """The reason for a message's "Couldn't <do it>: <reason>": the tracker's own errors already say it."""
    if isinstance(e, OSError):
        log.warning("Said to the player as “%s”: %s: %s", win_reason(e), type(e).__name__, e)   # (622: with the file and Windows' number, which %r leaves out)
        return win_reason(e)
    if isinstance(e, (zipfile.BadZipFile, dbpf.Damaged, struct.error, KeyError, IndexError, UnicodeError, json.JSONDecodeError)):
        log.warning("Said to the player as a damaged file: %r", e)
        return "the file is damaged"
    return str(e).rstrip(".")
