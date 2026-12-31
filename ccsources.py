"""Where custom content came from, and its updates (only ever when the player asks).

A package file doesn't say where it was downloaded from, and Mod The Sims doesn't put its download number in
the file names (checked on 56 files from 14 downloads, 2026-12-01). So the player links a file to its page
once (or the tracker remembers the page when it installs an update), and the link is kept in the data folder:
<data>/Custom Content Sources.json, by game folder and by the file's path inside Downloads.

Mod The Sims pages (modthesims.info/d/<number>) are read for their title, their downloads and their pictures.
Each download link is getfile.php?file=<file number>&v=<upload time>: a new upload time, or a new file, on
the page since it was linked means an update. Other sites are kept as a link only (no update check).
Nothing is fetched unless the player presses a button; the only sites contacted are modthesims.info and its
download and picture hosts, and the tracker says who it is ("Sims 2 Tracker"), never who the player is.
"""
import html
import http.client
import logging
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.parse
import urllib.request
import zipfile

import safefile
import savebackup

log = logging.getLogger("tracker")

FILE_NAME = "Custom Content Sources.json"
AGENT = "Sims 2 Tracker"
MTS_DOMAINS = ("modthesims.info", "modthesims2.com")   # its pages, and its file server (skuld.modthesims2.com) downloads redirect to


def mts_host(host):
    host = (host or "").lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in MTS_DOMAINS)
PAGE_RE = re.compile(r"^https?://(?:www\.|db\.|direct\.)?modthesims\.info/(?:d/(\d{1,9})(?:/[^?#]*)?|download\.php\?t=(\d{1,9}))", re.I)
LINK_RE = re.compile(r'<a class="downloadlink" href="(https://chii\.modthesims\.info/getfile\.php\?file=(\d+)&(?:amp;)?v=(\d+))">\s*([^<]+?)\s*</a>')
IMAGE_RE = re.compile(r'(https://thumbs\.modthesims\.info/getimage\.php\?file=\d+)')
ARCHIVES = (".zip", ".rar", ".7z")
MAX_DOWNLOAD = 200_000_000
DOWNLOAD_TIME = 1800   # seconds for one download in all (200 MB at about 110 KB a second)
MAX_UNPACKED, MAX_FILES = 2_000_000_000, 20_000   # an archive that unpacks to more is refused (a "zip bomb" would fill the disk)


def page_number(url):
    """The download number of a Mod The Sims page address, or None for any other address."""
    m = PAGE_RE.match((url or "").strip())
    return int(m.group(1) or m.group(2)) if m else None


class _Redirects(urllib.request.HTTPRedirectHandler):
    """Each redirect is checked before it's followed, not only where it ends (audit CC6)."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlparse(newurl or "")
        if u.scheme != "https" or not mts_host(u.hostname):
            raise ValueError("Mod The Sims sent the download somewhere else, so it wasn't fetched.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_Redirects)


class HopCheck(urllib.request.HTTPRedirectHandler):
    """Each redirect checked before it's followed (https, and a host `allowed` accepts), as _Redirects does for Mod The
    Sims: otherwise a site could send the tracker to an address on the player's own network (readiness review)."""

    def __init__(self, allowed, why):
        super().__init__()
        self.allowed, self.why = allowed, why

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlparse(newurl or "")
        if u.scheme != "https" or not self.allowed((u.hostname or "").lower().rstrip(".")):
            raise ValueError(self.why)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def read_within(r, limit, seconds, clock=time.monotonic):
    """Up to limit + 1 bytes of a reply, read in pieces and given up once `seconds` have passed in all. The socket's own
    time limit is for each read, so a site sending a byte at a time could otherwise hold a request for hours (readiness
    review). Raises TimeoutError (an OSError, so it reads as "didn't answer")."""
    end, chunks, got = clock() + seconds, [], 0
    while got <= limit:
        piece = r.read(min(256 * 1024, limit + 1 - got))
        if not piece:
            break
        chunks.append(piece)
        got += len(piece)
        if clock() > end:
            raise TimeoutError("the site took too long to answer")
    return b"".join(chunks)


