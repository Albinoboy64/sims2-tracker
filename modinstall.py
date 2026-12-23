"""Installing, updating and undoing TS2 Extender in the game's program folder (only on the owner's click).

This is one of the few places the tracker writes into game folders (see CLAUDE.md's Safety list). The rules:
- Only when the owner clicks "Do it for me" and confirms a list of exactly which files are added, replaced or set
  aside, and where. The server checks the game is closed first.
- The mod is always downloaded from its author's own GitHub release (LazyDuchess/TS2-Extender). It has no stated
  licence, so the tracker never bundles or re-hosts it. The download must match the SHA-256 GitHub publishes for
  it, be under 50 MB, and come over HTTPS from GitHub's own hosts; anything else is refused.
- The zip is unpacked into the tracker's data folder first (data/Game Mods/staging/<version>-<LC|UC>), with every
  path checked: only the TSBin, TSData and Documents folders, no absolute paths, no "..", no links.
- Every file that is replaced or set aside is copied to data/Game Mod Backups/<time>/ (and checked) before
  anything in the game changes; a manifest there lists each path with its SHA-256 before and after. A journal
  records the job, so a crash halfway is put back the next time the tracker starts (recover()). Undo restores
  the originals and removes the added files.
- Nothing is ever deleted outright: "set aside" files (Sims2RPC, an old extender's files) go into the backup.
- The game's program folder under C:\\Program Files needs administrator rights. The tracker never works around
  that: it asks Windows to run this same file elevated (its own UAC prompt, which the owner answers), with the
  job file and the job's SHA-256 on the command line. The elevated copy checks the job's hash, that every target
  is inside the game's folder or its Documents folder, and every source file's hash, before it changes anything.
"""
import hashlib
import http.client
import json
import logging
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib

import ccsources
import notices
import safefile

log = logging.getLogger("tracker")

API_LATEST = "https://api.github.com/repos/LazyDuchess/TS2-Extender/releases/latest"
PAGE = "https://github.com/LazyDuchess/TS2-Extender"
GITHUB_HOSTS = ("api.github.com", "github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")
AGENT = "Sims 2 Tracker"
MAX_ZIP = 50_000_000
MAX_FILES, MAX_UNPACKED = 200, 150_000_000
TOP_FOLDERS = ("TSBin", "TSData", "Documents")
ASSET_RE = re.compile(r"TS2\.Extender\.([0-9][0-9A-Za-z.\-]{0,20})\.(LC|UC)\.zip", re.I)
DIGEST_RE = re.compile(r"sha256:([0-9a-f]{64})")
# ASI loaders: a DLL named like a Windows one that the game loads from its own folder, which then loads .asi mods.
LOADERS = ("dsound.dll", "winmm.dll", "wininet.dll", "version.dll")
RPC_FILES = ("Sims2RPC.exe", "Sims2RPCSettings.exe", "Sims2RPCUpdater.exe", "config.txt")
STAGING, BACKUPS = "Game Mods", "Game Mod Backups"
GAME_OPEN = ("Couldn't change TS2 Extender: The Sims 2 was started, and it uses these files while it runs. Nothing was "
             "changed. Close the game, then try again.")
UNFINISHED = "An earlier TS2 Extender change to this game isn't finished. Press Finish putting it back in the Live panel first."
PART = safefile.TEMP
THEIRS = "theirs"   # (_put_back_one) somebody else's file is where the game's was


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v or ""))[:4]) or (0,)


def edition(install):
    """'LC' for the Legacy Collection, 'UC' for the Ultimate Collection and disc installs (TS2 Extender's names): from
    the copy's contents, and from the words in its path only when they can't tell (Phase 5, D3: as gamemods does since
    Part 9, so an Ultimate Collection in a folder named "Legacy" isn't given the Legacy download)."""
    if not install:
        return "UC"
    import discovery
    return "LC" if discovery.edition_of(install) == "legacy" else "UC"


# ---------- talking to GitHub (only on the owner's click) ----------
class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _allowed(newurl):
            raise ValueError("GitHub sent the download somewhere else, so it wasn't fetched.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _allowed(url):
    u = urllib.parse.urlparse(url or "")
    return u.scheme == "https" and (u.hostname or "").lower() in GITHUB_HOSTS


def _get(url, limit, accept="application/octet-stream"):
    if not _allowed(url):
        raise ValueError("The tracker only fetches TS2 Extender from GitHub.")
    opener = urllib.request.build_opener(_Redirects)
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": accept})
    with opener.open(req, timeout=30) as r:
        if not _allowed(r.geturl()):
            raise ValueError("GitHub sent the download somewhere else, so it wasn't fetched.")
        data = ccsources.read_within(r, limit, 600)   # ten minutes in all (readiness review)
    if len(data) > limit:
        raise ValueError("That download is far bigger than TS2 Extender is, so it wasn't used.")
    return data


class Unreachable(ValueError):
    """GitHub couldn't be reached, or turned the request down: said in words, not as Windows' error (Part 9)."""


def _fetch(fetch, url, limit, accept="application/octet-stream"):
    """`fetch` (or _get), with being offline, a timeout or GitHub's refusal (say, its hourly limit) as Unreachable.
    urllib's errors are OSErrors, so the server used to call them "Windows wouldn't allow it"."""
    try:
        return (fetch or _get)(url, limit, accept)
    except urllib.error.HTTPError as e:
        e.close()
        raise Unreachable(f"Couldn't get TS2 Extender: GitHub turned the request down ({e.code}), perhaps because it's "
                          "busy. Try again in an hour.") from e
    except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as e:
        raise Unreachable("Couldn't get TS2 Extender: GitHub couldn't be reached. Check you're online, then try again.") from e


def latest_release(fetch=None):
    """{"version", "page", "published", "assets": {"LC"|"UC": {"name", "size", "url", "sha256"}}} of TS2 Extender's
    latest release on GitHub. One API call."""
    raw = _fetch(fetch, API_LATEST, 1_000_000, "application/vnd.github+json")
    rel = json.loads(raw.decode("utf-8"))
    assets = {}
    for a in rel.get("assets") or []:
        m = ASSET_RE.fullmatch(str(a.get("name") or ""))
        d = DIGEST_RE.fullmatch(str(a.get("digest") or ""))
        url = str(a.get("browser_download_url") or "")
        if m and d and _allowed(url) and isinstance(a.get("size"), int):
            assets[m.group(2).upper()] = {"name": a["name"], "size": a["size"], "url": url, "sha256": d.group(1),
                                          "version": m.group(1)}
    tag = str(rel.get("tag_name") or "").lstrip("vV")
    if not re.fullmatch(r"[0-9][0-9A-Za-z.\-]{0,20}", tag):
        raise ValueError("GitHub's answer about TS2 Extender couldn't be read.")
    return {"version": tag, "page": str(rel.get("html_url") or PAGE), "published": str(rel.get("published_at") or "")[:10],
            "assets": assets, "checked": time.time()}


# ---------- unpacking ----------
def unpack(zip_path, dest):
    """Unpack the release zip into `dest`, refusing anything outside TSBin/TSData/Documents, absolute paths, "..",
    links, or far too much. Returns [(path inside the zip, size)]. A damaged zip is a ValueError with a plain message
    (end plan 1.1: zipfile's own BadZipFile isn't one, so the installer's route didn't catch it)."""
    try:
        return _unpack(zip_path, dest)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, EOFError, NotImplementedError, zlib.error) as e:
        log.info("TS2 Extender download couldn't be unpacked: %s", e)
        raise ValueError("That download is damaged or incomplete, so nothing was installed. Download it again and try once more.") from None


