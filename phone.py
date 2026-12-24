"""Phone view: a small, read-only copy of the tracker for a phone or tablet on the same home network.

(Phase 5) Beside the save it shows a few things the PC already knows and shows (server.phone_extras): the last
backup and Today's crash card at the top of Households, and while the game is played, an "On the lot now" tab
from the Live link's latest reading on the PC. Nothing is read from the game for the phone.

Off unless switched on in Settings. It's a second web server, separate from the tracker's own (which only
ever answers this PC), and it can only show things: it has no way to change notes, saves, backups or settings,
and none of the PC page's commands. Every address has a secret key in it (made on this PC, replaceable at any
time), it only answers devices on a private home network (never the internet), and only when they ask for it
by the PC's own network address (so a website can't reach it through a borrowed name).

(8.44) It listens only on the one network the player chose as home, known by Windows' own ID for it (homenet.py), so
it goes quiet by itself in a café or a hotel and comes back at home. A network Windows calls private is taken as home
when the phone view is turned on there; on one it calls public, which many homes' are, the player is asked first."""
import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

import homenet
import pagefiles

log = logging.getLogger("tracker")
HERE = os.path.dirname(os.path.abspath(__file__))
FIRST_PORT = 8780            # the same address each time if it's free, so a bookmark keeps working (tests pass first_port
                             # of 8801 or more, clear of the 8722-8799 range the owner's own tracker uses: audit PH2)
KEY_LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"   # no 0/o, 1/l/i: easy to type on a phone
KEY_RE = re.compile(r"[a-z2-9]{12}")
MAX_BAD = 20                 # wrong keys from one device before it's refused for an hour
FIELDS = ("guid", "first", "last", "gender", "age", "age_days_left", "aspiration", "ltw", "career", "job", "level", "asp_points",
          "life", "species", "partner", "dead", "gone", "household", "zodiac", "grade", "major", "playable")


def new_key():
    return "".join(secrets.choice(KEY_LETTERS) for _ in range(12))


HOME_NETS = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "127.0.0.0/8",
                                              "fc00::/7", "fe80::/10", "::1/128")]


def home_network(addr):
    """True for addresses only reachable inside a home network (192.168.x.x, 10.x.x.x and the like)."""
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    if getattr(ip, "ipv4_mapped", None):
        ip = ip.ipv4_mapped
    return any(ip in n for n in HOME_NETS)


def pc_addresses():
    """This PC's home-network addresses, best first (the one its internet traffic leaves from)."""
    found = []
    try:   # which address Windows would use to reach the internet; nothing is sent
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            found.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    out = []
    for a in found:
        if home_network(a) and not a.startswith("127.") and a not in out:
            out.append(a)
    return out


_PAST = {"key": None, "words": {}}


def past_words():
    """The PC page's own words for each memory (index.html's PAST table), read from the page itself so the phone
    and the PC can't say different things. {o} is the other Sim, as on the PC."""
    try:
        key = pagefiles.stamp(HERE)   # (8.31: index.html and its parts in page/)
    except OSError:
        return {}
    if _PAST["key"] != key:
        text = pagefiles.page_text(HERE)
        i = text.find("const PAST = {")
        j = text.find("};", i)
        block = text[i:j] if i >= 0 and j > i else ""
        # (Part 8) each entry is "memory": "words"; older pages had "memory": ["emoji", "words"], also read
        _PAST.update(key=key, words={m.group(1): m.group(2) for m in re.finditer(r'"((?:[^"\\]|\\.)+)": (?:\["[^"]*", )?"((?:[^"\\]|\\.)*)"', block)})
    return _PAST["words"]


def _money(v):
    try:
        return "§{:,}".format(int(float(v)))
    except (TypeError, ValueError):
        return str(v)


def minutes(text):
    """(8.35) "802 min" as "13 h 22 min", as the PC's page says it; anything else as it is."""
    m = re.fullmatch(r"(\d+) min", text or "")
    if not m or int(m.group(1)) < 60:
        return text
    h, mins = divmod(int(m.group(1)), 60)
    return f"{h} h {mins} min"