def _open(req, timeout=30):
    return _opener.open(req, timeout=timeout)


def _get(url, limit=MAX_DOWNLOAD):
    if urllib.parse.urlparse(url).scheme != "https" or not mts_host(urllib.parse.urlparse(url).hostname):
        raise ValueError("The tracker only fetches from Mod The Sims.")
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    try:
        with _open(req, timeout=30) as r:
            final = urllib.parse.urlparse(r.geturl())
            if final.scheme != "https" or not mts_host(final.hostname):
                raise ValueError("Mod The Sims sent the download somewhere else, so it wasn't fetched.")
            data = read_within(r, limit, DOWNLOAD_TIME)
    except http.client.HTTPException as e:   # a reply cut short isn't an OSError: treated as one, like a dropped line (CC5)
        raise OSError(f"Mod The Sims' reply was cut short ({type(e).__name__})") from e
    if len(data) > limit:
        raise ValueError("That download is too big.")
    return data


def read_page(number, fetch=None):
    """{"number", "url", "title", "files": [{"file", "v", "name", "url"}], "images": [...]} of a Mod The Sims download page."""
    url = f"https://modthesims.info/d/{int(number)}"
    text = (fetch or _get)(url).decode("utf-8", "replace")
    title = re.search(r"<title>(?:Mod The Sims - )?([^<]*)</title>", text)
    files = [{"file": int(fid), "v": int(v), "name": html.unescape(name).strip(), "url": html.unescape(link)}
             for link, fid, v, name in dict.fromkeys(LINK_RE.findall(text))]
    if not files:
        raise ValueError("That page has no downloads the tracker can read (is it a Sims 2 download page?).")
    return {"number": int(number), "url": url, "title": html.unescape(title.group(1)).strip() if title else url,
            "files": files, "images": list(dict.fromkeys(IMAGE_RE.findall(text)))[:8]}


def updates_on(page, known):
    """The downloads on a page that are new or newer than `known` ({file number: upload time})."""
    return [f for f in page["files"] if str(f["file"]) not in known or f["v"] > known[str(f["file"])]]


