"""The heavy run lock shared by every project on this PC (owner, 15 Dec 2026; design in
Desktop\\Claude\\Heavy run lock.md). Full builds, full test runs and releases take the Windows named mutex
Local\\Claude-HeavyRun, so two projects' heavy runs never overlap and slow each other into failing. Windows lets go
of the mutex when the holding process ends, so it can't be left stuck."""
import contextlib
import json
import os
import sys
import time

NAME = "Local\\Claude-HeavyRun"
HELD = "CLAUDE_HEAVY_RUN_HELD"
STATUS = os.path.join(os.path.expanduser("~"), "Desktop", "Claude", "heavy-run.json")
WAIT_OBJECT_0, WAIT_ABANDONED, WAIT_TIMEOUT = 0, 0x80, 0x102


def _alive(pid):
    if os.name != "nt":
        return False
    import ctypes
    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
        return code.value == 259   # STILL_ACTIVE
    finally:
        ctypes.windll.kernel32.CloseHandle(h)


def holder(path=STATUS):
    """Who holds the lock, from the status file, or None (missing, unreadable or stale)."""
    try:
        with open(path, encoding="utf-8") as f:
            info = json.load(f)
        return info if _alive(info.get("pid", 0)) else None
    except (OSError, ValueError, AttributeError, TypeError):
        return None


@contextlib.contextmanager
def heavy_run(what, kind="BUILD", status=STATUS, out=print):
    """Hold the lock for the whole `with` block, waiting in 5-second steps while another run holds it. A run started
    by a holder (CLAUDE_HEAVY_RUN_HELD=1) doesn't take it again; off Windows there is nothing to take."""
    if os.environ.get(HELD) == "1" or os.name != "nt":
        yield
        return
    import ctypes
    k = ctypes.windll.kernel32
    k.CreateMutexW.restype = ctypes.c_void_p
    k.WaitForSingleObject.argtypes = (ctypes.c_void_p, ctypes.c_ulong)
    k.ReleaseMutex.argtypes = k.CloseHandle.argtypes = (ctypes.c_void_p,)
    handle = k.CreateMutexW(None, False, NAME)
    if not handle:
        raise OSError("couldn't open the heavy run lock")
    told, began = False, time.monotonic()
    try:
        while True:
            r = k.WaitForSingleObject(handle, 5000)
            if r in (WAIT_OBJECT_0, WAIT_ABANDONED):   # abandoned: the last holder ended without letting go
                break
            if r != WAIT_TIMEOUT:
                raise OSError("couldn't wait for the heavy run lock")
            if not told:
                h = holder(status)
                who = f"{h.get('project')}: {h.get('what')} (since {h.get('started')})" if h else "another run"
                out(f"Waiting for the PC: {who} holds the heavy run lock.")
                told = True
        if told:
            out(f"Got the heavy run lock after {time.monotonic() - began:.0f} s.")
        try:
            with open(status, "w", encoding="utf-8") as f:
                json.dump({"project": "Sims 2 Tracker", "what": what, "kind": kind, "pid": os.getpid(),
                           "started": time.strftime("%Y-%m-%dT%H:%M:%S")}, f)
        except OSError:
            pass   # the file only shows who is waiting for whom; the mutex is the lock
        os.environ[HELD] = "1"   # our children (and nested calls) mustn't wait on their own parent
        try:
            yield
        finally:
            os.environ.pop(HELD, None)
            try:
                if (holder(status) or {}).get("pid") == os.getpid():
                    os.remove(status)
            except OSError:
                pass
            k.ReleaseMutex(handle)
    finally:
        k.CloseHandle(handle)


if __name__ == "__main__":
    print(holder() or "free")
    sys.exit(0)
