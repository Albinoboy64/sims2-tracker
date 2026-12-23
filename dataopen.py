"""Opening the tracker's own data when it's damaged (audit of 8.47, item 18).

A tracker.db that SQLite can't read used to stop every start, with the good daily copies sitting unused in
<data>/backups, and the first start after an update was taken for the new version's fault. Now the damaged file is
kept under another name, the newest daily copy that passes SQLite's own check takes its place, and the page says so.
With no good copy the start still fails, but with its own exit code, so the launcher never undoes an update for it.
"""
import logging
import os
import re
import shutil
import sqlite3
import time

import safefile

log = logging.getLogger("tracker")

DAMAGED_EXIT = 4   # main's exit code: the data can't be opened and no copy can take its place
READY = ".put-back"   # a checked copy on its way to being tracker.db
COPY_RE = re.compile(r"tracker-(\d{4}-\d{2}-\d{2})\.db")


class Damaged(Exception):
    """tracker.db is damaged and no daily copy can be used."""


def is_damage(e):
    """Whether this error means the file itself is damaged (or isn't a database), not that it's locked or the drive is full."""
    code = getattr(e, "sqlite_errorcode", None)
    if code is not None:
        return code & 0xFF in (sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB)
    return isinstance(e, sqlite3.DatabaseError) and bool(re.search(r"malformed|not a database", str(e)))


def good(path):
    """Whether a copy opens and passes SQLite's own check."""
    conn = None
    try:
        conn = sqlite3.connect(path, timeout=5)
        return (conn.execute("PRAGMA quick_check").fetchone() or [""])[0] == "ok" \
            and conn.execute("SELECT 1 FROM sqlite_master WHERE name='settings'").fetchone() is not None
    except sqlite3.Error:
        return False
    finally:
        if conn is not None:
            conn.close()


def holds_nothing(path):
    """(305) Whether the database is there but was never set up, or was wiped: no tables at all, so no neighbourhood was
    ever read into it. SQLite opens such a file (0 bytes is a valid empty database) and the tracker started with nothing."""
    if not os.path.isfile(path):
        return False
    conn = None
    try:
        conn = sqlite3.connect(path, timeout=5)   # (with its -wal, where a database's first tables can still be)
        return conn.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone() is None
    except sqlite3.Error:
        return False   # (damaged or locked: found out as it's opened)
    finally:
        if conn is not None:
            conn.close()


def has_hoods(path):
    """Whether a database has a neighbourhood in it."""
    conn = None
    try:
        conn = sqlite3.connect(path, timeout=5)
        return conn.execute("SELECT 1 FROM hoods LIMIT 1").fetchone() is not None
    except sqlite3.Error:
        return False
    finally:
        if conn is not None:
            conn.close()


def newest_good(folder):
    """(date, path) of the newest daily copy that can be used, or None."""
    try:
        names = os.listdir(folder)
    except OSError:
        return None
    for name in sorted((n for n in names if COPY_RE.fullmatch(n)), reverse=True):
        if good(os.path.join(folder, name)):
            return COPY_RE.fullmatch(name).group(1), os.path.join(folder, name)
        log.warning("The daily data copy %s can't be used either", name)
    return None


def _aside(path):
    """Move the database and its two side files to a name of their own. Nothing is deleted. A side file left behind
    would be read into the copy that takes the database's place."""
    stem = os.path.join(os.path.dirname(path), time.strftime("tracker-damaged-%Y-%m-%d-%H%M%S.db"))
    for end in ("", "-wal", "-shm"):
        if os.path.exists(path + end):
            os.replace(path + end, stem + end)
    return os.path.basename(stem)


KEPT_ASIDE = 2   # damaged databases kept, newest first


def _tidy_aside(folder):
    """(311) Only the newest damaged databases are kept: each is as big as the tracker's data, and they were never removed."""
    try:
        old = sorted(n for n in os.listdir(folder) if re.fullmatch(r"tracker-damaged-\d{4}-\d{2}-\d{2}-\d{6}\.db", n))[:-KEPT_ASIDE]
    except OSError:
        return
    for n in old:
        for end in ("", "-wal", "-shm"):
            try:
                os.remove(os.path.join(folder, n + end))
            except OSError:
                pass   # (not there, or held: tried again the next time)


def _finish(path):
    """Give a checked copy the database's name, whatever is left of the old one having been set aside."""
    kept = _aside(path)
    os.replace(path + READY, path)
    return kept


def open_store(path, copies, make):
    """make(path) (db.Store), after putting the newest good copy in a damaged database's place if it comes to that."""
    if os.path.exists(path + READY) and not os.path.exists(path):   # a crash between the two renames
        _finish(path)
    empty = holds_nothing(path) and newest_good(copies)
    if empty:   # (with no copy it's a new tracker's first start, and goes on as one)
        log.error("The tracker's data is empty")
    else:
        try:
            return make(path)
        except sqlite3.DatabaseError as e:
            if not is_damage(e):
                raise
            log.error("The tracker's data can't be read (%s)", e)
    found = empty or newest_good(copies)
    if not found:
        raise Damaged("the tracker's data is damaged and there's no good daily copy to use")
    date, copy = found
    tmp = path + READY + safefile.TEMP
    shutil.copyfile(copy, tmp)
    with open(tmp, "rb+") as f:
        os.fsync(f.fileno())
    os.replace(tmp, path + READY)
    kept = _finish(path)
    log.error("Using the daily copy of %s instead; the file that was there is kept as %s", date, kept)
    _tidy_aside(os.path.dirname(path))
    store = make(path)
    store.set_setting("data_put_back", {"from": date, "kept": kept, "at": time.time()})
    return store
