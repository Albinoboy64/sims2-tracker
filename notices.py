"""One notice for each change the rest of the tracker cares about (end-of-work plan, phase 5.4).

Five things change under the tracker: the game folders it watches, a Downloads folder, a save, Studio's made items (one
added or undone) and a Live link session (a lot loaded or left). Each has one notice here. Whoever makes or notices the
change calls notify(kind, ...); every cache and view that depends on it listens, or compares stamp(kind) with the stamp
it last saw. The page asks /api/changes for the stamps, so it reloads only what changed.

Downloads folders are watched by Windows itself (ReadDirectoryChangesW on a thread of its own): a file added,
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
    a listener that only cares about one folder checks it; "at" is when it happened, now unless it's given. Returns the new stamp."""
    if kind not in KINDS:
        raise ValueError("unknown change: %r" % (kind,))
    with _lock:
        _stamps[kind] += 1
        stamp = _stamps[kind]
        info = dict({"at": time.time()}, **info, kind=kind, stamp=stamp)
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


# ---------------------------------------------------------------- Windows watching the Downloads folders

QUIET = 2.0   # seconds without a further change before the notice goes out (an unpacked archive is one notice)
BACKSTOP = 600   # seconds: even a watched folder is looked at again after this, as Windows reports a file rewritten in
                 # place only once its cache is written out, so a notice can come late


class _Watched:
    """One Downloads folder being watched, from the folder its game folder is in (613: Windows won't let a folder be renamed or
    moved while something inside it is watched, and the player couldn't move their saves with the tracker open)."""

    def __init__(self, folder):
        full = os.path.abspath(folder)
        above = os.path.dirname(os.path.dirname(full))
        if os.path.dirname(above) == above or len(os.path.dirname(full)) <= len(above):   # (a whole drive would be too much to listen to)
            above = full
        self.folder, self.base = folder, above
        self.inside = os.path.normcase(os.path.relpath(full, above)) + os.sep if above != full else ""
        self.handle = self.event = self.over = self.buf = None
        self.ready = threading.Event()   # its first read is on its way, so nothing after this is missed

    def ours(self, name, action):
        """Whether a change to `name` (under the folder watched) is one in Downloads, or of a folder it's in. Not a folder's own date: Windows tells of that
        only once something opens the folder, such as the check that has just read it (2260), and has told of what was put in it already."""
        if action == 3 and os.path.isdir(os.path.join(self.base, name)):
            return False
        if not self.inside or "~" in name:   # (Windows may give a short name, DOWNLO~1)
            return True
        n = os.path.normcase(name)
        return (n + os.sep).startswith(self.inside) or action != 3 and self.inside.startswith(n + os.sep)   # (3: only its date)