def change_text(c, label, names, subject_name=""):
    """One change in plain words: the same wording as the PC's describe() in index.html, without its pictures,
    links and emoji. Keep the two in step (tests/test_phone.py checks a sample of each)."""
    f, old, new = c["field"], c.get("old") or "", c.get("new") or ""
    v = lambda x: x if x != "" else "—"
    if f in ("past", "memory"):
        ea = old.startswith("*")
        key = old[1:] if ea else old
        others = " and ".join(n for n in (names.get(g) for g in new.split(",") if g and g != c.get("subject")) if n)
        text = past_words().get(key)
        if not text:
            m = re.match(r"^EP\d+ - (?:Hobby Enthusiasm - Maximum - (.+)|Secret Lot - Membership - (.+))$", key)
            if m:
                text = f"Became a {m.group(1)} fanatic" if m.group(1) else f"Joined the {m.group(2)} hobby club"
            else:
                text = re.sub(r"^(EP\d+|Love|Family|Knowledge|Wealth|Reputation|Grow Up|Weather) - ", "", key).replace(" - ", " · ") + "{ with o}"
        text = re.sub(r"\{O\} ?", others + " " if others else "", text, count=1)
        text = re.sub(r"\{([^}]*)\bo\}", lambda m: m.group(1) + others if others else "", text).strip()
        text = text[:1].upper() + text[1:]
        return text + (" (the game's own story)" if ea else "")
    if f == "picture":
        return f"New photo: {new}" if new else "A new photo in the Album"
    if f == "new":
        return "New baby" if c.get("baby") else "Appeared in your save"
    if f == "gone":
        return "Left the save (moved away, deleted or merged)" if new else "Came back to the save"
    if f == "dead":
        return "Died" if new == "Yes" else "Came back to life"
    if f == "event":
        if old == "shrink":
            return f"Sim Shrink visit{' at ' + new if new else ''} (seen in the game)"
        if old == "aspiration":
            return f"Aspiration changed: {new} (perhaps with Re-Nu-You)"
        if old == "aspiration_free":
            return f"Aspiration changed: {new} (University's free sophomore change)"
        if old == "reload":   # as the PC says it (8.35: 802 min as 13 h 22 min)
            return f"Left the lot without saving{' after ' + minutes(new) if new else ''} (seen in the game)"
        return f"{old}{': ' + new if new else ''}"
    simple = {
        "sophomore": lambda: "Sophomore year: University's free aspiration change",
        "goal": lambda: f"Reached their goal: {new}",
        "custom_ltw": lambda: (f"Custom goal changed: {new}" + (f" (was {old})" if old != new else "") if old else f"Custom goal set: {new}") if new else f"Custom goal removed (was {old})",
        "best": lambda: f"Became best friends with {new}" if new else f"No longer best friends with {old}",
        "crush": lambda: f"Has a crush on {new}" if new else f"Got over their crush on {old}",
        "love": lambda: f"Fell in love with {new}" if new else f"No longer in love with {old}",
        "enemy": lambda: f"Became enemies with {new}" if new else f"Made peace with {old}",
        "heir": lambda: "Marked as heir" if new else "No longer marked as heir",
        "rotation_order": lambda: "Rotation back to the automatic order" if new == "automatic order" else "Rotation order changed",
        "age": lambda: f"Grew up: {v(old)} → {v(new)}",
        "partner": lambda: f"Partner: {v(new)}" if new else f"No longer with {v(old)}",
        "expecting": lambda: f"Expecting {new}" if new else f"No longer expecting ({'the baby was born' if old == 'a baby' else 'born'}, or the pregnancy ended)",
    }
    if f == "home":   # (8.44) a household's move; "" is the Family Bin
        return (f"Moved into the Family Bin from {old}" if not new else f"Moved house: {old} → {new}" if old
                else f"Moved into {new} from the Family Bin")
    if f in simple:
        return simple[f]()
    if f == "level":
        try:
            up = new and old and float(new) > float(old)
        except ValueError:
            up = False
        return f"Promoted to level {v(new)}" if up else f"Career level {v(old)} → {v(new)}"
    if f == "funds":
        try:
            d = float(new) - float(old)
            return f"Family Funds {_money(old)} → {_money(new)} ({'+' if d >= 0 else '−'}{_money(abs(d))})"
        except ValueError:
            pass
    if not old:
        return f"{label}: {v(new)}"
    if not new:
        return f"{label} cleared (was {v(old)})"
    return f"{label}: {v(old)} → {v(new)}"


