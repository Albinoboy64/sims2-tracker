"""Checks GitHub for a newer version of the tracker and, in the portable app, installs it.

Only the program files in app\\ are replaced; the data folder (notes, history, pictures)
is never touched. Downloads are only accepted from this project's own GitHub releases.
"""
import hashlib
import io
import json
import logging
import os
import re
import shutil
import threading
import time
import urllib.request
import zipfile
from urllib.parse import urlparse

import safefile

REPO = "Albinoboy64/sims2-tracker"
REPO_URL = f"https://github.com/{REPO}"
RELEASES_URL = f"{REPO_URL}/releases/latest"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
APP_PREFIX = "Sims 2 Tracker/app/"       # where the program files sit inside the release zip
LAUNCHER_ZIP_NAME = "Sims 2 Tracker/Sims 2 Tracker.exe"
MAX_DOWNLOAD = 300_000_000   # (7.82) raised from 80 MB before Studio's models (about 120 MB) join the zip
KEEP_FILES = ("careers.json", "wants.json")   # made on each PC from the player's own game
PENDING = "update-pending.txt"                # in the data folder until the new version has served its page once
ROLLED_BACK = "rolled-back.txt"               # written by the launcher when it put the previous version back
log = logging.getLogger("tracker")


def _free_old_name(exe):
    """Where the running launcher goes during an update: .old.exe, or the next free .old-<n>.exe when an
    earlier one can't be removed (still running)."""
    base = exe[:-4]
    for n in range(0, 100):
        old = f"{base}.old.exe" if n == 0 else f"{base}.old-{n}.exe"
        if not os.path.exists(old):
            return old
        try:
            os.remove(old)
            return old
        except OSError:
            continue
    raise OSError("no free name for the old launcher")


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) or (0,)