def _unpack(zip_path, dest):
    with zipfile.ZipFile(zip_path) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        if not infos or len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_UNPACKED:
            raise ValueError("That download doesn't look like TS2 Extender (far too many or too big files), so nothing was unpacked.")
        odd = []
        for i in infos:
            n = i.filename.replace("\\", "/")
            parts = n.split("/")
            link = (i.external_attr >> 16) & 0o170000 == 0o120000
            if link or n.startswith("/") or ":" in n or ".." in parts or "" in parts or parts[0] not in TOP_FOLDERS or len(parts) < 2:
                odd.append(i.filename)
        if odd:
            raise ValueError("That download has files the tracker doesn't expect (" + ", ".join(odd[:8])
                             + "), so nothing was unpacked. Only TSBin, TSData and Documents folders are allowed.")
        if os.path.isdir(dest):
            shutil.rmtree(dest)
        os.makedirs(dest)
        real = os.path.realpath(dest)
        out = []
        for i in infos:
            target = os.path.realpath(os.path.join(dest, i.filename))
            if not target.startswith(real + os.sep):
                raise ValueError("That download tries to put files outside its folder, so it wasn't unpacked.")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(i) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
            out.append((i.filename.replace("\\", "/"), i.file_size))
    return out


def _writable(folder):
    """Can this process create a file in `folder`? (Program Files can't be written without administrator rights.)
    Asked of Windows from the folder's permissions, so nothing is written there before the owner's click (I-EX4).
    If Windows can't say, folders under Program Files count as needing administrator rights. A wrong answer only
    means the install asks for permission (or tries without it and the change is rolled back)."""
    if not os.path.isdir(folder):
        return False
    if os.name != "nt":
        return os.access(folder, os.W_OK)
    try:
        return _can_add_file(folder)
    except Exception:  # noqa: BLE001 (ctypes.ArgumentError and the like: Windows couldn't say)
        low = os.path.normcase(os.path.abspath(folder))
        protected = [os.environ.get(k) for k in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "SystemRoot")]
        return not any(p and (low + os.sep).startswith(os.path.normcase(os.path.abspath(p)) + os.sep) for p in protected)