class Sources:
    """The page each Downloads file came from, per game folder (instance id)."""

    def __init__(self, data_dir, fetch=None):
        self.path = os.path.join(data_dir, FILE_NAME)
        self.fetch = fetch or _get
        self.lock = threading.Lock()

    def _load(self):
        """Every link, to change them: raises when the file is there but can't be read (never written over then)."""
        return safefile.read_list(self.path, {}, "the list of where custom content came from")

    def all(self, inst):
        """{path inside Downloads: {"url", "title", "page", "known": {file: v}, "linked"}}."""
        try:
            return self._load().get(f"game-{int(inst)}", {})
        except safefile.Unreadable as e:
            log.warning("%s", e)
            return {}

    def link(self, inst, rels, url, page=None, missed=()):
        """Link these files to a page. A Mod The Sims page is read now, and what's on it then is taken as
        the version you have, but for the downloads in `missed` (their file numbers: see mark_installed)."""
        url = (url or "").strip()
        if not re.match(r"^https?://[^\s/$.?#][^\s]*$", url) or len(url) > 500:
            raise ValueError("That doesn't look like a web address.")
        number = page_number(url)
        if number and page is None:
            page = read_page(number, self.fetch)
        entry = {"url": page["url"] if page else url, "title": page["title"] if page else url, "page": number,
                 "known": {str(f["file"]): f["v"] for f in page["files"] if str(f["file"]) not in missed} if page else {},
                 "linked": time.time()}
        with self.lock:
            try:
                data = self._load()
            except safefile.Unreadable as e:
                if page is None:   # the player's own link: they're told
                    raise
                log.warning("The new files' page isn't noted: %s", e)   # (the update is in already)
                return entry
            game = data.setdefault(f"game-{int(inst)}", {})
            for rel in rels:
                game[rel] = entry
            safefile.write_json(self.path, data, indent=1)
        return entry

    def unlink(self, inst, rels):
        with self.lock:
            data = self._load()
            game = data.get(f"game-{int(inst)}", {})
            for rel in rels:
                game.pop(rel, None)
            safefile.write_json(self.path, data, indent=1)

    def moved(self, inst, old_rel, new_rel):
        """Keep a link when the tracker installs an update under another name."""
        with self.lock:
            try:
                data = self._load()
            except safefile.Unreadable as e:   # (the file has moved already)
                log.warning("The new name of %s isn't noted: %s", os.path.basename(old_rel), e)
                return
            game = data.get(f"game-{int(inst)}", {})
            if old_rel in game:
                game[new_rel] = game.pop(old_rel)
                safefile.write_json(self.path, data, indent=1)

    def mark_installed(self, inst, number, page, missed=()):
        """After an update from a page is installed, what's on it now is the version you have. (146) The downloads in
        `missed` (their file numbers, as text) couldn't be unpacked or put in: the version you had stays noted, so the
        next check offers them again."""
        with self.lock:
            try:
                data = self._load()
            except safefile.Unreadable as e:   # (the update is in already)
                log.warning("The update isn't noted: %s", e)
                return
            for entry in data.get(f"game-{int(inst)}", {}).values():
                if entry.get("page") == number:
                    had = entry.get("known") or {}
                    entry["known"] = {str(f["file"]): f["v"] for f in page["files"] if str(f["file"]) not in missed}
                    entry["known"].update({k: had[k] for k in missed if k in had})
                    entry["title"] = page["title"]
            safefile.write_json(self.path, data, indent=1)

    def check(self, inst, progress=None):
        """Read every linked Mod The Sims page (once each) and list the ones with updates:
        [{"page", "title", "url", "files": [the linked files], "new": [downloads]}], plus pages that couldn't be read."""
        pages = {}
        for rel, entry in self.all(inst).items():
            if entry.get("page"):
                pages.setdefault(entry["page"], {"entry": entry, "files": []})["files"].append(rel)
        found, failed = [], []
        for k, (number, info) in enumerate(sorted(pages.items())):
            if progress:
                progress(k, len(pages), info["entry"].get("title") or f"page {number}")
            try:
                page = read_page(number, self.fetch)
            except (OSError, ValueError, http.client.HTTPException) as e:
                failed.append({"page": number, "title": info["entry"]["title"], "error": str(e)})
                continue
            new = updates_on(page, info["entry"].get("known") or {})
            if new:
                found.append({"page": number, "title": page["title"], "url": page["url"], "files": sorted(info["files"]), "new": new})
        return {"updates": found, "failed": failed, "checked": len(pages)}


# ---------------------------------------------------------------- unpacking downloads

def _tool(name):
    """Windows' own tar (it reads .zip, .rar and .7z) or 7-Zip's 7z.exe, if they're there."""
    if name == "tar":
        places = [os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "tar.exe")]
    else:
        places = [os.path.join(os.environ.get(v, ""), "7-Zip", "7z.exe") for v in ("ProgramFiles", "ProgramFiles(x86)")]
    return next((p for p in places if os.path.isfile(p)), None)


LIST_TIMEOUT, UNPACK_TIMEOUT = 60, 300   # seconds: a damaged archive must never leave the tracker waiting for ever


def _call(cmd, timeout):
    """Run an archive tool without a window. Returns its CompletedProcess, or None if it failed to start or took
    longer than `timeout` (it's stopped then)."""
    try:
        return subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout, creationflags=0x08000000)
    except (subprocess.TimeoutExpired, OSError):
        return None


