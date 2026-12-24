"""Why something went wrong, in words a player can use: never Windows' own text, a file's path or Python's (122, 411).
The whole reason goes in the log."""
import json
import logging
import struct
import zipfile

import dbpf

log = logging.getLogger("tracker")

WIN_REASONS = {5: "Windows refused access to a file", 32: "another program is using one of the files",
               33: "another program is using one of the files", 28: "the drive is full", 112: "the drive is full",
               2: "a file it needed has gone", 3: "a folder it needed has gone"}
# Windows' own numbers only: Python's errno uses some of the same for other things
MORE = {19: "the drive is read-only", 21: "the drive isn't ready", 53: "the network folder isn't answering", 67: "the network folder isn't answering",
        64: "the network folder isn't answering", 123: "Windows doesn't allow that name", 206: "the folder's path is too long for Windows",
        225: "your antivirus stopped it", 226: "your antivirus stopped it", 1392: "the file is damaged", 23: "the drive couldn't read the file"}


def win_reason(e):
    """Why Windows wouldn't do it."""
    return {**WIN_REASONS, **MORE}.get(getattr(e, "winerror", None) or 0) or WIN_REASONS.get(getattr(e, "errno", None) or 0) \
        or {13: "Windows refused access to a file"}.get(getattr(e, "errno", None) or 0) or "Windows couldn't do it"


def why(e):
    """The reason for a message's "Couldn't <do it>: <reason>": the tracker's own errors already say it."""
    if isinstance(e, OSError):
        log.warning("Said to the player as “%s”: %r", win_reason(e), e)
        return win_reason(e)
    if isinstance(e, (zipfile.BadZipFile, dbpf.Damaged, struct.error, KeyError, IndexError, UnicodeError, json.JSONDecodeError)):
        log.warning("Said to the player as a damaged file: %r", e)
        return "the file is damaged"
    return str(e).rstrip(".")