def _can_add_file(folder):
    """Windows' own AccessCheck: may this process's token add a file to `folder`? Reads permissions only."""
    import ctypes
    from ctypes import wintypes
    adv, k32 = ctypes.WinDLL("advapi32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    H, D, P = wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER
    adv.GetFileSecurityW.argtypes = [wintypes.LPCWSTR, D, ctypes.c_void_p, D, P(D)]
    adv.OpenProcessToken.argtypes = [H, D, P(H)]
    adv.DuplicateToken.argtypes = [H, ctypes.c_int, P(H)]
    adv.AccessCheck.argtypes = [ctypes.c_void_p, H, D, ctypes.c_void_p, ctypes.c_void_p, P(D), P(D), P(wintypes.BOOL)]
    k32.GetCurrentProcess.argtypes, k32.CloseHandle.argtypes = [], [H]
    info = 0x1 | 0x2 | 0x4   # owner, group and DACL
    need = wintypes.DWORD(0)
    adv.GetFileSecurityW(folder, info, None, 0, ctypes.byref(need))
    if not need.value:
        raise OSError(ctypes.get_last_error(), "no security descriptor")
    sd = ctypes.create_string_buffer(need.value)
    if not adv.GetFileSecurityW(folder, info, sd, need, ctypes.byref(need)):
        raise OSError(ctypes.get_last_error(), "GetFileSecurityW")
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    token, imp = wintypes.HANDLE(), wintypes.HANDLE()
    if not adv.OpenProcessToken(k32.GetCurrentProcess(), 0x0002 | 0x0008, ctypes.byref(token)):   # duplicate, query
        raise OSError(ctypes.get_last_error(), "OpenProcessToken")
    try:
        if not adv.DuplicateToken(token, 2, ctypes.byref(imp)):   # SecurityImpersonation
            raise OSError(ctypes.get_last_error(), "DuplicateToken")
        try:
            class Mapping(ctypes.Structure):
                _fields_ = [("r", wintypes.DWORD), ("w", wintypes.DWORD), ("x", wintypes.DWORD), ("a", wintypes.DWORD)]
            mapping = Mapping(0x120089, 0x120116, 0x1200A0, 0x1F01FF)   # FILE_GENERIC_READ/WRITE/EXECUTE, FILE_ALL_ACCESS
            privs, plen = ctypes.create_string_buffer(256), wintypes.DWORD(256)
            granted, status = wintypes.DWORD(0), wintypes.BOOL(False)
            if not adv.AccessCheck(sd, imp, 0x0002, ctypes.byref(mapping), privs, ctypes.byref(plen),   # FILE_ADD_FILE
                                   ctypes.byref(granted), ctypes.byref(status)):
                raise OSError(ctypes.get_last_error(), "AccessCheck")
            return bool(status.value)
        finally:
            k32.CloseHandle(imp)
    finally:
        k32.CloseHandle(token)


def _inside(path, roots):
    p = os.path.normcase(os.path.realpath(path))
    for r in roots:
        r = os.path.normcase(os.path.realpath(r))
        if p.startswith(r + os.sep):
            return True
    return False


def game_root_ok(root):
    """True if `root` is a game folder: it holds TSBin with the game's program in it."""
    tsbin = os.path.join(root or "", "TSBin")
    return any(os.path.isfile(os.path.join(tsbin, n)) for n in ("Sims2EP9.exe", "Sims2.exe", "Sims2EP8.exe", "Sims2SP8.exe"))


def _tells_game(method):
    """(phase 5.4) After TS2 Extender is installed, updated or undone (or a change is finished after a crash), a change
    notice for the game folders, so what's been read from them is read again."""
    import functools

    @functools.wraps(method)
    def run(self, *a, **k):
        try:
            return method(self, *a, **k)
        finally:
            notices.notify(notices.GAME_FOLDER, why="extender " + method.__name__)
    return run


class Installer:
    """Getting ready (download, check, unpack, list the changes), then doing it (here or elevated), and Undo."""

    def _download(self, asset):
        """The release zip in the tracker's own downloads folder, fetched from the author's GitHub release only if it
        isn't there yet, and refused unless it matches the size and SHA-256 GitHub publishes for it."""
        os.makedirs(os.path.join(self.root, "downloads"), exist_ok=True)
        zpath = os.path.join(self.root, "downloads", asset["name"])
        if not (os.path.isfile(zpath) and os.path.getsize(zpath) == asset["size"] and sha256(zpath) == asset["sha256"]):
            data = _fetch(self.fetch, asset["url"], MAX_ZIP)
            if len(data) != asset["size"] or hashlib.sha256(data).hexdigest() != asset["sha256"]:
                raise ValueError("The download doesn't match the checksum GitHub publishes for it, so it wasn't used. "
                                 "Nothing in your game was changed. Try again later.")
            safefile.write_bytes(zpath, data)
        return zpath

    def release_asi(self, release, ed):
        """{file name (lower case): SHA-256} of the TS2 Extender program files (.asi) in the latest release's download
        for one edition, so the tracker can tell whether the installed file is that release's (7.60: a self-installed
        older build's file also says 1.0, so its version number alone misled). Fetched only when the owner asks."""
        asset = (release.get("assets") or {}).get(ed)
        if not asset or asset["size"] > MAX_ZIP:
            return {}
        out = {}
        with zipfile.ZipFile(self._download(asset)) as z:
            for i in z.infolist():
                name = i.filename.replace("\\", "/").rsplit("/", 1)[-1]
                if name.lower().endswith(".asi") and not i.is_dir() and i.file_size <= MAX_ZIP:
                    out[name.lower()] = hashlib.sha256(z.read(i)).hexdigest()
        return out

    def __init__(self, data_dir, fetch=None, elevate=None, game_open=None):
        self.stuck = set()   # (plan 304) jobs that Finish has tried and failed to put back: only these may be left as they are
        self.data_dir = data_dir
        self.root = os.path.join(data_dir, STAGING)
        self.backups = os.path.join(data_dir, BACKUPS)
        self.fetch, self.elevate = fetch, elevate   # None: the module's own, looked up when used (tests stub those)
        # True while the game runs: asked again right before a job runs here (the server asked when the click came,
        # but the game can be started meanwhile; Part 9). The elevated helper asks for itself, after Windows' prompt.
        self.game_open = game_open
        self.plans = {}

    def tidy(self, keep=(), days=30):
        """Old TS2 Extender downloads and unpacked copies, and job files over a month old, go (audit EX8). Kept: the
        versions in `keep` and in plans waiting for the owner's click, and every job file while a job is unfinished."""
        keep = set(keep) | {(p.get("version"), p.get("edition")) for p in self.plans.values()}
        names = {f"ts2.extender.{v}.{e}.zip".lower() for v, e in keep}
        dirs = {f"{v}-{e}".lower() for v, e in keep}
        for sub, kept in (("downloads", names), ("staging", dirs)):
            folder = os.path.join(self.root, sub)
            for e in (os.scandir(folder) if os.path.isdir(folder) else []):
                if e.name.lower() in kept:
                    continue
                try:
                    shutil.rmtree(e.path) if e.is_dir() else os.remove(e.path)
                except OSError:
                    pass
        jobs = os.path.join(self.root, "jobs")
        if not os.path.isdir(jobs) or self.pending():
            return
        old = time.time() - days * 86400
        for e in os.scandir(jobs):
            try:
                if e.is_file() and e.name.endswith(".json") and e.stat().st_mtime < old:
                    os.remove(e.path)
            except OSError:
                pass

    # ----- step 1: get ready (nothing in the game changes) -----
    def prepare(self, install, exe, user_dir, release, record=None, ed=None):
        """Download (if not already here), check and unpack the release, and work out exactly what would change.
        Returns the plan the owner confirms: {id, version, edition, game_root, user_dir, changes, questions,
        needs_admin, space_needed, space_free}. `ed`: which download ("LC" or "UC"), from the copy's contents
        (gamemods.extender_zip); without it, from the folder's name."""
        ed = ed or edition(install)
        asset = (release.get("assets") or {}).get(ed)
        if not asset:
            raise ValueError(f"TS2 Extender's latest release has no download for the {'Legacy' if ed == 'LC' else 'Ultimate'} Collection.")
        if asset["size"] > MAX_ZIP:
            raise ValueError("TS2 Extender's download is far bigger than expected, so the tracker won't use it.")
        if not exe or not os.path.isfile(exe):
            raise ValueError("The tracker can't find the game's program, so it doesn't know where to put the mod.")
        tsbin = os.path.dirname(exe)
        game_root = os.path.dirname(tsbin)
        if not os.path.isdir(user_dir or ""):
            raise ValueError("The game's Documents folder wasn't found.")
        zpath = self._download(asset)
        staging = os.path.join(self.root, "staging", f"{asset['version']}-{ed}")
        files = unpack(zpath, staging)
        self.tidy(keep={(asset["version"], ed)})

        changes, questions = [], []
        have = {n.lower(): n for n in (os.listdir(tsbin) if os.path.isdir(tsbin) else [])}
        recorded = {os.path.normcase(f["path"]): f["sha256"] for f in (record or {}).get("files", [])}
        bundled_loader = next((rel.split("/")[-1] for rel, _ in files
                               if rel.count("/") == 1 and rel.startswith("TSBin/") and rel.split("/")[-1].lower() in LOADERS), None)
        for rel, size in files:
            top, rest = rel.split("/", 1)
            dst = os.path.join(user_dir if top == "Documents" else game_root, *(rest.split("/") if top == "Documents" else rel.split("/")))
            src = os.path.join(staging, *rel.split("/"))
            new = sha256(src)
            if os.path.isfile(dst):
                if sha256(dst) == new:
                    continue
                op = "replace"
            else:
                op = "add"
            changes.append({"op": op, "path": dst, "src": src, "sha256": new, "size": size,
                            "loader": rel.split("/")[-1] if rel.split("/")[-1].lower() in LOADERS and top == "TSBin" else None})
        # Another mod's ASI loader already next to the game: ask whether to keep it (and skip the bundled one) or replace it.
        foreign = []
        for low, name in have.items():
            if low in LOADERS:
                p = os.path.join(tsbin, name)
                bundled_same = bundled_loader and low == bundled_loader.lower() and not any(c["path"] == p for c in changes)
                if not bundled_same and recorded.get(os.path.normcase(p)) != _safe_sha(p):
                    foreign.append(name)
        already = bundled_loader and bundled_loader.lower() in have and not any(c.get("loader") for c in changes)
        if foreign and already:   # TS2 Extender's own loader is there already, beside another one (the Legacy Collection Fixer adds winmm.dll)
            questions.append({"id": "loader", "existing": foreign, "bundled": bundled_loader,
                              "text": f"Your game has two loaders: TS2 Extender's {have[bundled_loader.lower()]} and {', '.join(foreign)}, "
                                      f"so TS2 Extender may load twice. Set {', '.join(foreign)} aside (it's kept in the backup, and Undo puts it back), or keep both?",
                              "options": {"replace": "Set it aside", "keep": "Keep both"}, "default": "replace"})
        elif foreign and bundled_loader:
            questions.append({"id": "loader", "existing": foreign, "bundled": bundled_loader,
                              "text": f"Your game already has {', '.join(foreign)}, a loader another mod may use. "
                                      f"Keep it (and skip TS2 Extender's own {bundled_loader}), or replace it with TS2 Extender's (the old one is backed up)?",
                              "options": {"keep": "Keep mine", "replace": "Replace it"}, "default": "keep"})
        # Sims2RPC: only one First-Born fix should run, so its files are set aside (kept in the backup).
        if "sims2rpc.exe" in have:
            for n in RPC_FILES:
                if n.lower() in have:
                    changes.append({"op": "aside", "path": os.path.join(tsbin, have[n.lower()]), "why": "Sims2RPC"})
        # An older TS2 Extender: its Lua folder in TSBin is obsolete (Lua now lives in Documents), and an .asi
        # with another name would load twice.
        new_names = {rel.split("/")[-1].lower() for rel, _ in files if rel.startswith("TSBin/")}
        for low, name in have.items():
            if low.endswith(".asi") and "extender" in low and low not in new_names:
                changes.append({"op": "aside", "path": os.path.join(tsbin, name), "why": "old TS2 Extender"})
        old_lua = os.path.join(tsbin, "Lua")
        if os.path.isdir(old_lua) and any("extender" in n for n in have):
            for dp, _, fns in os.walk(old_lua):
                for fn in fns:
                    changes.append({"op": "aside", "path": os.path.join(dp, fn), "why": "old TS2 Extender (Lua now lives in Documents)"})
        backed = sum(os.path.getsize(c["path"]) for c in changes if c["op"] != "add" and os.path.isfile(c["path"]))
        need = sum(c.get("size", 0) for c in changes) + backed
        free = _free(game_root)
        if free is not None and free < need + 50_000_000:
            raise ValueError("There isn't enough free space on the game's drive for TS2 Extender and its backup.")
        t = time.time()   # a new id (and so a new backup folder) for every plan, even two in one second
        while True:
            plan_id = time.strftime("%Y%m%d-%H%M%S", time.localtime(t))
            if plan_id not in self.plans and not os.path.exists(os.path.join(self.backups, plan_id)):
                break
            t += 1
        plan = {"id": plan_id, "version": asset["version"], "edition": ed, "install": install, "game_root": game_root,
                "tsbin": tsbin, "user_dir": user_dir, "staging": staging, "changes": changes, "questions": questions,
                "needs_admin": not (_writable(tsbin) and _writable(game_root)), "space_needed": need,
                "update_from": (record or {}).get("version"), "rpc": "sims2rpc.exe" in have, "source": asset["url"]}
        self.plans[plan_id] = plan
        return plan

    # ----- step 2: do it -----
    @_tells_game
    def apply(self, plan_id, answers=None):
        """Carry out a prepared plan. `answers`: {"loader": "keep"|"replace"}. Returns the result:
        {ok, backup, files:[{path, sha256}], error, declined}."""
        waiting = self.plans.get(plan_id)
        if waiting and self._unfinished(waiting["game_root"]):   # (plan 304) said before the plan is used up
            return {"ok": False, "interrupted": True, "error": UNFINISHED}
        plan = self.plans.pop(plan_id, None)   # a plan is carried out once: a second go would back up the new files (audit EX1)
        if not plan:
            raise ValueError("That install wasn't prepared in this session, or it's already done. Start again.")
        answers = answers or {}
        ops = []
        loader_q = next((q for q in plan["questions"] if q["id"] == "loader"), None)
        keep_loader = bool(loader_q) and answers.get("loader", loader_q["default"]) == "keep"
        for c in plan["changes"]:
            if c.get("loader") and keep_loader:
                continue
            if c["op"] in ("add", "replace"):
                ops.append({"op": "put", "src": c["src"], "dst": c["path"], "sha256": c["sha256"]})
            else:
                ops.append({"op": "aside", "dst": c["path"]})
        if loader_q and not keep_loader:   # other-named loaders would load the extender twice
            for name in loader_q["existing"]:
                p = os.path.join(plan["tsbin"], name)
                if name.lower() != loader_q["bundled"].lower() and not any(o["dst"] == p for o in ops):
                    ops.append({"op": "aside", "dst": p})
        backup = os.path.join(self.backups, plan["id"])
        job = {"kind": "install", "id": plan["id"], "version": plan["version"], "game_root": plan["game_root"],
               "user_dir": plan["user_dir"], "backup": backup, "sources": [self.root, self.backups], "ops": ops}
        res = self._run(job, plan["needs_admin"])
        if res.get("ok"):
            res["files"] = [{"path": o["dst"], "sha256": o["sha256"]} for o in ops if o["op"] == "put"]
            res["backup"] = os.path.basename(backup)
        return res

    @_tells_game
    def undo(self, backup_name, game_root, user_dir):
        """Put back everything one install changed: restore the originals, remove what it added."""
        if not re.fullmatch(r"\d{8}-\d{6}", backup_name or ""):
            raise ValueError("That backup wasn't found.")
        backup = os.path.join(self.backups, backup_name)
        if not os.path.isfile(os.path.join(backup, "manifest.json")):
            raise ValueError("That backup wasn't found.")
        job = {"kind": "undo", "id": backup_name + "-undo", "game_root": game_root, "user_dir": user_dir, "backup": backup,
               "sources": [self.backups]}
        return self._run(job, not (_writable(os.path.join(game_root, "TSBin")) and _writable(game_root)))

    def undo_plan(self, backup_name, game_root, user_dir):
        """(8.35) What Undo would do, read only, for its confirm: {"needs_admin", "files": [{"path" (inside the game or
        Documents folder), "added" (taken out; otherwise put back)}]}."""
        if not re.fullmatch(r"\d{8}-\d{6}", backup_name or ""):
            raise ValueError("That backup wasn't found.")
        try:
            with open(os.path.join(self.backups, backup_name, "manifest.json"), encoding="utf-8") as f:
                entries = json.load(f).get("entries") or []
        except (OSError, ValueError, AttributeError):
            raise ValueError("That backup wasn't found.") from None
        files = []
        for e in entries:
            dst = str(e.get("dst") or "") if isinstance(e, dict) else ""
            root = next((r for r in (game_root, user_dir) if r and _inside(dst, (r,))), None)
            if root:
                files.append({"path": os.path.relpath(dst, root), "added": bool(e.get("added"))})
        return {"needs_admin": not (_writable(os.path.join(game_root, "TSBin")) and _writable(game_root)), "files": files}

    def _run(self, job, admin):
        if self.game_open is not None and self.game_open():
            return {"ok": False, "game_open": True, "error": GAME_OPEN}
        if self._unfinished(job["game_root"]):   # (audit of 8.47) never on top of a change that's still half put back
            return {"ok": False, "interrupted": True, "error": UNFINISHED}
        jobs = os.path.join(self.root, "jobs")
        os.makedirs(jobs, exist_ok=True)
        path = os.path.join(jobs, job["id"] + ".json")
        safefile.write_json(path, job, indent=1)
        result_path = path[:-5] + ".result.json"
        if os.path.exists(result_path):
            os.remove(result_path)
        if admin:
            code = (self.elevate or run_elevated)(path, sha256(path))
            if code == "declined":
                return {"ok": False, "declined": True, "error": "Windows' permission prompt was declined, so nothing was changed."}
            if code == "running":   # still working after 10 minutes: its result isn't there yet, so don't guess
                log.warning("The TS2 Extender install step was still running after 10 minutes")
                return {"ok": False, "still_running": True, "interrupted": True,
                        "error": "The install step is still running. Leave the game closed. "
                        "The tracker checks what it did when it next starts."}
            try:
                with open(result_path, encoding="utf-8") as f:
                    res = json.load(f)
            except (OSError, ValueError):
                res = {"ok": False, "error": "The install step didn't finish. Nothing should have changed; the tracker checks again when it next starts."}
        else:
            res = run_job(path)
        if not res.get("ok"):
            # A journal left behind: the game folder may be half changed, and the tracker finishes putting it back
            # (at the next start, when the game closes, or Finish). Only without one is the game as it was (Part 9).
            res["interrupted"] = os.path.exists(path[:-5] + ".journal.json")
        return res

    def pending(self):
        """Jobs a crash left unfinished (the game folder may be half-changed): [(job path, job)]."""
        out = []
        jobs = os.path.join(self.root, "jobs")
        for n in sorted(os.listdir(jobs)) if os.path.isdir(jobs) else []:
            if n.endswith(".journal.json"):
                p = os.path.join(jobs, n)
                try:
                    with open(p, encoding="utf-8") as f:
                        out.append((p[: -len(".journal.json")] + ".json", json.load(f)))
                except (OSError, ValueError):
                    continue
        return out

    def _unfinished(self, game_root):
        """Whether a change to this game folder is still to be finished."""
        for job_path, _ in self.pending():
            try:
                with open(job_path, encoding="utf-8") as f:
                    root = json.load(f).get("game_root")
            except (OSError, ValueError, AttributeError):
                continue
            if isinstance(root, str) and os.path.normcase(os.path.abspath(root)) == os.path.normcase(os.path.abspath(game_root)):
                return True
        return False

    @_tells_game
    def recover(self):
        """At start: put back any install or undo a crash left halfway. Returns messages for the log. If the game
        folder needs administrator rights, the job stays pending (the Health Check offers to finish it)."""
        msgs = []
        for job_path, journal in self.pending():
            try:
                with open(job_path, encoding="utf-8") as f:
                    job = json.load(f)
            except (OSError, ValueError):
                continue
            root = job.get("game_root", "")
            if not (_writable(os.path.join(root, "TSBin")) and _writable(root)):
                msgs.append("A TS2 Extender change was interrupted; it needs your OK (administrator) to put back.")
                continue
            res = run_job(job_path, recover=True)
            msgs.append(" ".join(filter(None, ("Put back an interrupted TS2 Extender change.", res.get("note")))) if res.get("ok") else "Couldn't put back an interrupted TS2 Extender change: " + str(res.get("error")))
        return msgs

    @_tells_game
    def finish_pending(self):
        """Finish putting back interrupted jobs, with administrator rights if needed (on the owner's click)."""
        why, note, tried = None, "", set()
        for job_path, _ in self.pending():
            if self.game_open is not None and self.game_open():
                return {"ok": False, "game_open": True, "error": GAME_OPEN}
            try:
                with open(job_path, encoding="utf-8") as f:
                    got = json.load(f)
            except (OSError, ValueError):
                got = None
            root = got.get("game_root") if isinstance(got, dict) else None
            if isinstance(root, str) and root and _writable(os.path.join(root, "TSBin")) and _writable(root):   # no prompt needed (Part 9)
                res = run_job(job_path, recover=True)
                why, note = res.get("error") or why, res.get("note") or note
                tried.add(job_path)
                continue
            code = (self.elevate or run_elevated)(job_path, sha256(job_path), recover=True)
            if code == "declined":
                return {"ok": False, "declined": True, "error": "Windows' permission prompt was declined."}
            try:
                with open(job_path[:-5] + ".result.json", encoding="utf-8") as f:
                    got = json.load(f)
                if got.get("game_open"):
                    return {"ok": False, "game_open": True, "error": GAME_OPEN}
                why, note = got.get("error") or why, got.get("note") or note
            except (OSError, ValueError, AttributeError):
                pass
            if code == 1:   # it ran and couldn't; any other code: it never ran, or is still running
                tried.add(job_path)
        left = {p for p, _ in self.pending()}
        self.stuck = tried & left
        if not left:
            return {"ok": True, **({"note": note} if note else {})}
        return {"ok": False, **({"error": why} if why else {}), **({"stuck": self._stuck_files()} if self.stuck else {})}

    def _stuck_files(self):
        """What a stuck change leaves, for the player: [{"path", "added", "kept" (the original's copy, None if there's none)}]."""
        out = []
        for job_path in sorted(self.stuck):
            try:
                with open(job_path, encoding="utf-8") as f:
                    job = json.load(f)
                out += _still_changed(job)
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return out

    @_tells_game
    def leave_pending(self):
        """(plan 304) The player's Leave it as it is, after Finish has failed: no game file is touched. The change is
        closed, so TS2 Extender can be installed again; the files left are named in its backup, which is kept."""
        if self.game_open is not None and self.game_open():
            return {"ok": False, "game_open": True, "error": GAME_OPEN}
        todo = [p for p, _ in self.pending() if p in self.stuck]
        if not todo:
            return {"ok": False, "error": "Press Finish putting it back first."}
        left = self._stuck_files()
        for job_path in todo:
            with open(job_path, encoding="utf-8") as f:
                job = json.load(f)
            manifest = os.path.join(job["backup"], "manifest.json")
            if _inside(manifest, (self.backups,)) and os.path.isfile(manifest):
                with open(manifest, encoding="utf-8") as f:
                    m = json.load(f)
                m["left"] = _still_changed(job)
                m["undone"] = True   # (nothing more to put back from it: its Undo isn't offered)
                safefile.write_json(manifest, m, indent=1)
            os.remove(job_path[:-5] + ".journal.json")
            self.stuck.discard(job_path)
        log.warning("A TS2 Extender change was left as it is: %s", ", ".join(e["path"] for e in left) or "no files changed")
        return {"ok": True, "left": left}

    def backups_list(self):
        out = []
        for n in sorted(os.listdir(self.backups), reverse=True) if os.path.isdir(self.backups) else []:
            try:
                with open(os.path.join(self.backups, n, "manifest.json"), encoding="utf-8") as f:
                    m = json.load(f)
            except (OSError, ValueError):
                continue
            out.append({"name": n, "version": m.get("version"), "game_root": m.get("game_root"), "undone": bool(m.get("undone")),
                        "files": len(m.get("entries", []))})
        return out


def _free(folder):
    try:
        return shutil.disk_usage(folder).free
    except OSError:
        return None


def _safe_sha(p):
    try:
        return sha256(p)
    except OSError:
        return None


# ---------- doing the job (in the tracker, or in the elevated copy of this file) ----------
def _reason(e):
    """What went wrong, as a sentence for the page: Windows' errors in words rather than "[WinError 32] ..." (Part 9)."""
    if isinstance(e, OSError) and not isinstance(e, Unreachable):
        name = os.path.basename(str(e.filename or "")) or "a file"
        if isinstance(e, PermissionError) or getattr(e, "winerror", None) in (5, 32, 33):
            return (f"Couldn't change {name}: it was in use (antivirus or the game may have it open), or Windows "
                    "wouldn't allow it. Try again.")
        why = (e.strerror or "Windows wouldn't allow it").rstrip(".")
        return f"Couldn't change {name}: {why}. Try again."
    return str(e)


# The Sims 2 itself, as server.is_game_exe tells it (a test keeps the two the same): the elevated helper can't ask the
# tracker, so it looks for itself after Windows' prompt, right before the first change (Part 9).
_GAME_EXE_RE = re.compile(r"sims2\w*\.exe", re.I)
_NOT_THE_GAME_RE = re.compile(r"bodyshop|crash|report|setup|unins|config|ts2upd|updat|activation|eadm|launcher|cleanup", re.I)


def _is_game_exe(path):
    name = os.path.basename(path)
    if _NOT_THE_GAME_RE.search(name):
        return False
    if _GAME_EXE_RE.fullmatch(name):
        return True
    parts = [p.lower() for p in re.split(r"[\\/]", path)]
    return (len(parts) > 1 and parts[-2] == "tsbin" and name.lower().endswith(".exe")
            and any(p.startswith(("the sims 2", "the sims\u2122 2")) for p in parts))


def _game_running():
    """True if The Sims 2 is running. Only lists running programs (read-only); False where it can't tell."""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes
    k32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    k32.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
    pids, got = (wintypes.DWORD * 8192)(), wintypes.DWORD()
    if not psapi.EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(got)):
        return False
    for pid in pids[:got.value // ctypes.sizeof(wintypes.DWORD)]:
        h = k32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            continue
        try:
            buf, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)) and _is_game_exe(buf.value):
                return True
        finally:
            k32.CloseHandle(h)
    return False


