"""Checks GitHub for a newer version of the tracker and, in the portable app, installs it.

Only the program files in app\\ are replaced; the data folder (notes, history, pictures)
is never touched. Downloads are only accepted from this project's own GitHub releases.

Smaller updates (end-of-work plan, phase 5 step 8): each release also carries a file list (file_list(), built
beside the zip), naming every program file with its SHA-256 and where its bytes sit inside the zip. When GitHub's
checksum of that list matches, the updater keeps the files this copy already has and fetches only the changed ones
out of the release zip with range requests, checking each against the list. If anything about that doesn't work or
doesn't check out, it downloads the whole zip as before.
"""
import hashlib
import io
import json
import logging
import os
import re
import shutil
import threading
import struct
import sys
import time
import urllib.request
import zipfile
import zlib
from urllib.parse import urlparse

import safefile
import signing

REPO = "Albinoboy64/sims2-tracker"
REPO_URL = f"https://github.com/{REPO}"
RELEASES_URL = f"{REPO_URL}/releases/latest"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
API_TAG = f"https://api.github.com/repos/{REPO}/releases/tags"
API_ALL = f"https://api.github.com/repos/{REPO}/releases?per_page=20"   # (trial versions too, for a copy that asks for them)
APP_PREFIX = "Sims 2 Tracker/app/"       # where the program files sit inside the release zip
LAUNCHER_ZIP_NAME = "Sims 2 Tracker/Sims 2 Tracker.exe"
MAX_DOWNLOAD = 300_000_000   # (7.82) raised from 80 MB before Studio's models (about 120 MB) join the zip
KEEP_FILES = ("careers.json", "wants.json")   # made on each PC from the player's own game
PENDING = "update-pending.txt"                # in the data folder until the new version has served its page once
ROLLED_BACK = "rolled-back.txt"               # written by the launcher when it put the previous version back
KEPT_LIST = "kept-version.json"                # in the data folder: what the version kept beside this one holds (807)
LIST_NAME = "Sims 2 Tracker files.json"     # the file list, built beside the zip and released as its own asset
LIST_ASSET = r"sims[ ._-]2[ ._-]tracker[ ._-]files\.json"   # (as GitHub names it, in lower case)
LIST_TOP = "Sims 2 Tracker/"                  # the list's paths are inside this folder of the zip
MAX_LIST = 5_000_000
RANGE_GAP = 512 * 1024    # changed files closer together than this in the zip come in one request
MAX_RANGES = 60           # more requests than this: the whole zip is simpler
WHOLE_SHARE = 0.6         # changed files that are more than this share of the zip: the whole zip
# (audit of 8.47, item 58) An update never replaces the copy's own Python, so an old copy keeps the one it came with.
# OLDEST_PYTHON is the oldest this version runs on: an update that needs a newer one is refused with what to do. NEW_PYTHON
# is what new downloads carry (build_portable.PYTHON); a copy with an older one is told so in Settings.
OLDEST_PYTHON = (3, 14)
NEW_PYTHON = (3, 15)
log = logging.getLogger("tracker")


def _safe_rel(rel):
    """A name inside the app folder: forward slashes, no empty or ".." parts, no part Windows would change (a trailing
    dot or space) and no device name such as CON or LPT1 (readiness review)."""
    if not rel or rel.startswith("/") or ":" in rel or "\\" in rel:
        return False
    for part in rel.split("/"):
        if part in ("", ".", "..") or part[-1] in ". " or safefile.reserved_name(part):
            return False
    return True


class _Hops(urllib.request.HTTPRedirectHandler):
    """GitHub only, https only, checked before each redirect is followed rather than only where it ends (readiness)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urlparse(newurl or "")
        host = (u.hostname or "").lower()
        if u.scheme != "https" or not (host in ("github.com", "api.github.com") or host.endswith(".githubusercontent.com")):
            raise _Elsewhere("GitHub sent the download somewhere else")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _Elsewhere(ValueError):
    pass


def _files(folder):
    """The version's own files in a folder, as paths inside it with /: not what Python or this PC makes there."""
    for at, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in names:
            rel = os.path.relpath(os.path.join(at, name), folder).replace(os.sep, "/")
            if rel not in KEEP_FILES:
                yield rel


