"""Shared pieces for the tests. Everything happens in a temporary folder: fake neighborhood folders,
a fresh tracker database and data folder. Real saves are never touched."""
import hashlib
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import time
import unittest
import zipfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
if os.path.join(ROOT, "tools") not in sys.path:
    sys.path.append(os.path.join(ROOT, "tools"))

import realgame  # noqa: E402
realgame.guard()   # (audit item 1117) from here on, no test can change the PC's real game

import ccscan  # noqa: E402
import db  # noqa: E402
import hoodversions  # noqa: E402


def wait_for(test, what="it", timeout=20.0, every=0.02):
    """Wait until test() gives something true and return it; fail with `what` after `timeout` seconds. Long enough
    for a loaded PC running the tests in parallel; it returns as soon as the thing has happened (audit T2)."""
    if isinstance(test, unittest.TestCase):   # (16 Dec: wait_for(self, ...) ran the test inside itself for 100 s and checked nothing)
        raise TypeError("wait_for takes the check first: wait_for(lambda: ..., what)")
    end = time.monotonic() + timeout
    while True:
        got = test()
        if got:
            return got
        if time.monotonic() > end:
            raise AssertionError(f"waited {timeout:g} s for {what}")
        time.sleep(every)


def make_hood(parent, code, marker="v1"):
    """A folder that looks like a neighborhood to the tracker (it only needs the main package)."""
    folder = os.path.join(parent, code)
    os.makedirs(os.path.join(folder, "Characters"), exist_ok=True)
    with open(os.path.join(folder, f"{code}_Neighborhood.package"), "w") as f:
        f.write("pretend neighborhood " + marker)
    with open(os.path.join(folder, "Characters", f"{code}_User00000.package"), "w") as f:
        f.write("pretend Sim " + marker)
    return folder


def read_marker(folder, code):
    with open(os.path.join(folder, f"{code}_Neighborhood.package")) as f:
        return f.read().rsplit(" ", 1)[-1]


def remove_repo(folder):
    """A made-up git project's folder, gone: git marks its own files read-only, which stops a plain rmtree on Windows."""
    import shutil
    import stat

    def writable(do, path, _err):
        os.chmod(path, stat.S_IWRITE)
        do(path)
    if os.path.isdir(folder):
        shutil.rmtree(folder, onexc=writable)


def hide_the_pcs_game(test):
    """(16 Dec, faster builds) The PC's own game isn't seen for the rest of this test: the registry, Steam libraries,
    Epic's list, Games folders and the game's crash dumps give nothing and the remembered installs are forgotten, so
    a test finds only the made-up folders it names (a Steam library, Epic folder or dump folder passed in). 78 tests
    had listed or walked the real install, one of them 1,800 files 163 times. A test class that reads the real game on purpose (and skips without
    it) says why in REAL_GAME instead; tools/testgroup.py fails any other test that reaches it."""
    import discovery
    real_epic = discovery._epic_installs
    for name, value in (("_registry_installs", lambda *a, **k: []), ("_steam_libraries", lambda *a, **k: []),
                        ("_plain_game_places", lambda *a, **k: []),
                        ("_epic_installs", lambda folder=None: real_epic(folder) if folder else []),
                        ("_found_cache", (None, 0.0, [])), ("_added_roots", {}), ("_installs_cache", (None, 0.0, []))):
        test.addCleanup(setattr, discovery, name, getattr(discovery, name))
        setattr(discovery, name, value)
    import stability   # (and the Legacy Collection's real crash dumps in the PC's temp folder, unless a test names one)
    real_dumps = stability.dump_reports
    test.addCleanup(setattr, stability, "dump_reports", real_dumps)
    stability.dump_reports = lambda temp_dir=None: real_dumps(temp_dir) if temp_dir else []


