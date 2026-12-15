"""Find closer custom content online (end-of-work plan, Phase 4b group 2c): the newest custom content on Mod The Sims'
Sims 2 listings for one kind of item (hair, everyday clothes, glasses and other accessories), kept on this PC, so
Studio's photo window can rank the cover pictures by how alike they look to the item in a photo (in the page, with
SigLIP 2's picture half) and offer the closest for the player to choose from. Nothing is chosen for them: an item
goes into the game only through the usual Add from Mod The Sims route (its checks, the one gate, the record and Undo).

How Mod The Sims is read (its robots.txt, checked 15 Dec 2026, and read again at the start of every search):
- only the Sims 2 listing pages (/downloads/ts2/<forum>/page/<n>/), never its search page (which robots.txt blocks);
- one request to modthesims.info every 31 seconds at most (its Crawl-delay is 30);
- the cover pictures from its picture host (thumbs2.modthesims2.com), whose robots.txt sets no delay: one every
  2 seconds at most;
- only on the player's click, only Mod The Sims' own domains (ccsources._get refuses any other), saying who it is
  ("Sims 2 Tracker"), never who the player is;
- what's read is kept in <data>/studio/online: a listing page is read again after a week; cover pictures are kept
  (at most PICTURE_LIMIT, the oldest dropped first).
"""
import hashlib
import html
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

import safefile

import ccsources

# (kind, sex) -> Mod The Sims forum numbers to read, in order. "u" is either sex.
LISTINGS = {("hair", "f"): [374], ("hair", "m"): [373],
            ("clothes", "f"): [359], ("clothes", "m"): [353],
            ("glasses", "f"): [379], ("glasses", "m"): [379]}
KINDS = ("hair", "clothes", "glasses")
SITE = "https://modthesims.info"
PAGE_GAP = 31.0          # seconds between requests to modthesims.info (robots.txt Crawl-delay 30)
PICTURE_GAP = 2.0        # seconds between cover pictures (their host sets no delay; kept polite)
STALE = 7 * 24 * 3600    # a listing page older than this is read again
PAGES = 3                # listing pages read for one search (about 60 items); More reads further
# (measured 15 Dec 2026) the glasses and accessories listing is mostly nails, jewellery and masks: 1 of its newest 36
# items was glasses. So for glasses more pages are read and only items whose titles say glasses are kept.
KIND_PAGES = {"glasses": 10}
TITLE_WANT = {"glasses": re.compile(r"glass|spectacle|shades|specs|eyewear|goggle|monocle", re.I)}
MAX_PAGES = 10
PICTURE_LIMIT = 3000
PICTURE_MAX = 3_000_000
CARD = re.compile(r"<a href='(/d/(\d{1,9})/[^']*)'>\s*<img class='featuredimage'[^>]*src='([^']+?largethumb[^']+)'", re.S)
TITLE = re.compile(r"<a href='/d/(\d{1,9})/[^']*'[^>]*>([^<]{2,160})</a>")


# ---- the picture-matching model: fetched from the tracker's own GitHub release the first time Find online is used
# (owner, 15 Dec 2026), kept only if it matches. Only github.com's release downloads, followed only to GitHub's own
# file host, as the tracker's updater does.
MODEL_REPO = "Albinoboy64/sims2-tracker"


def model_trusted(url):
    u = urllib.parse.urlparse(url or "")
    return u.scheme == "https" and u.hostname == "github.com" and u.path.startswith(f"/{MODEL_REPO}/releases/download/")


def _open_model(url):
    req = urllib.request.Request(url, headers={"Accept": "application/octet-stream", "User-Agent": "Sims 2 Tracker"})
    return urllib.request.urlopen(req, timeout=30)


def fetch_model(model, dest, progress=None, opener=None, stop=None):
    """Downloads model {"url", "size", "sha256", "name"} to dest (a .part file first, renamed only once its size and
    SHA-256 match). Raises ValueError (with the reason in plain words) or OSError."""
    if not model_trusted(model.get("url")) or not re.fullmatch(r"[0-9a-f]{64}", str(model.get("sha256") or "")):
        raise ValueError("The tracker doesn't know where to get the picture-matching model yet.")
    part = dest + ".part"
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    h, got = hashlib.sha256(), 0
    try:
        with (opener or _open_model)(model["url"]) as r:
            final = (urllib.parse.urlparse(r.geturl()).hostname or "").lower()
            if not (final == "github.com" or final.endswith(".githubusercontent.com")):
                raise ValueError("The download came from an unexpected place, so it wasn't kept.")
            with open(part, "wb") as out:
                while True:
                    if stop and stop():
                        raise InterruptedError
                    piece = r.read(256 * 1024)
                    if not piece:
                        break
                    got += len(piece)
                    if got > model["size"]:
                        raise ValueError("The download was bigger than it should be, so it wasn't kept.")
                    h.update(piece)
                    out.write(piece)
                    if progress:
                        progress(got / model["size"])
        if got != model["size"] or h.hexdigest() != model["sha256"]:
            raise ValueError("The download was damaged or changed on the way, so it wasn't kept. Try again later.")
        os.replace(part, dest)
    finally:
        if os.path.exists(part):
            try:
                os.remove(part)
            except OSError:
                pass