def hood_labels(hoods):
    """The PC's hoodLabel(): a name, plus its folder when two neighbourhoods in one game share that name."""
    out = {}
    for h in hoods:
        twins = [x for x in hoods if x.get("instance") == h.get("instance") and x["name"] == h["name"]]
        out[h["id"]] = f"{h['name']} · {h.get('folder', '')}" if len(twins) > 1 else h["name"]
    return out


HISTORY = 200   # changes sent to the phone; it shows 50 at a time with Show older


def slim(data, history, labels):
    """What the phone page shows of one neighbourhood: households and their Sims, up next, and recent changes."""
    sims = {s["guid"]: s for s in data.get("sims", [])}
    fams = []
    for f in data.get("families", []):
        if not f.get("household"):
            continue
        members = [{k: sims[g].get(k) for k in FIELDS if k in sims[g]} for g in f["members"] if g in sims]
        if members:
            fams.append({"id": f["id"], "name": f["name"], "funds": f["funds"], "bin": not f["lot"], "area": f.get("area") or "",
                         "members": members})
    rot = data.get("rotation") or {}
    faces = set(data.get("faces") or [])
    for f in fams:
        for m in f["members"]:
            m["face"] = m["guid"] in faces
    names = {g: f"{s.get('first', '')} {s.get('last', '')}".strip() for g, s in sims.items()}
    played = rot.get("fams") or {}
    for f in fams:
        f["last_played"] = (played.get(str(f["id"])) or {}).get("last")
    changes = []
    for c in history:
        if c["field"].startswith("note"):   # notes stay on the PC
            continue
        if c["subject"] == "hood":
            who = "Neighbourhood"
        elif c["subject"].startswith("family:"):
            who = next((f"The {f['name']} household" for f in data.get("families", []) if f"family:{f['id']}" == c["subject"]), "A household")
        else:
            who = names.get(c["subject"], "")
        if who:
            label = labels.get(c["field"], c["field"])
            changes.append({"at": c["stamp"], "who": who, "what": label, "field": c["field"], "source": c.get("source") or "",
                            "text": change_text(c, label, names)})
    sessions = [[x.get("start"), x["end"]] for x in rot.get("log") or [] if x.get("end")]
    return {"id": data["id"], "name": data["name"], "stamp": data["stamp"], "families": fams,
            "up_next": rot.get("up_next"), "order": rot.get("order") or [], "sessions": sessions, "changes": changes}