class TempCase(unittest.TestCase):
    """A temporary data folder, a fresh Store, and a fake game folder with one neighborhood."""
    CODE = "N001"

    def setUp(self):
        self.addCleanup(self._real_game_left_alone, len(realgame.CHANGES))
        self.tmp = tempfile.mkdtemp(prefix="s2t-test-")
        # Cleanups run last first, after tearDown: a test server (start_server) stops, then the Store closes, and
        # only then is the folder removed, and checked gone (a folder left in %TEMP% fails the test).
        self.addCleanup(self._remove_tmp)
        self.data = os.path.join(self.tmp, "data")
        self.game = os.path.join(self.tmp, "game")
        os.makedirs(self.data)
        self.hoods_dir = os.path.join(self.game, "Neighborhoods")
        os.makedirs(self.hoods_dir)
        self.store = db.Store(os.path.join(self.data, "tracker.db"))
        self.addCleanup(self._close_store)
        self.inst, _ = self.store.add_instance(self.game, "manual")
        self.home = f"{self.inst}~{self.CODE}"
        self._recycle = hoodversions.recycle
        if not getattr(self, "REAL_GAME", None):
            hide_the_pcs_game(self)
        import healthline   # (the "Downloads changed since this check" stamps are per run of the tracker: one test's
        with healthline._lock:   # notice mustn't show in the next; the shuffled run found it, 16 Dec)
            healthline._changed.clear()
        self._bin_room, hoodversions.bin_room = hoodversions.bin_room, lambda p: 10 ** 12   # (as a PC's own drive)
        hoodversions.recycle = lambda p, **k: shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        # Nothing a test does may open a window on the screen (a folder picker, File Explorer, a web page) or
        # make desktop shortcuts: those are swapped for stand-ins that note the attempt, and the test fails.
        import server
        import webbrowser
        self.opened = []
        self._real_openers = [(server, "pick_folder"), (server, "pick_file"), (server, "make_shortcuts"), (server, "show_in_explorer"),
                              (webbrowser, "open")] + ([(os, "startfile")] if hasattr(os, "startfile") else [])
        self._real_openers = [(mod, name, getattr(mod, name)) for mod, name in self._real_openers]
        for mod, name, _ in self._real_openers:
            setattr(mod, name, lambda *a, _name=name, **k: self.opened.append(_name))

    def tearDown(self):
        for mod, name, real in self._real_openers:
            setattr(mod, name, real)
        hoodversions.recycle, hoodversions.bin_room = self._recycle, self._bin_room
        self.assertEqual(self.opened, [], "a test tried to open a window on the screen")

    def _real_game_left_alone(self, before):
        """(audit item 1117) The guard refused it, and most code carries on past a file it can't write: the test fails
        here. The thread is named, as it can be one left over from an earlier test."""
        self.assertEqual(realgame.CHANGES[before:], [], "something tried to change the PC's real game")

    def _close_store(self):
        try:
            self.store.conn.close()
        except Exception:  # noqa: BLE001
            pass

    def _remove_tmp(self):
        """Remove the test's folder and check it's gone. A file still open (a database or a server left running)
        can't be deleted on Windows, so a few short tries are allowed before the test fails with what's left."""
        for _ in range(10):
            shutil.rmtree(self.tmp, ignore_errors=True)
            if not os.path.exists(self.tmp):
                return
            time.sleep(0.05)
        left = [os.path.relpath(os.path.join(d, f), self.tmp) for d, _s, fs in os.walk(self.tmp) for f in fs]
        raise AssertionError(f"the test's temporary folder couldn't be removed; still there: {left[:5]}")

    def manager(self, watcher=None, originals=None):
        """A versions Manager for this test's data folder. It never searches the PC for the game's original
        neighborhoods: `originals` ({folder code: path}) stands in for them."""
        return hoodversions.Manager(self.store, self.data, watcher, lambda: False, find_originals=lambda installs=None: dict(originals or {}))

    def start_server(self, handler=None, originals=None):
        """The tracker's server for this test on a free port (stopped when the test ends), with its own App:
        a watcher (not started: no scanning) and a Manager. Returns the server; its app is server.app."""
        import threading
        import server
        watcher = server.Watcher(self.store, self.data, [])
        watcher.versions = self.manager(watcher, originals)
        httpd = server.Server(("127.0.0.1", 0), handler or server.Handler, server.App(self.store, watcher))
        httpd.app.server = httpd
        watcher.app = httpd.app
        threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

        def stop():
            httpd.shutdown()
            httpd.server_close()
        self.addCleanup(stop)
        return httpd

    def add_family(self, hood, fam_id, name, members, lot=1):
        with self.store.lock, self.store.conn:
            self.store.conn.execute("INSERT OR REPLACE INTO families (hood, fam_id, name, lot, funds, household, members, present) "
                                    "VALUES (?,?,?,?,?,?,?,1)", (hood, fam_id, name, lot, 0, 1, json.dumps(members)))

    def add_play(self, hood, fam_id, stamp):
        with self.store.lock, self.store.conn:
            self.store.conn.execute("INSERT INTO plays VALUES (?,?,?)", (hood, fam_id, stamp))


