"""Phone view: a small, read-only copy of the tracker for a phone or tablet on the same home network.

Off unless switched on in Settings. It's a second web server, separate from the tracker's own (which only
ever answers this PC), and it can only show things: it has no way to change notes, saves, backups or settings,
and none of the PC page's commands. Every address has a secret key in it (made on this PC, replaceable at any
time), it only answers devices on a private home network (never the internet), and only when they ask for it
by the PC's own network address (so a website can't reach it through a borrowed name)."""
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

log = logging.getLogger("tracker")
HERE = os.path.dirname(os.path.abspath(__file__))
FIRST_PORT = 8780            # the same address each time if it's free, so a bookmark keeps working
KEY_LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"   # no 0/o, 1/l/i: easy to type on a phone
KEY_RE = re.compile(r"[a-z2-9]{12}")
MAX_BAD = 20                 # wrong keys from one device before it's refused for an hour
FIELDS = ("guid", "first", "last", "age", "age_days_left", "aspiration", "ltw", "career", "job", "level", "asp_points",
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


def slim(data, history, labels):
    """What the phone page shows of one neighborhood: households and their Sims, up next, and recent changes."""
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
    name = lambda g: (lambda s: f"{s.get('first', '')} {s.get('last', '')}".strip())(sims[g]) if g in sims else ""
    changes = []
    for c in history:
        if c["field"].startswith("note"):   # notes stay on the PC
            continue
        who = name(c["subject"]) if not c["subject"].startswith("family:") else next(
            (f"the {f['name']} household" for f in data.get("families", []) if f"family:{f['id']}" == c["subject"]), "a household")
        if who:
            changes.append({"at": c["stamp"], "who": who, "what": labels.get(c["field"], c["field"]), "field": c["field"],
                            "old": c["old"], "new": c["new"]})
    return {"id": data["id"], "name": data["name"], "stamp": data["stamp"], "families": fams,
            "up_next": rot.get("up_next"), "order": rot.get("order") or [], "changes": changes}


class PhoneServer(ThreadingHTTPServer):
    """Claims its port for itself: Python's default would let another program (or a second tracker) share it
    on Windows, and then answer some of the phone's requests."""
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class PhoneHandler(BaseHTTPRequestHandler):
    """Answers only GET requests, only with the right key, only from the home network."""
    phone = None
    protocol_version = "HTTP/1.1"
    timeout = 20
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
        self._send(405, {"error": "The phone view can only show things."})

    do_PUT = do_DELETE = do_PATCH = do_POST

    def do_GET(self):
        ph = self.phone
        who = self.client_address[0]
        if not home_network(who) or not self._allowed_host() or ph.refused(who):
            self.close_connection = True
            return self._send(403, {"error": "forbidden"})
        parts = urlparse(self.path).path.split("/")   # "", key, ...
        if len(parts) < 3 or not KEY_RE.fullmatch(parts[1]) or not hmac.compare_digest(parts[1], ph.key):
            ph.wrong_key(who)
            return self._send(404, {"error": "This link has changed. Ask for the new one in the tracker's Settings on your PC."})
        rest = "/".join(parts[2:])
        ph.contact()
        try:
            if rest in ("", "index.html"):
                body, csp = ph.page()
                return self._send(200, body, "text/html; charset=utf-8", {"Content-Security-Policy": csp})
            # neighborhoods of game folders hidden in Settings aren't shown here either (as on the PC)
            hidden = {i["id"] for i in ph.store.instances() if i["hidden"]}
            shown = [h for h in ph.store.hoods() if h.get("instance") not in hidden]
            if rest == "api/hoods":
                return self._send(200, {"hoods": [{"id": h["id"], "name": h["name"]} for h in shown]})
            m = re.fullmatch(r"api/hood/([^/]+)", rest)
            if m:
                key = unquote(m.group(1))
                if key not in {h["id"] for h in shown}:
                    return self._send(404, {"error": "no such neighborhood"})
                data = ph.store.hood(key)
                import db
                return self._send(200, slim(data, ph.store.history(key, None, 40), db.LABELS))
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


class Phone:
    """The phone view's server: started and stopped from Settings."""

    def __init__(self, store, contact=None, page=None, host="0.0.0.0"):
        self.store, self._contact, self._page = store, contact, page
        self.host = host            # every network on this PC (tests use 127.0.0.1: no firewall question)
        self.server = None
        self.error = None
        self.lock = threading.Lock()
        self.bad = {}               # device -> (wrong keys, since)

    @property
    def key(self):
        k = self.store.setting("phone_key")
        if not k or not KEY_RE.fullmatch(k):
            k = new_key()
            self.store.set_setting("phone_key", k)
        return k

    def new_key(self):
        self.store.set_setting("phone_key", new_key())
        with self.lock:
            self.bad.clear()

    def contact(self):
        if self._contact:
            self._contact()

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

    def start(self):
        with self.lock:
            if self.server:
                return True
            handler = type("Handler", (PhoneHandler,), {"phone": self})
            for port in range(FIRST_PORT, FIRST_PORT + 20):
                try:
                    srv = PhoneServer((self.host, port), handler)
                    break
                except OSError:
                    continue
            else:
                self.error = "No free network port for the phone view."
                return False
            self.server, self.error = srv, None
            threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True, name="phone-view").start()
            log.info("Phone view on, port %d", port)
            return True

    def stop(self):
        with self.lock:
            srv, self.server = self.server, None
        if srv:
            srv.shutdown()
            srv.server_close()
            log.info("Phone view off")

    def status(self):
        port = self.server.server_address[1] if self.server else None
        return {"on": bool(self.server), "port": port, "error": self.error,
                "links": [f"http://{a}:{port}/{self.key}/" for a in pc_addresses()] if port else []}