def _sums(folder):
    return {rel: _sha_file(os.path.join(folder, rel)) for rel in _files(folder)}


def _reads(path):
    """Whether a program file is whole enough to be read as Python (one cut short usually isn't)."""
    with open(path, "rb") as f:
        raw = f.read()
    try:
        compile(raw, path, "exec", dont_inherit=True)
        return bool(raw.strip()) or os.path.basename(path) == "__init__.py"
    except (SyntaxError, ValueError):
        return False


def _json(text):
    """Whether a text is whole JSON."""
    try:
        json.loads(text)
        return True
    except ValueError:
        return False


def file_list(zpath, version):
    """The release's file list (phase 5 step 8): every file of app\\ and the launcher in the zip at zpath, with its
    SHA-256, size, and where its stored bytes start in the zip ("at", after the entry's own header) and how long
    they are, so an updater can fetch just those bytes. Written by tools/build_portable.py beside the zip."""
    files = []
    with open(zpath, "rb") as raw:
        whole = hashlib.sha256()
        for piece in iter(lambda: raw.read(1 << 20), b""):
            whole.update(piece)
        raw.seek(0)
        with zipfile.ZipFile(raw) as z:
            for info in z.infolist():
                name = info.filename
                if name.endswith("/") or not (name.startswith(APP_PREFIX) or name == LAUNCHER_ZIP_NAME):
                    continue
                raw.seek(info.header_offset)
                head = raw.read(30)
                if len(head) < 30 or head[:4] != b"PK\x03\x04":
                    raise ValueError(f"no entry header for {name}")
                nlen, xlen = struct.unpack("<HH", head[26:30])
                data = z.read(name)
                files.append({"path": name[len(LIST_TOP):], "sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
                              "at": info.header_offset + 30 + nlen + xlen, "csize": info.compress_size,
                              "method": info.compress_type})
    return {"format": 1, "version": str(version), "zip_size": os.path.getsize(zpath), "zip_sha256": whole.hexdigest(),
            "files": files}


class _Local:
    """A program file this copy already has, unchanged: copied rather than downloaded."""
    def __init__(self, path, sha, size):
        self.path, self.sha, self.size = path, sha, size


def _sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for piece in iter(lambda: f.read(1 << 20), b""):
            h.update(piece)
    return h.hexdigest()


