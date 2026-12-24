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

Other places (Look in other places too; link-only results, as their downloads can't go through Add from Mod The
Sims): LeeFish's Sims 2 Bodyshop and CAS uploads (its gallery listings, which robots.txt allows; its downloads need
a membership), the Internet Archive's search API (single items only: whole-site archives are left out), and Around
the Sims 2's clothes listings for the Sim's sex and age. Each site's robots.txt is read first, each at its own pace
(ELSEWHERE), through other_get, which fetches from those sites only.
"""
import hashlib
import html
import http.client
import json
import logging
import os
import re
import shutil
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

import safefile

import ccsources
from winwords import why

log = logging.getLogger("tracker")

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


def _github_host(host):
    return host == "github.com" or host.endswith(".githubusercontent.com")


MODEL_HOPS = ccsources.HopCheck(_github_host, "The download came from an unexpected place, so it wasn't kept.")


def _open_model(url):
    req = urllib.request.Request(url, headers={"Accept": "application/octet-stream", "User-Agent": "Sims 2 Tracker"})
    return urllib.request.build_opener(MODEL_HOPS).open(req, timeout=30)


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


# ---- (block B) trying the closest few on before keeping one: their downloads in a holding folder (never the game's),
# each unpacked with ccsources' guards and looked inside by the deep check; drawn on the Sim from a trial index
# (face3d.overlay_index). Kept only through Add from Mod The Sims; the holding folder is emptied after.
TRY_MAX_ITEMS = 3
TRY_FILES = 4                 # downloads read from one page at most
TRY_BYTES = 150_000_000       # all of one try's downloads together


def site_of(url):
    """The site a request counts against for pacing: Mod The Sims' pages and downloads together."""
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return "modthesims.info" if host == "modthesims.info" or host.endswith(".modthesims.info") else host


def pick_files(files, who):
    """A page's downloads, the ones most likely to be this Sim's first: meshes and files named for their age and sex
    ("af..." for an adult woman; young adults wear adults' too), then files named for no age, then the rest."""
    ages = who[0] + ("a" if who[0] == "y" else "")
    def rank(f):
        name = f["name"].lower()
        m = re.match(r"([ptcyaeu])([fmu])(?=[a-z])", name)
        mine = bool(m) and m.group(1) in ages + "u" and m.group(2) in who[1] + "u"
        mesh = "mesh" in name
        return 0 if mine and mesh else 1 if mine else 2 if not m and mesh else 3 if not m else 4
    return sorted(files, key=rank)


# ---- other places (link-only results)
ELSEWHERE = {
    "lf": {"name": "LeeFish", "home": "https://www.leefish.nl", "gap": 5.0, "path": "/mybb/forumdisplay.php"},
    "ia": {"name": "the Internet Archive", "home": "https://archive.org", "gap": 2.0, "path": "/advancedsearch.php"},
    "ats": {"name": "Around the Sims 2", "home": "https://aroundthesims2.com", "gap": 3.0, "path": "/clothes/"},
}
KIND_PLACES = {"hair": ("lf", "ia"), "clothes": ("lf", "ia", "ats"), "glasses": ("lf", "ia")}
OTHER_HOSTS = ("www.leefish.nl", "leefish.nl", "archive.org", "aroundthesims2.com", "www.aroundthesims2.com")
LF_AREAS = ((22, "Bodyshop"), (22, "CAS"), (7, "Bodyshop"))   # (Members Uploads, Leefish's own; the rest are objects)
LF_PAGES = 6
IA_MAX = 100_000_000          # an Internet Archive item bigger than this is a whole site's archive, not one item
IA_WORDS = {"hair": "(hair OR hairstyle OR hairstyles)",
            "clothes": "(clothes OR clothing OR outfit OR outfits OR dress OR dresses OR bodyshop)",
            "glasses": "(glasses OR eyewear OR spectacles OR sunglasses)"}
ATS_AGES = {"c": "child", "t": "teen", "a": "adult", "e": "elder"}
ATS_PAGES = 6                 # pages read for one category at most
HAIR_WORDS = re.compile(r"hair|pigtail|ponytail|braid|\bbun\b|\bbob\b|updo|curls|dreads|mohawk|fringe|bangs", re.I)
NOT_CLOTHES = re.compile(r"hair|skin|eyes?\b|make-?up|lipstick|blush|eyeshadow|tattoo|genetic|brows?\b|beard", re.I)
ADULT_WORDS = re.compile(r"nud(e|ity)|naked|penis|genital|nipple|\bsex|xxx|nsfw|explicit|porn|erotic|fetish", re.I)
OTHER_SEX = {"f": re.compile(r"\b(male|males|men|man|mens|boys?|guys?)\b", re.I),
             "m": re.compile(r"\b(female|females|women|woman|womens|girls?|ladies|lady)\b", re.I)}


