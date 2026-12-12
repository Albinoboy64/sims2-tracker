"""Sims 2 Tracker Studio: a video from a pasted link (step 10), fetched only when the player presses the button.

Only a direct link to a video file on the public internet: http or https, a name that points at a public address
(never this PC, the home network or a link-local one; checked again on every redirect, at most 3), and an MP4 or WebM
file (checked by its first bytes), 200 MB at most. Kept in <data>/studio/videos by its content's hash, the last 5 only;
the page plays it from its own memory. Sites such as YouTube forbid downloading: the page says to save the video and
open the file instead. Tests never touch the network (they replace _open).
"""
import hashlib
import http.client
import ipaddress
import os
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

import safefile

MAX_VIDEO = 200_000_000
MAX_SECONDS = 300   # (the longest a fetch may take, however slowly the website sends it)
KEEP = 5
TYPES = (("mp4", "video/mp4", lambda d: d[4:8] == b"ftyp"),
         ("webm", "video/webm", lambda d: d[:4] == bytes((0x1A, 0x45, 0xDF, 0xA3))))
STREAMING = ("youtube.com", "youtu.be", "tiktok.com", "instagram.com", "facebook.com", "vimeo.com", "twitch.tv", "x.com", "twitter.com")


class VideoError(ValueError):
    """Why a link couldn't be used (shown to the player after "Couldn't get that video: ")."""


_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_V4COMPAT = ipaddress.ip_network("::/96")


def addr_ok(a):
    """True for a public internet address (IPv6 forms that carry an IPv4 address are judged by that one)."""
    try:
        ip = ipaddress.ip_address(str(a).split("%")[0])
    except ValueError:
        return False
    if ip.version == 6:
        if ip.ipv4_mapped:
            return ip.ipv4_mapped.is_global
        if ip.sixtofour or ip.teredo or ip in _NAT64 or ip in _V4COMPAT:
            return False
    return ip.is_global


def _public(host):
    """True if every address the name points at is a public one."""
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError, OSError):
        raise VideoError("that website couldn't be found") from None
    addrs = {i[4][0] for i in infos}
    return bool(addrs) and all(addr_ok(a) for a in addrs)


def _checked(cls):
    """An HTTP(S) connection that checks the address it actually connected to (so a name that pointed at a public
    address when it was looked up, and at this PC or the home network a moment later, gets nowhere)."""
    class Checked(cls):
        def connect(self):
            super().connect()
            if not addr_ok(self.sock.getpeername()[0]):
                self.sock.close()
                raise VideoError("only links to websites on the internet can be used")
    return Checked


class _Http(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_checked(http.client.HTTPConnection), req)


class _Https(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_checked(http.client.HTTPSConnection), req, context=self._context)


def check_url(url):
    """The link, tidied, or VideoError."""
    if not isinstance(url, str) or len(url) > 2000:
        raise VideoError("that isn't a link")
    url = url.strip()
    try:   # (0.74: a broken address or port, said plainly rather than as a bad request)
        p = urllib.parse.urlsplit(url)
        port = p.port
    except ValueError:
        raise VideoError("that link isn't one the Studio can use") from None
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
        raise VideoError("it needs to be a link starting with http:// or https://")
    host = p.hostname.lower().rstrip(".")
    if any(host == s or host.endswith("." + s) for s in STREAMING):
        raise VideoError("that site doesn't allow downloading its videos; if you have the video file, choose it instead")
    try:
        ipaddress.ip_address(host)
        literal = True
    except ValueError:
        literal = False
    if host == "localhost" or host.endswith((".localhost", ".local", ".lan", ".home", ".internal")) or (literal and not addr_ok(host)):
        raise VideoError("only links to websites on the internet can be used")
    if port not in (None, 80, 443, 8080, 8443):
        raise VideoError("only links to websites on the internet can be used")
    return url


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None   # (each redirect is checked and followed by fetch itself)


def _open(url):
    """The response for one request (no redirects followed). Tests replace this."""
    if not _public(urllib.parse.urlsplit(url).hostname):
        raise VideoError("only links to websites on the internet can be used")
    # (0.74: no proxy, as server.tracker_ping: through one, the check above would look at the proxy, not the website)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect, _Http, _Https)
    req = urllib.request.Request(url, headers={"User-Agent": "Sims2Tracker-Studio", "Accept": "video/mp4, video/webm, */*;q=0.5"})
    return opener.open(req, timeout=30)