class _NotThisWay(Exception):
    """The changed-files way can't be used for this update (a reason for the log): the whole zip is used instead."""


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
        self.early = lambda: False   # (item 56) whether this copy takes trial versions: Settings, off unless the player ticks it

    def _newest(self):
        """The release to offer. Each one goes out as a trial first (a GitHub pre-release), which GitHub's own "latest" leaves
        out, so only a copy with Try new versions first is offered it before it goes to everyone."""
        if not self.early():
            with self._get(API_LATEST) as r:
                return json.load(r)
        with self._get(API_ALL) as r:
            rels = [x for x in json.load(r) if not x.get("draft") and re.fullmatch(r"v\d+\.\d+", str(x.get("tag_name") or ""))]
        return max(rels, key=lambda x: version_tuple(x["tag_name"]))   # (by version: other releases, Studio's models, are passed over)

    def _get(self, url, accept="application/vnd.github+json", headers=None):
        req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": f"Sims2Tracker/{self.version}", **(headers or {})})
        return urllib.request.build_opener(_Hops).open(req, timeout=20)

    def check(self):
        """Ask GitHub for the latest release. Never raises; problems end up in state["error"]."""
        try:
            rel = self._newest()
            tag = str(rel.get("tag_name") or "")
            zips = [a for a in rel.get("assets") or [] if str(a.get("name", "")).lower().endswith(".zip")]
            # the tracker's own zip by name ("Sims 2 Tracker.zip", which GitHub shows as Sims.2.Tracker.zip), so
            # another zip added to a release is never taken for it (audit LN5); else the only zip there is
            mine = [a for a in zips if re.fullmatch(r"sims[ ._]2[ ._]tracker\.zip", str(a.get("name", "")).lower())]
            pick = mine[0] if mine else zips[0] if len(zips) == 1 else None
            asset = pick.get("browser_download_url") if pick else None
            digest = pick.get("digest") if pick else None   # GitHub's own "sha256:..." of the download
            # (phase 5 step 8) the file list, by name: GitHub shows "Sims 2 Tracker files.json" with dots for spaces
            lst = next((a for a in rel.get("assets") or []
                        if re.fullmatch(LIST_ASSET, str(a.get("name", "")).lower())), None)
            self.state.update(checked=time.time(), trial=bool(rel.get("prerelease")), latest=tag.lstrip("vV") or None, notes=str(rel.get("body") or "")[:5000],
                              page=rel.get("html_url") or RELEASES_URL, asset=asset, digest=digest, error=None,
                              list_asset=lst.get("browser_download_url") if lst else None,
                              list_digest=lst.get("digest") if lst else None,
                              signature=next((a.get("browser_download_url") for a in rel.get("assets") or []
                                              if re.fullmatch(r"sims[ ._-]2[ ._-]tracker[ ._-]signature\.json", str(a.get("name", "")).lower())), None),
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
        try:
            data = z.read(name)
        except Exception as e:  # noqa: BLE001 (a damaged entry in the zip: the launcher is optional, audit LN2)
            log.info("Kept the old launcher (%s: %s)", type(e).__name__, e)
            return
        self._put_launcher(data)

    def _put_launcher(self, data):
        """The new launcher's bytes in place of Sims 2 Tracker.exe (see _swap_launcher)."""
        exe = os.path.join(os.path.dirname(self.app_dir), os.path.basename(LAUNCHER_ZIP_NAME))
        try:
            if data[:2] != b"MZ":
                return
            # the new one is written in full first, so a stop or a full disk at any point leaves a launcher in place
            # (readiness review: the old one used to be moved aside before the new one was written)
            with open(exe + ".part", "wb") as f:
                f.write(data)
            old = _free_old_name(exe)
            if os.path.exists(exe):
                os.replace(exe, old)
            try:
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

    # ---------- the version before (stage 10, item 144) ----------
    def previous(self):
        """The version kept as app.previous, if it can be gone back to: a whole one, another version than this, that reads
        the tracker's data as this one keeps it (db.SCHEMA_VERSION) on this copy's Python. None otherwise."""
        if not self.portable:
            return None
        prev = os.path.join(os.path.dirname(self.app_dir), "app.previous")

        def number(folder, name, pattern):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                m = re.search(pattern, f.read(), re.M)
            return m.group(1) if m else None
        try:
            if not os.path.isfile(os.path.join(prev, "index.html")) or not os.path.isfile(os.path.join(prev, "updater.py")):
                return None
            version = number(prev, "server.py", r'^VERSION = "(\d+\.\d+(?:\.\d+)?)"')
            keeps, reads = (number(d, "db.py", r"^SCHEMA_VERSION = (\d+)") for d in (self.app_dir, prev))
            needs = number(prev, "updater.py", r"^OLDEST_PYTHON = (\(\d+, \d+\))")
        except (OSError, UnicodeError):
            return None
        if not version or version_tuple(version) == version_tuple(self.version) or not keeps or not reads or int(reads) < int(keeps):
            return None
        if needs and tuple(int(x) for x in re.findall(r"\d+", needs)) > sys.version_info[:2]:
            return None
        return version

    def _note_kept(self, folder, version):
        """Keep what the version now in app.previous holds (each file's checksum), so going back to it can tell whether it's
        still whole (807)."""
        if not self.data_dir:
            return
        try:
            safefile.write_json(os.path.join(self.data_dir, KEPT_LIST), {"version": str(version), "files": _sums(folder)})
        except OSError as e:
            log.info("Couldn't note what version %s holds: %s", version, e)

    def _published(self, version):
        """{file: checksum} of a released version's program files, from its own file list on GitHub; None when that can't be
        had (offline, or a release from before the lists: 7.96)."""
        try:
            with self._get(f"{API_TAG}/v{version}") as r:
                rel = json.load(r)
            asset, digest = next((str(a.get("browser_download_url")), str(a.get("digest"))) for a in rel.get("assets") or []
                                 if re.fullmatch(LIST_ASSET, str(a.get("name", "")).lower()))
            if not self._trusted(asset):
                return None
            with self._open_checked(asset) as r:
                raw = r.read(MAX_LIST + 1)
            if "sha256:" + hashlib.sha256(raw).hexdigest() != digest.lower():
                return None
            lst = json.loads(raw.decode("utf-8"))
            files = {str(f["path"])[4:]: str(f["sha256"]).lower() for f in lst["files"] if str(f["path"]).startswith("app/")}
            return files if "server.py" in files and version_tuple(lst.get("version")) == version_tuple(version) else None
        except Exception as e:  # noqa: BLE001 - the copy is looked at here instead
            log.info("Couldn't get version %s's file list: %s", version, e)
            return None

    def _looks_whole(self, prev):
        """Files of a kept version that plainly aren't whole, with nothing to compare them with: a program that can't be read to
        its end, a page or list cut short, an empty file, and one that the version's own page or programs ask for but isn't there."""
        here, bad = set(_files(prev)), []
        ours = {f[:-3] for f in _files(self.app_dir) if f.endswith(".py") and "/" not in f}
        for rel in sorted(here):
            path = os.path.join(prev, rel)
            if rel.endswith(".py"):
                if not _reads(path):
                    bad.append(rel)
                    continue
                with open(path, "rb") as f:
                    asks = re.findall(rb"^(?:import|from) (\w+)", f.read(), re.M) if "/" not in rel else []
                bad += [f"{m}.py" for m in {a.decode() for a in asks} & ours if f"{m}.py" not in here and not any(x.startswith(m + "/") for x in here)]
            elif rel.endswith((".html", ".json", ".js", ".css")):
                with open(path, encoding="utf-8", errors="replace") as f:
                    text = f.read().strip()
                if not text or (rel == "index.html" and not text.endswith("</html>")) or (rel.endswith(".json") and not _json(text)):
                    bad.append(rel)
                elif rel == "index.html":
                    bad += [x for x in re.findall(r"<!-- include (\S+) -->", text) if x not in here]
            elif not os.path.getsize(path):
                bad.append(rel)
        return sorted(set(bad))

    def kept_whole(self, version):
        """Whether app.previous still holds what it held when it was kept. One kept by a version before 8.68 has no list here:
        it's compared with the list published with it (971), or, when that can't be had, looked through (_looks_whole)."""
        prev = os.path.join(os.path.dirname(self.app_dir), "app.previous")
        try:
            with open(os.path.join(self.data_dir, KEPT_LIST), encoding="utf-8") as f:
                kept = json.load(f)
        except (OSError, ValueError, TypeError):
            kept = {}
        try:
            files = kept.get("files") if isinstance(kept, dict) and kept.get("version") == version else None
            if not isinstance(files, dict):
                files = self._published(version)
            if files:
                now = _sums(prev)
                bad = [rel for rel, s in files.items() if now.get(rel) != s]
            else:
                bad = self._looks_whole(prev)
        except OSError as e:
            bad = [str(e)]
        if bad:
            log.warning("The version kept before this one (%s) isn't whole: %s", version, ", ".join(bad[:5]))
        return not bad

    def go_back(self):
        """Swap this version and the one before it (app and app.previous), so the one before starts next and this one is kept
        in its place. (ok, message). The mark an update leaves is left too: the launcher then starts the other version by
        itself, and puts this one back if it won't start. Cut short, app.new is what the launcher finishes with."""
        with self._busy_lock:
            if self.state.get("busy") or self.state.get("installed"):
                return False, "An update is being installed. Try again when it's finished."
            self.state["busy"] = True
        try:
            version = self.previous()
            if not version:
                return False, "There's no earlier version here to go back to."
            if not self.kept_whole(version):
                return False, (f"The copy of version {version} kept here is damaged, so nothing was changed. "
                               "You can download that version from the tracker's GitHub page instead.")
            root = os.path.dirname(self.app_dir)
            new, prev = os.path.join(root, "app.new"), os.path.join(root, "app.previous")
            shutil.rmtree(new, ignore_errors=True)
            os.rename(prev, new)
            mark = os.path.join(self.data_dir, PENDING)
            try:
                safefile.write_bytes(mark, version.encode("utf-8"))
                os.rename(self.app_dir, prev)
                try:
                    os.rename(new, self.app_dir)
                except OSError:
                    os.rename(prev, self.app_dir)
                    raise
            except OSError:
                try:
                    os.remove(mark)
                except OSError:
                    pass
                os.rename(new, prev)
                raise
            for keep in KEEP_FILES:   # (made on this PC, perhaps since that version was last used)
                here, there = os.path.join(prev, keep), os.path.join(self.app_dir, keep)
                try:
                    if os.path.isfile(here) and not os.path.isfile(there):
                        shutil.copy2(here, there)
                except OSError as e:
                    log.info("Couldn't bring %s along: %s", keep, e)
            self._note_kept(prev, self.version)
            self.state.update(installed=version, available=False)
            log.info("Changed from version %s to %s, kept from before.", self.version, version)
            return True, f"Changed to version {version}."
        except Exception as e:  # noqa: BLE001
            log.exception("Couldn't change to the version before")
            why = ("Windows wouldn't let the tracker move its files" if isinstance(e, OSError)
                   else "something unexpected went wrong (the details are in the tracker's log)")
            return False, f"Couldn't change versions: {why}, so nothing was changed. Try again."
        finally:
            self.state["busy"] = False

    def install(self, progress=None):
        """Download the latest release, check it, and swap the whole app folder for the new one.
        Returns (ok, message). The previous app folder is kept as app.previous; if the new version
        doesn't start, the launcher puts it back. With a file list in the release, only the files that
        changed are downloaded (phase 5 step 8); otherwise, or if that fails, the whole zip."""
        if not self.portable:
            return False, "This copy can't update itself. Download the new version from GitHub instead."
        if not self.state.get("available") or not self._trusted(self.state.get("asset")):
            return False, "There's no update to install. Check for updates first."
        with self._busy_lock:   # two clicks at once: one install
            if self.state.get("busy"):
                return False, "The update is already being installed."
            self.state["busy"] = True
            # What this install uses, fixed now: a check finishing meanwhile can't change it halfway.
            asset, want, latest = self.state.get("asset"), self.state.get("digest"), self.state.get("latest")
            list_asset, list_digest = self.state.get("list_asset"), self.state.get("list_digest")
            signature = self.state.get("signature")
        try:
            want = str(want or "")
            if not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", want):
                log.warning("GitHub gave no checksum for the update, so it wasn't installed")
                return False, "GitHub didn't say what the download should contain, so it wasn't installed. Try again later."
            if signing.PUBLIC_KEYS:   # (8.44: before anything is downloaded; the checksums it signs are the ones used below)
                try:
                    signed = self._signed(signature, latest, want, list_digest)
                except OSError as e:
                    log.info("Update: the signature couldn't be downloaded (%s)", e)
                    return False, "Couldn't download the update's signature, so it wasn't installed. Try again later."
                if not signed:
                    log.warning("Update %s isn't signed with the tracker's own key, so it wasn't installed", latest)
                    return False, ("This update isn't signed by the tracker's maker, so it wasn't installed. Your copy is "
                                   "fine as it is. Don't download this version by hand either.")
            got = None
            if list_asset:
                try:
                    got = self._changed_only(asset, want, list_asset, list_digest, latest, progress)
                except _NotThisWay as e:
                    log.info("Update: the whole zip instead of only the changed files (%s)", e)
                except Exception as e:  # noqa: BLE001 (any problem on this way: the whole zip, which is checked as before)
                    log.info("Update: the whole zip instead of only the changed files (%s: %s)", type(e).__name__, e)
            if got is None:
                got = self._whole(asset, want, progress)
                if isinstance(got, str):
                    return False, got
            files, launcher = got
            return self._apply(files, launcher, latest)
        except Exception as e:  # noqa: BLE001
            log.exception("Update failed")   # the kind of problem goes in the log only (audit Part 9)
            why = ("Windows wouldn't let the tracker write or replace its files" if isinstance(e, OSError)
                   else "something unexpected went wrong (the details are in the tracker's log)")
            return False, (f"Couldn't install the update: {why}, so nothing was changed. Try again, or download it "
                           "from GitHub instead.")
        finally:
            shutil.rmtree(os.path.join(os.path.dirname(self.app_dir), "app.new"), ignore_errors=True)
            self.state["busy"] = False

    def _signed(self, url, latest, want, list_digest):
        """Whether the release's signature file signs this version, zip and file list (signing.check)."""
        if not self._trusted(url):
            return False
        try:
            with self._open_checked(url) as r:
                raw = r.read(signing.MAX_FILE + 1)
        except (_NotThisWay, _Elsewhere):
            return False
        listed = str(list_digest or "").lower()
        return len(raw) <= signing.MAX_FILE and signing.check(raw, str(latest), want[7:].lower(), listed[7:] if listed.startswith("sha256:") else None)

    def _open_checked(self, url, accept="application/octet-stream", headers=None):
        r = self._get(url, accept=accept, headers=headers) if headers else self._get(url, accept=accept)
        final = urlparse(r.geturl()).hostname or ""
        if not (final == "github.com" or final.endswith(".githubusercontent.com")):
            r.close()
            raise _NotThisWay("an unexpected place")
        return r

    def _whole(self, asset, want, progress):
        """The whole release zip, checked against GitHub's checksum: (files, zip) or a message saying why not."""
        try:
            r = self._get(asset, accept="application/octet-stream")
        except _Elsewhere:
            return "The download came from an unexpected place, so it wasn't installed."
        with r:
            final = urlparse(r.geturl()).hostname or ""
            if not (final == "github.com" or final.endswith(".githubusercontent.com")):
                return "The download came from an unexpected place, so it wasn't installed."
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
            return "The download was unexpectedly large, so it wasn't installed."
        if hashlib.sha256(blob).hexdigest() != want[7:].lower():
            log.warning("Update download didn't match GitHub's checksum")
            return "The download was damaged or changed on the way, so it wasn't installed. Try again later."
        z = zipfile.ZipFile(io.BytesIO(blob))
        files = {}
        for name in z.namelist():
            if not name.startswith(APP_PREFIX) or name.endswith("/"):
                continue
            rel = name[len(APP_PREFIX):]
            if not _safe_rel(rel):
                return "The download didn't look right, so it wasn't installed."
            files[rel] = z.read(name)
        log.info("Update: downloaded the whole zip (%.1f MB)", len(blob) / 1e6)
        return files, z

    def _changed_only(self, asset, want, list_asset, list_digest, latest, progress):
        """Only the files that changed, out of the release zip by range requests: (files, launcher bytes or None),
        where an unchanged file is a _Local to copy. Raises _NotThisWay (or anything else) for the whole zip."""
        list_digest = str(list_digest or "")
        if not self._trusted(list_asset) or not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", list_digest):
            raise _NotThisWay("no checksum for the file list")
        if progress:
            progress(None, "Finding what changed")
        with self._open_checked(list_asset) as r:
            raw = r.read(MAX_LIST + 1)
        if len(raw) > MAX_LIST or hashlib.sha256(raw).hexdigest() != list_digest[7:].lower():
            raise _NotThisWay("the file list didn't match GitHub's checksum")
        lst = json.loads(raw.decode("utf-8"))
        # the list must be this release's and this zip's (GitHub's checksum of the zip is inside it)
        if lst.get("format") != 1 or version_tuple(lst.get("version")) != version_tuple(latest) or "sha256:" + str(lst.get("zip_sha256", "")).lower() != want.lower():
            raise _NotThisWay("the file list is for another download")
        size = int(lst.get("zip_size") or 0)
        if size > MAX_DOWNLOAD:
            raise _NotThisWay("the file list didn't look right")
        files, need, launcher = {}, [], None
        launcher_rel = LAUNCHER_ZIP_NAME[len(LIST_TOP):]
        exe = os.path.join(os.path.dirname(self.app_dir), os.path.basename(LAUNCHER_ZIP_NAME))
        for f in lst.get("files") or []:
            path, sha, n = str(f.get("path", "")), str(f.get("sha256", "")).lower(), int(f.get("size", -1))
            at, csize, method = int(f.get("at", -1)), int(f.get("csize", -1)), int(f.get("method", -1))
            if not re.fullmatch(r"[0-9a-f]{64}", sha) or not 0 <= n <= MAX_DOWNLOAD or at < 0 or csize < 0 or at + csize > size or method not in (0, 8):
                raise _NotThisWay("the file list didn't look right")
            if path == launcher_rel:
                here = exe
            elif path.startswith("app/") and _safe_rel(path[4:]):
                here = os.path.join(self.app_dir, *path[4:].split("/"))
            else:
                raise ValueError("the file list didn't look right")
            same = os.path.isfile(here) and os.path.getsize(here) == n and _sha_file(here) == sha
            if path == launcher_rel:
                if not same:
                    need.append((at, csize, method, sha, n, None))
            elif same:
                files[path[4:]] = _Local(here, sha, n)
            else:
                need.append((at, csize, method, sha, n, path[4:]))
        if "server.py" not in files and not any(x[5] == "server.py" for x in need):
            raise ValueError("the file list didn't look right")
        total = sum(x[1] for x in need)
        if total > WHOLE_SHARE * size:
            raise _NotThisWay(f"{total / 1e6:.1f} MB of {size / 1e6:.1f} MB changed")
        need.sort()
        ranges = []
        for x in need:   # neighbouring files in one request
            if ranges and x[0] - ranges[-1][1] <= RANGE_GAP:
                ranges[-1][1] = max(ranges[-1][1], x[0] + x[1]); ranges[-1][2].append(x)
            else:
                ranges.append([x[0], x[0] + x[1], [x]])
        if len(ranges) > MAX_RANGES:
            raise _NotThisWay(f"{len(ranges)} pieces")
        fetched = sum(b - a for a, b, _ in ranges)
        got = 0
        for a, b, items in ranges:
            if b == a:
                blob = b""
            else:
                with self._open_checked(asset, headers={"Range": f"bytes={a}-{b - 1}"}) as r:
                    status = getattr(r, "status", None) or (r.getcode() if hasattr(r, "getcode") else None)
                    cr = str((getattr(r, "headers", None) or {}).get("Content-Range") or "")
                    if status != 206 or not cr.startswith(f"bytes {a}-{b - 1}/"):
                        raise _NotThisWay("GitHub didn't send part of the download")
                    blob = r.read(b - a + 1)
                if len(blob) != b - a:
                    raise _NotThisWay("a piece of the download was cut short")
            for at, csize, method, sha, n, rel in items:
                piece = blob[at - a:at - a + csize]
                data = piece if method == 0 else zlib.decompressobj(-15).decompress(piece, n + 1)
                if len(data) != n or hashlib.sha256(data).hexdigest() != sha:
                    raise _NotThisWay("a changed file was damaged on the way")
                if rel is None:
                    launcher = data
                else:
                    files[rel] = data
            got += b - a
            if progress:
                progress(round(90 * got / fetched) if fetched else 90,
                         f"Downloading {len(need)} changed file{'' if len(need) == 1 else 's'}: {got / 1e6:.1f} MB of {fetched / 1e6:.1f} MB")
        log.info("Update: %d changed files, %.1f MB downloaded of a %.1f MB zip (%d kept)", len(need), fetched / 1e6, size / 1e6,
                 sum(isinstance(v, _Local) for v in files.values()))
        return files, launcher

    @staticmethod
    def _python_needed(files):
        """The oldest Python the new version runs on, from its own updater.py ((0, 0) when it doesn't say)."""
        own = files.get("updater.py", b"")
        if isinstance(own, _Local):
            with open(own.path, "rb") as f:
                own = f.read()
        m = re.search(rb"^OLDEST_PYTHON = \((\d+), (\d+)\)", own, re.M)
        return (int(m.group(1)), int(m.group(2))) if m else (0, 0)

    def _apply(self, files, launcher, latest):
        """Put the new files in place (files: rel -> bytes or _Local), then swap the folders and the launcher.
        launcher: the zip (whole download), the launcher's new bytes, or None to keep it."""
        swapped = False
        try:
            if "server.py" not in files or "index.html" not in files:
                return False, "The download didn't look right, so it wasn't installed."
            top = files["server.py"]
            if isinstance(top, _Local):
                with open(top.path, "rb") as f:
                    top = f.read()
            inside = re.search(rb'^VERSION = "([^"]+)"', top, re.M)
            if not inside or version_tuple(inside.group(1).decode()) != version_tuple(latest):
                return False, "The download isn't the version it should be, so it wasn't installed."
            needs = self._python_needed(files)
            if needs > sys.version_info[:2]:
                return False, (f"Version {latest} needs a newer copy of Python than the one that came with this download, and an update can't "
                               "replace that. Download the tracker again from its GitHub page, unzip it, and move your data folder into it.")
            root = os.path.dirname(self.app_dir)
            free = shutil.disk_usage(root).free
            if free < 3 * sum(v.size if isinstance(v, _Local) else len(v) for v in files.values()) + 1_000_000_000:
                return False, "There isn't enough free disk space to install the update. Free up some space and try again."
            # 1. The new app folder, complete, next to the current one. Files the tracker makes on
            #    each PC (career and want names read from your game) come along.
            new, prev = os.path.join(root, "app.new"), os.path.join(root, "app.previous")
            shutil.rmtree(new, ignore_errors=True)
            for rel, data in files.items():
                dest = os.path.join(new, *rel.split("/"))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                if isinstance(data, _Local):   # kept from this copy, and checked again once copied
                    shutil.copyfile(data.path, dest)
                    if _sha_file(dest) != data.sha:
                        raise ValueError(f"{rel} changed while it was copied")
                    continue
                with open(dest, "wb") as f:
                    f.write(data)
                    f.flush()
                    os.fsync(f.fileno())
            for keep in KEEP_FILES:
                cur = os.path.join(self.app_dir, keep)
                if keep not in files and os.path.isfile(cur):
                    shutil.copy2(cur, os.path.join(new, keep))
            # 2. Swap the folders: two renames. If the second fails, the first is undone. An old app.previous
            #    Windows wouldn't let go of (a file still open) is moved aside, never mixed into the new one. Studio's
            #    Speex library, once loaded, holds the app folder: let go of first (it loads again when it's needed).
            speex = sys.modules.get("studio.sound")
            if speex:
                speex.let_go()
            shutil.rmtree(prev, ignore_errors=True)
            if os.path.exists(prev):
                n = 1
                while os.path.exists(f"{prev}.{n}"):
                    n += 1
                os.rename(prev, f"{prev}.{n}")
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
            self._note_kept(prev, self.version)
            # 3. The launcher last: once the app folder is new, the new launcher matches it.
            if isinstance(launcher, (bytes, bytearray)):
                self._put_launcher(launcher)
            elif launcher is not None:
                self._swap_launcher(launcher)
            self.state.update(installed=latest, available=False)
            log.info("Updated to version %s (%d files).", latest, len(files))
            return True, f"Updated to version {latest}."
        except Exception:
            if swapped:   # the new version is already in place: saying "nothing was changed" would be wrong
                log.exception("Updated to version %s, but something after the swap failed", latest)
                self.state.update(installed=latest, available=False)
                return True, f"Updated to version {latest}."
            raise