def other_trusted(url):
    u = urllib.parse.urlparse(url)
    host = (u.hostname or "").lower()
    return u.scheme == "https" and (host in OTHER_HOSTS or host.endswith(".archive.org"))


OTHER_HOPS = ccsources.HopCheck(lambda host: other_trusted("https://" + host + "/"),
                                "the site sent the tracker somewhere else, so nothing was read")
OTHER_TIME = 120   # seconds for one page or picture in all


def _open_other(req):
    return urllib.request.build_opener(OTHER_HOPS).open(req, timeout=30)


def other_get(url, limit):
    """A page or picture from the other places only (never from anywhere a reply points elsewhere: each redirect is
    checked before it's followed, readiness review)."""
    if not other_trusted(url):
        raise ValueError("The tracker only reads LeeFish, the Internet Archive and Around the Sims 2 here.")
    req = urllib.request.Request(url, headers={"User-Agent": ccsources.AGENT})
    try:
        with _open_other(req) as r:
            if not other_trusted(r.geturl()):
                raise ValueError("the site sent the tracker somewhere else, so nothing was read")
            data = ccsources.read_within(r, limit, OTHER_TIME)
    except http.client.HTTPException as e:
        raise OSError("the reply was cut short (%s)" % type(e).__name__) from e
    if len(data) > limit:
        raise ValueError("a reply was far bigger than a listing")
    return data


def default_fetch(url, limit=ccsources.MAX_DOWNLOAD):
    if ccsources.mts_host(urllib.parse.urlparse(url).hostname):
        return ccsources._get(url, limit)
    return other_get(url, limit)


def fits(kind, sex, title):
    """Whether an item from another place (named only by its title) is worth listing for this kind and sex."""
    if ADULT_WORDS.search(title) or OTHER_SEX[sex].search(title):
        return False
    if kind == "hair":
        return bool(HAIR_WORDS.search(title)) and not re.search(r"beard|body hair|colou?rs? only", title, re.I)
    if kind == "glasses":
        return bool(TITLE_WANT["glasses"].search(title))
    return not NOT_CLOTHES.search(title) and not HAIR_WORDS.search(title) and not TITLE_WANT["glasses"].search(title)


def parse_leefish(text):
    """([{"id", "title", "page", "img"}], last page) of a LeeFish gallery listing."""
    titles = {t: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x))).strip()
              for t, x in re.findall(r'<a href="showthread\.php\?tid=(\d{1,9})" class="[^"]*gallerytitle[^"]*"[^>]*>\s*<h2>(.{0,1000}?)</h2>', text, re.S)}
    out, seen = [], set()
    for t, img in re.findall(r'<a href="showthread\.php\?tid=(\d{1,9})"><img src="(xthreads_attach\.php/[^"]+)"', text):
        if t in seen or t not in titles:
            continue
        seen.add(t)
        out.append({"id": "lf" + t, "title": titles[t], "page": "https://www.leefish.nl/mybb/showthread.php?tid=" + t,
                    "img": "https://www.leefish.nl/mybb/" + html.unescape(img)})
    pages = [int(p) for p in re.findall(r"page=(\d{1,4})&amp;filtertf", text)]
    return out, max(pages or [1])