def qfs_literal(data):
    """QFS-compress `data` the simplest way the game reads (literal runs only), to test compressed resources."""
    out, i = bytearray(), 0
    while len(data) - i >= 4:
        n = min(112, (len(data) - i) // 4 * 4)
        out.append(0xE0 + (n - 4) // 4)
        out += data[i:i + n]
        i += n
    out.append(0xFC + len(data) - i)
    out += data[i:]
    return struct.pack("<I", 9 + len(out)) + b"\x10\xfb" + len(data).to_bytes(3, "big") + bytes(out)


def qfs_compress(data):
    """QFS-compress `data` for real: dbpf.qfs_compress (phase 4c moved it into core)."""
    import dbpf
    return dbpf.qfs_compress(data)


def package(path, resources):
    """A real DBPF package: resources = [(type, group, instance, bytes, compress?)]."""
    import dbpf
    body, index, comp = bytearray(), [], []
    for t, g, i, data, packed in resources:
        stored = qfs_compress(data) if packed else data
        index.append((t, g, i, 96 + len(body), len(stored)))
        if packed:
            comp.append(struct.pack("<4I", t, g, i, len(data)))
        body += stored
    if comp:
        d = b"".join(comp)
        index.append((dbpf.T_DIR, 0xE86B1EEF, 0x286B1F03, 96 + len(body), len(d)))
        body += d
    head = bytearray(96)
    head[:4] = b"DBPF"
    struct.pack_into("<II", head, 4, 1, 1)   # package version 1.1, as The Sims 2 writes it
    struct.pack_into("<2I", head, 0x24, len(index), 96 + len(body))
    struct.pack_into("<I", head, 0x3C, 1)   # index version 7.1: five numbers per entry
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(bytes(head) + bytes(body) + b"".join(struct.pack("<5I", *e) for e in index))
    return path


# Builders for made-up game files and saves, shared by several test files (audit TS6).
T = ccscan.T


def bhav(name, body=b"\x01\x02"):
    return name.encode().ljust(64, b"\0") + body


def objd(name, guid):
    d = bytearray(0x80)
    d[:len(name)] = name.encode()
    struct.pack_into("<I", d, 0x5C, guid)
    return bytes(d)


def sim(**extra):
    s = {"guid": "00000abc", "first": "Rick", "last": "Contrary", "age": "Teen", "dead": False, "gone": False,
         "playable": True, "gender": "Male", "career": "", "job": "", "funds": 100, "household": "Contrary",
         "family_id": 1, "skills": {}, "personality": {}, "asp_points": 0, "age_days_left": 5, "turn_ons": [],
         "turn_offs": [], "hobbies": {}, "aspiration": "", "zodiac": "", "ltw": "", "tree": {}}
    s.update(extra)
    return s


def s7(text):
    b = text.encode("latin1")
    return bytes([len(b)]) + b


def txtr(name, w, h, bgra):
    """A 32-bit texture kept in the lot file (format 1, one level), every pixel `bgra`."""
    data = bytes(bgra) * (w * h)
    return (struct.pack("<I", 0) + struct.pack("<II", 1, 0x1C4A276C) + s7("cImageData") + struct.pack("<II", 0x1C4A276C, 9)
            + s7("cSGResource") + struct.pack("<II", 0, 2) + s7(name) + struct.pack("<4I", w, h, 1, 1) + bytes(12) + s7("")
            + struct.pack("<I", 1) + b"\x00" + struct.pack("<I", len(data)) + data)


def pixels(png):
    w, h = struct.unpack(">II", png[16:24])
    i, idat = 33, b""
    while i < len(png):
        n = struct.unpack(">I", png[i:i + 4])[0]
        if png[i + 4:i + 8] == b"IDAT":
            idat += png[i + 8:i + 8 + n]
        i += 12 + n
    raw = zlib.decompress(idat)
    return w, h, lambda x, y: tuple(raw[y * (w * 4 + 1) + 1 + 4 * x:y * (w * 4 + 1) + 5 + 4 * x])


def page_html(title, files):
    rows = "".join(f'<tr><td><strong> <a class="downloadlink" href="https://chii.modthesims.info/getfile.php?file={fid}&v={v}"> {name}</a> </strong></td></tr>'
                   for fid, v, name in files)
    return (f"<html><head><title>Mod The Sims - {title}</title></head><body><table>{rows}</table>"
            '<img src="https://thumbs.modthesims.info/getimage.php?file=111"></body></html>').encode()


def gzps(**fields):
    """A binary property set with number fields (age, gender, outfit...) and text fields."""
    d = bytearray(b"\xe0\x50\xe7\xcb") + struct.pack("<HI", 2, len(fields))
    for k, v in fields.items():
        if isinstance(v, str):
            d += struct.pack("<II", 0x0B8BEA18, len(k)) + k.encode() + struct.pack("<I", len(v)) + v.encode()
        else:
            d += struct.pack("<II", 0xEB61E4F7, len(k)) + k.encode() + struct.pack("<I", v)
    return bytes(d)


def idr(keys):
    """A character file's 3IDR list: (type, group, instance, instance2) for each part it uses."""
    return struct.pack("<III", 0xFFFF0001, 0, len(keys)) + b"".join(struct.pack("<4I", T["GZPS"], g, i, 0) for g, i in keys)


# ---------- TS2 Extender's GitHub release, for the installer tests ----------

def make_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


LC_FILES = {"TSBin/TS2Extender.asi": b"asi-1.0", "TSBin/TS2Extender.ini": b"[General]\n", "TSBin/wininet.dll": b"loader",
            "TSBin/Splash/Legacy.png": b"png", "TSData/Res/ObjectScripts/ObjectScripts.package": b"DBPF-new",
            "Documents/Lua/TS2Extender.lua": b"-- lua", "Documents/Downloads/ld_timingFix.package": b"DBPF-fix"}


class Fake:
    """GitHub, as far as TS2 Extender's installer (modinstall.py) sees it."""

    def __init__(self, zips, digest_ok=True):
        self.zips, self.calls = zips, []
        self.digest_ok = digest_ok

    def release(self):
        assets = []
        for ed, data in self.zips.items():
            sha = hashlib.sha256(data).hexdigest() if self.digest_ok else "0" * 64
            assets.append({"name": f"TS2.Extender.1.0.0.{ed}.zip", "size": len(data), "digest": "sha256:" + sha,
                           "browser_download_url": f"https://github.com/LazyDuchess/TS2-Extender/releases/download/1.0.0/TS2.Extender.1.0.0.{ed}.zip"})
        return {"tag_name": "1.0.0", "html_url": "https://github.com/LazyDuchess/TS2-Extender/releases/tag/1.0.0",
                "published_at": "2026-10-04T11:09:24Z", "assets": assets}

    def __call__(self, url, limit, accept=None):
        self.calls.append(url)
        import modinstall
        if url == modinstall.API_LATEST:
            return json.dumps(self.release()).encode()
        for ed, data in self.zips.items():
            if url.endswith(f".{ed}.zip"):
                return data
        raise AssertionError("unexpected fetch " + url)