def _check_job(job):
    root, user = job.get("game_root"), job.get("user_dir")
    if not game_root_ok(root):
        raise ValueError("The program folder in the job isn't the game's program folder.")
    if not os.path.isdir(user or ""):
        raise ValueError("The game's Documents folder in the job wasn't found.")
    targets = (root, user)
    for o in job.get("ops", []):
        if o.get("op") not in ("put", "aside") or not _inside(o.get("dst", ""), targets):
            raise ValueError("The job tries to change a file outside the game's folders.")
        if o["op"] == "put" and (not _inside(o.get("src", ""), job.get("sources", [])) or not re.fullmatch(r"[0-9a-f]{64}", o.get("sha256", ""))):
            raise ValueError("The job's files aren't from the tracker's own folder.")
    if not _inside(job.get("backup", ""), job.get("sources", [])):
        raise ValueError("The job's backup folder isn't the tracker's own.")


def run_job(job_path, recover=False, job=None):
    """Carry out (or, after a crash, put back) one job. Writes <job>.result.json and returns the result. `job`: the
    job already read (the elevated helper passes the exact bytes it checked the hash of, never a second read)."""
    result_path = job_path[:-5] + ".result.json"
    journal_path = job_path[:-5] + ".journal.json"
    try:
        if job is None:
            with open(job_path, encoding="utf-8") as f:
                job = json.load(f)
        _check_job(job)
        if recover:
            res = _rollback(job, journal_path)
        elif job["kind"] == "install":
            res = _install(job, journal_path)
        elif job["kind"] == "undo":
            res = _undo(job, journal_path)
        else:
            raise ValueError("Unknown job.")
    except Exception as e:  # noqa: BLE001 - the result file says what went wrong
        res = {"ok": False, "error": _reason(e)}
    safefile.write_json(result_path, res)
    return res