class Refused(Exception):
    """Mod The Sims' robots.txt no longer allows what a search reads: nothing more is fetched."""


def robots_allow(text, path="/downloads/ts2/"):
    """(allowed, crawl delay) for the tracker under robots.txt's "User-agent: *" group (and any group naming it)."""
    allowed, delay, groups, cur, rules = True, None, [], [], False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        k, v = (x.strip() for x in line.split(":", 1))
        k = k.lower()
        if k == "user-agent":
            if rules:
                cur, rules = [], False
            cur.append(v.lower())
            if cur not in groups:
                groups.append(cur)
            continue
        rules = True
        if not any(a == "*" or "sims 2 tracker" in a for a in cur):
            continue
        if k == "disallow" and v and path.startswith(v):
            allowed = False
        elif k == "crawl-delay":
            try:
                delay = float(v)
            except ValueError:
                pass
    return allowed, delay


def parse_listing(text):
    """[{"number", "page", "img", "title"}] of a Mod The Sims listing page, in its order."""
    titles = {}
    for n, t in TITLE.findall(text):
        titles.setdefault(n, html.unescape(t).strip())
    out, seen = [], set()
    for page, n, img in CARD.findall(text):
        if n in seen:
            continue
        seen.add(n)
        img = html.unescape(img)
        if img.startswith("//"):
            img = "https:" + img
        out.append({"number": int(n), "page": SITE + html.unescape(page), "img": img, "title": titles.get(n, "")})
    return out


