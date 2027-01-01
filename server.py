"""Sims 2 Tracker - local web app.

Usage:  server.py [extra Sims 2 folder ...] [--port 8722] [--data DIR] [--no-browser] [--exit-when-idle SECONDS]

Finds every Sims 2 location on this PC by itself, watches their neighbourhoods,
and keeps everything in tracker.db (in the data folder): the latest state of
every Sim, what you type in, your notes, and a history of what changed.
The tracker only READS game files, with one exception you control: the Versions & Backups
screen (hoodversions.py) swaps neighbourhood folders in and out of the game when you ask it to.
"""
import argparse
import base64
import concurrent.futures
import secrets
import gzip
import hashlib
import json
import logging
import logging.handlers
import os
import re
import shutil
import socket
import struct
import sys
import tempfile
import threading
import time
import webbrowser
import zipfile
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

import discovery
import cc
import ccdeps
import ccscan
import ccsources
import dataopen
import modarchive
import oldcopies
import qr
import rotimport
import loadorder
import modchanges
import movedsaves
import notices
import pagefiles
import phone
import face3d
import firststart
from winwords import why as said_why, win_reason
try:   # Sims 2 Tracker Studio, stage 1: only in Studio work copies and test builds, never in the released zip
    from studio import studio_server as _studio_mod
except Exception:  # noqa: BLE001 - a broken Studio work copy mustn't stop the tracker starting without it
    _studio_mod = None
import challenges
from challenges import legacy_roles
import bridge
import gamefocus
import gamemods
import live
import modinstall
import health
import healthline
import knownmods
import objecterrors
import hoodmap
import hoodversions
import safefile
import savebackup
import storybook_pdf
import sims2data
import madefiles
import stability
import gamechanges
import dbpf
import gamegate
import halves
import playcheck
import report
import texshrink
import uiprefs
import helpdetails
import updater
import upkeep
from db import AGE_ORDER, RULES, RUNNING_ALREADY, Store
from xlsx import write_workbook, write_xlsx

VERSION = "9.13"
INSTANCE = secrets.token_hex(8)   # this run's token: /api/quit needs it (an old launcher can't stop a newer tracker)
IN_GAME_FOLDER = None   # (1330) the game folder this tracker was set up in, for the page's notice
LAUNCHER = 0   # the launcher's version (--launcher): 2 and up start the new version by themselves after an update
HOME = None   # this tracker's data folder as a short ID (home_id), sent by /api/ping: set in main()


def home_id(data_dir):
    """A short ID for a tracker's data folder. /api/ping sends it so the launcher (and a tracker started by hand)
    only ever opens the tracker of its own folder, never another copy that happens to have the port, such as a
    test copy. The launcher in tools/build_portable.py works out the same value: keep the two in step."""
    p = os.path.normcase(os.path.abspath(data_dir)).rstrip("\\/")
    return hashlib.sha256(p.encode("utf-8")).hexdigest()[:16]
HERE = os.path.dirname(os.path.abspath(__file__))
MANUAL_FIELDS = ("heir", "looks")   # everything else comes from the save or is worked out
LOOKS = ("pretty", "ugly", "pretty-like", "ugly-like")   # "-like": rated along with a Sim with a similar face
PIC_RE = re.compile(r"snapshot_[0-9a-f]{8}_[0-9a-f]{8}\.jpg")
POLL_SECONDS = 2.0
SETTLE_SECONDS = 3.0          # wait until the game has finished writing a save (a big hood's save takes 2-3 s: R7)
GAME_WIDE = 5.0               # s: main packages of several hoods written this close together = game start, not a play save
BELOW_NORMAL, NORMAL_PRIORITY = 0x00004000, 0x00000020   # Windows priority classes (resting while the game runs)
SLOW_READ = 5.0               # seconds: a save taking longer than this to read says so in tracker.log
CC_WAIT = 600   # s a second request waits for a running custom content check before giving up (audit S2)
DEEP_SCAN_EVERY = 7 * 86400   # search the whole PC again weekly
SUBJECT_RE = re.compile(r"(family:\d+|[0-9a-f]{8})")
HOOD_KEY_RE = re.compile(r"\d+~(?![. ])[^/\\:*?\"<>|]{1,80}(?<![. ])")
VERSION_ID_RE = re.compile(r"\d{8}-\d{6}-[0-9a-f]{4}")
log = logging.getLogger("tracker")
_CC_KEPT = {}   # kept Downloads check -> ((mtime_ns, size), the small parts of it) (Handler._cc_kept)
HEADLESS = sys.stdout is None  # started with pythonw (the portable app): no console window
PORTABLE = os.path.isdir(os.path.join(os.path.dirname(HERE), "runtime"))
UPDATER = updater.Updater(VERSION, HERE, PORTABLE)
UPDATE_EVERY = 86400          # look for a new version once a day (if the player allows it)
UPDATE_START = 3              # (7.69) and a few seconds after every start, once the page is up
UPDATE_RETRY = 600            # (7.69) a check that couldn't reach GitHub (not online yet) is tried again in 10 minutes


def default_data_dir():
    """Portable layout keeps data next to the app: <app>/data. Otherwise next to this file."""
    parent = os.path.dirname(HERE)
    if os.path.isdir(os.path.join(parent, "runtime")):
        return os.path.join(parent, "data")
    return HERE


def setup_logging(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    # Errors in background threads would otherwise vanish (the app has no console): log them.
    threading.excepthook = lambda a: log.error("Error in %s", a.thread.name if a.thread else "a thread",
                                               exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
    handler = logging.handlers.RotatingFileHandler(os.path.join(data_dir, "tracker.log"), maxBytes=1_000_000,
                                                   backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.setLevel(logging.INFO)
    log.addHandler(handler)
    if sys.stdout is not None:
        console = logging.StreamHandler(sys.stdout)
        console.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(console)
    else:  # pythonw: no console. Make stray prints/tracebacks harmless.
        sys.stdout = sys.stderr = open(os.devnull, "w")


GAME_EXE_RE = re.compile(r"sims2\w*\.exe", re.I)   # Sims2.exe, Sims2EP9.exe, Sims2RPC.exe, ...
# Helper programs that aren't the game: Body Shop, crash reporters, set-up, the Ultimate Collection's updater
# (TS2UPD.exe) and EA's activation tools.
NOT_THE_GAME_RE = re.compile(r"bodyshop|crash|report|setup|unins|config|ts2upd|updat|activation|eadm|launcher|cleanup", re.I)


def is_game_exe(path):
    """Is this running program The Sims 2 itself? Any Sims2*.exe (every edition so far), or any other
    program in a Sims 2 install's TSBin folder (in case an edition, such as the Legacy Collection on
    Steam, names it differently), except Body Shop and helper tools."""
    name = os.path.basename(path)
    if NOT_THE_GAME_RE.search(name):
        return False
    if GAME_EXE_RE.fullmatch(name):
        return True
    parts = [p.lower() for p in re.split(r"[\\/]", path)]
    return (len(parts) > 1 and parts[-2] == "tsbin" and name.lower().endswith(".exe")
            and any(p.startswith(("the sims 2", "the sims\u2122 2")) for p in parts))


def game_start_time():
    """When the running Sims 2 game was started (epoch seconds), or None if it isn't running.
    Only lists running programs (read-only); used to time play sessions."""
    got = running_game()
    return got[0] if got else None


def game_open_now():
    """Is The Sims 2 running right now? A fresh look at the running programs (through running_game, which the tests
    replace), for the checks just before a change; App.game_open is the watcher's flag, or the flag or this."""
    return game_start_time() is not None


def running_game():
    """(start time, program path) of the running Sims 2 (the first started, if two are), or None."""
    got = running_game_process()
    return got[:2] if got else None


def memory_peak_key(install):
    """(Phase 3.2) The settings key of a game folder's last session memory peak."""
    return "memory_peak:" + os.path.normcase(os.path.realpath(install))


def memory_peak(store, install, running=None):
    """(Phase 3.2) The last play session's highest memory for a game folder: {"mb", "limit_mb", "near" (within 10% of
    the limit, the stability check's NEAR_LIMIT), "start", "seen"} or None when no session has been recorded.
    running: the start time of a session under way, whose own figure is then passed over for the one before it (Sitting
    A, 16 Dec: the check before play said "the last time you played" of the game just starting)."""
    rec = store.setting(memory_peak_key(install)) if install else None
    if running is not None and isinstance(rec, dict) and isinstance(rec.get("start"), (int, float)) and abs(rec["start"] - running) < 5:
        rec = rec.get("last")
    if not isinstance(rec, dict) or not rec.get("mb") or not rec.get("limit_mb"):
        return None
    near = rec["mb"] >= rec["limit_mb"] * stability.NEAR_LIMIT
    return {"mb": rec["mb"], "limit_mb": rec["limit_mb"], "near": near, "start": rec.get("start"), "seen": rec.get("seen"),
            "warn": memory_warning(rec["mb"], rec["limit_mb"]) if near else None,
            "line": gamegate.gauge(rec, 0)["line"]}   # (phase 4c) the measured reading, in the gauge's words


def _gb(mb):
    return f"{mb / 1024:.1f}".removesuffix(".0")


def memory_warning(mb, limit_mb):
    """(Phase 3.2) The words every warning uses (Make for the game, mod installs, TS2 Extender): the advice is from
    research E10, where textures are the biggest use of memory and Material Detail at Medium halves each side, and
    (phase 4c) r9: only textures with power-of-two sides and smaller sizes shrink; others keep full size."""
    return (f"Last time you played, the game reached {_gb(mb)} of its {_gb(limit_mb)} GB. More custom content can make "
            "it crash. What usually helps: set Material Detail to Medium in the game's Options (some custom textures "
            "keep full size), or take out large custom textures.")


_last_game = [None]   # what running_game_process last saw


def running_game_process():
    """(start time, program path, process id) of the running Sims 2 (the first started, if two are), or None. What it
    last saw when Windows can't list the programs: "not running" would let a change through while the game is open."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes
    k32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    k32.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
    k32.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
    pids = (wintypes.DWORD * 8192)()
    got = wintypes.DWORD()
    if not psapi.EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(got)):
        return _last_game[0]
    best = None
    for pid in pids[:got.value // ctypes.sizeof(wintypes.DWORD)]:
        h = k32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            continue
        try:
            buf, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
            if not k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                continue
            if not is_game_exe(buf.value):
                continue
            t = [wintypes.FILETIME() for _ in range(4)]
            if k32.GetProcessTimes(h, *(ctypes.byref(x) for x in t)):
                start = ((t[0].dwHighDateTime << 32) | t[0].dwLowDateTime) / 1e7 - 11644473600
                if best is None or start < best[0]:
                    best = (start, buf.value, int(pid))
        finally:
            k32.CloseHandle(h)
    _last_game[0] = best
    return best


def install_of_location(location):
    """The install that plays a save folder's games, or None (no install, or it can't be told): discovery.install_for
    on the installs looked up every few minutes."""
    try:
        return discovery.install_for(location, cached=True)
    except Exception:  # noqa: BLE001
        return None


def choose_copy(store):
    """discovery.choose_copy for this tracker: of two copies of one edition (the Legacy Collection from the EA
    app and from Steam), the one that ran last, else the one the owner said they play ("Which copy do you play?")."""
    def pick(hit):
        for ran in store.last_runs():
            got = next((h for h in hit if discovery.same_path(h, ran)), None)
            if got:
                return got
        said = store.setting("game_copy")
        return next((h for h in hit if discovery.same_path(h, said)), None)
    return pick


def choose_for(store):
    """discovery.choose_for for this tracker: the game the owner said plays a save folder (setting game_for:<path>)."""
    def pick(location, installs):
        said = store.setting(game_for_key(location))
        return next((i for i in installs if discovery.same_path(i, said)), None) if said else None
    return pick


def game_for_key(location):
    return "game_for:" + os.path.normcase(os.path.abspath(location))


def picture_type(img):
    """A picture's type from its first bytes (Mod The Sims has PNG and GIF pictures as well as JPEG: audit SV10)."""
    if img[1:4] == b"PNG":
        return "image/png"
    if img[:4] == b"GIF8":
        return "image/gif"
    if img[:4] == b"RIFF" and img[8:12] == b"WEBP":
        return "image/webp"
    return "image/jpeg"


def forget_game_caches(app=None):
    """After a game folder is added or removed: everything that remembers the list of games looks again."""
    discovery._installs_cache = (None, 0.0, [])
    discovery._found_cache = (None, 0.0, [])
    discovery._added_roots.clear()
    health._templates.clear()
    health._baseline_cache.clear()   # audit GH3
    gamemods._cache.clear()
    if app is not None:
        app.packs_cache = (0.0, None)


def copy_of(folder, path):
    """The name a neighbourhood folder's own files carry when it isn't the folder's (GH8): "N001" for a folder
    "N001 - Copy" made in Windows. Players' guides agree the game only uses a copied neighbourhood once the folder
    and every file in it are renamed to one new name, so such a folder is most likely a backup the game doesn't
    load (or loads empty). Labelled only; it's still read like any other."""
    if not path:
        return None
    pre = sims2data.file_prefix(path)
    return pre if pre and pre.upper() != str(folder).upper() else None


def games_list(store):
    """Every copy of the game, for Health Check: found by itself or added by the owner (kept even when missing)."""
    added = list(store.setting("game_folders", []) or [])
    out = []
    installs = discovery.cached_installs()
    locations = [i["path"] for i in store.instances() if i.get("available", True)]
    try:
        reg_lists = discovery._registry_pack_lists()
    except Exception:  # noqa: BLE001
        reg_lists = []
    for root in installs:
        is_added = gamemods.added(root)
        g = discovery.game_from_root(root)
        edition = discovery.edition_of(root)
        item = {"root": root, "name": gamemods.edition_name(root), "edition": edition,
                "packs": sorted(g.folders), "folders": sorted(set(g.folders.values())), "found": "learnt" if is_added and firststart.learnt(store, root) else "added" if is_added else "auto",
                "exists": True, "exe": discovery.game_exe(root), "last_seen": store.game_last_seen(root),
                # a save folder this copy plays (none until the game has been started once; audit GH9)
                "saves": any(root in discovery.same_edition(loc, installs) for loc in locations)}
        if edition == "legacy":   # EA's Legacy Collection has no IKEA Home Stuff (audit GH6)
            item["ikea"] = discovery.has_ikea(root)
        if item["found"] == "learnt":
            item["name"] = item["name"].replace("added by you", "found while you played it")
        listed = discovery.registry_packs(root, edition, not is_added, reg_lists)
        if listed is not None:   # the installer's own list of packs against the folders (audit GH10)
            here = set(g.folders) - {"BASE", "STORE"}
            if discovery.has_ikea(root):
                here.add("SP8")
            item["registry"] = {"not_listed": [discovery.PACK_NAMES.get(p, p) for p in sorted(here - listed)],
                                "missing": [discovery.PACK_NAMES.get(p, p) for p in sorted(listed - here)]}
        out.append(item)
    for p in added:
        if not any(gamemods.added(o["root"]) and discovery.same_path(discovery.added_root(p) or p, o["root"]) for o in out):
            out.append({"root": p, "name": "The Sims 2 · added by you", "edition": None, "packs": [], "folders": [],
                        "found": "added", "exists": False, "exe": None, "last_seen": None, "picked": p})
    return out


def game_open_error(what="the game reads these files while it runs"):
    """The message when something has to wait for the game to close, naming the edition that's open."""
    name = "The Sims 2"
    try:
        got = running_game()
        inst = discovery.install_of(got[1], discovery.cached_installs()) if got else None
        if inst:
            name = f"The Sims 2 ({gamemods.edition_name(inst)})"
    except Exception:  # noqa: BLE001
        pass
    return f"Close {name} first: {what}."


def main_package_time(hood_dir):
    """When the neighbourhood's main package was last written, or None (missing for a moment while the game swaps it)."""
    try:
        names = os.listdir(hood_dir)
    except OSError:
        return None
    for name in names:
        if name.lower().endswith("_neighborhood.package"):
            try:
                return os.path.getmtime(os.path.join(hood_dir, name))
            except OSError:
                return None
    return None


def manager_time(hood_dir):
    """When the game last wrote NeighborhoodManager.package beside the neighbourhood folders, or None."""
    try:
        return os.path.getmtime(os.path.join(os.path.dirname(os.path.normpath(hood_dir)), "NeighborhoodManager.package"))
    except OSError:
        return None


def played_saves(mains, seen, managers=None):
    """The hood keys whose read counts as a save made in play: the main package changed since the last read, and
    it isn't one of several hoods rewritten together (starting the game rewrites every hood: R7). `mains` maps key to
    main_package_time now, `seen` key to the time at the last read, `managers` key to manager_time.
    (17 Dec sitting, R7 watch) Quitting the game and leaving a lot for the neighbourhood view both rewrite the main
    package together with NeighborhoodManager.package, and a save made on a lot never writes it: a main package written
    within GAME_WIDE of it isn't a play save (with one neighbourhood, the rule above can't see a quit)."""
    managers = managers or {}
    changed = {k: t for k, t in mains.items() if t is not None and seen.get(k) is not None and t != seen[k]
               and not (managers.get(k) is not None and abs(managers[k] - t) < GAME_WIDE)}
    if len(changed) > 1 and max(changed.values()) - min(changed.values()) < GAME_WIDE:
        return set()
    return set(changed)


def hood_stamp(hood_dir):
    """Changes whenever the game writes the neighbourhood or its characters. (Audit of 8.47, item 25) A file dated ahead
    of the PC's clock (saved on another PC, or the clock was put back) is left out while any other isn't: with it, the
    newest time stayed the same however often the game saved, and the tracker stopped updating without a word."""
    times = []
    for name in os.listdir(hood_dir):
        # the main file, and the files of attached areas (University, Downtown, ...): the game rewrites
        # the main one whenever it saves anywhere in the neighborhood, but watching both costs nothing
        if name.endswith(".package"):
            times.append(os.path.getmtime(os.path.join(hood_dir, name)))
    for sub in ("Characters", "Storytelling"):
        folder = os.path.join(hood_dir, sub)
        if os.path.isdir(folder):
            times.append(os.path.getmtime(folder))
    ahead = time.time() + 60
    return max([t for t in times if t <= ahead] or times or [0.0])


# (7.67) Windows marks a cloud placeholder (OneDrive's "online only", or another sync app's) with these: OFFLINE,
# RECALL_ON_OPEN, RECALL_ON_DATA_ACCESS. Its folder and dates look normal, but opening it needs the sync app to fetch
# it, and when that app no longer looks after the folder (an old OneDrive on another drive) Windows answers
# "[Errno 22] Invalid argument" straight away.
ONLINE_ONLY_ATTRS = 0x1000 | 0x40000 | 0x400000


def online_only(hood_dir):
    """True when a neighbourhood's main file is stored online only, so it can't be read until it's on this PC."""
    try:
        for name in os.listdir(hood_dir):
            if name.lower().endswith("_neighborhood.package"):
                return bool(getattr(os.stat(os.path.join(hood_dir, name)), "st_file_attributes", 0) & ONLINE_ONLY_ATTRS)
    except OSError:
        pass
    return False


class Watcher(threading.Thread):
    """Finds Sims 2 locations and stores every new save in the database."""

    def __init__(self, store, data_dir, extra_paths=()):
        super().__init__(daemon=True, name="watcher")
        self.store, self.data_dir, self.extra_paths = store, data_dir, list(extra_paths)
        self.errors = {}          # hood key -> message
        self.unreadable = {}      # (2364) hood key -> folder name, for one that couldn't be read even once: the page has nothing of it to show
        self.online_only = {}     # hood key -> folder name, for saves stored online only (OneDrive) that can't be read (7.67)
        self.status = {}          # hood key -> "live" | "missing"
        self.scan_lock = threading.Lock()
        self.progress = {"busy": True, "message": "Starting…"}
        self.deep = {"running": False, "last": store.setting("deep_scan_last", 0), "found": 0}
        self._deep_lock = threading.Lock()
        self.idle_limit = None
        self._ahead = {}   # hood -> the save time ahead of the clock that was noted
        self.last_contact = time.time()
        self.stop_event = threading.Event()
        self._last_backup_check = 0
        self._last_game_check = 0
        self._last_save_backup = 0
        self._last_restore_check = 0
        self.checking_backup = None   # (Phase 7) hood key whose backup is being opened to prove it restores
        self.game_running = False
        self.backing_up = None     # hood key being backed up right now
        self.copying_data = False  # the hourly/daily copy of tracker.db is being made
        self.compacting = False    # the weekly compaction is running (audit SV4)
        self.unread = {}           # hood key -> records and parts the last read couldn't read (sims2data "unread")
        self.backup_result = {}    # hood key -> {"ok", "message", "at"} of the last backup
        self.backup_progress = {}  # hood key -> how far the backup being made has got, 0-100 (Part 8, P12)
        self._backup_lock = threading.Lock()
        self._auto_lock = threading.Lock()
        self.compare_lock = threading.Lock()   # one backup check at a time (they share a folder)
        self.moved = movedsaves.MovedSaves(self)   # (101) game folders that have moved
        self.first_backups = {}    # (114) neighbourhoods getting their first backup: key -> {size, done} (firststart.py)
        self._auto_failed = {}     # hood key -> (save stamp, when) of the last failed automatic backup
        self.started = time.time()
        self._update_checked_this_run = False   # one update check at every start, so the page can tell the player
        self._update_retry_at = None              # (7.69) when to try again after a check that couldn't reach GitHub
        self._update_lock = threading.Lock()      # (7.69) the launch timer and the regular jobs both ask
        self.resting = False       # at below-normal processor priority because the game is running
        self._deferred = {}        # hood key -> (path, name, stamp): pictures and health check after the game closes
        self._read_failed = {}     # hood key -> (save stamp, when) of a save that couldn't be read
        self._main_seen = {}       # hood key -> main package time at the last read (played_saves)
        self.read_fails = {}       # hood key -> how many saves in a row couldn't be read (2 or more: possible damage)
        self._last_quick_check = 0

    def _bridge_notes(self):
        """Notes typed in the game's cheat console ("trackernote ...", through the tracker bridge) go into the journal
        of the household that was being played then: the first one the game saved after the note."""
        for inst in self.store.instances():
            if not inst["enabled"] or not inst["available"]:
                continue
            p = os.path.join(inst["path"], bridge.FOLDER, "notes.jsonl")
            if not os.path.isfile(p):
                continue
            key = f"bridge_notes:{inst['id']}"
            got = self.store.setting(key, 0) or 0
            # the time of the last note taken, and the notes taken at exactly that time: two notes in the same second
            # are both kept (audit S6; an older tracker stored the time alone)
            seen, at_seen = (got.get("t", 0), set(got.get("texts") or [])) if isinstance(got, dict) else (got, None)
            new = (n for n in bridge.read_notes(inst["path"])
                   if n["t"] > seen or (at_seen is not None and n["t"] == seen and n["text"] not in at_seen))
            done, done_texts = seen, set(at_seen or ())
            for n in sorted(new, key=lambda n: n["t"]):
                if n["t"] == done and len(done_texts) >= 50:
                    continue   # (safety review 7.54: past 50 in one second is a damaged or forged file, not typing)
                where = self.store.play_near(f"{inst['id']}~", n["t"])
                if where is None:
                    break   # not saved yet: wait for the game to save that household
                self.store.add_note(where[0], f"family:{where[1]}", "From the game: " + n["text"], created=n["t"])
                if n["t"] != done:
                    done, done_texts = n["t"], set()
                done_texts.add(n["text"])
            if done != seen or done_texts != set(at_seen or ()):
                self.store.set_setting(key, {"t": done, "texts": sorted(done_texts)[:50]})

    EVENTS_WAIT = 2 * 86400   # how long an event waits for a save that knows its neighborhood, household or Sim

    def _bridge_events(self, now=None):
        """Bridge 3's events (a Sim Shrink arriving, an aspiration changing on the lot) become History rows
        (source "game", field "event") in their neighbourhood, found by the folder code in a Sim's name. A household
        event's subject is "family:<id>" and counts only on the household's own lot; an aspiration change's subject
        is the Sim (by neighbour id in the stored neighbourhood). An event for a neighbourhood, household or Sim the
        tracker hasn't stored yet (new since the last save) waits for a save that has it, up to two days. Events in
        the same second as the last one read are read too; add_game_events keeps them from doubling."""
        now = now or time.time()
        done = self.__dict__.setdefault("_events_done", set())
        cache = self.__dict__.setdefault("_events_hoods", {})
        for inst in self.store.instances():
            if not inst["enabled"] or not inst["available"]:
                continue
            if not os.path.isfile(os.path.join(inst["path"], bridge.FOLDER, "events.jsonl")):
                continue
            key = f"events_seen:{inst['id']}"
            seen = self.store.setting(key, 0) or 0
            ek = lambda e: (inst["id"], e["t"], e["event"], e["nid"], e["name"])   # noqa: E731
            fresh = [e for e in bridge.read_events(inst["path"]) if e["t"] >= seen and ek(e) not in done]
            if not fresh:
                continue
            by_hood, waiting = {}, []
            for e in fresh:
                hood = next((k for k in map(lambda f: self.hood_key_for(inst["id"], f), e.get("folders") or [e["folder"]]) if k),
                            f"{inst['id']}~{e['folder']}")
                stamp = self.store.stamp(hood)
                if stamp is not None and (hood not in cache or cache[hood][0] != stamp):
                    cache[hood] = (stamp, self.store.hood(hood))
                h = cache[hood][1] if stamp is not None else None
                row = None
                if e["event"] == "npc":
                    fam = next((f for f in h["families"] if f["id"] == e["family"]), None) if h else None
                    if fam and (e["lot"] is None or fam.get("lot") != e["lot"]):
                        done.add(ek(e))
                        continue   # only a visit to the household's own lot counts
                    if fam:
                        lot = next((l.get("name") or "" for l in h.get("lots") or [] if l.get("id") == e["lot"]), "")
                        row = (f"family:{e['family']}", e["t"], "shrink", lot)
                else:
                    same = [s for s in h["sims"] if s.get("instance") == e["nid"]] if h else []
                    # a Sim here now first: one who left or was deleted may have had the same number (Part 9)
                    sim = next((s for s in same if not s.get("gone")), same[0] if same else None)
                    if sim:
                        names = sims2data.ASPIRATIONS
                        detail = f"{names.get(e['old'], e['old'])} → {names.get(e['new'], e['new'])}"
                        # at college going into (or in) semester 3: University's free sophomore change, not Re-Nu-You
                        sem = (sim.get("college") or {}).get("semester")
                        row = (sim["guid"], e["t"], "aspiration_free" if sem in (2, 3) else "aspiration", detail)
                if row:
                    by_hood.setdefault(hood, []).append(row)
                    done.add(ek(e))
                elif now - e["t"] > self.EVENTS_WAIT:
                    done.add(ek(e))       # waited long enough: never placed
                else:
                    waiting.append(e["t"])
            for hood, rows in by_hood.items():
                self.store.add_game_events(hood, rows)
            mark = min(waiting) if waiting else max(e["t"] for e in fresh)
            if mark != seen:
                self.store.set_setting(key, mark)
            # only events at or after the mark can be read again: forget the rest (audit SV8)
            done.difference_update({k for k in done if k[0] == inst["id"] and k[1] < mark})

    # ---------- locations ----------
    def find_locations(self):
        for p in self.extra_paths:
            loc = discovery.location_for(p)
            if loc:
                self.store.add_instance(loc, "manual")
            else:
                log.warning("Not a Sims 2 folder: %s", p)
        for loc in discovery.quick_scan():
            _, new = self.store.add_instance(loc, "auto")
            if new:
                log.info("Found Sims 2 location: %s", loc)

    def start_deep_scan(self):
        with self._deep_lock:   # marked running before the thread starts, so two quick clicks start one search
            if self.deep["running"]:
                return False
            self.deep.update(running=True, found=0)
        threading.Thread(target=self._deep_scan, daemon=True, name="deep-scan").start()
        return True

    def _deep_scan(self):
        try:
            def found(loc):
                _, new = self.store.add_instance(loc, "auto")
                if new:
                    self.deep["found"] += 1
                    log.info("Found Sims 2 location: %s", loc)
            discovery.deep_scan(90, on_found=found)
            self.deep["last"] = time.time()
            self.store.set_setting("deep_scan_last", self.deep["last"])
        except Exception:  # noqa: BLE001
            log.exception("PC search failed")
        finally:
            self.deep["running"] = False

    # ---------- neighborhood backups (zip copies in the tracker's data folder) ----------
    def hood_path(self, key):
        """A neighbourhood's folder, or None. A found folder is remembered for 2 seconds (audit SC3): a map asks
        for every lot's picture at once, and each request looked through every neighbourhood folder. Checked to
        still be there each time; one not found is always looked for again."""
        now = time.monotonic()
        paths = self.__dict__.setdefault("_paths_seen", {})
        got = paths.get(key)
        if got and now - got[0] < 2 and os.path.isdir(got[1]):
            return got[1]
        path = next((path for k, _, path in self._hood_dirs() if k == key), None)
        if path:
            if len(paths) > 200:
                paths.clear()
            paths[key] = (now, path)
        return path

    def backup_hood(self, key, path=None, auto=False):
        """Back up one neighbourhood now (waits for it). Returns (ok, message)."""
        path = path or self.hood_path(key)
        if not path:
            return False, "That neighbourhood isn't in your game's save folder right now."
        if not self._backup_lock.acquire(blocking=False):
            return False, "A backup is already being made."
        self.backing_up = key
        return self._backup_locked(key, path, auto)

    def start_backup(self, key):
        """Start a backup in the background. Marked busy straight away, so the page shows it.
        Returns None if it started, or a message saying why not."""
        path = self.hood_path(key)
        if not path:
            return "That neighbourhood isn't in your game's save folder right now."
        if not self._backup_lock.acquire(blocking=False):
            return "A backup is already being made."
        self.backing_up = key
        threading.Thread(target=self._backup_locked, args=(key, path), daemon=True, name="backup").start()
        return None

    def _backup_locked(self, key, path, auto=False):
        """The backup itself; the caller holds _backup_lock, which is released here."""
        try:
            stamp = self.store.stamp(key)
            name = (next((h["name"] for h in self.store.hoods() if h["id"] == key), None)) or os.path.basename(path)
            keep = self.store.setting("backup_keep", savebackup.KEEP_DEFAULT)
            kept = []

            def check(prev_zip):
                # Compare the backup about to be cleared out with the neighborhood as it is now
                # (what was just backed up). Sims or households gone = keep the older one.
                with self.compare_lock:
                    old = savebackup.read_backup(prev_zip, self.data_dir)
                now = self.store.hood(key)
                diff = savebackup.compare(old, now["sims"], now["families"], savebackup.with_files(path))
                lost = len(diff["missing"]) + len(diff["no_file"]) + len(diff["lost_households"]) + sum(1 for x in diff["links"] if x["kind"] != "spouse")
                if not lost:
                    return None
                bits = [f"{len(diff['missing'])} Sim{'s' if len(diff['missing']) != 1 else ''}" if diff["missing"] else "",
                        ("1 Sim's character file" if len(diff["no_file"]) == 1 else f"{len(diff['no_file'])} Sims' character files") if diff["no_file"] else "",
                        f"{len(diff['lost_households'])} household{'s' if len(diff['lost_households']) != 1 else ''}" if diff["lost_households"] else "",
                        "some family links" if any(x["kind"] != "spouse" for x in diff["links"]) else ""]
                kept.append(" and ".join(b for b in bits if b))
                log.warning("Backup of %s: kept the older backup (%s missing now)", key, kept[-1])
                return kept[-1]
            # An automatic backup stops if the game starts meanwhile (it's made again after you play).
            self.backup_progress[key] = 0
            copy_root = self.store.setting("backup_copy_dir")
            if copy_root:
                try:
                    savebackup.note_copies(copy_root, key, savebackup.folder_for(self.data_dir, key))
                except OSError as e:   # (the copy itself says so, below)
                    log.warning("Couldn't look at the second copies in %s: %s", copy_root, e)
            made = savebackup.make_backup(path, self.data_dir, key, name, keep=keep, check=check,
                                          progress=lambda done, total: self.backup_progress.__setitem__(key, savebackup.percent(done, total)),
                                          should_stop=self.game_started if auto else None, spare=self.moved.spared(key))
            self.store.set_setting("backup_stamp:" + key, stamp)
            log.info("Neighbourhood backup made: %s", made)
            result = {"ok": True, "message": made, "at": time.time()}
            if kept:
                result["kept"] = (f"{name}: {kept[0]} from your previous backup aren't there any more, so that backup "
                                  "has been kept as well. If you moved them out or deleted them on purpose, "
                                  "you can delete the kept backup.")
            if copy_root:
                try:
                    if not os.path.isdir(copy_root):
                        raise OSError("folder not found")
                    savebackup.copy_out(os.path.join(savebackup.folder_for(self.data_dir, key), made), copy_root, key, keep)
                    result["copied"] = True
                except OSError as e:
                    log.warning("Couldn't copy the backup to %s: %s", copy_root, e)
                    result["copy_error"] = (f"Couldn't copy the backup to {copy_root}: "   # (2392: a full drive was said to be unplugged)
                                            + ("there isn't enough room on that drive" if savebackup.no_room(e)
                                               else "that folder can't be reached (is the drive plugged in?)" if not os.path.isdir(copy_root)
                                               else said_why(e)) + ". The backup itself was made. Try again.")
            self.backup_result[key] = result
            return True, made
        except ValueError as e:
            self.backup_result[key] = {"ok": False, "message": str(e), "at": time.time()}
            return False, str(e)
        except Exception:  # noqa: BLE001
            log.exception("Neighbourhood backup failed for %s", key)
            self.backup_result[key] = {"ok": False, "message": "Couldn't back up: something unexpected went wrong (the details are in "
                                                      "the tracker's log). Try again.", "at": time.time()}
            return False, self.backup_result[key]["message"]
        finally:
            self.backing_up = None
            self.backup_progress.pop(key, None)
            self._backup_lock.release()

    def _auto_backup(self):
        """After you play (game closed), back up each neighbourhood that has a save newer than its last backup."""
        if not self._auto_lock.acquire(blocking=False):
            return
        try:
            self._auto_backup_all()
        except Exception:  # noqa: BLE001
            log.exception("Automatic backups failed")
        finally:
            self._auto_lock.release()

    def _auto_backup_all(self):
        for key, path, stamp in firststart.due(self):
            failed = self._auto_failed.get(key)
            if failed and failed[0] == stamp and time.time() - failed[1] < 1800:
                continue   # it didn't work a moment ago; try again in half an hour (or after the next save)
            if self.game_running or self.stop_event.is_set():
                return
            ok, msg = self.backup_hood(key, path, auto=True)
            if ok:
                self._auto_failed.pop(key, None)
            elif self.game_running:
                return   # stopped because the game opened: try again after you play, no penalty
            else:
                self._auto_failed[key] = (stamp, time.time())
                log.info("Automatic backup of %s skipped: %s", key, msg)

    stamp_of = staticmethod(hood_stamp)   # (for movedsaves.py, which can't import this module)

    def scan_once(self):
        with self.scan_lock:
            self._scan()

    def hood_key_for(self, inst_id, code):
        """The key of one of this copy's neighbourhoods from the file prefix in a Sim's name ("N001", or any other a
        tool gave it), or None (audit WC6). Only folders the tracker lists match; their own file's prefix first, then
        the folder's name, then one it has stored by that name. Looked up again at most every 30 seconds."""
        if not code:
            return None
        now = time.monotonic()
        codes = self.__dict__.setdefault("_codes", {})
        got = codes.get(inst_id)
        if not got or now - got[0] > 30:
            found, by_name = {}, {}
            for key, folder, path in self._hood_dirs():
                if key.startswith(f"{inst_id}~"):
                    found.setdefault(sims2data.file_prefix(path).upper(), key)
                    by_name.setdefault(folder.upper(), key)
            got = codes[inst_id] = (now, {**by_name, **found})
        key = f"{inst_id}~{code}"   # else a neighbourhood the tracker has stored under exactly that name, as before
        return got[1].get(str(code).upper()) or (key if self.store.stamp(key) is not None else None)

    def _visits(self, key):
        """The Live link's lot visits in this neighbourhood (which household was played on which lot), or []."""
        inst = next((i for i in self.store.instances() if key.startswith(f"{i['id']}~")), None)
        if not inst or not inst["available"]:
            return []
        try:
            return bridge.lot_visits(bridge.read_sessions(inst["path"]), self.code_of(key))
        except Exception:  # noqa: BLE001
            log.exception("Couldn't read the Live link's lot visits")
            return []

    def code_of(self, key):
        """The file prefix the Live link sees in a neighbourhood's Sims' names (its folder's name if unknown)."""
        path = self.hood_path(key)
        return (sims2data.file_prefix(path) if path else key.split("~", 1)[1]).upper()

    def _hood_dirs(self):
        """(key, folder, path) for every neighbourhood in every watched location."""
        out = []
        for inst in self.store.instances():
            if not inst["enabled"] or inst["hidden"] or not inst["available"]:
                continue
            nb = os.path.join(inst["path"], "Neighborhoods")
            try:
                entries = sorted(os.scandir(nb), key=lambda e: e.name.lower())
            except OSError:
                continue
            for e in entries:
                try:
                    if e.is_dir() and not e.name.lower().endswith((".moving", ".tracker-part")) \
                            and discovery.has_hood_file(e.path):   # not the tracker's own half-done folders
                        out.append((f"{inst['id']}~{e.name}", e.name, e.path))
                except OSError:
                    continue
        return out

    def _scan(self):
        self.moved.look()   # (101) before a moved folder's saves are read as new ones
        live = set()
        todo = []
        for key, folder, path in self._hood_dirs():
            try:
                stamp = hood_stamp(path)
            except OSError:
                continue
            live.add(key)
            self.status[key] = "live"   # known at once: while a first reading goes on, one already read isn't "not in your game folder"
            failed = self._read_failed.get(key)
            if failed and failed[0] == stamp and time.time() - failed[1] < 300:
                continue   # couldn't read this save a moment ago: try again in 5 minutes or after the next save
            if self.store.stamp(key) != stamp or self.store.outdated(key):
                todo.append((key, folder, path, stamp))
        todo.sort(key=lambda t: -t[3])   # (113) the one played last is read, and shown, first
        known = {h["id"]: h["name"] for h in self.store.hoods()} if todo else {}
        for key in [k for k in self.online_only if k not in live]:   # gone, hidden or no longer watched
            self.online_only.pop(key, None)
        for key in [k for k in self.unreadable if k not in live]:
            self.unreadable.pop(key, None)
        mains = {key: main_package_time(path) for key, _folder, path, _stamp in todo}
        played = played_saves(mains, self._main_seen, {key: manager_time(path) for key, _folder, path, _stamp in todo})
        for n, (key, folder, path, stamp) in enumerate(todo, 1):
            if abs(time.time() - stamp) < SETTLE_SECONDS:
                continue  # the game is probably still writing; catch it next round
            if stamp - time.time() > 60 and stamp != self._ahead.get(key):
                # (audit of 8.47, item 25) a file dated ahead of the PC's clock (saved on another PC, or the clock was put
                # back): it used to be skipped as "still being written" until the clock got there, and nothing said so
                self._ahead[key] = stamp
                log.warning("%s has a file dated ahead of this PC's clock (%s): read as it is", folder,
                            time.strftime("%d %b %Y, %H:%M", time.localtime(stamp)))
            first_time = self.store.stamp(key) is None
            if first_time or len(todo) > 1:
                self.progress = {"busy": True, "message": firststart.reading_text(folder, path, known.get(key), n, len(todo)),
                                 "pct": round(100 * (n - 1) / len(todo))}
            try:
                since = 0.0 if (first_time or self.store.outdated(key)) else (self.store.stamp(key) or 0.0)
                t_read = time.monotonic()
                data = sims2data.load_neighborhood(path, with_faces=True, faces_since=since)
                after = hood_stamp(path)
                took = time.monotonic() - t_read
                if after != stamp:   # changed while we read it; read again next round (7.59: and say so)
                    log.info("%s changed while it was being read (%.1f s): reading it again", folder, took)
                    continue
                data["id"], data["stamp"] = key, after
                skipped = data.pop("skipped", 0)
                self.unread[key] = data.pop("unread", None)
                self.store.note_rounds(key)   # (102) rounds finished before this save stay finished, whoever it moves in or out
                changes = self.store.ingest(data, unread=self.unread[key], skipped=skipped, visits=self._visits(key))
                self.store.note_rounds(key)
                self.moved.note_read(key, path)
                notices.notify(notices.SAVE, hood=key, stamp_on_disk=after, played=key in played)   # (phase 5.4) one per hood per settled save
                if mains.get(key) is not None:
                    self._main_seen[key] = mains[key]
                self.errors.pop(key, None)
                self.unreadable.pop(key, None)
                self._read_failed.pop(key, None)
                self.read_fails.pop(key, None)
                self.online_only.pop(key, None)
                if skipped:
                    log.warning("%s: %d damaged record%s left out", data["name"], skipped, "" if skipped == 1 else "s")
                if any((self.unread[key] or {}).values()):
                    log.warning("%s: couldn't read %s", data["name"], self.unread[key])
                if self.game_running:   # the heavier extras wait until you close the game
                    self._deferred[key] = (path, data["name"], after)
                else:
                    self._after_save(key, path, data["name"], after)
                took = time.monotonic() - t_read
                log.info("%s (%s): save recorded, %d change%s%s", data["name"], key, changes, "" if changes == 1 else "s",
                         f" (took {took:.1f} s{', the game was running' if self.game_running else ''})" if took >= SLOW_READ else "")
            except Exception as e:  # noqa: BLE001
                cloud = isinstance(e, OSError) and online_only(path)
                if cloud:   # (7.67) not damage: the files are in OneDrive, not on this PC
                    self.online_only[key] = folder
                    self.errors[key] = "These saves are stored online only in OneDrive, so the tracker can't read them."
                else:
                    self.online_only.pop(key, None)
                    self.errors[key] = "The tracker couldn't read the latest save yet. It will keep trying."
                if self._read_failed.get(key, (None,))[0] != stamp and cloud:
                    log.warning("Couldn't read %s: its files are stored online only (OneDrive) and Windows couldn't fetch them (%s)", path, e)
                    self._read_failed[key] = (stamp, time.time())
                    continue
                if self._read_failed.get(key, (None,))[0] != stamp:   # log once per save, not every 2 seconds
                    log.warning("Couldn't read %s: %s", path, e)
                    self.read_fails[key] = self.read_fails.get(key, 0) + 1
                    if not isinstance(e, OSError):   # (2364: not one something else has open)
                        self._note_unreadable(key, folder, path, stamp, first_time)
                self._read_failed[key] = (stamp, time.time())
        for h in self.store.hoods():
            self.status[h["id"]] = "live" if h["id"] in live else "missing"
        self.progress = {"busy": False, "message": ""}

    def _note_unreadable(self, key, folder, path, stamp, first_time):
        """(2364) A save that couldn't be read: the Save check says so, as it only ran after a read that worked and went on
        saying nothing was wrong. One never read is listed by its folder's name."""
        if first_time:
            self.unreadable[key] = folder
            return
        try:
            self.store.set_health(key, stamp, health.unreadable(path))
        except Exception:  # noqa: BLE001
            log.exception("Health check failed for %s", path)

    def _after_save(self, key, path, name, stamp):
        """Storytelling pictures and the health check for a save just recorded."""
        try:  # copy new Storytelling pictures into the tracker
            added = self.store.add_pictures(key, sims2data.storytelling(path))
            if added:
                log.info("%s: %d new picture%s from Storytelling", name, added, "" if added == 1 else "s")
        except Exception:  # noqa: BLE001
            log.exception("Couldn't read Storytelling pictures in %s", path)
        findings = None
        try:  # read-only health check, compared with the game's original copy
            findings = health.check_with_baseline(path, name) + health.unread_findings(self.unread.get(key))
            self.store.set_health(key, stamp, findings)
        except Exception:  # noqa: BLE001
            log.exception("Health check failed for %s", path)
        try:  # (phase 5.7) neighbourhood health for this save, for Today's strip
            healthline.record(self.store, key, stamp, healthline.gather(self.store, self.data_dir, key,
                                                                        lambda install: memory_peak(self.store, install), findings))
        except Exception:  # noqa: BLE001
            log.exception("Couldn't keep the neighbourhood health for %s", path)
        try:  # once: what changed since the game's original copy, for a Maxis neighbourhood (H10)
            if self.store.setting(f"hood:{key}:template_read") is None:
                self._template_diff(key, path, name)
        except Exception:  # noqa: BLE001
            log.exception("Couldn't compare %s with the game's original copy", path)

    def _template_diff(self, key, path, name):
        tpl = health.template_for(path, name)
        if not tpl:
            self.store.set_setting(f"hood:{key}:template_read", "none")   # one the player made: nothing to compare
            return
        try:
            original = sims2data.load_neighborhood(tpl)
        finally:
            oldcopies._forget(tpl)
        now = self.store.hood(key) or {}
        now = {"sims": [s for s in now.get("sims", []) if not s.get("gone")], "families": now.get("families", []), "rels": None}
        n = self.store.add_template_diff(key, {**original, "rels": None}, now)
        log.info("%s: %d change%s since the game's original copy", name, n, "" if n == 1 else "s")

    def _run_deferred(self):
        """After you close the game: the pictures and health checks that waited."""
        while self._deferred and not self.game_running and not self.stop_event.is_set():
            key, (path, name, stamp) = self._deferred.popitem()
            if os.path.isdir(path):
                with self.scan_lock:
                    self._after_save(key, path, name, stamp)

    def _set_resting(self, on):
        """While The Sims 2 runs, the tracker drops to below-normal processor priority, so the game always comes
        first for smoothness; the heavier extras (pictures, health check, backups) wait until it closes. 7.59: it
        used Windows' background mode before, which also puts reading files at "very low" priority, behind
        everything else: on a friend's PC (a neighbourhood of over 1,000 Sims) each save took 20-40 s to read while
        playing, and the game's next write threw the reading away, so saves showed up minutes late. Reading a save
        is a short burst right after the game has finished writing, so it now reads at normal disk priority."""
        if on == self.resting or os.name != "nt":
            return
        try:
            import ctypes
            k32 = ctypes.WinDLL("kernel32")
            k32.GetCurrentProcess.restype = ctypes.c_void_p
            k32.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
            if k32.SetPriorityClass(k32.GetCurrentProcess(), BELOW_NORMAL if on else NORMAL_PRIORITY):
                self.resting = on
                log.info("The Sims 2 is %s: %s", "running" if on else "closed",
                         "the tracker gives it priority (saves are still read as you play)." if on
                         else "the tracker is back to normal priority.")
        except Exception:  # noqa: BLE001
            log.exception("Couldn't change the tracker's priority")

    def game_started(self):
        """Is the game running right now? Checked at most every 2 s (used to stop a backup as the game opens)."""
        now = time.time()
        if now - self._last_quick_check >= 2:
            self._last_quick_check = now
            try:
                self.game_running = game_open_now()
            except Exception:  # noqa: BLE001
                pass
        return self.game_running

    # ---------- housekeeping ----------
    @staticmethod
    def _packs_added():
        """True if a pack was installed since the career and want names were read (a folder in the
        game's install folder is newer than careers.json). Read-only: only looks at folder dates."""
        try:
            read_at = os.path.getmtime(os.path.join(HERE, "careers.json"))
            for root in discovery.game_folders(discovery.game_installs()):
                for e in os.scandir(root):
                    if e.is_dir() and e.stat().st_mtime > read_at:
                        log.info("New pack found (%s); reading career and want names again.", e.name)
                        return True
        except OSError:
            pass
        return False

    @staticmethod
    def _tables_partial():
        """True if a game file couldn't be read when the tables were made and that was more than a day ago: try
        again (at most once a day, so a file that stays damaged doesn't slow every start)."""
        if not sims2data.TABLES_SKIPPED:
            return False
        try:
            return time.time() - os.path.getmtime(os.path.join(HERE, "careers.json")) > 86400
        except OSError:
            return False

    def ensure_tables(self):
        """Career and want names come from the player's own game (first start, or if missing)."""
        import build_tables
        have = all(os.path.exists(os.path.join(HERE, f)) for f in ("careers.json", "wants.json"))
        if (have and sims2data.TABLES_VERSION >= build_tables.TABLES_VERSION and not self._packs_added()
                and not self._tables_partial()):
            return
        said = "Reading career and want names from your game…"
        self.progress = {"busy": True, "message": said, "pct": 0}
        try:
            if build_tables.build(say=lambda m: log.info("tables: %s", m),
                                  progress=lambda f: setattr(self, "progress", {"busy": True, "message": said, "pct": round(100 * f)})):
                sims2data.reload_tables()
                log.info("Career and want names read from the game.")
        except Exception:  # noqa: BLE001
            log.exception("Couldn't read career and want names from the game")

    def run(self):
        threading.Thread(target=self._launch_update_check, daemon=True, name="update-at-start").start()
        try:
            self.ensure_tables()
            self.progress = {"busy": True, "message": "Looking for your Sims 2 games…"}
            self.find_locations()
            if time.time() - (self.deep["last"] or 0) > DEEP_SCAN_EVERY:
                self.start_deep_scan()
        except Exception:  # noqa: BLE001
            log.exception("Location search failed")
        while not self.stop_event.is_set():
            try:
                self.scan_once()
            except Exception:  # noqa: BLE001
                log_once("watcher", "Watcher error")
            self._housekeeping()   # on its own, so a save that can't be read never stops backups or closing (S4)
            self.stop_event.wait(POLL_SECONDS)

    def _move_pictures(self):
        """6.98 (audit D1): photos and portraits move from tracker.db to the pictures folder, a few each tick so nothing
        waits on it. When they're all out, the next weekly compact is brought forward to give the space back."""
        try:
            if self.store.move_pictures_out(100):
                return
            if self.store.pictures_left():
                return   # some couldn't be written: try again later (they stay in the database meanwhile)
            self.store.set_setting("pictures_moved", time.time())
            self.store.set_setting("vacuum_last", 0)
            log.info("Photos and portraits now live in the pictures folder.")
        except Exception:  # noqa: BLE001
            log.exception("Couldn't move pictures out of the tracker's data")

    def _housekeeping(self):
        """The watcher's regular jobs, each on its own: one that fails doesn't stop the backups or the idle check
        after it (audit S4), and one that keeps failing is logged now and then, not every few seconds (SV5)."""
        now = time.time()
        for step in (self._hk_update, self._hk_game, self._hk_watch, self._hk_planner, self._hk_save_backup, self._hk_restore_check,
                     self._hk_data_copy, self._hk_idle):
            try:
                step(now)
            except Exception:  # noqa: BLE001
                log_once(step.__name__, "Couldn't do a regular job (%s)", step.__name__[4:])

    def _hk_update(self, now):
        """Look for a new version at every start (a few seconds in), once a day after that, and again every 10
        minutes while a check couldn't reach GitHub (a PC that starts the tracker before it's online)."""
        if not self.store.setting("update_auto", True) or now - self.started < UPDATE_START:
            return
        with self._update_lock:
            last = self.store.setting("update_checked", 0) or 0
            retry = self._update_retry_at is not None and now >= self._update_retry_at
            if self._update_checked_this_run and now - last <= UPDATE_EVERY and not retry:
                return
            self._update_checked_this_run = True
            self._update_retry_at = None
            self.store.set_setting("update_checked", now)
        threading.Thread(target=self._update_check, daemon=True, name="update-check").start()

    MEMORY_EVERY = 30   # seconds between two looks at the running game's memory for its session peak

    @staticmethod
    def _safely(what, fn, *args):
        try:
            fn(*args)
        except Exception:  # noqa: BLE001
            log_once(what, f"Couldn't do the {what}")

    def _note_memory(self, now):
        """(Phase 3.2) The highest memory the running game reaches in this session, kept for its game folder
        (memory_peak), asked of Windows every 30 seconds while it runs (a few milliseconds; nothing runs inside the
        game). A new session replaces the last one's figure when it's first read; the record is written when the
        figure rises, and otherwise every 5 minutes to keep its last-seen time."""
        if now - getattr(self, "_mem_checked", 0) < self.MEMORY_EVERY:
            return
        self._mem_checked = now
        proc = running_game_process()
        mb = stability.process_memory(proc[2]) if proc else None
        root = stability.game_root(proc[1]) if proc else None
        if mb is None or not root:
            return
        laa = self.__dict__.setdefault("_mem_laa", {})
        if proc[1] not in laa:
            laa[proc[1]] = stability.large_address_aware(proc[1])
        key = memory_peak_key(root)
        rec = self.store.setting(key) or {}
        start = round(proc[0])
        if rec.get("start") != start:   # a new session: the one before is kept beside it, for the check before play
            last = {k: rec[k] for k in ("start", "mb", "limit_mb", "seen") if k in rec} if rec.get("mb") else rec.get("last")
            rec = {"start": start, "mb": 0, "written": 0, **({"last": last} if isinstance(last, dict) else {})}
        higher = mb > rec.get("mb", 0)
        rec.update(mb=max(mb, rec.get("mb", 0)), limit_mb=4096 if laa[proc[1]] else 2048, seen=round(now))
        if higher or now - rec.get("written", 0) >= 300:
            rec["written"] = round(now)
            self.store.set_setting(key, rec)

    def _launch_update_check(self):
        """(7.69) The check at start, on its own timer: the regular jobs only run after the first read of every
        save, which can take minutes on a big or slow neighbourhood."""
        if not self.stop_event.wait(UPDATE_START):
            try:
                self._hk_update(time.time())
            except Exception:  # noqa: BLE001
                log.exception("Couldn't start the update check")

    def _update_check(self):
        st = UPDATER.check() or {}
        if st.get("error"):
            self._update_retry_at = time.time() + UPDATE_RETRY

    def _hk_game(self, now):
        if now - self._last_game_check <= 10:   # is the game open? (to time play sessions)
            return
        self._last_game_check = now
        was_running = self.game_running
        got = None
        try:
            got = running_game()
            self.game_running = got is not None
            if got and not was_running and firststart.learn_game(self.store, got[1]):
                notices.notify(notices.GAME_FOLDER, why="game learnt")
            if got:
                self.store.game_seen(got[0], discovery.install_of(got[1], discovery.cached_installs()))
        except Exception:  # noqa: BLE001
            log_once("game check", "Couldn't check whether the game is running")
        app = getattr(self, "app", None)
        if app is not None and got and not was_running:   # (phase 4c) the check before play, while the game loads
            self._play = got
            threading.Thread(target=self._safely, args=("check before play", app.before_play, got[1], got[0]), daemon=True,
                             name="before-play").start()
        if app is not None and was_running and not self.game_running and getattr(self, "_play", None):
            start, program = self._play[:2]
            self._play = None   # a crash dump is written as the game ends: looked for 30 s later
            t = threading.Timer(30, self._safely, args=("good session", app.after_play, start, program, now))
            t.daemon = True
            t.start()
        self._set_resting(self.game_running)
        if not self.game_running and self._deferred:
            self._run_deferred()
        if was_running and not self.game_running and getattr(self, "app", None) is not None:
            threading.Thread(target=self.app.recover_writes, daemon=True, name="recover").start()
        try:
            self._bridge_notes()
        except Exception:  # noqa: BLE001
            log_once("bridge notes", "Couldn't read notes from the tracker bridge")
        if self.game_running:
            try:
                self._note_memory(now)
            except Exception:  # noqa: BLE001
                log_once("memory peak", "Couldn't note the game's memory")
        if self.game_running and getattr(self, "app", None) is not None:
            try:   # Live with no page open: want.txt and the last visit kept current (audit 7.56)
                self.app.live_view()
            except Exception:  # noqa: BLE001
                log_once("live tick", "Couldn't read the Live link")
        try:
            self._bridge_events()
        except Exception:  # noqa: BLE001
            log_once("bridge events", "Couldn't read events from the tracker bridge")
        versions = getattr(self, "versions", None)
        try:
            if not self.game_running and versions and versions.needs_recovery():
                versions.recover()   # a move or restore a crash left halfway
        except Exception:  # noqa: BLE001
            log_once("versions recover", "Couldn't finish a version change a crash left halfway")
        if not self.game_running and now - (self.store.setting("vacuum_last", 0) or 0) > 7 * 86400 \
                and now - self.started > 120 and not self.backing_up:
            self.store.set_setting("vacuum_last", now)
            self.compacting = True   # on its own thread, so finding saves never waits behind it (audit SV4)
            threading.Thread(target=self._compact, name="compact", daemon=True).start()
        if not self.game_running and now - self.started > 60 and not self.backing_up and not self.copying_data \
                and not self.store.setting("pictures_moved"):
            self._move_pictures()

    def _compact(self):
        """The weekly compaction: give back the space of deleted rows. It holds the database for its whole run (the
        tracker has one connection), measured at 0.1 s for a 14 MB tracker.db and 0.6 s for 94 MB on an NVMe drive."""
        try:   # (stage 10) first what nothing needs any more, so its room is given back too
            upkeep.weekly(self.store, self.data_dir)
            upkeep.thin_stats(self.store)
        except Exception:  # noqa: BLE001
            log.exception("Couldn't clear out what nothing uses any more")
        try:
            t = time.monotonic()
            if self.store.compact():
                log.info("Compacted the tracker's data in %.1f s", time.monotonic() - t)
        except Exception:  # noqa: BLE001
            log.exception("Couldn't compact the tracker's data")
        finally:
            self.compacting = False

    def _hk_watch(self, now):
        """(phase 5.4) Windows watches each watched game folder's Downloads folder (notices.WATCH), so a change there is
        noticed when it happens rather than looked for. The list is brought up to date every 30 seconds; only the
        watcher's own thread does this (tests that call the regular jobs don't start a watch)."""
        if threading.current_thread() is not self or now - getattr(self, "_watch_set", 0) < 30:
            return
        self._watch_set = now
        notices.WATCH.watch([discovery.downloads_of(i["path"]) for i in self.store.instances()
                             if i["enabled"] and not i["hidden"] and i["available"]])

    def _hk_planner(self, now):
        app = getattr(self, "app", None)
        if app is None:
            return
        with app.planner_lock:   # 3D faces: let their memory go after 10 minutes without use (decided under the lock,
            planner = app.planner   # so a request that has just asked for the planner keeps the same one)
            idle = planner is not None and now - app.planner_used > 600 and not planner.install.building and not planner.job \
                    and not any(j.get("state") == "running" for j in list(app.look_jobs.values()))
            if idle:
                app.planner = None
        if idle:
            log.info("3D faces not used for 10 minutes: memory released.")

    def _hk_save_backup(self, now):
        if now - self._last_save_backup > 60 and not self.game_running and not self.backing_up \
                and self.store.setting("backup_auto", True) and now - self.started > 30:
            self._last_save_backup = now
            threading.Thread(target=self._auto_backup, daemon=True, name="auto-backup").start()

    def _hk_restore_check(self, now):
        """(Phase 7) Now and then, with the game closed and no backup being made, one neighbourhood's newest backup
        is opened in a scratch folder to prove it restores (savebackup.restore_check)."""
        if now - self._last_restore_check < 3600 or now - self.started < 300 or self.game_running or self.backing_up \
                or self.checking_backup:
            return
        self._last_restore_check = now
        threading.Thread(target=self.restore_check_one, daemon=True, name="backup-check").start()

    def restore_check_one(self, now=None):
        """Checks the backup of the neighbourhood that has waited longest, if one is due. Returns its key, or None."""
        now = time.time() if now is None else now
        due = []
        for key, _, _ in self._hood_dirs():
            usual = [b for b in savebackup.list_backups(self.data_dir, key, own_only=True) if not savebackup.is_safety(b["name"])]
            if not usual:
                continue
            last = self.store.setting("restore_check:" + key) or {}
            newest = usual[0]["name"]
            # about once a week each; sooner after one didn't restore, as soon as there's a newer backup to try
            if now - (last.get("at") or 0) < savebackup.CHECK_EVERY and not (last.get("ok") is False and last.get("name") != newest):
                continue
            due.append((last.get("at") or 0, key, newest))
        if not due or self.game_running or self.backing_up:
            return None
        _, key, name = min(due)
        self.checking_backup = key
        try:
            with self.compare_lock:   # (the backup check's comparison uses the same scratch room)
                ok, why = savebackup.restore_check(os.path.join(savebackup.folder_for(self.data_dir, key), name), self.data_dir)
        except Exception:  # noqa: BLE001 - a check that can't run says nothing about the backup
            log.exception("Backup check for %s couldn't run", key)
            ok, why = None, "the check couldn't run"
        finally:
            self.checking_backup = None
        if ok is None:
            log.info("Backup check for %s put off: %s", key, why)
            return None
        self.store.set_setting("restore_check:" + key, {"name": name, "at": now, "ok": ok, "why": why})
        (log.info if ok else log.warning)("Backup check for %s: %s %s", key, name, "restores" if ok else "doesn't restore: " + why)
        return key

    def _hk_data_copy(self, now):
        if now - self._last_backup_check <= 3600:
            return
        self._last_backup_check = now
        self.copying_data = True
        try:
            made = self.store.backup(os.path.join(self.data_dir, "backups"), keep=self.store.setting("data_copies", "auto"))
            if made:
                log.info("Daily backup: %s", made)
        except Exception:  # noqa: BLE001
            log.exception("Backup failed")
        try:   # (phase 4.4) Studio's work beside it, in the sharing format, without video files
            if STUDIO:
                got = STUDIO.daily_studio_copy(self.data_dir, os.path.join(self.data_dir, "backups"), self.store.setting("data_copies", "auto"), VERSION)
                if got:
                    log.info("Daily copy of Studio's work: %s", got)
        except Exception:  # noqa: BLE001
            log.exception("Daily copy of Studio's work failed")
        finally:
            self.copying_data = False

    def _hk_idle(self, now):
        # (audit of 8.47, item 16) the PC slept, or its clock was changed: that isn't time without a window, so the
        # window gets its full time again to say it's there. (307) Kept apart from last_contact: a long first reading
        # leaves the same gap, and counted as a window's own request it called off a close already asked for.
        seen, self._idle_seen = getattr(self, "_idle_seen", None), now
        if seen is not None and not 0 <= now - seen <= IDLE_GAP:
            self._idle_from = (now, self.last_contact)
        app = getattr(self, "app", None)
        start, contact = getattr(self, "_idle_from", (0, None))
        if contact != self.last_contact:   # (a window has asked for something since)
            start = self.last_contact
        if self.idle_limit and now - start > self.idle_limit and not (app is not None and app.quitting):
            log.info("No window open for %d s; closing.", self.idle_limit)
            request_quit(app)


IDLE_GAP = 60   # seconds between two idle checks (they come every couple of seconds) that mean the PC was asleep


def friendly(e, what):
    """An error in plain words for the page (CLAUDE.md "Messages"): "Couldn't <what>: <reason>. Try again." The
    tracker's own ValueErrors are already plain sentences and are kept as they are; the details go to the log
    (audit SV7)."""
    if isinstance(e, ValueError) and not isinstance(e, (UnicodeError, zipfile.BadZipFile)) and str(e)[:1].isupper():
        return str(e)
    if isinstance(e, (texshrink.CantShrink, dbpf.Damaged)):   # (120) reasons that trying again won't change
        log.warning("Couldn't %s: %r", what, e)
        return f"Couldn't {what}: {e if isinstance(e, texshrink.CantShrink) else 'the file is damaged, so the tracker left it alone'}."
    if isinstance(e, InterruptedError) and str(e).startswith("Couldn't"):   # the game was opened meanwhile (7.57)
        return str(e)
    if isinstance(e, OSError):
        reason = win_reason(e)
    elif isinstance(e, zipfile.BadZipFile):
        reason = "the zip file is damaged"
    else:
        reason = "something unexpected went wrong (the details are in the tracker's log)"
    log.warning("Couldn't %s: %r", what, e)
    return f"Couldn't {what}: {reason}. Try again."


_log_seen, _log_seen_lock = {}, threading.Lock()
LOG_AGAIN = 600   # seconds before the same failure is logged again (with how many times it happened meanwhile)


def log_once(key, msg, *args):
    """log.exception for a failure that may keep happening (call it in an except block): the first time in full,
    then at most every 10 minutes with a count, so a lasting fault doesn't push the rest of tracker.log out
    (audit SV5)."""
    now = time.time()
    with _log_seen_lock:
        last, n = _log_seen.get(key, (0.0, 0))
        if now - last < LOG_AGAIN:
            _log_seen[key] = (last, n + 1)
            return
        _log_seen[key] = (now, 0)
    if n:
        msg, args = msg + " (it also failed %d more times in the last 10 minutes)", (*args, n)
    log.exception(msg, *args)


def busy_with(w, reads=False):
    """What would be cut short by closing the watcher's tracker right now (a folder move, a backup), or None.
    With reads=True, work that only reads also counts (a custom content check, the map reading backups, the
    3D faces reading the game, the daily copy of the tracker's data): closing then loses nothing, but it's
    kinder to let them finish."""
    if w is None:
        return None
    if (getattr(w, "versions", None) and (w.versions.job.get("running") or getattr(w.versions, "recovering", False))):
        return "a version change"   # finishing one a crash cut short counts too (audit Part 9)
    if w.backing_up:
        return "a backup"
    app = getattr(w, "app", None)
    if app is not None:
        if app.changes is not None and app.changes.lock.locked():
            return "a custom content change"
        if app.mods_lock.locked():
            return "a TS2 Extender change"
        if any(j.get("state") in ("running", "installing") for j in list(app.updates.values())):
            return "a custom content update"
        if any(j.get("state") == "running" for j in list(app.backup_jobs.values())):
            return "a saved mod list"
    if UPDATER.state.get("busy"):
        return "the update"
    if getattr(w, "compacting", False):   # cut short, SQLite rolls it back, but it would only start again
        return "tidying the tracker's data"
    if not reads:
        return None
    if getattr(w, "copying_data", False):
        return "the daily data copy"
    if app is not None:
        if any(j.get("state") == "running" for j in list(app.ccjobs.values())) or app.cc_lock.locked():
            return "a custom content check"   # the clothes-and-hair check runs in its request (S2)
        if app.map_jobs:
            return "the map reading backups"
        planner = app.planner
        if planner is not None and planner.install.building:
            return "the 3D faces reading the game"
    return None


READS_WAIT = 600   # seconds to wait for work that only reads; work that writes is always waited for


def request_quit(app, must=False):
    """Close the tracker (app's server) once nothing would be cut short. Asking again while it's already waiting
    to close does nothing (the idle check asks every few seconds). If the window is opened again while it waits
    (the page asks for something), closing is called off, so the new window doesn't go dead (audit SV2). After an
    update (must=True) it always closes: the new version has to start."""
    asked = time.time()
    if app is not None:
        with app.quit_lock:
            if app.quitting:
                app.must_close = app.must_close or must
                return
            app.quitting, app.must_close = True, must

    def reopened():
        w = app.watcher if app else None
        if w is None or app.must_close or w.last_contact <= asked + 1.0:
            return False
        with app.quit_lock:
            app.quitting = False
        log.info("Closing called off: the window was opened again.")
        return True

    def _stop():
        time.sleep(0.3)
        waited = 0
        w = app.watcher if app else None
        told = None
        while True:   # never stop halfway through moving a neighbourhood, a backup or anything else that writes
            if reopened():
                return
            busy = busy_with(w, reads=waited < READS_WAIT)
            if not busy:
                break
            if busy != told or waited % 300 == 0:
                log.info("Closing after %s finishes.", busy)
                told = busy
            time.sleep(1)
            waited += 1
        if waited and reopened():
            return
        if app and app.server:
            app.server.shutdown()
    threading.Thread(target=_stop, daemon=True, name="quit").start()


# ---------------------------------------------------------------- export
HEADERS = ["Rotation", "Household", "Last Name", "First Name", "Role", "Age", "Zodiac", "Aspiration",
           "2nd Asp", "LTW", "Career", "Level", "Job", "Hobby", "Bank Acct", "Generation",
           "Partner", "Notes", "Challenge goals", "Asp Points", "Last Played", "Turn-ons", "Turn-off", "Badges",
           "School Grade", "College", "Job Performance", "Family Friends", "Attracted To", "Top Interests",
           "Fitness", "Reputation", "Influence", "Hidden Skills", "Has Learned"]
OPTIONAL_COLS = {"Role", "2nd Asp", "Challenge goals", "Generation", "Turn-ons", "Turn-off", "Badges",
                 "School Grade", "College", "Job Performance", "Family Friends", "Attracted To", "Top Interests",
                 "Fitness", "Reputation", "Influence", "Hidden Skills", "Has Learned"}   # left out when nobody has one
WIDTHS = [9, 14, 13, 13, 11, 9, 12, 12, 10, 30, 15, 6, 24, 16, 11, 10, 22, 40, 30, 11, 18, 26, 16, 30,
          8, 24, 16, 9, 14, 30, 8, 10, 10, 34, 34]
HIDDEN_NAMES = {"dance": "Dance", "painting": "Painting", "writing": "Writing", "meditation": "Meditation",
                "study": "Homework", "pool": "Pool", "abductions": "Abductions", "grilled_cheese": "Grilled cheese",
                "tai_chi": "Tai Chi", "breakdance": "Breakdancing", "fire_dance": "Fire dance"}


def hidden_text(s):
    """The hidden skills as one line, e.g. "Dance 8, Painting 15, Good witch"."""
    out = [HIDDEN_NAMES[k] + ("" if k in ("tai_chi", "breakdance", "fire_dance") else " %d" % v)
           for k, v in (s.get("hidden") or {}).items() if k in HIDDEN_NAMES]
    a = s.get("witch_alignment")
    if a is not None:
        out.append(("Good" if a >= 300 else "Evil" if a <= -300 else "Neutral") + " witch")
    return ", ".join(out)
INTEREST_NAMES = sims2data.INTERESTS


def perf_word(v):
    """Job performance in words, the same as the tracker's page."""
    if v is None:
        return ""
    return ("Doing great" if v >= 45 else "Doing well" if v > 15 else "About average" if v >= -30
            else "At risk of demotion" if v > -60 else "At risk of being fired")


def top_interests(s):
    vals = s.get("interests") or []
    best = sorted(((v, n) for n, v in zip(INTEREST_NAMES, vals) if v >= 7), reverse=True)[:3]
    return ", ".join(n for _, n in best)


def college_text(s):
    c = s.get("college")
    if not c:
        return ""
    return ", ".join(x for x in (c.get("major") and c["major"] + " major",
                                  c.get("semester") and "semester %d of 8" % c["semester"]) if x)


# The layout of PleasantSims' widely shared Sims 2 rotation spreadsheet (pleasantsims.com): one row per Sim,
# households in rotation order, and a cemetery tab.
PLEASANT_HEADERS = ["Household", "Role", "First Name", "Last Name", "Age", "Zodiac", "Aspiration", "LTW", "Career",
                    "Level", "Hobby", "Bank", "Partner", "Degree", "Eyes", "Hair", "Skin", "Turn-ons", "Turn-off",
                    "Interests"]
PLEASANT_WIDTHS = [16, 10, 13, 13, 10, 11, 12, 30, 15, 6, 16, 11, 22, 16, 11, 9, 12, 26, 14, 30]
CEMETERY_HEADERS = ["First Name", "Last Name", "Household", "Life Stage", "Aspiration", "LTW", "Career", "Partner"]
CEMETERY_WIDTHS = [13, 13, 16, 11, 12, 30, 15, 22]


def pleasant_sheets(data):
    """[(tab, rows, widths)] laid out like the PleasantSims rotation spreadsheet."""
    n = data["notes"]
    auto_pos = {f: i + 1 for i, f in enumerate((data.get("rotation") or {}).get("order") or [])}
    sims = {s["guid"]: s for s in data["sims"] if not s.get("species")}
    legacy = legacy_roles(sims, (data.get("prefs") or {}).get("legacy_founder"), n)
    gene = lambda s, k: ((s.get("genes") or {}).get(k) or [""])[0]
    rows = [PLEASANT_HEADERS]
    for fam in sorted(data["families"], key=lambda f: auto_pos.get(f["id"], 10 ** 9)):
        members = [sims[g] for g in fam["members"] if g in sims and not sims[g]["dead"]] if fam["household"] else []
        for k, s in enumerate(members):
            rows.append([fam["name"].upper() if k == 0 else "", legacy.get(s["guid"], ("", ""))[0], s["first"], s["last"],
                         s["age"], s["zodiac"], s["aspiration"], s["ltw"], s["career"],
                         s["level"] if s["level"] != "" else "", s["hobby"], fam["funds"] if k == 0 else "", s["partner"],
                         s.get("major") or "", gene(s, "eyes"), gene(s, "hair"), gene(s, "skin"),
                         ", ".join(s.get("turn_ons") or []), ", ".join(s.get("turn_offs") or []), top_interests(s)])
        if members:
            rows.append([])
    fam_name = {g: f["name"] for f in data["families"] for g in f["members"]}
    dead = sorted((s for s in sims.values() if s["dead"] and (s["first"] or s["last"])), key=lambda s: (s["last"], s["first"]))
    cem = [CEMETERY_HEADERS] + [[s["first"], s["last"], fam_name.get(s["guid"], s.get("household") or ""), s["age"],
                                 s["aspiration"], s["ltw"], s["career"], s["partner"]] for s in dead]
    return [(data["name"], rows, PLEASANT_WIDTHS), ("Cemetery", cem, CEMETERY_WIDTHS)]


def export_rows(data):
    n, goals, journal = data["notes"], data.get("goals", {}), data.get("journal", {})
    played = ((data.get("rotation") or {}).get("fams") or {})
    auto_pos = {f: i + 1 for i, f in enumerate((data.get("rotation") or {}).get("order") or [])}
    sims = {s["guid"]: s for s in data["sims"] if not s.get("species")}   # pets aren't rows in the spreadsheet
    legacy = legacy_roles(sims, (data.get("prefs") or {}).get("legacy_founder"), n)
    rows = [HEADERS]

    def notes_text(subject):
        entries = sorted(journal.get(subject, []), key=lambda e: e["created"])
        return " | ".join(e["text"].replace("\n", " ") for e in entries)

    # households in rotation order, like the tracker's table
    fams = sorted(data["families"], key=lambda f: auto_pos.get(f["id"], 10 ** 9))
    for fam in fams:
        if not fam["household"]:
            continue
        members = [sims[g] for g in fam["members"] if g in sims and not sims[g]["dead"]]
        if not members:
            continue
        fam_notes = notes_text("family:%d" % fam["id"])
        for k, s in enumerate(members):
            sim_notes = notes_text(s["guid"])
            if k == 0 and fam_notes:
                sim_notes = "Household: " + fam_notes + (" | " + sim_notes if sim_notes else "")
            g = goals.get(s["guid"])
            rows.append([
                auto_pos.get(fam["id"], "") if k == 0 else "", fam["name"].upper() if k == 0 else "",
                s["last"], s["first"], legacy.get(s["guid"], ("", ""))[0], s["age"], s["zodiac"], s["aspiration"],
                s.get("asp2") or "", s["ltw"], s["career"], s["level"] if s["level"] != "" else "",
                s["job"], s["hobby"], fam["funds"] if k == 0 else "",
                legacy.get(s["guid"], ("", ""))[1], s["partner"], sim_notes,
                "; ".join(x["title"] + (" (achieved)" if x["achieved_at"] else "") for x in g) if g else "",
                s.get("asp_points") or "",
                time.strftime("%d %b %Y %H:%M", time.localtime(played[str(fam["id"])]["last"]))
                if k == 0 and (played.get(str(fam["id"])) or {}).get("last") else "",
                ", ".join(s.get("turn_ons") or []), ", ".join(s.get("turn_offs") or []),
                ", ".join(f"{b} ({lvl.lower()})" for b, lvl in sorted((s.get("badges") or {}).items())),
                s.get("grade") or "", college_text(s), perf_word(s.get("performance")) if s.get("career") else "",
                (s.get("family_friends", "") if k == 0 else ""), s.get("attracted_to") or "", top_interests(s),
                s.get("fitness", ""), s.get("reputation", ""), s.get("influence", ""), hidden_text(s),
                ", ".join(s.get("learned") or []),
            ])
        rows.append([])
    # leave out columns nobody has (Role and Generation need a legacy founder; 2nd Asp, turn-ons and badges need packs)
    drop = [k for k, h in enumerate(HEADERS) if h in OPTIONAL_COLS and not any(len(r) > k and r[k] not in ("", None) for r in rows[1:])]
    if drop:
        rows = [[v for k, v in enumerate(r) if k not in drop] for r in rows]
    return rows


def options():
    careers = sorted({sims2data.CAREER_ALIASES.get(c["name"], c["name"]) for c in sims2data.CAREERS.values()
                      if c.get("titles") and not any(x in c.get("object", "") for x in ("School", "Pet", "Owned Business"))})
    aspirations = [a for a in sims2data.ASPIRATIONS.values() if a != "Power"]
    return {"careers": careers, "aspirations": aspirations, "ages": AGE_ORDER, "rules": RULES,
            "career_reqs": career_requirements(), "skills": [k for k, _ in sims2data.SKILLS]}


def career_requirements():
    """Career GUID -> {"levels": n, "titles": [...], "req": {skill or "friends": [needed at level 0..10]}}.
    Only lists that never go down are kept (a few packs store odd values)."""
    out = {}
    for guid, c in sims2data.CAREERS.items():
        req = {k: v for k, v in (c.get("req") or {}).items()
               if len(v) == 11 and all(b >= a for a, b in zip(v[1:], v[2:]))}
        if c.get("titles"):
            out[guid] = {"levels": len(c["titles"]), "titles": c["titles"], "req": req,
                         "name": sims2data.CAREER_ALIASES.get(c["name"], c["name"]), "object": c.get("object", ""),
                         "job": c.get("job") or {}}
            if c.get("texts"):
                out[guid]["texts"] = c["texts"]   # pet careers: the game's text for each level names the next command
    return out


DESKTOP_GUID = "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}"
PROGRAMS_GUID = "{A77F5D77-2E2B-44C3-A6A2-ABA601054A51}"   # Start menu > Programs


def make_shortcuts():
    """Desktop and Start-menu shortcuts to Sims 2 Tracker.exe (portable app only).
    Returns the folders they were put in."""
    import subprocess
    exe = os.path.join(os.path.dirname(HERE), "Sims 2 Tracker.exe")
    if not PORTABLE or not os.path.exists(exe):
        raise ValueError("Shortcuts can only be made from the Sims 2 Tracker app.")
    made = []
    for guid in (DESKTOP_GUID, PROGRAMS_GUID):
        folder = discovery._known_folder(guid)
        if not folder or not os.path.isdir(folder):
            continue
        q = lambda v: "'" + str(v).replace("'", "''") + "'"   # PowerShell single-quoted string
        lnk = os.path.join(folder, "Sims 2 Tracker.lnk")
        script = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({q(lnk)});$s.TargetPath={q(exe)};"
                  f"$s.WorkingDirectory={q(os.path.dirname(exe))};$s.IconLocation={q(exe + ',0')};"
                  f"$s.Description='Sims 2 Tracker';$s.Save()")
        r = subprocess.run([discovery.POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script],
                           capture_output=True, timeout=30, creationflags=0x08000000)  # no console window
        if r.returncode == 0 and os.path.exists(lnk):
            made.append(folder)
    if not made:
        raise ValueError("Windows didn't let the tracker make shortcuts.")
    return made


_dialog_lock = threading.Lock()


def pick_folder(title="Choose your Sims 2 folder (the one with a Neighborhoods folder inside).", new_folder=False):
    """Windows' own folder picker, shown on top of the tracker window. Returns a path or None.
    (Uses Windows directly, so the app doesn't need to carry a separate window toolkit.)"""
    if os.name != "nt" or not _dialog_lock.acquire(blocking=False):
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class BROWSEINFO(ctypes.Structure):
            _fields_ = [("hwndOwner", wintypes.HWND), ("pidlRoot", ctypes.c_void_p), ("pszDisplayName", wintypes.LPWSTR),
                        ("lpszTitle", wintypes.LPCWSTR), ("ulFlags", wintypes.UINT), ("lpfn", ctypes.c_void_p),
                        ("lParam", wintypes.LPARAM), ("iImage", ctypes.c_int)]
        ole32, shell32, user32 = ctypes.WinDLL("ole32"), ctypes.WinDLL("shell32"), ctypes.WinDLL("user32")
        shell32.SHBrowseForFolderW.restype = ctypes.c_void_p
        shell32.SHBrowseForFolderW.argtypes = (ctypes.POINTER(BROWSEINFO),)
        shell32.SHGetPathFromIDListW.argtypes = (ctypes.c_void_p, wintypes.LPWSTR)
        ole32.CoTaskMemFree.argtypes = (ctypes.c_void_p,)
        user32.GetForegroundWindow.restype = wintypes.HWND
        ole32.OleInitialize(None)
        try:
            name = ctypes.create_unicode_buffer(260)
            info = BROWSEINFO(user32.GetForegroundWindow(), None, ctypes.cast(name, wintypes.LPWSTR),
                              title, 0x0001 | 0x0040 | (0 if new_folder else 0x0200), None, 0, 0)  # folders only, resizable
            pidl = shell32.SHBrowseForFolderW(ctypes.byref(info))
            if not pidl:
                return None
            path = ctypes.create_unicode_buffer(1024)
            ok = shell32.SHGetPathFromIDListW(pidl, path)
            ole32.CoTaskMemFree(pidl)
            return path.value if ok and path.value else None
        finally:
            ole32.OleUninitialize()
    finally:
        _dialog_lock.release()


def pick_file(title="Choose the update you downloaded (a .package, .zip, .rar or .7z file)",
              filt="Mods (*.package, *.zip, *.rar, *.7z)\0*.package;*.zip;*.rar;*.7z\0\0"):
    """Windows' own file picker, shown on top of the tracker window. Returns a path or None."""
    if os.name != "nt" or not _dialog_lock.acquire(blocking=False):
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class OPENFILENAMEW(ctypes.Structure):
            _fields_ = [("lStructSize", wintypes.DWORD), ("hwndOwner", wintypes.HWND), ("hInstance", wintypes.HINSTANCE),
                        ("lpstrFilter", wintypes.LPCWSTR), ("lpstrCustomFilter", wintypes.LPWSTR), ("nMaxCustFilter", wintypes.DWORD),
                        ("nFilterIndex", wintypes.DWORD), ("lpstrFile", wintypes.LPWSTR), ("nMaxFile", wintypes.DWORD),
                        ("lpstrFileTitle", wintypes.LPWSTR), ("nMaxFileTitle", wintypes.DWORD), ("lpstrInitialDir", wintypes.LPCWSTR),
                        ("lpstrTitle", wintypes.LPCWSTR), ("Flags", wintypes.DWORD), ("nFileOffset", wintypes.WORD),
                        ("nFileExtension", wintypes.WORD), ("lpstrDefExt", wintypes.LPCWSTR), ("lCustData", wintypes.LPARAM),
                        ("lpfnHook", ctypes.c_void_p), ("lpTemplateName", wintypes.LPCWSTR), ("pvReserved", ctypes.c_void_p),
                        ("dwReserved", wintypes.DWORD), ("FlagsEx", wintypes.DWORD)]
        comdlg, user32 = ctypes.WinDLL("comdlg32"), ctypes.WinDLL("user32")
        user32.GetForegroundWindow.restype = wintypes.HWND
        comdlg.GetOpenFileNameW.argtypes, comdlg.GetOpenFileNameW.restype = [ctypes.POINTER(OPENFILENAMEW)], wintypes.BOOL
        buf = ctypes.create_unicode_buffer(1024)
        start = discovery.windows_downloads()   # (moved or not: the one lookup Studio uses too)
        ofn = OPENFILENAMEW(ctypes.sizeof(OPENFILENAMEW), user32.GetForegroundWindow(), None, filt, None, 0, 1,
                            ctypes.cast(buf, wintypes.LPWSTR), 1024,   # (plan 201: a buffer itself is refused here)
                            None, 0, start if os.path.isdir(start) else None, title, 0x00001000 | 0x00000800 | 0x00080000 | 0x00000008,
                            0, 0, None, 0, None, None, None, 0, 0)   # file must exist, path must exist, Explorer style, keep folder
        return buf.value if comdlg.GetOpenFileNameW(ctypes.byref(ofn)) and buf.value else None
    finally:
        _dialog_lock.release()


# ---------------------------------------------------------------- HTTP
class App:
    """Everything one tracker server works with: its database, save watcher and phone view, and the jobs and
    caches its requests share. Each Server has its own (Server.app), so nothing is kept in module or class
    variables, and the tests build their own."""

    def __init__(self, store, watcher, phone=None, server=None):
        self.store, self.watcher, self.phone, self.server = store, watcher, phone, server
        self.planner, self.planner_lock, self.planner_used = None, threading.Lock(), 0.0   # Baby Planner 3D faces
        self.look_jobs, self.look_lock = {}, threading.Lock()   # hood -> working out how alike its Sims' faces are (face3d.Lookalikes)
        # How far slow requests have got, for the page's progress bars while it waits for them:
        # key (e.g. "cc:1~N001", "mts:1", "update") -> {"pct": 0-100 or None when it can't be known, "text"}.
        self.progress = {}
        self.parts, self.cc_lock = None, threading.Lock()   # the game's hair and clothes, for the custom content check
        notices.listen(notices.GAME_FOLDER, self._game_folder_changed, "App: game caches")   # (phase 5.4)
        notices.listen(notices.LIVE, self._live_changed, "App: last visit")
        healthline.listen()   # (phase 5.7) Downloads changed since its last check
        self.cc_done = {}   # hood -> (time.monotonic() when it finished, result): handed to a page that asked while it ran
        # Game stability (stability.py): the last answer per game folder (shown again while the game runs, so nothing
        # is read then), crash reports read once each by (path, size, modified time), and what arrived in Downloads
        # before each crash, worked out once.
        self.stab_mem = None
        self.stab_last, self.stab_reports, self.stab_added, self.stab_lock = {}, {}, {}, threading.Lock()
        self.game_has = {}   # which behaviours the game has itself, asked for an object error (_game_has)
        self.stab_visit = {}   # (Phase 5, P15) (game folder id, crash file) -> the Live link visit it ended, or None
        self.preplay, self.preplay_lock = {}, threading.Lock()   # (phase 4c) game folder id -> its check before play
        self.quitting, self.quit_lock = False, threading.Lock()   # request_quit: closing once nothing is busy
        self.must_close = False   # closing for an update: a reopened window doesn't call it off
        self.ccjobs, self.ccjob_lock = {}, threading.Lock()   # game folder (instance id) -> its latest full check
        self.map_jobs, self.map_lock = {}, threading.Lock()   # hood -> [backups read, backups to read] for the map's history
        self.packs_cache, self.space_cache = (0, None), (0.0, None)
        # changes to each game's Downloads folder, only on the player's click (see modchanges.py)
        self.changes = modchanges.Changes(watcher.data_dir, game_open=game_open_now) if watcher is not None else None
        # installing / updating / undoing TS2 Extender, only on the owner's click (see modinstall.py)
        self.modinstall = (modinstall.Installer(watcher.data_dir, game_open=game_open_now)
                           if watcher is not None else None)   # the game is asked about again right before a change
        self.mods_lock = threading.Lock()
        self.live_hoods = {}   # hood -> (save stamp, stored neighborhood): live data from the game is matched to it
        self.live_seen = None   # (Phase 5, P11) (time.time(), view): the Live link's latest reading, for the phone view
        # hood -> the household's last time on a lot, as Live last saw it (for Today's "Last time on the lot", 7.53);
        # kept in the tracker's own data since 7.56 (note_visit)
        try:
            got = store.setting("last_visits", {}) if store is not None else {}
        except Exception:  # noqa: BLE001
            got = {}
        self.last_visit = {k: v for k, v in got.items() if isinstance(v, dict) and isinstance(v.get("until"), (int, float))
                           and time.time() - v["until"] < 86400} if isinstance(got, dict) else {}   # (a day: Today shows 12 hours)
        self._visits_saved, self.live_lock = 0.0, threading.Lock()
        self.challenge_hoods = {}   # hood -> ((save stamp, last game event), (sims, families, History rows)) for challenges
        self.client_logged = [0, time.time()]   # page errors written to the log this hour (at most 100)
        self.cache_lock = threading.Lock()
        self.old_copies_job = None   # (plan 148) {"hood", "stop"} while that's going on: Stop sets "stop"
        self.old_copies_lock = threading.Lock()   # reading old copies of a neighbourhood (one work folder)   # the two above: one request reads a neighbourhood, others wait for it (S5)
        # where custom content came from, and update downloads (only when the player asks; see ccsources.py)
        self.sources = ccsources.Sources(watcher.data_dir) if watcher is not None else None
        self.updates, self.update_lock = {}, threading.Lock()   # game folder -> its update job
        # mods kept for good, and backups of each game's mod list (see modarchive.py)
        self.archive = modarchive.Archive(watcher.data_dir) if watcher is not None else None
        self.backups = modarchive.Backups(watcher.data_dir) if watcher is not None else None
        self.backup_jobs = {}   # game folder -> a backup being made
        self.mods_jobs = {}     # game folder -> the put aside or Undo running now ({"stop"}), one at a time

    def _folders_of(self, program):
        """(phase 4c) The game folder (install) a running program belongs to, and the tracker's game folders it plays."""
        root = stability.game_root(program) if program else None
        if not root:
            return None, []
        key = os.path.normcase(os.path.realpath(root))
        mine = []
        for inst in self.store.instances():
            own = face3d.install_for(inst["path"])
            if own and os.path.normcase(os.path.realpath(own)) == key:
                mine.append(inst)
        return root, mine

    def before_play(self, program, start=None):
        """(phase 4c item 5) The game has just started: for each game folder it plays, check only what's new in
        Downloads since the last good session (playcheck.check), so the page can warn while the game loads. Nothing
        is checked before the first good session is known."""
        root, mine = self._folders_of(program)
        good = playcheck.last_good(self.store, root) if root else None
        for inst in mine:
            if not good:
                continue
            got = playcheck.check(discovery.downloads_of(inst["path"]), good["start"], memory_peak(self.store, root, start),
                                  gamegate.material_detail(inst["path"]))
            got.update(instance=inst["id"], at=round(time.time()))
            with self.preplay_lock:
                self.preplay[inst["id"]] = got
            if got["risky"]:
                log.info("Check before play: %d new package%s since the last good session, worth a look.", got["count"],
                         "" if got["count"] == 1 else "s")

    def after_play(self, start, program, end):
        """(phase 4c) The game closed: the session is kept as the last good one if it left no crash."""
        root, mine = self._folders_of(program)
        if not root:
            return
        legacy = gamemods.install_kind(root).startswith("legacy")
        if playcheck.note_session_end(self.store, root, [i["path"] for i in mine], start, end, legacy):
            with self.preplay_lock:   # a good session: its warning (if any) is answered
                for inst in mine:
                    self.preplay.pop(inst["id"], None)

    def preplay_warnings(self):
        """The checks before play that found something, for the page (it says each once until it's dismissed)."""
        with self.preplay_lock:
            return [dict(v) for v in self.preplay.values() if v.get("risky")]

    def _game_folder_changed(self, info):
        """(phase 5.4) A game folder was added, removed or chosen for a save folder, a watched folder was turned on or
        off, or TS2 Extender changed: everything that remembers the list of games looks again, and the custom content
        check's list of the game's hair and clothes is looked at again on its next use (it waited up to 10 minutes)."""
        forget_game_caches(self)
        parts = self.parts
        if parts is not None:
            parts._checked = 0.0

    def _live_changed(self, info):
        """(phase 5.4) When a lot visit ends, its last reading is kept at once for Today's "Last time on the lot" (while
        it goes on it's written at most once a minute, so closing the tracker straight after could lose the end)."""
        if info.get("event") != "ended" or not self.last_visit:
            return
        try:
            self.store.set_setting("last_visits", self.last_visit)
            self._visits_saved = time.time()
        except Exception:  # noqa: BLE001
            log_once("last visits", "Couldn't keep the last time on the lot")

    def live_view(self):
        """Live data from the game (tracker bridge 2, see live.py) while a lot is loaded, or None. Also tells the
        bridge how often to read and which household's Sims to keep first (want.txt in its own folder), and keeps
        the latest reading of the visit for Today's "Last time on the lot". Asked by the page every 2 s while it's
        open, and by the watcher every 10 s while the game runs, so want.txt is right with no page open (audit 7.56:
        playing full screen hid the page, and the Live link kept the last household's list)."""
        with self.live_lock:
            view = self._live_view()
            self._live_session(view)
            self.live_seen = (time.time(), view)
            return view

    def _live_session(self, view):
        """(phase 5.4) A Live link session is a lot visit: it starts when a lot is loaded and ends when it's left (or
        the game closes). Each start and end is a change notice."""
        now = (view.get("hood"), (view.get("household") or {}).get("id"), view.get("lot"), view.get("lot_since")) if view else None
        was = getattr(self, "_live_now", None)
        if now == was:
            return
        self._live_now = now
        if was is not None:
            notices.notify(notices.LIVE, event="ended", hood=was[0], household=was[1], lot=was[2])
        if now is not None:
            notices.notify(notices.LIVE, event="started", hood=now[0], household=now[1], lot=now[2])

    def _live_view(self):
        for inst in self.store.instances():
            if not inst["enabled"] or inst["hidden"] or not inst["available"]:
                continue
            try:
                snap = live.read(inst["path"])
            except Exception:  # noqa: BLE001  (one game's odd live.json mustn't stop Live for the others: audit 7.56)
                log_once("live read " + inst["path"], "Couldn't read the Live link's file in %s", inst["path"])
                continue
            if not snap or not snap["fresh"] or snap["where"] != "lot" or not snap["sims"]:
                continue
            view = live.for_hood(snap, inst["id"], self.live_hood,
                                 lambda code, i=inst["id"]: self.watcher.hood_key_for(i, code))
            view["restart"] = bridge.needs_restart(inst["path"], snap.get("bridge"))
            # when this lot was loaded (real time), for the turn timer (7.49)
            view["lot_since"] = next((e["t"] for e in reversed(bridge.read_sessions(inst["path"])) if e.get("event") == "lot_loaded"), None)
            if view["hood"] and view.get("household"):   # the latest reading of this visit, for Today once it's over
                self.note_visit(view["hood"], {
                    "household": view["household"], "lot": view.get("lot"), "since": view["lot_since"],
                    "until": snap["seen"], "days": view.get("days_since_save"), "funds": view.get("funds"),
                    "changes": view.get("changes") or {}})
            if view["hood"]:
                try:
                    h = self.live_hood(view["hood"])
                    # the bridge slows down by itself on a big lot: want.txt keeps its pace (audit EX7), at most 15 s
                    # like the bridge since Live link 18. (No relationship pairs since Live link 16.)
                    live.write_want(inst["path"], [], every=min(15 if (snap.get("bridge") or 0) >= 18 else 25, max(2, snap.get("every") or 3)),
                                    keep=live.want_keep(view, h), family=(view.get("household") or {}).get("id"))
                except OSError:
                    log_once("want.txt", "Couldn't write the bridge's want.txt")
            return view
        return None

    def note_visit(self, hood, visit):
        """The household's latest time on a lot (Today's "Last time on the lot", 7.53). Kept in the tracker's own data
        since 7.56, so it's still there after the tracker restarts: written when the visit changes, and at most once
        a minute while it goes on."""
        old = self.last_visit.get(hood)
        now = time.time()
        self.last_visit = {**{k: v for k, v in self.last_visit.items() if now - (v.get("until") or 0) < 86400}, hood: visit}   # (a new dict: a page reading it never sees one half changed)
        same = old and old.get("household") == visit.get("household") and old.get("since") == visit.get("since")
        if same and time.time() - self._visits_saved < 60:
            return
        self._visits_saved = time.time()
        try:
            self.store.set_setting("last_visits", self.last_visit)
        except Exception:  # noqa: BLE001
            log_once("last visits", "Couldn't keep the last time on the lot")

    def live_hood(self, key):
        """The stored neighbourhood, for matching live data to its Sims (kept until the game saves it again)."""
        stamp = self.store.stamp(key)
        with self.cache_lock:
            got = self.live_hoods.get(key)
            if not got or got[0] != stamp:
                h = self.store.hood(key)
                got = (stamp, {k: h[k] for k in ("sims", "families", "lots", "rels")} if h else None)
                self.live_hoods[key] = got
        return got[1]

    def game_open(self, fresh=False):
        """Is The Sims 2 running? The watcher's flag (it looks every 10 s), or with fresh=True the flag or else a fresh
        look now (game_open_now), for a change that mustn't start while the game runs."""
        return self.watcher.game_running or (fresh and game_open_now())

    def recover_writes(self, game_open=None):
        """Finish or undo a custom content move or a TS2 Extender change a crash cut short (their journals). Run in
        the background once the tracker is serving, and again each time the game closes; never while it's open."""
        game_open = game_open or game_open_now
        if game_open():
            return
        if self.modinstall is not None:
            with self.mods_lock:
                try:
                    for m in self.modinstall.recover():
                        log.info(m)
                except Exception:  # noqa: BLE001
                    log.exception("Couldn't check for an interrupted TS2 Extender change")
        if self.changes is not None:
            for inst in self.store.instances():
                try:
                    done = self.changes.recover(inst["id"])
                    if done:
                        log.warning("Custom content: finished putting aside %s after a crash", done)
                except Exception:  # noqa: BLE001 - one game folder's damaged record never keeps the others waiting
                    log.exception("Couldn't finish an interrupted custom content change")


class Server(ThreadingHTTPServer):
    """Claims the port exclusively, so a second copy can't start alongside."""
    allow_reuse_address = False
    daemon_threads = True

    def __init__(self, address, handler, app=None):
        self.app = app   # set before serving (main() makes it once the port is claimed)
        super().__init__(address, handler)

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):  # Windows
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        """A window that closed mid-request is normal; anything else goes to tracker.log."""
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError, socket.timeout)):
            return
        log.exception("Request from %s failed", client_address)


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
}
MAX_BODY = 200_000
BOOK_BODY = 1_500_000   # (Phase 7) a family story book's words, every Sim's milestones and memories
SCRIPT_RE = re.compile(rb"<script>(.*?)</script>", re.S)
_page_cache = {}   # "both": (file stamp, body, policy), see _cached_page
RESTARTING = "Restarting for the update. Try again in a moment."


def show_in_explorer(path):
    """Open File Explorer with this file picked out."""
    import subprocess
    subprocess.Popen([os.path.join(discovery.WINDOWS, "explorer.exe"), "/select,", os.path.normpath(path)])


def csp_for(body):
    """The Content-Security-Policy for a page: scripts may only run if they are exactly one of the
    page's own script blocks (their SHA-256 is in the policy)."""
    # The browser hashes the script text as it reads it, with Windows line endings turned into \n.
    hashes = " ".join("'sha256-%s'" % base64.b64encode(hashlib.sha256(s.replace(b"\r\n", b"\n").replace(b"\r", b"\n")).digest()).decode()
                      for s in SCRIPT_RE.findall(body))
    return ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            f"script-src 'self' {hashes}; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
            "form-action 'none'; object-src 'none'")


_phone_cache = {}
PHONE_LIVE_FRESH = 30   # (Phase 5, P11) seconds a Live link reading counts as "now" on the phone (read every 10 s while playing)


def phone_extras(app, hood):
    """(Phase 5, P11, P12, P17) What the phone view shows beside a neighbourhood, all of it what this PC already knows and
    shows (nothing is read from the game for the phone): "backup", when it was last backed up; "crash", Today's card
    (a game crash in the last week not yet looked at on the PC: when, and where if known); and while the game is
    played on one of its lots, "live", the Live link's latest reading: the household, lot and game clock, and each
    Sim there with their mood and needs (Live's panel)."""
    out = {"backup": None, "crash": None, "live": None}
    bks = savebackup.list_backups(app.watcher.data_dir, hood)
    if bks:
        out["backup"] = bks[0]["made"]
    try:
        inst = int(hood.split("~", 1)[0])
    except ValueError:
        inst = None
    if inst is not None:
        kept = app.stab_last.get(inst) or app.store.setting(f"stability_last:{inst}") or {}
        c = kept.get("last") if isinstance(kept, dict) else None
        if isinstance(c, dict) and isinstance(c.get("t"), (int, float)) and c["t"] >= time.time() - 7 * 86400 \
                and c.get("file") != app.store.setting(f"stability_seen:{inst}"):
            out["crash"] = {"t": c["t"], "where": c.get("where"), "ran": c.get("ran")}
    seen = app.live_seen
    view = seen[1] if seen and app.watcher.game_running and time.time() - seen[0] < PHONE_LIVE_FRESH else None
    if view and view.get("hood") == hood and view.get("sims"):
        saved = {s["guid"]: s for s in (app.live_hood(hood) or {}).get("sims", [])}
        sims = [{"name": f"{saved.get(g, {}).get('first', '')} {saved.get(g, {}).get('last', '')}".strip() or "A Sim",
                 "visitor": bool(x.get("visitor")), "mood": x.get("mood"), "needs": x.get("needs") or {}}
                for g, x in view["sims"].items()]
        sims.sort(key=lambda s: (s["visitor"], s["name"]))
        clock = view.get("clock") or {}
        out["live"] = {"household": (view.get("household") or {}).get("name"), "lot": view.get("lot"),
                       "clock": clock.get("text"), "paused": bool(clock.get("paused")), "sims": sims}
    return out


def phone_page():
    """phone.html and its script policy (the same rule as the PC page)."""
    return _cached_page(_phone_cache, "phone.html")


def _cached_page(cache, name):
    """A page file and its script policy, read again when the file changes. Once an update is installed the app
    folder holds the new version while this one is still closing, so this one keeps serving the page it came with
    (audit LN1). Body and policy are swapped in one step, so a request never gets one of each."""
    got = cache.get("both")
    if got and UPDATER.state.get("installed"):
        return got[1], got[2]
    key = pagefiles.stamp(HERE, name)   # (8.31: index.html and the parts it includes, page/)
    if not got or got[0] != key:
        body = pagefiles.page_bytes(HERE, name)
        got = (key, body, csp_for(body))
        cache["both"] = got
    return got[1], got[2]


_served = {"page": False}
STUDIO = None   # the Studio module once it's switched on (main(): --studio); see studio/studio_server.py


class BadInput(ValueError):
    """A request the tracker refuses (400) that isn't worth logging."""


def _no_constants(name):
    raise BadInput(f"{name} isn't a number the tracker accepts")


def page():
    """index.html and its Content-Security-Policy, so text from a save file can never run as
    script, even if a name slipped through unescaped somewhere."""
    return _cached_page(_page_cache, "index.html")


class Handler(BaseHTTPRequestHandler):
    app = property(lambda self: self.server.app)
    store = property(lambda self: self.server.app.store)
    watcher = property(lambda self: self.server.app.watcher)
    protocol_version = "HTTP/1.1"
    timeout = 30                      # a connection that sends nothing for 30 s is closed
    server_version = "Sims2Tracker"   # don't announce the Python version
    sys_version = ""

    def log_message(self, fmt, *args):  # keep quiet; errors go to tracker.log
        pass

    def handle_one_request(self):
        # one connection carries many requests: a neighbourhood one request didn't know mustn't turn the next
        # request's refusals into "no such neighbourhood" (audit 20 Dec)
        self._unknown_hood = self._reading_body = False
        super().handle_one_request()

    DRAIN_MAX = 1 << 20

    def _drain_body(self):
        """(Phase 7, 20 Dec 2026) Read and throw away a refused request's body (up to DRAIN_MAX, never a chunked one)
        before the connection closes: closed with it unread, Windows resets the connection, and the refusal can be
        lost before the page reads it. Never used as a request: the connection still closes after the reply."""
        self._reading_body = False
        headers = getattr(self, "headers", None)
        if headers is None or "Transfer-Encoding" in headers:
            return
        try:
            left = int(headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            return
        if not 0 < left <= self.DRAIN_MAX:
            return
        try:
            self.connection.settimeout(2)
            while left > 0:
                got = self.rfile.read(min(left, 1 << 16))
                if not got:
                    break
                left -= len(got)
        except OSError:
            pass

    def send_error(self, code, message=None, explain=None):
        """Python's own error replies (unknown method, malformed request) as JSON with the usual
        safety headers, instead of a bare HTML page."""
        self.close_connection = True
        try:
            self._send(code, {"error": message or "bad request"})
        except Exception:  # noqa: BLE001 - the connection may already be gone
            pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if code == 400 and getattr(self, "_unknown_hood", False):   # the request named a neighborhood the tracker doesn't know
            code, body = 404, {"error": "no such neighbourhood"}   # the page knows this one
        if code == 400 and isinstance(body, dict) and str(body.get("error", "")).startswith("bad "):   # (8.35) the page points here
            log.warning("Refused %s %s: %s", getattr(self, "command", "?"), str(getattr(self, "path", "?")).split("?")[0], body["error"])
        if code >= 400 and getattr(self, "_reading_body", False):
            self.close_connection = True   # a reply before the whole body was read: don't reuse the connection
            self._drain_body()
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        extra = dict(extra or {})
        compressible = ctype.startswith(("application/json", "text/"))
        headers = getattr(self, "headers", None)   # missing when the request line itself was bad
        if compressible and len(body) > 2048 and headers and "gzip" in headers.get("Accept-Encoding", ""):
            body = gzip.compress(body, 5)
            extra["Content-Encoding"] = "gzip"
            extra["Vary"] = "Accept-Encoding"
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if "Cache-Control" not in extra:
            self.send_header("Cache-Control", "no-store")
        for k, v in {**SECURITY_HEADERS, **extra}.items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (ConnectionError, OSError):
            pass  # the window closed or reloaded mid-reply; nothing to do

    def _opening_the_page(self, path):
        """The tracker's window opening its page from the "Starting Sims 2 Tracker..." page, a file on disk: Edge
        counts that as coming from another site, so _trusted says no and the window showed "forbidden" (Edge 158,
        2026-12-03). Opening the page itself is allowed from anywhere, like following a link: only the page (no
        data), only as a whole window (navigate + document; it can't be framed, X-Frame-Options), and only by the
        tracker's own address (Host). Everything the page then asks for is checked by _trusted as before."""
        port = self.server.server_address[1]
        h = self.headers
        return (path in ("/", "/index.html") and h.get("Host", "") in {f"localhost:{port}", f"127.0.0.1:{port}"}
                and h.get("Sec-Fetch-Mode") == "navigate" and h.get("Sec-Fetch-Dest") == "document")

    def _trusted(self, write):
        """Only the tracker's own page may use it, so other websites you have open
        can't read your data or send it commands (Host check stops DNS rebinding;
        Origin and JSON-only POSTs stop cross-site requests)."""
        port = self.server.server_address[1]
        allowed = {f"localhost:{port}", f"127.0.0.1:{port}"}
        if self.headers.get("Host", "") not in allowed:
            return False
        # Browsers say where a request comes from. Another website (or another local app's page)
        # can't even trigger work here, e.g. by pointing a picture at /api/face3d/status.
        site = self.headers.get("Sec-Fetch-Site", "same-origin")
        # "none" is a typed address or a link from another app (a chat, an email): fine for the page itself, but a link
        # straight to /api/... could start work (a CC check, a download), so that has to come from the page (readiness)
        if site != "same-origin" and not (site == "none" and urlparse(self.path).path in ("/", "/index.html")):
            return False
        origin = self.headers.get("Origin")
        if origin and origin.split("://", 1)[-1] not in allowed:
            return False
        if write and self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            return False
        return True

    def _hood(self, raw):
        """The neighbourhood key in a request, or None if the tracker doesn't know it (the reply is then 404)."""
        key = unquote(raw) if isinstance(raw, str) else ""
        if not HOOD_KEY_RE.fullmatch(key) or self.store.stamp(key) is None:
            self._unknown_hood = True
            return None
        return key

    # ---------- Baby Planner 3D faces (read-only; see face3d.py) ----------
    def _get_planner(self):
        app = self.app
        with app.planner_lock:
            app.planner_used = time.time()
            if app.planner is None:
                app.planner = face3d.Planner(self.watcher.data_dir, self.watcher.game_started)
            return app.planner

    @staticmethod
    def _copy_of(hood_dir, kid):
        """First-Born mode: (character file, genes) of the child the next first baby copies, or None."""
        if not kid:
            return None
        f = face3d.character_file(hood_dir, kid["guid"])
        if not f:
            raise ValueError("The game hasn't saved a 3D face for %s yet." % (kid.get("first") or "their first child"))
        return f, dict(kid.get("genes") or {})

    def _online_only(self):
        """(7.67) {game folder id: [neighbourhood folders]} whose saves are stored online only, for Settings' Game folders."""
        out = {}
        for key, folder in sorted(dict(self.watcher.online_only).items()):
            out.setdefault(key.split("~", 1)[0], []).append(folder)
        return out

    def _playing(self):
        """Where the game is right now, from the tracker bridge (TS2 Extender), while the game runs: {"where", "since"}."""
        if not self.app.game_open():
            return None
        for inst in self.store.instances():
            live = bridge.read_live(inst["path"]) if inst["available"] else None
            if live and live["fresh"] and live["where"] in ("hood", "lot"):
                return {"where": live["where"], "since": live["seen"], "instance": inst["id"], "ext": live["ext"]}
        return None

    # ---------- challenges (challenges.py) ----------
    def _challenge_ctx(self, hood, _again=False):
        """What challenge scoring reads; read again only when its save changes or the game sends an event."""
        prefs = self.store.hood_prefs(hood)   # events arrive between saves; the off-screen switch changes what's scored
        stamp = (self.store.stamp(hood), self.store.last_game_event(hood), prefs.get("offscreen_seen"), prefs.get("offscreen_changes"))
        with self.app.cache_lock:
            got = self.app.challenge_hoods.get(hood)
            if not got or got[0] != stamp:
                h = self.store.hood(hood)
                got = (stamp, ({s["guid"]: s for s in h["sims"]}, h["families"], self.store.challenge_rows(hood)))
                self.app.challenge_hoods[hood] = got
        sims, fams, rows = got[1]
        inst = next((i for i in self.store.instances() if hood.startswith(f"{i['id']}~")), None)
        loads = []
        if inst and inst["available"]:
            loads = bridge.lot_visits(bridge.read_sessions(inst["path"]), self.watcher.code_of(hood))
        ctx = challenges.Ctx(sims=sims, changes=rows, families=fams, notes=self.store.notes(hood), packs=0, now=time.time(),
                             plays=self.store.plays_of(hood), loads=loads, away=self.store.away_saves(hood) if loads else [])
        if loads and not _again:
            new = challenges.reload_rows(ctx, self.store.stamp(hood))   # kept for good: the bridge trims its file
            if new and self.store.add_game_events(hood, new):
                return self._challenge_ctx(hood, _again=True)
        return ctx

    def _pack_count(self):
        """Expansion packs installed (the most in any one game install): Advanced Legacy's money step."""
        return max([sum(1 for p in i["packs"] if str(p).startswith("EP")) for i in self._packs()] or [0])

    def _challenges(self, hood):
        """GET /api/challenges/<hood>: every challenge with its score. Keeps the most family friends held at once."""
        ctx = self._challenge_ctx(hood)
        names = {f["id"]: f["name"] for f in ctx.families}
        packs = None
        out = []
        for r in self.store.challenges(hood):
            try:
                data = challenges.validate(json.loads(r["data"]))
                up = challenges.validate(challenges.upgrade(json.loads(json.dumps(data))))
                if up != data:   # v6.76's hand-kept Shrink / reload items now come from the game: saved once
                    data = self._challenge_keep(hood, r["id"], up) or up
                if challenges.wants_friends_max(data):
                    now = challenges.friends_now(ctx, data["fam"])
                    if not data["friends_max"] or now > data["friends_max"]["n"]:
                        data["friends_max"] = {"n": now, "since": time.time()}
                        data = self._challenge_keep(hood, r["id"], data) or data
                if any(i["opts"].get("per_pack") for i in data["items"]):   # (found even with a number typed: the page shows it)
                    packs = self._pack_count() if packs is None else packs
                ctx.packs = data["packs"] if data["packs"] is not None else (packs or 0)
                if data["ended"] is not None and data["frozen"] is None:   # finished: its awards are kept as they were
                    data["frozen"] = challenges.freeze(ctx, data)
                    data = self._challenge_keep(hood, r["id"], data) or data
                sc = challenges.score(ctx, data)
            except (ValueError, KeyError, TypeError):
                log.exception("challenge %s in %s can't be scored", r["id"], hood)
                data, sc = None, None
            out.append({"id": r["id"], "fam_id": r["fam_id"], "family": names.get(r["fam_id"], ""), "ended": r["ended"],
                        "created": r["created"], "data": data, "score": sc})
        return {"challenges": out, "packs_found": packs, "presets": challenges.PRESET_NAMES, "rules_url": challenges.RULES_URL,
                "kinds": {k: {"label": v["label"], "auto": v["auto"], "opts": v["opts"]} for k, v in challenges.KINDS.items()}}

    def _challenge_keep(self, hood, cid, data):
        """Save what the GET worked out (upgraded items, the most family friends, the frozen result) onto the
        challenge as it's stored now, in one step: a goal the save reading marked met, or an edit saved, since it
        was read isn't lost (Part 9). Returns the data saved, or None if the challenge has gone."""
        def change(cur, ended):
            cur = challenges.validate(challenges.upgrade(challenges.validate(cur)))
            fm = data.get("friends_max")
            if fm and (not cur["friends_max"] or fm["n"] > cur["friends_max"]["n"]):
                cur["friends_max"] = fm
            if cur["frozen"] is None and data.get("frozen") is not None:   # the GET froze a finished one
                cur["frozen"] = data["frozen"]
            return cur
        return self.store.update_challenge(hood, cid, change)

    def _challenge_post(self, hood, body):
        """POST /api/challenges/<hood>: create, save, end or delete. (code, body)."""
        action = body.get("action")
        rows = {r["id"]: r for r in self.store.challenges(hood)}
        if action == "create":
            fam, founder = body.get("fam"), body.get("founder")
            ctx = self._challenge_ctx(hood)
            if not any(f["id"] == fam and f["household"] for f in ctx.families) or isinstance(fam, bool):
                return 400, {"error": "That household isn't in this neighbourhood."}
            if founder is not None and founder not in ctx.sims:
                return 400, {"error": "The founder isn't a Sim in this neighbourhood."}
            try:
                data = challenges.validate(challenges.new_challenge(fam, body.get("preset"), founder, time.time()))
            except ValueError as e:
                return 400, {"error": str(e)}
            if not self.store.start_challenge(hood, secrets.token_hex(4), fam, json.dumps(data)):
                return 409, {"error": "This household already has a challenge running. End it first.", "final": True}
            return 200, self._challenges(hood)
        cid = body.get("id")
        if action not in ("save", "end", "resume", "delete") or not isinstance(cid, str):
            return 400, {"error": "bad request"}
        r = rows.get(cid)
        if not r:
            return 404, {"error": "That challenge isn't there any more."}
        try:
            holder = json.loads(r["data"]).get("preset") == challenges.GOALS
        except (ValueError, AttributeError):
            holder = False
        if holder:   # (8.37) a household's goals aren't a challenge: they're changed on each Sim's page
            return 400, {"error": "Goals are changed on each Sim's page."}
        if action == "delete":
            self.store.delete_challenge(hood, cid)
        elif action == "end":
            self.store.end_challenge(hood, cid, time.time())
        elif action == "resume":
            try:
                why = self.store.resume_challenge(hood, cid)
            except ValueError as e:
                why = str(e)
            if why:
                return 409, {"error": why, "final": why == RUNNING_ALREADY}   # (994: asking again doesn't help)
        else:
            try:
                data = challenges.validate(body.get("data"))
            except ValueError as e:
                return 400, {"error": str(e)}
            if r["ended"] is not None:   # (410: the owner's choice, 25 Dec) its counts, ticks and confirmed points are locked with it
                return 409, {"error": "This challenge is finished. To change it, choose “Carry on with it” first", "final": True}
            if data["fam"] != r["fam_id"]:
                return 400, {"error": "A challenge stays with its household."}
            try:
                was = json.loads(r["data"]).get("founder")
            except (ValueError, AttributeError):
                was = None
            if data["founder"] not in (None, was) and data["founder"] not in self._challenge_ctx(hood).sims:
                return 400, {"error": "The founder isn't a Sim in this neighbourhood."}

            def change(cur, ended):
                """The page's edit onto the challenge as stored now (one step, Part 9): its end, frozen result and
                goals met stay the server's (the page's copy can be older than a save that met one)."""
                if ended is not None and cur:   # (228, 410) finished in another window meanwhile: it stays as it was
                    return challenges.validate(cur)
                new = dict(data, ended=ended, frozen=None)
                ids = {i["id"] for i in new["items"]}
                new["met"] = {k: v for k, v in ((cur or {}).get("met") or {}).items() if k in ids}
                kept = (cur or {}).get("friends_max")   # never lower the most family friends seen
                if isinstance(kept, dict) and (not new["friends_max"] or kept.get("n", 0) > new["friends_max"]["n"]):
                    new["friends_max"] = kept
                return challenges.validate(new)
            try:
                self.store.update_challenge(hood, cid, change)
            except ValueError as e:
                return 400, {"error": str(e)}
        return 200, self._challenges(hood)

    def _live(self):
        return self.app.live_view()

    def _first_born(self, hood=None, location=None):
        """The First-Born fix state for the install that plays this neighbourhood (or save location), with the mod
        files in its program folder ({"install": None} if there's no install)."""
        if hood is not None:
            hood_dir = self.watcher.hood_path(hood)
            location = discovery.user_dir_of(hood_dir) if hood_dir else None
        install = face3d.install_for(location)
        if not install:
            return {"install": None, "fix": None, "links": gamemods.LINKS}
        # two copies of this edition (the Legacy Collection from the EA app and Steam): which is played? The last
        # one that ran says; until one has, the note asks once
        copies = discovery.same_edition(location, discovery.cached_installs()) if location else []
        ask_copy = (len(copies) > 1 and not any(any(discovery.same_path(c, r) for c in copies) for r in self.store.last_runs())
                    and not any(discovery.same_path(c, self.store.setting("game_copy")) for c in copies))
        state = gamemods.scan(install, bool(self.store.setting(gamemods.setting_key(install), False)),
                              downloads_known=self._downloads_known(location))
        record = self.store.setting(gamemods.record_key(install))
        user_dir = location if location and os.path.isdir(location) else None
        br = bridge.status(user_dir)
        if br.get("installed"):
            br["silent"] = self._bridge_silent(user_dir, install)
        latest = self.store.setting("mods_latest")
        state.update(note=gamemods.note(state, record, (br.get("live") or {}).get("ext"), latest), record=record,
                     latest=latest, bridge=br, location=user_dir, fixes=gamemods.FIXES,
                     snoozed=(self.store.setting("mods_note_snooze", 0) or 0) > time.time(),
                     backups=[b for b in (self.app.modinstall.backups_list() if self.app.modinstall else [])
                              if state.get("tsbin") and discovery.same_path(b["game_root"], os.path.dirname(state["tsbin"]))],
                     interrupted=bool(self.app.modinstall and self.app.modinstall.pending()),
                     edition=gamemods.edition_name(install),
                     copies=[{"install": c, "name": gamemods.edition_name(c)} for c in copies] if ask_copy else [])
        return state

    def _bridge_silent(self, user_dir, install):
        """When the game last ran from this install without the Live link starting (no "game_started" line from it),
        or None. That's what an older TS2 Extender, or one that doesn't load, looks like (7.60: a friend's copy said
        1.0 and wasn't; nothing told them the Live link never ran). Only runs that started after the Live link was
        added, and at least 2 minutes ago (the game takes a while to load it)."""
        try:
            added = os.path.getmtime(bridge.script_path(user_dir))
        except OSError:
            return None
        runs = [s for s in self.store.game_runs_since(added + 5, install) if time.time() - s > 120]
        if not runs:
            return None
        last = runs[-1]
        started = [e.get("t") for e in bridge.read_sessions(user_dir) if e.get("event") == "game_started"]
        if any(isinstance(t, (int, float)) and t >= last - 60 for t in started):
            return None
        return last

    def _games_state(self):
        games = games_list(self.store)
        installs = discovery.cached_installs()
        locs = []
        for i in self.store.instances():
            cands = discovery.same_edition(i["path"], installs) or list(installs)
            if len(cands) > 1:   # "Game used for this folder" is only asked when there's a choice
                locs.append({"id": i["id"], "path": i["path"], "label": i.get("label"), "picked": self.store.setting(game_for_key(i["path"])),
                             "choices": [{"root": c, "name": gamemods.edition_name(c)} for c in cands]})
        return {"games": games, "locations": locs}

    def _games_action(self, body):
        """Add a copy of the game (Windows' folder picker only, like old saves you kept), remove one the owner added,
        or say which game plays a save folder. Never touches any game file."""
        action = body.get("action")
        if action == "add":
            chosen = pick_folder("Choose the folder The Sims 2 is installed in.") if body.get("dialog") is True else None
            if not chosen:
                return self._send(200, {"ok": False, "cancelled": True})
            root, why = discovery.game_from_folder(chosen)
            if not root:
                return self._send(400, {"error": f"Couldn't add this folder: {why}. Choose the folder The Sims 2 is installed in.", "final": True})
            if any(discovery.same_path(root, i) for i in discovery.cached_installs()):
                return self._send(200, {"ok": True, "already": True, "root": root, **self._games_state()})
            added = list(self.store.setting("game_folders", []) or [])
            self.store.set_setting("game_folders", added + [root])
            firststart.note_added(self.store, root)
            notices.notify(notices.GAME_FOLDER, why="game copy added")   # (phase 5.4: was forget_game_caches here; the App listens)
            log.info("Game folder added by the owner: %s", root)
            return self._send(200, {"ok": True, "root": root, **self._games_state()})
        if action == "remove":
            root = body.get("root")
            added = list(self.store.setting("game_folders", []) or [])
            keep = [p for p in added if not discovery.same_path(p, root) and not discovery.same_path(discovery.normalise_root(p) or p, root)]
            if not isinstance(root, str) or len(keep) == len(added):
                return self._send(400, {"error": "Only game folders you added can be removed."})
            self.store.set_setting("game_folders", keep)
            firststart.note_removed(self.store, root)
            notices.notify(notices.GAME_FOLDER, why="game copy removed")   # (phase 5.4: was forget_game_caches here; the App listens)
            log.info("Game folder removed from the list (no files touched): %s", root)
            return self._send(200, {"ok": True, **self._games_state()})
        if action == "for":
            loc, root = body.get("location"), body.get("root")
            inst = next((i for i in self.store.instances() if isinstance(loc, str) and discovery.same_path(i["path"], loc)), None)
            if not inst or (root is not None and not any(discovery.same_path(root, i) for i in discovery.cached_installs())):
                return self._send(400, {"error": "That game or folder wasn't found."})
            self.store.set_setting(game_for_key(inst["path"]), root)
            notices.notify(notices.GAME_FOLDER, why="game copy chosen")   # (phase 5.4: was forget_game_caches here; the App listens)
            return self._send(200, {"ok": True, **self._games_state()})
        return self._send(400, {"error": "bad request"})

    def _gamemods_action(self, body):
        """TS2 Extender: look up the latest version, get an install ready, do it, undo it, the bridge, "Not now".
        Everything that writes needs the game closed and is only ever the owner's click (see modinstall.py)."""
        hood, action = self._hood(str(body.get("hood") or "")), body.get("action")
        if action == "snooze":
            self.store.set_setting("mods_note_snooze", time.time() + 30 * 86400)
            return self._send(200, {"ok": True})
        if action == "copy":   # "Which copy do you play?" (two installs of one edition share a save folder)
            path = body.get("install")
            if not isinstance(path, str) or not any(discovery.same_path(path, i) for i in discovery.cached_installs()):
                return self._send(400, {"error": "That copy of the game wasn't found."})
            self.store.set_setting("game_copy", path)
            return self._send(200, {"ok": True})
        if not hood or action not in ("latest", "prepare", "apply", "undo", "undo_plan", "bridge", "finish", "leave", "show"):
            return self._send(400, {"error": "bad request"})
        state = self._first_born(hood)
        if not state.get("install") or not state.get("location"):
            return self._send(400, {"error": "No Sims 2 install was found on this PC for this neighbourhood."})
        mi = self.app.modinstall
        if action == "latest":
            try:
                latest = modinstall.latest_release()
            except Exception as e:  # noqa: BLE001
                log.info("TS2 Extender version check failed: %s", e)
                return self._send(502, {"error": "Couldn't check TS2 Extender's latest version: GitHub couldn't be reached. Check you're online, then try again."})
            # 7.60: with TS2 Extender installed, the release's own program file too (from the author's GitHub release,
            # checked against GitHub's checksum), so the tracker can say whether the installed file is that release's
            ed = gamemods.extender_zip(state.get("kind") or "")
            if state.get("extender") and ed and mi:
                try:
                    latest["asi"] = {ed: mi.release_asi(latest, ed)}
                except Exception as e:  # noqa: BLE001
                    log.info("Couldn't read TS2 Extender's release file to compare: %s", e)
            self.store.set_setting("mods_latest", latest)
            return self._send(200, self._first_born(hood))
        if action == "show":   # "Show me how": the unpacked files, to copy by hand
            plan = mi.plans.get(str(body.get("plan") or ""))
            if not plan:
                return self._send(400, {"error": "Get the install ready first.", "final": True})
            show_in_explorer(os.path.join(plan["staging"], "TSBin"))
            return self._send(200, {"ok": True})
        if action == "undo_plan":   # (8.35) read only: what Undo would put back or take out, and whether Windows asks
            if not mi or not state.get("tsbin"):
                return self._send(400, {"error": "bad request"})
            try:
                return self._send(200, mi.undo_plan(str(body.get("backup") or ""), os.path.dirname(state["tsbin"]), state["location"]))
            except ValueError as e:
                return self._send(400, {"error": str(e)})
        if action == "bridge" and not isinstance(body.get("on"), bool):
            return self._send(400, {"error": "bad request"})
        if action in ("prepare", "apply", "undo", "finish", "leave", "bridge") and self.app.game_open(fresh=True):
            # (the Live link too: a script the game has open goes in or out only while it's closed; owner, 20 Dec)
            return self._send(409, {"error": game_open_error("the game uses these files while it runs")})
        if action in ("prepare", "apply") and state.get("blocked"):
            return self._send(409, {"error": state["blocked"]})
        if action == "apply" and state.get("warn") and body.get("risk_ok") is not True:   # not tried with this copy
            return self._send(409, {"error": "TS2 Extender hasn't been tried with this copy of the game. Confirm that you "
                                             "want to install it anyway, then try again."})
        if not self.app.mods_lock.acquire(blocking=False):
            return self._send(409, {"error": "The tracker is already working on TS2 Extender."})
        try:
            if action == "bridge":
                if body["on"]:
                    if not self._live_link(state["location"], True):
                        return self._send(409, {"error": "Couldn't add the Live link: a different file called TS2Tracker.lua "
                                                         "is already in the game's Lua folder. Move it somewhere else first, then try again."})
                else:
                    self._live_link(state["location"], False)
                return self._send(200, self._first_born(hood))
            if action in ("finish", "leave"):   # leave: the player's Leave it as it is, once Finish has failed (plan 304)
                res = mi.finish_pending() if action == "finish" else mi.leave_pending()
                return self._send(200, {**res, "state": self._first_born(hood)})
            if action == "prepare":
                latest = self.store.setting("mods_latest")
                if not latest or time.time() - (latest.get("checked") or 0) > 3600:
                    latest = modinstall.latest_release()
                    self.store.set_setting("mods_latest", latest)
                plan = mi.prepare(state["install"], os.path.join(state["tsbin"], "Sims2EP9.exe") if state.get("tsbin") else None,
                                  state["location"], latest, self.store.setting(gamemods.record_key(state["install"])),
                                  state.get("zip"))
                return self._send(200, {k: v for k, v in plan.items() if k not in ("staging", "source")}
                                  | {"changes": [{k: c[k] for k in ("op", "path", "size", "why") if k in c} for c in plan["changes"]]})
            if action == "apply":
                plan = mi.plans.get(str(body.get("plan") or ""))
                answers = body.get("answers") if isinstance(body.get("answers"), dict) else {}
                if not plan or plan["install"] != state["install"]:
                    return self._send(400, {"error": "That install wasn't prepared. Start again.", "final": True})
                res = mi.apply(plan["id"], answers)
                if res.get("ok"):
                    self.store.set_setting(gamemods.record_key(state["install"]),
                                           {"version": plan["version"], "edition": plan["edition"], "files": res["files"],
                                            "backup": res["backup"], "date": time.time()})
                    if body.get("bridge"):
                        self._live_link(state["location"], True)
                    gamemods._cache.clear()
                return self._send(200, {**res, "state": self._first_born(hood)})
            name = str(body.get("backup") or "")
            res = mi.undo(name, os.path.dirname(state["tsbin"]), state["location"])
            if res.get("ok"):
                rec = self.store.setting(gamemods.record_key(state["install"]))
                if rec and rec.get("backup") == name:
                    self.store.set_setting(gamemods.record_key(state["install"]), None)
                    self._live_link(state["location"], False)
                gamemods._cache.clear()
            return self._send(200, {**res, "state": self._first_born(hood)})
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except OSError as e:
            log.exception("TS2 Extender change failed")
            return self._send(500, {"error": f"Couldn't change TS2 Extender: {win_reason(e)}. Nothing was left half-changed. Try again."})
        finally:
            self.app.mods_lock.release()

    def _face3d(self, path, qs):
        planner = self._get_planner()
        if path == "/api/face3d/status":
            return self._send(200, self._planner_start(planner, "retry" in qs))
        m = re.fullmatch(r"/api/face3d/([^/]{1,80})/pair\.json", path)
        if m:   # (7.78) two Sims' animation together: ?a=<guid>&b=<guid>&pair=<face3d.PAIRS key>
            return self._face3d_pair(planner, m.group(1), qs)
        m = re.fullmatch(r"/api/face3d/object/([a-z]{1,30})\.json", path)
        if m:   # (7.77) one of the game's pieces of furniture for the photo studio (face3d.OBJECTS)
            if m.group(1) not in face3d.OBJECT_KEYS:
                return self._send(404, {"error": "not found"})
            if planner.status() != "ready":
                return self._send(200, {"error": "The game's 3D files aren't read yet."})
            try:
                got = planner.object_stage(m.group(1))
            except Exception as e:  # noqa: BLE001 - one odd game file shouldn't break the studio
                log.warning("3D furniture %s failed: %s", m.group(1), e)
                got = None
            return self._send(200, got if got else {"error": "The tracker couldn't read that piece of furniture from the game."})
        m = re.fullmatch(r"/api/face3d/faceanim/([a-z\-]{1,30})\.json", path)
        if m:   # one of the game's face animations, frame by frame (face3d.FACE_ANIMS); the 3D files must be read first
            if m.group(1) not in face3d.FACE_ANIM_KEYS:
                return self._send(404, {"error": "not found"})
            if planner.status() != "ready":
                return self._send(200, {"error": "The game's 3D files aren't read yet."})
            got = planner.face_anim(m.group(1))
            return self._send(200, got if got else {"error": "The game hasn't got that face animation."})
        m = re.fullmatch(r"/api/face3d/tex/([a-z0-9_\-]{1,160})\.bin", path)
        if m:   # a texture as the game stores it; the page decodes it (see f3dTex in index.html)
            data = planner.texture(m.group(1))
            if not data and STUDIO and m.group(1).startswith("t"):   # (Studio, Phase 4b 2c: one drawn for an item being tried on)
                data = STUDIO.trial_texture(self, m.group(1))
            if not data:
                return self._send(404, {"error": "no picture"})
            # (audit of 8.47, item 26) asked about each time: a recolour made again under the same name kept its old picture
            # in the window for a day
            tag = '"%08x-%x"' % (zlib.crc32(data), len(data))
            head = {"Cache-Control": "private, no-cache", "ETag": tag}
            if self.headers.get("If-None-Match") == tag:
                return self._send(304, b"", "application/octet-stream", head)
            return self._send(200, data, "application/octet-stream", head)
        m = re.fullmatch(r"/api/face3d/([^/]+)/([0-9a-f]{8})\.json", path)
        if m:
            return self._face3d_one(planner, m.group(1), m.group(2), qs)
        m = re.fullmatch(r"/api/face3d/([^/]+)/([0-9a-f]{8})/([0-9a-f]{8})\.json", path)
        if not m:
            return self._send(404, {"error": "not found"})
        hood = self._hood(m.group(1))
        if not hood:
            return self._send(404, {"error": "no such neighbourhood"})
        try:
            seed = int(qs.get("seed", ["1"])[0]) % 2_000_000_000
        except ValueError:
            return self._send(400, {"error": "bad request"})
        sex = qs.get("sex", [""])[0]
        style = qs.get("style", [""])[0]
        outfit = qs.get("outfit", ["everyday"])[0] or "everyday"
        pose = qs.get("pose", [""])[0]
        try:
            oseed = int(qs.get("oseed", ["0"])[0] or 0) % 2_000_000_000
        except ValueError:
            return self._send(400, {"error": "bad request"})
        pin = qs.get("pin", [""])[0]
        carrier = qs.get("carrier", [""])[0]
        twins = qs.get("twins", ["0"])[0]
        firstborn = qs.get("firstborn", [""])[0]
        whole = qs.get("body", [""])[0]   # "whole": every outfit head to toe (the bigger view's Whole body)
        stance = qs.get("stance", [""])[0]   # its body pose (face3d.STANCES)
        anim, only = qs.get("anim", [""])[0], qs.get("only", [""])[0]   # an animation for one face (face3d.ANIMS)
        kids_studio = qs.get("studio", [""])[0]   # (Studio's Scene, only when Studio is on: every face with its skeleton)
        if whole not in ("", "whole") or stance not in [""] + face3d.STANCE_KEYS or anim not in [""] + face3d.ANIM_KEYS \
                or (anim and (whole != "whole" or not re.fullmatch(r"[pkt]\d{1,2}", only))) \
                or kids_studio not in ("", "1") or (kids_studio and (not STUDIO or whole != "whole" or anim)):
            return self._send(400, {"error": "bad request"})
        if sex not in ("", "m", "f") or not re.fullmatch(r"[a-z]{0,40}", style) or outfit not in face3d.OUTFIT_CATS \
                or pose not in [""] + face3d.HEAD_POSES or not re.fullmatch(r"(?:[12-]{6})?", pin) \
                or not re.fullmatch(r"(?:[0-9a-f]{8})?", carrier) or twins not in ("0", "1") \
                or not re.fullmatch(r"(?:[0-9a-f]{8})?", firstborn):
            return self._send(400, {"error": "bad request"})
        hood_dir = self.watcher.hood_path(hood)
        h = self.store.hood(hood)
        sims = {s["guid"]: s for s in (h or {}).get("sims", [])}
        a, b = sims.get(m.group(2)), sims.get(m.group(3))
        if not hood_dir or not a or not b:
            return self._send(404, {"error": "Those Sims aren't in this neighbourhood any more."})
        if carrier and carrier not in (a["guid"], b["guid"]):
            return self._send(400, {"error": "bad request"})
        kid = sims.get(firstborn) if firstborn else None   # First-Born mode: only a child of both of them
        if firstborn and (not kid or any(firstborn not in ((x.get("tree") or {}).get("children") or []) for x in (a, b))):
            return self._send(400, {"error": "bad request"})
        try:
            fa, fb = face3d.character_file(hood_dir, a["guid"]), face3d.character_file(hood_dir, b["guid"])
            if not fa or not fb:
                return self._send(200, {"error": "The game hasn't saved a 3D face for one of these Sims yet."})
            # a Sim who passes on no genes (person data 0xA5: the Unsavory Charlatans) changes who the baby comes from
            ga = dict(a.get("genes") or {}, no_genes=a.get("no_genes", 0), body=face3d.body_flags(a))   # (body: drawn fat, pregnant or fit)
            gb = dict(b.get("genes") or {}, no_genes=b.get("no_genes", 0), body=face3d.body_flags(b))
            out = planner.children(fa, fb, ga, gb, seed, sex or None, style or None, outfit, oseed, pose,
                                   carrier="a" if carrier == a["guid"] else "b" if carrier == b["guid"] else None,
                                   pin=pin, twins=twins == "1", copy_of=self._copy_of(hood_dir, kid), whole=whole == "whole", stance=stance,
                                   anim=anim, only=only, **({"studio": True} if kids_studio else {}))
            if isinstance(out, dict) and out.get("styles") and (words := getattr(_studio_mod, "_hair_words", None)):   # (2390: the list had the game's file names)
                out = {**out, "style_words": {x: words(x) for x in out["styles"]}}
        except ValueError as e:   # something the player can act on (a Sim the game hasn't saved a face for...)
            log.warning("3D faces for %s + %s: %s", a.get("first"), b.get("first"), e)
            # (8.35) the reason only: the page says "Couldn't make their children in 3D: " before it
            return self._send(200, {"error": str(e) if str(e)[:1].isupper() else "Part of their saved faces couldn't be read."})
        except Exception as e:   # one odd save or pack file shouldn't break the panel
            log.warning("3D faces for %s + %s failed: %s", a.get("first"), b.get("first"), e)
            return self._send(200, {"error": "Part of their saved faces couldn't be read."})
        return self._send(200, out)

    FACE3D_AGES = ("Young Adult", "Adult", "Elder")
    # (7.74) every life stage in the 3D faces view: its face3d age (0 toddler ... 4 elder, 5 baby)
    FACE3D_STAGE = {"Baby": 5, "Toddler": 0, "Child": 1, "Teen": 2, "Young Adult": 3, "Adult": 3, "Elder": 4}

    def _face3d_pair(self, planner, hood_key, qs):
        """Both Sims' frames of a two-Sim animation, worked out together (face3d.pair_frames), for the photo studio."""
        hood = self._hood(hood_key)
        if not hood:
            return self._send(404, {"error": "no such neighbourhood"})
        key, ga, gb = (qs.get(k, [""])[0] for k in ("pair", "a", "b"))
        if key not in face3d.PAIR_KEYS or not re.fullmatch(r"[0-9a-f]{8}", ga or "") or not re.fullmatch(r"[0-9a-f]{8}", gb or ""):
            return self._send(400, {"error": "bad request"})
        sims = {s["guid"]: s for s in (self.store.hood(hood) or {}).get("sims", [])}
        if ga not in sims or gb not in sims:
            return self._send(404, {"error": "That Sim isn't in this neighbourhood any more."})
        if planner.status() != "ready":
            return self._send(200, {"error": "The game's 3D files aren't read yet."})
        who = [(self.FACE3D_STAGE.get(sims[g].get("age")), "f" if sims[g].get("gender") == "Female" else "m") for g in (ga, gb)]
        if any(age not in (2, 3, 4) for age, _ in who):
            return self._send(200, {"error": "Interactions are for teens and older."})
        try:
            got = planner.pair(who[0][0], who[0][1], who[1][0], who[1][1], key)
        except Exception as e:  # noqa: BLE001 - one odd animation shouldn't break the studio
            log.warning("3D pair %s failed: %s", key, e)
            got = None
        return self._send(200, got if got else {"error": "The game's animation for that couldn't be read."})

    def _face3d_one(self, planner, hood_key, guid, qs):
        """One Sim's saved face for the 3D Faces view, at their own life stage (babies to elders)."""
        hood = self._hood(hood_key)
        if not hood:
            return self._send(404, {"error": "no such neighbourhood"})
        outfit = qs.get("outfit", ["everyday"])[0] or "everyday"
        pose = qs.get("pose", [""])[0]
        try:
            oseed = int(qs.get("oseed", ["0"])[0] or 0) % 2_000_000_000
        except ValueError:
            return self._send(400, {"error": "bad request"})
        whole = qs.get("body", [""])[0]   # "whole": their outfit head to toe
        stance = qs.get("stance", [""])[0]   # its body pose (face3d.STANCES)
        anim = qs.get("anim", [""])[0]   # an animation (face3d.ANIMS)
        studio = qs.get("studio", [""])[0]   # "1": the photo studio (the Sim at rest with its skeleton)
        partner = qs.get("with", [""])[0]   # (7.80) a couple pose: the other Sim (their guid), scaled with this one
        if studio not in ("", "1") or (studio and whole != "whole") or (partner and not studio):
            return self._send(400, {"error": "bad request"})
        if outfit not in face3d.OUTFIT_CATS or pose not in [""] + face3d.HEAD_POSES or whole not in ("", "whole") \
                or stance not in [""] + face3d.STANCE_KEYS + face3d.PET_STANCE_KEYS + face3d.COUPLE_STANCE_KEYS + face3d.OBJECT_POSE_KEYS + face3d.BABY_STANCE_KEYS \
                or anim not in [""] + face3d.ANIM_KEYS + face3d.PET_ANIM_KEYS + face3d.PAIR_ANIM_KEYS \
                or (anim and whole != "whole"):
            return self._send(400, {"error": "bad request"})
        hood_dir = self.watcher.hood_path(hood)
        sim = next((s for s in (self.store.hood(hood) or {}).get("sims", []) if s["guid"] == guid), None)
        if not sim:
            return self._send(404, {"error": "That Sim isn't in this neighbourhood any more."})
        if sim.get("species"):   # (7.75) a pet, as the game saved it: its body poses and animations, no outfits
            if studio and not STUDIO:   # (Studio's Scene poses pets; the classic photo studio doesn't yet)
                return self._send(200, {"error": "Pets can't be posed in the photo studio yet."})
            f = face3d.character_file(hood_dir, guid) if hood_dir else None
            if not f:
                return self._send(200, {"error": "The game hasn't saved this pet in 3D yet."})
            try:
                return self._send(200, planner.pet_face(f, whole == "whole", stance, anim, studio=studio == "1"))
            except ValueError as e:
                return self._send(200, {"error": str(e)})
            except Exception as e:  # noqa: BLE001 - one odd save shouldn't break the view
                log.warning("3D pet %s failed: %s", sim.get("first"), e)
                return self._send(200, {"error": "Couldn't make this pet in 3D: part of its saved shape couldn't be read."})
        if stance in face3d.PET_STANCE_KEYS and stance not in face3d.STANCE_KEYS or anim in face3d.PET_ANIM_KEYS and anim not in face3d.ANIM_KEYS:
            return self._send(400, {"error": "bad request"})
        stage = self.FACE3D_STAGE.get(sim.get("age"))
        if stage is None:
            return self._send(200, {"error": "This Sim can't be shown in 3D yet."})
        if not hood_dir:
            return self._send(200, {"error": "The game hasn't saved a 3D face for this Sim yet."})
        try:
            f = face3d.character_file(hood_dir, guid)
            if not f:
                return self._send(200, {"error": "The game hasn't saved a 3D face for this Sim yet."})
            other = next((s for s in (self.store.hood(hood) or {}).get("sims", []) if s["guid"] == partner), None) if partner else None
            out = planner.sim_face(f, dict(sim.get("genes") or {}, body=face3d.body_flags(sim)), outfit, oseed, pose, whole=whole == "whole", stance=stance, anim=anim,
                                   studio=studio == "1", age=stage if stage not in (3, 4) else None,
                                   partner=self.FACE3D_STAGE.get(other.get("age") if other else qs.get("mate", [""])[0]) if partner and stance in face3d.COUPLE_STANCE_KEYS else None)
        except ValueError as e:
            log.warning("3D face for %s: %s", sim.get("first"), e)
            return self._send(200, {"error": str(e) if str(e)[:1].isupper() else "Couldn't make a 3D face for this Sim: part of their saved face couldn't be read."})
        except Exception as e:  # noqa: BLE001 - one odd save or pack file shouldn't break the view
            log.warning("3D face for %s failed: %s", sim.get("first"), e)
            return self._send(200, {"error": "Couldn't make a 3D face for this Sim: part of their saved face couldn't be read."})
        return self._send(200, out)

    def _old_copies(self, body):
        """Read old copies of a neighbourhood (a folder or zip the player picks in Windows' own picker; a typed
        path is never accepted) into its history, or take that history out again."""
        hood = self._hood(str(body.get("hood") or ""))
        action = body.get("action")
        if not hood or action not in ("status", "folder", "zip", "forget", "backups", "stop"):
            return self._send(400, {"error": "bad request"})
        ids = body.get("ids")
        if action == "backups" and (not isinstance(ids, list) or not ids or len(ids) > 200
                                    or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids)):
            return self._send(400, {"error": "bad request"})
        job = self.app.old_copies_job   # (plan 148) {"hood", "stop"} while copies are looked for or read
        if action == "stop":
            if job and job["hood"] == hood:
                job["stop"] = True
            return self._send(200, {"ok": True, "stopping": bool(job and job["hood"] == hood)})
        if action == "status":
            start = self.store.tracking_start(hood)
            return self._send(200, {"running": bool(job and job["hood"] == hood), "copies": [{k: v for k, v in c.items() if k != "src"} for c in self.store.hood_prefs(hood).get("old_copies") or []],
                                    "start": start, "backups": [{k: b[k] for k in ("id", "label", "date")} for b in self._game_backups(hood, start)]})
        if action == "forget":
            return self._send(200, {"removed": self.store.forget_copies(hood)})
        if not self.app.old_copies_lock.acquire(blocking=False):   # one import at a time: they share a work folder (SV6)
            return self._send(409, {"error": "Old copies are already being read. Try again when that's finished."})
        job = self.app.old_copies_job = {"hood": hood, "stop": False}
        try:
            return self._old_copies_read(hood, action, ids, lambda: job["stop"])
        except oldcopies.Stopped:
            pass
        finally:
            self.app.old_copies_job = None
            self.app.old_copies_lock.release()
        return self._send(200, {"stopped": True})   # (said once it's over: "status" asked straight after still said it was running)

    def _game_backups(self, hood, start):
        """The game's own backup folders with a copy of this neighbourhood from before the tracker started (H2)."""
        start = start or time.time()
        return [b for b in oldcopies.game_backups(self.store.instances(), hood.split("~", 1)[1]) if b["date"] < start - 60]

    def _old_copies_read(self, hood, action, ids=None, stop=lambda: False):
        code = hood.split("~", 1)[1]
        if action == "backups":
            root = None
        else:
            root = pick_folder("Choose the folder with your old copies of this neighbourhood (copied folders or zips; it looks inside)") \
                if action == "folder" else pick_file("Choose a zip with an old copy of this neighbourhood", "Zip files (*.zip)\0*.zip\0\0")
            if not root:
                return self._send(200, {"cancelled": True})
        key = "copies:" + hood
        prog = lambda pct, text: self.app.progress.__setitem__(key, {"pct": pct, "text": text})
        try:
            prog(None, "Looking for copies of this neighbourhood")
            looked = lambda n, k: prog(None, f"Looking for copies of this neighbourhood: {n:,} folder{'' if n == 1 else 's'} looked in, {k} found")
            name = (self.store.hood(hood) or {}).get("name", "")
            start = self.store.tracking_start(hood) or time.time()
            if action == "backups":
                found = [b["copy"] for b in self._game_backups(hood, start) if b["id"] in ids]
            else:
                found = [c for c in oldcopies.find_copies(root, code, stop, looked) if c["date"] < start - 60]
            if not found:
                return self._send(200, {"added": 0, "copies": 0, "message": f"No copies of {name} from before the tracker started were found there."})
            # copies read before are read again with these, so adding more never drops them (H2)
            have = {(os.path.normcase(c["path"]), c["entry"]) for c in found}
            for c in self.store.hood_prefs(hood).get("old_copies") or []:
                src = c.get("src")
                if src and (os.path.normcase(src["path"]), src["entry"]) not in have and os.path.exists(src["path"]):
                    found.append({**src, "date": c["date"], "label": c["label"]})
            found.sort(key=lambda c: c["date"])
            work = os.path.join(self.watcher.data_dir, "_old copies")
            snaps, other, broken, dates, sources = [], 0, 0, set(), {}
            for k, copy in enumerate(found):
                if stop():
                    shutil.rmtree(work, ignore_errors=True)
                    raise oldcopies.Stopped
                prog(round(90 * k / len(found)), f"Reading copy {k + 1} of {len(found)} ({time.strftime('%d %b %Y', time.localtime(copy['date']))})")
                try:
                    d = oldcopies.read_copy(copy, work)
                except Exception as e:  # noqa: BLE001 - a damaged copy is left out
                    log.warning("Old copy %s couldn't be read: %s", copy["label"], e)
                    broken += 1
                    continue
                if d.get("name") != name:
                    other += 1          # the same folder name (e.g. N001), but another neighborhood
                    continue
                if round(copy["date"]) in dates:
                    continue            # the same copy twice (a folder and its zip)
                dates.add(round(copy["date"]))
                snaps.append((copy["date"], copy["label"], d))
                sources[copy["date"]] = {k: copy[k] for k in ("kind", "path", "entry")}
            shutil.rmtree(work, ignore_errors=True)
            if not snaps:
                return self._send(200, {"added": 0, "copies": 0, "message": f"Copies were found, but none of them is {name}." if other else "The copies found couldn't be read."})

            def going():   # (826: Stop works while the copies are compared too)
                if stop():
                    raise oldcopies.Stopped
            going()
            prog(95, "Comparing the copies")
            now = self.store.hood(hood) or {}
            now = {"sims": [s for s in now.get("sims", []) if not s.get("gone")], "families": now.get("families", []), "rels": now.get("rels")}
            added = self.store.add_copies(hood, snaps, now, sources, going)
            return self._send(200, {"added": added, "copies": len(snaps), "other": other, "broken": broken,
                                    "from": snaps[0][0], "to": snaps[-1][0]})
        finally:
            self.app.progress.pop(key, None)

    def _round_find(self, hood, source):
        """Look for the round number (and from a spreadsheet, the household order) without changing anything:
        the page shows what was found and asks before using it."""
        data = self.store.hood(hood)
        if data is None:
            return 404, {"error": "no such neighbourhood"}
        if source == "save":
            return 200, {"found": rotimport.find_in_save(data)}
        if source != "sheet":
            return 400, {"error": "bad request"}
        path = pick_file("Choose your rotation spreadsheet", "Spreadsheets (*.xlsx, *.csv)\0*.xlsx;*.xlsm;*.csv;*.txt\0All files (*.*)\0*.*\0\0")
        if not path:
            return 200, {"cancelled": True}
        try:
            if os.path.getsize(path) > rotimport.MAX_FILE:
                raise rotimport.SheetError("it's far bigger than a rotation spreadsheet")
            with open(path, "rb") as f:
                sheets = rotimport.read_sheets(f.read(), path)
        except rotimport.SheetError as e:
            return 200, {"error": f"Couldn't read {os.path.basename(path)}: {e}."}
        except OSError:
            return 200, {"error": f"Couldn't read {os.path.basename(path)}: it may be open in another program. Close it and try again."}
        sims = {s["guid"]: s for s in data["sims"] if not s.get("dead") and not s.get("gone")}
        fams = [{"id": f["id"], "name": f["name"]} for f in data["families"]
                if f["household"] and f["lot"] and any(g in sims for g in f["members"])]
        return 200, {"file": os.path.basename(path), **rotimport.from_sheets(sheets, fams)}

    def _import_sheet(self, hood, body):
        """A fan-made tracking spreadsheet (rotimport.tracker_import, 7.55). Step "pick": the owner chooses the file and
        gets what it would add, nothing changed. Step "apply": the notes picked are added (notes already there with the
        same text are skipped) and their ids returned, so the page can offer Undo; the household order and round go
        through the page's own Rotation calls."""
        data = self.store.hood(hood)
        if data is None:
            return 404, {"error": "no such neighbourhood"}
        pending = self.app.__dict__.setdefault("import_pending", {})
        if body.get("step") == "pick":
            path = pick_file("Choose your tracking spreadsheet", "Spreadsheets (*.xlsx, *.csv)\0*.xlsx;*.xlsm;*.csv;*.txt\0All files (*.*)\0*.*\0\0")
            if not path:
                return 200, {"cancelled": True}
            try:
                if os.path.getsize(path) > rotimport.MAX_FILE:
                    raise rotimport.SheetError("it's far bigger than a tracking spreadsheet")
                with open(path, "rb") as f:
                    sheets = rotimport.read_sheets(f.read(), path)
            except rotimport.SheetError as e:
                return 200, {"error": f"Couldn't read {os.path.basename(path)}: {e}."}
            except OSError:
                return 200, {"error": f"Couldn't read {os.path.basename(path)}: it may be open in another program. Close it and try again."}
            live = {s["guid"]: s for s in data["sims"] if not s.get("dead") and not s.get("gone")}
            fams = [{"id": f["id"], "name": f["name"]} for f in data["families"]
                    if f["household"] and f["lot"] and any(g in live for g in f["members"])]
            found = rotimport.tracker_import(sheets, data["sims"], fams)
            have = {(subj, n["text"]) for subj, ns in (data.get("journal") or {}).items() for n in ns}
            found["notes"] = [n for n in found["notes"] if (n["guid"], n["text"]) not in have]
            token = secrets.token_hex(8)
            pending.clear()   # (one import at a time)
            pending[token] = (hood, found["notes"])
            return 200, {"file": os.path.basename(path), "token": token, **found}
        if body.get("step") == "apply":
            got = pending.pop(str(body.get("token") or ""), None)
            if not got or got[0] != hood:
                return 409, {"error": "Couldn't import: choose the spreadsheet again first."}
            # all in one go (audit 7.56: a failure halfway left notes that the page's Undo didn't know about)
            ids = self.store.add_notes(hood, [(n["guid"], n["text"]) for n in got[1]])
            return 200, {"ok": True, "added": [[n["guid"], i] for n, i in zip(got[1], ids)]}
        return 400, {"error": "bad request"}

    def _planner_start(self, planner, retry=False):
        """Read (or the first time, build) the index of the game's 3D files, in the background."""
        state = planner.status()
        if state == "cold" and planner.install.error and retry:
            planner.install.error = None   # asked again after a failure: try again
        if state == "cold" and not planner.install.error:
            with self.app.planner_lock:
                if planner.status() == "cold" and not planner.install.building:
                    planner.install.building = True   # marked now, so the next poll doesn't start a second reader
                    threading.Thread(target=self._face3d_warm, args=(planner,), daemon=True).start()
            state = "building"
        return {"state": state, "error": planner.install.error, "progress": planner.progress()}

    def _planner_ready(self, planner, wait=300):
        """True once the game's 3D files are read: starts the reading if needed and waits for it (up to wait
        seconds), so a request made while they're read waits for them instead of failing (7.88: a photo Sim made
        just after the tracker started said the files weren't ready). False if the reading failed or took longer."""
        t0 = time.time()
        while True:
            st = self._planner_start(planner)
            if st["state"] == "ready":
                return True
            if st["error"] or time.time() - t0 > wait:
                return False
            time.sleep(0.25)

    def _lookalikes(self, path):
        """Sims whose faces look like this Sim's (read-only). Works out every face in the neighbourhood the
        first time (a few seconds with helper processes, about 12 for 400 Sims on one core), then only new or
        changed ones."""
        m = re.fullmatch(r"/api/lookalikes/([^/]+)/([0-9a-f]{8})\.json", path)
        hood = self._hood(m.group(1)) if m else None
        if not hood:
            return self._send(404, {"error": "not found"})
        hood_dir = self.watcher.hood_path(hood)
        if not hood_dir:
            return self._send(404, {"error": "This neighbourhood isn't in your game folder right now."})
        planner = self._get_planner()
        st = self._planner_start(planner, True)
        if st["error"]:
            return self._send(200, {"state": "error", "error": "Couldn't compare faces: the game's 3D files couldn't be read."})
        if st["state"] != "ready":
            p = st["progress"] or {}
            return self._send(200, {"state": "working", "pct": round((p.get("pct") or 0) * 0.5), "text": p.get("text") or "Reading the game's 3D files"})
        jobs = self.app.look_jobs
        with self.app.look_lock:   # checked and claimed together: one comparison at a time per neighborhood
            job = jobs.get(hood)
            start = not job or (job["state"] != "running" and time.time() - job["at"] > 60)   # a minute old: new or changed Sims
            if start:
                fresh = {"state": "running", "pct": 50, "at": time.time(), "shapes": (job or {}).get("shapes")}
                jobs[hood] = fresh
        if start:
            def run():
                try:
                    shapes = planner.lookalikes().shapes(hood_dir, lambda f: fresh.update(pct=50 + round(49 * f)))
                    fresh.update(state="ready", shapes=shapes, at=time.time())
                except Exception as e:  # noqa: BLE001
                    log.warning("Comparing faces failed: %s", e)
                    fresh.update(state="error", at=time.time())
            threading.Thread(target=run, daemon=True, name="lookalikes").start()
            job = fresh
        shapes = job.get("shapes")
        if shapes is None:
            if job["state"] == "error":
                return self._send(200, {"state": "error", "error": "Couldn't compare the faces in this neighbourhood. Try again."})
            return self._send(200, {"state": "working", "pct": job["pct"], "text": "Comparing everyone's faces (only slow the first time)"})
        near, levels = face3d.nearest(shapes, m.group(2))
        if near is None:
            return self._send(200, {"state": "ready", "missing": True})
        return self._send(200, {"state": "ready", "similar": near, "levels": levels})

    @staticmethod
    def _face3d_warm(planner):
        try:
            planner.install.ready()
        except Exception as e:
            # (8.35) the page shows this after "Couldn't make the face: ": the tracker's own words (no game found), or plain
            # words for anything unexpected, never Python's own message
            planner.install.error = str(e) if isinstance(e, RuntimeError) and str(e)[:1].isupper() else "Part of the game's 3D files couldn't be read."
            log.warning("3D faces: reading the game's install failed: %s", e)

    # ---------- custom content checker (read-only; see ccscan.py) ----------
    def _cc_folder(self, inst_id):
        inst = next((i for i in self.store.instances() if i["id"] == inst_id), None)
        return (inst, discovery.downloads_of(inst["path"])) if inst else (None, None)

    def _cc_run(self, inst_id, folder):
        job = self.app.ccjobs[inst_id]
        deep = bool(job.get("deep")) and ccscan.deep_available()
        share = 0.35 if deep else 1.0    # (the deep check, when asked for, takes most of the time: the rest of the bar)

        def prog(p):
            job["progress"] = round(min(p * share, 0.99), 3)
        try:
            prog(0.01)
            # the bar moves with the real work: each part's share is its estimated time (the game's own index takes
            # seconds the first time and moments after; new packages take far longer than ones read before)
            game, cache = self._game_index(), self._cc_cache(inst_id, folder)
            names = {h["folder"]: h["name"] for h in self.store.hoods() if h["instance"] == inst_id}
            # looking over the game's packages is most of a check when its index is kept, a sliver when it isn't
            first = 0.01 + (0.8 if os.path.exists(game.cache) else 0.1)
            t_game = game.plan(lambda p: prog(0.01 + p * (first - 0.01)))
            planned = ccscan.plan(folder, cache)
            t_scan, t_used = planned["seconds"], (0.1 + 0.08 * len(names)) if planned["exists"] else 0.0
            total, rest = max(t_game + t_scan + t_used, 1e-6), 0.99 - first
            game.ready(lambda p: prog(first + rest * p * t_game / total))
            rep = ccscan.scan(folder, game, lambda p: prog(first + rest * (t_game + p * t_scan) / total), stop=lambda: job.get("stop"),
                              cache=cache, save=self._cc_cache_saver(inst_id, folder), planned=planned,
                              copy=self._game_copy(os.path.dirname(folder)))
            if deep and rep.get("exists"):   # (Studio 0.78) every resource read to its end, on the player's click
                job["phase"], base = "deep", job["progress"]
                kept = ccscan.deep(rep, planned, lambda p: job.__setitem__("progress", round(min(base + (0.97 - base) * p, 0.97), 3)),
                                   stop=lambda: job.get("stop"), cache=self._cc_deep_cache(inst_id, folder))
                self._cc_deep_keep(inst_id, folder, kept)
                job.pop("phase", None)
            if rep.get("exists"):   # who'd notice if a file went: Sims wearing its parts, lots with its objects
                prog(first + rest * (t_game + t_scan) / total)
                location = os.path.dirname(folder)
                try:
                    used = ccdeps.dependents(location, ccdeps.downloads_index(folder), names, keep=self._cc_parts_file())
                except Exception:  # noqa: BLE001 - the check itself still stands
                    log.exception("Couldn't work out who uses each custom content file")
                    used = {}
                rep["used_by"] = used
                made = madefiles.made_in_downloads(self.watcher.data_dir, location)   # (end plan 1.3) what Studio made
                rep["made"] = {os.path.join(*k.split("/")): {"what": r["what"], "kind": r["kind"],
                                                             "changed": madefiles.changed_since_made(folder, k, r)}
                               for k, r in made.items()}
            finished = time.time()
            try:   # kept, so the page opens on this result next time (even after a restart) instead of checking again
                os.makedirs(os.path.dirname(self._cc_saved(inst_id)), exist_ok=True)
                safefile.write_json(self._cc_saved(inst_id), {"report": rep, "started": job.get("started"), "finished": finished})
            except (OSError, TypeError, ValueError):
                log.exception("Couldn't keep the custom content check's result")
            # "done" only once the result is kept and complete: before, a page (or a restart) in between could see
            # "done" without its finish time, or find no kept result
            job["report"], job["progress"], job["finished"] = rep, 1.0, finished
            job["state"] = "done"
        except InterruptedError:
            job["state"] = "stopped"
        except Exception:  # noqa: BLE001
            log.exception("Custom content check failed")
            job["state"], job["error"] = "error", ("Couldn't finish the check: something unexpected went wrong (the details "
                                                   "are in the tracker's log). Try again.")
        finally:
            job["progress"] = 1.0
            job.setdefault("finished", time.time())

    def _sources_action(self, body):
        inst_id, action = body.get("instance"), body.get("action")
        if not isinstance(inst_id, int) or action not in ("link", "unlink", "check"):
            return self._send(400, {"error": "bad request"})
        inst, folder = self._cc_folder(inst_id)
        if not inst:
            return self._send(404, {"error": "That game folder isn't known to the tracker."})
        if action == "check":
            key = f"mts:{inst_id}"
            try:
                return self._send(200, self.app.sources.check(inst_id, lambda k, n, title: self.app.progress.__setitem__(
                    key, {"pct": round(100 * k / max(n, 1)), "text": f"Reading page {k + 1} of {n}: {title}" if k < n else "Done"})))
            except OSError as e:
                return self._send(200, {"updates": [], "failed": [], "checked": 0, "error": "Couldn't check Mod The Sims: it couldn't be reached. Check the internet connection and try again."})
            finally:
                self.app.progress.pop(key, None)
        files = body.get("files")
        if not isinstance(files, list) or not files or len(files) > 500 or not all(isinstance(f, str) for f in files):
            return self._send(400, {"error": "bad request"})
        if action == "unlink":
            try:
                self.app.sources.unlink(inst_id, files)
            except ValueError as e:   # (item 21) the list can't be read, so it isn't written over
                return self._send(409, {"error": str(e)})
            return self._send(200, {"ok": True})
        if any(not ccscan.file_in(folder, f) for f in files):
            return self._send(400, {"error": "Some of those files aren't in the Downloads folder any more."})
        try:
            entry = self.app.sources.link(inst_id, files, body.get("url"))
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except OSError:
            return self._send(200, {"error": "Couldn't link it: Mod The Sims couldn't be reached. Check the internet connection and try again."})
        return self._send(200, {"ok": True, "source": entry})

    def _update_action(self, body):
        inst_id, action = body.get("instance"), body.get("action")
        if not isinstance(inst_id, int) or action not in ("prepare", "install", "cancel", "look", "add"):
            return self._send(400, {"error": "bad request"})
        inst, folder = self._cc_folder(inst_id)
        if not inst:
            return self._send(404, {"error": "That game folder isn't known to the tracker."})
        number = None
        if action in ("look", "add"):   # (Studio 0.79) a new item from a Mod The Sims page the player pasted
            url = body.get("url")
            number = ccsources.page_number(url.strip()) if isinstance(url, str) and len(url) <= 500 else None
            if not number:
                return self._send(400, {"error": "That isn't the address of a Mod The Sims download page (modthesims.info/d/ and a number)."})
            if action == "look":
                return self._send(200, self._mts_look(inst_id, number))
            ids = body.get("files")
            if not isinstance(ids, list) or not ids or len(ids) > 50 or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids):
                return self._send(400, {"error": "bad request"})
        with self.app.update_lock:
            job = self.app.updates.get(inst_id) or {}
            if action == "cancel":
                if job.get("state") == "running":   # stopped at the next step, and tidied (audit SV14)
                    job["stop"] = True
                    return self._send(200, {"ok": True, "stopping": True})
                if job.get("state") == "installing":   # its files are being copied from the work folder (audit P9)
                    return self._send(409, {"error": "The update is being installed now, so it can't be cancelled. Undo takes it out again afterwards."})
                self._update_cleanup(inst_id)
                return self._send(200, {"ok": True})
            if action == "install":
                if job.get("state") != "ready":
                    return self._send(409, {"error": "There's no update ready to install."})
                if job.get("damaged"):
                    return self._send(409, {"error": "Couldn't install it: a file in it is damaged inside, and the game may crash on it. Try another download."})
                if self.app.game_open(fresh=True):
                    return self._send(409, {"error": game_open_error()})
                if self._searching(inst_id):
                    return self._send(409, {"error": self._searching(inst_id), "final": True})
                job["state"] = "installing"
            elif job.get("state") in ("running", "installing"):
                return self._send(409, {"error": "An update is already being prepared."})
            else:   # claimed here, under the lock: two clicks at once get one update ready
                self._update_cleanup(inst_id)   # a ready or failed one left behind goes with its work folder (audit P9)
                self.app.updates[inst_id] = {"state": "running", "progress": 0.0, "text": "Starting…", "started": time.time()}
        if action == "install":
            return self._send(200, self._update_install(inst_id, folder))
        if action == "add":
            threading.Thread(target=self._mts_add, args=(inst_id, folder, number, ids), daemon=True, name="cc-add").start()
            return self._send(200, {"ok": True})

        def give_back(code, reply):
            self.app.updates.pop(inst_id, None)
            return self._send(code, reply)
        pages = body.get("pages") or []
        if not isinstance(pages, list) or not all(isinstance(n, int) and not isinstance(n, bool) for n in pages) or len(pages) > 200:
            return give_back(400, {"error": "bad request"})
        picked = None
        if body.get("file"):   # an update the player downloaded: Windows' own file picker
            if not isinstance(body["file"], str) or not ccscan.file_in(folder, body["file"]):
                return give_back(400, {"error": "That file isn't in the Downloads folder any more."})
            picked = pick_file()
            if not picked:
                return give_back(200, {"ok": False, "cancelled": True})
        elif not pages:
            return give_back(400, {"error": "bad request"})
        threading.Thread(target=self._update_prepare, args=(inst_id, folder, pages, body.get("file"), picked), daemon=True, name="cc-update").start()
        return self._send(200, {"ok": True})

    def _update_cleanup(self, inst_id):
        job = self.app.updates.pop(inst_id, None) or {}
        if job.get("_work"):
            shutil.rmtree(job["_work"], ignore_errors=True)

    def _update_prepare(self, inst_id, folder, pages, file_rel, picked):
        """Download (from Mod The Sims) or take the picked file, unpack it, work out what replaces what, and
        check Downloads as it would be afterwards. Nothing in Downloads changes here."""
        job = self.app.updates[inst_id]
        incoming = os.path.join(self.watcher.data_dir, modchanges.ROOT_NAME, "_incoming")
        os.makedirs(incoming, exist_ok=True)
        work = tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S-"), dir=incoming)   # its own folder, even in the same second
        job["_work"] = work
        items, skipped, missed = [], [], {}

        def stopped():
            """Cancel was pressed: the update goes, with its work folder."""
            if not job.get("stop"):
                return False
            shutil.rmtree(work, ignore_errors=True)   # first: once the job's gone the page shows idle, all tidied
            with self.app.update_lock:
                if self.app.updates.get(inst_id) is job:
                    self.app.updates.pop(inst_id, None)
            return True
        try:
            sources = self.app.sources.all(inst_id)
            if picked:
                job["text"] = "Unpacking the file you picked…"
                root = os.path.join(work, "x", "picked")
                pkgs = ccsources.unpack(picked, root)
                src = sources.get(file_rel)
                # only files linked to the same Mod The Sims page: files linked to other sites have no page (audit P9)
                rels = sorted(r for r, e in sources.items() if src and src.get("page") and e.get("page") == src["page"]) or [file_rel]
                items.append(self._update_plan(os.path.basename(picked), None, None, rels, pkgs, folder, every=True, root=root))
            for k, number in enumerate(pages):
                if stopped():
                    return
                job["text"] = f"Downloading from Mod The Sims ({k + 1} of {len(pages)})…"
                job["progress"] = 0.6 * k / max(1, len(pages))
                rels = sorted(r for r, e in sources.items() if e.get("page") == number)
                entry = sources[rels[0]] if rels else {}
                page = ccsources.read_page(number)
                for f in ccsources.updates_on(page, entry.get("known") or {}):
                    name = re.sub(r'[\\/:*?"<>|]', "_", f["name"])
                    dest = os.path.join(work, "dl", str(number), name)
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    data = ccsources._get(f["url"])
                    savebackup.check_space(incoming, len(data), "this update")   # always 1 GB left for the game (SV3)
                    with open(dest, "wb") as out:
                        out.write(data)
                    root = os.path.join(work, "x", str(number), str(f["file"]))
                    try:
                        pkgs = ccsources.unpack(dest, root)
                    except (ValueError, OSError, zipfile.BadZipFile) as e:
                        skipped.append(f"{f['name']} ({page['title']}): {said_why(e)}")
                        missed.setdefault(number, set()).add(str(f["file"]))   # (146) offered again at the next check
                        continue
                    try:
                        plan = self._update_plan(page["title"], number, page, rels, pkgs, folder, root=root)
                    except ValueError as e:   # (2376)
                        skipped.append(f"{f['name']} ({page['title']}): {said_why(e)}")
                        missed.setdefault(number, set()).add(str(f["file"]))
                        continue
                    plan["_file"] = str(f["file"])
                    if plan["replace"]:
                        items.append(plan)
                    else:
                        skipped.append(f"{f['name']} ({page['title']}): none of its files are ones you have, so it isn't installed (a version you didn't choose, perhaps)")
            if stopped():
                return
            job["text"] = "Checking your custom content with the update in it…"
            job["progress"] = 0.7
            overlay = {rel: pkg for it in items for rel, pkg in it["replace"] + it["add"]}
            problems = []
            if overlay:
                game = self._game_index().ready()
                cache = self._cc_cache(inst_id, folder)   # only the update's own files are read (audit CS3)
                before = {(f["kind"], tuple(f["files"])) for f in ccscan.scan(folder, game, stop=stopped, cache=cache)["findings"]
                          if f["level"] == "problem"}
                after = ccscan.scan(folder, game, overlay=overlay, stop=stopped, cache=cache)
                problems = [f for f in after["findings"] if f["level"] == "problem" and (f["kind"], tuple(f["files"])) not in before
                            and set(f["files"]) & set(overlay)]
            if stopped():
                return
            gate = self._gate_for(inst_id, "update", list(overlay.items()),   # (phase 4c) the one gate's checks and gauge
                                  [os.path.join(folder, rel) for it in items for rel, _ in it["replace"]]) if overlay else None
            job.update(state="ready", progress=1.0, text="", items=[{k: v for k, v in it.items() if k != "_page"} for it in items],
                       skipped=skipped, problems=problems, gate=gate, _items=items, _missed=missed)
        except InterruptedError:   # Cancel during the check: stopped() has already tidied up
            return
        except (OSError, ValueError, zipfile.BadZipFile) as e:
            log.warning("Getting a custom content update ready failed: %s", e)
            job.update(state="error", error=friendly(e, "get the update ready"))
            shutil.rmtree(work, ignore_errors=True)
        except Exception:  # noqa: BLE001
            log.exception("Getting a custom content update ready failed")
            job.update(state="error", error="Something went wrong. The details are in the tracker's log.")
            shutil.rmtree(work, ignore_errors=True)

    MTS_FOLDER = "Sims 2 Tracker downloads"   # (Studio 0.79) where new items from Mod The Sims go, one folder each

    def _mts_look(self, inst_id, number):
        """A Mod The Sims page's title and downloads, for the player to pick from (read now, nothing kept)."""
        try:
            page = ccsources.read_page(number)
        except OSError:
            return {"error": "Couldn't read the page: Mod The Sims couldn't be reached. Check the internet connection and try again."}
        except ValueError as e:
            return {"error": str(e)}
        have = sorted(r for r, e in self.app.sources.all(inst_id).items() if e.get("page") == number)
        return {"number": number, "url": page["url"], "title": page["title"], "images": page["images"][:4], "have": have[:20],
                "files": [{"file": f["file"], "name": f["name"]} for f in page["files"]]}

    @staticmethod
    def _folder_name(title):
        """A Mod The Sims page title as a folder name Windows accepts."""
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", title)
        name = re.sub(r"\s+", " ", name).strip(" .")[:60].strip(" .")
        return name if name and not safefile.reserved_name(name) else "Download"   # (every device name, readiness review)

    def _mts_add(self, inst_id, folder, number, ids):
        """Download the picked files from a Mod The Sims page, unpack them into the tracker's own folder, plan them
        into Downloads\\Sims 2 Tracker downloads\\<page title>, and check Downloads as it would be afterwards (with
        the deep check where Studio is). Nothing in Downloads changes here; Install puts them in, with Undo."""
        job = self.app.updates[inst_id]
        incoming = os.path.join(self.watcher.data_dir, modchanges.ROOT_NAME, "_incoming")
        os.makedirs(incoming, exist_ok=True)
        work = tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S-"), dir=incoming)
        job["_work"] = work
        skipped = []

        def stopped():
            if not job.get("stop"):
                return False
            shutil.rmtree(work, ignore_errors=True)
            with self.app.update_lock:
                if self.app.updates.get(inst_id) is job:
                    self.app.updates.pop(inst_id, None)
            return True
        try:
            job["text"] = "Reading the page on Mod The Sims…"
            page = ccsources.read_page(number)
            chosen = [f for f in page["files"] if f["file"] in ids]
            if not chosen:
                raise ValueError("Those downloads aren't on the page any more. Read the page again.")
            home = os.path.join(self.MTS_FOLDER, self._folder_name(page["title"]))
            add, used = [], set()
            for k, f in enumerate(chosen):
                if stopped():
                    return
                job["text"] = f"Downloading from Mod The Sims ({k + 1} of {len(chosen)})…"
                job["progress"] = 0.6 * k / len(chosen)
                name = re.sub(r'[\\/:*?"<>|]', "_", f["name"])
                dest = os.path.join(work, "dl", str(f["file"]), name)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                data = ccsources._get(f["url"])
                savebackup.check_space(incoming, len(data), "this download")
                with open(dest, "wb") as out:
                    out.write(data)
                try:
                    pkgs = ccsources.unpack(dest, os.path.join(work, "x", str(f["file"])))
                except (ValueError, OSError, zipfile.BadZipFile) as e:
                    skipped.append(f"{f['name']}: {said_why(e)}")
                    continue
                for p in sorted(pkgs, key=lambda p: os.path.basename(p).lower()):
                    base = os.path.basename(p)
                    stem, ext = os.path.splitext(base)
                    pick, n = base, 2
                    while pick.lower() in used or os.path.exists(os.path.join(folder, home, pick)):
                        pick, n = f"{stem} ({n}){ext}", n + 1
                    used.add(pick.lower())
                    add.append([os.path.join(home, pick), p])
            if not add:
                raise ValueError("None of those downloads has a file the game reads (a .package) in it."
                                 + (f" {skipped[0]}" if skipped else ""))
            if stopped():
                return
            job["text"] = "Checking your custom content with it in…"
            job["progress"] = 0.7
            overlay = dict((rel, pkg) for rel, pkg in add)
            game = self._game_index().ready()
            cache = self._cc_cache(inst_id, folder)
            before = {(f["kind"], tuple(f["files"])) for f in ccscan.scan(folder, game, stop=stopped, cache=cache)["findings"]}
            after = ccscan.scan(folder, game, overlay=overlay, stop=stopped, cache=cache)
            new = [f for f in after["findings"] if (f["kind"], tuple(f["files"])) not in before and set(f["files"]) & set(overlay)
                   and f["level"] in ("problem", "note")]
            damaged = []
            if ccscan.deep_available():
                from studio import cc_deep
                job["text"] = "Looking inside every file…"
                job["progress"] = 0.9
                for rel, pkg in add:
                    found = cc_deep.problems(pkg, limit=1)
                    if found:
                        damaged.append({"file": rel, "detail": found[0]})
            if stopped():
                return
            item = {"title": page["title"], "page": number, "replace": [], "add": add, "_page": page, "kept": [],
                    "reason": f"added from Mod The Sims: {page['title']}"}
            gate = self._gate_for(inst_id, "install", add)   # (phase 4c) the one gate's checks and gauge
            job.update(state="ready", progress=1.0, text="", items=[{k: v for k, v in item.items() if k != "_page"}],
                       skipped=skipped, problems=[f for f in new if f["level"] == "problem"], gate=gate,
                       notes=[f for f in new if f["level"] == "note"], damaged=damaged, folder=home, _items=[item])
        except InterruptedError:
            return
        except (OSError, ValueError, zipfile.BadZipFile) as e:
            log.warning("Getting a Mod The Sims download ready failed: %s", e)
            job.update(state="error", error=friendly(e, "get the download ready"))
            shutil.rmtree(work, ignore_errors=True)
        except Exception:  # noqa: BLE001
            log.exception("Getting a Mod The Sims download ready failed")
            job.update(state="error", error="Something went wrong. The details are in the tracker's log.")
            shutil.rmtree(work, ignore_errors=True)

    @staticmethod
    def _update_plan(title, number, page, rels, pkgs, folder, every=False, root=""):
        """What one download replaces: a package with the same name as one of yours replaces it; the rest of the
        download's packages are added beside them (only if it replaces something, or the player picked it). `root`: the folder it was unpacked into."""
        def where(p):   # (the tracker's own folder is never named)
            at = os.path.relpath(os.path.dirname(os.path.realpath(p)), os.path.realpath(root)) if root else os.path.basename(os.path.dirname(p))
            return "outside any folder" if at == "." else f"in “{at}”"
        same = {}
        for p in pkgs:   # (2376) one name in two folders is two versions to choose from: the last one went in, unasked
            same.setdefault(os.path.basename(p).lower(), []).append(p)
        for ps in same.values():
            if len({modchanges.sha256(p) for p in ps}) > 1:
                raise ValueError(f"It has more than one {os.path.basename(ps[0])}, {' and '.join(where(p) for p in ps[:3])}: unpack it yourself and choose the one you want.")
        pkgs = [ps[0] for ps in same.values()]
        by_name = {os.path.basename(r).lower(): r for r in rels}
        home = os.path.dirname(rels[0]) if rels else ""
        replace, add = [], []
        for p in pkgs:
            rel = by_name.get(os.path.basename(p).lower())
            (replace if rel else add).append([rel or os.path.join(home, os.path.basename(p)), p])
        if not replace and not every:
            add = []
        for x in [x for x in add if os.path.isfile(os.path.join(folder, x[0]))]:   # (one that isn't linked but is there: replaced, not new)
            add.remove(x)
            replace.append(x)
        return {"title": title, "page": number, "replace": replace, "add": add, "_page": page,
                "kept": sorted(set(rels) - {r for r, _ in replace})}

    def _update_install(self, inst_id, folder):
        job = self.app.updates[inst_id]
        done, errors = [], []
        try:
            items = job.get("_items", [])
            missed, went_in = {n: set(files) for n, files in (job.get("_missed") or {}).items()}, []
            try:   # (Phase 7 item 9) room for all of it first, so a full disk stops it before anything goes in
                savebackup.check_space(folder, sum(os.path.getsize(pkg) for it in items for _, pkg in it["replace"] + it["add"]),
                                       "putting the update into Downloads")
            except (OSError, ValueError) as e:
                return {"installed": [], "errors": [friendly(e, "install it")], **self._mods_status(inst_id)}
            for it in items:
                since, mine, failed = len((self.app.changes.status(inst_id) or {}).get("actions") or []), [], False
                for rel, pkg in it["replace"] + it["add"]:
                    try:
                        mine.append(self.app.changes.install(inst_id, folder, pkg, rel, it.get("reason") or f"update: {it['title']}"))
                    except (OSError, ValueError, InterruptedError) as e:
                        errors.append(f"{rel}: {friendly(e, 'install it')}")
                        failed = True
                        break
                if failed:   # all of one download or none of it: the game never gets half a mod (item 9)
                    if it.get("_file"):
                        missed.setdefault(it["page"], set()).add(it["_file"])
                    if mine:
                        try:
                            self.app.changes.take_back(inst_id, since, note=False)
                            errors.append(f"Nothing from {it['title']} was put in; the files it would have replaced are as they were.")
                        except (OSError, ValueError) as e:
                            errors.append(f"Part of {it['title']} went in and couldn't be taken out again ({friendly(e, 'take it out')}): Undo takes it out.")
                            done += mine
                    continue
                done += mine
                if it.get("page") and it.get("_page"):
                    went_in.append(it)
            for it in went_in:   # (146) once it's known which of a page's downloads went in: only those count as had
                gone = missed.get(it["page"], ())
                self.app.sources.mark_installed(inst_id, it["page"], it["_page"], gone)
                if it["add"]:
                    self.app.sources.link(inst_id, [r for r, _ in it["add"]], it["_page"]["url"], page=it["_page"], missed=gone)
        finally:
            self._update_cleanup(inst_id)
        return {"installed": done, "errors": errors, **self._mods_status(inst_id)}

    def _keep_unavailable(self, inst_id):
        """keep(entry, path) for Changes.confirm: a put-aside file goes to the Mod Archive unless its Mod The Sims
        page still offers it (asked now: the player just clicked). No link, another site, a page that's gone,
        or no answer from Mod The Sims: kept."""
        sources, pages = self.app.sources.all(inst_id), {}

        def keep(entry, path):
            src = sources.get(entry["rel"]) or {}
            number = src.get("page")
            if number:
                if number not in pages:
                    try:
                        pages[number] = {str(f["file"]) for f in ccsources.read_page(number)["files"]}
                    except (OSError, ValueError):
                        pages[number] = set()
                if set(src.get("known") or {}) & pages[number]:
                    return False   # it can be downloaded again
            self.app.archive.add(inst_id, path, entry["rel"], {"url": src["url"], "title": src["title"]} if src else None,
                                 entry.get("reason") or "")
            return True
        return keep

    def _archive_action(self, body):
        inst_id, action = body.get("instance"), body.get("action")
        if not isinstance(inst_id, int) or action not in ("choice", "backup", "backup_stop", "delete_backup", "restore_backup", "archive_restore", "archive_delete"):
            return self._send(400, {"error": "bad request"})
        inst, folder = self._cc_folder(inst_id)
        if not inst:
            return self._send(404, {"error": "That game folder isn't known to the tracker."})
        name, item = body.get("name"), body.get("id")
        if action == "choice":
            value = body.get("value")
            if value not in ("files", "list", "no"):
                return self._send(400, {"error": "bad request"})
            self.store.set_setting(f"cc_backup_{inst_id}", value)
            if value != "no":
                self._backup_start(inst_id, folder, value == "files")
            return self._send(200, {"ok": True})
        if action == "backup":
            self._backup_start(inst_id, folder, bool(body.get("files")))
            return self._send(200, {"ok": True})
        if action == "backup_stop":   # only reads and writes the tracker's own folder: fine with the game open
            job = self.app.backup_jobs.get(inst_id) or {}
            if job.get("state") == "running":
                job["stop"] = True
            return self._send(200, {"ok": True})
        if action == "delete_backup":
            try:
                self.app.backups.delete(inst_id, str(name or ""))
            except ValueError as e:
                return self._send(404, {"error": str(e)})
            return self._send(200, {"ok": True})
        if action == "archive_delete":
            try:
                return self._send(200 if self.app.archive.delete(str(item or "")) else 404, {"ok": True})
            except ValueError as e:   # (item 21) the list can't be read, so it isn't written over
                return self._send(409, {"error": str(e)})
        if self.app.game_open(fresh=True):
            return self._send(409, {"error": game_open_error()})
        if self._searching(inst_id):
            return self._send(409, {"error": self._searching(inst_id), "final": True})
        if action == "archive_restore":   # back into Downloads (the kept copy stays), through a change set
            entry = self.app.archive.get(str(item or ""))
            if not entry or entry.get("game") != inst_id:
                return self._send(404, {"error": "That mod isn't in the Mod archive."})
            try:
                rel = self.app.changes.install(inst_id, folder, entry["path"], entry["rel"], "put back from the Mod archive",
                                               kinds=(os.path.splitext(entry["rel"])[1].lower() or ".package",))
            except (OSError, ValueError) as e:
                return self._send(500, {"error": friendly(e, "put this mod back")})
            return self._send(200, {"installed": [rel]})
        done, others = [], []
        try:   # restore_backup: put back what's missing or different, from a backup that has the files
            rows = self.app.backups.missing(inst_id, str(name or ""), folder)
            missing, sizes = [r[0] for r in rows], {r[0]: r[1] for r in rows}
            # only packages are put back (audit 7.56: a readme or picture in the list stopped it halfway, with a
            # message that read as if nothing had been put back); the others are listed
            others = [m for m in missing if not m.lower().endswith(".package")]
            missing = [m for m in missing if m.lower().endswith(".package")]
            if not missing:
                return self._send(200, {"installed": [], "not_put_back": others})
            if not self.app.backups.info(inst_id, str(name))["with_files"]:
                return self._send(409, {"error": "That backup only has the list of your mods, not the files.", "missing": missing})
            incoming = os.path.join(self.watcher.data_dir, modchanges.ROOT_NAME, "_incoming")
            # all of it checked once before the first file, so it never stops halfway for space; on one drive each
            # file is there twice (unpacked, then in Downloads) until the end (audit P9, SV3)
            total = sum(int(sizes.get(m) or 0) for m in missing)
            savebackup.check_space(folder, total * (2 if safefile.same_volume(incoming, folder) else 1), "putting those files back")
            os.makedirs(incoming, exist_ok=True)
            work = tempfile.mkdtemp(prefix="backup-" + time.strftime("%Y%m%d-%H%M%S-"), dir=incoming)   # own folder (audit P9)
            done = []
            try:
                for rel, path in self.app.backups.extract(inst_id, str(name), missing, work).items():
                    done.append(self.app.changes.install(inst_id, folder, path, rel, f"put back from the backup of {name}"))
            finally:
                shutil.rmtree(work, ignore_errors=True)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as e:
            err = friendly(e, "put back the files from this backup")
            if done:
                err += f" {len(done)} file{'s were' if len(done) > 1 else ' was'} put back first: Undo takes {'them' if len(done) > 1 else 'it'} away again."
            return self._send(400, {"error": err, "installed": done})
        return self._send(200, {"installed": done, "not_put_back": others})

    def _backup_start(self, inst_id, folder, with_files):
        with self.app.ccjob_lock:   # checked and claimed together: two clicks make one backup
            if (self.app.backup_jobs.get(inst_id) or {}).get("state") == "running" or not os.path.isdir(folder):
                return
            job = self.app.backup_jobs[inst_id] = {"state": "running", "files": with_files, "pct": 0}

        def run():
            try:
                self.app.backups.make(inst_id, folder, self.app.sources.all(inst_id), with_files,
                                      lambda f: job.update(pct=round(100 * f)), stop=lambda: job.get("stop"))
                self.app.backup_jobs[inst_id] = {"state": "done", "at": time.time()}
            except InterruptedError:
                self.app.backup_jobs[inst_id] = {"state": "stopped", "at": time.time()}
            except (OSError, ValueError) as e:
                log.warning("A mod-list backup failed: %s", e)
                self.app.backup_jobs[inst_id] = {"state": "error", "error": friendly(e, "make the backup")}
        threading.Thread(target=run, daemon=True, name="cc-backup").start()

    def _mods_status(self, inst_id):
        st = self.app.changes.status(inst_id) if self.app.changes else None
        if not st:
            return {"open": None, "ask": False, "game": self.app.game_open()}
        # only a run of this save folder's own edition answers "Did everything work?" (playing the Legacy
        # Collection says nothing about a change to the Ultimate Collection's custom content)
        inst = next((i for i in self.store.instances() if i["id"] == inst_id), None)
        runs = self.store.game_runs_since(st["made"], install_of_location(inst["path"]) if inst else None)
        played = bool(runs) and not self.app.game_open()
        # (phase 4c) a round of finding the troublemaker is never asked about: "It works" would empty its half
        search = self._halves_owns(inst_id, st)
        return {"open": {k: st[k] for k in ("made", "actions", "folder")}, "played": played, "undoing": bool(st.get("undoing")),
                "ask": played and runs[-1] != st.get("asked_after") and not search, "last_run": runs[-1] if runs else None,
                "game": self.app.game_open(), **({"searching": True} if search else {})}

    def _searching(self, inst_id):
        """(2373) Why Downloads can't be changed now: a round of finding the problem file is open, and anything else done would
        go into it and be undone, unsaid, at the next answer. None when it can."""
        if self._halves_owns(inst_id, self.app.changes.status(inst_id)):
            return "The tracker is finding the problem file, so Downloads stays as it is. Answer or stop the search first."
        return None

    def _halves_owns(self, inst_id, st):
        """True when the open change set is a round of finding the troublemaker (halves.py)."""
        h = self.store.setting(halves.key(inst_id))
        return bool(h and h.get("set") and st and st.get("made") == h["set"])

    @staticmethod
    def _order_clashes(body):
        """The clashes a load order is asked for: [{"files": [2-50 paths], "win": path or None, "chosen": bool}], at
        most 300; None if the body isn't that."""
        cl = body.get("clashes")
        if not isinstance(cl, list) or not cl or len(cl) > 300:
            return None
        out = []
        for c in cl:
            if not isinstance(c, dict):
                return None
            fs, win = c.get("files"), c.get("win")
            if (not isinstance(fs, list) or not 2 <= len(fs) <= 50 or not all(isinstance(f, str) and f for f in fs)
                    or not (win is None or win in fs)):
                return None
            out.append({"files": fs, "win": win, "chosen": bool(c.get("chosen"))})
        return out

    @staticmethod
    def _order_plan(folder, clashes):
        """loadorder.plan for these clashes in this Downloads folder, plus the files that aren't there any more."""
        root = os.path.realpath(folder)
        gone = sorted({f for c in clashes for f in c["files"] if not ccscan.file_in(folder, f)})
        if gone:
            return {"gone": gone[:20], "renames": [], "clashes": []}
        try:
            return {"gone": [], **loadorder.plan(clashes, lambda r: os.path.exists(os.path.join(root, r)))}
        except ValueError as e:
            return {"gone": [], "renames": [], "clashes": [], "error": str(e)}

    def _mods_action(self, body):
        inst_id, action = body.get("instance"), body.get("action")
        if not isinstance(inst_id, int) or action not in ("aside", "load_last", "load_order", "undo", "take_back", "confirm", "later", "stop") or not self.app.changes:
            return self._send(400, {"error": "bad request"})
        if action == "stop":   # Stop while files are being put aside: honoured until the first one moves
            job = self.app.mods_jobs.get(inst_id)
            if job:
                job["stop"] = True
            return self._send(200, {"ok": True})
        inst, folder = self._cc_folder(inst_id)
        if not inst:
            return self._send(404, {"error": "That game folder isn't known to the tracker."})
        if action == "later":
            st = self._mods_status(inst_id)
            self.app.changes.mark_asked(inst_id, st.get("last_run"))
            return self._send(200, {"ok": True})
        if action == "confirm":   # files that can't be downloaded again are kept for good, not binned
            if self._halves_owns(inst_id, self.app.changes.status(inst_id)):
                return self._send(409, {"error": "These files are set aside to find the problem file. Stop the search to put "
                                                 "them back first.", **self._mods_status(inst_id)})
            try:
                kept = self.app.changes.confirm(inst_id, keep=self._keep_unavailable(inst_id))
            except ValueError as e:   # the Recycle Bin said no: the set stays open, so it can be tried again (audit P9)
                return self._send(409, {"error": str(e), **self._mods_status(inst_id)})
            except OSError as e:
                return self._send(500, {"error": friendly(e, "empty the set-aside folder"), **self._mods_status(inst_id)})
            return self._send(200, {"ok": kept is not None, "kept": kept or 0})
        if self.app.game_open(fresh=True):
            return self._send(409, {"error": game_open_error()})
        with self.app.ccjob_lock:   # one put aside or Undo at a time per game folder
            if inst_id in self.app.mods_jobs:
                return self._send(409, {"error": "The tracker is already changing this Downloads folder. Wait for it to finish."})
            job = self.app.mods_jobs[inst_id] = {"stop": False}
        key = f"mods:{inst_id}"

        def prog(f, text):
            self.app.progress[key] = {"pct": round(100 * f), "text": text}
        try:
            busy = action in ("aside", "load_last", "load_order") and self._searching(inst_id)
            if busy:
                return self._send(409, {"error": busy, "final": True, **self._mods_status(inst_id)})
            return self._mods_change(inst_id, folder, action, body, prog, lambda: job["stop"])
        finally:
            self.app.progress.pop(key, None)
            with self.app.ccjob_lock:
                self.app.mods_jobs.pop(inst_id, None)

    def _mods_change(self, inst_id, folder, action, body, prog, stop):
        """Put aside, Load last or Undo, with the game closed (checked by the caller). The page waits and shows prog()."""
        if action == "take_back":   # (8.37, item 20) a message's Undo: only its own steps, and only while they're the newest
            since, upto = body.get("since"), body.get("upto")
            if (not isinstance(since, int) or not isinstance(upto, int) or isinstance(since, bool) or isinstance(upto, bool)
                    or not 0 <= since < upto <= 10000):
                return self._send(400, {"error": "bad request"})
            st = self.app.changes.status(inst_id) or {}
            if self._halves_owns(inst_id, st):
                return self._send(409, {"error": "These files are set aside to find the problem file. Stop the search to put them back.",
                                        **self._mods_status(inst_id)})
            if len(st.get("actions") or []) != upto:
                return self._send(409, {"error": "Downloads has been changed again since, so this step can't be taken back on its own. "
                                                 "Undo at the top of the Downloads check puts everything back.", "later": True, **self._mods_status(inst_id)})
            steps = (st.get("actions") or [])[since:]
            try:
                back = self.app.changes.take_back(inst_id, since)
            except (OSError, ValueError) as e:
                return self._send(409, {"error": friendly(e, "take it back"), **self._mods_status(inst_id)})
            for a in steps[len(steps) - back:]:   # a renamed file's link to its page follows it back
                if a["kind"] == "rename" and os.path.isfile(os.path.join(folder, a["rel"])):
                    self.app.sources.moved(inst_id, a["new"], a["rel"])
            if back < len(steps):
                return self._send(409, {"error": f"{len(steps) - back} file{'' if len(steps) - back == 1 else 's'} changed since, so "
                                                 f"{'it was' if len(steps) - back == 1 else 'they were'} left alone. Undo at the top of the Downloads check puts everything back.",
                                        "taken": back, **self._mods_status(inst_id)})
            return self._send(200, {"taken": back, **self._mods_status(inst_id)})
        if action == "undo":
            st = self.app.changes.status(inst_id) or {}
            try:
                res = self.app.changes.undo(inst_id, prog)
                for a in st.get("actions", []):   # a renamed file's link to its page follows it back
                    if a["kind"] == "rename" and os.path.isfile(os.path.join(folder, a["rel"])):
                        self.app.sources.moved(inst_id, a["new"], a["rel"])
                return self._send(200, res)
            except ValueError as e:   # not enough space to copy a file back, or the set's folder couldn't close (audit P9)
                log.warning("Undo of custom content changes stopped: %s", e)
                msg = str(e) if str(e).startswith("Every file") else f"{e} Files already back stay back: press Undo again to finish."
                return self._send(409, {"error": msg, **self._mods_status(inst_id)})
            except InterruptedError as e:   # (123) the game was opened meanwhile: it says so, and what to do
                return self._send(409, {"error": str(e), "final": True, **self._mods_status(inst_id)})
            except OSError as e:
                log.exception("Undo of custom content changes failed")
                return self._send(500, {"error": f"Couldn't move a file back: {win_reason(e)}. Nothing else was changed. Try again."})
        if action == "load_last":   # rename one file so the game reads it after the others it clashes with
            rel, others = body.get("file"), body.get("others")
            if (not isinstance(rel, str) or not isinstance(others, list) or not others or len(others) > 50
                    or not all(isinstance(o, str) for o in others)):
                return self._send(400, {"error": "bad request"})
            if not ccscan.file_in(folder, rel):
                return self._send(400, {"error": "That file isn't in the Downloads folder any more. Check again first."})
            new = modchanges.load_last_name(os.path.realpath(folder), rel, [o for o in others if o.lower() != rel.lower()] or [rel])
            if not new:
                return self._send(409, {"error": "There's no free name that loads last. Rename it yourself so its name comes after the others."})
            prog(0, "Recording every file in Downloads first, so Undo can put it all back")
            try:
                new = self.app.changes.rename(inst_id, folder, rel, new, str(body.get("reason") or "load last")[:200])
            except ValueError as e:
                return self._send(400, {"error": str(e)})
            except InterruptedError as e:   # the game was opened meanwhile (7.57)
                return self._send(409, {"error": str(e), **self._mods_status(inst_id)})
            except OSError as e:
                log.exception("Renaming custom content failed")
                return self._send(500, {"error": f"Couldn't rename it: {win_reason(e)}. Close anything using it and try again."})
            self.app.sources.moved(inst_id, rel, new)
            return self._send(200, {"renamed": rel, "to": new, **self._mods_status(inst_id)})
        if action == "load_order":   # rename what the suggested order needs, in order, as one change set
            clashes = self._order_clashes(body)
            if clashes is None:
                return self._send(400, {"error": "bad request"})
            plan = self._order_plan(folder, clashes)
            if plan["gone"]:
                return self._send(400, {"error": "Some of these files aren't in the Downloads folder any more. Check again first."})
            if plan.get("error"):
                return self._send(409, {"error": plan["error"]})
            done = []
            for k, (rel, new) in enumerate(plan["renames"]):
                prog(k / max(1, len(plan["renames"])), "Recording every file in Downloads first, so Undo can put it all back" if not k else f"Renaming {k + 1} of {len(plan['renames'])}…")
                try:
                    self.app.changes.rename(inst_id, folder, rel, new, "load order")
                except InterruptedError:   # the game was opened meanwhile, as Load last (audit P9)
                    return self._send(409, {
                        "error": "Couldn't rename the files: The Sims 2 was opened. " + (f"{len(done)} file{'s were' if len(done) > 1 else ' was'} renamed first: Undo puts {'them' if len(done) > 1 else 'it'} back. " if done else "Nothing was changed. ") + "Try again once the game is closed.",
                        "renamed": done, **self._mods_status(inst_id)})
                except (ValueError, OSError) as e:
                    log.warning("Load order stopped at %s: %s", rel, e)
                    why = said_why(e)
                    return self._send(500 if isinstance(e, OSError) else 400, {
                        "error": f"Couldn't rename {os.path.basename(rel)}: {why}. " + (f"{len(done)} other file{'s were' if len(done) > 1 else ' was'} renamed first: Undo puts {'them' if len(done) > 1 else 'it'} back." if done else "Nothing was changed."),
                        "renamed": done, **self._mods_status(inst_id)})
                self.app.sources.moved(inst_id, rel, new)
                done.append([rel, new])
            return self._send(200, {"renamed": done, "clashes": plan["clashes"], **self._mods_status(inst_id)})
        files = body.get("files")
        if not isinstance(files, list) or not files or len(files) > 500 or not all(isinstance(f, str) for f in files):
            return self._send(400, {"error": "bad request"})
        if any(not ccscan.file_in(folder, f) for f in files):
            return self._send(400, {"error": "Some of those files aren't in the Downloads folder any more. Check again first."})
        if body.get("confirm_used") is not True:   # never move what a neighborhood uses without a clear yes
            prog(0, "Checking whether your neighbourhoods use these files")
            names = {h["folder"]: h["name"] for h in self.store.hoods() if h["instance"] == inst_id}
            index = ccdeps.downloads_index(folder)
            wanted = {os.path.normcase(f) for f in files}
            index = {"parts": {k: [r for r in v if os.path.normcase(r) in wanted] for k, v in index["parts"].items()},
                     "objects": {k: [o for o in v if os.path.normcase(o[0]) in wanted] for k, v in index["objects"].items()}}
            index = {"parts": {k: v for k, v in index["parts"].items() if v}, "objects": {k: v for k, v in index["objects"].items() if v}}
            used = ccdeps.dependents(os.path.dirname(folder), index, names, keep=self._cc_parts_file()) if index["parts"] or index["objects"] else {}
            if used:
                return self._send(409, {"error": "Your neighbourhoods use some of these files.", "used": used})
        if stop():
            return self._send(200, {"moved": 0, "stopped": True, **self._mods_status(inst_id)})
        try:
            moved = self.app.changes.put_aside(inst_id, folder, files, str(body.get("reason") or "")[:200], prog, stop)
        except InterruptedError as e:   # stopped before anything moved, or the game was opened meanwhile (7.56)
            if str(e) != "stopped":
                return self._send(409, {"error": str(e), **self._mods_status(inst_id)})
            return self._send(200, {"moved": 0, "stopped": True, **self._mods_status(inst_id)})
        except ValueError as e:   # not enough disk space for a copy to another drive (7.56)
            return self._send(400, {"error": str(e), **self._mods_status(inst_id)})
        except OSError as e:
            log.exception("Putting custom content aside failed")
            before = getattr(e, "set_aside", "")
            return self._send(500, {"error": f"Couldn't move {getattr(e, 'stuck', 'a file')}: {win_reason(e)}. Close anything using it and try again."
                                             + (before + " Undo puts them back." if before else ""), **self._mods_status(inst_id)})
        return self._send(200, {"moved": moved, **self._mods_status(inst_id)})

    def _game_index(self):
        """The game's own resources for the custom content check, kept in a file until the game's packages change."""
        return ccscan.GameIndex(cc.GameParts._packages, cache=os.path.join(self.watcher.data_dir, "game_index.bin"))

    def _cc_saved(self, inst_id):
        return healthline.cc_saved_path(self.watcher.data_dir, inst_id)

    def _cc_cache_file(self, inst_id):
        return os.path.join(self.watcher.data_dir, f"ccscan_cache-{int(inst_id)}.json")

    @staticmethod
    def _cc_cache_sign(folder):
        return os.path.normcase(os.path.realpath(folder))

    def _cc_cache(self, inst_id, folder):
        """What the last custom content check read from each package in this copy's Downloads (audit CS1), or {}.
        A throwaway cache: one for another folder, another reader version or anything unreadable is ignored, and
        each entry is still checked against its file's size and modified time (and its shape) before it's used."""
        return self._cc_records(inst_id, folder) or {}

    def _cc_records(self, inst_id, folder):
        """(2252) _cc_cache's records, or None where there are none to use: an empty Downloads has {}."""
        saved = self._cc_saved_records(inst_id, folder)
        return saved and saved["files"]

    def _cc_saved_records(self, inst_id, folder):
        """The kept file itself, {"files", "left"}, or None where there's none to use."""
        try:
            with open(self._cc_cache_file(inst_id), encoding="utf-8") as f:
                saved = json.load(f)
        except (OSError, ValueError):
            return None
        if (not isinstance(saved, dict) or saved.get("v") != ccscan.CACHE_VERSION
                or saved.get("folder") != self._cc_cache_sign(folder) or not isinstance(saved.get("files"), dict)):
            return None
        return saved

    def _cc_deep_file(self, inst_id):
        return os.path.join(self.watcher.data_dir, f"ccdeep_cache-{int(inst_id)}.json")

    def _cc_parts_file(self):
        """Each Sim's custom content parts, kept between checks and starts (ccdeps)."""
        return os.path.join(self.watcher.data_dir, "ccdeps_parts.json")

    def _cc_deep_cache(self, inst_id, folder):
        """What the last deep check found in each package (ccscan.deep), or {}: only for this folder and version."""
        try:
            with open(self._cc_deep_file(inst_id), encoding="utf-8") as f:
                saved = json.load(f)
        except (OSError, ValueError):
            return {}
        if not isinstance(saved, dict) or saved.get("v") != ccscan.DEEP_CACHE_VERSION or saved.get("folder") != self._cc_cache_sign(folder)                 or not isinstance(saved.get("files"), dict):
            return {}
        return saved["files"]

    def _cc_deep_keep(self, inst_id, folder, files):
        try:
            safefile.write_json(self._cc_deep_file(inst_id), {"v": ccscan.DEEP_CACHE_VERSION, "folder": self._cc_cache_sign(folder), "files": files},
                                separators=(",", ":"))
        except (OSError, TypeError, ValueError) as e:   # only a cache: the check itself still stands
            log.warning("Couldn't keep the deep check's cache: %s", e)

    def _cc_cache_saver(self, inst_id, folder):
        path, sign = self._cc_cache_file(inst_id), self._cc_cache_sign(folder)
        was = self._cc_saved_records(inst_id, folder) or {}

        def save(files):
            try:
                safefile.write_json(path, {"v": ccscan.CACHE_VERSION, "folder": sign, "files": files, "left": self._cc_left(was, files, folder)}, separators=(",", ":"))
            except (OSError, TypeError, ValueError) as e:   # only a cache: the check itself still stands
                log.warning("Couldn't keep the custom content check's cache: %s", e)
        return save

    @staticmethod
    def _cc_left(was, files, folder, now=None):
        """(2267) What the files that have left Downloads since the last check (was, its kept file) changed in the game: {file: {"rec":
        {"beh"}, "t": when it was seen to be gone}}, so an object error from before then can still name one. The newest 50, for 60 days.
        Not one only moved or renamed: another file there has every change of its (2280)."""
        now, out = int(now or time.time()), dict(was["left"]) if isinstance(was.get("left"), dict) else {}
        for rel, e in (was.get("files") or {}).items():
            beh = [b for b in (e["rec"].get("beh") or ()) if b and b[0] == objecterrors.BHAV] if isinstance(e, dict) and isinstance(e.get("rec"), dict) else ()
            if beh and rel not in files and not os.path.lexists(os.path.join(folder, rel)):
                out[rel] = {"rec": {"beh": beh}, "t": now}
        there = [set(map(repr, e["rec"].get("beh") or ())) for e in files.values() if isinstance(e, dict) and isinstance(e.get("rec"), dict)] if out else []
        fresh = [(e["t"], rel) for rel, e in out.items() if rel not in files and isinstance(e, dict) and isinstance(e.get("t"), int) and now - e["t"] < 60 * 86400
                 and not any(have.issuperset(map(repr, (e.get("rec") or {}).get("beh") or ("none",))) for have in there)]
        return {rel: out[rel] for _, rel in sorted(fresh)[-50:]}

    def _cc_kept(self, inst_id):
        """(audit of 8.47, item 27) The few small things other parts of the page want from the kept Downloads report:
        {"custom_names", "known", "started", "finished"}. The whole report was read from the disk for each of them,
        several times a reply; now once, and again only when the file changes."""
        path = self._cc_saved(inst_id)
        none = {"custom_names": None, "known": None, "started": None, "finished": None}
        try:
            st = os.stat(path)
            key = (st.st_mtime_ns, st.st_size)
            hit = _CC_KEPT.get(path)
            if hit and hit[0] == key:
                return hit[1]
            with open(path, encoding="utf-8") as f:
                whole = json.load(f)
            rep = whole.get("report") or {}
            out = {"custom_names": rep.get("custom_names"), "known": rep.get("known"),
                   "started": whole.get("started"), "finished": whole.get("finished")}
        except (OSError, ValueError, AttributeError):
            return none
        _CC_KEPT[path] = (key, out)
        return out

    def _custom_names(self, inst_id):
        """{GUID hex: name} of careers and majors from this copy's custom content, from its last check (audit WC8)."""
        names = self._cc_kept(inst_id)["custom_names"] or {}
        return {k: v for k, v in names.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(names, dict) else {}

    def _game_copy(self, location):
        """What the Downloads check needs to know about the copy of the game a user folder plays (knownmods.find): its
        edition and the known mod program files next to it. Read-only; {} when the install isn't found."""
        try:
            install = face3d.install_for(location)
            if not install:
                return {}
            exe = discovery.game_program(install)
            kind = gamemods.install_kind(install)
            programs = {p["id"] for p in gamemods.plugins(os.path.dirname(exe), kind)} if exe else None
            return {"edition": kind.split("-")[0], "programs": programs}
        except Exception:  # noqa: BLE001 - the check still runs without it
            log.exception("Couldn't tell which copy of the game this Downloads folder belongs to")
            return {}

    def _downloads_known(self, location):
        """The recommended fixes the last Downloads check found in this user folder's Downloads (I-GF2): {recommended
        fix id (gamemods.RECOMMENDED): [files]}. The kept result is read again only when it changes."""
        inst = next((i for i in self.store.instances() if location and discovery.same_path(i["path"], location)), None)
        if not inst:
            return {}
        out = {}
        try:
            for e in self._cc_kept(inst["id"])["known"] or []:
                rid = knownmods.BY_ID.get(e.get("id"), {}).get("recommended") if isinstance(e, dict) else None
                if rid:
                    out.setdefault(rid, []).extend(str(x) for x in (e.get("files") or [])[:20])
        except (AttributeError, TypeError):
            return {}
        return out

    def _time_mods(self, inst_id, hood=None):
        """Known time mods in one copy of the game (audit TM1, E1): from its last custom content check, and from
        tokens Sims carried in its saves (one neighbourhood's, or any of this copy's). {"names", "community",
        "timesync"}: empty for a copy without any."""
        ids = set()
        try:
            ids |= {e.get("id") for e in self._cc_kept(inst_id)["known"] or [] if isinstance(e, dict)}
        except (AttributeError, TypeError):
            pass
        hoods = [hood] if hood else [h["id"] for h in self.store.hoods() if h.get("instance") == inst_id]
        for h in hoods:
            seen = self.store.hood_prefs(h).get("time_mods")
            if isinstance(seen, dict):
                ids |= set(seen)
        mods = [knownmods.BY_ID[i] for i in sorted(ids, key=str) if i in knownmods.BY_ID and knownmods.BY_ID[i].get("time_mod")]
        return {"names": [m["name"] for m in mods], "community": any(m.get("job") == "community time" for m in mods),
                "timesync": any(m.get("timesync") for m in mods)}

    def _cc_last_took(self, inst_id, job):
        """Seconds the last finished check took (for the time-left estimate while the next one runs), or None."""
        if not (job and job.get("state") == "done"):
            job = self._cc_kept(inst_id)
        try:
            took = float(job["finished"]) - float(job["started"])
        except (KeyError, TypeError, ValueError):
            return None
        return round(took, 1) if 0 < took < 6 * 3600 else None

    def _cc_status(self, inst_id):
        inst, folder = self._cc_folder(inst_id)
        if not inst:
            return 404, {"error": "That game folder isn't known to the tracker."}
        job = self.app.ccjobs.get(inst_id)
        # nothing checked since the tracker started, or (8.35) a check stopped or failed: the last result kept from
        # before, if there is one, so a stopped check doesn't hide the last good report (and its Undo banner)
        if not job or job.get("state") in ("stopped", "error"):
            try:
                with open(self._cc_saved(inst_id), encoding="utf-8") as f:
                    kept = json.load(f)
                job = {"state": "done", "progress": 1.0, "saved": True, "report": kept["report"],
                       "started": kept.get("started"), "finished": kept.get("finished"),
                       **({"stopped": True} if job and job["state"] == "stopped" else {}),
                       **({"failed": job.get("error")} if job and job["state"] == "error" else {})}
            except (OSError, ValueError, KeyError, TypeError):
                job = job or {"state": "idle"}
        changed = healthline.downloads_changed_at(folder)   # (Phase 5, P7) Downloads changed since this check?
        return 200, {"game": inst.get("label") or os.path.basename(inst["path"]), "folder": folder,
                     "exists": os.path.isdir(folder), "game_mods": self._first_born(location=inst["path"]),
                     **({"changed_at": round(changed, 1)} if changed else {}),
                     "deep_available": ccscan.deep_available(),
                     **({"shrink": True} if gamegate.SHRINK_IN_GAME else {}),   # (phase 4c: Make smaller, once tested)
                     **{k: v for k, v in job.items() if k != "stop"},
                     **({"elapsed": round(time.time() - job["started"], 1)} if job.get("state") == "running" and job.get("started") else {})}

    # ---------- game stability (read only; see stability.py) ----------
    STAB_DAYS = 30      # crashes listed from the last 30 days
    LEGACY_PROGRAM = "sims2ep9.exe"   # the Legacy Collection's program, in either copy (the EA app's or Steam's)
    STAB_MAX = 10       # at most this many crash reports read

    def _stab_report(self, path):
        try:
            st = os.stat(path)
        except OSError:
            return None
        key = (path, st.st_size, st.st_mtime_ns)
        got = self.app.stab_reports.get(key)
        if got is None:
            if len(self.app.stab_reports) > 200:
                self.app.stab_reports.clear()
            read = stability.read_dump if path.lower().endswith(".dmp") else stability.read_crash
            got = self.app.stab_reports[key] = read(path) or {}
        return got or None

    def _stability(self, inst_id):
        """The game stability answer for one game folder: {"edition", "edition_name", "graphics": rows, "crashes": [...]
        (newest first, last 30 days), "last": the newest crash (any age) with what arrived in Downloads the day
        before, "seen": the last crash the player has seen, "running": the game is open (the last answer is shown
        again, nothing read), "checked"}."""
        inst = next((i for i in self.store.instances() if i["id"] == inst_id), None)
        if not inst:
            return 404, {"error": "That game folder isn't known to the tracker."}
        running = self.app.game_open(fresh=True)
        with self.app.stab_lock:
            kept = self.app.stab_last.get(inst_id)
            if running and not kept:   # (phase 4c) the tracker started while the game runs: the last answer it kept
                kept = self.store.setting(f"stability_last:{inst_id}")
            if running and kept:
                out = kept
            else:
                out = self._stability_read(inst, running)
                self.store.set_setting(f"stability_last:{inst_id}", out)
            self.app.stab_last[inst_id] = out
            now_mem = self._stab_memory(inst, out.get("laa")) if running else None
        out = self._stab_before(inst, out, running)   # (phase 4c) outside the lock: it may walk Downloads
        peak = memory_peak(self.store, face3d.install_for(inst["path"]))
        return 200, {**out, "running": running, "memory_now": now_mem, "memory_peak": peak,
                     "memory_since": self._since_peak(inst["path"], peak) if peak and peak.get("start") else None,   # (phase 4c)
                     "seen": self.store.setting(f"stability_seen:{inst_id}")}

    def _live_link(self, user_dir, on):
        """(Phase 3.1) Put the Live link in (on) or take it out, noting a real change for Tracker's changes (an
        update of a script already there isn't one). bridge.install's answer: False if a foreign file blocks it."""
        was = bridge.installed(user_dir)
        ok = bridge.install(user_dir) if on else bridge.remove(user_dir)
        if ok is not False and bridge.installed(user_dir) != was:
            gamechanges.note_live_link(self.store, user_dir, on)
        return ok

    def _game_changes(self, qs):
        """(Phase 3.1) GET /api/gamechanges?instance=<id>: {"changes": gamechanges.gather, "game": running} for one
        game folder, read from each part's own record."""
        try:
            inst_id = int(qs.get("instance", [""])[0])
        except ValueError:
            return 400, {"error": "bad request"}
        inst = next((i for i in self.store.instances() if i["id"] == inst_id), None)
        if not inst:
            return 404, {"error": "That game folder isn't known to the tracker."}
        got = gamechanges.gather(self.store, self.watcher.data_dir, inst_id, inst["path"], face3d.install_for(inst["path"]),
                                 self.app.changes, self.app.modinstall, bool(STUDIO))
        return 200, {"changes": got, "game": self.app.game_open(fresh=True)}

    def _gate_for(self, inst_id, route, files, replaced=()):
        """(phase 4c) The one gate's report (gamegate.check) for packages about to go into a game folder's Downloads:
        files [(rel, path)], replaced the paths of files they replace (their parts are in the last session's peak
        already, so the same parts don't count again). Read only, each file opened with delete sharing."""
        inst = next((i for i in self.store.instances() if i["id"] == inst_id), None)
        user_dir = inst["path"] if inst else None
        facts, names = [], []
        for rel, path in list(files)[:gamegate.MAX_FILES]:
            try:
                facts.append(gamegate.inspect_file(path))
            except (OSError, dbpf.Damaged):
                facts.append(None)
            names.append(os.path.basename(rel))
        skip = set()
        for path in list(replaced)[:gamegate.MAX_FILES]:
            try:
                old = gamegate.inspect_file(path)
            except (OSError, dbpf.Damaged):
                continue
            skip |= {t["key"] for t in old["textures"]} | {m["key"] for m in old["meshes"]}
        peak = memory_peak(self.store, face3d.install_for(user_dir)) if user_dir else None
        return gamegate.check(route, facts, peak=peak, reduction=gamegate.material_detail(user_dir) if user_dir else None,
                              skip=frozenset(skip), names=names)

    def _halves(self, body):
        """(phase 4c item 4) POST /api/halves {instance, action}: "status"; "start" {scope: "all" or "new" (since the
        last session without a crash), include_used}; "answer" {still}; "stop". Each round puts the next half aside
        through the change set (after Undo of the last round's), with the game closed; once the file is found, or
        it isn't any of them, everything goes back. "stop" puts everything back too. halves.py keeps the count."""
        inst_id, action = body.get("instance"), body.get("action")
        if not isinstance(inst_id, int) or action not in ("status", "start", "answer", "stop") or not self.app.changes:
            return self._send(400, {"error": "bad request"})
        inst, folder = self._cc_folder(inst_id)
        if not inst:
            return self._send(404, {"error": "That game folder isn't known to the tracker."})
        k = halves.key(inst_id)
        state = self.store.setting(k)
        if action == "status":
            return self._send(200, {"halves": halves.public(state)})
        if action == "answer" and (not state or state.get("result") or not isinstance(body.get("still"), bool)):
            return self._send(400, {"error": "bad request"})
        if action == "stop" and (not state or not state.get("set")):
            self.store.set_setting(k, None)
            return self._send(200, {"halves": None})
        if self.app.game_open(fresh=True):
            return self._send(409, {"error": game_open_error()})
        with self.app.ccjob_lock:
            if inst_id in self.app.mods_jobs:
                return self._send(409, {"error": "The tracker is already changing this Downloads folder. Wait for it to finish."})
            self.app.mods_jobs[inst_id] = {"stop": False}
        key = f"mods:{inst_id}"

        def prog(f, text):
            self.app.progress[key] = {"pct": round(100 * f), "text": text}
        try:
            return self._halves_step(inst_id, inst, folder, k, state, action, body, prog)
        finally:
            self.app.progress.pop(key, None)
            with self.app.ccjob_lock:
                self.app.mods_jobs.pop(inst_id, None)

    def _halves_step(self, inst_id, inst, folder, k, state, action, body, prog):
        open_set = self.app.changes.status(inst_id)
        ours = bool(state and state.get("set") and open_set and open_set.get("made") == state["set"])
        if open_set and not ours:
            return self._send(409, {"error": "Finish your other changes to Downloads first: press Undo or “Everything works” at the top of the Downloads check.", "final": True})
        if state and state.get("set") and not open_set and action == "answer":
            self.store.set_setting(k, None)
            return self._send(409, {"error": "The files from this round were put back meanwhile, so it can't count. "
                                             "Start again when you're ready.", "halves": None})
        try:
            if ours:   # the last round's half back first (or everything, to stop or once it's over)
                self.app.changes.undo(inst_id, prog, note=False)
                state["set"] = None
                self.store.set_setting(k, state)
            if action == "stop":
                self.store.set_setting(k, None)
                return self._send(200, {"halves": None, **self._mods_status(inst_id)})
            if action == "start":
                state = self._halves_start(inst_id, inst, folder, body, prog)
                if isinstance(state, tuple):
                    return self._send(*state)
            else:
                state = halves.answer(state, body["still"])
            if state["result"]:
                self.store.set_setting(k, state)
                return self._send(200, {"halves": halves.public(state), **self._mods_status(inst_id)})
            half = halves.next_half(state)
            moved = self.app.changes.put_aside(inst_id, folder, half,
                                               f"finding the problem file, round {state['round'] + 1}", prog)
            st = self.app.changes.status(inst_id) or {}
            state = dict(state, aside=half, set=st.get("made"))
            self.store.set_setting(k, state)
            return self._send(200, {"halves": halves.public(state), "moved": moved, **self._mods_status(inst_id)})
        except InterruptedError as e:   # the game was opened meanwhile: what moved is in the set, Undo puts it back
            return self._send(409, {"error": str(e), **self._mods_status(inst_id)})
        except ValueError as e:
            return self._send(400, {"error": str(e), **self._mods_status(inst_id)})
        except OSError as e:
            log.exception("Finding the troublemaker: a file couldn't move")
            return self._send(500, {"error": f"Couldn't move a file: {win_reason(e)}. "
                                             "Undo puts back anything moved.", **self._mods_status(inst_id)})

    def _halves_start(self, inst_id, inst, folder, body, prog):
        """The suspects for a new search, or (code, body) to refuse."""
        scope = body.get("scope", "all")
        if scope not in ("all", "new"):
            return 400, {"error": "bad request"}
        if scope == "new":
            good = playcheck.last_good(self.store, face3d.install_for(inst["path"]))
            if not good:
                return 409, {"error": "The tracker hasn't seen a session without a crash yet, so it can't tell what's "
                                      "new. Search all of Downloads instead."}
            since = good["start"]
        else:
            since = 0
        files = [r for r, _p in playcheck.new_since(folder, since, halves.MOST)[0]]
        left = 0
        if files and body.get("include_used") is not True:
            prog(0, "Checking whether your neighbourhoods use these files")
            names = {h["folder"]: h["name"] for h in self.store.hoods() if h["instance"] == inst_id}
            index = ccdeps.downloads_index(folder)
            used = set(ccdeps.dependents(os.path.dirname(folder), index, names, keep=self._cc_parts_file())) if index["parts"] or index["objects"] else set()
            used = {os.path.normcase(u) for u in used}
            kept = [f for f in files if os.path.normcase(f) not in used]
            left, files = len(files) - len(kept), kept
        if not files:
            return 409, {"error": "There are no files to search" + (": your neighbourhoods use all of them." if left else ".")}
        return halves.start(files, left, scope, used=body.get("include_used") is True)

    def _shrink(self, body):
        """(phase 4c item 3) POST /api/shrink {instance, file, go}. Without go, read only: what making the file's
        textures smaller would do (texshrink.plan with odd=True: too big, odd sizes, no smaller sizes) and whether it's
        switched on. With go, and only once it's switched on (gamegate.SHRINK_IN_GAME, after a shrunk texture has
        been tested in the game) and with the game closed: a smaller copy is made in the tracker's own folder, read
        back by the gate, and put in through the change set (modchanges.install), which keeps the original; Undo
        brings it back. One change to a Downloads folder at a time."""
        inst_id, rel = body.get("instance"), body.get("file")
        if not isinstance(inst_id, int) or not isinstance(rel, str):
            return self._send(400, {"error": "bad request"})
        inst, folder = self._cc_folder(inst_id)
        if not inst:
            return self._send(404, {"error": "That game folder isn't known to the tracker."})
        full = ccscan.file_in(folder, rel)
        if not full or not full.lower().endswith(".package"):
            return self._send(400, {"error": "That file isn't in the Downloads folder any more. Check again first."})
        rel = os.path.relpath(full, os.path.realpath(folder))
        if not body.get("go"):
            try:
                got = texshrink.plan(full, odd=True)
            except (OSError, dbpf.Damaged, texshrink.CantShrink) as e:
                return self._send(400, {"error": friendly(e, "look at this file's textures"), "final": not isinstance(e, OSError)})
            return self._send(200, {"plan": got, "on": gamegate.SHRINK_IN_GAME})
        if not gamegate.SHRINK_IN_GAME:
            return self._send(409, {"error": "Couldn't make the textures smaller: this waits for its test in the game. "
                                             "Nothing was changed."})
        if self._searching(inst_id):
            return self._send(409, {"error": self._searching(inst_id), "final": True})
        if self.app.game_open(fresh=True):
            return self._send(409, {"error": game_open_error()})
        with self.app.ccjob_lock:
            if inst_id in self.app.mods_jobs:
                return self._send(409, {"error": "The tracker is already changing this Downloads folder. Wait for it to finish."})
            self.app.mods_jobs[inst_id] = {"stop": False}
        key = f"mods:{inst_id}"
        incoming = os.path.join(self.watcher.data_dir, modchanges.ROOT_NAME, "_incoming")
        work = None
        try:
            self.app.progress[key] = {"pct": None, "text": "Making the textures smaller…"}
            os.makedirs(incoming, exist_ok=True)
            work = tempfile.mkdtemp(prefix="shrink-", dir=incoming)
            out = os.path.join(work, os.path.basename(full))
            got = texshrink.shrink(full, out, odd=True)
            if not got["textures"]:
                return self._send(200, {"done": False, "plan": got})
            gate = self._gate_for(inst_id, "shrink", [(rel, out)], replaced=[full])
            if gate["ok"]:   # (owner, 20 Dec) each texture it changed keeps the rules for files the tracker writes
                facts, changed = gamegate.inspect_file(out), {t["name"] for t in got["textures"]}
                bad = gamegate.written_problems(dict(facts, textures=[t for t in facts["textures"] if t["name"] in changed]))
                gate = dict(gate, ok=not bad, problems=gate["problems"] + bad)
            if not gate["ok"]:
                return self._send(400, {"error": f"Couldn't make the textures smaller: {gate['problems'][0]}. Nothing was changed."})
            before = len((self.app.changes.status(inst_id) or {}).get("actions") or [])
            done = self.app.changes.install(inst_id, folder, out, rel, "textures made smaller")
            st = self._mods_status(inst_id)   # (8.37, item 20) its message's Undo takes back only these steps
            return self._send(200, {"done": True, "plan": got, "installed": [done], "steps": len((st.get("open") or {}).get("actions") or []) - before, **st})
        except (OSError, ValueError, dbpf.Damaged, texshrink.CantShrink) as e:
            return self._send(400, {"error": friendly(e, "make the textures smaller"), "final": isinstance(e, (dbpf.Damaged, texshrink.CantShrink))})
        finally:
            self.app.progress.pop(key, None)
            if work:
                shutil.rmtree(work, ignore_errors=True)
            with self.app.ccjob_lock:
                self.app.mods_jobs.pop(inst_id, None)

    def _memory_peak(self, qs):
        """(Phase 3.2) GET /api/memorypeak?hood=<key> or ?instance=<id>: {"peak": memory_peak or None} for the game
        that plays it, so Make for the game and the installers can warn before adding more."""
        location = None
        if qs.get("hood"):
            hood_dir = self.watcher.hood_path(qs["hood"][0])
            location = discovery.user_dir_of(hood_dir) if hood_dir else None
        elif qs.get("instance"):
            try:
                inst_id = int(qs["instance"][0])
            except ValueError:
                return 400, {"error": "bad request"}
            location = next((i["path"] for i in self.store.instances() if i["id"] == inst_id), None)
        peak = memory_peak(self.store, face3d.install_for(location)) if location else None
        try:   # (phase 4c) what's about to be added, in bytes, at the player's Material Detail and at Medium
            adds = max(0, min(1 << 40, int(qs.get("adds", ["0"])[0])))
            medium = int(qs["medium"][0]) if qs.get("medium") else None
        except ValueError:
            return 400, {"error": "bad request"}
        out = {"peak": peak, "gauge": gamegate.gauge(peak, adds, medium) if location else None}
        if qs.get("since") and location and peak and peak.get("start"):   # (phase 4c) what's arrived since that session
            out["since"] = self._since_peak(location, peak)
        return 200, out

    def _since_peak(self, user_dir, peak):
        """(phase 4c) The packages added to a game folder's Downloads since its last measured session started, through
        the one gate (playcheck.check): the gauge for the Downloads check and Game stability. Never while the game
        runs (Downloads isn't walked then); kept until Downloads or the peak changes."""
        if self.app.game_open(fresh=True):
            return None
        key = (os.path.normcase(user_dir), peak["start"], peak["mb"], notices.stamp(notices.DOWNLOADS))
        kept = self.app.__dict__.setdefault("since_peak", {})
        if key not in kept:
            if len(kept) > 20:
                kept.clear()
            got = playcheck.check(discovery.downloads_of(user_dir), peak["start"], peak, gamegate.material_detail(user_dir))
            kept[key] = {"count": got["count"], "files": got["files"][:20], "gate": got["gate"]}
        return kept[key]

    STAB_MEM_EVERY = 30   # seconds between two looks at the running game's memory

    def _stab_memory(self, inst, laa):
        """The running game's memory in use, if it's this game folder's game: {"mb", "limit_mb", "near"} or None.
        Asked of Windows at most every 30 seconds (a few milliseconds each; nothing runs inside the game)."""
        now = time.time()
        got = self.app.stab_mem
        if got and now - got[0] < self.STAB_MEM_EVERY:
            proc, mb = got[1], got[2]
        else:
            proc = running_game_process()
            mb = stability.process_memory(proc[2]) if proc else None
            self.app.stab_mem = (now, proc, mb)
        if not proc or mb is None:
            return None
        install = self._first_born(location=inst["path"]).get("install")
        root = stability.game_root(proc[1])
        if not install or not root or os.path.normcase(os.path.realpath(root)) != os.path.normcase(os.path.realpath(install)):
            return None   # another edition's game is the one running
        limit = 4096 if laa else 2048
        return {"mb": mb, "limit_mb": limit, "near": mb >= limit * stability.NEAR_LIMIT}

    def _laa_history(self, program, now):
        """[[since, flag], ...]: the program's 4 GB flag as the tracker has seen it, each from the program file's own
        date (a crash before that date ran an older program file). Kept per program in the settings (phase 4c)."""
        if now is None:
            return None
        k = f"stability_laa:{os.path.normcase(os.path.realpath(program))}"
        hist = self.store.setting(k) or []
        try:
            changed = os.path.getmtime(program)
        except OSError:
            return hist or None
        if not hist or hist[-1][1] != now:
            hist = (hist + [[max(changed, hist[-1][0]) if hist else changed, now]])[-20:]
            self.store.set_setting(k, hist)
        return hist

    CRASH_VISIT_HOURS = 12   # (a lot visit longer than this before a crash isn't trusted to be the one it ended)

    def _crash_visit(self, inst, t):
        """(Phase 5, P15) {"household", "lot", "hood"} of the lot visit the Live link saw going on when the game
        crashed at t (a visit begun before t that no later lot, neighbourhood or game start ended first), or None.
        Read only: the Live link's session file and the tracker's own neighbourhood data."""
        try:
            sessions = bridge.read_sessions(inst["path"])
        except Exception:  # noqa: BLE001
            log_once("crash visit", "Couldn't read the Live link's sessions for a crash")
            return None
        visit = None
        for s in sessions:   # oldest first: the last lot_ready at or before the crash, if nothing ended it before
            if s["t"] > t:
                break
            if s["event"] == "lot_ready" and s.get("family") is not None:
                visit = s
            elif s["event"] in ("lot_loaded", "hood_loaded", "game_started"):
                visit = None
        if not visit or t - visit["t"] > self.CRASH_VISIT_HOURS * 3600:
            return None
        key = self.watcher.hood_key_for(inst["id"], visit.get("folder"))
        h = self.app.live_hood(key) if key else None   # (kept until the game saves the neighbourhood again)
        if not h:
            return None
        h = dict(h, name=next((x["name"] for x in self.store.hoods() if x["id"] == key), None))
        fam = next((f for f in h.get("families") or [] if f.get("id") == visit["family"]), None)
        lot = next((x for x in h.get("lots") or [] if x.get("id") == visit.get("lot")), None)
        if not fam or not fam.get("name"):
            return None
        return {"household": fam["name"], "lot": (lot or {}).get("name") or None, "hood": h.get("name") or None, "home": key}

    def _stab_before(self, inst, out, running):
        """The last crash with what arrived in Downloads the day before (a walk of Downloads, never while the game
        runs, kept per crash) and every route's changes before it. Run outside the stability lock (phase 4c)."""
        last = dict(out["last"]) if out.get("last") else None
        if not last:
            return out
        user_dir = inst["path"]
        install = self._first_born(location=user_dir).get("install")
        akey = (inst["id"], last["file"])
        added = self.app.stab_added.get(akey)
        downloads = discovery.downloads_of(user_dir)
        if added is None and not running and os.path.isdir(downloads):   # a walk of Downloads: never while the game runs
            added = stability.added_before(downloads, stability.local_time(last["when"]))
            self.app.stab_added[akey] = added
        if added and added.get("files") and os.path.isdir(downloads):   # (end plan 1.4) files set aside since aren't listed
            here = [f for f in added["files"] if os.path.isfile(os.path.join(downloads, f))]
            if len(here) < len(added["files"]):
                gone = len(added["files"]) - len(here)
                added = dict(added, files=here, count=max(added["count"] - gone, len(here)),
                             bytes=sum(os.path.getsize(os.path.join(downloads, f)) for f in here)
                             if added["count"] <= len(added["files"]) else added["bytes"])
        if added and (added.get("newest") or {}).get("file") not in (added.get("files") or []):
            added = dict(added, newest=None)   # (set aside since)
        sus = stability.suspect(last, added)
        if sus:   # (17 Dec sitting) a new kind of crash soon after one file arrived: that file is the first to check
            last["suspect"] = sus
            lead = ("a broken 3D mesh, most likely in " if last.get("known") == "broken_mesh"   # (r73)
                    else "it may have come from ")
            last["likely"] = (lead + f"{os.path.basename(sus['file'])}, which arrived in Downloads "
                              f"{sus['minutes']} minute{'' if sus['minutes'] == 1 else 's'} before")
        if added and added.get("files") and self.watcher is not None:   # (end plan 1.3) files Studio made, from its record
            made = madefiles.made_in_downloads(self.watcher.data_dir, user_dir)
            if made:
                added = dict(added, made=[f for f in added["files"] if madefiles.made_of(f, made)])
        last["added"] = added
        if last.get("kind") == "dump" and not last.get("where") and last.get("t") and self.watcher is not None:   # (Phase 5, P15) a crash dump doesn't say where
            vkey = (inst["id"], last["file"])
            if vkey not in self.app.stab_visit:
                self.app.stab_visit[vkey] = self._crash_visit(inst, last["t"])
            if self.app.stab_visit[vkey]:
                last["visit"] = self.app.stab_visit[vkey]
        if self.watcher is not None and last.get("t"):   # (phase 4c) every route into the game, from each part's record
            try:
                every = gamechanges.gather(self.store, self.watcher.data_dir, inst["id"], user_dir, install, self.app.changes,
                                           self.app.modinstall, bool(STUDIO))
                last["changes"] = [{k: e.get(k) for k in ("at", "source", "what", "detail", "undone")}
                                   for e in gamechanges.before(every, last["t"])][:20]
            except Exception:  # noqa: BLE001
                log_once("crash changes", "Couldn't gather the changes before a crash")
        return dict(out, last=last)

    def _stability_read(self, inst, running):
        user_dir = inst["path"]
        gm = self._first_born(location=user_dir)
        install = gm.get("install")
        kind = gamemods.install_kind(install) if install else "unknown"
        edition = kind.split("-")[0]
        exe = None
        if install:
            exe = discovery.game_program(install)
        laa = stability.large_address_aware(exe) if exe else None
        flags = {}   # (phase 4c) program -> (4 GB flag today, its history), for judging each crash by its own limit

        def flag(program):
            k = os.path.normcase(os.path.realpath(program))
            if k not in flags:
                now = laa if exe and k == os.path.normcase(os.path.realpath(exe)) else stability.large_address_aware(program)
                flags[k] = (now, self._laa_history(program, now))
            return flags[k]
        if exe:
            flag(exe)
        logs = stability.config_logs(user_dir)
        gfx = stability.graphics_memory(stability.read_config_log(logs[0][0])) if logs else None
        fix = stability.pink_fix(gm) if install else {}
        rows = stability.graphics_findings(edition, gfx, laa, fix) if install or gfx else []
        names = {h["folder"]: h["name"] for h in self.store.hoods() if h.get("instance") == inst["id"]}
        crashes, cutoff = [], time.time() - self.STAB_DAYS * 86400
        found = []   # (time, path, report): the game's own reports, and on the Legacy Collection its crash dumps
        for path, when in stability.crash_reports(user_dir)[:self.STAB_MAX]:
            r = self._stab_report(path)
            if r:
                found.append((stability.local_time(when), path, r, when))
        if edition == "legacy":
            root = os.path.normcase(os.path.realpath(install)) if install else None
            for path, mtime in stability.dump_reports()[:self.STAB_MAX]:
                r = self._stab_report(path)
                if not r:
                    continue
                prog = stability.game_root(r["program"]) if r.get("program") else None
                if root and prog and os.path.normcase(os.path.realpath(prog)) != root \
                        and os.path.basename(r["program"].replace("\\", "/")).lower() != self.LEGACY_PROGRAM:
                    continue   # (phase 4c: the EA app's and Steam's Legacy Collection share this user folder: both kept)
                t = r.get("time") or mtime
                found.append((t, path, r, tuple(time.localtime(t)[:6])))
        found.sort(key=lambda x: x[0] or 0)
        spots = {}
        for _t, _p, r, _w in found:
            if r.get("offset"):
                k = ((r.get("module") or "").lower(), r["offset"])
                spots[k] = spots.get(k, 0) + 1
        prev = None
        for t, path, r, when in found:   # oldest first, so "the same as before" can be said
            prog = r.get("program") if r.get("kind") == "dump" and r.get("program") else exe
            now, hist = flag(prog) if prog else (laa, None)
            w = stability.crash_words(r, when, now, names, t=t, history=hist)
            w.update(file=os.path.basename(path), code=f"0x{r['code']:08X}", code_name=r.get("code_name"),
                     memory_k=r.get("memory_k"), module=os.path.basename((r.get("module") or "").replace("\\", "/")) or None,
                     offset=r.get("offset"), same_before=stability.same_place(r, prev), recent=bool(t and t >= cutoff),
                     hood=r.get("hood") or names.get(r.get("prefix") or ""), prefix=r.get("prefix"), lot=r.get("lot"), t=t,
                     kind=r.get("kind", "report"), ran=r.get("ran"),
                     same_count=spots.get(((r.get("module") or "").lower(), r.get("offset")), 0) if r.get("offset") else 0)
            crashes.append(w)
            prev = r
        crashes.reverse()
        last = dict(crashes[0]) if crashes else None
        return {"edition": edition, "edition_name": gamemods.edition_name(install) if install else None,
                "installed": bool(install), "graphics": rows, "laa": laa, "gfx": gfx, "fix": fix,
                "crashes": [c for c in crashes if c["recent"]], "last": last, "checked": int(time.time()),
                "object_errors": self._object_errors(inst, cutoff, names)}

    def _object_errors(self, inst, since, names):
        """The game's object error logs explained (objecterrors.explain), by what the last Downloads check read. Never a
        reason for the rest of the stability answer to fail."""
        folder, kept = discovery.downloads_of(inst["path"]), self._cc_kept(inst["id"])
        try:
            if not objecterrors.any_since(inst["path"], since):   # (nearly always: nothing more is read)
                return []
            saved = self._cc_saved_records(inst["id"], folder)
            records = saved and saved["files"]
            got = objecterrors.explain(inst["path"], since, records, folder, kept["known"],
                                       kept["finished"] is not None and records is not None, self._game_has,
                                       saved and saved.get("left"))
            return [dict(g, hood=names.get(g["folder"] or "")) for g in got]
        except Exception:  # noqa: BLE001
            log_once("object errors", "Couldn't explain the object error logs")
            return []

    def _game_has(self, keys):
        """{(group, instance): whether the game has that behaviour itself}, from the index the last Downloads check kept,
        or None without one: it's never made here (it takes many seconds). Answers are kept until the index changes."""
        game = self._game_index()
        try:
            stamp = os.stat(game.cache).st_mtime_ns
        except OSError:
            return None
        kept = self.app.game_has
        if kept.get("stamp") != stamp:
            kept = self.app.game_has = {"stamp": stamp, "keys": {}}
        if not keys <= kept["keys"].keys():
            if game.plan() or not game.found:   # (seconds to make it again: the kept one is out of date)
                return None
            kept["keys"].update({k: game.changes(objecterrors.BHAV, *k) for k in keys})
        return kept["keys"]

    # ---------- neighborhood map (read-only; see hoodmap.py) ----------
    AREA_LABEL = {"university": "University", "downtown": "Downtown", "vacation": "Vacation spot", "shopping": "Shopping district",
                  "secret": "Secret society", "magic": "Magic realm"}

    def _map_folder(self, hood):
        """(folder, file prefix) of a neighbourhood in the game, or of a stored version."""
        if hood.startswith("shelf~"):
            try:
                folder = self.watcher.versions.owner(hood)[0]
            except (ValueError, AttributeError):
                return None, None
        else:
            folder = self.watcher.hood_path(hood)
        return (folder, sims2data.file_prefix(folder)) if folder else (None, None)

    def _map_areas(self, hood, folder, prefix):
        names = {a["file"]: a for a in sims2data.attached_areas(folder, prefix) if a.get("file")}
        out = []
        for key, fname in hoodmap.area_files(folder, prefix):
            a = names.get(fname)
            if a:   # the game's own name for University, Downtown...; its internal one ("Hobbies", "Magic") for the rest
                label = self.AREA_LABEL[a["kind"]] if a["kind"] in ("secret", "magic") or not a["name"] else a["name"]
            else:
                label = (self.store.hood_summary(hood) or {}).get("name") or prefix
            out.append({"key": key, "file": fname, "name": label, "kind": a["kind"] if a else "main"})
        return out

    def _map_import(self, hood, backups):
        """Read who lived where from backups the time slider hasn't seen yet (in the background)."""
        try:
            for k, b in enumerate(backups):
                self.app.map_jobs[hood] = [k, len(backups)]
                try:
                    st = hoodmap.state_from_backup(savebackup.backup_path(self.watcher.data_dir, hood, b["name"]))
                except Exception as e:  # noqa: BLE001 - a damaged backup is left out
                    log.warning("Map: couldn't read backup %s: %s", b["name"], e)
                    st = None
                if st:
                    self.store.add_map_state(hood, b["order"], st, "backup:" + b["name"])
                # remembered even when nobody moved (no new step) or it couldn't be read, so it's read only once
                read = self.store.setting(f"hood:{hood}:map_read", []) or []
                self.store.set_setting(f"hood:{hood}:map_read", (read + [b["name"]])[-500:])
        finally:
            with self.app.map_lock:
                self.app.map_jobs.pop(hood, None)

    def _map_summary(self, hood):
        folder, prefix = self._map_folder(hood)
        if not folder:
            return 404, {"error": "That neighbourhood's folder can't be found right now."}
        states = self.store.map_states(hood)
        if not states:   # tracked before the map existed: start from what the tracker knows now
            data = self.store.hood(hood)
            if data and data.get("lots"):
                self.store.add_map_state(hood, data["stamp"] or time.time(), hoodmap.state_from_data(data), "save")
                states = self.store.map_states(hood)
        done = self.store.map_sources(hood) | {"backup:" + n for n in self.store.setting(f"hood:{hood}:map_read", []) or []}
        todo = [b for b in savebackup.list_backups(self.watcher.data_dir, hood) if "backup:" + b["name"] not in done]
        with self.app.map_lock:
            importing = self.app.map_jobs.get(hood)
            if todo and not importing:
                importing = self.app.map_jobs[hood] = [0, len(todo)]
                threading.Thread(target=self._map_import, args=(hood, todo), daemon=True, name="map-backups").start()
        if states:   # before the first save or backup the tracker has: worked back from its change log
            data = self.store.hood(hood) or {}
            members = {g for lot in states[0]["homes"] for h in hoodmap.homes_on(states[0], lot) for g in h[2]}
            members |= {s["guid"] for s in data.get("sims", []) if s.get("household")}
            household = {s["guid"]: s.get("household", "") for s in data.get("sims", [])}
            rows = [dict(r, household=r["old"] if r["field"] == "household" else household.get(r["subject"], ""))
                    for r in self.store.changes_for(hood, members, ("household", "new", "gone"))]
            states = hoodmap.rebuilt_from_log(states[0], rows) + states
        return 200, {"areas": self._map_areas(hood, folder, prefix), "states": states, "importing": importing,
                     "game": self.app.game_open()}

    def _storybook(self, hood, body):
        """(Phase 7) The family story book as a PDF. The page writes the words (the Timeline's own lines); a
        picture comes only as a reference to this neighbourhood's album, a Sim's portrait or a Studio picture kept
        with one of its Sims, never as a path or a file. Returns (PDF bytes, pictures left out)."""
        def text(v, most):
            if v is None:
                return ""
            if not isinstance(v, str) or len(v) > most:
                raise ValueError
            return v

        def many(v, most):
            if v is None:
                return []
            if not isinstance(v, list) or len(v) > most:
                raise ValueError
            return v

        studio = STUDIO.Scenes(os.path.dirname(os.path.abspath(self.store.path))) if STUDIO else None
        kept = {}

        def picture(ref):
            if not isinstance(ref, dict):
                raise ValueError
            caption, data = text(ref.get("caption"), 300), None
            if "album" in ref:
                name = text(ref["album"], 80)
                if not re.fullmatch(r"snapshot_[0-9a-f]{8}_[0-9a-f]{8}\.jpg", name):
                    raise ValueError
                data = self.store.picture(hood, name)
            elif "face" in ref:
                guid, stage = text(ref["face"], 8), text(ref.get("stage"), 20)
                if not re.fullmatch(r"[0-9a-f]{8}", guid) or stage and stage not in Store.STAGE_ORDER:
                    raise ValueError
                data = self.store.face_stage(hood, guid, stage) if stage else self.store.face(hood, guid)
            elif "studio" in ref:
                pid, guid = text(ref["studio"], 16), text(ref.get("guid"), 8)
                if not re.fullmatch(r"[0-9a-f]{16}", pid) or not re.fullmatch(r"[0-9a-f]{8}", guid):
                    raise ValueError
                if studio is not None:
                    if guid not in kept:
                        kept[guid] = {k["id"] for k in studio.kept(hood, guid)["kept"]}
                    if pid in kept[guid]:
                        try:
                            data = studio.picture(pid)
                        except Exception:   # (the Studio's own "isn't there any more")
                            data = None
            else:
                raise ValueError
            return {"data": data if data is not None else b"", "name": caption or "a picture", "caption": caption}

        try:
            pages, count = [], 0
            for p in many(body.get("pages"), 80):
                if not isinstance(p, dict):
                    raise ValueError
                row = [picture(r) for r in many(p.get("row"), 12)]
                pics = [picture(r) for r in many(p.get("pictures"), 200)]
                count += len(row) + len(pics)
                lists = []
                for part in many(p.get("lists"), 6):
                    if not isinstance(part, dict):
                        raise ValueError
                    items = many(part.get("items"), 600)
                    if not all(isinstance(i, list) and len(i) == 2 for i in items):
                        raise ValueError
                    lists.append({"heading": text(part.get("heading"), 80),
                                  "items": [[text(a, 40), text(b, 600)] for a, b in items]})
                pages.append({"heading": text(p.get("heading"), 200), "paragraphs": [text(x, 4000) for x in many(p.get("paragraphs"), 40)],
                              "row": row, "lists": lists, "pictures": pics})
            if count > 400:
                raise ValueError
            book = {"title": text(body.get("title"), 120), "subtitle": text(body.get("subtitle"), 160), "pages": pages}
        except ValueError:
            return None, None
        data, notes = storybook_pdf.make_bytes(book)
        return data, len(notes)

    def _lot_pictures(self, hood, lot):
        """[{"from": "now" or a backup's name, "at": time}] for one lot, newest first."""
        folder, prefix = self._map_folder(hood)
        out = []
        if not prefix:   # (the neighbourhood's folder has gone: its backups can't be matched by name; audit 20 Dec)
            return out
        now = os.path.join(folder, "Lots", f"{prefix}_Lot{lot}.package")
        if os.path.isfile(now):
            out.append({"from": "now", "at": os.path.getmtime(now)})
        for b in savebackup.list_backups(self.watcher.data_dir, hood):
            try:
                with zipfile.ZipFile(savebackup.backup_path(self.watcher.data_dir, hood, b["name"])) as z:
                    if any(n.lower().endswith(f"/lots/{prefix.lower()}_lot{lot}.package") for n in z.namelist()):
                        out.append({"from": b["name"], "at": b["order"]})
            except (OSError, zipfile.BadZipFile):
                continue
        return out

    def _lot_story(self, hood, lot):
        states = self.store.map_states(hood)
        data = self.store.hood(hood) or {}
        sims = {s["guid"]: s for s in data.get("sims", [])}
        who = set()
        for p in hoodmap.periods(states, lot):
            who.update(p["members"])
        rows = self.store.changes_for(hood, who, hoodmap.STORY_FIELDS)
        story = hoodmap.lot_story(states, lot, rows, sims)
        info = next((x for x in data.get("lots", []) if x.get("id") == lot), None)
        ages = {}
        for r in rows:   # each resident's life stages over time, so the page can show their age then
            if r["field"] == "age":
                ages.setdefault(r["subject"], []).append([r["stamp"], r["old"], r["new"]])
        return {**story, "lot": info, "ages": ages}

    def _image(self, img):
        if not img:
            return self._send(404, {"error": "no picture"})
        ctype = picture_type(img)
        # URLs carry ?v=<save time>, so a new save gets a fresh URL.
        return self._send(200, img, ctype, {"Cache-Control": "private, max-age=86400"})

    def do_GET(self):
        url = urlparse(self.path)
        path, qs = url.path, parse_qs(url.query)
        trusted = self._trusted(write=False)
        if not trusted and not self._opening_the_page(path):
            return self._send(403, {"error": "forbidden"})
        if trusted:   # any website may open the page itself, but only the tracker's own window counts as contact (S3)
            self.watcher.last_contact = time.time()
            if path.startswith("/api/") and path != "/api/ping" and not _served["page"]:
                _served["page"] = True   # the page loaded and is asking for data: this version works, so no
                UPDATER.started()        # rollback is needed any more (the launcher's ping isn't enough)
        if UPDATER.state.get("installed") and path.startswith(("/api/cc/", "/api/face3d/", "/api/lookalikes/", "/api/studio/sim/", "/api/studio/kids/",
                                                               "/api/studio/uses/", "/api/studio/use/", "/api/studio/moves/", "/api/studio/move/",
                                                               "/api/studio/lot.json", "/api/studio/photo/", "/api/studio/wardrobe.json")):
            return self._send(409, {"error": RESTARTING})   # the new version is in place: no new slow work (audit LN1)
        try:
            if STUDIO and path.startswith(("/studio/", "/api/studio/")):
                return STUDIO.handle_get(self, path, qs)
            if path in ("/", "/index.html"):
                body, csp = page()
                if STUDIO:   # (Studio only: its pose model runs as WebAssembly, and a chosen video plays from the page's memory)
                    csp = STUDIO.page_policy(csp)
                return self._send(200, body, "text/html; charset=utf-8", {"Content-Security-Policy": csp})
            if path == "/whats_new.js":   # the What's new list, fetched only when it's opened (page/tours.js)
                with open(os.path.join(HERE, "page", "whats_new.js"), "rb") as f:
                    return self._send(200, f.read(), "text/javascript; charset=utf-8")
            if path == "/favicon.ico":
                return self._send(204, b"", "image/x-icon")
            if path == "/api/ping":   # instance: this run's token, so a launcher quits only its own tracker; home: whose
                return self._send(200, {"app": "sims2-tracker", "version": VERSION, "pid": os.getpid(), "instance": INSTANCE,
                                        "home": HOME})
            if path == "/api/changes":   # (phase 5.4) the change notices' stamps: the page reloads only what they say changed
                return self._send(200, {"changes": notices.stamps(), "preplay": self.app.preplay_warnings()})
            if path == "/api/uiprefs":   # the page's own settings, kept with the tracker's data (uiprefs.py)
                return self._send(200, uiprefs.read(self.store))
            if path == "/api/progress":   # how far a slow request has got (see App.progress)
                return self._send(200, {"progress": self.app.progress.get(qs.get("key", [""])[0][:80])})
            if path == "/api/status":
                w = self.watcher
                return self._send(200, {"progress": w.progress, "deep": w.deep, "version": VERSION, "portable": PORTABLE, "instance": INSTANCE,
                                        "data": os.path.abspath(self.store.path), "instances": self.store.instances(),
                                        "packs": self._packs(), "pack_list": discovery.PACKS, "playing": self._playing(),
                                        "online_only": self._online_only(), "studio": STUDIO.VERSION if STUDIO else None,
                                        "reports": bool(report.RELAY_URL), "issues": report.ISSUES_URL})
            if path == "/api/live":   # the Sims on the lot being played, read through the tracker bridge (live.py)
                return self._send(200, {"live": self._live(), "last": self.app.last_visit})
            if path == "/api/hoods":
                insts = {i["id"]: i for i in self.store.instances()}
                for i in insts.values():   # which edition and store plays each game folder (for its label)
                    own = install_of_location(i["path"])
                    i["edition"] = gamemods.edition_name(own) if own else None
                hoods, stored = [], {}
                for v in self.store.versions():
                    if v["state"] == "stored":
                        stored[v["home"]] = stored.get(v["home"], 0) + 1
                paths = {k: p for k, _, p in self.watcher._hood_dirs()}   # one folder scan per request, not one per hood
                for h in self.store.hoods():
                    inst = insts.get(h["instance"])
                    if not inst or inst["hidden"]:
                        continue
                    row = self.store.live_version(h["id"])
                    hoods.append({**h, "status": self.watcher.status.get(h["id"], "missing"), "version": row["name"] if row else None,
                                  "stored": stored.get(h["id"], 0), "maxis": self.watcher.versions.is_maxis(h["instance"], h["folder"], h.get("name") if h.get("name") != h["folder"] else None),
                                  "backups": len(bks := savebackup.list_backups(self.watcher.data_dir, h["id"])),
                                  "last_backup": bks[0]["made"] if bks else None,
                                  "areas": self._areas(h, paths.get(h["id"])), "copy_of": copy_of(h["folder"], paths.get(h["id"]))})
                # Neighborhoods that are only stored in the tracker right now (none of them in the game),
                # e.g. just after a Fresh Maxis Start, before the game has built the new copy.
                live_ids = {h["id"] for h in self.store.hoods()}
                stored_only = []
                for home, n in sorted(stored.items()):
                    inst = insts.get(int(home.split("~", 1)[0]))
                    if home in live_ids or not inst or inst["hidden"]:
                        continue
                    newest = max((v for v in self.store.versions(home) if v["state"] == "stored"), key=lambda v: v["created"])
                    name = self.store.hood_summary(hoodversions.shelf_key(newest["id"]))["name"] or home.split("~", 1)[1]
                    stored_only.append({"home": home, "instance": inst["id"], "folder": home.split("~", 1)[1], "name": name,
                                        "versions": n, "maxis": self.watcher.versions.is_maxis(inst["id"], home.split("~", 1)[1], name if name != home.split("~", 1)[1] else None)})
                return self._send(200, {"hoods": hoods, "stored_only": stored_only,
                                        "unreadable": [{"instance": int(k.split("~", 1)[0]), "folder": f} for k, f in sorted(self.watcher.unreadable.items())], "instances": list(insts.values()),
                                        "moved": self.watcher.moved.state(), "first": firststart.state(self.watcher),
                                        "deep": {k: self.watcher.deep[k] for k in ("running", "last")}, "progress": self.watcher.progress, "space": self._drives(insts),
                                        "packs": sorted({p for i in self._packs() for p in i["packs"]})})
            if path == "/api/health":
                summary = {k: {"warn": sum(f["level"] == "warn" for f in v["findings"]),
                               "info": sum(f["level"] == "info" for f in v["findings"]),
                               # the titles, so the page can leave out the ones you've hidden ("I know, hide this")
                               "warn_titles": [f["title"] for f in v["findings"] if f["level"] == "warn"]}
                           for k, v in self.store.health().items()}
                locations = {}
                for inst in self.store.instances():
                    if inst["available"] and not inst["hidden"]:
                        locations[inst["id"]] = health.check_location(inst["path"])
                        tm = self._time_mods(inst["id"])
                        if tm["names"]:   # audit TM1: one line, so odd-looking History has an explanation
                            locations[inst["id"]].append(health.time_mod_finding(tm["names"]))
                        lost = sorted(f for k, f in self.watcher.unreadable.items() if k.split("~", 1)[0] == str(inst["id"]))
                        if lost:   # (2364)
                            locations[inst["id"]].append(health.unreadable_finding(lost))
                        if self.store.setting("db_copy_damaged"):   # the tracker's own data: shown with every game folder
                            locations[inst["id"]].append(health.data_copy_finding(self.store.setting("db_copy_damaged")))
                return self._send(200, {"hoods": summary, "locations": locations,
                                        "waiting": sorted(self.watcher._deferred)})   # checks held until the game closes
            if path == "/api/options":
                return self._send(200, options())
            if path == "/api/games":   # every copy of the game (found or added) and which plays each save folder
                return self._send(200, self._games_state())
            m = re.fullmatch(r"/api/cc/([^/]+)", path)
            if m:   # custom content check (read-only; reads the game's parts once, then from a cache)
                hood = self._hood(m.group(1))
                folder = self.watcher.hood_path(hood) if hood else None
                if not folder:
                    return self._send(404, {"error": "That neighbourhood isn't in your game's save folder right now."})
                asked = time.monotonic()
                if not self.app.cc_lock.acquire(blocking=False):
                    # A page reloaded mid-check, or a second window: wait for the running check and share its
                    # result rather than turning the page away (audit S2).
                    if not self.app.cc_lock.acquire(timeout=CC_WAIT):
                        return self._send(409, {"error": "A check is already running. Try again in a moment."})
                    done = self.app.cc_done.get(hood)
                    if done and done[0] >= asked:
                        self.app.cc_lock.release()
                        return self._send(200, done[1])
                key = "cc:" + hood
                try:
                    if self.app.parts is None:
                        self.app.parts = cc.GameParts(self.watcher.data_dir)
                    names = {int(s["guid"], 16): (s["first"], s["last"]) for s in (self.store.hood(hood) or {}).get("sims", [])}
                    location = discovery.user_dir_of(folder)

                    def prog(part, f, text):   # the game's parts (first time only), Downloads, then each Sim
                        start, size = {"game": (0, 50), "dl": (50, 25), "sims": (75, 25)}[part]
                        self.app.progress[key] = {"pct": round(start + size * f), "text": text}
                    game = self.app.parts.ready(lambda f: prog("game", f, "Listing the game's own parts (only the first time)"))
                    result = cc.check(folder, location, game, names, lambda f: prog("sims", f, "Checking each Sim's clothes and hair"),
                                      lambda f: prog("dl", f, "Reading your Downloads folder (only files that changed since last time)"))
                    self.app.cc_done = {hood: (time.monotonic(), result)}   # only the latest is kept
                    return self._send(200, result)
                finally:
                    self.app.progress.pop(key, None)
                    self.app.cc_lock.release()
            if path == "/api/phone":   # the phone view: on or off, and its links
                ph = self.app.phone
                return self._send(200, ph.status() if ph else {"on": False, "links": [], "error": "unavailable"})
            if path == "/api/phone/qr.svg":   # a QR code of one of those links, made here (it holds the private key)
                ph = self.app.phone
                links = ph.status()["links"] if ph else []
                try:
                    link = links[int(qs.get("i", ["0"])[0])]
                except (ValueError, IndexError):
                    return self._send(404, {"error": "The phone view is off."})
                return self._send(200, qr.svg(link).encode(), "image/svg+xml", {"Cache-Control": "no-store"})
            if path == "/api/ccscan/item":   # what one Downloads file is, with a picture from its own texture
                try:
                    inst_id = int(qs.get("instance", [""])[0])
                except ValueError:
                    return self._send(400, {"error": "bad request"})
                inst, folder = self._cc_folder(inst_id)
                full = ccscan.file_in(folder, qs.get("file", [""])[0]) if inst else None
                if not full:
                    return self._send(404, {"error": "That file isn't in the Downloads folder any more."})
                try:
                    d = ccscan.describe(full)
                except (OSError, ValueError, IndexError, struct.error, MemoryError):   # MemoryError: damaged sizes (audit P9)
                    return self._send(200, {"kind": "Unreadable", "details": ["The tracker couldn't read this file."], "names": [], "picture": None})
                pic = d.pop("picture")
                d["picture"] = "data:image/png;base64," + base64.b64encode(pic).decode() if pic else None
                return self._send(200, d)
            if path == "/api/ccsources":   # the page each Downloads file came from, and the update job
                try:
                    inst_id = int(qs.get("instance", [""])[0])
                except ValueError:
                    return self._send(400, {"error": "bad request"})
                job = self.app.updates.get(inst_id) or {"state": "idle"}
                return self._send(200, {"sources": self.app.sources.all(inst_id), "update": {k: v for k, v in job.items() if not k.startswith("_")}})
            if path == "/api/ccsources/pictures":   # a page's pictures, fetched from Mod The Sims only when asked
                try:
                    number = int(qs.get("page", [""])[0])
                    urls = ccsources.read_page(number)["images"][:6]
                    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:   # all at once (audit S2)
                        imgs = list(pool.map(lambda u: ccsources._get(u, 3_000_000), urls))
                    pics = [f"data:{picture_type(img)};base64," + base64.b64encode(img).decode() for img in imgs]
                except (ValueError, OSError) as e:
                    return self._send(200, {"pictures": [], "error": friendly(e, "get the pictures from Mod The Sims")})
                return self._send(200, {"pictures": pics})
            if path == "/api/ccarchive":   # mods kept for good, mod-list backups, and the player's choice about them
                try:
                    inst_id = int(qs.get("instance", [""])[0])
                except ValueError:
                    return self._send(400, {"error": "bad request"})
                inst, folder = self._cc_folder(inst_id)
                if not inst:
                    return self._send(404, {"error": "That game folder isn't known to the tracker."})
                name = qs.get("missing", [""])[0]
                if name:
                    try:
                        return self._send(200, {"missing": self.app.backups.missing(inst_id, name, folder)})
                    except (OSError, ValueError) as e:
                        return self._send(404, {"error": said_why(e)})
                try:   # (8.35) for "Keep a saved mod list?": room on the data folder's drive
                    free = shutil.disk_usage(self.watcher.data_dir).free
                except OSError:
                    free = None
                return self._send(200, {"archive": self.app.archive.list(inst_id), "backups": self.app.backups.list(inst_id),
                                        "choice": self.store.setting(f"cc_backup_{inst_id}"), "job": self.app.backup_jobs.get(inst_id),
                                        "free": free})
            if path == "/api/mods":   # the open custom content change set of one game folder, if any
                try:
                    inst_id = int(qs.get("instance", [""])[0])
                except ValueError:
                    return self._send(400, {"error": "bad request"})
                return self._send(200, self._mods_status(inst_id))
            if path == "/api/mods/pending":   # change sets the game has been played with since (ask if it all works)
                out = []
                for inst in self.store.instances():
                    st = self._mods_status(inst["id"])
                    if st.get("ask") or st.get("undoing"):
                        out.append({"instance": inst["id"], "game": inst.get("label") or os.path.basename(inst["path"]), **st})
                return self._send(200, {"pending": out})
            if path == "/api/ccscan":   # the custom content checker's progress and report for one game folder
                try:
                    inst_id = int(qs.get("instance", [""])[0])
                except ValueError:
                    return self._send(400, {"error": "bad request"})
                code, body = self._cc_status(inst_id)
                return self._send(code, body)
            if path == "/api/gamechanges":   # (phase 3.1) Tracker's changes, from each part's own record
                code, body = self._game_changes(qs)
                return self._send(code, body)
            if path == "/api/memorypeak":   # (phase 3.2) the last session's memory peak, for the warnings
                code, body = self._memory_peak(qs)
                return self._send(code, body)
            if path == "/api/stability":   # game stability: graphics memory, pink soup fix, crashes (read only)
                try:
                    inst_id = int(qs.get("instance", [""])[0])
                except ValueError:
                    return self._send(400, {"error": "bad request"})
                code, body = self._stability(inst_id)
                return self._send(code, body)
            if path == "/api/search":   # Sims by name in every neighborhood you can see
                text = (qs.get("q", [""])[0] or "").strip()[:60]
                if len(text) < 2:
                    return self._send(200, {"sims": []})
                hidden = {i["id"] for i in self.store.instances() if i["hidden"]}
                names = {h["id"]: h["name"] for h in self.store.hoods() if h["instance"] not in hidden}
                found = self.store.search(text, list(names))
                return self._send(200, {"sims": [{**s, "hood_name": names.get(s["hood"], "")} for s in found]})
            if path == "/api/update":
                return self._send(200, {**UPDATER.state, "version": VERSION, "portable": PORTABLE,
                                        "old_python": sys.version.split()[0] if PORTABLE and sys.version_info[:2] < updater.NEW_PYTHON else None,
                                        "auto": self.store.setting("update_auto", True),
                                        "early": self.store.setting("update_early", False) is True, "repo": updater.REPO_URL,
                                        "data_put_back": self.store.setting("data_put_back"), "in_game_folder": IN_GAME_FOLDER,
                                        "previous": UPDATER.previous(), "left": self.store.setting("update_left")})
            if path.startswith("/api/face3d/"):
                return self._face3d(path, qs)
            if path.startswith("/api/lookalikes/"):
                return self._lookalikes(path)
            m = re.fullmatch(r"/api/face/([^/]+)/([0-9a-f]{8})(?:/([A-Za-z%20 ]+))?\.jpg", path)
            if m:
                hood = self._hood(m.group(1))
                if not hood:
                    return self._send(404, {"error": "no such neighbourhood"})
                if m.group(3):
                    return self._image(self.store.face_stage(hood, m.group(2), unquote(m.group(3))))
                return self._image(self.store.face(hood, m.group(2)))
            m = re.fullmatch(r"/api/pic/([^/]+)/(snapshot_[0-9a-f]{8}_[0-9a-f]{8}\.jpg)", path)
            if m:
                hood = self._hood(m.group(1))
                if not hood:
                    return self._send(404, {"error": "no such neighbourhood"})
                return self._image(self.store.picture(hood, m.group(2), thumb="thumb" in qs))
            if path == "/api/versions":
                try:
                    inst = int(qs.get("inst", [""])[0])
                except ValueError:
                    return self._send(400, {"error": "bad request"})
                vm = self.watcher.versions
                game_dir = next((os.path.join(i["path"], "Neighborhoods") for i in self.store.instances() if i["id"] == inst), None)
                return self._send(200, {"hoods": vm.listing(inst), "job": vm.job, "game": self.app.game_open(),
                                        "game_folder": game_dir, "backups_folder": os.path.join(self.watcher.data_dir, savebackup.ROOT_NAME),
                                        "space": self._space(),
                                        "keep": self.store.setting("backup_keep", savebackup.KEEP_DEFAULT), "auto": self.store.setting("backup_auto", True),
                                        "data_copies": self.store.setting("data_copies", "auto"),
                                        "copy_dir": self.store.setting("backup_copy_dir"),
                                        "last": dict(self.watcher.backup_result), "backup_progress": dict(self.watcher.backup_progress),
                                        "restore_checks": {k: self.store.setting("restore_check:" + k) for k, _, _ in self.watcher._hood_dirs()
                                                           if self.store.setting("restore_check:" + k)},
                                        "folder": os.path.join(self.watcher.data_dir, hoodversions.ROOT_NAME)})
            m = re.fullmatch(r"/api/hood/([^/]+)/healthline", path)
            if m:   # (phase 5.7) neighbourhood health on Today: the four checks now and over the last saves
                hood = self._hood(m.group(1))
                if not hood:
                    return self._send(404, {"error": "no such neighbourhood"})
                return self._send(200, {**healthline.answer(self.store, self.watcher.data_dir, hood,
                                                            lambda install: memory_peak(self.store, install)),
                                        "restore_check": self.store.setting("restore_check:" + hood)})   # (Phase 7: Look after's dot)
            m = re.fullmatch(r"/api/hood/([^/]+)/backups", path)
            if m:
                hood = self._hood(m.group(1))
                if not hood:
                    return self._send(404, {"error": "no such neighbourhood"})
                return self._send(200, {"backups": savebackup.list_backups(self.watcher.data_dir, hood),
                                        "busy": self.watcher.backing_up == hood, "progress": self.watcher.backup_progress.get(hood),
                                        "available": bool(self.watcher.hood_path(hood)),
                                        "auto": self.store.setting("backup_auto", True), "keep": self.store.setting("backup_keep", savebackup.KEEP_DEFAULT),
                                        "game": self.app.game_open(), "last": self.watcher.backup_result.get(hood),
                                        "copy_dir": self.store.setting("backup_copy_dir")})
            m = re.fullmatch(r"/api/hood/([^/]+)/map(?:/([A-Za-z0-9]{1,24})\.json)?", path)
            if m:   # the neighborhood map: areas and who lived where over time, or one area's land and lots
                hood = self._hood(m.group(1))
                if not hood:
                    return self._send(404, {"error": "no such neighbourhood"})
                if not m.group(2):
                    code, body = self._map_summary(hood)
                    return self._send(code, body)
                folder, prefix = self._map_folder(hood)
                area = next((a for a in self._map_areas(hood, folder, prefix) if a["key"] == m.group(2)), None) if folder else None
                if not area:
                    return self._send(404, {"error": "That area can't be found."})
                try:
                    return self._send(200, {**area, **hoodmap.read_map(os.path.join(folder, area["file"]))})
                except (OSError, ValueError, struct.error) as e:
                    log.warning("Map: couldn't read %s: %s", area["file"], e)
                    return self._send(500, {"error": "Couldn't read that area's map from the save."})
            m = re.fullmatch(r"/api/hood/([^/]+)/lot/(\d{1,6})/above\.png", path)
            if m:   # a lot seen from above, for the map (from the lot's own file; drawn once per change of the file)
                hood = self._hood(m.group(1))
                if not hood:
                    return self._send(404, {"error": "no such neighbourhood"})
                folder, prefix = self._map_folder(hood)
                key = qs.get("area", ["main"])[0]
                area = next((a for a in self._map_areas(hood, folder, prefix) if a["key"] == key), None) if folder else None
                img = None
                if area:
                    try:
                        lot = next((x for x in hoodmap.read_map(os.path.join(folder, area["file"]))["lots"] if x["id"] == int(m.group(2))), None)
                        if lot:
                            img = hoodmap.cached_lot_from_above(os.path.join(folder, "Lots", f"{prefix}_Lot{lot['id']}.package"), lot)
                    except (OSError, ValueError, IndexError, struct.error) as e:
                        log.info("Map: no picture from above for lot %s: %s", m.group(2), e)
                if not img:
                    return self._send(204, b"", "image/png")
                return self._send(200, img, "image/png", {"Cache-Control": "private, max-age=86400"})
            m = re.fullmatch(r"/api/hood/([^/]+)/lot/(\d{1,6})(?:/(pictures|story)|\.jpg)", path)
            if m:
                hood = self._hood(m.group(1))
                if not hood:
                    return self._send(404, {"error": "no such neighbourhood"})
                lot = int(m.group(2))
                if m.group(3) == "pictures":
                    return self._send(200, {"pictures": self._lot_pictures(hood, lot)})
                if m.group(3) == "story":
                    return self._send(200, self._lot_story(hood, lot))
                src = qs.get("from", ["now"])[0]
                folder, prefix = self._map_folder(hood)
                try:
                    if src == "now":   # (no folder: never a path relative to wherever the tracker started)
                        img = hoodmap.lot_picture(sims2data.Package(os.path.join(folder, "Lots", f"{prefix}_Lot{lot}.package"))) if folder else None
                    elif src in {b["name"] for b in savebackup.list_backups(self.watcher.data_dir, hood)}:
                        img = hoodmap.picture_from_backup(savebackup.backup_path(self.watcher.data_dir, hood, src), lot)
                    else:
                        img = None
                except (OSError, ValueError, zipfile.BadZipFile, struct.error):
                    img = None
                return self._image(img)
            m = re.fullmatch(r"/api/challenges/([^/]+)", path)
            if m:
                hood = self._hood(m.group(1))
                if not hood:
                    return self._send(404, {"error": "no such neighbourhood"})
                return self._send(200, self._challenges(hood))
            m = re.fullmatch(r"/api/hood/([^/]+)/firstborn", path)
            if m:   # is a First-Born Syndrome fix installed in the game that plays this neighborhood? (gamemods.py)
                hood = self._hood(m.group(1))
                if not hood:
                    return self._send(404, {"error": "no such neighbourhood"})
                return self._send(200, self._first_born(hood))
            m = re.fullmatch(r"/api/hood/([^/]+)(?:/(stamp|history|image\.png|health|stats))?", path)
            if m:
                hood = self._hood(m.group(1))
                if not hood:
                    return self._send(404, {"error": "no such neighbourhood"})
                part = m.group(2)
                if part == "stamp":   # "playing": where the game is (the page's Playing now and live needs need it)
                    return self._send(200, {"stamp": self.store.stamp(hood), "progress": self.watcher.progress,
                                        "game": self.app.game_open(), "version": VERSION, "playing": self._playing()})
                if part == "health":
                    return self._send(200, self.store.health(hood) or {"findings": None})
                if part == "stats":
                    return self._send(200, self.store.stats(hood))
                if part == "image.png":
                    return self._image(self.store.hood_image(hood))
                if part == "history":
                    subject = qs.get("subject", [None])[0]
                    try:
                        limit = max(1, min(int(qs.get("limit", ["200"])[0]), 2000))
                    except ValueError:
                        limit = 200
                    if qs.get("past", [""])[0] == "events":   # the Timeline's "Before the tracker" (H3)
                        return self._send(200, {"changes": self.store.past_events(hood)})
                    try:   # one household's, since a time, or the next older ones (105, 106)
                        only = {k: f(qs[k][0]) for k, f in (("fam", int), ("since", float), ("field", str)) if qs.get(k)}
                        if qs.get("before"):
                            t, i = qs["before"][0].split(",")
                            only["before"] = (float(t), int(i))
                    except (ValueError, OverflowError):
                        return self._send(400, {"error": "bad request"})
                    if not 0 <= only.get("fam", 0) < 2**31 or not 0 <= only.get("before", (0, 0))[1] < 2**62:
                        return self._send(400, {"error": "bad request"})
                    changes, older = self.store.history_page(hood, subject, limit, past=qs.get("past", [""])[0] == "1", **only)
                    if qs.get("pics", [""])[0] == "1":   # album pictures on the timeline, on the day they were taken
                        lo, hi = older[0] if older else float("-inf"), only["before"][0] if "before" in only else float("inf")
                        fam = subject.split(":")[1] if subject and subject.startswith("family:") else None
                        fam = int(fam) if fam is not None and fam.lstrip("-").isascii() and fam.lstrip("-").isdigit() else None
                        if subject is None or fam is not None:
                            pics = [{"subject": "family:%d" % p["family"] if p.get("family") is not None else "hood", "stamp": p["taken"],
                                     "field": "picture", "old": p["name"], "new": p.get("caption") or "", "source": "album", "label": "Picture"}
                                    for p in self.store.pictures(hood) if p.get("taken") and lo <= p["taken"] < hi and (fam is None or p.get("family") == fam)]
                            changes = sorted(changes + pics, key=lambda c: -c["stamp"])
                    return self._send(200, {"changes": changes, "older": older})
                data = self.store.hood(hood)
                if data is None:   # removed since the check above
                    return self._send(404, {"error": "no such neighbourhood"})
                data["status"] = self.watcher.status.get(hood, "missing")
                inst_id = next((i["id"] for i in self.store.instances() if hood.startswith(f"{i['id']}~")), None)
                data["time_mods"] = self._time_mods(inst_id, hood) if inst_id is not None else {"names": [], "community": False, "timesync": False}
                data["custom_names"] = self._custom_names(inst_id) if inst_id is not None else {}
                data["warning"] = self.watcher.errors.get(hood)
                data["online_only"] = hood in self.watcher.online_only
                data["read_fails"] = self.watcher.read_fails.get(hood, 0)
                # the game's colour strengths for the Baby Planner's chances (with this game's custom colours, once
                # the 3D faces have read them; the base game's own values until then)
                hood_dir = self.watcher.hood_path(hood)
                data["genetics_catalog"] = face3d.kept_catalog(
                    self.watcher.data_dir, discovery.downloads_of(discovery.user_dir_of(hood_dir)) if hood_dir else None)
                return self._send(200, data)
            m = re.fullmatch(r"/api/export/([^/]+)\.xlsx", path)
            if m:
                hood = self._hood(m.group(1))
                if not hood:
                    return self._send(404, {"error": "no such neighbourhood"})
                data = self.store.hood(hood)
                if data is None:
                    return self._send(404, {"error": "no such neighbourhood"})
                if qs.get("layout", [""])[0] == "pleasantsims":
                    blob = write_workbook(pleasant_sheets(data))
                    fname = re.sub(r"[^A-Za-z0-9 _-]", "", data["name"]) or "Neighborhood"
                    return self._send(200, blob, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                      {"Content-Disposition": f'attachment; filename="{fname} Rotation.xlsx"'})
                rows = export_rows(data)
                width = dict(zip(HEADERS, WIDTHS))
                blob = write_xlsx(rows, sheet_name=data["name"], widths=[width.get(h, 12) for h in rows[0]])
                fname = re.sub(r"[^A-Za-z0-9 _-]", "", data["name"]) or "Neighborhood"
                return self._send(200, blob, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                  {"Content-Disposition": f'attachment; filename="{fname} Tracker.xlsx"'})
            return self._send(404, {"error": "not found"})
        except (ConnectionError, BrokenPipeError):
            return None
        except Exception:  # noqa: BLE001
            log.exception("GET %s failed", path)
            return self._send(500, {"error": "Something went wrong. The details are in the tracker's log."})

    def _packs(self):
        at, val = self.app.packs_cache
        if val is None or time.time() - at > 600:
            val = discovery.installed_packs()
            self.app.packs_cache = (time.time(), val)
        return val

    def _areas(self, h, folder):
        """Areas attached to a neighbourhood (University, Downtown...), from the files next to its main file."""
        if not folder:
            return None
        # (2390: the hidden areas by the names the Map and the menus have for them, not the game's own "Hobbies" and "Magic")
        said = lambda a: self.AREA_LABEL[a["kind"]] if a["kind"] in ("secret", "magic") else a["name"]   # noqa: E731
        return [{"kind": a["kind"], "name": said(a), "lots": a["lots"]} for a in sims2data.attached_areas(folder, h["folder"])]

    def _drives(self, insts):
        """Free space on the drive with the tracker's data and each drive with game saves."""
        drives = {}
        places = [("tracker", self.watcher.data_dir)] + [("game", i["path"]) for i in insts.values()
                                                         if i["available"] and not i["hidden"] and i["enabled"]]
        for kind, path in places:
            drive = safefile.drive_of(path) or path   # junctions followed: a moved Documents folder is on its own drive
            if drive in drives:
                if kind not in drives[drive]["kinds"]:
                    drives[drive]["kinds"].append(kind)
                continue
            free = savebackup.free_space(path)
            if free is not None:
                drives[drive] = {"drive": drive, "free": free, "kinds": [kind]}
        return {"drives": list(drives.values()), "reserve": savebackup.RESERVE}

    def _known_backup_dirs(self):
        """Backup folder names that belong to a neighbourhood the tracker knows: in its data, in a
        watched game folder right now, or a stored version. Anything else is "gone"."""
        d = self.watcher.data_dir
        keys = [h["id"] for h in self.store.hoods()] + [k for k, _, _ in self.watcher._hood_dirs()] \
                + [hoodversions.shelf_key(v["id"]) for v in self.store.versions()]
        # a folder neighbourhoods shared before 7.15 is theirs too (audit WC1)
        return {n for k in keys for n in (savebackup.folder_name(k), savebackup._old_name(k))
                if n == savebackup.folder_name(k) or savebackup.is_shared(os.path.join(d, savebackup.ROOT_NAME, n))}

    def _space(self, fresh=False):
        """What uses room in the tracker's data folder (worked out at most once a minute), and how much is free."""
        at, val = self.app.space_cache
        if val and not fresh and time.time() - at < 60:
            return val
        d = self.watcher.data_dir

        size_of = upkeep.size_of
        known = self._known_backup_dirs()
        backups = kept = kept_extra = safety = orphans = 0
        most = {"kept": 0, "orphans": 0}   # (951: the biggest single thing each tidy-up moves: the Recycle Bin takes them one by one)
        root = os.path.join(d, savebackup.ROOT_NAME)
        for e in (os.scandir(root) if os.path.isdir(root) else []):
            if not e.is_dir() or e.name.startswith("_"):
                continue
            n = size_of(e.path)
            backups += n
            if e.name not in known:
                orphans += n
                most["orphans"] = max(most["orphans"], n)
            zips = sorted((z for z in os.scandir(e.path) if z.name.endswith(".zip")), key=lambda z: savebackup._made(z.name, 0), reverse=True)
            kz = [z for z in zips if savebackup.is_kept(z.name)]
            kept += sum(z.stat().st_size for z in kz)
            kept_extra += sum(z.stat().st_size for z in kz[1:])
            most["kept"] = max([most["kept"], *(z.stat().st_size for z in kz[1:])])
            safety += sum(z.stat().st_size for z in zips if "(before restoring)" in z.name)
        try:
            free = shutil.disk_usage(d).free
        except OSError:
            free = None
        # (stage 10) every other part of the data folder too, each under its own heading (upkeep.HEADINGS)
        val = {**upkeep.sizes(d, HERE if PORTABLE else None), "backups": backups, "kept": kept, "kept_extra": kept_extra,
               "safety": safety, "orphans": orphans, "most": most, "free": free, "bin_room": hoodversions.bin_room(d)}
        self.app.space_cache = (time.time(), val)
        return val

    def _tidy(self, what, for_good=False):
        """Clear out copies nobody needs, to the Recycle Bin: older "kept" backups (the newest of each
        neighbourhood stays), or backup folders of neighbourhoods the tracker no longer has. (stage 10) Or what was
        deleted in Studio ("removed"), or the kept copies of undone made items ("undone"). for_good (802): the player was told
        this drive's Recycle Bin can't take them, and chose to delete them."""
        w = self.watcher
        if for_good:   # (903: the drive looked at again, by the page's own rule: nothing the Bin would take is deleted for good)
            sp = self._space(fresh=True)
            if not (sp["bin_room"] == 0 or (sp[what] if what in ("removed", "undone") else sp["most"][what]) > sp["bin_room"]):
                return self._send(200, {"ok": False, "moved": 0, "failed": 0, "error": "Nothing was deleted: this drive's Recycle Bin can take them now. Press the button again."})
        if what in ("removed", "undone"):
            moved, failed = upkeep.clear(w.data_dir, getattr(upkeep, what)(w.data_dir), upkeep.delete if for_good else upkeep._bin)
            log.info("Cleared %d %s %s (%d couldn't be)", moved, what, "for good" if for_good else "to the Recycle Bin", failed)
            self._space(fresh=True)
            return self._send(200, {"ok": True, "moved": moved, "failed": failed, **({"error": f"{failed} couldn't be cleared "
                              f"(open in another program, or refused by the Recycle Bin), so {'it was' if failed == 1 else 'they were'} kept."} if failed else {})})
        if not w._backup_lock.acquire(blocking=False):
            return self._send(400, {"error": "A backup is being made right now. Try again in a moment."})
        try:
            d = w.data_dir
            root = os.path.join(d, savebackup.ROOT_NAME)
            known = self._known_backup_dirs()
            moved, failed = 0, 0

            def recycle(p):   # one file that can't be moved doesn't stop the rest (audit SV12)
                nonlocal moved, failed
                try:   # (951: only what the Bin can't take goes for good, and only once the player was told)
                    if for_good and upkeep.size_of(p) > hoodversions.bin_room(p):
                        upkeep.delete(p)
                    else:
                        upkeep._bin(p)
                    moved += 1
                except (OSError, ValueError) as e:   # ValueError: the Recycle Bin refused it (audit Part 9)
                    failed += 1
                    log_once("tidy", "Couldn't move %s to the Recycle Bin: %s", p, e)
            for e in (os.scandir(root) if os.path.isdir(root) else []):
                if not e.is_dir() or e.name.startswith("_"):
                    continue
                if what == "orphans" and e.name not in known:
                    recycle(e.path)
                elif what == "kept":
                    zips = sorted((z for z in os.scandir(e.path) if savebackup.is_kept(z.name)),
                                  key=lambda z: savebackup._made(z.name, 0), reverse=True)
                    for z in zips[1:]:
                        recycle(z.path)
            log.info("Tidied %d %s to the Recycle Bin (%d couldn't be moved)", moved, what, failed)
            self._space(fresh=True)
            reply = {"ok": True, "moved": moved, "failed": failed}
            if failed:
                reply["error"] = (f"{failed} couldn't be moved to the Recycle Bin (open in another program, perhaps). "
                                  "The rest were.")
            return self._send(200, reply)
        finally:
            w._backup_lock.release()

    def _versions_action(self, body):
        """Neighbourhood versions: rename, swap into the game, Maxis original, copies, backups, delete."""
        vm, action = self.watcher.versions, body.get("action")
        key = str(body.get("key") or "")
        vid = str(body.get("id") or "")
        home = str(body.get("home") or "")
        good_key = HOOD_KEY_RE.fullmatch(key) or (key.startswith("shelf~") and VERSION_ID_RE.fullmatch(key[6:]))
        need = {"rename": "key", "switch": "id", "maxis": "home", "copy": "home", "from_backup": "key",
                "restore": "key", "backup": "key", "delete": "id", "delete_backup": "key"}.get(action)
        if action == "tidy":
            if body.get("what") not in ("kept", "orphans", "removed", "undone"):
                return self._send(400, {"error": "bad request"})
            return self._tidy(body["what"], body.get("for_good") is True)
        if action == "open":   # show one of the tracker's (or the game's) folders in File Explorer
            what = body.get("what") or "versions"
            folder = None
            if what == "versions":
                folder = os.path.join(self.watcher.data_dir, hoodversions.ROOT_NAME)
            elif what == "data":   # Settings → Your data: the tracker's own folder (tracker.log is there)
                folder = self.watcher.data_dir
            elif what == "backups" and not key:
                folder = os.path.join(self.watcher.data_dir, savebackup.ROOT_NAME)
            elif what == "backups" and good_key:
                folder = savebackup.folder_for(self.watcher.data_dir, key)
            elif what == "version" and good_key:
                try:
                    folder = vm.owner(key)[0]
                except ValueError as e:
                    return self._send(400, {"error": str(e)})
            elif what == "game" and HOOD_KEY_RE.fullmatch(home):
                try:
                    folder = os.path.dirname(vm.game_folder(home))
                except ValueError as e:
                    return self._send(400, {"error": str(e)})
            if not folder:
                return self._send(400, {"error": "bad request"})
            if what in ("versions", "backups"):
                os.makedirs(folder, exist_ok=True)
            if not os.path.isdir(folder):
                return self._send(400, {"error": "That folder isn't there right now."})
            os.startfile(folder)
            return self._send(200, {"ok": True})
        if not need or (need == "key" and not good_key) or (need == "id" and not VERSION_ID_RE.fullmatch(vid)) \
                or (need == "home" and not HOOD_KEY_RE.fullmatch(home)):
            return self._send(400, {"error": "bad request"})
        store_as = body.get("store_as") or None
        backup = str(body.get("backup") or "")
        try:
            if action == "rename":
                vm.rename(key, body.get("name"))
                return self._send(200, {"ok": True})
            if action == "delete":
                v = self.store.version(vid)
                if not v or v["state"] != "stored":
                    return self._send(404, {"error": "That version isn't there any more."})
                if str(body.get("confirm") or "").strip().casefold() != v["name"].strip().casefold():
                    return self._send(400, {"error": "The name you typed doesn't match, so nothing was deleted."})
                vm.start("Delete a version", vm.delete, vid)
            elif action == "switch":
                vm.start("Put a version in the game", vm.switch, vid, store_as)
            elif action == "maxis":
                vm.start("Fresh Maxis start", vm.maxis, home, store_as)
            elif action == "copy":
                vm.start("Making a new version", vm.copy_live, home, hoodversions.clean_name(body.get("name")))
            elif action == "from_backup":
                vm.start("Making a new version from a backup", vm.from_backup, key, backup, hoodversions.clean_name(body.get("name")))
            elif action == "restore":
                vm.start("Restore a backup", vm.restore, key, backup)
            elif action == "delete_backup":
                if backup not in {b["name"] for b in savebackup.list_backups(self.watcher.data_dir, key)}:
                    return self._send(404, {"error": "That backup isn't there any more."})
                if vm.job.get("running") or self.watcher.backing_up == key:
                    return self._send(409, {"error": "Wait until the change that's running has finished, then try again."})
                path = savebackup.backup_path(self.watcher.data_dir, key, backup)
                gone = bool(body.get("for_good")) and upkeep.size_of(path) > hoodversions.bin_room(path)   # (920: the player was told; the drive looked at again, as in 903)
                (upkeep.delete if gone else hoodversions.recycle)(path)
                last = self.watcher.backup_result.get(key)
                if savebackup.is_kept(backup) and last and last.get("kept"):
                    last.pop("kept")   # the notice about the kept backup goes with it
                return self._send(200, {"ok": True, "gone": gone})
            elif action == "backup":
                if not key.startswith("shelf~"):
                    return self._send(400, {"error": "bad request"})
                vm.start("Back up a version", vm.backup_stored, key)
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        return self._send(200, {"ok": True, "started": True})

    def _help_details(self, error="", with_log=True):
        """(phase 4.1) The Copy details for help report, through helpdetails' redactor: names from the tracker's own
        records (Sims, households, neighbourhoods, game copies' labels, Studio's photo Sims and scenes) and the folders
        it knows (game folders, save folders, its own) become numbered stand-ins."""
        red, editions, extra = self._help_parts()
        return helpdetails.report(VERSION + (" (Studio %s)" % STUDIO.VERSION if STUDIO else ""), editions, bool(STUDIO), red,
                                  os.path.join(self.watcher.data_dir, "tracker.log"), error, with_log, extra)

    def _help_parts(self):
        """(redactor, editions found, extra lines) for Copy details for help and Report a problem."""
        data_dir = self.watcher.data_dir
        names = {"Sim": [], "household": [], "neighbourhood": [], "name": [], "user": []}
        try:
            with self.store.lock:
                rows = self.store.conn.execute("SELECT data FROM sims").fetchall()
                fams = self.store.conn.execute("SELECT name FROM families").fetchall()
                hoods = self.store.conn.execute("SELECT name FROM hoods").fetchall()
            for r in rows:
                try:
                    d = json.loads(r[0] or "{}")
                except ValueError:
                    continue
                first, last = str(d.get("first") or "").strip(), str(d.get("last") or "").strip()
                if first and last:
                    names["Sim"].append(first + " " + last)
                for n in (first, last):
                    if len(n) >= 3:
                        names["name"].append(n)
            names["household"] += [r[0] for r in fams if r[0]]
            names["neighbourhood"] += [r[0] for r in hoods if r[0]]
        except Exception as e:  # noqa: BLE001 - a report is still made, just with fewer names hidden
            log.warning("Copy details: couldn't read the names to hide: %s", e)
        roots = {"tracker data": data_dir, "tracker folder": HERE}
        try:
            for n, i in enumerate(self.store.instances(), 1):
                roots["save folder %d" % n] = i["path"]
                if i.get("label"):
                    names["name"].append(i["label"])
        except Exception:  # noqa: BLE001
            pass
        editions = []
        try:
            for n, root in enumerate(discovery.cached_installs(), 1):
                roots["game folder %d" % n] = root
                editions.append(gamemods.edition_name(root))
        except Exception:  # noqa: BLE001
            pass
        if STUDIO:
            try:
                sc = STUDIO._scenes(self)
                names["name"] += [x.get("name") for x in sc.photo_sims()["sims"]] + [x.get("name") for x in sc.list()]
            except Exception:  # noqa: BLE001
                pass
        home = os.path.expanduser("~")
        if home and home != "~":
            roots["user folder"] = home
            names["user"].append(os.path.basename(home.rstrip("\\/")))
        for k in ("USERNAME", "USER"):
            if os.environ.get(k):
                names["user"].append(os.environ[k])
        red = helpdetails.Redactor(names, roots)
        extra = {"Portable": "yes" if PORTABLE else "no"}
        try:
            vs = sorted({str(bridge.script_version(bridge.script_path(i["path"]))) for i in self.store.instances()
                         if os.path.isfile(bridge.script_path(i["path"]))})
            extra["Live link"] = ("bridge " + ", ".join(vs)) if vs else "not installed"
        except Exception:  # noqa: BLE001
            pass
        return red, editions, extra

    def _report(self, body):
        """(phase 4c item 7) POST /api/report. "preview" {summary, details, error, log, instance, crash}: the whole
        report as it would be sent (report.build, names and folders swapped for stand-ins as in Copy details), its
        text, and whether the relay is set up. "send" {report}: the report the player read, checked again
        (report.checked: this install's id and version), then sent to the relay; nothing is sent otherwise."""
        action = body.get("action")
        if action not in ("preview", "send"):
            return self._send(400, {"error": "bad request"})
        if action == "send":
            r = report.checked(body.get("report"), report.client_id(self.store), VERSION)
            if r is None:
                return self._send(400, {"error": "bad request"})
            got = report.send(r)
            if got.get("fault"):
                log.warning("The report service refused a report (%s): %s", got.get("status"), got.get("why"))
            elif not got["ok"] and not got.get("no_relay"):
                log.info("A report couldn't be sent (%s).", got.get("status"))
            return self._send(200, got)
        red, editions, _extra = self._help_parts()
        tail, last = helpdetails.log_tail(os.path.join(self.watcher.data_dir, "tracker.log"), report.LOG_LINES)
        error = " ".join(str(body.get("error") or "").split())[:600]
        last_error = ("Error shown: " + error + "\n" if error else "") + (last or "")
        crash, checks = "", {}
        inst_id = body.get("instance")
        if isinstance(inst_id, int):
            crash, checks = self._report_crash(inst_id, body.get("crash"), red.text)
        r = report.build(report.client_id(self.store), VERSION, helpdetails.windows_version(), editions, bool(STUDIO),
                         red.text(str(body.get("summary") or "")), red.text(str(body.get("details") or "")),
                         red.text(last_error), [red.text(x) for x in tail] if body.get("log", True) is not False else [],
                         crash, checks)
        return self._send(200, {"report": r, "text": report.as_text(r), "relay": bool(report.RELAY_URL),
                                "issues": report.ISSUES_URL})

    def _report_crash(self, inst_id, file, hide):
        """(crash explanation in words for the crash named `file`, or "", {"stability": ..., "downloads": ...}) from
        what Game stability and the last Downloads check already know (read only). hide: the redactor, for the parts
        that come from the player's game (where, the modules); the tracker's own words aren't passed through it."""
        crash, checks = "", {}
        try:
            code, st = self._stability(inst_id)
        except Exception:  # noqa: BLE001 - a report is still made without it
            log_once("report stability", "Couldn't read game stability for a report")
            code, st = 500, {}
        if code == 200:
            every = ([st["last"]] if st.get("last") else []) + list(st.get("crashes") or [])
            c = next((x for x in every if isinstance(file, str) and x.get("file") == file), None)
            if c:
                t = c.get("t")
                when = time.strftime("on %d %b %Y at %H:%M", time.localtime(t)) if t else "at an unknown time"
                parts = [f"The game stopped {when}" + (f", {hide(c['where'])}" if c.get("where") else "") + "."]
                parts.append(f"Code {c.get('code')}" + (f" ({c['code_name']})" if c.get("code_name") else "") + ".")
                if c.get("memory"):
                    parts.append(f"Memory in use: {c['memory'] / (1 << 30):.2f} GB of {c.get('limit_gb')} GB.")
                if c.get("module"):
                    parts.append(f"Stopped inside {hide(c['module'])}" + (f" at {c['offset']}" if c.get("offset") else "") + ".")
                if c.get("suspect"):   # (the file's name stays on this PC)
                    m = c["suspect"]["minutes"]
                    parts.append(f"Possible cause: a file added to Downloads {m} minute{'' if m == 1 else 's'} before.")
                elif c.get("likely"):
                    parts.append(f"Likely: {c['likely']}.")
                if c.get("same_count", 0) > 1:
                    parts.append(f"The same place {c['same_count']} times.")
                if c.get("alongside"):
                    parts.append("Alongside: " + ", ".join(hide(x) for x in c["alongside"][:10]) + ".")
                a = c.get("added") or {}
                if a.get("count"):
                    parts.append(f"{a['count']} file{'' if a['count'] == 1 else 's'} added to Downloads in the day before.")
                crash = " ".join(parts)
            last = st.get("last")
            if not last:
                checks["stability"] = "No crash reports"
            else:
                day = time.strftime("on %d %b %Y", time.localtime(last["t"])) if last.get("t") else "on an unknown day"
                n = len(st.get("crashes") or [])
                checks["stability"] = f"{n} crash{'' if n == 1 else 'es'} in 30 days, the last {day}"
        job = self.app.ccjobs.get(inst_id) or {}
        counts = (job.get("report") or {}).get("counts")
        if isinstance(counts, dict):
            checks["downloads"] = f"{counts.get('problem', 0)} problem{'' if counts.get('problem') == 1 else 's'}, {counts.get('note', 0)} worth a look"
        return crash, checks

    def do_POST(self):
        # Until the body is read, any refusal closes the connection: otherwise a website's form could hide a second
        # request in the body of one that's refused, and it would be read as the next request without the browser's
        # Origin and Sec-Fetch headers (readiness review). A chunked body is never read here, so that closes too.
        self._reading_body = True
        if "Transfer-Encoding" in self.headers:
            self.close_connection = True
        if not self._trusted(write=True):
            return self._send(403, {"error": "forbidden"})
        self.watcher.last_contact = time.time()
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length < 0:
                self.close_connection = True
                return self._send(400, {"error": "bad request"})
            if length > (STUDIO.MAX_BODY if STUDIO and path.startswith("/api/studio/")
                         else BOOK_BODY if path.endswith("/storybook.pdf") else MAX_BODY):
                self.close_connection = True
                return self._send(413, {"error": "too large"})
            try:
                self._reading_body = True
                raw = self.rfile.read(length) or b"{}"
                self._reading_body = False
                body = json.loads(raw, parse_constant=_no_constants)
            except RecursionError:   # absurdly nested JSON: no page ever sends this
                return self._send(400, {"error": "bad request"})
            if not isinstance(body, dict):
                return self._send(400, {"error": "bad request"})
            if UPDATER.state.get("installed") and path not in ("/api/clientlog", "/api/quit", "/api/update"):
                return self._send(409, {"error": RESTARTING})   # the new version is in place: nothing new starts (LN1)
            if STUDIO and path.startswith("/api/studio/"):
                return STUDIO.handle_post(self, path, body)

            # ----- app-level actions -----
            if path == "/api/uiprefs":
                rev = uiprefs.change(self.store, body)
                return self._send(200, {"rev": rev}) if rev is not None else self._send(400, {"error": "bad settings"})
            if path == "/api/clientlog":   # the page's safety net: an error nobody caught, written to tracker.log
                with self.app.cache_lock:   # counted under a lock: two errors at once count as two (S5)
                    n = self.app.client_logged
                    if time.time() - n[1] > 3600:
                        n[:] = [0, time.time()]
                    n[0] += 1
                    count = n[0]
                if count <= 100:   # at most 100 an hour, so a fault in a loop can't fill the log
                    # (audit of 8.47) one line each, so a message can't pass for a line of the tracker's own
                    clip = lambda k, m, nl=" ": re.sub(r"[\x00-\x1f\x7f]+", lambda c: nl if "\n" in c[0] else " ", str(body.get(k) or "")[:m])   # noqa: E731
                    # (8.34) each place in the stack named by its own file (page/table.js:25:13), not the whole page's line
                    log.warning("Page error (%s): %s\n%s", clip("where", 80), clip("message", 500), pagefiles.places(HERE, "    " + clip("stack", 2000, "\n    ")))
                return self._send(200, {"ok": True})
            if path == "/api/gate":   # (phase 4c) the one gate's report for a file the page is about to put back
                inst_id = body.get("instance")
                if not isinstance(inst_id, int) or body.get("route") != "archive" or not isinstance(body.get("id"), str):
                    return self._send(400, {"error": "bad request"})
                entry = self.app.archive.get(body["id"])
                if not entry or entry.get("game") != inst_id:
                    return self._send(404, {"error": "That mod isn't in the Mod archive."})
                return self._send(200, self._gate_for(inst_id, "archive", [(entry["rel"], entry["path"])]))
            if path == "/api/shrink":   # (phase 4c item 3) a Downloads file's textures made smaller: plan, or go
                return self._shrink(body)
            if path == "/api/halves":   # (phase 4c item 4) find the troublemaker by halves
                return self._halves(body)
            if path == "/api/report":   # (phase 4c item 7) Report a problem and Send this crash: preview, then send
                return self._report(body)
            if path == "/api/helpdetails":   # (phase 4.1) Copy details for help: the text, shown before it's copied
                return self._send(200, {"text": self._help_details(str(body.get("error") or "")[:2000], body.get("log", True) is not False)})
            if path == "/api/quit":   # only with this run's token: an older launcher's quit mustn't stop a newer tracker
                if body.get("instance") != INSTANCE:
                    log.info("A request to close another copy of the tracker was ignored.")
                    return self._send(409, {"error": "That was meant for another copy of the tracker.", "ignored": True})
                self._send(200, {"ok": True})
                log.info("Quit requested (%s).", "the launcher" if body.get("from") == "launcher" else "the page")
                request_quit(self.app)
                return None
            if path == "/api/update":
                action = body.get("action")
                if action == "data_seen":   # (audit of 8.47, item 18) the notice about the daily copy was read
                    self.store.set_setting("data_put_back", None)
                    return self._send(200, {"ok": True})
                if action == "check":
                    self.store.set_setting("update_checked", time.time())
                    return self._send(200, UPDATER.check())
                if action == "early":   # (item 56) trial versions too, or not: looked for again at once
                    self.store.set_setting("update_early", body.get("value") is True)
                    self.store.set_setting("update_checked", time.time())
                    return self._send(200, UPDATER.check())
                if action == "auto":
                    self.store.set_setting("update_auto", bool(body.get("value")))
                    return self._send(200, {"ok": True})
                if action == "open":   # only ever this project's own GitHub pages
                    url = UPDATER.state.get("page") if body.get("what") == "release" else updater.REPO_URL
                    if not str(url).startswith(updater.REPO_URL):
                        url = updater.REPO_URL
                    webbrowser.open(url)
                    return self._send(200, {"ok": True})
                if action == "rollback_seen":   # the page said "the previous version was put back"
                    UPDATER.rollback_seen()
                    return self._send(200, {"ok": True})
                if action in ("install", "back"):   # (stage 10) "back": the version before this one, kept since the update
                    busy = busy_with(self.watcher)
                    if busy:
                        return self._send(200, {"ok": False, "waiting": True,   # (8.35) not a failure: the page says so
                                                "message": f"Wait for {busy} to finish, then "
                                                           + ("install the update." if action == "install" else "change versions.")})
                    try:
                        if action == "back":   # (807) the data as it is now is copied first: the other version may write it differently
                            copied = self.store.backup(os.path.join(self.watcher.data_dir, "backups"), keep=self.store.setting("data_copies", "auto"), again=True)
                            ok, message = UPDATER.go_back() if copied else (False, "Couldn't copy your data first, so nothing was changed. "
                                                                            "Check there's free space on the drive, then try again.")
                            if ok:   # the version left isn't offered by a notice (Settings still has it)
                                self.store.set_setting("update_left", VERSION)
                        else:
                            ok, message = UPDATER.install(lambda pct, text: self.app.progress.__setitem__("update", {"pct": pct, "text": text}))
                    finally:
                        self.app.progress.pop("update", None)
                    again = ok and LAUNCHER >= 2 and firststart.has_window_browser()   # (118) the launcher waits only with its own window
                    self._send(200, {"ok": ok, "message": message, "restart": again})
                    if ok:
                        log.info("Closing so the other version starts%s.", " (the launcher starts it)" if again else " next time")
                        request_quit(self.app, must=True)
                    return None
                return self._send(400, {"error": "unknown action"})
            if path == "/api/shortcuts":
                try:
                    made = make_shortcuts()
                except ValueError as e:
                    return self._send(400, {"error": str(e)})
                return self._send(200, {"ok": True, "count": len(made)})
            if path == "/api/gamemods":   # TS2 Extender: install / update / undo / bridge (see modinstall.py, bridge.py)
                return self._gamemods_action(body)
            if path == "/api/oldcopies":   # history from old copies of a neighborhood (see oldcopies.py)
                return self._old_copies(body)
            m = re.fullmatch(r"/api/hood/([^/]+)/firstborn", path)
            if m:   # the owner's own "I've fixed this another way" tick (the tracker changes nothing in the game)
                hood = self._hood(m.group(1))
                if not hood or not isinstance(body.get("confirmed"), bool):
                    return self._send(400, {"error": "bad request"})
                state = self._first_born(hood)
                if not state.get("install"):
                    return self._send(400, {"error": "No Sims 2 install was found on this PC."})
                self.store.set_setting(gamemods.setting_key(state["install"]), body["confirmed"])
                return self._send(200, self._first_born(hood))
            if path == "/api/rescan":
                started = self.watcher.start_deep_scan()
                return self._send(200, {"ok": True, "started": started})
            if path == "/api/games":
                return self._games_action(body)
            if path == "/api/movedsaves":   # (101) the question about moved saves answered, or a join undone
                if body.get("action") not in ("yes", "no", "undo", "seen") or any(type(body[k]) is not int for k in ("old", "new", "id") if body.get(k) is not None):
                    return self._send(400, {"error": "bad request"})
                try:
                    self.watcher.moved.answer(body["action"], body)
                except ValueError as e:
                    return self._send(409, {"error": str(e)})
                if body["action"] != "seen":
                    threading.Thread(target=self.watcher.scan_once, daemon=True).start()
                return self._send(200, {"ok": True, "moved": self.watcher.moved.state()})
            if path == "/api/locations/add":
                # Only Windows' own folder picker: a typed path (e.g. \\server\share) is never accepted here.
                chosen = pick_folder() if body.get("dialog") else None
                if not chosen:
                    return self._send(200, {"ok": False, "cancelled": True})
                loc = discovery.location_for(chosen)
                if not loc:
                    return self._send(400, {"error": "That folder doesn't contain a Sims 2 Neighborhoods folder with any saved neighbourhoods."})
                inst, new = self.store.add_instance(loc, "manual")
                threading.Thread(target=self.watcher.scan_once, daemon=True).start()
                return self._send(200, {"ok": True, "id": inst, "new": new, "path": loc})
            m = re.fullmatch(r"/api/locations/(\d+)", path)
            if m:
                inst = int(m.group(1))
                if body.get("open"):
                    match = [i for i in self.store.instances() if i["id"] == inst and i["available"]]
                    if match:
                        os.startfile(match[0]["path"])  # opens the folder in File Explorer
                    return self._send(200, {"ok": bool(match)})
                fields = {}
                if "label" in body:   # an empty name puts the folder's own name back (audit SV11)
                    fields["label"] = str(body["label"] or "").strip()[:80] or None
                for k in ("enabled", "hidden"):
                    if k in body:
                        fields[k] = 1 if body[k] else 0
                self.store.update_instance(inst, **fields)
                return self._send(200, {"ok": True})

            m = re.fullmatch(r"/api/hood/([^/]+)/storybook\.pdf", path)
            if m:   # (Phase 7) the family story book, made on the player's click, given back to save in Downloads
                hood = self._hood(m.group(1))
                if not hood:
                    return self._send(404, {"error": "no such neighbourhood"})
                data, left = self._storybook(hood, body)
                if data is None:
                    return self._send(400, {"error": "bad request"})
                return self._send(200, data, "application/pdf", {"X-Left-Out": str(left)})

            if path == "/api/versions":
                return self._versions_action(body)
            if path == "/api/game/focus":   # Settings, Comfort: the game gets the mouse and keyboard back (gamefocus.py)
                done, why = gamefocus.give_back(is_game_exe)
                return self._send(200, {"done": done, "why": why})
            if path == "/api/phone":   # switch the phone view on or off, or make a new key (old links stop working)
                ph = self.app.phone
                if not ph or not isinstance(body.get("on", False), bool) or not isinstance(body.get("home", False), bool):
                    return self._send(400, {"error": "bad request"})
                if body.get("new_key"):
                    ph.new_key()
                if body.get("home") and not ph.choose_home():   # (8.44) this network is home
                    return self._send(409, {"error": "This PC isn't on a network right now."})
                if "on" in body:
                    self.store.set_setting("phone_on", body["on"])
                    if body["on"]:
                        ph.start()
                    else:
                        ph.stop()
                return self._send(200, ph.status())
            if path == "/api/ccsources":   # link files to their page, unlink, or check the pages for updates
                return self._sources_action(body)
            if path == "/api/ccupdate":   # get an update ready (download, unpack, check), install it, or cancel
                return self._update_action(body)
            if path == "/api/ccarchive":   # make or delete a mod-list backup, put files back, or delete a kept mod
                return self._archive_action(body)
            if path == "/api/mods":   # put files aside, undo, or confirm it all works (only on a click, game closed)
                return self._mods_action(body)
            if path == "/api/mods/order":   # a suggested load order for the clashes shown: only works it out, changes nothing
                inst_id, clashes = body.get("instance"), self._order_clashes(body)
                if not isinstance(inst_id, int) or clashes is None:
                    return self._send(400, {"error": "bad request"})
                inst, folder = self._cc_folder(inst_id)
                if not inst:
                    return self._send(404, {"error": "That game folder isn't known to the tracker."})
                return self._send(200, self._order_plan(folder, clashes))
            if path == "/api/stability":   # the player has seen a crash (Today's card stays away until the next)
                inst_id, name = body.get("instance"), body.get("seen")
                if not isinstance(inst_id, int) or not isinstance(name, str) or not (stability.CRASH_RE.fullmatch(name) or stability.DUMP_RE.fullmatch(name)):
                    return self._send(400, {"error": "bad request"})
                if not any(i["id"] == inst_id for i in self.store.instances()):
                    return self._send(404, {"error": "That game folder isn't known to the tracker."})
                self.store.set_setting(f"stability_seen:{inst_id}", name)
                return self._send(200, {"ok": True})
            if path == "/api/ccscan":   # start (or stop) a custom content check: it only reads files
                inst_id = body.get("instance")
                if not isinstance(inst_id, int) or body.get("action", "start") not in ("start", "stop", "show", "deep"):
                    return self._send(400, {"error": "bad request"})
                inst, folder = self._cc_folder(inst_id)
                if not inst:
                    return self._send(404, {"error": "That game folder isn't known to the tracker."})
                if body.get("action") == "show":   # File Explorer, with that file picked out (only files in Downloads)
                    full = ccscan.file_in(folder, body.get("file"))
                    if not full:
                        return self._send(400, {"error": "That file isn't in the Downloads folder any more."})
                    show_in_explorer(full)
                    return self._send(200, {"ok": True})
                with self.app.ccjob_lock:
                    job = self.app.ccjobs.get(inst_id)
                    if body.get("action") == "stop":
                        if job and job["state"] == "running":
                            job["stop"] = True
                        return self._send(200, {"ok": True})
                    if job and job["state"] == "running":
                        return self._send(200, {"ok": True, "already": True})
                    self.app.ccjobs[inst_id] = {"state": "running", "progress": 0.0, "started": time.time(),
                                                "last_took": self._cc_last_took(inst_id, job),
                                                **({"deep": True} if body.get("action") == "deep" else {})}
                threading.Thread(target=self._cc_run, args=(inst_id, folder), daemon=True, name="cc-check").start()
                return self._send(200, {"ok": True})

            # ----- per-neighborhood actions -----
            if path == "/api/backup-settings":
                if body.get("first") == "ok":   # (114) the notice about the first backups was read
                    return self._send(200, firststart.seen(self.watcher))
                k = body.get("keep", "auto")   # "auto" (the newest 3 and one a week for a month, 7.56) or how many
                if k != "auto" and not (isinstance(k, int) and not isinstance(k, bool) and 1 <= k <= 20):
                    return self._send(400, {"error": "bad request"})   # (checked before anything is saved)
                if "auto" in body:
                    self.store.set_setting("backup_auto", bool(body["auto"]))
                if "keep" in body:
                    self.store.set_setting("backup_keep", k)
                if "data_copies" in body:   # daily copies of the tracker's own data (notes, history)
                    if body["data_copies"] not in ("auto", 3, 7, 14):
                        return self._send(400, {"error": "bad request"})
                    self.store.set_setting("data_copies", body["data_copies"])
                if body.get("copy_dir") == "pick":
                    chosen = pick_folder("Choose a second place for neighbourhood backups, such as another drive, "
                                         "a USB stick or your OneDrive folder.", new_folder=True)
                    if not chosen:
                        return self._send(200, {"ok": False, "cancelled": True})
                    real = os.path.normcase(os.path.realpath(chosen))
                    games = [os.path.normcase(os.path.realpath(p)) for p in
                             [i["path"] for i in self.store.instances()] + list(discovery.cached_installs())]
                    if any(real == g or real.startswith(g + os.sep) for g in games):   # saves and installs (audit SV9)
                        return self._send(400, {"error": "Choose a folder outside your Sims 2 game folders. "
                                                         "Backups are kept apart from the game so they stay safe."})
                    own = os.path.normcase(os.path.realpath(self.watcher.data_dir))
                    if real == own or real.startswith(own + os.sep):
                        return self._send(400, {"error": "That's inside the tracker's own folder. Choose somewhere else, "
                                                         "ideally another drive."})
                    self.store.set_setting("backup_copy_dir", chosen)
                    return self._send(200, {"ok": True, "copy_dir": chosen})
                if "copy_dir" in body and not body["copy_dir"]:
                    self.store.set_setting("backup_copy_dir", None)
                return self._send(200, {"ok": True})
            m = re.fullmatch(r"/api/challenges/([^/]+)", path)
            if m:
                hood = self._hood(m.group(1))
                if not hood:
                    return self._send(404, {"error": "no such neighbourhood"})
                return self._send(*self._challenge_post(hood, body))
            m = re.fullmatch(r"/api/(notes|looks|goal|journal|prefs|rotation|roundfind|import|backup)/([^/]+)", path)
            if not m:
                return self._send(404, {"error": "not found"})
            action, hood = m.group(1), self._hood(m.group(2))
            if not hood:
                return self._send(404, {"error": "no such neighbourhood"})
            if action == "roundfind":   # which round you're on, from the save or a spreadsheet (see rotimport.py)
                return self._send(*self._round_find(hood, body.get("source")))
            if action == "import":   # a fan-made tracking spreadsheet's notes, order and round (7.55)
                return self._send(*self._import_sheet(hood, body))
            if action == "backup":
                if body.get("compare"):
                    name = str(body["compare"])
                    if name not in {b["name"] for b in savebackup.list_backups(self.watcher.data_dir, hood)}:
                        return self._send(404, {"error": "That backup isn't there any more."})
                    try:
                        with self.watcher.compare_lock:
                            old = savebackup.read_backup(savebackup.backup_path(self.watcher.data_dir, hood, name),
                                                         self.watcher.data_dir)
                    except (ValueError, zipfile.BadZipFile) as e:
                        return self._send(400, {"error": "That backup file is damaged." if isinstance(e, zipfile.BadZipFile) else said_why(e) + "."})
                    now = self.store.hood(hood)
                    if now is None:
                        return self._send(404, {"error": "no such neighbourhood"})
                    return self._send(200, savebackup.compare(old, now["sims"], now["families"],
                                                              savebackup.with_files(self.watcher.hood_path(hood) or "")))
                if self.app.game_open() and not body.get("anyway"):
                    return self._send(200, {"ok": False, "game": True})
                why = self.watcher.start_backup(hood)
                if why == "A backup is already being made.":
                    return self._send(200, {"ok": False, "busy": True})
                if why:
                    return self._send(400, {"error": why})
                return self._send(200, {"ok": True, "started": True})
            if action == "rotation" and "back" in body:
                if not isinstance(body["back"], int) or isinstance(body["back"], bool):
                    return self._send(400, {"error": "bad household"})
                self.store.rotation_add_back(hood, body["back"])
                return self._send(200, {"ok": True})
            if action == "rotation":
                ids = body.get("order") or []
                if not isinstance(ids, list) or len(ids) > 500 or not all(isinstance(x, int) for x in ids):
                    return self._send(400, {"error": "bad order"})
                self.store.set_rotation_order(hood, ids)
                return self._send(200, {"ok": True})
            if action == "prefs":
                value = body.get("value")
                if len(json.dumps(value)) > 20_000:
                    return self._send(413, {"error": "too large"})
                self.store.set_hood_pref(hood, str(body.get("key")), value)
                return self._send(200, {"ok": True})
            if action == "looks":   # rate several Sims at once (those with a face like one you rated)
                keys, value = body.get("keys"), str(body.get("value") or "")
                if not isinstance(keys, list) or len(keys) > 500 or value not in LOOKS + ("",) \
                        or not all(isinstance(k, str) and re.fullmatch(r"[0-9a-f]{8}", k) for k in keys):
                    return self._send(400, {"error": "bad request"})
                notes = self.store.notes(hood)
                done = 0
                for k in keys:   # never over a rating you gave that Sim yourself
                    if notes.get(k, {}).get("looks") in ("pretty", "ugly") and value.endswith("-like"):
                        continue
                    self.store.set_note(hood, k, "looks", value)
                    done += 1
                return self._send(200, {"ok": True, "set": done})
            key = str(body.get("key") or body.get("subject") or body.get("guid") or "")
            if not SUBJECT_RE.fullmatch(key):
                return self._send(400, {"error": "bad subject"})
            if action == "notes":
                field, value = str(body.get("field")), str(body.get("value") or "").strip()[:2000]
                if field not in MANUAL_FIELDS or (field == "looks" and value and value not in LOOKS):
                    return self._send(400, {"error": "bad field"})
                off = body.get("off", [])   # (1436) whose mark this one takes the place of: all in one save, or none of it
                if off and field != "heir" or not isinstance(off, list) or len(off) > 100 or not all(isinstance(k, str) and SUBJECT_RE.fullmatch(k) for k in off):
                    return self._send(400, {"error": "bad request"})
                self.store.set_note(hood, key, field, value, off)
                return self._send(200, {"ok": True})
            if action == "goal":   # a Sim's goal, kept as a goal item in their household's challenge
                title = str(body.get("title") or "").strip()[:80]
                item = body.get("item")
                if item is not None and (not isinstance(item, str) or not re.fullmatch(r"[0-9a-f]{8}", item)):
                    return self._send(400, {"error": "bad item"})
                try:
                    rule = challenges._rule(body.get("rule") or {"kind": "manual"}, "The goal")
                except ValueError as e:
                    return self._send(400, {"error": str(e)})
                err = self.store.set_goal(hood, key, title, rule, item)
                return self._send(400, {"error": err}) if err else self._send(200, {"ok": True})
            text = str(body.get("text") or "").strip()[:20000]
            note_id = body.get("id")
            pics = body.get("pics") or []
            if not isinstance(pics, list) or len(pics) > 40 or not all(isinstance(x, str) and PIC_RE.fullmatch(x) for x in pics):
                return self._send(400, {"error": "bad pictures"})
            if body.get("delete"):
                self.store.delete_note(hood, int(note_id))
                return self._send(200, {"ok": True})
            created = body.get("created")   # a deleted note put back keeps its date (I-PG5)
            if created is not None and (isinstance(created, bool) or not isinstance(created, (int, float))
                                        or not 0 < created <= time.time()):
                return self._send(400, {"error": "bad date"})
            if not text and not pics:
                return self._send(400, {"error": "The note is empty."})
            if note_id:
                since = body.get("since")
                if since is not None and (isinstance(since, bool) or not isinstance(since, (int, float))):
                    return self._send(400, {"error": "bad date"})
                if not self.store.edit_note(hood, int(note_id), text, pics, since):
                    return self._send(409, {"error": "this note was changed somewhere else while you were editing it"})
                return self._send(200, {"ok": True, "id": int(note_id)})
            return self._send(200, {"ok": True, "id": self.store.add_note(hood, key, text, pics, created)})
        except KeyError as e:
            log.warning("POST %s: not found (%s)", path, e, exc_info=True)
            return self._send(404, {"error": "Couldn't do that: something it needed wasn't found (it may have just been "
                                             "deleted). Try again."})
        except (ValueError, TypeError) as e:
            if not isinstance(e, (json.JSONDecodeError, BadInput)):   # bad input, or a mistake in the tracker: logged to find out
                log.warning("POST %s: bad request (%s)", path, e, exc_info=True)
            return self._send(400, {"error": "bad request"})
        except Exception:  # noqa: BLE001
            log.exception("POST %s failed", path)
            return self._send(500, {"error": "Something went wrong. The details are in the tracker's log."})


DEFAULT_PORT = 8722


def tracker_ping(port):
    """What a tracker answering on this port says about itself (/api/ping), or None if it isn't a tracker."""
    import urllib.request
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{port}/api/ping", timeout=2) as r:
            got = json.loads(r.read(4096))
        return got if isinstance(got, dict) and got.get("app") == "sims2-tracker" else None
    except (OSError, ValueError, AttributeError):
        return None


def is_tracker(port, home=None):
    """Is the program answering on this port the tracker? With a home (home_id), only the tracker of that data
    folder counts. (audit of 8.47, item 11) One that doesn't say whose it is no longer does: only trackers from before
    6.89 left it out, and any program answering on the port could be opened in the tracker's window."""
    got = tracker_ping(port)
    return got is not None and (home is None or got.get("home") == home)


PORT_BUSY = "busy"     # claim_port: the port asked for is held by a program that isn't a tracker
PORT_BUSY_EXIT = 3     # main's exit code then: the launcher tries another port and never rolls back an update for it
GAME_FOLDER_EXIT = 5   # main's exit code for a new tracker inside a game folder (1330): the launcher says so (4 is dataopen.DAMAGED_EXIT)


def claim_port(port=None, first=DEFAULT_PORT, tries=78, home=None, settle=5.0):
    """(server, url) on the port asked for. With none asked for (started by hand, Start Tracker.bat), 8722,
    or the next free port if another program has it, rather than opening that program's page.
    (None, url) when this tracker (same data folder, see home_id) is already running there; another copy of the
    tracker, such as a test copy, counts as just another program. (None, None) when no port is free, or when the
    port asked for is taken by another copy of the tracker. (None, PORT_BUSY) when the port asked for is held by
    another program for more than `settle` seconds (Windows can hold a port for a moment after the previous
    tracker closed, as when restarting for an update)."""
    for p in ([port] if port else range(first, first + tries)):
        url = f"http://127.0.0.1:{p}/"  # IPv4 literal: "localhost" may resolve to IPv6 first
        give_up = time.monotonic() + (settle if port else 0)
        while True:
            try:
                return Server(("127.0.0.1", p), Handler), url
            except OSError:
                if is_tracker(p, home):
                    return None, url
                if port and tracker_ping(p):
                    return None, None   # main exits with PORT_BUSY_EXIT: not the new version's fault (audit Part 9)
                if time.monotonic() >= give_up:
                    break
                time.sleep(0.5)
        if port:
            return None, PORT_BUSY
    return None, None


def migrate_backup_names(store, watcher):
    """Audit WC1 (7.15): backup folders of neighbourhoods whose folder names differ only in other characters
    (Ä001 and Ö001) no longer share one folder. Each pre-7.15 folder moves to its own name once, here and on the
    second backup drive; one that more than one neighbourhood used stays, read by all and cleared by none."""
    try:
        keys = ([h["id"] for h in store.hoods()] + [k for k, _, _ in watcher._hood_dirs()]
                + [hoodversions.shelf_key(v["id"]) for v in store.versions()])
        roots = [os.path.join(watcher.data_dir, savebackup.ROOT_NAME)]
        copy_root = store.setting("backup_copy_dir")
        if copy_root and os.path.isdir(os.path.join(copy_root, savebackup.COPY_NAME)):
            roots.append(os.path.join(copy_root, savebackup.COPY_NAME))
        for root in roots:
            if os.path.isdir(root):
                savebackup.migrate_names(root, keys, log.info)
    except Exception:  # noqa: BLE001 - never stops the tracker starting; the old names still read as before
        log.exception("Couldn't check the backup folder names")


def main():
    ap = argparse.ArgumentParser(description="Live Sims 2 neighbourhood tracker")
    ap.add_argument("folders", nargs="*", help="extra Sims 2 folders to watch (found automatically otherwise)")
    ap.add_argument("--port", type=int, help="default 8722, or the next free one if another program has it")
    ap.add_argument("--data", help="folder for tracker.db, logs and backups")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--no-deep-scan", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--exit-when-idle", type=int, default=0, help="quit when no window has been open this many seconds")
    ap.add_argument("--launcher", type=int, default=0, help=argparse.SUPPRESS)   # 2: it restarts the tracker after an update
    ap.add_argument("--studio", action="store_true", help=argparse.SUPPRESS)   # Studio work copies and test builds only
    args = ap.parse_args()
    globals()["LAUNCHER"] = args.launcher
    if _studio_mod and _studio_mod.enabled(["--studio"] if args.studio else []):
        globals()["STUDIO"] = _studio_mod

    data_dir = os.path.abspath(args.data or default_data_dir())
    if args.data and (game := discovery.game_folder_over(data_dir)) and not discovery.tracker_there(data_dir):   # (1188: before anything is made there; 1330: one set up there already goes on, and says to move it)
        print("Couldn't start: %s is inside a game folder (%s). Choose another folder for the tracker's data." % (data_dir, game))
        return GAME_FOLDER_EXIT
    setup_logging(data_dir)

    if args.data:
        globals()["IN_GAME_FOLDER"] = discovery.game_folder_over(data_dir)
    globals()["HOME"] = home_id(data_dir)
    srv, url = claim_port(args.port, home=HOME)
    if srv is None:
        if not url and args.port:
            log.error("Couldn't start: port %d is in use by another copy of the tracker (another data folder). The "
                      "launcher tries another port.", args.port)
            return PORT_BUSY_EXIT   # so the launcher moves on, and never rolls back a good update for it
        if not url:
            log.error("No free port for the tracker between %d and %d.", DEFAULT_PORT, DEFAULT_PORT + 77)
            return 1
        if url == PORT_BUSY:
            log.error("Couldn't start: port %d is used by another program. Close that program or restart the PC, "
                      "then try again.", args.port)
            return PORT_BUSY_EXIT
        log.info("The tracker is already running. Opening it.")
        if not args.no_browser:
            webbrowser.open(url)
        return 0

    try:
        store = dataopen.open_store(os.path.join(data_dir, "tracker.db"), os.path.join(data_dir, "backups"), Store)
    except dataopen.Damaged as e:   # (audit of 8.47, item 18) not the new version's fault, so never a rollback
        log.error("Couldn't start: %s. Nothing was deleted: the file is %s.", e, os.path.join(data_dir, "tracker.db"))
        return dataopen.DAMAGED_EXIT
    except Exception:
        log.exception("Couldn't open the tracker data")
        raise
    os.chdir(data_dir)   # not the app folder, so an update can swap that folder while the tracker runs
    discovery.choose_copy = choose_copy(store)
    discovery.added_folders = lambda: list(store.setting("game_folders", []) or [])
    discovery.choose_for = choose_for(store)
    store.install_of_hood = lambda hood: install_of_location(
        next((i["path"] for i in store.instances() if hood.startswith(f"{i['id']}~")), None))
    for path in safefile.tidy_leftovers(data_dir, HERE):
        log.warning("Removed a half-made file left by a crash: %s", path)
    UPDATER.data_dir = data_dir
    UPDATER.early = lambda: store.setting("update_early", False) is True
    if PORTABLE:
        UPDATER.cleanup()   # this version started: tidy up after the last update
    watcher = Watcher(store, data_dir, args.folders)
    watcher.versions = hoodversions.Manager(store, data_dir, watcher, game_open_now)
    migrate_backup_names(store, watcher)
    if args.no_deep_scan:
        watcher.deep["last"] = time.time()
    watcher.idle_limit = args.exit_when_idle or None
    ph = phone.Phone(store, page=phone_page, extras=lambda hood: phone_extras(srv.app, hood))
    srv.app = watcher.app = App(store, watcher, ph, srv)
    # what a crash cut short is finished in the background: the window opens meanwhile, and the CC and Extender
    # locks keep their buttons waiting until it's done
    threading.Thread(target=srv.app.recover_writes, daemon=True, name="recover").start()
    watcher.start()
    if store.setting("phone_on", False):
        ph.start()

    log.info("Sims 2 Tracker %s  |  data: %s  |  %s", VERSION, data_dir, url)
    if not HEADLESS:
        print("\nReady. Leave this window open while you play. Close it to stop the tracker.\n")
    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        watcher.stop_event.set()
        srv.server_close()
        face3d.end_helpers()   # (audit of 8.47, item 22) nothing left behind that would keep this process open
        log.info("Tracker stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
