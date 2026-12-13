"""One notice for each change the rest of the tracker cares about (end-of-work plan, phase 5.4).

Five things change under the tracker: the game folders it watches, a Downloads folder, a save, Studio's made items (one
added or undone) and a Live link session (a lot loaded or left). Each has one notice here. Whoever makes or notices the
change calls notify(kind, ...); every cache and view that depends on it listens, or compares stamp(kind) with the stamp
it last saw. The page asks /api/changes for the stamps, so it reloads only what changed.

Downloads folders are watched by Windows itself (FindFirstChangeNotification on a thread of its own): a file added,
removed, renamed or rewritten anywhere inside one gives a "downloads" notice a moment after the last change, with no
reading of the folder in between. Where Windows can't watch a folder, watched() says so and the readers fall back to
reading it again after a while, as before.

Nothing here imports the rest of the tracker or Studio: core code and Studio both call it.
"""
import logging
import os
import threading
import time
import weakref

log = logging.getLogger("tracker")

GAME_FOLDER, DOWNLOADS, SAVE, MADE, LIVE = "game_folder", "downloads", "save", "made", "live"
KINDS = (GAME_FOLDER, DOWNLOADS, SAVE, MADE, LIVE)

_lock = threading.RLock()
_stamps = {k: 0 for k in KINDS}
_last = {k: {} for k in KINDS}       # what the last notice of each kind said (for the page and the log)
_listeners = {k: [] for k in KINDS}  # [(name, weak or strong callable)]


def _ref(fn):
    """A bound method is held weakly, so a listener that goes away (the 3D faces are let go after 10 idle minutes)
    isn't kept alive by its listening; anything else is held as it is."""
    if hasattr(fn, "__self__") and hasattr(fn, "__func__"):
        return weakref.WeakMethod(fn)
    return lambda: fn


def listen(kind, fn, name=None):
    """Call fn(info) after each notice of this kind; info is the dict notify() was given, with "kind" and "stamp".
    Returns fn, so it works as a decorator. A listener that raises is logged and the others still run."""
    if kind not in KINDS:
        raise ValueError("unknown change: %r" % (kind,))
    with _lock:
        _listeners[kind].append((name or getattr(fn, "__qualname__", repr(fn)), _ref(fn)))
    return fn


def listeners(kind):
    """The names of the listeners of one kind that are still there (for tests and the log)."""
    with _lock:
        _listeners[kind] = [(n, r) for n, r in _listeners[kind] if r() is not None]
        return [n for n, _ in _listeners[kind]]


def notify(kind, **info):
    """Tell every listener that this kind of thing changed. info says what (a folder, a neighbourhood key, a file);
    a listener that only cares about one folder checks it. Returns the new stamp."""
    if kind not in KINDS:
        raise ValueError("unknown change: %r" % (kind,))
    with _lock:
        _stamps[kind] += 1
        stamp = _stamps[kind]
        info = dict(info, kind=kind, stamp=stamp, at=time.time())
        _last[kind] = info
        todo = [(n, r()) for n, r in _listeners[kind]]
        _listeners[kind] = [(n, r) for n, r in _listeners[kind] if r() is not None]
    for name, fn in todo:
        if fn is None:
            continue
        try:
            fn(info)
        except Exception:  # noqa: BLE001
            log.exception("A change notice listener failed (%s, %s)", kind, name)
    return stamp


def stamp(kind):
    """How many notices of this kind there have been since the tracker started (0 at first)."""
    return _stamps[kind]


def stamps():
    """{kind: stamp} for every kind, for the page's /api/changes."""
    with _lock:
        return dict(_stamps)


def last(kind):
    with _lock:
        return dict(_last[kind])


def same_folder(a, b):
    """True when two folder names point at the same place (case and slashes aside)."""
    if not a or not b:
        return False
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def concerns(info, folder):
    """True when a Downloads notice is about this folder (or names none, so it's about every folder)."""
    f = info.get("folder")
    return not f or same_folder(f, folder)


# ---------------------------------------------------------------- Windows watching the Downloads folders

QUIET = 2.0   # seconds without a further change before the notice goes out (an unpacked archive is one notice)
BACKSTOP = 600   # seconds: even a watched folder is looked at again after this, as Windows reports a file rewritten in
                 # place only once its cache is written out, so a notice can come late