def picture_kind(data):
    """'png' or 'jpg' for a picture's bytes, else None (anything else is never kept or served)."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    return None


class Finder:
    """What's been read from Mod The Sims' listings, and the one search running at a time."""

    def __init__(self, root, fetch=None, clock=None, sleep=None):
        self.home = os.path.join(root, "online")
        self.pics = os.path.join(self.home, "pictures")
        self.path = os.path.join(self.home, "index.json")
        self.fetch = fetch or ccsources._get
        self.clock = clock or time.time
        self.sleep = sleep or time.sleep
        self.lock = threading.Lock()
        self.job = None
        self._last = {}   # host -> time of the last request

    # ---- the kept index ----
    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("pages"), dict) and isinstance(d.get("items"), dict):
                return d
        except (OSError, ValueError):
            pass
        return {"pages": {}, "items": {}}

    def _save(self, d):
        os.makedirs(self.home, exist_ok=True)
        safefile.write_json(self.path, d)

    def items(self, kind, sex):
        """The kept items for a kind (in listing order, newest first), each with its picture's name."""
        if (kind, sex) not in LISTINGS:
            raise ValueError("bad kind")
        d = self._load()
        out, seen = [], set()
        for forum in LISTINGS[(kind, sex)]:
            for p in range(1, MAX_PAGES + 1):
                pg = d["pages"].get("%d/%d" % (forum, p))
                if not pg:
                    break
                for n in pg.get("items", []):
                    it = d["items"].get(str(n))
                    if it and it.get("pic") and n not in seen and self._wanted(kind, it.get("title", "")):
                        seen.add(n)
                        out.append({"n": n, "title": it.get("title", ""), "page": it.get("page", ""), "pic": it["pic"]})
        return out

    @staticmethod
    def _wanted(kind, title):
        want = TITLE_WANT.get(kind)
        return not want or bool(want.search(title or ""))

    def picture(self, name):
        """A kept cover picture's bytes and type, or None."""
        if not isinstance(name, str) or not re.fullmatch(r"\d{1,9}\.(png|jpg)", name):
            return None
        try:
            with open(os.path.join(self.pics, name), "rb") as f:
                data = f.read(PICTURE_MAX + 1)
        except OSError:
            return None
        k = picture_kind(data)
        return (data, "image/png" if k == "png" else "image/jpeg") if k and len(data) <= PICTURE_MAX else None

    # ---- reading Mod The Sims, politely ----
    def _get(self, url, gap, limit=ccsources.MAX_DOWNLOAD):
        host = re.match(r"https://([^/]+)", url).group(1).lower()
        wait = gap - (self.clock() - self._last.get(host, -1e9))
        if wait > 0:
            self._wait(wait)
        self._last[host] = self.clock()
        return self.fetch(url, limit)

    def _wait(self, secs):
        end = self.clock() + secs
        while True:
            if self.job and self.job.get("stop"):
                raise InterruptedError
            left = end - self.clock()
            if left <= 0:
                return
            self.sleep(min(left, 0.5))

    def start(self, kind, sex, pages=None):
        """Starts a search in the background (the player's click). Returns the job as the page sees it."""
        if (kind, sex) not in LISTINGS:
            raise ValueError("bad kind")
        pages = max(1, min(MAX_PAGES, int(pages or KIND_PAGES.get(kind, PAGES))))
        with self.lock:
            if self.job and self.job["state"] == "running":
                return self.view()
            self.job = {"state": "running", "kind": kind, "sex": sex, "text": "Starting", "progress": 0.0, "error": "", "stop": False}
        threading.Thread(target=self._run, args=(kind, sex, pages), name="online-find", daemon=True).start()
        return self.view()

    def stop(self):
        with self.lock:
            if self.job and self.job["state"] == "running":
                self.job["stop"] = True
        return self.view()

    def view(self):
        j = self.job
        return {k: v for k, v in j.items() if k != "stop"} if j else {"state": "idle"}

    def run(self, kind, sex, pages=None):
        """The search itself (also called directly by the tests)."""
        with self.lock:
            if not self.job or self.job.get("state") != "running":
                self.job = {"state": "running", "kind": kind, "sex": sex, "text": "Starting", "progress": 0.0, "error": "", "stop": False}
        self._run(kind, sex, pages or KIND_PAGES.get(kind, PAGES))
        return self.view()

    def _run(self, kind, sex, pages):
        j = self.job
        try:
            j["text"] = "Reading Mod The Sims' rules for automated readers"
            text = self._get(SITE + "/robots.txt", PAGE_GAP, 200_000).decode("utf-8", "replace")
            ok, delay = robots_allow(text)
            if not ok:
                raise Refused("Mod The Sims' rules no longer allow the tracker to read its listings, so nothing was read.")
            gap = max(PAGE_GAP, (delay or 0) + 1)
            d = self._load()
            todo = [(f, p) for f in LISTINGS[(kind, sex)] for p in range(1, pages + 1)]
            now = self.clock()
            for k, (forum, p) in enumerate(todo):
                key = "%d/%d" % (forum, p)
                pg = d["pages"].get(key)
                if pg and now - pg.get("at", 0) < STALE:
                    continue
                j["text"] = "Reading Mod The Sims' listing (page %d of %d; it asks for 30 seconds between pages)" % (k + 1, len(todo))
                j["progress"] = 0.5 * k / len(todo)
                page = self._get("%s/downloads/ts2/%d/page/%d/" % (SITE, forum, p), gap, 5_000_000).decode("utf-8", "replace")
                found = parse_listing(page)
                d["pages"][key] = {"at": self.clock(), "items": [x["number"] for x in found]}
                for x in found:
                    it = d["items"].setdefault(str(x["number"]), {})
                    it.update(title=x["title"] or it.get("title", ""), page=x["page"], img=x["img"], kind=kind)
                self._save(d)
            want = [n for f in LISTINGS[(kind, sex)] for p in range(1, pages + 1)
                    for n in d["pages"].get("%d/%d" % (f, p), {}).get("items", [])]
            missing = [n for n in dict.fromkeys(want) if not d["items"].get(str(n), {}).get("pic")
                       and self._wanted(kind, d["items"].get(str(n), {}).get("title", ""))]   # (only the pictures shown)
            os.makedirs(self.pics, exist_ok=True)
            for k, n in enumerate(missing):
                it = d["items"][str(n)]
                j["text"] = "Getting the cover pictures (%d of %d)" % (k + 1, len(missing))
                j["progress"] = 0.5 + 0.5 * k / len(missing)
                try:
                    data = self._get(it["img"], PICTURE_GAP, PICTURE_MAX)
                except (OSError, ValueError):
                    continue   # (one picture that can't be had is left out)
                ext = picture_kind(data)
                if not ext:
                    continue
                name = "%d.%s" % (n, ext)
                safefile.write_bytes(os.path.join(self.pics, name), data)
                it["pic"], it["at"] = name, self.clock()
                if k % 10 == 9:
                    self._save(d)
            self._prune(d)
            self._save(d)
            j.update(state="done", text="", progress=1.0)
        except InterruptedError:
            j.update(state="stopped", text="")
        except Refused as e:
            j.update(state="error", error=str(e))
        except OSError:
            j.update(state="error", error="Mod The Sims couldn't be reached. Check the internet connection and try again.")
        except ValueError as e:   # (ccsources' own words: an address it won't fetch, or a reply too big)
            j.update(state="error", error="Couldn't read Mod The Sims: %s" % e)

    def _prune(self, d):
        have = sorted(((it.get("at", 0), n) for n, it in d["items"].items() if it.get("pic")), reverse=True)
        for _, n in have[PICTURE_LIMIT:]:
            it = d["items"][n]
            try:
                os.remove(os.path.join(self.pics, it["pic"]))
            except OSError:
                pass
            it.pop("pic", None)