class PhoneServer(ThreadingHTTPServer):
    """Claims its port for itself: Python's default would let another program (or a second tracker) share it
    on Windows, and then answer some of the phone's requests."""
    allow_reuse_address = False
    daemon_threads = True
    MOST = 48          # connections open at once (audit of 8.47, item 14: each holds a thread, before any key is asked for)
    MOST_EACH = 10     # and from one device (a phone's browser opens at most six)

    def __init__(self, *args, **kw):
        self._open, self._open_lock = {}, threading.Lock()
        super().__init__(*args, **kw)

    def process_request(self, request, client_address):
        who = client_address[0]
        with self._open_lock:
            full = self._open.get(who, 0) >= self.MOST_EACH or sum(self._open.values()) >= self.MOST
            if not full:
                self._open[who] = self._open.get(who, 0) + 1
        if full:
            return self.shutdown_request(request)
        try:
            super().process_request(request, client_address)
        except BaseException:   # (no thread was started for it)
            self._gone(who)
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._gone(client_address[0])

    def _gone(self, who):
        with self._open_lock:
            n = self._open.get(who, 0) - 1
            if n > 0:
                self._open[who] = n
            else:
                self._open.pop(who, None)

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class PhoneHandler(BaseHTTPRequestHandler):
    """Answers only GET requests, only with the right key, only from the home network."""
    phone = None
    protocol_version = "HTTP/1.1"
    timeout = 5   # for the first request to arrive; 20 s between a phone's later ones (do_GET)
    server_version = "Sims2Tracker"
    sys_version = ""

    def log_message(self, fmt, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.close_connection = True
        try:
            self._send(code, {"error": "not found"})
        except Exception:  # noqa: BLE001
            pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(code)
        headers = {"Content-Type": ctype, "Content-Length": str(len(body)), "Cache-Control": "no-store",
                   "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
                   "Cross-Origin-Resource-Policy": "same-origin", **(extra or {})}
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (ConnectionError, OSError):
            pass

    def _allowed_host(self):
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        try:
            ipaddress.ip_address(host)
            return True                # asked for by address: a website can't borrow it with a name of its own
        except ValueError:
            return host in (socket.gethostname().lower(), socket.gethostname().lower() + ".local")

    def do_POST(self):
        self.close_connection = True   # the body isn't read, so it mustn't be taken as a next request (readiness)
        self._send(405, {"error": "The phone view can only show things."})

    do_PUT = do_DELETE = do_PATCH = do_POST

    def do_GET(self):
        ph = self.phone
        who = self.client_address[0]
        if not ph.serving(self.server):   # turned off (or on again) since this connection opened: a phone kept
            self.close_connection = True   # open mustn't go on being answered (audit 20 Dec)
            return self._send(403, {"error": "The phone view is off, or this PC isn't on its home network."})
        if not home_network(who) or not self._allowed_host():
            self.close_connection = True
            return self._send(403, {"error": "forbidden"})
        if ph.refused(who):
            self.close_connection = True
            return self._send(403, {"error": "Too many wrong links from this device. Wait an hour, or make a new link in "
                                             "the tracker's Settings on your PC."})
        parts = urlparse(self.path).path.split("/")   # "", key, ...
        # only a wrong key counts against the device: the icons a phone asks for by itself (favicon.ico,
        # apple-touch-icon.png) and other paths without a key don't, so the owner's own phone never locks itself out
        if len(parts) < 2 or not KEY_RE.fullmatch(parts[1]):
            return self._send(404, {"error": "not found"})
        if not hmac.compare_digest(parts[1], ph.key):
            ph.wrong_key(who)
            return self._send(404, {"error": "This link has changed. Ask for the new one in the tracker's Settings on your PC."})
        self.connection.settimeout(20)
        if len(parts) == 2:   # the link typed without its last slash
            return self._send(301, b"", "text/plain", {"Location": f"/{parts[1]}/"})
        rest = "/".join(parts[2:])   # a phone looking doesn't keep the PC's tracker open (audit S9): only the PC's window does
        try:
            if rest in ("", "index.html"):
                body, csp = ph.page()
                return self._send(200, body, "text/html; charset=utf-8", {"Content-Security-Policy": csp})
            # neighborhoods of game folders hidden in Settings aren't shown here either (as on the PC)
            hidden = {i["id"] for i in ph.store.instances() if i["hidden"]}
            shown = [h for h in ph.store.hoods() if h.get("instance") not in hidden]
            if rest == "api/hoods":
                lab = hood_labels(shown)
                return self._send(200, {"hoods": [{"id": h["id"], "name": h["name"], "label": lab[h["id"]]} for h in shown]})
            m = re.fullmatch(r"api/hood/([^/]+)", rest)
            if m:
                key = unquote(m.group(1))
                if key not in {h["id"] for h in shown}:
                    return self._send(404, {"error": "no such neighbourhood"})
                data = ph.store.hood(key)
                if data is None:   # removed since the list was read (audit PH5)
                    return self._send(404, {"error": "no such neighbourhood"})
                import db
                out = slim(data, ph.store.history(key, None, HISTORY), db.LABELS)
                if ph.extras:
                    try:
                        out.update({k: v for k, v in (ph.extras(key) or {}).items() if k in ("backup", "crash", "live")})
                    except Exception:  # noqa: BLE001 - the households still show without them
                        log.exception("Phone view: the extras for %s failed", key)
                return self._send(200, out)
            m = re.fullmatch(r"face/([^/]+)/([0-9a-f]{8})\.jpg", rest)
            if m:
                key = unquote(m.group(1))
                img = ph.store.face(key, m.group(2)) if key in {h["id"] for h in shown} else None
                if not img:
                    return self._send(404, {"error": "no picture"})
                return self._send(200, img, "image/png" if img[1:4] == b"PNG" else "image/jpeg", {"Cache-Control": "private, max-age=3600"})
            return self._send(404, {"error": "not found"})
        except Exception:  # noqa: BLE001
            log.exception("Phone view: GET %s failed", rest)
            return self._send(500, {"error": "Something went wrong."})


CHECK_EVERY = 5     # seconds between looks at which network this PC is on
FRESH = 1           # seconds one look counts for, when a phone asks


class Phone:
    """The phone view's server: started and stopped from Settings, and by itself as the PC leaves and joins its home
    network. `host` (the tests) is one fixed address, with no network asked about."""

    def __init__(self, store, page=None, host=None, first_port=FIRST_PORT, extras=None, networks=None):
        self.store, self._page, self.first_port = store, page, first_port
        # (Phase 5, P11, P12, P17) extras(hood) -> {"backup", "crash", "live"}: what the PC knows beside the save
        # (server.phone_extras), added to the neighbourhood's answer
        self.extras = extras
        self.host = host
        self.networks = networks or homenet.connected
        self.servers = {}           # address -> its server; every one on the same port
        self.wanted = False         # turned on, though perhaps waiting for the home network
        self.error = None
        self.lock = threading.Lock()
        self.fitting = threading.Lock()   # one change of address at a time
        self.wake = threading.Event()
        self.watcher = None
        self.seen = (0.0, None)     # when the networks were last asked for, and the answer (None: Windows couldn't say)
        self.bad = {}               # device -> (wrong keys, since)

    @property
    def server(self):
        return next(iter(self.servers.values()), None)

    @property
    def key(self):
        k = self.store.setting("phone_key")
        if not k or not KEY_RE.fullmatch(k):
            with self.lock:   # two requests at once make one key, not two (PH4)
                k = self.store.setting("phone_key")
                if not k or not KEY_RE.fullmatch(k):
                    k = new_key()
                    self.store.set_setting("phone_key", k)
        return k

    def new_key(self):
        self.store.set_setting("phone_key", new_key())
        with self.lock:
            self.bad.clear()

    def page(self):
        return self._page()

    def refused(self, who):
        with self.lock:   # requests come in on several threads at once
            n, since = self.bad.get(who, (0, 0))
            if n >= MAX_BAD and time.time() - since < 3600:
                return True
            if time.time() - since >= 3600:
                self.bad.pop(who, None)
            return False

    def wrong_key(self, who):
        with self.lock:
            n, since = self.bad.get(who, (0, time.time()))
            self.bad[who] = (n + 1, since)

    # ---------- which network ----------
    def _nets(self, fresh=0.0):
        """The networks this PC is on ([{"id", "name", "private", "addresses"}]), or None when Windows can't say.
        fresh: seconds an earlier answer still counts for."""
        at, got = self.seen
        if fresh and time.monotonic() - at < fresh:
            return got
        try:
            got = [n for n in self.networks() if n["addresses"]]
        except OSError as e:
            if self.seen[1] is not None or not self.seen[0]:
                log.warning("Phone view: Windows couldn't say which network this PC is on (%s)", e)
            got = None
        self.seen = (time.monotonic(), got)
        return got

    @property
    def home(self):
        got = self.store.setting("phone_home")
        return got if isinstance(got, dict) and isinstance(got.get("id"), str) else None

    def _here(self, nets):
        """The network this PC mostly uses: the one its internet traffic leaves by, or the first."""
        best = pc_addresses()
        return next((n for a in best for n in nets if a in n["addresses"]), nets[0] if nets else None)

    def choose_home(self):
        """The player said the network this PC is on now is home. False if it's on none."""
        here = self._here(self._nets() or [])
        if not here:
            return False
        self.store.set_setting("phone_home", {"id": here["id"], "name": here["name"]})
        log.info("Phone view: home network chosen")
        return True

    def where(self, fresh=0.0):
        """(state, addresses to answer on, the network this PC is on now or None). state: "on" (at home), "away" (on
        another network), "ask" (no home chosen, and Windows calls this network public), "none" (on no network) or
        "unknown" (Windows can't say)."""
        if self.host:
            return "on", [self.host], None
        nets = self._nets(fresh)
        if nets is None:
            return "unknown", [], None
        here, home = self._here(nets), self.home
        if not here:
            return "none", [], None
        if not home:
            return "ask", [], here
        at_home = next((n for n in nets if n["id"] == home["id"]), None)
        return ("on", [a for a in at_home["addresses"] if home_network(a)], at_home) if at_home else ("away", [], here)

    def serving(self, srv):
        """Whether this server may still answer: on, and (looked at again now) still on the home network."""
        address = srv.server_address[0]
        return self.servers.get(address) is srv and address in self.where(FRESH)[1]

    # ---------- on and off ----------
    def start(self):
        """Turn it on. True if it's answering now, False if it's waiting for its home network or has no free port."""
        if not self.host and not self.home:   # a network Windows calls private is home without asking
            here = self._here(self._nets() or [])
            if here and here["private"]:
                self.choose_home()
        self.wanted = True
        self._fit()
        if not self.host:
            with self.lock:
                if not self.watcher or not self.watcher.is_alive():
                    self.wake.clear()
                    self.watcher = threading.Thread(target=self._watch, daemon=True, name="phone-network")
                    self.watcher.start()
        return bool(self.servers)

    def _watch(self):
        while self.wanted:
            if self.wake.wait(CHECK_EVERY):
                return
            try:
                self._fit()
            except Exception:  # noqa: BLE001 - the next look tries again
                log.exception("Phone view: couldn't follow the network")

    def _fit(self):
        """Listen on the home network's addresses now, and on nothing else."""
        with self.fitting:
            want = self.where()[1] if self.wanted else []
            if set(want) == set(self.servers):
                return
            for a in [a for a in self.servers if a not in want]:
                self._close(self.servers.pop(a))
            missing = [a for a in want if a not in self.servers]
            if not missing:
                return
            handler = type("Handler", (PhoneHandler,), {"phone": self})
            port = self.server.server_address[1] if self.servers else None
            for port in [port] if port else range(self.first_port, self.first_port + 20):
                made = {}
                try:
                    for a in missing:
                        made[a] = PhoneServer((a, port), handler)
                    break
                except OSError:
                    for srv in made.values():
                        srv.server_close()
            else:
                self.error = "The phone view couldn't start: other programs are using the network ports it needs. Close them or restart the PC, then turn it on again."
                return
            self.servers.update(made)
            self.error = None
            for srv in made.values():
                threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True, name="phone-view").start()
            log.info("Phone view on, port %d", port)

    @staticmethod
    def _close(srv):
        srv.shutdown()
        srv.server_close()
        log.info("Phone view off")

    def stop(self):
        self.wanted = False
        self.wake.set()
        self._fit()

    def status(self):
        state, _, here = self.where() if self.wanted else ("off", [], None)
        servers = dict(self.servers)   # read once: stop() may run meanwhile (PH4)
        port = next(iter(servers.values())).server_address[1] if servers else None
        best = pc_addresses()
        at = best if self.host else sorted(servers, key=lambda a: best.index(a) if a in best else len(best))
        return {"on": self.wanted, "state": state, "port": port, "error": self.error, "network": here["name"] if here else "",
                "public": bool(here and not here["private"]), "home": (self.home or {}).get("name", ""),
                "links": [f"http://{a}:{port}/{self.key}/" for a in at] if port else []}