class DownloadsWatch:
    """Windows' own change watch on each Downloads folder and everything inside it. One thread waits on all of them;
    nothing reads the folders. A folder that can't be watched (missing, a network drive that refuses, or not
    Windows) is simply not in watched(), and its readers check it again after a while instead."""

    def __init__(self):
        self._lock = threading.Lock()
        self._handles = {}      # normcased folder -> _Watched
        self._drop = []         # no longer wanted: closed by the thread that waits on them
        self._thread = None
        self._stop = threading.Event()
        self._wake = None
        self._k = None
        if os.name == "nt":
            try:
                import ctypes
                from ctypes import wintypes

                class Overlapped(ctypes.Structure):
                    _fields_ = [("a", ctypes.c_void_p), ("b", ctypes.c_void_p), ("offset", ctypes.c_uint64), ("event", wintypes.HANDLE)]
                k = ctypes.WinDLL("kernel32", use_last_error=True)
                k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
                k.CreateFileW.restype = wintypes.HANDLE
                k.ReadDirectoryChangesW.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
                k.ReadDirectoryChangesW.restype = wintypes.BOOL
                k.GetOverlappedResult.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), wintypes.BOOL]
                k.GetOverlappedResult.restype = wintypes.BOOL
                k.CancelIoEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
                k.WaitForMultipleObjects.argtypes = [wintypes.DWORD, ctypes.c_void_p, wintypes.BOOL, wintypes.DWORD]
                k.WaitForMultipleObjects.restype = wintypes.DWORD
                k.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
                k.CreateEventW.restype = wintypes.HANDLE
                k.SetEvent.argtypes = k.ResetEvent.argtypes = k.CloseHandle.argtypes = [wintypes.HANDLE]
                self._k, self._ct, self._over, self._dword = k, ctypes, Overlapped, wintypes.DWORD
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
                self._drop.append(self._handles.pop(key))
            for key, f in wanted.items():
                if key in self._handles or len(self._handles) >= 60:   # (WaitForMultipleObjects takes 64 at most)
                    continue
                w = _Watched(f)
                # list the folder; reading, writing and deleting shared; it's a folder, and asked without waiting
                w.handle = self._k.CreateFileW(w.base, 0x1, 0x1 | 0x2 | 0x4, None, 3, 0x02000000 | 0x40000000, None)
                if not w.handle or w.handle == self._ct.c_void_p(-1).value:   # (INVALID_HANDLE_VALUE)
                    continue
                w.event = self._k.CreateEventW(None, True, False, None)
                w.over, w.buf = self._over(event=w.event), self._ct.create_string_buffer(65536)
                self._handles[key] = w
                added.append(w)
            if self._handles and (self._thread is None or not self._thread.is_alive()):
                self._stop.clear()
                self._thread = threading.Thread(target=self._run, daemon=True, name="downloads-watch")
                self._thread.start()
        if self._wake:
            self._k.SetEvent(self._wake)   # wait on the new list
        for w in added:   # anything read before the watch began may be out of date
            if threading.current_thread() is not self._thread:
                w.ready.wait(5)
            notify(DOWNLOADS, folder=w.folder, why="watching")

    def watched(self, folder):
        """True while Windows is watching this folder for us."""
        if not folder:
            return False
        key = os.path.normcase(os.path.abspath(folder))
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                return False
            return any(w.ready.is_set() and (key == k or key.startswith(k.rstrip(os.sep) + os.sep)) for k, w in self._handles.items())   # (or inside one)

    def stop(self):
        self._stop.set()
        if self._wake:
            self._k.SetEvent(self._wake)
        t = self._thread
        if t is not None and t is not threading.current_thread():
            t.join(5)
            if t.is_alive():   # (held up: its handles are still in use, so they're left for Windows to close with the tracker)
                return
        with self._lock:
            for w in [*self._handles.values(), *self._drop]:
                self._close(w)
            self._handles, self._drop = {}, []

    def _ask(self, w):
        """Asks Windows for the next changes. In the waiting thread only: Windows forgets it when the thread that asked ends."""
        self._k.ResetEvent(w.event)
        ok = self._k.ReadDirectoryChangesW(w.handle, w.buf, len(w.buf), True, self.FLAGS, None, self._ct.byref(w.over), None)
        w.ready.set()
        return bool(ok)

    def _close(self, w):
        if w.handle is None:
            return
        if w.ready.is_set():
            self._k.CancelIoEx(w.handle, None)
            self._k.GetOverlappedResult(w.handle, self._ct.byref(w.over), self._ct.byref(self._dword()), True)   # (Windows is done with the buffer)
        self._k.CloseHandle(w.handle)
        self._k.CloseHandle(w.event)
        w.handle = None

    def _changed(self, w):
        """(whether Downloads changed, whether it can still be watched), once Windows has said something."""
        n = self._dword()
        if not self._k.GetOverlappedResult(w.handle, self._ct.byref(w.over), self._ct.byref(n), False):
            return True, False
        raw, at, ours = w.buf.raw[:n.value], 0, not n.value   # (nothing said: more changes than it could list)
        while raw and not ours:
            step, action, size = (int.from_bytes(raw[at + k:at + k + 4], "little") for k in (0, 4, 8))
            ours = w.ours(raw[at + 12:at + 12 + size].decode("utf-16-le", "replace"), action)
            if not step:
                break
            at += step
        return ours, self._ask(w)

    def _run(self):
        pending = {}   # folder -> time of its latest change
        while not self._stop.is_set():
            with self._lock:
                items, drop, self._drop = list(self._handles.values()), self._drop, []
            for w in drop:
                self._close(w)
            gone = [w for w in items if not w.ready.is_set() and not self._ask(w)]
            items = [w for w in items if w not in gone]
            arr = (self._ct.c_void_p * (len(items) + 1))(*([w.event for w in items] + [self._wake]))
            wait = 0 if gone else 250 if pending else 0xFFFFFFFF
            got = self._k.WaitForMultipleObjects(len(items) + 1, arr, False, wait)
            now = time.monotonic()
            if got < len(items):
                w = items[got]
                ours, on = self._changed(w)
                if ours:
                    pending[w.folder] = now
                if not on:
                    gone.append(w)
            elif got == 0xFFFFFFFF:   # WAIT_FAILED: give up watching; readers fall back to looking again after a while
                log.warning("Windows stopped watching the Downloads folders; they'll be checked now and then instead.")
                break
            for w in gone:   # (the folder went away: stop watching it; the readers read it again instead)
                with self._lock:
                    for key in [k for k, x in self._handles.items() if x is w]:
                        self._handles.pop(key)
                    if w in self._drop:
                        self._drop.remove(w)
                self._close(w)
                notify(DOWNLOADS, folder=w.folder, why="gone")
                pending.pop(w.folder, None)
            for folder, t in list(pending.items()):
                if now - t >= QUIET:
                    pending.pop(folder)
                    notify(DOWNLOADS, folder=folder, why="changed", at=time.time() - (now - t))   # (2234: when it changed, not when this was told)
            if not items and not pending:
                if self._stop.wait(1):
                    break


WATCH = DownloadsWatch()


def watched(folder):
    return WATCH.watched(folder)