class Updater:
    def __init__(self, version, app_dir, portable, data_dir=None):
        self.version, self.app_dir, self.portable, self.data_dir = version, app_dir, portable, data_dir
        self.state = {"checked": None, "latest": None, "available": False, "notes": "", "page": RELEASES_URL,
                      "asset": None, "error": None, "busy": False, "installed": None, "rolled_back": None}
        self._busy_lock = threading.Lock()

    def _get(self, url, accept="application/vnd.github+json"):
        req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": f"Sims2Tracker/{self.version}"})
        return urllib.request.urlopen(req, timeout=20)

    def check(self):
        """Ask GitHub for the latest release. Never raises; problems end up in state["error"]."""
        try:
            with self._get(API_LATEST) as r:
                rel = json.load(r)
            tag = str(rel.get("tag_name") or "")
            zips = [a for a in rel.get("assets") or [] if str(a.get("name", "")).lower().endswith(".zip")]
            # the tracker's own zip by name ("Sims 2 Tracker.zip", which GitHub shows as Sims.2.Tracker.zip), so
            # another zip added to a release is never taken for it (audit LN5); else the only zip there is
            mine = [a for a in zips if re.fullmatch(r"sims[ ._]2[ ._]tracker\.zip", str(a.get("name", "")).lower())]
            pick = mine[0] if mine else zips[0] if len(zips) == 1 else None
            asset = pick.get("browser_download_url") if pick else None
            digest = pick.get("digest") if pick else None   # GitHub's own "sha256:..." of the download
            self.state.update(checked=time.time(), latest=tag.lstrip("vV") or None, notes=str(rel.get("body") or "")[:5000],
                              page=rel.get("html_url") or RELEASES_URL, asset=asset, digest=digest, error=None,
                              available=bool(tag) and version_tuple(tag) > version_tuple(self.version))
        except Exception as e:  # noqa: BLE001
            self.state.update(checked=time.time(), error="Couldn't reach GitHub to check for updates. Are you online?")
            log.info("Update check failed: %s", e)
        return self.state

    @staticmethod
    def _trusted(url):
        u = urlparse(url or "")
        return u.scheme == "https" and u.hostname == "github.com" and u.path.startswith(f"/{REPO}/releases/download/")

    def _swap_launcher(self, z):
        """Replace Sims 2 Tracker.exe too. It's running, but Windows allows renaming a running
        program: the old one becomes .old.exe and is deleted the next time the tracker starts.
        An .old.exe that is itself still running (the launcher from an earlier update this session)
        can't be deleted, so the old one then goes to the next free .old-<n>.exe instead.
        Optional: if anything goes wrong the old launcher simply stays."""
        name = LAUNCHER_ZIP_NAME
        if name not in z.namelist():
            return
        exe = os.path.join(os.path.dirname(self.app_dir), os.path.basename(name))
        try:
            data = z.read(name)
            if data[:2] != b"MZ":
                return
            old = _free_old_name(exe)
            if os.path.exists(exe):
                os.replace(exe, old)
            try:
                with open(exe + ".part", "wb") as f:
                    f.write(data)
                os.replace(exe + ".part", exe)
            except OSError:
                if not os.path.exists(exe) and os.path.exists(old):
                    os.replace(old, exe)
                raise
        except Exception as e:  # noqa: BLE001 (a damaged entry in the zip too: the launcher is optional, audit LN2)
            log.info("Kept the old launcher (%s: %s)", type(e).__name__, e)
        finally:
            try:
                os.remove(exe + ".part")
            except OSError:
                pass

    def cleanup(self):
        """At start: remove the launcher left behind by the last update and half-made update folders. The
        "update pending" mark stays until the page has been served (started()), so a version that starts but
        can't serve its page is still put back. If the launcher put the previous version back, say so once
        (state["rolled_back"]: the version that didn't start); its folder (app.failed) is kept until then."""
        root = os.path.dirname(self.app_dir)
        stem = os.path.basename(LAUNCHER_ZIP_NAME)[:-4]
        for name in os.listdir(root):   # launchers left by earlier updates (one may still be running: skipped)
            if re.fullmatch(re.escape(stem) + r"\.old(-\d+)?\.exe", name, re.I):
                try:
                    os.remove(os.path.join(root, name))
                except OSError:
                    pass
        marker = os.path.join(self.data_dir, ROLLED_BACK) if self.data_dir else None
        if marker and os.path.isfile(marker):
            try:
                with open(marker, encoding="utf-8", errors="replace") as f:
                    self.state["rolled_back"] = f.read().strip()[:40] or "?"
            except OSError:
                self.state["rolled_back"] = "?"
        for name in os.listdir(root):
            # "update-" + 8 letters: the work folders tempfile made for updates up to v6.15 (any other name is left
            # alone: it could be the owner's, audit LN4)
            if (re.fullmatch(r"update-[a-z0-9_]{8}", name) or name == "app.new" or (name == "app.failed" and not self.state["rolled_back"])
                    or re.fullmatch(r"app\.previous\.\d+", name)):
                shutil.rmtree(os.path.join(root, name), ignore_errors=True)

    def started(self):
        """The page was served: this version works, so no rollback is needed any more."""
        if self.data_dir:
            try:
                os.remove(os.path.join(self.data_dir, PENDING))
            except OSError:
                pass

    def rollback_seen(self):
        """The page showed "the previous version was put back": forget it, and the failed copy."""
        self.state["rolled_back"] = None
        if self.data_dir:
            try:
                os.remove(os.path.join(self.data_dir, ROLLED_BACK))
            except OSError:
                pass
        shutil.rmtree(os.path.join(os.path.dirname(self.app_dir), "app.failed"), ignore_errors=True)

    def install(self, progress=None):
        """Download the latest release, check it, and swap the whole app folder for the new one.
        Returns (ok, message). The previous app folder is kept as app.previous; if the new version
        doesn't start, the launcher puts it back."""
        if not self.portable:
            return False, "This copy runs from source files. Download the new version from GitHub instead."
        if not self.state.get("available") or not self._trusted(self.state.get("asset")):
            return False, "There's no update to install. Check for updates first."
        with self._busy_lock:   # two clicks at once: one install
            if self.state.get("busy"):
                return False, "The update is already being installed."
            self.state["busy"] = True
            # What this install uses, fixed now: a check finishing meanwhile can't change it halfway.
            asset, want, latest = self.state.get("asset"), self.state.get("digest"), self.state.get("latest")
        try:
            with self._get(asset, accept="application/octet-stream") as r:
                final = urlparse(r.geturl()).hostname or ""
                if not (final == "github.com" or final.endswith(".githubusercontent.com")):
                    return False, "The download came from an unexpected place, so it wasn't installed."
                total = int((getattr(r, "headers", None) or {}).get("Content-Length") or 0)
                chunks, got = [], 0
                while got <= MAX_DOWNLOAD:   # in pieces, so the page can show how far the download has got
                    piece = r.read(256 * 1024)
                    if not piece:
                        break
                    chunks.append(piece); got += len(piece)
                    if progress:
                        progress(round(90 * got / total) if total else None, f"Downloading: {got / 1e6:.1f} MB" + (f" of {total / 1e6:.1f} MB" if total else ""))
                blob = b"".join(chunks)
                if progress:
                    progress(95, "Checking the download")
            if len(blob) > MAX_DOWNLOAD:
                return False, "The download was unexpectedly large, so it wasn't installed."
            want = str(want or "")
            if not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", want):
                log.warning("GitHub gave no checksum for the update, so it wasn't installed")
                return False, "GitHub didn't say what the download should contain, so it wasn't installed. Try again later."
            if hashlib.sha256(blob).hexdigest() != want[7:].lower():
                log.warning("Update download didn't match GitHub's checksum")
                return False, "The download was damaged or changed on the way, so it wasn't installed. Try again later."
            z = zipfile.ZipFile(io.BytesIO(blob))
            files = {}
            for name in z.namelist():
                if not name.startswith(APP_PREFIX) or name.endswith("/"):
                    continue
                rel = name[len(APP_PREFIX):]
                if not rel or ".." in rel.split("/") or rel.startswith("/") or ":" in rel or "\\" in rel:
                    return False, "The download didn't look right, so it wasn't installed."
                files[rel] = z.read(name)
            if "server.py" not in files or "index.html" not in files:
                return False, "The download didn't look right, so it wasn't installed."
            inside = re.search(rb'^VERSION = "([^"]+)"', files["server.py"], re.M)
            if not inside or version_tuple(inside.group(1).decode()) != version_tuple(latest):
                return False, "The download isn't the version it should be, so it wasn't installed."
            root = os.path.dirname(self.app_dir)
            free = shutil.disk_usage(root).free
            if free < 3 * sum(len(v) for v in files.values()) + 1_000_000_000:
                return False, "There isn't enough free disk space to install the update. Free up some space and try again."
            # 1. The new app folder, complete, next to the current one. Files the tracker makes on
            #    each PC (career and want names read from your game) come along.
            new, prev = os.path.join(root, "app.new"), os.path.join(root, "app.previous")
            shutil.rmtree(new, ignore_errors=True)
            for rel, data in files.items():
                dest = os.path.join(new, *rel.split("/"))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest, "wb") as f:
                    f.write(data)
                    f.flush()
                    os.fsync(f.fileno())
            for keep in KEEP_FILES:
                cur = os.path.join(self.app_dir, keep)
                if keep not in files and os.path.isfile(cur):
                    shutil.copy2(cur, os.path.join(new, keep))
            # 2. Swap the folders: two renames. If the second fails, the first is undone. An old app.previous
            #    Windows wouldn't let go of (a file still open) is moved aside, never mixed into the new one.
            shutil.rmtree(prev, ignore_errors=True)
            if os.path.exists(prev):
                n = 1
                while os.path.exists(f"{prev}.{n}"):
                    n += 1
                os.rename(prev, f"{prev}.{n}")
            swapped = False
            if self.data_dir:   # the mark goes first: a PC that stops after the swap still rolls back
                safefile.write_bytes(os.path.join(self.data_dir, PENDING), str(latest).encode("utf-8"))
            try:
                os.rename(self.app_dir, prev)
                try:
                    os.rename(new, self.app_dir)
                except OSError:
                    os.rename(prev, self.app_dir)
                    raise
            except OSError:   # the mark goes too, so a later stop isn't taken for an update's restart (audit Part 9)
                if self.data_dir and os.path.isdir(self.app_dir):
                    try:
                        os.remove(os.path.join(self.data_dir, PENDING))
                    except OSError:
                        pass
                raise
            swapped = True
            # 3. The launcher last: once the app folder is new, the new launcher matches it.
            self._swap_launcher(z)
            self.state.update(installed=latest, available=False)
            log.info("Updated to version %s (%d files).", latest, len(files))
            return True, f"Updated to version {latest}."
        except Exception as e:  # noqa: BLE001
            if locals().get("swapped"):   # the new version is already in place: saying "nothing was changed" would be wrong
                log.exception("Updated to version %s, but something after the swap failed", latest)
                self.state.update(installed=latest, available=False)
                return True, f"Updated to version {latest}."
            log.exception("Update failed")   # the kind of problem goes in the log only (audit Part 9)
            why = ("Windows wouldn't let the tracker write or replace its files" if isinstance(e, OSError)
                   else "something unexpected went wrong (the details are in tracker.log)")
            return False, (f"Couldn't install the update: {why}, so nothing was changed. Try again, or download it "
                           "from GitHub instead.")
        finally:
            shutil.rmtree(os.path.join(os.path.dirname(self.app_dir), "app.new"), ignore_errors=True)
            self.state["busy"] = False