def _to_disk(path):
    """Ask Windows to write a file out now, so a power cut can't leave it half there. Best effort."""
    try:
        with open(path, "r+b") as f:
            os.fsync(f.fileno())
    except OSError:
        pass


def _entry_backup(backup, i, dst):
    return os.path.join(backup, "files", str(i), os.path.basename(dst))


def _new_dirs(ops, roots):
    """The folders the job's new files need that aren't there yet, deepest first: only these may Undo take away
    again (Part 9: an empty Downloads or Lua folder the player had was removed with the file put in it)."""
    made = []
    for o in ops:
        d = os.path.dirname(o["dst"]) if o["op"] == "put" else ""
        while d and _inside(d, roots) and not os.path.isdir(d) and d not in made:
            made.append(d)
            d = os.path.dirname(d)
    return sorted(made, key=len, reverse=True)


def _back_up(backup, ops):
    """Copy every file the job replaces or sets aside into the backup (checked), before anything changes."""
    if os.path.exists(os.path.join(backup, "manifest.json")) or os.path.isdir(os.path.join(backup, "files")):
        raise ValueError("That install has already been done, so nothing was changed.")   # never overwrite an Undo backup
    os.makedirs(backup, exist_ok=True)
    entries = []
    for i, o in enumerate(ops):
        dst = o["dst"]
        e = {"dst": dst, "op": o["op"], "added": not os.path.isfile(dst), "sha_after": o.get("sha256")}
        if not e["added"]:
            b = _entry_backup(backup, i, dst)
            os.makedirs(os.path.dirname(b), exist_ok=True)
            shutil.copy2(dst, b + PART)
            e["sha_before"] = sha256(dst)
            if sha256(b + PART) != e["sha_before"]:
                raise ValueError("A backup copy didn't match its original, so nothing was changed.")
            _to_disk(b + PART)
            os.replace(b + PART, b)
            e["backup"] = os.path.relpath(b, backup)
        entries.append(e)
    return entries


