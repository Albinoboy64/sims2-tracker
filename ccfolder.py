"""One reading of a Downloads folder, shared by everything that reads it (end-of-work plan, phase 5.5).

The Downloads check (ccscan), the record kept before custom content is set aside (modchanges), the stability check's
"what arrived before the crash" (stability), the 3D index (face3d.Install) and Studio's clash check (cc_check.World)
each used to walk the whole folder themselves. They now share one walk and one set of file dates and sizes, kept
until the folder changes: a "downloads" notice (notices.py) drops it, and so does any notice that came while it was
being read. Where Windows isn't watching the folder, a reading is reused only while it's younger than the caller
allows (by default not at all, so each reader reads the folder as it always did; the 3D index still decides for
itself when to look again, every 2 minutes where the folder isn't watched).

The reading keeps the folder exactly as os.walk saw it (each folder's subfolders and files in the order Windows
listed them, and the folders it couldn't open), and walk() plays it back the same way, sorting subfolders only if the
caller asks, so each reader's order and results are what its own os.walk gave.
"""
import os
import threading
import time

import notices

DEFAULT_AGE = 0.0   # seconds a reading of an unwatched folder is reused for


class Reading:
    """One folder as os.walk saw it at `at` (time.monotonic())."""

    def __init__(self, folder):
        self.folder = folder
        self.at = time.monotonic()
        self.stamp = notices.stamp(notices.DOWNLOADS)
        self.tree = {}      # folder path -> ([subfolder names], [file names]) in Windows' order
        self.errors = {}    # folder path -> the OSError os.walk met opening it
        self._stats = {}
        self._lock = threading.Lock()
        for dp, dn, fn in os.walk(folder, onerror=self._error):
            self.tree[dp] = (list(dn), list(fn))

    def _error(self, e):
        self.errors[e.filename or self.folder] = e

    def walk(self, dir_key=None, onerror=None):
        """(folder path, subfolder names, file names) as os.walk(folder, onerror=onerror) gives them, top down. The
        lists are fresh copies the caller may sort or trim (subfolders are visited in the order the list is left in,
        as os.walk does); dir_key sorts the subfolders first, as a reader's own dirs.sort(key=...) did."""
        def go(dp):
            if dp not in self.tree:
                e = self.errors.get(dp)
                if e is not None and onerror is not None:
                    onerror(e)
                return
            dirs, files = self.tree[dp]
            dirs, files = list(dirs), list(files)
            if dir_key is not None:
                dirs.sort(key=dir_key)
            yield dp, dirs, files
            for d in dirs:
                yield from go(os.path.join(dp, d))
        if self.folder in self.tree or self.folder in self.errors:
            yield from go(self.folder)
        elif onerror is not None and self.errors:
            onerror(next(iter(self.errors.values())))

    def files(self):
        """Every file's full path, in the order the walk meets them."""
        return [os.path.join(dp, f) for dp, _, fn in self.walk() for f in fn]

    def stat(self, path):
        """os.stat(path), read once per reading (raises OSError as os.stat does)."""
        with self._lock:
            got = self._stats.get(path)
        if got is None:
            try:
                got = os.stat(path)
            except OSError as e:
                got = e
            with self._lock:
                self._stats[path] = got
        if isinstance(got, OSError):
            raise got
        return got


_lock = threading.Lock()
_readings = {}   # normcased folder -> Reading
_reads = [0]     # how many times a folder was actually walked (tests)


def _key(folder):
    return os.path.normcase(os.path.abspath(folder))


def reading(folder, max_age=DEFAULT_AGE, fresh=False):
    """The shared reading of a Downloads folder. A watched folder's reading lasts until it changes; an unwatched
    one's until it's `max_age` seconds old. fresh=True walks it again now (before anything moves files)."""
    key = _key(folder)
    with _lock:
        got = _readings.get(key)
        if got is not None and not fresh:
            age = time.monotonic() - got.at
            if (notices.watched(folder) and got.stamp == notices.stamp(notices.DOWNLOADS) and age < notices.BACKSTOP) or age < max_age:
                return got
        got = Reading(folder)
        _reads[0] += 1
        _readings[key] = got
        return got


def forget(folder=None):
    """Drop the reading of one folder (or of all of them)."""
    with _lock:
        if folder is None:
            _readings.clear()
        else:
            _readings.pop(_key(folder), None)


def _on_downloads(info):
    f = info.get("folder")
    if not f:
        forget()
        return
    with _lock:   # a notice for a folder covers anything inside it, and a watched parent covers this one
        k = _key(f)
        for key in [x for x in _readings if x == k or x.startswith(k.rstrip(os.sep) + os.sep) or k.startswith(x.rstrip(os.sep) + os.sep)]:
            _readings.pop(key, None)


notices.listen(notices.DOWNLOADS, _on_downloads, "ccfolder")
notices.listen(notices.GAME_FOLDER, lambda info: forget(), "ccfolder (game folder)")