def fetch(url, folder):
    """{id, ext, size} of the video at this link, saved in folder (or VideoError)."""
    url = check_url(url)
    for _ in range(4):
        try:
            resp = _open(url)
        except urllib.error.HTTPError as e:
            e.close()
            if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                url = check_url(urllib.parse.urljoin(url, e.headers["Location"]))
                continue
            if e.code in (401, 403, 429):
                raise VideoError("the website refused to send it (it may not allow downloads, or wants a break)") from None
            raise VideoError("the website couldn't send it") from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            if isinstance(e, VideoError):
                raise
            raise VideoError("the website didn't answer") from None
        break
    else:
        raise VideoError("the link sent it round too many times")
    with resp:
        size = resp.headers.get("Content-Length")
        if size and size.isdigit() and int(size) > MAX_VIDEO:
            raise VideoError("it's bigger than 200 MB")
        data, end = bytearray(), time.monotonic() + MAX_SECONDS
        while True:
            if time.monotonic() > end:
                raise VideoError("the website was sending it too slowly")
            try:
                # (0.74: read1 returns after one read from the network, so a site sending a byte at a time can't hold
                # one call past the time limit)
                chunk = resp.read1(1 << 16) if hasattr(resp, "read1") else resp.read(1 << 16)
            except (OSError, http.client.HTTPException):   # (a connection dropped part-way: said plainly)
                raise VideoError("the website stopped sending it") from None
            if not chunk:
                break
            data += chunk
            if len(data) > MAX_VIDEO:
                raise VideoError("it's bigger than 200 MB")
            if len(data) >= 12 and len(data) - len(chunk) < 12 and not any(test(data) for _, _, test in TYPES):
                raise VideoError("that link isn't to an MP4 or WebM video file")
    if not any(test(data) for _, _, test in TYPES):
        raise VideoError("that link isn't to an MP4 or WebM video file")
    return keep(bytes(data), folder)


def keep(data, folder):
    """{id, ext, size} of a video kept in folder (one fetched, or, 0.32, one sent from the page in pieces for the
    capture helper), the last few only; VideoError if it isn't an MP4 or WebM."""
    ext = next((e for e, _, test in TYPES if test(data)), None)
    if not ext:
        raise VideoError("it isn't an MP4 or WebM video file")
    if len(data) > MAX_VIDEO:
        raise VideoError("it's bigger than 200 MB")
    vid = hashlib.sha256(data).hexdigest()[:16]
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, vid + "." + ext)
    if not os.path.isfile(path):
        safefile.write_bytes(path, data)
    else:
        try:
            # (0.74: chosen again, so it counts as the newest and isn't the next to go. Windows' clock for "now" can
            # read a few ms behind the time a file written just before was stamped with, so it's set past the newest)
            newest = max((os.path.getmtime(os.path.join(folder, f)) for f in os.listdir(folder)
                          if re.fullmatch(r"[0-9a-f]{16}\.(mp4|webm)", f)), default=0.0)
            now = max(time.time(), newest + 0.01)
            os.utime(path, (now, now))
        except OSError:
            pass
    # (the last few only: older ones go)
    have = sorted((f for f in os.listdir(folder) if re.fullmatch(r"[0-9a-f]{16}\.(mp4|webm)", f)), key=lambda f: os.path.getmtime(os.path.join(folder, f)), reverse=True)
    for f in have[KEEP:]:
        if f != vid + "." + ext:
            try:
                os.remove(os.path.join(folder, f))
            except OSError:
                pass
    return {"id": vid, "ext": ext, "size": len(data)}


def read(folder, vid):
    """(content type, bytes) of a fetched video."""
    if not isinstance(vid, str) or not re.fullmatch(r"[0-9a-f]{16}", vid):
        raise VideoError("that video isn't one the Studio fetched")
    for ext, ctype, _ in TYPES:
        p = os.path.join(folder, vid + "." + ext)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                return ctype, f.read(MAX_VIDEO + 1)
    raise VideoError("that video isn't there any more")