def _run(cmd):
    """The text a listing command prints (with plain line endings), or None if it failed."""
    r = _call(cmd, LIST_TIMEOUT)
    if r is None or r.returncode != 0:
        return None
    return r.stdout.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")


def _inside(path, folder):
    """Whether `path` is inside `folder` (both real paths; Windows ignores upper and lower case)."""
    return os.path.normcase(os.path.realpath(path)).startswith(os.path.normcase(os.path.realpath(folder)) + os.sep)


def _empty(folder):
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder, exist_ok=True)


def _parse_tar(text):
    """`tar -tvf` lines -> [(name, size, kind)]; kind "file", "dir" or "link" (symbolic or hard).
    None if any line can't be read: a listing that's only partly understood can't vouch for the archive."""
    out = []
    for line in text.splitlines():
        if not line.strip():
            continue
        m = re.match(r"^(\S)\S*\s+\d+\s+\S+\s+\S+\s+(\d+)\s+\S+\s+\d+\s+\S+\s+(.*)$", line)
        if not m:
            return None
        t, size, name = m.groups()
        kind = "dir" if t == "d" else "link" if t in "lh" else "file"
        if kind == "link":
            name = re.split(r" -> | link to ", name)[0]
        out.append((name, int(size), kind))
    return out


def _parse_7z(text):
    """`7z l -slt` -> [(name, size, kind)]: one block per entry after the "----------" line, blocks separated by
    blank lines. None if the listing isn't in that shape (then nothing is vouched for)."""
    if "\n----------\n" not in "\n" + text:
        return None
    out = []
    for block in ("\n" + text).split("\n----------\n", 1)[1].split("\n\n"):   # at the separator line itself, as checked above
        lines = [line for line in block.strip().splitlines() if line.strip()]
        if not lines:
            continue
        f = dict(line.split(" = ", 1) for line in lines if " = " in line)
        if "Path" not in f:
            return None
        attrs, mode = f.get("Attributes", ""), f.get("Mode", "")
        link = (f.get("Symbolic Link") or f.get("Hard Link") or mode.startswith("l")
                or re.search(r"(^|\s|-)l[r-][w-][x-]", attrs))
        kind = "link" if link else "dir" if f.get("Folder") == "+" or attrs.startswith("D") else "file"
        try:
            out.append((f["Path"], int(f.get("Size") or 0), kind))
        except ValueError:
            return None
    return out


def _one_of_each(files):
    """(2376) Raises ValueError when an archive holds two packages of one name in one folder: Windows doesn't tell capitals
    apart, so the last one unpacked over the first, unasked. files: [(name, what tells its bytes apart)]."""
    seen = {}
    for name, what in files:
        plain = name.replace("\\", "/").removeprefix("./")
        if plain.lower().endswith(".package") and seen.setdefault(plain.lower(), what) != what:
            raise ValueError(f"It has more than one {plain.rsplit('/', 1)[-1]} in the same folder: "
                             "unpack it yourself and choose the one you want.")


def _safe_listing(text, parse, dest=None):
    """True if every entry stays inside the folder it's unpacked into, none is a link, and it isn't far too big.
    Raises ValueError for an archive that's unsafe. False if it couldn't be listed or the listing couldn't be read
    with confidence (then the other tool is tried, and if neither can vouch for it, nothing is unpacked)."""
    if text is None:
        return False
    entries = parse(text)
    if not entries:
        return False
    for name, size, kind in entries:
        n = name.replace("\\", "/")
        if kind == "link" or n.startswith("/") or ":" in n or ".." in n.split("/"):
            raise ValueError("That archive has files that would land outside its folder (or links), so it wasn't unpacked.")
    _one_of_each((name, n) for n, (name, _, kind) in enumerate(entries) if kind == "file")   # (a listing can't say whether two are the same)
    if len(entries) > MAX_FILES or sum(e[1] for e in entries) > MAX_UNPACKED:
        raise ValueError("That archive unpacks to far more than any mod would, so it wasn't unpacked.")
    if dest:   # the space its listing says it needs, not only a guess from its size (readiness review)
        savebackup.check_space(dest, sum(e[1] for e in entries), "unpacking this file")
    return True