def _install(job, journal_path):
    backup, ops = job["backup"], job["ops"]
    safefile.write_json(journal_path, {"state": "backing-up", "kind": "install"})
    try:
        entries = _back_up(backup, ops)
    except Exception:
        os.remove(journal_path)   # nothing in the game was changed yet
        raise
    manifest = {"version": job.get("version"), "game_root": job["game_root"], "user_dir": job["user_dir"],
                "made": time.time(), "entries": entries,
                "made_dirs": _new_dirs(ops, (job["game_root"], job["user_dir"]))}
    safefile.write_json(os.path.join(backup, "manifest.json"), manifest, indent=1)
    try:
        for i, o in enumerate(ops):
            # (audit of 8.47) how many of the files it has got to, this one included: only those are put back whatever
            # they hold if it fails or the power goes, so a file it never reached is left alone
            safefile.write_json(journal_path, {"state": "changing", "kind": "install", "touched": i + 1})
            if o["op"] == "put":
                with open(o["src"], "rb") as f:
                    data = f.read()
                if hashlib.sha256(data).hexdigest() != o["sha256"]:
                    raise ValueError("A file to install changed after it was checked, so the install was stopped.")
                os.makedirs(os.path.dirname(o["dst"]), exist_ok=True)
                with open(o["dst"] + PART, "wb") as f:
                    f.write(data)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(o["dst"] + PART, o["dst"])
            else:
                os.remove(o["dst"])
                _drop_empty_dirs(os.path.dirname(o["dst"]), (job["game_root"], job["user_dir"]))
        bad = [o["dst"] for o in ops if o["op"] == "put" and _safe_sha(o["dst"]) != o["sha256"]]
        if bad:
            raise ValueError("Some files didn't match after copying (" + ", ".join(map(os.path.basename, bad[:4])) + ").")
    except Exception as e:  # noqa: BLE001
        try:
            back = _rollback(job, journal_path)
        except Exception as again:  # noqa: BLE001 - the journal stays, so the tracker tries again (Part 9)
            log.warning("Couldn't put back a TS2 Extender install that failed: %s", again)
            return {"ok": False, "error": _reason(e), "rolled_back": False}
        if not back["ok"]:
            log.warning("A TS2 Extender install failed and wasn't all put back: %s", back["error"])
            return {"ok": False, "error": _reason(e) + " " + back["error"], "rolled_back": False, "left": back["left"]}
        return {"ok": False, "error": _reason(e) + " The install was put back." + (" " + back["note"] if back.get("note") else ""), "rolled_back": True}
    os.remove(journal_path)
    return {"ok": True}


