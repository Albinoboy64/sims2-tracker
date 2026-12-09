"""Gives the game the mouse and keyboard back after a click in the tracker (Settings, Comfort: off unless chosen).

Windows lets one window have focus at a time, and a browser window always takes it when clicked: Chromium activates
its own windows, so a "don't take focus" window style doesn't help (tried on 4 Dec 2026). The Legacy Collection keeps
running and stays on screen while the tracker has focus (checked in game the same day: the clock went on at the same
speed, with "Sim While Minimised" off), so this only saves a click back into the game before it reacts again.

It only acts when the tracker window is in front (the click was in it) and doesn't overlap the game, as on a second
screen or with a windowed game beside it: otherwise the game would cover the tracker the moment it was clicked. It
never restores a minimised game. It only moves focus between windows: nothing is sent to the game.
"""
import os
import re
import time

TITLE = "Sims 2 Tracker"   # the page's <title> ends with it: "Strangetown · Sims 2 Tracker"
EDGE = 8                    # px: window shadows count in a window's rectangle, so two touching windows "overlap" by this


def _rects_apart(a, b):
    """True when two (left, top, right, bottom) rectangles, less their shadows, don't overlap."""
    a = (a[0] + EDGE, a[1] + EDGE, a[2] - EDGE, a[3] - EDGE)
    b = (b[0] + EDGE, b[1] + EDGE, b[2] - EDGE, b[3] - EDGE)
    return a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]


def give_back(is_game_exe):
    """Moves focus from the tracker's window to the game's. Returns (done, why): why is "", "not windows",
    "no game" (no game window found), "not front" (the tracker's window isn't in front: focus is already
    elsewhere), "minimised", "overlap" or "refused" (Windows said no)."""
    if os.name != "nt":
        return False, "not windows"
    import ctypes
    from ctypes import wintypes as W
    u, k32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    u.GetForegroundWindow.restype = W.HWND
    u.GetWindowThreadProcessId.argtypes = (W.HWND, ctypes.POINTER(W.DWORD))
    u.GetWindowTextW.argtypes = (W.HWND, W.LPWSTR, ctypes.c_int)
    u.GetWindowRect.argtypes = (W.HWND, ctypes.POINTER(W.RECT))
    u.IsWindowVisible.argtypes = u.IsIconic.argtypes = u.SetForegroundWindow.argtypes = (W.HWND,)
    u.keybd_event.argtypes = (ctypes.c_ubyte, ctypes.c_ubyte, W.DWORD, ctypes.c_size_t)
    u.GetWindow.argtypes, u.GetWindow.restype = (W.HWND, ctypes.c_uint), W.HWND
    k32.OpenProcess.restype = W.HANDLE
    k32.OpenProcess.argtypes = (W.DWORD, W.BOOL, W.DWORD)
    k32.CloseHandle.argtypes = (W.HANDLE,)
    k32.QueryFullProcessImageNameW.argtypes = (W.HANDLE, W.DWORD, W.LPWSTR, ctypes.POINTER(W.DWORD))

    def title(h):
        b = ctypes.create_unicode_buffer(256)
        u.GetWindowTextW(h, b, 256)
        return b.value

    def rect(h):
        r = W.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        return r.left, r.top, r.right, r.bottom

    def exe_of(h):
        pid = W.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        p = k32.OpenProcess(0x1000, False, pid.value)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not p:
            return ""
        try:
            b, n = ctypes.create_unicode_buffer(1024), W.DWORD(1024)
            return b.value if k32.QueryFullProcessImageNameW(p, 0, b, ctypes.byref(n)) else ""
        finally:
            k32.CloseHandle(p)

    front = u.GetForegroundWindow()
    if not front or not re.search(re.escape(TITLE) + r"$", title(front)):
        return False, "not front"
    game, found = None, []

    @ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def each(h, _):
        # top-level, visible, titled and not owned by another window (the game's main window, not a tooltip)
        if u.IsWindowVisible(h) and not u.GetWindow(h, 4) and title(h):
            found.append(h)
        return True
    u.EnumWindows(each, 0)
    for h in found:
        if is_game_exe(exe_of(h)):
            game = h
            break
    if not game:
        return False, "no game"
    if u.IsIconic(game):
        return False, "minimised"
    if not _rects_apart(rect(front), rect(game)):
        return False, "overlap"
    # Windows only lets the program in front, or the one that sent the last input, move focus. So: share the front
    # window's input queue for a moment, and if that isn't enough, send one press of F24 first (a key no keyboard
    # has, so the tracker's window ignores it) to be the one that sent the last input. Tried on 4 Dec 2026.
    me, them = k32.GetCurrentThreadId(), u.GetWindowThreadProcessId(front, None)
    joined = bool(u.AttachThreadInput(me, them, True))
    try:
        for tap in (False, True):
            if tap:
                u.keybd_event(0x87, 0, 0, 0)   # VK_F24 down, then up
                u.keybd_event(0x87, 0, 2, 0)
            u.SetForegroundWindow(game)
            for _ in range(10):   # the switch can land a moment later
                if u.GetForegroundWindow() == game:
                    return True, ""
                time.sleep(0.03)
    finally:
        if joined:
            u.AttachThreadInput(me, them, False)
    return False, "refused"


def game_in_front(is_game_exe):
    """Is the game's window the one in front? (Studio 0.74: its 3D drawing rests then, so the game keeps the graphics
    card.) Only looks: nothing is moved or sent. False off Windows or if Windows won't say."""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes as W
    try:
        u, k32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
        u.GetForegroundWindow.restype = W.HWND
        u.GetWindowThreadProcessId.argtypes = (W.HWND, ctypes.POINTER(W.DWORD))
        k32.OpenProcess.restype = W.HANDLE
        k32.OpenProcess.argtypes = (W.DWORD, W.BOOL, W.DWORD)
        k32.CloseHandle.argtypes = (W.HANDLE,)
        k32.QueryFullProcessImageNameW.argtypes = (W.HANDLE, W.DWORD, W.LPWSTR, ctypes.POINTER(W.DWORD))
        front = u.GetForegroundWindow()
        if not front:
            return False
        pid = W.DWORD()
        u.GetWindowThreadProcessId(front, ctypes.byref(pid))
        p = k32.OpenProcess(0x1000, False, pid.value)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not p:
            return False
        try:
            b, n = ctypes.create_unicode_buffer(1024), W.DWORD(1024)
            return bool(k32.QueryFullProcessImageNameW(p, 0, b, ctypes.byref(n))) and bool(is_game_exe(b.value))
        finally:
            k32.CloseHandle(p)
    except (OSError, AttributeError):
        return False