def unpack(archive, dest):
    """Unpack a .zip (Python itself), or a .rar/.7z (Windows' own tar, which reads most of them; 7-Zip for
    the rest, if it's installed). Every path is checked to stay inside `dest`. Returns the .package files."""
    os.makedirs(dest, exist_ok=True)
    low = archive.lower()
    if low.endswith(".package"):
        savebackup.check_space(dest, os.path.getsize(archive), "this file")   # the 1 GB the game needs to save (SV3)
        shutil.copy2(archive, os.path.join(dest, os.path.basename(archive)))
    elif low.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            infos = z.infolist()
            if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_UNPACKED:
                raise ValueError("That archive unpacks to far more than any mod would, so it wasn't unpacked.")
            savebackup.check_space(dest, sum(i.file_size for i in infos), "unpacking this file")
            for n in z.namelist():
                if not _inside(os.path.join(dest, n), dest):
                    raise ValueError("That archive tries to put files outside its folder, so it wasn't unpacked.")
            _one_of_each((i.filename, (i.CRC, i.file_size)) for i in infos if not i.is_dir())
            z.extractall(dest)
    elif low.endswith((".rar", ".7z")):
        # Listed first, so nothing that would land outside `dest` (or is a link, or is far too big) is ever
        # unpacked: the check after unpacking can only see what landed inside.
        tar, seven = _tool("tar"), _tool("7z")
        savebackup.check_space(dest, 3 * os.path.getsize(archive), "unpacking this file")   # sizes aren't known yet: a guess
        ok = False
        if tar and _safe_listing(_run([tar, "-tvf", archive]), _parse_tar, dest):
            r = _call([tar, "-xf", archive, "-C", dest], UNPACK_TIMEOUT)
            ok = r is not None and r.returncode == 0
            if not ok:
                _empty(dest)   # nothing half-unpacked by tar is left for 7-Zip to unpack over
        # -p-: never ask for a password (a protected archive just fails); -y: never ask anything else either
        if not ok and seven and _safe_listing(_run([seven, "l", "-slt", "-p-", archive]), _parse_7z, dest):
            r = _call([seven, "x", "-y", "-p-", "-o" + dest, archive], UNPACK_TIMEOUT)
            ok = r is not None and r.returncode == 0
        if not ok:
            _empty(dest)
            raise ValueError("The tracker couldn't check and unpack that archive safely (Windows' own tar couldn't, and 7-Zip isn't installed or couldn't either). Unpack it yourself, then install the .package files.")
    else:
        raise ValueError("That isn't a .package file or an archive the tracker can unpack (.zip, .rar or .7z).")
    return _unpacked(dest)


def _unpacked(dest):
    """The .package files unpacked into dest, once everything there is checked: nothing outside it, no folder that is a
    link or junction to somewhere else (the walk wouldn't go into one, so what it led to was never looked at: readiness
    review), and not far too much."""
    out, total, count = [], 0, 0
    for dp, dirs, fn in os.walk(dest):
        for d in dirs:
            p = os.path.join(dp, d)
            if os.path.islink(p) or os.path.isjunction(p) or not _inside(os.path.realpath(p), dest):
                raise ValueError("That archive holds a link to another folder, so nothing was installed.")
        for f in fn:
            full = os.path.realpath(os.path.join(dp, f))
            if not _inside(full, dest):
                raise ValueError("That archive put files outside its folder, so nothing was installed.")
            total += os.path.getsize(full); count += 1
            if total > MAX_UNPACKED or count > MAX_FILES:   # .rar/.7z sizes are only known once unpacked
                raise ValueError("That archive unpacks to far more than any mod would, so nothing was installed.")
            if f.lower().endswith(".package"):
                out.append(full)
    return sorted(out)