def parse_archive(data):
    """[{"id", "title", "page", "img"}] of an Internet Archive search's JSON, single items only."""
    out = []
    for x in (json.loads(data).get("response") or {}).get("docs") or []:
        ident, title, size = x.get("identifier", ""), x.get("title", ""), x.get("item_size") or 0
        if isinstance(title, list):
            title = title[0] if title else ""
        if not isinstance(ident, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", ident) or x.get("mediatype") == "collection":
            continue
        if not isinstance(size, (int, float)) or size > IA_MAX:
            continue
        out.append({"id": "ia-" + ident, "title": str(title)[:160], "page": "https://archive.org/details/" + ident,
                    "img": "https://archive.org/services/img/" + ident})
    return out


def archive_query(kind):
    q = '(subject:"sims 2" OR title:"sims 2" OR subject:"the sims 2" OR subject:"ts2" OR title:"ts2") AND %s' % IA_WORDS[kind]
    return "https://archive.org/advancedsearch.php?" + urllib.parse.urlencode(
        [("q", q), ("fl[]", "identifier"), ("fl[]", "title"), ("fl[]", "item_size"), ("fl[]", "mediatype"),
         ("rows", "100"), ("output", "json")])


def parse_ats(text, url):
    """([{"id", "title", "page", "img"}], [other pages' addresses]) of an Around the Sims 2 clothes page: each item's
    picture (150 pixels wide) and its English name, in order."""
    base = url.rsplit("/", 1)[0] + "/"
    pics = [m.group(1) for m in re.finditer(r'<img src="(img/[^"]+\.(?:jpe?g|JPE?G))"([^>]*)>', text) if 'width="150"' in m.group(2)]
    names = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x)).split("|")[0]).strip() for x in re.findall(r"<strong>(.{0,1000}?)</strong>", text, re.S)]
    out = []
    for k, p in enumerate(pics):
        img = base + p
        out.append({"id": "ats-" + hashlib.sha1(img.encode()).hexdigest()[:16], "title": names[k] if k < len(names) else "",
                    "page": url, "img": img})
    stem = re.match(r"(.*_)\d{3}\.html$", url.rsplit("/", 1)[1])
    more = sorted({base + x for x in re.findall(r'href="(%s\d{3}\.html)"' % re.escape(stem.group(1)), text)} - {url}) if stem else []
    return out, more


def ats_categories(text, sex_url):
    """The first page of each clothes category on an Around the Sims 2 age index."""
    base = sex_url.rsplit("/", 1)[0] + "/"
    return list(dict.fromkeys(base + x for x in re.findall(r'href="([a-z_]+/[a-z_]+_001\.html)"', text)))


