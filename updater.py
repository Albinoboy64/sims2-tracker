"""Checks GitHub for a newer version of the tracker and, in the portable app, installs it.

Only the program files in app\\ are replaced; the data folder (notes, history, pictures)
is never touched. Downloads are only accepted from this project's own GitHub releases.
"""
import io
import json
import logging
import os
import re
import shutil
import tempfile
import time
import urllib.request
import zipfile
from urllib.parse import urlparse

REPO = "Albinoboy64/sims2-tracker"
REPO_URL = f"https://github.com/{REPO}"
RELEASES_URL = f"{REPO_URL}/releases/latest"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
APP_PREFIX = "Sims 2 Tracker/app/"       # where the program files sit inside the release zip
LAUNCHER_ZIP_NAME = "Sims 2 Tracker/Sims 2 Tracker.exe"
MAX_DOWNLOAD = 80_000_000
log = logging.getLogger("tracker")


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) or (0,)


class Updater:
    def __init__(self, version, app_dir, portable):
        self.version, self.app_dir, self.portable = version, app_dir, portable
        self.state = {"checked": None, "latest": None, "available": False, "notes": "", "page": RELEASES_URL,
                      "asset": None, "error": None, "busy": False, "installed": None}

    def _get(self, url, accept="application/vnd.github+json"):
        req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": f"Sims2Tracker/{self.version}"})
        return urllib.request.urlopen(req, timeout=20)

    def check(self):
        """Ask GitHub for the latest release. Never raises; problems end up in state["error"]."""
        try:
            with self._get(API_LATEST) as r:
                rel = json.load(r)
            tag = str(rel.get("tag_name") or "")
            asset = next((a.get("browser_download_url") for a in rel.get("assets") or []
                          if str(a.get("name", "")).lower().endswith(".zip")), None)
            self.state.update(checked=time.time(), latest=tag.lstrip("vV") or None, notes=str(rel.get("body") or "")[:5000],
                              page=rel.get("html_url") or RELEASES_URL, asset=asset, error=None,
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
        Optional: if anything goes wrong the old launcher simply stays."""
        name = LAUNCHER_ZIP_NAME
        if name not in z.namelist():
            return
        exe = os.path.join(os.path.dirname(self.app_dir), os.path.basename(name))
        old = exe[:-4] + ".old.exe"
        try:
            data = z.read(name)
            if data[:2] != b"MZ":
                return
            if os.path.exists(old):
                os.remove(old)
            if os.path.exists(exe):
                os.replace(exe, old)
            with open(exe + ".part", "wb") as f:
                f.write(data)
            os.replace(exe + ".part", exe)
        except OSError as e:
            log.info("Kept the old launcher (%s)", e)
            if not os.path.exists(exe) and os.path.exists(old):
                try:
                    os.replace(old, exe)
                except OSError:
                    pass

    def cleanup(self):
        """Remove the launcher left behind by the last update."""
        old = os.path.join(os.path.dirname(self.app_dir), os.path.basename(LAUNCHER_ZIP_NAME)[:-4] + ".old.exe")
        try:
            os.remove(old)
        except OSError:
            pass

    def install(self):
        """Download the latest release zip and replace the program files. Returns (ok, message)."""
        if not self.portable:
            return False, "This copy runs from source files. Download the new version from GitHub instead."
        if not self.state.get("available") or not self._trusted(self.state.get("asset")):
            return False, "There's no update to install. Check for updates first."
        self.state["busy"] = True
        try:
            with self._get(self.state["asset"], accept="application/octet-stream") as r:
                final = urlparse(r.geturl()).hostname or ""
                if not (final == "github.com" or final.endswith(".githubusercontent.com")):
                    return False, "The download came from an unexpected place, so it wasn't installed."
                blob = r.read(MAX_DOWNLOAD + 1)
            if len(blob) > MAX_DOWNLOAD:
                return False, "The download was unexpectedly large, so it wasn't installed."
            z = zipfile.ZipFile(io.BytesIO(blob))
            files = {}
            for name in z.namelist():
                if not name.startswith(APP_PREFIX) or name.endswith("/"):
                    continue
                rel = name[len(APP_PREFIX):]
                if not rel or ".." in rel.split("/") or rel.startswith("/") or ":" in rel:
                    return False, "The download didn't look right, so it wasn't installed."
                files[rel] = z.read(name)
            if "server.py" not in files or "index.html" not in files:
                return False, "The download didn't look right, so it wasn't installed."
            free = shutil.disk_usage(os.path.dirname(self.app_dir)).free
            if free < 3 * sum(len(v) for v in files.values()) + 1_000_000_000:
                return False, "There isn't enough free disk space to install the update. Free up some space and try again."
            # Write everything to a staging folder first, keep a copy of the current files,
            # then swap them in. If anything goes wrong, the old files are put back.
            stage = tempfile.mkdtemp(prefix="update-", dir=os.path.dirname(self.app_dir))
            backup = os.path.join(stage, "_previous")
            swapped = []
            try:
                for rel, data in files.items():
                    dest = os.path.join(stage, "new", *rel.split("/"))
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    with open(dest, "wb") as f:
                        f.write(data)
                try:
                    for rel in files:
                        cur = os.path.join(self.app_dir, *rel.split("/"))
                        if os.path.exists(cur):
                            keep = os.path.join(backup, *rel.split("/"))
                            os.makedirs(os.path.dirname(keep), exist_ok=True)
                            shutil.copy2(cur, keep)
                        os.makedirs(os.path.dirname(cur), exist_ok=True)
                        os.replace(os.path.join(stage, "new", *rel.split("/")), cur)
                        swapped.append(rel)
                except Exception:
                    for rel in swapped:   # put the previous version back
                        keep = os.path.join(backup, *rel.split("/"))
                        cur = os.path.join(self.app_dir, *rel.split("/"))
                        if os.path.exists(keep):
                            shutil.copy2(keep, cur)
                        else:
                            os.remove(cur)
                    raise
            finally:
                shutil.rmtree(stage, ignore_errors=True)
            self._swap_launcher(z)
            self.state.update(installed=self.state["latest"], available=False)
            log.info("Updated to version %s (%d files).", self.state["latest"], len(files))
            return True, f"Updated to version {self.state['latest']}."
        except Exception as e:  # noqa: BLE001
            log.exception("Update failed")
            return False, f"The update couldn't be installed ({e}). Nothing was changed. You can download it from GitHub instead."
        finally:
            self.state["busy"] = False