def _check_entries(backup, entries, roots):
    """Every path of a manifest, before anything changes: inside the game folders, and its copy inside the backup."""
    for e in entries:
        if not _inside(e["dst"], roots) or (e.get("backup") and not _inside(os.path.join(backup, e["backup"]), (backup,))):
            raise ValueError("The backup lists a file outside the game's folders, so nothing was changed.")


def _restore(backup, entries, roots, made=()):
    """The player's Undo: put the game back as the manifest says it was. Safe to repeat. Returns files left alone because they
    were changed by something else since. Every path is checked first: a target outside the game folders, or a
    backup copy outside the backup folder, stops it before anything changes (audit EX3). `made`: the folders the
    install made, the only ones taken away when left empty (none for a manifest from before Part 9)."""
    _check_entries(backup, entries, roots)
    left = []
    for e in reversed(entries):
        dst, cur = e["dst"], _safe_sha(e["dst"])
        part = dst + PART
        if os.path.exists(part):
            os.remove(part)
        if e["added"]:
            if cur is not None and cur == e.get("sha_after"):
                os.remove(dst)
                _drop_empty_dirs(os.path.dirname(dst), roots, only=made)
            elif cur is not None:
                left.append(dst)
        else:
            if cur == e["sha_before"]:
                continue
            # Something else has changed it since (a file put there again by the owner, after it was set aside, counts):
            # leave it as it is and say so, rather than overwrite it with the old copy (audit EX2).
            if cur is not None and (e["op"] == "aside" or cur != e.get("sha_after")):
                left.append(dst)
                continue
            src = os.path.join(backup, e["backup"])
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, part)
            if sha256(part) != e["sha_before"]:
                os.remove(part)
                raise ValueError("A backup copy is damaged, so " + os.path.basename(dst) + " couldn't be put back.")
            _to_disk(part)
            os.replace(part, dst)
    return left


def _keep_found(backup, i, dst, sha):
    """Keep a copy of what a file holds now in the backup (found/<number>), before the original goes back over it: after
    a power cut it's nearly always the install's own damaged file, but it could have been put right by hand since."""
    folder, n = os.path.join(backup, "found", str(i)), 1
    kept = os.path.join(folder, os.path.basename(dst))
    while os.path.exists(kept) and _safe_sha(kept) != sha:
        n += 1
        kept = os.path.join(folder, f"{n} {os.path.basename(dst)}")
    if not os.path.exists(kept):
        os.makedirs(folder, exist_ok=True)
        shutil.copy2(dst, kept)


def _still_changed(job):
    """The files of a job's backup that aren't as they were before the install."""
    with open(os.path.join(job["backup"], "manifest.json"), encoding="utf-8") as f:
        entries = json.load(f)["entries"]
    out = []
    for e in entries:
        same = not os.path.exists(e["dst"]) if e["added"] else _safe_sha(e["dst"]) == e["sha_before"]
        if not same:
            kept = os.path.join(job["backup"], e["backup"]) if e.get("backup") else None
            out.append({"path": e["dst"], "added": e["added"], "kept": kept if kept and os.path.isfile(kept) else None})
    return out


def _put_back_one(backup, i, e, roots, made):
    """Undo one step of an install that failed. True when the game's file is as it was before; THEIRS when somebody
    else's file is in its place, which is left alone."""
    dst, part = e["dst"], e["dst"] + PART
    if os.path.exists(part):
        os.remove(part)
    there = os.path.exists(dst)
    if not there and e["added"]:
        _drop_empty_dirs(os.path.dirname(dst), roots, only=made)
        return True
    cur = sha256(dst) if there else None
    if not e["added"] and cur == e["sha_before"]:
        return True
    if there and e["op"] == "aside":   # the install only takes this file away, so what's there now is somebody else's
        return THEIRS   # (plan 304) never tried again: it would be refused every time, and nothing new could be installed
    if there and cur != e.get("sha_after"):
        _keep_found(backup, i, dst, cur)
    if e["added"]:
        os.remove(dst)
        _drop_empty_dirs(os.path.dirname(dst), roots, only=made)
        return True
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(os.path.join(backup, e["backup"]), part)
    if sha256(part) != e["sha_before"]:
        os.remove(part)
        return False   # the backup copy itself is damaged
    _to_disk(part)
    os.replace(part, dst)
    return _safe_sha(dst) == e["sha_before"]


def _take_back(backup, entries, roots, made, touched):
    """(audit of 8.47, item 3) Take back the tracker's own install that failed or was cut short: every file it got to
    (`touched`; None for a journal from before that was kept: all of them) goes back as it was, whatever it holds
    now, because a file that came out wrong matches neither the old copy nor the new. One that can't be put back
    doesn't stop the others. Safe to repeat. Returns the entries still not as they were, and those with somebody
    else's file in their place."""
    left, theirs = [], []
    for i, e in reversed(list(enumerate(entries[:touched]))):
        try:
            done = _put_back_one(backup, i, e, roots, made)
        except OSError as why:
            log.warning("Couldn't put back %s: %s", e["dst"], why)
            done = False
        if done is THEIRS:
            theirs.append((i, e))
        elif not done:
            left.append((i, e))
    return left[::-1], theirs[::-1]


def _theirs_text(backup, theirs):
    return "".join(f" {os.path.basename(e['dst'])} was replaced by something else since, so it was left alone (the original "
                   f"is kept in {os.path.dirname(os.path.join(backup, e['backup']))})." for _i, e in theirs)


def _left_text(backup, left):
    """Which files are left, for the player: where each original is, and which were only added."""
    old = [f"{os.path.basename(e['dst'])} (the original is kept in {os.path.dirname(os.path.join(backup, e['backup']))})"
           for _i, e in left if not e["added"]]
    new = [os.path.basename(e["dst"]) for _i, e in left if e["added"]]
    return " ".join(([f"Couldn't put back {', '.join(old)}."] if old else [])
                    + ([f"Couldn't take out {', '.join(new)}, which the install added."] if new else []))