class Busy(Exception):
    """A search or try can't start while the other is getting things (said to the player as it is)."""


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
        self.fetch = fetch or default_fetch
        self.clock = clock or time.time
        self.sleep = sleep or time.sleep
        self.lock = threading.Lock()
        self.job = None
        self.trial = None
        self._last = {}   # site -> time of the last request (or the one booked next)
        self._pace = threading.Lock()   # (a search and a try at once still keep each site's gap: audit 20 Dec)
        self._mine = threading.local()  # .job: the search or try this thread runs, whose Stop it heeds
        self._try_thread = None
        self.holding = os.path.join(self.home, "trial")
        shutil.rmtree(self.holding, ignore_errors=True)   # (a try left from before the tracker last closed)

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

    def items(self, kind, sex, age="a"):
        """The kept items for a kind (in listing order, newest first), each with its picture's name: Mod The Sims'
        first, then the other places' (with "site", link-only)."""
        if (kind, sex) not in LISTINGS or age not in ATS_AGES:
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
        for place in KIND_PLACES[kind]:
            for key in self._place_keys(d, place, kind, sex, age):
                for n in d["pages"][key].get("items", []):
                    it = d["items"].get(n)
                    if it and it.get("pic") and n not in seen and (place == "ats" or fits(kind, sex, it.get("title", ""))):
                        seen.add(n)
                        out.append({"n": n, "title": it.get("title", ""), "page": it.get("page", ""), "pic": it["pic"],
                                    "site": ELSEWHERE[place]["name"]})
        return out

    @staticmethod
    def _place_keys(d, place, kind, sex, age):
        """The kept listing pages of another place for this kind, sex and age, in order."""
        if place == "lf":
            return [k for k in ("lf/%d/%s/%d" % (f, c, p) for f, c in LF_AREAS for p in range(1, LF_PAGES + 1)) if k in d["pages"]]
        if place == "ia":
            return [k for k in ("ia/%s" % kind,) if k in d["pages"]]
        pre = "ats/%s/%s/" % (sex, ATS_AGES[age])
        return sorted(k for k in d["pages"] if k.startswith(pre))

    @staticmethod
    def _wanted(kind, title):
        want = TITLE_WANT.get(kind)
        return not want or bool(want.search(title or ""))

    def picture(self, name):
        """A kept cover picture's bytes and type, or None."""
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,99}\.(png|jpg)", name) or ".." in name:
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
        host = site_of(url)
        with self._pace:   # (the next free time is booked at once, so two threads never take the same one)
            at = max(self.clock(), self._last.get(host, -1e9) + gap)
            self._last[host] = at
        wait = at - self.clock()
        if wait > 0:
            self._wait(wait)
        return self.fetch(url, limit)

    def _wait(self, secs):
        end = self.clock() + secs
        mine = getattr(self._mine, "job", None)
        while True:
            if mine and mine.get("stop"):   # (only this thread's own: a stopped search mustn't stop a later try)
                raise InterruptedError
            left = end - self.clock()
            if left <= 0:
                return
            self.sleep(min(left, 0.5))

    def start(self, kind, sex, pages=None, places=False, age="a"):
        """Starts a search in the background (the player's click). Returns the job as the page sees it. places: the
        other places instead of Mod The Sims (age: the Sim's, for Around the Sims 2's lists)."""
        if (kind, sex) not in LISTINGS or age not in ATS_AGES:
            raise ValueError("bad kind")
        pages = max(1, min(MAX_PAGES, int(pages or KIND_PAGES.get(kind, PAGES))))
        with self.lock:
            if self.job and self.job["state"] == "running":
                return self.view()
            if self.trial and self.trial["state"] == "running":
                raise Busy("Couldn't search yet: the try-on is still getting its items. Search again once it has them.")
            self.job = {"state": "running", "kind": kind, "sex": sex, "text": "Starting", "progress": 0.0, "error": "", "stop": False,
                        "places": bool(places), "notes": []}
        if places:
            threading.Thread(target=self._run_places, args=(kind, sex, age), name="online-elsewhere", daemon=True).start()
        else:
            threading.Thread(target=self._run, args=(kind, sex, pages), name="online-find", daemon=True).start()
        return self.view()

    def run_places(self, kind, sex, age="a"):
        """The other places' search itself (the tests)."""
        self.job = {"state": "running", "kind": kind, "sex": sex, "text": "", "progress": 0.0, "error": "", "stop": False,
                    "places": True, "notes": []}
        self._run_places(kind, sex, age)
        return self.view()

    def _run_places(self, kind, sex, age):
        """Each other place for this kind in turn: its robots.txt, then its listings at its own pace; one that can't be
        reached or read is noted and the rest go on."""
        j, d = self.job, self._load()
        self._mine.job = j
        places = KIND_PLACES[kind]
        gaps = {}   # place -> its gap as its robots.txt asks, read this time (pictures only from these: audit 20 Dec)
        try:
            for k, place in enumerate(places):
                site = ELSEWHERE[place]
                j["text"], j["progress"] = "Reading %s" % site["name"], 0.5 * k / len(places)
                try:
                    self._read_place(d, place, kind, sex, age, gaps)
                except Refused as e:
                    j["notes"].append(str(e))
                except OSError:
                    j["notes"].append("%s couldn't be reached." % (site["name"][0].upper() + site["name"][1:]))
                except ValueError as e:
                    j["notes"].append("Couldn't read %s: %s." % (site["name"], e))
                self._save(d)
            want = []
            for place in (p for p in places if p in gaps):
                for key in self._place_keys(d, place, kind, sex, age):
                    want += [n for n in d["pages"][key].get("items", []) if not d["items"].get(n, {}).get("pic")
                             and (place == "ats" or fits(kind, sex, d["items"].get(n, {}).get("title", "")))]
            self._pictures(d, list(dict.fromkeys(want)), gaps)
            self._prune(d)
            self._save(d)
            j.update(state="done", text="", progress=1.0)
        except InterruptedError:
            self._save(d)
            j.update(state="stopped", text="")
        except Exception as e:   # (anything else ends the search, so the next can start: audit 20 Dec)
            log.exception("Studio: the search elsewhere stopped")
            j.update(state="error", error="Couldn't finish the search: %s. Try again." % (why(e) if isinstance(e, OSError) else "something went wrong; the details are in the tracker's log"))

    def _pictures(self, d, names, gaps=None):
        """The cover pictures of these kept items (each site at its own pace, or slower if its robots.txt asks: gaps,
        place -> seconds); one that can't be had is left out."""
        os.makedirs(self.pics, exist_ok=True)
        j = self.job
        for k, n in enumerate(names):
            it = d["items"][n]
            j["text"], j["progress"] = "Getting the pictures (%d of %d)" % (k + 1, len(names)), 0.5 + 0.5 * k / max(1, len(names))
            gap = next(((gaps or {}).get(p, s["gap"]) for p, s in ELSEWHERE.items() if n.startswith(p)), PICTURE_GAP)
            try:
                data = self._get(it["img"], gap, PICTURE_MAX)
            except (OSError, ValueError):
                continue
            ext = picture_kind(data)
            if not ext:
                continue
            name = "%s.%s" % (re.sub(r"[^a-z0-9_.-]", "_", n.lower())[:90], ext)
            safefile.write_bytes(os.path.join(self.pics, name), data)
            it["pic"], it["at"] = name, self.clock()
            if k % 10 == 9:
                self._save(d)

    def _read_place(self, d, place, kind, sex, age, gaps=None):
        site = ELSEWHERE[place]
        try:
            text = self._get(site["home"] + "/robots.txt", site["gap"], 200_000).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code not in (404, 410):
                raise
            text = ""   # (none: no rules)
        if "<html" in text[:500].lower():
            text = ""   # (a "not found" page: no rules)
        ok, delay = robots_allow(text, site["path"])
        if not ok:
            raise Refused("%s's rules don't allow the tracker to read its listings, so it wasn't read." % (site["name"][0].upper() + site["name"][1:]))
        gap = max(site["gap"], (delay or 0) + 1)
        if gaps is not None:
            gaps[place] = gap
        now = self.clock()
        fresh = lambda key: key in d["pages"] and now - d["pages"][key].get("at", 0) < STALE
        def keep(key, found, last=None):
            d["pages"][key] = {"at": self.clock(), "items": [x["id"] for x in found], **({"last": last} if last else {})}
            for x in found:
                it = d["items"].setdefault(x["id"], {})
                it.update(title=x["title"] or it.get("title", ""), page=x["page"], img=x["img"])
        if place == "lf":
            for fid, cat in LF_AREAS:
                for p in range(1, LF_PAGES + 1):
                    key = "lf/%d/%s/%d" % (fid, cat, p)
                    if fresh(key):
                        last = d["pages"][key].get("last", 1)
                    else:
                        url = "https://www.leefish.nl/mybb/forumdisplay.php?fid=%d&page=%d&filtertf_prefix=Sims2&filtertf_pfcat=%s" % (fid, p, cat)
                        found, last = parse_leefish(self._get(url, gap, 5_000_000).decode("utf-8", "replace"))
                        keep(key, found, last)
                    if p >= last:
                        break
        elif place == "ia":
            key = "ia/%s" % kind
            if not fresh(key):
                keep(key, parse_archive(self._get(archive_query(kind), gap, 5_000_000)))
        else:
            index = "https://aroundthesims2.com/clothes/%s/index_%s.html" % ({"f": "female", "m": "male"}[sex], ATS_AGES[age])
            pre = "ats/%s/%s/" % (sex, ATS_AGES[age])
            if all(fresh(k) for k in d["pages"] if k.startswith(pre)) and any(k.startswith(pre) for k in d["pages"]):
                return
            cats = ats_categories(self._get(index, gap, 5_000_000).decode("utf-8", "replace"), index)
            for first in cats:
                todo, done = [first], set()
                while todo and len(done) < ATS_PAGES:
                    url = todo.pop(0)
                    if url in done or not other_trusted(url):
                        continue
                    done.add(url)
                    found, more = parse_ats(self._get(url, gap, 5_000_000).decode("utf-8", "replace"), url)
                    keep(pre + url.split("/clothes/", 1)[1], found)
                    todo += [u for u in more if u not in done and u not in todo]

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
        j = self._mine.job = self.job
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
        except Exception:   # (anything else ends the search, so the next can start: audit 20 Dec)
            log.exception("Studio: the Mod The Sims search stopped")
            j.update(state="error", error="Couldn't finish the search: something went wrong; the details are in the tracker's log. Try again.")

    # ---- trying items on
    def try_start(self, kind, numbers, who="af"):
        """Starts getting the chosen items (Mod The Sims download numbers, closest first) into the holding folder.
        who: the Sim's age and sex as the game's file names start ("af" adult female, "ym" young adult male...)."""
        if kind not in ("hair", "clothes") or not isinstance(numbers, list) or not 1 <= len(numbers) <= TRY_MAX_ITEMS \
                or not all(isinstance(n, int) and 0 < n < 10 ** 9 for n in numbers) or not re.fullmatch(r"[ptcyae][fm]", who):
            raise ValueError("bad request")
        with self.lock:
            if (self.trial and self.trial["state"] == "running") or (self.job and self.job["state"] == "running"):
                return self.try_view()
            if self._try_thread and self._try_thread.is_alive():   # (a try ended with Clear, still finishing a download:
                # it empties the holding folder as it stops, so a new one waits for it)
                raise Busy("Couldn't try them on yet: the last try-on is still stopping. Try again in a moment.")
            self.trial = {"state": "running", "kind": kind, "text": "Starting", "progress": 0.0, "error": "", "items": [],
                          "stop": False, "id": "%x" % int(self.clock() * 1000)}
            self._try_thread = threading.Thread(target=self._try_run, args=(list(dict.fromkeys(numbers)), who), name="online-try", daemon=True)
            self._try_thread.start()
        return self.try_view()

    def try_view(self):
        t = self.trial
        return {k: v for k, v in t.items() if k != "stop"} if t else {"state": "idle"}

    def try_clear(self):
        """Ends a try: what's in the holding folder is deleted."""
        with self.lock:
            if self.trial and self.trial["state"] == "running":
                self.trial["stop"] = True
            self.trial = None
        shutil.rmtree(self.holding, ignore_errors=True)
        return {"state": "idle"}

    def try_run(self, kind, numbers, who="af"):
        """The try itself, here (the tests)."""
        self.trial = {"state": "running", "kind": kind, "text": "", "progress": 0.0, "error": "", "items": [], "stop": False, "id": "t"}
        self._try_run(numbers, who)
        return self.try_view()

    def _try_run(self, numbers, who="af"):
        t = self._mine.job = self.trial
        import ccscan
        deep = ccscan.deep_available()
        try:
            shutil.rmtree(self.holding, ignore_errors=True)
            os.makedirs(self.holding, exist_ok=True)
            used = 0
            for k, n in enumerate(numbers):
                t["text"] = "Getting %d of %d from Mod The Sims (it asks for 30 seconds between requests)" % (k + 1, len(numbers))
                t["progress"] = k / len(numbers)
                page = ccsources.read_page(n, fetch=lambda url, limit=5_000_000: self._get(url, PAGE_GAP, limit))
                item = {"n": n, "title": page["title"], "page": page["url"], "packages": [], "skipped": [], "damaged": []}
                home = os.path.join(self.holding, str(n))
                for f in pick_files(page["files"], who)[:TRY_FILES]:
                    data = self._get(f["url"], PAGE_GAP, ccsources.MAX_DOWNLOAD)
                    used += len(data)
                    if used > TRY_BYTES:
                        item["skipped"].append("%s: too big to try" % f["name"])
                        break
                    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", f["name"])[:120].strip(" .") or "download"
                    if safefile.reserved_name(name):   # (audit of 8.47: "nul" couldn't be written, and ended the whole try)
                        name = "_" + name
                    dest = os.path.join(home, "dl", str(f["file"]), name)
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    safefile.write_bytes(dest, data)
                    try:
                        pkgs = ccsources.unpack(dest, os.path.join(home, "x", str(f["file"])))
                    except (ValueError, OSError, zipfile.BadZipFile) as e:
                        item["skipped"].append("%s: %s" % (f["name"], why(e)))
                        continue
                    for p in sorted(pkgs):
                        found = []
                        if deep:
                            from studio import cc_deep
                            found = cc_deep.problems(p, limit=1)
                        if found:
                            item["damaged"].append("%s: %s" % (os.path.basename(p), found[0]))
                        else:
                            item["packages"].append(p)
                t["items"].append(item)
            t.update(state="ready", text="", progress=1.0)
        except InterruptedError:
            shutil.rmtree(self.holding, ignore_errors=True)
            t.update(state="stopped", text="")
        except OSError:
            t.update(state="error", error="Mod The Sims couldn't be reached. Check the internet connection and try again.")
        except ValueError as e:
            t.update(state="error", error="Couldn't get it to try: %s" % e)
        except Exception:   # (anything else ends the try, so the next can start: audit 20 Dec)
            log.exception("Studio: the try-on stopped")
            t.update(state="error", error="Couldn't get it to try: something went wrong; the details are in the tracker's log. Try again.")

    def _prune(self, d):
        have = sorted(((it.get("at", 0), n) for n, it in d["items"].items() if it.get("pic")), reverse=True)
        for _, n in have[PICTURE_LIMIT:]:
            it = d["items"][n]
            try:
                os.remove(os.path.join(self.pics, it["pic"]))
            except OSError:
                pass
            it.pop("pic", None)