class DownloadsWatch:
    """Windows' own change watch on each Downloads folder and everything inside it. One thread waits on all of them;
    nothing reads the folders. A folder that can't be watched (missing, a network drive that refuses, or not
    Windows) is simply not in watched(), and its readers check it again after a while instead."""

    def __init__(self):
        self._lock = threading.Lock()
        self._handles = {}      # normcased folder -> (handle, folder as given)
        self._thread = None
        self._stop = threading.Event()
        self._wake = None
        self._k = None
        if os.name == "nt":
            try:
                import ctypes
                from ctypes import wintypes
                k = ctypes.WinDLL("kernel32", use_last_error=True)
                k.FindFirstChangeNotificationW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL, wintypes.DWORD]
                k.FindFirstChangeNotificationW.restype = wintypes.HANDLE
                k.FindNextChangeNotification.argtypes = [wintypes.HANDLE]
                k.FindNextChangeNotification.restype = wintypes.BOOL
                k.FindCloseChangeNotification.argtypes = [wintypes.HANDLE]
                k.FindCloseChangeNotification.restype = wintypes.BOOL
                k.WaitForMultipleObjects.argtypes = [wintypes.DWORD, ctypes.c_void_p, wintypes.BOOL, wintypes.DWORD]
                k.WaitForMultipleObjects.restype = wintypes.DWORD
                k.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
                k.CreateEventW.restype = wintypes.HANDLE
                k.SetEvent.argtypes = [wintypes.HANDLE]
                k.CloseHandle.argtypes = [wintypes.HANDLE]
                self._k, self._ct = k, ctypes
                self._wake = k.CreateEventW(None, False, False, None)
            except (OSError, AttributeError):
                self._k = None

    # file names, folder names, sizes and last-write times, anywhere below the folder
    FLAGS = 0x1 | 0x2 | 0x8 | 0x10

    def watch(self, folders):
        """Watch exactly these folders from now on (missing ones are skipped)."""
        if self._k is None:
            return
        wanted = {os.path.normcase(os.path.abspath(f)): f for f in folders if f and os.path.isdir(f)}
        added = []
        with self._lock:
            for key in [k for k in self._handles if k not in wanted]:
                h, _ = self._handles.pop(key)
                self._k.FindCloseChangeNotification(h)
            for key, f in wanted.items():
                if key in self._handles or len(self._handles) >= 60:   # (WaitForMultipleObjects takes 64 at most)
                    continue
                h = self._k.FindFirstChangeNotificationW(f, True, self.FLAGS)
                if not h or h == self._ct.c_void_p(-1).value:   # (INVALID_HANDLE_VALUE)
                    continue
                self._handles[key] = (h, f)
                added.append(f)
            if self._handles and (self._thread is None or not self._thread.is_alive()):
                self._stop.clear()
                self._thread = threading.Thread(target=self._run, daemon=True, name="downloads-watch")
                self._thread.start()
        if self._wake:
            self._k.SetEvent(self._wake)   # wait on the new list
        for f in added:   # anything read before the watch began may be out of date
            notify(DOWNLOADS, folder=f, why="watching")

    def watched(self, folder):
        """True while Windows is watching this folder for us."""
        if not folder:
            return False
        key = os.path.normcase(os.path.abspath(folder))
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                return False
            return any(key == k or key.startswith(k.rstrip(os.sep) + os.sep) for k in self._handles)   # (or inside one)

    def stop(self):
        self._stop.set()
        if self._wake:
            self._k.SetEvent(self._wake)
        t = self._thread
        if t is not None and t is not threading.current_thread():
            t.join(5)
        with self._lock:
            for h, _ in self._handles.values():
                self._k.FindCloseChangeNotification(h)
            self._handles = {}

    def _run(self):
        pending = {}   # folder -> time of its latest change
        while not self._stop.is_set():
            with self._lock:
                items = list(self._handles.values())
            arr = (self._ct.c_void_p * (len(items) + 1))(*([h for h, _ in items] + [self._wake]))
            wait = 250 if pending else 0xFFFFFFFF
            got = self._k.WaitForMultipleObjects(len(items) + 1, arr, False, wait)
            now = time.monotonic()
            if got < len(items):
                h, folder = items[got]
                pending[folder] = now
                if not self._k.FindNextChangeNotification(h):
                    with self._lock:   # (the folder went away: stop watching it; the readers read it again instead)
                        for key, (hh, _) in list(self._handles.items()):
                            if hh == h:
                                self._handles.pop(key)
                                self._k.FindCloseChangeNotification(h)
                    notify(DOWNLOADS, folder=folder, why="gone")
                    pending.pop(folder, None)
            elif got == 0xFFFFFFFF:   # WAIT_FAILED: give up watching; readers fall back to looking again after a while
                log.warning("Windows stopped watching the Downloads folders; they'll be checked now and then instead.")
                break
            for folder, t in list(pending.items()):
                if now - t >= QUIET:
                    pending.pop(folder)
                    notify(DOWNLOADS, folder=folder, why="changed")
            if not items and not pending:
                if self._stop.wait(1):
                    break


WATCH = DownloadsWatch()


def watched(folder):
    return WATCH.watched(folder)


def _reset_for_tests():
    """Forget every listener and stamp (tests only)."""
    with _lock:
        for k in KINDS:
            _stamps[k] = 0
            _last[k] = {}
            _listeners[k] = []