def _rollback(job, journal_path):
    note = ""
    manifest_path = os.path.join(job["backup"], "manifest.json")
    if job.get("kind") == "undo":
        return _undo(job, journal_path, recovering=True)
    if os.path.isfile(manifest_path):
        with open(manifest_path, encoding="utf-8") as f:
            m = json.load(f)
        roots = (job["game_root"], job["user_dir"])
        _check_entries(job["backup"], m["entries"], roots)
        left, theirs = _take_back(job["backup"], m["entries"], roots, _made_dirs(m), _touched(journal_path))
        if left:   # the journal stays and the backup isn't "undone", so Finish and the next start try again
            return {"ok": False, "rolled_back": False, "left": [e["dst"] for _i, e in left],
                    "error": _left_text(job["backup"], left)}
        m["undone"] = True
        if theirs:
            m["left"] = _still_changed(job)
        safefile.write_json(manifest_path, m, indent=1)
        note = _theirs_text(job["backup"], theirs)
    if os.path.exists(journal_path):
        os.remove(journal_path)
    return {"ok": True, "rolled_back": True, **({"note": note.strip()} if note else {})}


def _touched(journal_path):
    """How many files the install had got to, from its journal: 0 while it was still backing up, None if it can't say."""
    try:
        with open(journal_path, encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        return None
    if j.get("state") == "backing-up":
        return 0
    n = j.get("touched")
    return n if isinstance(n, int) and n >= 0 else None


def _made_dirs(m):
    got = m.get("made_dirs")
    return [d for d in got if isinstance(d, str)] if isinstance(got, list) else []


def _undo(job, journal_path, recovering=False):
    manifest_path = os.path.join(job["backup"], "manifest.json")
    with open(manifest_path, encoding="utf-8") as f:
        m = json.load(f)
    if m.get("undone") and recovering and os.path.exists(journal_path):
        # The crash came after the manifest said "undone" and before the journal went: the Undo had finished. Only
        # the journal is left to remove (Part 9: it used to stay for good, with "interrupted" shown every start).
        os.remove(journal_path)
        return {"ok": True, "left": []}
    if m.get("undone"):   # its files may belong to a later install by now (audit EX4)
        raise ValueError("That install has already been undone.")
    for e in m["entries"]:   # the manifest's targets must be inside the game folders too
        if not _inside(e["dst"], (job["game_root"], job["user_dir"])):
            raise ValueError("The backup lists a file outside the game's folders.")
    safefile.write_json(journal_path, {"state": "undoing", "kind": "undo"})
    left = _restore(job["backup"], m["entries"], (job["game_root"], job["user_dir"]), _made_dirs(m))
    m["undone"] = True
    safefile.write_json(manifest_path, m, indent=1)
    os.remove(journal_path)
    return {"ok": True, "left": left}


def _drop_empty_dirs(folder, roots, only=None):
    """Remove folders left empty, up to (never including) the game's own folders. `only`: remove none but these
    (Undo: the folders the install made)."""
    key = lambda p: os.path.normcase(os.path.realpath(p))   # noqa: E731
    stop = {key(r) for r in roots}
    stop |= {os.path.join(s, "tsbin") for s in stop} | {os.path.join(s, "tsdata") for s in stop}
    allowed = None if only is None else {key(d) for d in only}
    while folder and _inside(folder, roots) and key(folder) not in stop and (allowed is None or key(folder) in allowed):
        try:
            os.rmdir(folder)
        except OSError:
            return
        folder = os.path.dirname(folder)


# ---------- administrator rights, via Windows' own prompt ----------
def run_elevated(job_path, job_sha, recover=False):
    """Run this file with administrator rights (Windows asks the owner) to carry out one job. Waits for it.
    Returns the exit code, or "declined" if the owner said no."""
    import ctypes
    from ctypes import wintypes

    class SEI(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("fMask", ctypes.c_ulong), ("hwnd", wintypes.HWND),
                    ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR), ("lpParameters", wintypes.LPCWSTR),
                    ("lpDirectory", wintypes.LPCWSTR), ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE),
                    ("lpIDList", ctypes.c_void_p), ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HKEY),
                    ("dwHotKey", wintypes.DWORD), ("hIcon", wintypes.HANDLE), ("hProcess", wintypes.HANDLE)]
    here = os.path.abspath(__file__)
    params = f'"{here}" --job "{job_path}" --sha {job_sha}' + (" --recover" if recover else "")
    sei = SEI(cbSize=ctypes.sizeof(SEI), fMask=0x40 | 0x100, lpVerb="runas", lpFile=sys.executable,
              lpParameters=params, lpDirectory=os.path.dirname(here), nShow=0)
    shell32, k32 = ctypes.WinDLL("shell32", use_last_error=True), ctypes.WinDLL("kernel32")
    shell32.ShellExecuteExW.argtypes = (ctypes.POINTER(SEI),)
    if not shell32.ShellExecuteExW(ctypes.byref(sei)):
        if ctypes.get_last_error() == 1223:   # ERROR_CANCELLED: the owner said no
            return "declined"
        raise OSError("Windows couldn't start the install step.")
    k32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    k32.WaitForSingleObject.restype = wintypes.DWORD
    waited = k32.WaitForSingleObject(sei.hProcess, 10 * 60 * 1000)
    code = wintypes.DWORD()
    k32.GetExitCodeProcess(sei.hProcess, ctypes.byref(code))
    k32.CloseHandle(sei.hProcess)
    if waited == 0x102 or code.value == 259:   # WAIT_TIMEOUT / STILL_ACTIVE: it hasn't finished
        return "running"
    return code.value


def _main(argv):
    """The elevated helper: `modinstall.py --job <path> --sha <hex> [--recover]`. Only runs a job whose file
    still has the hash the tracker computed, so nothing else can slip in another job."""
    try:
        job_path = argv[argv.index("--job") + 1]
        want = argv[argv.index("--sha") + 1]
    except (ValueError, IndexError):
        return 2
    try:   # read once: the bytes whose hash is checked are the bytes that run (nothing can swap the file in between)
        with open(job_path, "rb") as f:
            raw = f.read()
        job = json.loads(raw.decode("utf-8")) if re.fullmatch(r"[0-9a-f]{64}", want) and hashlib.sha256(raw).hexdigest() == want else None
    except (OSError, ValueError):
        job = None
    if not isinstance(job, dict):
        safefile.write_json(job_path[:-5] + ".result.json", {"ok": False, "error": "The job file changed, so nothing was done."})
        return 3
    if _game_running():   # started while Windows' prompt waited: nothing is changed (Part 9)
        safefile.write_json(job_path[:-5] + ".result.json", {"ok": False, "game_open": True, "error": GAME_OPEN})
        return 4
    res = run_job(job_path, recover="--recover" in argv, job=job)
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(_main(sys.argv))
