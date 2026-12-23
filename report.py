"""Report a problem and Send this crash (end-of-work plan, phase 4c item 7): the app side of docs/report-format.md.

A report is built here from what Copy details for help already gathers (helpdetails: names and folders swapped for
stand-ins), the player's own one-line summary and optional extra line, and for Send this crash the crash explanation.
The player sees the whole report before anything is sent, and nothing is sent without their click.

It goes to the report relay (services/report-relay), which files it as an issue in the owner's private repo. The
tracker never handles a GitHub key: it only knows the relay's address, kept in RELAY_URL. Until the owner has set
the relay up, RELAY_URL is empty and the page offers Copy details and a link to the project's issues instead.

Sending uses Python's urllib (the relay sends no CORS headers, so the page can't call it) with a 20-second timeout.
Tests replace _open; they never touch the network.
"""
import json
import re
import secrets
import urllib.error
import urllib.request

RELAY_URL = ""          # the relay's address, such as "https://sims2-tracker-reports.<name>.workers.dev" (owner's to set)
ISSUES_URL = "https://github.com/Albinoboy64/sims2-tracker/issues"   # the fallback link while there's no relay
FORMAT = 1
TIMEOUT = 20
MOST_BYTES = 64 * 1024
CLIENT_KEY = "report_client_id"
LIMITS = {"windows": 100, "summary": 300, "details": 2000, "last_error": 2000, "crash": 4000}
LOG_LINES, LOG_WIDTH, FEWER_LINES = 200, 300, 50
CHECKS = ("save", "downloads", "stability")
VERSION_RE = re.compile(r"\d+(?:\.\d+)*[a-z]?")
CLIENT_RE = re.compile(r"[A-Za-z0-9_-]{16,64}")
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def client_id(store):
    """This install's id for the relay's daily limit: made once at random and kept; never a name or machine id."""
    got = store.setting(CLIENT_KEY)
    if isinstance(got, str) and CLIENT_RE.fullmatch(got):
        return got
    got = secrets.token_urlsafe(15)   # 20 characters of letters, digits, - and _
    store.set_setting(CLIENT_KEY, got)
    return got


def _text(s, most, lines=False):
    s = CONTROL.sub("", str(s or ""))
    if not lines:
        s = " ".join(s.split())
    return s.strip()[:most]


def build(client, version, windows, editions, studio, summary, details="", last_error="", log=(), crash="",
          checks=None):
    """A format-1 report, each piece cut to the relay's limits (the relay cuts too; cutting here keeps what the
    player sees the same as what's filed)."""
    v = _text(version, 40)
    m = VERSION_RE.match(v)
    return {"format": FORMAT, "client_id": client, "version": m.group(0) if m else "0",
            "windows": _text(windows, LIMITS["windows"]),
            "editions": [_text(e, 60) for e in list(editions or [])[:10] if _text(e, 60)],
            "studio": bool(studio), "summary": _text(summary, LIMITS["summary"]),
            "details": _text(details, LIMITS["details"], lines=True),
            "last_error": _text(last_error, LIMITS["last_error"], lines=True),
            "log": [_text(x, LOG_WIDTH) for x in list(log or [])[-LOG_LINES:] if _text(x, LOG_WIDTH)],
            "crash": _text(crash, LIMITS["crash"], lines=True),
            "checks": {k: _text(v, 300) for k, v in (checks or {}).items() if k in CHECKS and _text(v, 300)}}


def as_text(r):
    """The report as the player reads it before sending (and what Copy copies)."""
    out = [f"Summary: {r['summary'] or '(none yet)'}"]
    if r["details"]:
        out += ["", r["details"]]
    out += ["", f"Sims 2 Tracker {r['version']}", r["windows"] or "Windows (version unknown)",
            "Editions found: " + (", ".join(r["editions"]) or "none"), "Studio: " + ("on" if r["studio"] else "off")]
    for k in CHECKS:
        if r["checks"].get(k):
            out.append(f"{k.capitalize()} check: {r['checks'][k]}")
    if r["crash"]:
        out += ["", "The crash:", r["crash"]]
    out += ["", "Last error: " + (r["last_error"] or "none")]
    if r["log"]:
        out += ["", f"Recent log lines ({len(r['log'])}):"] + r["log"]
    return "\n".join(out)


def checked(r, client, version):
    """A report the page sends back, checked before it goes: the shape build() makes, with this install's id and
    this tracker's version whatever the page says. None if it isn't one."""
    if not isinstance(r, dict) or r.get("format") != FORMAT:
        return None
    try:
        got = build(client, version, r.get("windows"), r.get("editions"), r.get("studio"), r.get("summary"),
                    r.get("details"), r.get("last_error"), r.get("log"), r.get("crash"), r.get("checks"))
        json.dumps(got, ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError, AttributeError):   # (a letter that can't be sent as text is a ValueError)
        return None
    if not got["summary"] or not all(isinstance(x, str) for x in (r.get("log") or [])):
        return None
    return got


def _open(req, timeout):
    return urllib.request.urlopen(req, timeout=timeout)   # noqa: S310 - https only, the relay's one address


def send(r, url=None):
    """POST the report to the relay. Returns {"ok": True, "id"} or {"ok": False, "status", "why", "later": bool}
    in words fit for the player, by the relay's status (docs/report-format.md). A report over 64 KB is sent again
    once with fewer log lines."""
    url = RELAY_URL if url is None else url
    if not url or not url.startswith("https://"):
        return {"ok": False, "status": 0, "why": "The report service isn't set up yet.", "later": False, "no_relay": True}
    body = json.dumps(r, ensure_ascii=False).encode("utf-8")
    if len(body) > MOST_BYTES:
        r = dict(r, log=r["log"][-FEWER_LINES:])
        body = json.dumps(r, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url.rstrip("/") + "/report", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "Sims2Tracker-report"})
    try:
        with _open(req, TIMEOUT) as answer:
            status, raw = answer.status, answer.read(MOST_BYTES)
    except urllib.error.HTTPError as e:
        try:
            status, raw = e.code, e.read(MOST_BYTES)
        except OSError:
            status, raw = e.code, b""
        finally:
            e.close()
    except (OSError, ValueError):
        return {"ok": False, "status": 0, "why": "The report service couldn't be reached.", "later": True}
    try:
        got = json.loads(raw.decode("utf-8")) if raw else {}
    except (UnicodeDecodeError, ValueError):
        got = {}
    if not isinstance(got, dict):
        got = {}
    if status == 200 and got.get("ok") and isinstance(got.get("id"), str) and re.fullmatch(r"[0-9a-z]{4,20}", got["id"]):
        return {"ok": True, "id": got["id"]}
    if status == 413 and len(r["log"]) > FEWER_LINES:
        return send(dict(r, log=r["log"][-FEWER_LINES:]), url)
    if status == 429:
        return {"ok": False, "status": 429, "why": "This copy of the tracker has sent five reports today.", "later": False}
    if status in (400, 404, 405, 413):
        reason = got.get("reason") if isinstance(got.get("reason"), str) else ""
        return {"ok": False, "status": status, "why": _text(reason, 300) or "The report service didn't accept the report.",
                "later": False, "fault": True}
    return {"ok": False, "status": status, "why": "The report service couldn't file it just now.", "later": True}
